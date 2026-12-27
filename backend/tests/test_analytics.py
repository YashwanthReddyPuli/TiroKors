"""Unit tests for application tracking analytics, denominators, and IST timezone bucketing."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.analytics import ApplicationAnalyticsRecord, compute_application_analytics


def test_empty_analytics_handles_zero_denominators():
    summary = compute_application_analytics([])
    assert summary.total_records == 0
    assert summary.applied_denominator == 0
    assert summary.interview_conversion_rate == 0.0
    assert summary.rejection_rate == 0.0
    assert summary.response_rate == 0.0
    assert summary.average_response_time_hours is None
    assert summary.pending_follow_ups == []
    assert summary.upcoming_deadlines == []


def test_synthetic_application_history_rates_timezones_and_breakdowns():
    # 2026-12-26 20:00 UTC is 2026-12-27 01:30 IST (+05:30)
    applied_utc_late = datetime(2026, 12, 26, 20, 0, tzinfo=UTC)
    now = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)

    records = [
        ApplicationAnalyticsRecord(
            application_id="a1",
            company="Sarvam AI",
            title="AI Intern",
            source_provider="greenhouse",
            role_category="Agentic AI",
            resume_version_id="ver-1",
            status="interview",
            applied_at=applied_utc_late,
            first_response_at=applied_utc_late + timedelta(hours=24),
            interview_at=now + timedelta(days=2),
            follow_up_due_at=now - timedelta(hours=2),
            follow_up_completed=False,
        ),
        ApplicationAnalyticsRecord(
            application_id="a2",
            company="Cohere",
            title="ML Intern",
            source_provider="ashby",
            role_category="Large Language Models",
            resume_version_id="ver-2",
            status="rejected",
            applied_at=datetime(2026, 12, 20, 10, 0, tzinfo=UTC),
            first_response_at=datetime(2026, 12, 22, 10, 0, tzinfo=UTC),
        ),
        ApplicationAnalyticsRecord(
            application_id="a3",
            company="Modal",
            title="Infra Intern",
            source_provider="ashby",
            role_category="MLOps",
            resume_version_id="ver-2",
            status="prepared",
            deadline_at=now + timedelta(days=5),
        ),
    ]

    summary = compute_application_analytics(records, now=now)
    assert summary.total_records == 3
    assert summary.applied_denominator == 2
    assert summary.interview_conversion_rate == 0.5
    assert summary.rejection_rate == 0.5
    assert summary.response_rate == 1.0
    assert summary.average_response_time_hours == 36.0

    # IST date rollover check
    assert summary.applications_per_day["2026-12-27"] == 1
    assert summary.applications_per_month["2026-12"] == 2

    assert len(summary.pending_follow_ups) == 1
    assert summary.pending_follow_ups[0].application_id == "a1"
    assert len(summary.upcoming_deadlines) == 1
    assert summary.upcoming_deadlines[0].application_id == "a3"

    by_source = {g.key: g for g in summary.source_performance}
    assert by_source["greenhouse"].interview_rate == 1.0
    assert by_source["ashby"].interview_rate == 0.0


def test_withdrawal_without_submission_and_direct_offer():
    rows = [
        ApplicationAnalyticsRecord(
            application_id=status, company="Synthetic", title="Intern", status=status
        )
        for status in ("withdrawn", "needs_review", "failed", "offer")
    ]
    stats = compute_application_analytics(rows)
    assert stats.applied_denominator == 1
    assert stats.interview_conversion_rate == 0
    assert stats.response_rate == 1
