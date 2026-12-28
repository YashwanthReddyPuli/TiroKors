"""Opt-in owner delivery. Reserve before network I/O to avoid automatic replay."""

import asyncio
import os
import smtplib
import ssl
from datetime import UTC, datetime, timedelta

from pydantic import SecretStr
from sqlalchemy import select, text

from app.api.v1.core import read_preferences
from app.communications.live import notice, sync
from app.communications.notifications.adapters import SMTPEmailAdapter, TelegramBotAdapter
from app.communications.notifications.scheduler import IST, is_in_quiet_hours
from app.communications.notifications.schemas import ChannelPreferences, NotificationEvent
from app.core.database import get_session_factory
from app.core.worker_status import configuration, smtp_port
from app.models import Application, Notice


def smtp():
    port = smtp_port()
    if port is None:
        raise ValueError("SMTP_PORT must be 465 or 587")
    context = ssl.create_default_context()
    host = os.environ["SMTP_HOST"]
    conn = (
        smtplib.SMTP(host, port, timeout=10)
        if port == 587
        else smtplib.SMTP_SSL(host, port, timeout=10, context=context)
    )
    try:
        if port == 587:
            conn.starttls(context=context)
        conn.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
    except Exception:
        conn.close()
        raise
    return conn


def adapters():
    return {
        "telegram": TelegramBotAdapter(
            bot_token=SecretStr(os.getenv("TELEGRAM_BOT_TOKEN", "")),
            chat_id=os.getenv("TELEGRAM_CHAT_ID"),
            enabled=True,
            max_retries=0,
        ),
        "email": SMTPEmailAdapter(
            host=os.getenv("SMTP_HOST"),
            port=smtp_port() or 465,
            sender=os.getenv("SMTP_USER"),
            recipient=os.getenv("OWNER_EMAIL"),
            client_factory=smtp if configuration()["email"] else None,
            enabled=True,
            max_retries=0,
        ),
    }


def reminders(now):
    with get_session_factory().begin() as db:
        for row in db.scalars(
            select(Application).where(Application.status.in_(["interview", "applied"]))
        ):
            if row.follow_up_at and row.follow_up_at <= now:
                notice(
                    db,
                    f"due:{row.id}:{row.follow_up_at.isoformat()}",
                    f"Follow-up due · {row.packet['company']}",
                )
            if (
                row.status == "interview"
                and row.interview_at
                and now < row.interview_at <= now + timedelta(days=1)
            ):
                notice(
                    db,
                    f"interview:{row.id}:{row.interview_at.isoformat()}",
                    f"Interview within 24 hours · {row.packet['company']}",
                )


def delivery_due(now, prefs, *, private_match=False):
    quiet = ChannelPreferences(
        quiet_hours_start_hour=prefs.quiet_start, quiet_hours_end_hour=prefs.quiet_end
    )
    if is_in_quiet_hours(now, quiet):
        return False
    if private_match or not prefs.digest:
        return True
    local = now.astimezone(IST)
    scheduled = local.replace(hour=prefs.digest_hour, minute=0, second=0, microsecond=0)
    hour = prefs.quiet_end if is_in_quiet_hours(scheduled, quiet) else prefs.digest_hour
    return local.hour == hour


async def deliver(now):
    prefs = read_preferences().notifications
    local = now.astimezone(IST)
    if not delivery_due(now, prefs):
        return
    for channel, adapter in adapters().items():
        if not getattr(prefs, channel) or not adapter.connected:
            continue
        with get_session_factory().begin() as db:
            if prefs.digest:
                db.execute(text("SELECT pg_advisory_xact_lock(74007)"))
                marker = "digest:" + channel + ":" + local.date().isoformat()
                if db.get(Notice, marker):
                    continue
            rows = [
                r
                for r in db.scalars(
                    select(Notice)
                    .where(
                        Notice.created_at >= now - timedelta(days=1),
                        ~Notice.key.startswith("digest:"),
                        ~Notice.key.startswith("match:"),
                        ~Notice.key.startswith("search:"),
                    )
                    .with_for_update(skip_locked=True)
                )
                if channel not in r.delivery
            ]
            if not rows:
                continue
            if prefs.digest:
                notice(db, marker, "Daily digest reserved")
            keys = [r.key for r in rows]
            for r in rows:
                r.delivery = {**r.delivery, channel: "outcome_unknown"}
        event = NotificationEvent(
            event_type="application_status_change",
            idempotency_key=keys[0],
            title="TiroKors",
            body=f"{len(keys)} new updates. Open your local dashboard to review.",
            created_at=now,
        )
        receipt = await adapter.send_event(event)
        with get_session_factory().begin() as db:
            for r in db.scalars(select(Notice).where(Notice.key.in_(keys)).with_for_update()):
                r.delivery = {**r.delivery, channel: receipt.status}


async def tick():
    now = datetime.now(UTC)
    reminders(now)
    try:
        async with asyncio.timeout(45):
            await sync()
    except Exception:
        with get_session_factory().begin() as db:
            notice(
                db,
                "sync-error:" + now.date().isoformat(),
                "Gmail sync failed. Check the connection in Settings.",
            )
    from app.communications.job_mail import sync_jobs
    from app.shortlist import refresh_matches

    try:
        async with asyncio.timeout(45):
            await sync_jobs()
    except Exception:
        with get_session_factory().begin() as db:
            notice(
                db,
                "job-mail-error:" + now.date().isoformat(),
                "Job import paused. Check Gmail and the TiroKors/Jobs label.",
            )
    try:
        now = datetime.now(UTC)
        telegram = adapters()["telegram"]
        chat = os.getenv("TELEGRAM_CHAT_ID", "")
        send = (
            telegram.connected
            and chat.isascii()
            and chat.isdigit()
            and int(chat) > 0
            and delivery_due(now, read_preferences().notifications, private_match=True)
        )
        for key, title, body in refresh_matches(now, send):
            event = NotificationEvent(
                event_type="high_compatibility_opportunity",
                idempotency_key=key,
                title=title,
                body=body,
                created_at=now,
            )
            receipt = await telegram.send_event(event)
            with get_session_factory().begin() as db:
                row = db.get(Notice, key, with_for_update=True)
                if row:
                    row.delivery = {"telegram": receipt.status}
    except Exception:
        with get_session_factory().begin() as db:
            notice(
                db,
                "match-error:" + now.date().isoformat(),
                "Shortlist update interrupted. Check worker health.",
            )
    await deliver(datetime.now(UTC))
