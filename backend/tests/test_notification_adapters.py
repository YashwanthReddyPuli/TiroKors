"""Tests for Telegram, SMTP, In-App adapters, IST quiet hours, intervals, and digests."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage

import httpx
from pydantic import SecretStr

from app.communications.notifications import (
    ChannelPreferences,
    InAppNotificationAdapter,
    NotificationDispatcher,
    NotificationEvent,
    NotificationSuitePreferences,
    SMTPEmailAdapter,
    TelegramBotAdapter,
    build_daily_digest,
    is_in_quiet_hours,
)


class _FakeSMTP:
    def __init__(self, *, fail: bool = False) -> None:
        self.sent: list[EmailMessage] = []
        self.fail = fail

    def send_message(self, msg: EmailMessage) -> None:
        if self.fail:
            raise RuntimeError("SMTP auth failed password=supersecret")
        self.sent.append(msg)

    def quit(self) -> None:
        return None


def test_external_transports_default_disabled_and_handle_disconnected():
    async def _run() -> None:
        tg_default = TelegramBotAdapter()
        smtp_default = SMTPEmailAdapter()
        assert tg_default.enabled is False
        assert smtp_default.enabled is False

        ev = NotificationEvent(
            event_type="offer_received",
            idempotency_key="offer:1",
            title="Offer",
            body="Offer received",
            created_at=datetime.now(UTC),
        )
        assert (await tg_default.send_event(ev)).status == "skipped_disabled"
        assert (await smtp_default.send_event(ev)).status == "skipped_disabled"

        tg_disconn = TelegramBotAdapter(enabled=True)
        assert (await tg_disconn.send_event(ev)).status == "disconnected"

    asyncio.run(_run())


def test_telegram_retry_rate_limit_and_error_redaction():
    async def _run() -> None:
        calls = {"n": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            if calls["n"] == 1:
                return httpx.Response(429, json={"parameters": {"retry_after": 0.01}})
            return httpx.Response(200, json={"ok": True})

        tg = TelegramBotAdapter(
            bot_token=SecretStr("123456:ABC-SecretToken"),
            chat_id="99999",
            enabled=True,
            transport=httpx.MockTransport(handler),
        )
        ev = NotificationEvent(
            event_type="interview_scheduled",
            idempotency_key="int:1",
            title="Interview Scheduled",
            body="Round 1 tomorrow",
            created_at=datetime.now(UTC),
        )
        receipt = await tg.send_event(ev)
        assert receipt.status == "delivered"
        assert receipt.attempts == 2

        # Error redaction hides bot token
        tg_err = TelegramBotAdapter(
            bot_token=SecretStr("123456:ABC-SecretToken"),
            chat_id="99999",
            enabled=True,
            max_retries=0,
            transport=httpx.MockTransport(
                lambda r: httpx.Response(401, text="Unauthorized bot123456:ABC-SecretToken")
            ),
        )
        err_rec = await tg_err.send_event(ev)
        assert err_rec.status == "failed"
        assert "ABC-SecretToken" not in (err_rec.redacted_error or "")

    asyncio.run(_run())


def test_smtp_fake_client_and_error_redaction():
    async def _run() -> None:
        fake = _FakeSMTP()
        smtp = SMTPEmailAdapter(
            host="smtp.example.local",
            sender="alerts@tirokors.local",
            recipient="owner@tirokors.local",
            enabled=True,
            client_factory=lambda: fake,
        )
        ev = NotificationEvent(
            event_type="follow_up_due",
            idempotency_key="fu:1",
            title="Follow-up due",
            body="7 days since applying.",
            created_at=datetime.now(UTC),
        )
        rec = await smtp.send_event(ev)
        assert rec.status == "delivered"
        assert len(fake.sent) == 1

        smtp_fail = SMTPEmailAdapter(
            host="smtp.example.local",
            sender="alerts@tirokors.local",
            recipient="owner@tirokors.local",
            enabled=True,
            max_retries=0,
            client_factory=lambda: _FakeSMTP(fail=True),
        )
        fail_rec = await smtp_fail.send_event(ev)
        assert fail_rec.status == "failed"
        assert "supersecret" not in (fail_rec.redacted_error or "")

    asyncio.run(_run())


def test_quiet_hours_ist_deduplication_intervals_and_daily_digest():
    async def _run() -> None:
        # 2026-12-27 17:30 UTC == 2026-12-27 23:00 IST (inside 22..7 quiet hours)
        night_utc = datetime(2026, 12, 27, 17, 30, tzinfo=UTC)
        # 2026-12-27 04:30 UTC == 2026-12-27 10:00 IST (outside 22..7 quiet hours)
        day_utc = datetime(2026, 12, 27, 4, 30, tzinfo=UTC)

        in_app = InAppNotificationAdapter(enabled=True)
        dispatcher = NotificationDispatcher([in_app])

        prefs = NotificationSuitePreferences(
            in_app=ChannelPreferences(
                enabled=True,
                quiet_hours_start_hour=22,
                quiet_hours_end_hour=7,
                reminder_interval_hours=12,
            )
        )
        assert is_in_quiet_hours(night_utc, prefs.in_app) is True
        assert is_in_quiet_hours(day_utc, prefs.in_app) is False

        digest = build_daily_digest(
            new_matches=4,
            high_compatibility=2,
            approaching_deadlines=1,
            interviews_upcoming=1,
            pending_reviews=2,
            follow_ups_due=1,
            connector_failures=0,
            now=day_utc,
        )

        # Quiet hours blocks delivery
        r_night = await dispatcher.dispatch(digest, prefs, now=night_utc)
        assert r_night[0].status == "skipped_quiet_hours"

        # Daytime delivers
        r_day = await dispatcher.dispatch(digest, prefs, now=day_utc)
        assert r_day[0].status == "delivered"

        # Duplicate idempotency key skipped
        r_dup = await dispatcher.dispatch(digest, prefs, now=day_utc)
        assert r_dup[0].status == "skipped_duplicate"

        # Reminder interval enforced
        rem1 = NotificationEvent(
            event_type="interview_reminder",
            idempotency_key="rem:1",
            title="Interview soon",
            body="In 24h",
            created_at=day_utc,
            reminder_group_key="app-1-interview",
        )
        rem2 = rem1.model_copy(update={"idempotency_key": "rem:2", "created_at": day_utc + timedelta(hours=2)})
        assert (await dispatcher.dispatch(rem1, prefs, now=day_utc))[0].status == "delivered"
        assert (await dispatcher.dispatch(rem2, prefs, now=day_utc + timedelta(hours=2)))[0].status == "skipped_interval"
        assert len(in_app.list_unread()) == 2

    asyncio.run(_run())
