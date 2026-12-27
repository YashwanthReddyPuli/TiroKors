"""Schemas for notification events, per-channel preferences, quiet hours, and delivery receipts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

NotificationEventType = Literal[
    "new_matching_internship",
    "high_compatibility_opportunity",
    "application_deadline_approaching",
    "pending_application_review",
    "application_status_change",
    "interview_scheduled",
    "interview_reminder",
    "assessment_deadline",
    "follow_up_due",
    "offer_received",
    "connector_failure",
]
ChannelName = Literal["telegram", "email", "in_app"]
DeliveryStatus = Literal[
    "delivered",
    "skipped_disabled",
    "skipped_event_filtered",
    "skipped_quiet_hours",
    "skipped_duplicate",
    "skipped_interval",
    "disconnected",
    "failed",
]


class ChannelPreferences(BaseModel):
    """Per-channel toggle, quiet hours (Asia/Kolkata), and event filter."""

    enabled: bool = False  # External channels default to disabled.
    quiet_hours_start_hour: int | None = Field(default=None, ge=0, le=23)
    quiet_hours_end_hour: int | None = Field(default=None, ge=0, le=23)
    reminder_interval_hours: int = Field(default=24, ge=1, le=720)
    enabled_events: list[NotificationEventType] | None = None


class NotificationSuitePreferences(BaseModel):
    """Owner notification preferences across all channels."""

    telegram: ChannelPreferences = Field(default_factory=lambda: ChannelPreferences(enabled=False))
    email: ChannelPreferences = Field(default_factory=lambda: ChannelPreferences(enabled=False))
    in_app: ChannelPreferences = Field(default_factory=lambda: ChannelPreferences(enabled=True))
    digest_hour_ist: int = Field(default=9, ge=0, le=23)


class NotificationEvent(BaseModel):
    """Structured event to be routed to enabled notification channels."""

    event_type: NotificationEventType
    idempotency_key: str
    title: str
    body: str
    created_at: datetime
    reminder_group_key: str | None = None


class DeliveryReceipt(BaseModel):
    """Auditable delivery outcome with redacted errors."""

    channel: ChannelName
    idempotency_key: str
    status: DeliveryStatus
    attempts: int = 0
    delivered_at: datetime | None = None
    redacted_error: str | None = None


class InAppNotificationRecord(BaseModel):
    """Stored in-app dashboard notification."""

    id: str
    event_type: NotificationEventType
    idempotency_key: str
    title: str
    body: str
    created_at: datetime
    read: bool = False
