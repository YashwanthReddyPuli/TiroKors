"""Single-owner password authentication, recovery codes, and session management."""

from __future__ import annotations

import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models import OwnerAuth, OwnerRecoveryCode, OwnerSession

router = APIRouter(prefix="/auth", tags=["owner"])
COOKIE = "tk_session"

_PH = PasswordHasher()
_DUMMY_HASH = _PH.hash("tirokors-constant-time-dummy-password")
_COOLDOWN_SECONDS = (15, 30, 60, 120, 300)
_RECOVERY_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"

_BOOTSTRAP_FAILS = 0
_BOOTSTRAP_COOLDOWN_UNTIL: datetime | None = None


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SetupRequest(StrictModel):
    bootstrap_secret: str = Field(min_length=1, max_length=256)
    password: str = Field(min_length=1, max_length=128)
    confirm_password: str = Field(min_length=1, max_length=128)


class SetupAcknowledgeRequest(StrictModel):
    ack_token: str = Field(min_length=16, max_length=256)
    acknowledged: bool
    remember_device: bool = False


class LoginRequest(StrictModel):
    password: str = Field(min_length=1, max_length=128)
    remember_device: bool = False


class ChangePasswordRequest(StrictModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)
    confirm_password: str = Field(min_length=1, max_length=128)


class RedeemRecoveryRequest(StrictModel):
    recovery_code: str = Field(min_length=6, max_length=64)
    new_password: str = Field(min_length=1, max_length=128)
    confirm_password: str = Field(min_length=1, max_length=128)


class ReauthRequest(StrictModel):
    current_password: str = Field(min_length=1, max_length=128)


def _session_key() -> bytes:
    settings = get_settings()
    raw = settings.session_secret.get_secret_value().strip()
    if raw:
        key = raw.encode()
    else:
        key = settings.owner_token.get_secret_value().strip().encode()
    if len(key) < 32:
        raise HTTPException(
            503, "Configure SESSION_SECRET (at least 32 characters) in the server environment"
        )
    return key


def _bootstrap_key() -> bytes:
    settings = get_settings()
    raw = settings.bootstrap_secret.get_secret_value().strip()
    if not raw:
        raw = settings.owner_token.get_secret_value().strip()
    key = raw.encode()
    if len(key) < 16:
        raise HTTPException(
            503, "Configure BOOTSTRAP_SECRET or OWNER_TOKEN in the server environment"
        )
    return key


def digest(value: str) -> str:
    return hmac.digest(_session_key(), value.encode(), "sha256").hex()


def _require_csrf(request: Request) -> None:
    if request.method not in {"GET", "HEAD"} and request.headers.get("x-tirokors") != "1":
        raise HTTPException(403, "Missing X-TiroKors header")


def _is_https(request: Request) -> bool:
    settings = get_settings()
    if settings.cookie_secure is not None:
        return settings.cookie_secure
    proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    return request.url.scheme == "https" or proto == "https"


def _device_label(request: Request) -> str:
    ua = request.headers.get("user-agent", "")
    if not ua:
        return "Browser session"
    browser = "Browser"
    for name in ("Edg/", "Firefox/", "Chrome/", "Safari/", "curl/", "python"):
        if name in ua:
            browser = name.rstrip("/")
            if browser == "Edg":
                browser = "Edge"
            elif browser == "python":
                browser = "API client"
            break
    os_name = ""
    for token, label in (
        ("Windows", "Windows"),
        ("Mac OS X", "macOS"),
        ("Android", "Android"),
        ("iPhone", "iOS"),
        ("Linux", "Linux"),
    ):
        if token in ua:
            os_name = label
            break
    return f"{browser} on {os_name}" if os_name else browser


def validate_password(password: str, confirm_password: str | None = None) -> None:
    if confirm_password is not None and not secrets.compare_digest(
        password.encode(), confirm_password.encode()
    ):
        raise HTTPException(422, "Passwords do not match")
    if len(password) < 12:
        raise HTTPException(422, "Password must be at least 12 characters long")
    if len(password) > 128:
        raise HTTPException(422, "Password must be 128 characters or fewer")
    if not password.strip():
        raise HTTPException(422, "Password cannot be blank")
    if len(set(password)) < 4:
        raise HTTPException(422, "Password must contain at least 4 distinct characters")


