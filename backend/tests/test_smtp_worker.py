"""Exercise worker email delivery with no network or real account."""

import asyncio
import smtplib
import ssl
from datetime import UTC, datetime
from unittest.mock import Mock, call

import pytest

from app.communications import dispatch
from app.communications.notifications.schemas import NotificationEvent
from app.core.worker_status import configuration


@pytest.fixture
def clients(monkeypatch):
    for key, value in {
        "SMTP_HOST": "smtp.example.invalid",
        "SMTP_USER": "sender@example.invalid",
        "SMTP_PASSWORD": "synthetic",
        "OWNER_EMAIL": "owner@example.invalid",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("SMTP_PORT", raising=False)
    plain, implicit = Mock(), Mock()
    monkeypatch.setattr(smtplib, "SMTP", plain)
    monkeypatch.setattr(smtplib, "SMTP_SSL", implicit)
    return plain, implicit


def send():
    event = NotificationEvent(
        event_type="application_status_change",
        idempotency_key="synthetic",
        title="Test",
        body="Synthetic update",
        created_at=datetime.now(UTC),
    )
    return asyncio.run(dispatch.adapters()["email"].send_event(event))


@pytest.mark.parametrize("port", [None, "465", "587"])
def test_tls_before_authentication(port, clients, monkeypatch):
    plain, implicit = clients
    if port:
        monkeypatch.setenv("SMTP_PORT", port)
    assert send().status == "delivered"
    if port == "587":
        implicit.assert_not_called()
        plain.assert_called_once_with("smtp.example.invalid", 587, timeout=10)
        client = plain.return_value
        assert client.method_calls[0] == call.starttls(
            context=client.starttls.call_args.kwargs["context"]
        )
        context = client.starttls.call_args.kwargs["context"]
    else:
        plain.assert_not_called()
        assert implicit.call_args.args == ("smtp.example.invalid", 465)
        context = implicit.call_args.kwargs["context"]
        client = implicit.return_value
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert [c[0] for c in client.method_calls[-3:]] == ["login", "send_message", "quit"]
    assert client.send_message.call_args.args[0]["To"] == "owner@example.invalid"


@pytest.mark.parametrize("error", [smtplib.SMTPNotSupportedError(), ssl.SSLError()])
def test_no_login_or_retry_on_starttls_failure(error, clients, monkeypatch):
    plain, implicit = clients
    monkeypatch.setenv("SMTP_PORT", "587")
    plain.return_value.starttls.side_effect = error
    assert send().status == "failed"
    plain.assert_called_once()
    implicit.assert_not_called()
    plain.return_value.login.assert_not_called()
    plain.return_value.send_message.assert_not_called()
    plain.return_value.close.assert_called_once()


@pytest.mark.parametrize("port", ["25", "invalid"])
def test_unsupported_port_disables_delivery(port, clients, monkeypatch):
    monkeypatch.setenv("SMTP_PORT", port)
    assert not configuration()["email"]
    assert send().status == "disconnected"
    for client in clients:
        client.assert_not_called()
