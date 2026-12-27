"""Notification dispatcher with Asia/Kolkata quiet hours, intervals, dedupe, and daily digest."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from app.communications.notifications.adapters import AsyncNotificationAdapter
from app.communications.notifications.schemas import (
    ChannelName,
    ChannelPreferences,
    DeliveryReceipt,
    NotificationEvent,
    NotificationSuitePreferences,
)

IST = ZoneInfo("Asia/Kolkata")


def is_in_quiet_hours(now: datetime, prefs: ChannelPreferences) -> bool:
    """Evaluate quiet hours in Asia/Kolkata (supports overnight windows like 22 -> 7)."""
    start = prefs.quiet_hours_start_hour
    end = prefs.quiet_hours_end_hour
    if start is None or end is None or start == end:
        return False
    ist_dt = (now.replace(tzinfo=UTC) if now.tzinfo is None else now).astimezone(IST)
    hour = ist_dt.hour
    if start < end:
        return start <= hour < end
    return hour >= start or hour < end


class NotificationDispatcher:
    """Routes events to adapters enforcing preferences, quiet hours, intervals, and idempotency."""

    def __init__(self, adapters: list[AsyncNotificationAdapter]) -> None:
        self.adapters: dict[ChannelName, AsyncNotificationAdapter] = {
            a.channel: a for a in adapters
        }
        self._delivered_keys: set[tuple[ChannelName, str]] = set()
        self._last_reminder_at: dict[tuple[ChannelName, str], datetime] = {}

    async def dispatch(
        self,
        event: NotificationEvent,
        preferences: NotificationSuitePreferences,
        *,
        now: datetime | None = None,
    ) -> list[DeliveryReceipt]:
        current = now or datetime.now(UTC)
        pref_map: dict[ChannelName, ChannelPreferences] = {
            "telegram": preferences.telegram,
            "email": preferences.email,
            "in_app": preferences.in_app,
        }
        receipts: list[DeliveryReceipt] = []

        for channel, adapter in self.adapters.items():
            chan_pref = pref_map[channel]
            if not chan_pref.enabled or not adapter.enabled:
                receipts.append(
                    DeliveryReceipt(
                        channel=channel,
                        idempotency_key=event.idempotency_key,
                        status="skipped_disabled",
                    )
                )
                continue

            if chan_pref.enabled_events is not None and event.event_type not in chan_pref.enabled_events:
                receipts.append(
                    DeliveryReceipt(
                        channel=channel,
                        idempotency_key=event.idempotency_key,
                        status="skipped_event_filtered",
                    )
                )
                continue

            if is_in_quiet_hours(current, chan_pref):
                receipts.append(
                    DeliveryReceipt(
                        channel=channel,
                        idempotency_key=event.idempotency_key,
                        status="skipped_quiet_hours",
                    )
                )
                continue

            dedupe_key = (channel, event.idempotency_key)
            if dedupe_key in self._delivered_keys:
                receipts.append(
                    DeliveryReceipt(
                        channel=channel,
                        idempotency_key=event.idempotency_key,
                        status="skipped_duplicate",
                    )
                )
                continue

            if event.reminder_group_key:
                grp_key = (channel, event.reminder_group_key)
                last_sent = self._last_reminder_at.get(grp_key)
                if last_sent and current - last_sent < timedelta(hours=chan_pref.reminder_interval_hours):
                    receipts.append(
                        DeliveryReceipt(
                            channel=channel,
                            idempotency_key=event.idempotency_key,
                            status="skipped_interval",
                        )
                    )
                    continue

            receipt = await adapter.send_event(event)
            if receipt.status == "delivered":
                self._delivered_keys.add(dedupe_key)
                if event.reminder_group_key:
                    self._last_reminder_at[(channel, event.reminder_group_key)] = current
            receipts.append(receipt)

        return receipts


def build_daily_digest(
    *,
    new_matches: int,
    high_compatibility: int,
    approaching_deadlines: int,
    interviews_upcoming: int,
    pending_reviews: int,
    follow_ups_due: int,
    connector_failures: int,
    now: datetime | None = None,
) -> NotificationEvent:
    """Build an Asia/Kolkata daily digest NotificationEvent with deterministic idempotency_key."""
    current = now or datetime.now(UTC)
    ist_date = (current.replace(tzinfo=UTC) if current.tzinfo is None else current).astimezone(IST).date().isoformat()
    body = (
        f"New matching internships: {new_matches}\n"
        f"High-compatibility opportunities: {high_compatibility}\n"
        f"Approaching deadlines: {approaching_deadlines}\n"
        f"Upcoming interviews: {interviews_upcoming}\n"
        f"Pending reviews: {pending_reviews}\n"
        f"Follow-ups due: {follow_ups_due}\n"
        f"Connector failures: {connector_failures}"
    )
    return NotificationEvent(
        event_type="new_matching_internship",
        idempotency_key=f"daily-digest:{ist_date}",
        title=f"TiroKors Daily Digest ({ist_date} IST)",
        body=body,
        created_at=current,
    )