def _generate_recovery_codes(count: int = 8) -> list[str]:
    codes: list[str] = []
    for _ in range(count):
        raw = "".join(secrets.choice(_RECOVERY_ALPHABET) for _ in range(12))
        codes.append(f"{raw[:4]}-{raw[4:8]}-{raw[8:12]}")
    return codes


def _normalize_recovery_code(code: str) -> str:
    cleaned = "".join(ch for ch in code.strip().upper() if ch.isalnum())
    if len(cleaned) == 12:
        return f"{cleaned[:4]}-{cleaned[4:8]}-{cleaned[8:12]}"
    return code.strip().upper()


def _cooldown_for_failures(failures: int) -> timedelta | None:
    if failures < 5:
        return None
    idx = min(failures - 5, len(_COOLDOWN_SECONDS) - 1)
    return timedelta(seconds=_COOLDOWN_SECONDS[idx])


def _check_cooldown(row: OwnerAuth, now: datetime) -> None:
    if row.cooldown_until and row.cooldown_until > now:
        remaining = max(1, int((row.cooldown_until - now).total_seconds()))
        raise HTTPException(
            429,
            "Too many authentication attempts. Try again shortly.",
            headers={"Retry-After": str(remaining)},
        )


def _verify_password(stored_hash: str, candidate: str) -> bool:
    try:
        return _PH.verify(stored_hash, candidate)
    except (VerifyMismatchError, InvalidHashError):
        return False


def _record_failure(db, row: OwnerAuth, now: datetime) -> None:
    row.failed_attempts += 1
    cooldown = _cooldown_for_failures(row.failed_attempts)
    if cooldown:
        row.cooldown_until = now + cooldown
    # Persist the counter before the caller raises HTTPException.
    db.commit()


def _reauthenticate(db, password: str) -> OwnerAuth:
    row = db.get(OwnerAuth, 1, with_for_update=True)
    if not row or not row.setup_completed:
        raise HTTPException(401, "Owner login required")
    now = datetime.now(UTC)
    _check_cooldown(row, now)
    if not _verify_password(row.password_hash, password):
        _record_failure(db, row, now)
        raise HTTPException(401, "Current password is incorrect")
    row.failed_attempts = 0
    row.cooldown_until = None
    return row


def _issue_session(
    db,
    request: Request,
    response: Response,
    *,
    remember_device: bool = False,
) -> OwnerSession:
    settings = get_settings()
    ttl = (
        timedelta(days=max(1, settings.remember_device_days))
        if remember_device
        else timedelta(hours=max(1, settings.session_ttl_hours))
    )
    now = datetime.now(UTC)
    token = secrets.token_urlsafe(32)
    sess = OwnerSession(
        digest=digest(token),
        expires_at=now + ttl,
        device_label=_device_label(request),
        remember_device=remember_device,
        created_at=now,
        last_seen_at=now,
    )
    db.execute(delete(OwnerSession).where(OwnerSession.expires_at <= func.now()))
    db.add(sess)
    db.flush()
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(ttl.total_seconds()),
        httponly=True,
        samesite="strict",
        secure=_is_https(request),
        path="/api",
    )
    return sess


def _require_owner_session(request: Request) -> tuple[OwnerAuth, OwnerSession]:
    _require_csrf(request)
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Owner login required")
    tok_digest = digest(token)
    now = datetime.now(UTC)
    with get_session_factory().begin() as db:
        auth_row = db.get(OwnerAuth, 1)
        if not auth_row or not auth_row.setup_completed:
            raise HTTPException(401, "Owner login required")
        sess = db.scalar(
            select(OwnerSession).where(
                OwnerSession.digest == tok_digest,
                OwnerSession.expires_at > func.now(),
            )
        )
        if not sess:
            raise HTTPException(401, "Owner login required")
        if sess.last_seen_at is None or (now - sess.last_seen_at) > timedelta(seconds=60):
            sess.last_seen_at = now
        db.expunge(auth_row)
        db.expunge(sess)
        return auth_row, sess


def require_owner(request: Request) -> None:
    _require_owner_session(request)


