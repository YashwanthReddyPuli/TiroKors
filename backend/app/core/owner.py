"""Local owner login. Only keyed session digests reach storage."""

import hmac
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import delete, func, select

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models import OwnerSession

router = APIRouter(prefix="/auth", tags=["owner"])
COOKIE = "tk_session"


def key():
    token = get_settings().owner_token.get_secret_value().encode()
    if len(token) < 32:
        raise HTTPException(503, "Configure OWNER_TOKEN in the server environment")
    return token


def digest(value: str):
    return hmac.digest(key(), value.encode(), "sha256").hex()


def require_owner(request: Request):
    if request.method not in {"GET", "HEAD"} and request.headers.get("x-tirokors") != "1":
        raise HTTPException(403, "Missing X-TiroKors header")
    token = request.cookies.get(COOKIE)
    if token:
        with get_session_factory()() as db:
            if db.scalar(
                select(OwnerSession.digest).where(
                    OwnerSession.digest == digest(token), OwnerSession.expires_at > func.now()
                )
            ):
                return
    raise HTTPException(401, "Owner login required")


@router.post("/login")
def login(request: Request, response: Response):
    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer ") or not secrets.compare_digest(key(), auth[7:].encode()):
        raise HTTPException(401, "Invalid login")
    token = secrets.token_urlsafe(32)
    with get_session_factory().begin() as db:
        db.execute(delete(OwnerSession).where(OwnerSession.expires_at <= func.now()))
        db.add(
            OwnerSession(digest=digest(token), expires_at=datetime.now(UTC) + timedelta(hours=12))
        )
    response.set_cookie(
        COOKIE,
        token,
        max_age=43200,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
        path="/api",
    )
    return {"authenticated": True}


@router.get("/session")
def session(request: Request):
    require_owner(request)
    return {"authenticated": True}


@router.post("/logout")
def logout(request: Request, response: Response):
    require_owner(request)
    with get_session_factory().begin() as db:
        db.execute(
            delete(OwnerSession).where(OwnerSession.digest == digest(request.cookies[COOKIE]))
        )
    response.delete_cookie(COOKIE, path="/api")
    return {"authenticated": False}
