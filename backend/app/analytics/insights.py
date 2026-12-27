"""Additive discovery, match, response-distribution, and calendar analytics (extends PR #25)."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from app.analytics.schemas import AnalyticsSummary, ApplicationAnalyticsRecord
from app.analytics.service import compute_application_analytics

IST = ZoneInfo("Asia/Kolkata")
MIN_RELIABLE_SAMPLE = 5


class DiscoveryAnalyticsRecord(BaseModel):
    """Lightweight discovery & match snapshot for trend and effectiveness reporting."""

    opportunity_id: str
    source_provider: str
    role_category: str | None = None
    eligibility_status: str  # eligible | ineligible | needs_review
    match_score: float | None = Field(default=None, ge=0.0, le=100.0)
    first_seen_at: datetime


class ExtendedApplicationRecord(ApplicationAnalyticsRecord):
    """Extends PR #25 ApplicationAnalyticsRecord with optional assessment timestamp."""

    assessment_at: datetime | None = None


class SourceEffectiveness(BaseModel):
    source_provider: str
    discovered: int
    eligible: int
    applied: int
    interviews: int
    low_sample_warning: bool


class DiscoveryInsights(BaseModel):
    total_discovered: int
    eligible_count: int
    ineligible_count: int
    needs_review_count: int
    discovery_per_day_ist: dict[str, int] = Field(default_factory=dict)
    match_score_distribution: dict[str, int] = Field(default_factory=dict)
    source_effectiveness: list[SourceEffectiveness] = Field(default_factory=list)


class ExtendedAnalyticsReport(BaseModel):
    base_summary: AnalyticsSummary
    assessment_conversion_rate: float | None = None
    low_sample_warning: bool = False
    response_time_distribution: dict[str, int] = Field(default_factory=dict)
    overdue_follow_ups_count: int = 0
    upcoming_follow_ups_count: int = 0
    activity_calendar_ist: dict[str, int] = Field(default_factory=dict)
    discovery_insights: DiscoveryInsights | None = None


def _to_ist(dt: datetime) -> datetime:
    return (dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt).astimezone(IST)


def compute_discovery_insights(
    listings: list[DiscoveryAnalyticsRecord],
    applications: list[ApplicationAnalyticsRecord] | None = None,
) -> DiscoveryInsights:
    seen_ids: set[str] = set()
    unique_listings: list[DiscoveryAnalyticsRecord] = []
    for item in listings:
        if item.opportunity_id not in seen_ids:
            seen_ids.add(item.opportunity_id)
            unique_listings.append(item)

    per_day: dict[str, int] = defaultdict(int)
    dist = {"0-39": 0, "40-59": 0, "60-79": 0, "80-100": 0, "unknown": 0}
    by_src: dict[str, dict[str, int]] = defaultdict(
        lambda: {"discovered": 0, "eligible": 0, "applied": 0, "interviews": 0}
    )

    eligible = 0
    ineligible = 0
    needs_review = 0

    for item in unique_listings:
        per_day[_to_ist(item.first_seen_at).date().isoformat()] += 1
        by_src[item.source_provider]["discovered"] += 1
        if item.eligibility_status == "eligible":
            eligible += 1
            by_src[item.source_provider]["eligible"] += 1
        elif item.eligibility_status == "ineligible":
            ineligible += 1
        else:
            needs_review += 1

        if item.match_score is None:
            dist["unknown"] += 1
        elif item.match_score < 40:
            dist["0-39"] += 1
        elif item.match_score < 60:
            dist["40-59"] += 1
        elif item.match_score < 80:
            dist["60-79"] += 1
        else:
            dist["80-100"] += 1

    for app in applications or []:
        if app.applied_at is not None or app.status in ("applied", "interview", "offer", "rejected"):
            by_src[app.source_provider]["applied"] += 1
        if app.interview_at is not None or app.status == "interview":
            by_src[app.source_provider]["interviews"] += 1

    effectiveness = [
        SourceEffectiveness(
            source_provider=src,
            discovered=counts["discovered"],
            eligible=counts["eligible"],
            applied=counts["applied"],
            interviews=counts["interviews"],
            low_sample_warning=counts["discovered"] < MIN_RELIABLE_SAMPLE,
        )
        for src, counts in sorted(by_src.items())
    ]

    return DiscoveryInsights(
        total_discovered=len(unique_listings),
        eligible_count=eligible,
        ineligible_count=ineligible,
        needs_review_count=needs_review,
        discovery_per_day_ist=dict(sorted(per_day.items())),
        match_score_distribution=dist,
        source_effectiveness=effectiveness,
    )


def compute_extended_insights(
    applications: list[ExtendedApplicationRecord],
    *,
    listings: list[DiscoveryAnalyticsRecord] | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    source_filter: str | None = None,
    role_filter: str | None = None,
    now: datetime | None = None,
) -> ExtendedAnalyticsReport:
    current = now or datetime.now(UTC)

    # Deduplicate by application_id to prevent double counting (keep first seen)
    deduped: dict[str, ExtendedApplicationRecord] = {}
    for rec in applications:
        if rec.application_id not in deduped:
            deduped[rec.application_id] = rec

    filtered: list[ExtendedApplicationRecord] = []
    for rec in deduped.values():
        if source_filter and rec.source_provider != source_filter:
            continue
        if role_filter and rec.role_category != role_filter:
            continue
        if date_from and rec.applied_at and rec.applied_at < date_from:
            continue
        if date_to and rec.applied_at and rec.applied_at > date_to:
            continue
        filtered.append(rec)

    base_summary = compute_application_analytics(list(filtered), now=current)

    assessments = sum(1 for r in filtered if r.assessment_at is not None)
    assessment_rate = (
        round(assessments / base_summary.applied_denominator, 4)
        if base_summary.applied_denominator > 0
        else None
    )

    resp_dist = {"<24h": 0, "24-72h": 0, "3-7d": 0, ">7d": 0, "unknown": 0}
    calendar_ist: dict[str, int] = defaultdict(int)
    overdue_fu = 0
    upcoming_fu = 0

    for rec in filtered:
        if rec.applied_at is not None:
            calendar_ist[_to_ist(rec.applied_at).date().isoformat()] += 1
        if rec.interview_at is not None:
            calendar_ist[_to_ist(rec.interview_at).date().isoformat()] += 1

        if rec.applied_at is not None and rec.first_response_at is not None:
            hrs = (rec.first_response_at - rec.applied_at).total_seconds() / 3600.0
            if hrs < 24:
                resp_dist["<24h"] += 1
            elif hrs <= 72:
                resp_dist["24-72h"] += 1
            elif hrs <= 168:
                resp_dist["3-7d"] += 1
            else:
                resp_dist[">7d"] += 1
        else:
            resp_dist["unknown"] += 1

        if rec.follow_up_due_at is not None and not rec.follow_up_completed:
            if rec.follow_up_due_at <= current:
                overdue_fu += 1
            else:
                upcoming_fu += 1

    disc_insights = (
        compute_discovery_insights(listings, list(filtered)) if listings is not None else None
    )

    return ExtendedAnalyticsReport(
        base_summary=base_summary,
        assessment_conversion_rate=assessment_rate,
        low_sample_warning=base_summary.applied_denominator < MIN_RELIABLE_SAMPLE,
        response_time_distribution=resp_dist,
        overdue_follow_ups_count=overdue_fu,
        upcoming_follow_ups_count=upcoming_fu,
        activity_calendar_ist=dict(sorted(calendar_ist.items())),
        discovery_insights=disc_insights,
    )