@router.get("/session")
def session_status(request: Request):
    with get_session_factory().begin() as db:
        auth_row = db.get(OwnerAuth, 1)
        initialized = bool(auth_row and auth_row.setup_completed)
        setup_pending_ack = bool(auth_row and not auth_row.setup_completed)
        migration_from_token = bool(
            not initialized
            and not get_settings().bootstrap_secret.get_secret_value().strip()
            and get_settings().owner_token.get_secret_value().strip()
        )
        token = request.cookies.get(COOKIE)
        if token and initialized:
            tok_digest = digest(token)
            sess = db.scalar(
                select(OwnerSession).where(
                    OwnerSession.digest == tok_digest,
                    OwnerSession.expires_at > func.now(),
                )
            )
            if sess:
                now = datetime.now(UTC)
                if sess.last_seen_at is None or (now - sess.last_seen_at) > timedelta(seconds=60):
                    sess.last_seen_at = now
                return {
                    "authenticated": True,
                    "initialized": True,
                    "setup_required": False,
                    "setup_pending_ack": False,
                    "migration_from_token": False,
                    "last_login_at": auth_row.last_login_at.isoformat()
                    if auth_row and auth_row.last_login_at
                    else None,
                    "session_id": str(sess.id),
                }
        return {
            "authenticated": False,
            "initialized": initialized,
            "setup_required": not initialized,
            "setup_pending_ack": setup_pending_ack,
            "migration_from_token": migration_from_token,
            "last_login_at": None,
            "session_id": None,
        }


@router.post("/setup")
def setup_owner(payload: SetupRequest, request: Request):
    global _BOOTSTRAP_FAILS, _BOOTSTRAP_COOLDOWN_UNTIL
    _require_csrf(request)
    _session_key()
    expected_bootstrap = _bootstrap_key()

    now = datetime.now(UTC)
    if _BOOTSTRAP_COOLDOWN_UNTIL and _BOOTSTRAP_COOLDOWN_UNTIL > now:
        remaining = max(1, int((_BOOTSTRAP_COOLDOWN_UNTIL - now).total_seconds()))
        raise HTTPException(
            429,
            "Too many setup attempts. Try again shortly.",
            headers={"Retry-After": str(remaining)},
        )

    if not hmac.compare_digest(expected_bootstrap, payload.bootstrap_secret.strip().encode()):
        _BOOTSTRAP_FAILS += 1
        cooldown = _cooldown_for_failures(_BOOTSTRAP_FAILS)
        if cooldown:
            _BOOTSTRAP_COOLDOWN_UNTIL = now + cooldown
        raise HTTPException(401, "Invalid setup secret")

    _BOOTSTRAP_FAILS = 0
    _BOOTSTRAP_COOLDOWN_UNTIL = None

    validate_password(payload.password, payload.confirm_password)
    ack_token = secrets.token_urlsafe(32)
    recovery_codes = _generate_recovery_codes()

    try:
        with get_session_factory().begin() as db:
            existing = db.get(OwnerAuth, 1, with_for_update=True)
            if existing is None:
                db.add(
                    OwnerAuth(
                        id=1,
                        password_hash=_PH.hash(payload.password),
                        setup_completed=False,
                        pending_ack_digest=digest(ack_token),
                        failed_attempts=0,
                        password_updated_at=now,
                        created_at=now,
                    )
                )
            else:
                if existing.setup_completed:
                    raise HTTPException(409, "Owner setup is already completed")
                # After a reload the browser has lost its one-time acknowledgement.
                # Require both original secrets before replacing unconfirmed codes.
                _check_cooldown(existing, now)
                if not _verify_password(existing.password_hash, payload.password):
                    _record_failure(db, existing, now)
                    raise HTTPException(401, "Enter the password you chose when setup began")
                existing.pending_ack_digest = digest(ack_token)
                existing.failed_attempts = 0
                existing.cooldown_until = None
            db.execute(delete(OwnerRecoveryCode))
            for code in recovery_codes:
                db.add(OwnerRecoveryCode(code_digest=digest(code), created_at=now))
    except IntegrityError as exc:
        raise HTTPException(
            409, "Owner setup is already completed or awaiting confirmation"
        ) from exc

    return {
        "setup_pending_ack": True,
        "ack_token": ack_token,
        "recovery_codes": recovery_codes,
    }


