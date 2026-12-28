"""Telegram Bot API, SMTP email, and In-App notification adapters."""

from __future__ import annotations

import asyncio
import re
import uuid
from email.message import EmailMessage
from typing import Callable, Protocol

import httpx
from pydantic import SecretStr

from app.communications.notifications.schemas import (
    ChannelName,
    DeliveryReceipt,
    InAppNotificationRecord,
    NotificationEvent,
)

_TOKEN_REDACT_RE = re.compile(r"(bot[0-9]+:[A-Za-z0-9_-]+|password\s*[:=]\s*\S+)", re.IGNORECASE)


def redact_delivery_error(text: str) -> str:
    return _TOKEN_REDACT_RE.sub("[REDACTED]", text)


class AsyncNotificationAdapter(Protocol):
    channel: ChannelName
    enabled: bool
    connected: bool

    async def send_event(self, event: NotificationEvent) -> DeliveryReceipt: ...


class TelegramBotAdapter:
    """Telegram Bot API adapter (defaults to disabled; injectable transport for tests)."""

    channel: ChannelName = "telegram"

    def __init__(
        self,
        *,
        bot_token: SecretStr | None = None,
        chat_id: str | None = None,
        enabled: bool = False,
        max_retries: int = 2,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.enabled = enabled
        self.max_retries = max_retries
        self._transport = transport

    @property
    def connected(self) -> bool:
        return bool(self.bot_token and self.bot_token.get_secret_value() and self.chat_id)

    async def send_event(self, event: NotificationEvent) -> DeliveryReceipt:
        if not self.enabled:
            return DeliveryReceipt(
                channel=self.channel,
                idempotency_key=event.idempotency_key,
                status="skipped_disabled",
            )
        if not self.connected:
            return DeliveryReceipt(
                channel=self.channel,
                idempotency_key=event.idempotency_key,
                status="disconnected",
                redacted_error="Telegram bot_token or chat_id not configured.",
            )

        assert self.bot_token is not None
        url = f"https://api.telegram.org/bot{self.bot_token.get_secret_value()}/sendMessage"
        payload = {"chat_id": self.chat_id, "text": f"{event.title}\n\n{event.body}"}
        if event.event_type == "high_compatibility_opportunity":
            payload["link_preview_options"] = {"is_disabled": True}
        attempts = 0

        async with httpx.AsyncClient(timeout=10.0, transport=self._transport) as client:
            for attempt in range(self.max_retries + 1):
                attempts += 1
                try:
                    resp = await client.post(url, json=payload)
                    if resp.status_code == 429 and attempt < self.max_retries:
                        retry_after = 0.05
                        try:
                            retry_after = float(
                                resp.json().get("parameters", {}).get("retry_after", 0.05)
                            )
                        except Exception:
                            pass
                        await asyncio.sleep(min(retry_after, 3.0))
                        continue
                    if resp.status_code >= 500 and attempt < self.max_retries:
                        await asyncio.sleep(0.1 * (2**attempt))
                        continue
                    try:
                        accepted = resp.status_code == 200 and resp.json().get("ok") is True
                    except (ValueError, AttributeError):
                        accepted = False
                    if not accepted:
                        return DeliveryReceipt(
                            channel=self.channel,
                            idempotency_key=event.idempotency_key,
                            status="failed",
                            attempts=attempts,
                            redacted_error=redact_delivery_error(
                                f"Telegram HTTP {resp.status_code}"
                            ),
                        )
                    return DeliveryReceipt(
                        channel=self.channel,
                        idempotency_key=event.idempotency_key,
                        status="delivered",
                        attempts=attempts,
                        delivered_at=event.created_at,
                    )
                except httpx.HTTPError as exc:
                    if attempt < self.max_retries:
                        await asyncio.sleep(0.1 * (2**attempt))
                        continue
                    return DeliveryReceipt(
                        channel=self.channel,
                        idempotency_key=event.idempotency_key,
                        status="failed",
                        attempts=attempts,
                        redacted_error=redact_delivery_error(str(exc)),
                    )

        return DeliveryReceipt(
            channel=self.channel,
            idempotency_key=event.idempotency_key,
            status="failed",
            attempts=attempts,
            redacted_error="Exhausted retries.",
        )


class SMTPClientProtocol(Protocol):
    def send_message(self, msg: EmailMessage) -> object: ...
    def quit(self) -> object: ...


class SMTPEmailAdapter:
    """Owner-only SMTP notification adapter (defaults to disabled; fake client in tests)."""

    channel: ChannelName = "email"

    def __init__(
        self,
        *,
        host: str | None = None,
        port: int = 587,
        sender: str | None = None,
        recipient: str | None = None,
        username: str | None = None,
        password: SecretStr | None = None,
        enabled: bool = False,
        max_retries: int = 1,
        client_factory: Callable[[], SMTPClientProtocol] | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self.sender = sender
        self.recipient = recipient
        self.username = username
        self.password = password
        self.enabled = enabled
        self.max_retries = max_retries
        self._client_factory = client_factory

    @property
    def connected(self) -> bool:
        return bool(self.host and self.sender and self.recipient and self._client_factory)

    async def send_event(self, event: NotificationEvent) -> DeliveryReceipt:
        if not self.enabled:
            return DeliveryReceipt(
                channel=self.channel,
                idempotency_key=event.idempotency_key,
                status="skipped_disabled",
            )
        if not self.connected or self._client_factory is None:
            return DeliveryReceipt(
                channel=self.channel,
                idempotency_key=event.idempotency_key,
                status="disconnected",
                redacted_error="SMTP host, sender, recipient, or client factory not configured.",
            )

        msg = EmailMessage()
        msg["Subject"] = event.title
        msg["From"] = self.sender
        msg["To"] = self.recipient
        msg.set_content(event.body)

        attempts = 0
        for attempt in range(self.max_retries + 1):
            attempts += 1
            try:
                client = self._client_factory()
                client.send_message(msg)
                client.quit()
                return DeliveryReceipt(
                    channel=self.channel,
                    idempotency_key=event.idempotency_key,
                    status="delivered",
                    attempts=attempts,
                    delivered_at=event.created_at,
                )
            except Exception as exc:
                if attempt < self.max_retries:
                    continue
                return DeliveryReceipt(
                    channel=self.channel,
                    idempotency_key=event.idempotency_key,
                    status="failed",
                    attempts=attempts,
                    redacted_error=redact_delivery_error(str(exc)),
                )

        return DeliveryReceipt(
            channel=self.channel,
            idempotency_key=event.idempotency_key,
            status="failed",
            attempts=attempts,
            redacted_error="SMTP delivery failed.",
        )


class InAppNotificationAdapter:
    """In-app dashboard notification adapter."""

    channel: ChannelName = "in_app"
    connected: bool = True

    def __init__(self, *, enabled: bool = True) -> None:
        self.enabled = enabled
        self.records: list[InAppNotificationRecord] = []

    async def send_event(self, event: NotificationEvent) -> DeliveryReceipt:
        if not self.enabled:
            return DeliveryReceipt(
                channel=self.channel,
                idempotency_key=event.idempotency_key,
                status="skipped_disabled",
            )
        self.records.append(
            InAppNotificationRecord(
                id=str(uuid.uuid4()),
                event_type=event.event_type,
                idempotency_key=event.idempotency_key,
                title=event.title,
                body=event.body,
                created_at=event.created_at,
            )
        )
        return DeliveryReceipt(
            channel=self.channel,
            idempotency_key=event.idempotency_key,
            status="delivered",
            attempts=1,
            delivered_at=event.created_at,
        )

    def mark_read(self, notification_id: str) -> bool:
        for rec in self.records:
            if rec.id == notification_id:
                rec.read = True
                return True
        return False

    def list_unread(self) -> list[InAppNotificationRecord]:
        return [r for r in self.records if not r.read]
