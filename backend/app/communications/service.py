"""Communications service: Gmail event correlation, alert deduplication, reminders, and digests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.communications.classifier import classify_gmail_message
from app.communications.schemas import (
    ApplicationRef,
    ClassificationResult,
    FollowUpReminder,
    GmailMessage,
    NotificationChannel,
    NotificationPayload,
    NotificationPreferences,
    ReviewQueueItem,
)
from app.communications.transports import NotificationTransport


class CommunicationsService:
    """Coordinates isolated event classification, alert deduplication, and reminders."""

    def __init__(
        self,
        transports: dict[NotificationChannel, NotificationTransport] | None = None,
    ) -> None:
        self.transports = transports or {}
        self._seen_alert_keys: set[str] = set()
        self.review_queue: list[ReviewQueueItem] = []

    def process_gmail_events(
        self,
        messages: list[GmailMessage],
        applications: list[ApplicationRef],
    ) -> tuple[list[ClassificationResult], list[ReviewQueueItem]]:
        results: list[ClassificationResult] = []
        new_reviews: list[ReviewQueueItem] = []
        for msg in messages:
            res, review = classify_gmail_message(msg, applications)
            results.append(res)
            if review is not None:
                self.review_queue.append(review)
                new_reviews.append(review)
        return results, new_reviews

    def dispatch_alert(
        self,
        payload: NotificationPayload,
        preferences: NotificationPreferences,
    ) -> bool:
        """Send an alert only if channel is enabled and dedupe_key has not been sent."""
        if payload.dedupe_key in self._seen_alert_keys:
            return False

        enabled_map = {
            "telegram": preferences.telegram_enabled,
            "email": preferences.email_enabled,
            "dashboard": preferences.dashboard_enabled,
        }
        if not enabled_map.get(payload.channel, False):
            return False

        transport = self.transports.get(payload.channel)
        if transport is None:
            return False

        delivered = transport.send(payload)
        if delivered:
            self._seen_alert_keys.add(payload.dedupe_key)
        return delivered

    def build_follow_up_reminders(
        self,
        applications: list[ApplicationRef],
        preferences: NotificationPreferences,
        now: datetime | None = None,
    ) -> list[FollowUpReminder]:
        current = now or datetime.now(UTC)
        threshold = timedelta(days=preferences.follow_up_days)
        reminders: list[FollowUpReminder] = []
        for app in applications:
            if app.status != "applied" or app.applied_at is None:
                continue
            if current - app.applied_at >= threshold:
                reminders.append(
                    FollowUpReminder(
                        application_id=app.application_id,
                        company=app.company,
                        role_title=app.role_title,
                        due_at=app.applied_at + threshold,
                        reason=f"No update after {preferences.follow_up_days} days since applying.",
                        dedupe_key=f"followup:{app.application_id}:{current.date().isoformat()}",
                    )
                )
        return reminders

    def build_digest_payload(
        self,
        *,
        channel: NotificationChannel,
        new_opportunities_count: int,
        reminders: list[FollowUpReminder],
        review_queue_count: int,
        now: datetime | None = None,
    ) -> NotificationPayload:
        current = now or datetime.now(UTC)
        date_key = current.date().isoformat()
        return NotificationPayload(
            dedupe_key=f"digest:{channel}:{date_key}",
            channel=channel,
            title=f"TiroKors Daily Digest ({date_key})",
            body=(
                f"New opportunities: {new_opportunities_count} | "
                f"Follow-up reminders: {len(reminders)} | "
                f"Emails needing review: {review_queue_count}"
            ),
            created_at=current,
        )