@router.post("/setup/acknowledge")
def acknowledge_setup(payload: SetupAcknowledgeRequest, request: Request, response: Response):
    _require_csrf(request)
    if not payload.acknowledged:
        raise HTTPException(422, "Confirm that you have saved your recovery codes")

    ack_digest = digest(payload.ack_token)
    now = datetime.now(UTC)
    with get_session_factory().begin() as db:
        auth_row = db.get(OwnerAuth, 1, with_for_update=True)
        if not auth_row:
            raise HTTPException(409, "Owner setup has not been started")
        if auth_row.setup_completed:
            raise HTTPException(409, "Owner setup is already completed")
        if not auth_row.pending_ack_digest or not hmac.compare_digest(
            auth_row.pending_ack_digest, ack_digest
        ):
            raise HTTPException(401, "Invalid setup acknowledgement token")

        # Legacy token sessions must never become valid after enrollment.
        db.execute(delete(OwnerSession))
        auth_row.setup_completed = True
        auth_row.pending_ack_digest = None
        auth_row.last_login_at = now
        sess = _issue_session(db, request, response, remember_device=payload.remember_device)
        return {
            "authenticated": True,
            "initialized": True,
            "session_id": str(sess.id),
        }


@router.post("/login")
def login(request: Request, response: Response, payload: LoginRequest | None = None):
    _require_csrf(request)
    _session_key()

    if request.headers.get("authorization", "").startswith("Bearer "):
        _verify_password(_DUMMY_HASH, "legacy-token-disabled")
        raise HTTPException(401, "Password authentication is required")

    if payload is None:
        raise HTTPException(422, "Password is required")

    now = datetime.now(UTC)
    with get_session_factory().begin() as db:
        auth_row = db.get(OwnerAuth, 1, with_for_update=True)
        if not auth_row or not auth_row.setup_completed:
            _verify_password(_DUMMY_HASH, payload.password)
            raise HTTPException(403, "Complete first-time owner setup before signing in")

        _check_cooldown(auth_row, now)

        if not _verify_password(auth_row.password_hash, payload.password):
            _record_failure(db, auth_row, now)
            raise HTTPException(401, "Invalid credentials")

        if _PH.check_needs_rehash(auth_row.password_hash):
            auth_row.password_hash = _PH.hash(payload.password)

        auth_row.failed_attempts = 0
        auth_row.cooldown_until = None
        auth_row.last_login_at = now

        # Rotate session if an older cookie was present
        old_cookie = request.cookies.get(COOKIE)
        if old_cookie:
            db.execute(delete(OwnerSession).where(OwnerSession.digest == digest(old_cookie)))

        sess = _issue_session(db, request, response, remember_device=payload.remember_device)
        return {
            "authenticated": True,
            "session_id": str(sess.id),
            "remember_device": payload.remember_device,
        }


@router.post("/logout")
def logout(request: Request, response: Response):
    _, sess = _require_owner_session(request)
    with get_session_factory().begin() as db:
        db.execute(delete(OwnerSession).where(OwnerSession.digest == sess.digest))
    response.delete_cookie(COOKIE, path="/api")
    return {"authenticated": False}


@router.post("/password/change")
def change_password(payload: ChangePasswordRequest, request: Request, response: Response):
    _, current_sess = _require_owner_session(request)
    validate_password(payload.new_password, payload.confirm_password)

    now = datetime.now(UTC)
    with get_session_factory().begin() as db:
        auth_row = _reauthenticate(db, payload.current_password)

        auth_row.password_hash = _PH.hash(payload.new_password)
        auth_row.password_updated_at = now
        auth_row.failed_attempts = 0
        auth_row.cooldown_until = None

        # Revoke all sessions (including rotating current session below)
        db.execute(delete(OwnerSession))
        new_sess = _issue_session(
            db, request, response, remember_device=current_sess.remember_device
        )
        return {"password_changed": True, "session_id": str(new_sess.id)}


