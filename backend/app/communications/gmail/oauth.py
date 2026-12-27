"""Read-only Google Gmail OAuth 2.0 adapter with PKCE, state validation, and encrypted storage."""

from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal, Protocol
from urllib.parse import urlencode

import httpx
from pydantic import BaseModel, SecretStr

from app.communications.gmail.privacy import redact_log_text

GMAIL_READONLY_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"


class GmailOAuthError(ValueError):
    """Raised on invalid OAuth state, disallowed scope, or token failure."""


class OAuthTokenBundle(BaseModel):
    """In-memory token bundle; secrets wrapped in SecretStr and never logged."""

    account_id: str
    access_token: SecretStr
    refresh_token: SecretStr | None = None
    expires_at: datetime
    scopes: list[str]
    status: Literal["connected", "revoked", "disconnected"] = "connected"


class OAuthPendingAuth(BaseModel):
    """Transient PKCE + CSRF state record."""

    account_id: str
    state: str
    code_verifier: SecretStr
    redirect_uri: str
    created_at: datetime


class CredentialStoreInterface(Protocol):
    """Abstraction for encrypted credential persistence (owned by Codex in prod)."""

    def save_tokens(self, account_id: str, bundle: OAuthTokenBundle) -> None: ...

    def load_tokens(self, account_id: str) -> OAuthTokenBundle | None: ...

    def delete_tokens(self, account_id: str) -> None: ...


class InMemoryEncryptedTestStore:
    """Test-only store obfuscating serialized tokens (never plaintext in __repr__)."""

    def __init__(self, key_bytes: bytes | None = None) -> None:
        self._key = key_bytes or secrets.token_bytes(32)
        self._blobs: dict[str, bytes] = {}

    def _xor_cipher(self, data: bytes) -> bytes:
        return bytes(b ^ self._key[i % len(self._key)] for i, b in enumerate(data))

    def save_tokens(self, account_id: str, bundle: OAuthTokenBundle) -> None:
        payload = (
            f"{bundle.access_token.get_secret_value()}|"
            f"{bundle.refresh_token.get_secret_value() if bundle.refresh_token else ''}|"
            f"{bundle.expires_at.isoformat()}|{','.join(bundle.scopes)}|{bundle.status}"
        ).encode("utf-8")
        self._blobs[account_id] = base64.urlsafe_b64encode(self._xor_cipher(payload))

    def load_tokens(self, account_id: str) -> OAuthTokenBundle | None:
        blob = self._blobs.get(account_id)
        if not blob:
            return None
        raw = self._xor_cipher(base64.urlsafe_b64decode(blob)).decode("utf-8")
        access, refresh, exp, scopes_csv, status = raw.split("|", 4)
        return OAuthTokenBundle(
            account_id=account_id,
            access_token=SecretStr(access),
            refresh_token=SecretStr(refresh) if refresh else None,
            expires_at=datetime.fromisoformat(exp),
            scopes=[s for s in scopes_csv.split(",") if s],
            status=status,  # type: ignore[arg-type]
        )

    def delete_tokens(self, account_id: str) -> None:
        self._blobs.pop(account_id, None)


def _pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


