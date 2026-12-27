"""Notification transport abstractions and safe in-memory test transports."""

from __future__ import annotations

from typing import Protocol

from app.communications.schemas import NotificationChannel, NotificationPayload


class NotificationTransport(Protocol):
    """Transport interface for delivering alerts without hardcoding external side effects."""

    channel: NotificationChannel

    def send(self, payload: NotificationPayload) -> bool: ...


class InMemoryTestTransport:
    """Mock transport recording dispatched notifications for unit and integration tests."""

    def __init__(self, channel: NotificationChannel) -> None:
        self.channel = channel
        self.sent: list[NotificationPayload] = []

    def send(self, payload: NotificationPayload) -> bool:
        self.sent.append(payload)
        return True
