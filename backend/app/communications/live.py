"""Single-owner Gmail review inbox. No mail bodies or unconfirmed status writes."""

import hashlib
import os
from functools import lru_cache

from cryptography.fernet import Fernet
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, SecretStr
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.communications.gmail.correlator import correlate_email_to_applications
from app.communications.gmail.oauth import GmailOAuthAdapter, OAuthTokenBundle
from app.communications.gmail.sync import GmailSyncAdapter, GmailSyncState
from app.communications.schemas import ApplicationRef
from app.core.database import get_session_factory
from app.core.owner import COOKIE, digest
from app.core.worker_status import snapshot
from app.models import Application, MailConnection, Notice

router = APIRouter(tags=["notifications"])
GMAIL = ("GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_ENCRYPTION_KEY")


class EncryptedStore:
    def __init__(self):
        self.cipher = Fernet(os.environ["GMAIL_ENCRYPTION_KEY"])
        self.loaded = None

    def save_tokens(self, account_id, bundle):
        raw = bundle.model_dump(mode="json")
        raw["access_token"] = bundle.access_token.get_secret_value()
        raw["refresh_token"] = (
            bundle.refresh_token.get_secret_value() if bundle.refresh_token else None
        )
        import json

        encrypted = self.cipher.encrypt(json.dumps(raw).encode()).decode()
        with get_session_factory().begin() as db:
            row = db.get(MailConnection, 1, with_for_update=True)
            if self.loaded and (not row or row.encrypted != self.loaded):
                raise ValueError("Stale mail connection")
            db.merge(
                MailConnection(
                    id=1,
                    encrypted=encrypted,
                    cursor=row.cursor if row and self.loaded else None,
                    jobs_cursor=row.jobs_cursor if row and self.loaded else None,
                )
            )
        self.loaded = encrypted

    def load_tokens(self, account_id):
        with get_session_factory()() as db:
            row = db.get(MailConnection, 1)
            if row:
                self.loaded = row.encrypted
                return OAuthTokenBundle.model_validate_json(
                    self.cipher.decrypt(row.encrypted.encode())
                )

    def delete_tokens(self, account_id):
        with get_session_factory().begin() as db:
            row = db.get(MailConnection, 1, with_for_update=True)
            if row and row.encrypted == self.loaded:
                db.delete(row)


def configured():
    if not all(os.getenv(k) for k in GMAIL):
        return False
    try:
        Fernet(os.environ["GMAIL_ENCRYPTION_KEY"])
    except (ValueError, TypeError):
        return False
    return True


def gateway():
    if not configured():
        raise HTTPException(503, "Gmail is not configured")
    return GmailOAuthAdapter(
        client_id=os.environ[GMAIL[0]],
        client_secret=SecretStr(os.environ[GMAIL[1]]),
        store=EncryptedStore(),
    )


@lru_cache
def authorization():
    return gateway()


@router.post("/gmail/connect")
def connect(request: Request):
    auth = authorization()
    auth._pending.clear()
    url, _ = auth.build_authorization_url(
        account_id=digest(request.cookies[COOKIE]),
        redirect_uri="http://127.0.0.1:8080/gmail-return",
    )
    return {"url": url}


class Callback(BaseModel):
    state: str
    code: str


@router.post("/gmail/finish")
async def finish(request: Request, payload: Callback):
    auth = authorization()
    pending = auth._pending.get(payload.state)
    if not pending or pending.account_id != digest(request.cookies[COOKIE]):
        raise HTTPException(403, "Restart Gmail connection")
    try:
        await auth.exchange_code(state=payload.state, code=payload.code)
    except Exception:
        raise HTTPException(400, "Gmail authorization failed") from None
    finally:
        authorization.cache_clear()
    return {"connected": True}


@router.post("/gmail/disconnect")
async def disconnect():
    authorization.cache_clear()
    try:
        await gateway().revoke("owner")
    except Exception:
        raise HTTPException(
            502, "Could not confirm revocation. Check Google account access."
        ) from None
    return {"connected": False}


def notice(db, key, message):
    db.execute(
        insert(Notice).values(key=key, message=message, delivery={}).on_conflict_do_nothing()
    )


async def sync():
    with get_session_factory()() as db:
        row = db.get(MailConnection, 1)
        if not row:
            return
        cursor = row.cursor
        refs = [
            ApplicationRef(
                application_id=str(a.id), company=a.packet["company"], role_title=a.packet["title"]
            )
            for a in db.scalars(
                select(Application).where(
                    Application.status.in_(["applied", "interview", "needs_review"])
                )
            )
        ]
    auth = gateway()
    result = await GmailSyncAdapter(oauth=auth, store=auth.store).sync_account(
        GmailSyncState(account_id="owner", history_id=cursor), max_initial_messages=20, max_pages=1
    )
    with get_session_factory().begin() as db:
        row = db.get(MailConnection, 1, with_for_update=True)
        if not row or row.encrypted != auth.store.loaded or row.cursor != cursor:
            return
        for msg in result.messages:
            match = correlate_email_to_applications(msg, refs)
            if match.category == "unrelated":
                continue
            company = next(
                (r.company for r in refs if r.application_id == match.matched_application_id),
                "Unmatched",
            )
            notice(
                db,
                "mail:" + hashlib.sha256(msg.message_id.encode()).hexdigest(),
                f"Gmail · {match.category.replace('_', ' ')} · {company}. Verify in Gmail.",
            )
        row.cursor = result.new_history_id


@router.get("/notifications")
def inbox():
    with get_session_factory()() as db:
        return dict(
            configured=configured(),
            worker=snapshot(db),
            connected=db.get(MailConnection, 1) is not None,
            items=[
                dict(message=n.message, at=n.created_at, delivery=n.delivery)
                for n in db.scalars(
                    select(Notice)
                    .where(~Notice.key.startswith("digest:"))
                    .order_by(Notice.created_at.desc())
                    .limit(40)
                )
            ],
        )