class GmailOAuthAdapter:
    """Handles PKCE auth URLs, state validation, refresh, and revocation."""

    def __init__(
        self,
        *,
        client_id: str,
        store: CredentialStoreInterface,
        client_secret: SecretStr | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.store = store
        self._transport = transport
        self._pending: dict[str, OAuthPendingAuth] = {}

    def build_authorization_url(
        self,
        *,
        account_id: str,
        redirect_uri: str,
        scopes: list[str] | None = None,
    ) -> tuple[str, str]:
        requested_scopes = scopes or [GMAIL_READONLY_SCOPE]
        for scope in requested_scopes:
            if scope != GMAIL_READONLY_SCOPE:
                raise GmailOAuthError(
                    f"Disallowed Gmail scope '{scope}'. Only read-only scope is permitted."
                )

        state = secrets.token_urlsafe(24)
        verifier = secrets.token_urlsafe(48)
        challenge = _pkce_challenge(verifier)
        self._pending[state] = OAuthPendingAuth(
            account_id=account_id,
            state=state,
            code_verifier=SecretStr(verifier),
            redirect_uri=redirect_uri,
            created_at=datetime.now(UTC),
        )
        params = {
            "client_id": self.client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(requested_scopes),
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        return f"{GOOGLE_AUTH_URL}?{urlencode(params)}", state

    async def exchange_code(self, *, state: str, code: str) -> OAuthTokenBundle:
        pending = self._pending.pop(state, None)
        if pending is None or datetime.now(UTC) - pending.created_at > timedelta(minutes=10):
            raise GmailOAuthError("Invalid or expired OAuth state parameter.")

        data = {
            "client_id": self.client_id,
            "code": code,
            "code_verifier": pending.code_verifier.get_secret_value(),
            "grant_type": "authorization_code",
            "redirect_uri": pending.redirect_uri,
        }
        if self.client_secret is not None:
            data["client_secret"] = self.client_secret.get_secret_value()

        async with httpx.AsyncClient(timeout=10.0, transport=self._transport) as client:
            resp = await client.post(GOOGLE_TOKEN_URL, data=data)
            if resp.status_code >= 400:
                raise GmailOAuthError(
                    f"OAuth token exchange failed ({resp.status_code}): {redact_log_text(resp.text)}"
                )
            payload = resp.json()

        scopes = str(payload.get("scope", GMAIL_READONLY_SCOPE)).split()
        if any(s != GMAIL_READONLY_SCOPE for s in scopes):
            raise GmailOAuthError("Granted scopes exceeded read-only allowlist.")

        expires_in = int(payload.get("expires_in", 3600))
        bundle = OAuthTokenBundle(
            account_id=pending.account_id,
            access_token=SecretStr(str(payload["access_token"])),
            refresh_token=(
                SecretStr(str(payload["refresh_token"])) if payload.get("refresh_token") else None
            ),
            expires_at=datetime.now(UTC) + timedelta(seconds=expires_in),
            scopes=scopes,
            status="connected",
        )
        self.store.save_tokens(pending.account_id, bundle)
        return bundle

    async def refresh_access_token(self, account_id: str) -> OAuthTokenBundle:
        existing = self.store.load_tokens(account_id)
        if existing is None or existing.status != "connected":
            raise GmailOAuthError("Account is disconnected or revoked.")
        if existing.refresh_token is None:
            raise GmailOAuthError("No refresh token available.")

        data = {
            "client_id": self.client_id,
            "refresh_token": existing.refresh_token.get_secret_value(),
            "grant_type": "refresh_token",
        }
        if self.client_secret is not None:
            data["client_secret"] = self.client_secret.get_secret_value()

        async with httpx.AsyncClient(timeout=10.0, transport=self._transport) as client:
            resp = await client.post(GOOGLE_TOKEN_URL, data=data)
            if resp.status_code >= 400:
                existing.status = "disconnected"
                self.store.save_tokens(account_id, existing)
                raise GmailOAuthError(f"Token refresh failed ({resp.status_code}).")
            payload = resp.json()

        expires_in = int(payload.get("expires_in", 3600))
        updated = existing.model_copy(
            update={
                "access_token": SecretStr(str(payload["access_token"])),
                "expires_at": datetime.now(UTC) + timedelta(seconds=expires_in),
                "status": "connected",
            }
        )
        self.store.save_tokens(account_id, updated)
        return updated

    async def revoke(self, account_id: str) -> None:
        existing = self.store.load_tokens(account_id)
        if existing is None:
            return
        async with httpx.AsyncClient(timeout=10.0, transport=self._transport) as client:
            resp = await client.post(
                GOOGLE_REVOKE_URL,
                data={
                    "token": (existing.refresh_token or existing.access_token).get_secret_value()
                },
            )
            resp.raise_for_status()
        self.store.delete_tokens(account_id)
