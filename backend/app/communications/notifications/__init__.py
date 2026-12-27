"""Isolated Telegram, SMTP, In-App notification adapters and IST scheduler."""

from app.communications.notifications.adapters import (
    InAppNotificationAdapter,
    SMTPEmailAdapter,
    TelegramBotAdapter,
    redact_delivery_error,
)
from app.communications.notifications.scheduler import (
    NotificationDispatcher,
    build_daily_digest,
    is_in_quiet_hours,
)
from app.communications.notifications.schemas import (
    ChannelName,
    ChannelPreferences,
    DeliveryReceipt,
    DeliveryStatus,
    InAppNotificationRecord,
    NotificationEvent,
    NotificationEventType,
    NotificationSuitePreferences,
)

__all__ = [
    "ChannelName",
    "ChannelPreferences",
    "DeliveryReceipt",
    "DeliveryStatus",
    "InAppNotificationAdapter",
    "InAppNotificationRecord",
    "NotificationDispatcher",
    "NotificationEvent",
    "NotificationEventType",
    "NotificationSuitePreferences",
    "SMTPEmailAdapter",
    "TelegramBotAdapter",
    "build_daily_digest",
    "is_in_quiet_hours",
    "redact_delivery_error",
]
