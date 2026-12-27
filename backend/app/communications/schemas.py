"""Schemas for Gmail event classification, review queue, reminders, and notifications."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

EmailEventType = Literal[
    "application_confirmation",
    "interview_invite",
    "rejection",
    "offer",
    "ambiguous",
    "unrelated",
]
NotificationChannel = Literal["telegram", "email", "dashboard"]


class GmailMessage(BaseModel):
    """Untrusted inbound Gmail message metadata/snippet (never store raw credentials)."""

    message_id: str
    thread_id: str
    sender: str
    subject: str
    snippet: str = ""
    body_text: str = ""
    received_at: datetime


class ApplicationRef(BaseModel):
    """Minimal reference to a tracked application for correlation."""

    application_id: str
    company: str
    role_title: str
    company_domain: str | None = None
    applied_at: datetime | None = None
    status: str = "applied"


class ClassificationResult(BaseModel):
    """Result of classifying an inbound recruitment email."""

    message_id: str
    event_type: EmailEventType
    confidence: float = Field(ge=0.0, le=1.0)
    matched_application_id: str | None = None
    candidate_application_ids: list[str] = Field(default_factory=list)
    requires_manual_review: bool = False
    reason: str


class ReviewQueueItem(BaseModel):
    """Ambiguous email match queued for explicit human review."""

    message_id: str
    sender: str
    subject: str
    event_type: EmailEventType
    candidate_application_ids: list[str] = Field(default_factory=list)
    reason: str
    received_at: datetime


class NotificationPayload(BaseModel):
    """Deduplicated alert or digest payload."""

    dedupe_key: str
    channel: NotificationChannel
    title: str
    body: str
    created_at: datetime


class FollowUpReminder(BaseModel):
    """Scheduled follow-up reminder for a stale application."""

    application_id: str
    company: str
    role_title: str
    due_at: datetime
    reason: str
    dedupe_key: str


class NotificationPreferences(BaseModel):
    """User-configurable notification toggles."""

    telegram_enabled: bool = False
    email_enabled: bool = False
    dashboard_enabled: bool = True
    digest_enabled: bool = True
    follow_up_days: int = Field(default=7, ge=1, le=60)
