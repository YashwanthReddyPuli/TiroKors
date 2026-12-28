"""Unit tests for TK-09 Gmail classification, review queue, deduplication, and mock transports."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.communications import (
    ApplicationRef,
    CommunicationsService,
    GmailMessage,
    InMemoryTestTransport,
    NotificationPayload,
    NotificationPreferences,
)


def test_gmail_event_classification_and_ambiguity_review():
    now = datetime.now(UTC)
    apps = [
        ApplicationRef(
            application_id="app-1",
            company="Sarvam AI",
            role_title="AI Intern",
            company_domain="sarvam.ai",
            applied_at=now - timedelta(days=10),
        ),
        ApplicationRef(
            application_id="app-2",
            company="Sarvam AI",
            role_title="ML Research Intern",
            company_domain="sarvam.ai",
            applied_at=now - timedelta(days=2),
        ),
        ApplicationRef(
            application_id="app-3",
            company="Cohere",
            role_title="Data Science Intern",
            company_domain="cohere.com",
            applied_at=now - timedelta(days=3),
        ),
    ]

    messages = [
        # Clear single-application interview invite
        GmailMessage(
            message_id="m-1",
            thread_id="t-1",
            sender="recruiting@cohere.com",
            subject="Interview invite for Data Science Intern",
            snippet="We would like to schedule a call with you.",
            received_at=now,
        ),
        # Ambiguous: matches two Sarvam AI applications
        GmailMessage(
            message_id="m-2",
            thread_id="t-2",
            sender="careers@sarvam.ai",
            subject="Thank you for applying to Sarvam AI",
            snippet="We received your application.",
            received_at=now,
        ),
        # Unrelated newsletter
        GmailMessage(
            message_id="m-3",
            thread_id="t-3",
            sender="news@example.com",
            subject="Weekly tech digest",
            snippet="Top AI news this week.",
            received_at=now,
        ),
    ]

    service = CommunicationsService()
    results, reviews = service.process_gmail_events(messages, apps)

    assert len(results) == 3
    assert results[0].event_type == "interview_invite"
    assert results[0].matched_application_id == "app-3"
    assert results[0].requires_manual_review is False

    assert results[1].requires_manual_review is True
    assert results[1].candidate_application_ids == ["app-1", "app-2"]
    assert len(reviews) == 1

    assert results[2].event_type == "unrelated"
    assert results[2].requires_manual_review is False


def test_alert_deduplication_reminders_and_digest_with_mock_transports():
    now = datetime.now(UTC)
    tg = InMemoryTestTransport("telegram")
    dash = InMemoryTestTransport("dashboard")
    service = CommunicationsService(transports={"telegram": tg, "dashboard": dash})

    prefs = NotificationPreferences(
        telegram_enabled=True,
        email_enabled=False,
        dashboard_enabled=True,
        follow_up_days=7,
    )

    alert = NotificationPayload(
        dedupe_key="interview:app-3:m-1",
        channel="telegram",
        title="Interview Invite",
        body="Cohere invited you to interview.",
        created_at=now,
    )

    assert service.dispatch_alert(alert, prefs) is True
    # Duplicate dedupe_key must not resend
    assert service.dispatch_alert(alert, prefs) is False
    assert len(tg.sent) == 1

    # Disabled email channel must not send
    email_alert = alert.model_copy(update={"dedupe_key": "email:1", "channel": "email"})
    assert service.dispatch_alert(email_alert, prefs) is False

    apps = [
        ApplicationRef(
            application_id="app-1",
            company="Sarvam AI",
            role_title="AI Intern",
            applied_at=now - timedelta(days=9),
            status="applied",
        )
    ]
    reminders = service.build_follow_up_reminders(apps, prefs, now=now)
    assert len(reminders) == 1
    assert reminders[0].application_id == "app-1"

    digest = service.build_digest_payload(
        channel="dashboard",
        new_opportunities_count=5,
        reminders=reminders,
        review_queue_count=1,
        now=now,
    )
    assert service.dispatch_alert(digest, prefs) is True
    assert len(dash.sent) == 1
