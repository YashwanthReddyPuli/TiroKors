"""Incremental Gmail mail synchronization with bounded initial sync and cursor recovery."""

from __future__ import annotations

import asyncio
import base64
from datetime import UTC, datetime

import httpx
from pydantic import BaseModel, Field

from app.communications.gmail.oauth import CredentialStoreInterface, GmailOAuthAdapter
from app.communications.gmail.privacy import MAX_SNIPPET_CHARS, minimize_email_text
from app.communications.schemas import GmailMessage

GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1/users/me"


class GmailSyncState(BaseModel):
    account_id: str
    history_id: str | None = None
    seen_message_ids: set[str] = Field(default_factory=set)


class GmailSyncResult(BaseModel):
    account_id: str
    messages: list[GmailMessage] = Field(default_factory=list)
    new_history_id: str | None = None
    cursor_reset: bool = False
    pages_fetched: int = 0
    duplicates_skipped: int = 0


class GmailSyncAdapter:
    """Read-only Gmail REST client supporting bounded initial sync and historyId incremental sync."""

    def __init__(
        self,
        *,
        oauth: GmailOAuthAdapter,
        store: CredentialStoreInterface,
        transport: httpx.AsyncBaseTransport | None = None,
        max_retries: int = 2,
    ) -> None:
        self.oauth = oauth
        self.store = store
        self._transport = transport
        self.max_retries = max_retries

    async def _auth_headers(self, account_id: str) -> dict[str, str]:
        bundle = self.store.load_tokens(account_id)
        if bundle is None or bundle.status != "connected":
            raise RuntimeError(f"Gmail account '{account_id}' is not connected.")
        if bundle.expires_at <= datetime.now(UTC):
            bundle = await self.oauth.refresh_access_token(account_id)
        return {"Authorization": f"Bearer {bundle.access_token.get_secret_value()}"}

    async def _get_json(
        self, client: httpx.AsyncClient, url: str, headers: dict[str, str]
    ) -> httpx.Response:
        for attempt in range(self.max_retries + 1):
            resp = await client.get(url, headers=headers)
            if resp.status_code == 429 and attempt < self.max_retries:
                retry_after = float(resp.headers.get("Retry-After", "0.5"))
                await asyncio.sleep(min(retry_after, 3.0))
                continue
            if resp.status_code >= 500 and attempt < self.max_retries:
                await asyncio.sleep(0.2 * (2**attempt))
                continue
            return resp
        return resp

    async def _fetch_message(
        self, client: httpx.AsyncClient, msg_id: str, headers: dict[str, str]
    ) -> GmailMessage | None:
        resp = await self._get_json(
            client, f"{GMAIL_API_BASE}/messages/{msg_id}?format=full", headers
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        data = resp.json()
        payload = data.get("payload", {})
        hdrs = {
            str(h.get("name", "")).lower(): str(h.get("value", ""))
            for h in payload.get("headers", [])
            if isinstance(h, dict)
        }
        raw_body = ""
        body_data = payload.get("body", {}).get("data")
        if isinstance(body_data, str) and body_data:
            raw_body = base64.urlsafe_b64decode(body_data + "==").decode("utf-8", errors="ignore")

        internal_ms = int(data.get("internalDate", 0))
        received_at = (
            datetime.fromtimestamp(internal_ms / 1000.0, tz=UTC)
            if internal_ms > 0
            else datetime.now(UTC)
        )
        return GmailMessage(
            message_id=str(data["id"]),
            thread_id=str(data.get("threadId", data["id"])),
            sender=hdrs.get("from", "unknown@example.com"),
            subject=hdrs.get("subject", "(No subject)"),
            snippet=minimize_email_text(str(data.get("snippet", "")), max_chars=MAX_SNIPPET_CHARS),
            body_text=minimize_email_text(raw_body),
            received_at=received_at,
        )

    async def sync_account(
        self,
        state: GmailSyncState,
        *,
        max_initial_messages: int = 50,
        max_pages: int = 5,
    ) -> GmailSyncResult:
        headers = await self._auth_headers(state.account_id)
        cursor_reset = False
        candidate_ids: list[str] = []
        pages = 0
        latest_history_id = state.history_id

        async with httpx.AsyncClient(timeout=10.0, transport=self._transport) as client:
            if state.history_id:
                page_token: str | None = None
                for _ in range(max_pages):
                    url = f"{GMAIL_API_BASE}/history?startHistoryId={state.history_id}&historyTypes=messageAdded"
                    if page_token:
                        url += f"&pageToken={page_token}"
                    resp = await self._get_json(client, url, headers)
                    if resp.status_code == 404:
                        # Expired historyId cursor -> fall back to bounded initial sync
                        cursor_reset = True
                        state.history_id = None
                        candidate_ids.clear()
                        break
                    resp.raise_for_status()
                    pages += 1
                    body = resp.json()
                    if body.get("nextPageToken") and body.get("history"):
                        latest_history_id = str(body["history"][-1]["id"])
                    elif body.get("historyId"):
                        latest_history_id = str(body["historyId"])
                    for hist in body.get("history", []):
                        for added in hist.get("messagesAdded", []):
                            msg_obj = added.get("message", {})
                            if msg_obj.get("id"):
                                candidate_ids.append(str(msg_obj["id"]))
                    page_token = body.get("nextPageToken")
                    if not page_token:
                        break

            if not state.history_id:
                profile = await self._get_json(client, f"{GMAIL_API_BASE}/profile", headers)
                profile.raise_for_status()
                latest_history_id = str(profile.json()["historyId"])
                page_token = None
                for _ in range(max_pages):
                    remaining = max_initial_messages - len(candidate_ids)
                    if remaining <= 0:
                        break
                    url = f"{GMAIL_API_BASE}/messages?maxResults={min(remaining, 100)}"
                    if page_token:
                        url += f"&pageToken={page_token}"
                    resp = await self._get_json(client, url, headers)
                    resp.raise_for_status()
                    pages += 1
                    body = resp.json()
                    for item in body.get("messages", []):
                        if item.get("id"):
                            candidate_ids.append(str(item["id"]))
                    page_token = body.get("nextPageToken")
                    if not page_token:
                        break

            messages: list[GmailMessage] = []
            duplicates_skipped = 0
            for mid in candidate_ids:
                if mid in state.seen_message_ids:
                    duplicates_skipped += 1
                    continue
                msg = await self._fetch_message(client, mid, headers)
                if msg is not None:
                    state.seen_message_ids.add(mid)
                    messages.append(msg)

        state.history_id = latest_history_id
        return GmailSyncResult(
            account_id=state.account_id,
            messages=messages,
            new_history_id=latest_history_id,
            cursor_reset=cursor_reset,
            pages_fetched=pages,
            duplicates_skipped=duplicates_skipped,
        )
