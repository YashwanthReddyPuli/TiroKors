"""TK-09 isolated Gmail event classification, reminders, and notification transports."""

from app.communications.classifier import classify_gmail_message
from app.communications.schemas import (
    ApplicationRef,
    ClassificationResult,
    FollowUpReminder,
    GmailMessage,
    NotificationPayload,
    NotificationPreferences,
    ReviewQueueItem,
)
from app.communications.service import CommunicationsService
from app.communications.transports import InMemoryTestTransport, NotificationTransport

__all__ = [
    "ApplicationRef",
    "ClassificationResult",
    "CommunicationsService",
    "FollowUpReminder",
    "GmailMessage",
    "InMemoryTestTransport",
    "NotificationPayload",
    "NotificationPreferences",
    "NotificationTransport",
    "ReviewQueueItem",
    "classify_gmail_message",
]