@router.post("/recovery/redeem")
def redeem_recovery_code(payload: RedeemRecoveryRequest, request: Request, response: Response):
    _require_csrf(request)
    _session_key()
    validate_password(payload.new_password, payload.confirm_password)

    normalized = _normalize_recovery_code(payload.recovery_code)
    code_dig = digest(normalized)
    now = datetime.now(UTC)

    with get_session_factory().begin() as db:
        auth_row = db.get(OwnerAuth, 1, with_for_update=True)
        if not auth_row or not auth_row.setup_completed:
            raise HTTPException(403, "Owner account is not initialized")

        _check_cooldown(auth_row, now)

        rec = db.scalar(
            select(OwnerRecoveryCode)
            .where(
                OwnerRecoveryCode.code_digest == code_dig,
                OwnerRecoveryCode.used_at.is_(None),
            )
            .with_for_update()
        )
        if not rec:
            _record_failure(db, auth_row, now)
            raise HTTPException(401, "Invalid recovery code")

        rec.used_at = now
        auth_row.password_hash = _PH.hash(payload.new_password)
        auth_row.password_updated_at = now
        auth_row.failed_attempts = 0
        auth_row.cooldown_until = None
        auth_row.last_login_at = now

        db.execute(delete(OwnerSession))
        sess = _issue_session(db, request, response, remember_device=False)
        remaining = (
            db.scalar(
                select(func.count())
                .select_from(OwnerRecoveryCode)
                .where(OwnerRecoveryCode.used_at.is_(None))
            )
            or 0
        )
        return {
            "authenticated": True,
            "session_id": str(sess.id),
            "remaining_recovery_codes": remaining,
        }


@router.post("/recovery/regenerate")
def regenerate_recovery_codes(payload: ReauthRequest, request: Request):
    _require_owner_session(request)
    now = datetime.now(UTC)
    new_codes = _generate_recovery_codes()

    with get_session_factory().begin() as db:
        _reauthenticate(db, payload.current_password)
        db.execute(delete(OwnerRecoveryCode))
        for code in new_codes:
            db.add(OwnerRecoveryCode(code_digest=digest(code), created_at=now))

    return {"recovery_codes": new_codes}


@router.get("/sessions")
def list_sessions(request: Request):
    auth_row, current_sess = _require_owner_session(request)
    with get_session_factory().begin() as db:
        db.execute(delete(OwnerSession).where(OwnerSession.expires_at <= func.now()))
        rows = db.scalars(
            select(OwnerSession)
            .where(OwnerSession.expires_at > func.now())
            .order_by(OwnerSession.last_seen_at.desc())
        ).all()
        remaining_codes = (
            db.scalar(
                select(func.count())
                .select_from(OwnerRecoveryCode)
                .where(OwnerRecoveryCode.used_at.is_(None))
            )
            or 0
        )
        return {
            "last_login_at": auth_row.last_login_at.isoformat() if auth_row.last_login_at else None,
            "password_updated_at": auth_row.password_updated_at.isoformat()
            if auth_row.password_updated_at
            else None,
            "remaining_recovery_codes": remaining_codes,
            "sessions": [
                {
                    "id": str(row.id),
                    "is_current": row.digest == current_sess.digest,
                    "device": row.device_label or "Browser session",
                    "remember_device": row.remember_device,
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                    "last_seen_at": row.last_seen_at.isoformat() if row.last_seen_at else None,
                    "expires_at": row.expires_at.isoformat(),
                }
                for row in rows
            ],
        }


@router.delete("/sessions/{session_id}")
def revoke_session(session_id: Annotated[UUID, ...], request: Request):
    _, current_sess = _require_owner_session(request)
    if session_id == current_sess.id:
        raise HTTPException(400, "Use sign out to end your current session")
    with get_session_factory().begin() as db:
        deleted = db.execute(delete(OwnerSession).where(OwnerSession.id == session_id)).rowcount
        if not deleted:
            raise HTTPException(404, "Session not found")
    return {"revoked": True, "session_id": str(session_id)}


@router.post("/sessions/revoke-all")
def revoke_all_sessions(payload: ReauthRequest, request: Request, response: Response):
    _require_owner_session(request)
    with get_session_factory().begin() as db:
        _reauthenticate(db, payload.current_password)
        revoked = db.execute(delete(OwnerSession)).rowcount or 0
    response.delete_cookie(COOKIE, path="/api")
    return {"authenticated": False, "revoked_count": revoked}
