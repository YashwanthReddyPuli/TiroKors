"""Tests for extended analytics insights, small-sample warnings, and formula-safe exports."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from app.analytics.exports import export_applications_csv, export_report_json, sanitize_csv_cell
from app.analytics.insights import (
    DiscoveryAnalyticsRecord,
    ExtendedApplicationRecord,
    compute_extended_insights,
)


def test_empty_extended_insights_and_unknown_vs_zero():
    report = compute_extended_insights([])
    assert report.base_summary.total_records == 0
    assert report.assessment_conversion_rate is None  # unknown/N/A, not 0.0
    assert report.low_sample_warning is True
    assert report.overdue_follow_ups_count == 0


def test_deduplication_filters_calendar_ist_and_discovery_insights():
    now = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
    applied = datetime(2026, 12, 26, 20, 0, tzinfo=UTC)  # 2026-12-27 01:30 IST

    apps = [
        ExtendedApplicationRecord(
            application_id="a1",
            company="Sarvam AI",
            title="AI Intern",
            source_provider="ashby",
            role_category="Agentic AI",
            resume_version_id="v1",
            status="interview",
            applied_at=applied,
            assessment_at=applied + timedelta(hours=12),
            first_response_at=applied + timedelta(hours=18),
            interview_at=now + timedelta(days=1),
            follow_up_due_at=now - timedelta(hours=1),
        ),
        # Duplicate application_id must not double count
        ExtendedApplicationRecord(
            application_id="a1",
            company="Sarvam AI",
            title="AI Intern",
            source_provider="ashby",
            role_category="Agentic AI",
            resume_version_id="v1",
            status="interview",
            applied_at=applied,
        ),
        ExtendedApplicationRecord(
            application_id="a2",
            company="Rubrik",
            title="ML Intern",
            source_provider="greenhouse",
            role_category="Machine Learning",
            resume_version_id="v2",
            status="applied",
            applied_at=now - timedelta(days=3),
            follow_up_due_at=now + timedelta(days=4),
        ),
    ]

    listings = [
        DiscoveryAnalyticsRecord(
            opportunity_id="o1",
            source_provider="ashby",
            eligibility_status="eligible",
            match_score=88.0,
            first_seen_at=applied,
        ),
        DiscoveryAnalyticsRecord(
            opportunity_id="o2",
            source_provider="greenhouse",
            eligibility_status="ineligible",
            match_score=None,
            first_seen_at=applied,
        ),
    ]

    report = compute_extended_insights(apps, listings=listings, now=now)
    assert report.base_summary.total_records == 2
    assert report.assessment_conversion_rate == 0.5
    assert report.response_time_distribution["<24h"] == 1
    assert report.overdue_follow_ups_count == 1
    assert report.upcoming_follow_ups_count == 1
    assert report.activity_calendar_ist["2026-12-27"] == 1
    assert report.discovery_insights is not None
    assert report.discovery_insights.match_score_distribution["80-100"] == 1
    assert report.discovery_insights.match_score_distribution["unknown"] == 1

    # Source filter
    filtered = compute_extended_insights(apps, source_filter="ashby", now=now)
    assert filtered.base_summary.total_records == 1

    # JSON export
    parsed = json.loads(export_report_json(report))
    assert parsed["base_summary"]["total_records"] == 2


def test_csv_export_neutralizes_spreadsheet_formula_injection():
    assert sanitize_csv_cell("=CMD('calc')") == "'=CMD('calc')"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("-2+3") == "'-2+3"
    assert sanitize_csv_cell("@SUM(A1:A2)") == "'@SUM(A1:A2)"

    csv_out = export_applications_csv(
        [
            ExtendedApplicationRecord(
                application_id="a1",
                company="=HYPERLINK(\"http://evil.local\",\"Click\")",
                title="ML Intern",
                status="applied",
            )
        ]
    )
    assert "'=HYPERLINK" in csv_out
