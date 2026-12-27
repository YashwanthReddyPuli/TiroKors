"""Application tracking analytics computation with Asia/Kolkata grouping."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.analytics.schemas import (
    AnalyticsSummary,
    ApplicationAnalyticsRecord,
    DeadlineAlert,
    FollowUpItem,
    GroupPerformance,
)

IST = ZoneInfo("Asia/Kolkata")
_APPLIED_STATUSES = frozenset({"applied", "interview", "offer", "rejected", "withdrawn"})
_RESPONDED_STATUSES = frozenset({"interview", "offer", "rejected"})
_ALL_STATUSES = (
    "saved",
    "prepared",
    "approved",
    "applied",
    "interview",
    "offer",
    "rejected",
    "withdrawn",
)


def _to_ist(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC).astimezone(IST)
    return dt.astimezone(IST)


def _is_applied(rec: ApplicationAnalyticsRecord) -> bool:
    return rec.applied_at is not None or rec.status in _APPLIED_STATUSES


def _compute_group_performance(
    records: list[ApplicationAnalyticsRecord],
    key_fn,
) -> list[GroupPerformance]:
    buckets: dict[str, list[ApplicationAnalyticsRecord]] = defaultdict(list)
    for rec in records:
        buckets[key_fn(rec)].append(rec)

    results: list[GroupPerformance] = []
    for key in sorted(buckets):
        group = buckets[key]
        applied = sum(1 for r in group if _is_applied(r))
        interviews = sum(1 for r in group if r.interview_at is not None or r.status in ("interview", "offer"))
        offers = sum(1 for r in group if r.status == "offer")
        rejections = sum(1 for r in group if r.status == "rejected")
        rate = round(interviews / applied, 4) if applied > 0 else 0.0
        results.append(
            GroupPerformance(
                key=key,
                total=len(group),
                applied=applied,
                interviews=interviews,
                offers=offers,
                rejections=rejections,
                interview_rate=rate,
            )
        )
    return results


def compute_application_analytics(
    records: list[ApplicationAnalyticsRecord],
    now: datetime | None = None,
) -> AnalyticsSummary:
    """Compute honest application funnel, rates, response times, and grouped performance."""
    current = now or datetime.now(UTC)
    funnel: dict[str, int] = {st: 0 for st in _ALL_STATUSES}
    per_day: dict[str, int] = defaultdict(int)
    per_week: dict[str, int] = defaultdict(int)
    per_month: dict[str, int] = defaultdict(int)

    applied_count = 0
    interview_count = 0
    rejected_count = 0
    responded_count = 0
    response_hours: list[float] = []
    pending_follow_ups: list[FollowUpItem] = []
    upcoming_deadlines: list[DeadlineAlert] = []

    for rec in records:
        funnel[rec.status] = funnel.get(rec.status, 0) + 1
        applied = _is_applied(rec)
        if applied:
            applied_count += 1
        if rec.applied_at is not None:
            ist_dt = _to_ist(rec.applied_at)
            per_day[ist_dt.date().isoformat()] += 1
            iso_year, iso_week, _ = ist_dt.isocalendar()
            per_week[f"{iso_year}-W{iso_week:02d}"] += 1
            per_month[ist_dt.strftime("%Y-%m")] += 1

        if rec.interview_at is not None or rec.status in ("interview", "offer"):
            interview_count += 1
        if rec.status == "rejected":
            rejected_count += 1

        responded = rec.first_response_at is not None or rec.status in _RESPONDED_STATUSES
        if applied and responded:
            responded_count += 1
        if rec.applied_at is not None and rec.first_response_at is not None:
            delta_hours = (rec.first_response_at - rec.applied_at).total_seconds() / 3600.0
            if delta_hours >= 0:
                response_hours.append(delta_hours)

        if (
            rec.follow_up_due_at is not None
            and not rec.follow_up_completed
            and rec.follow_up_due_at <= current
        ):
            pending_follow_ups.append(
                FollowUpItem(
                    application_id=rec.application_id,
                    company=rec.company,
                    title=rec.title,
                    follow_up_due_at=rec.follow_up_due_at,
                )
            )

        if (
            rec.deadline_at is not None
            and rec.deadline_at >= current
            and rec.status in ("saved", "prepared", "approved")
        ):
            upcoming_deadlines.append(
                DeadlineAlert(
                    application_id=rec.application_id,
                    company=rec.company,
                    title=rec.title,
                    deadline_at=rec.deadline_at,
                )
            )

    pending_follow_ups.sort(key=lambda item: item.follow_up_due_at)
    upcoming_deadlines.sort(key=lambda item: item.deadline_at)

    avg_response = (
        round(sum(response_hours) / len(response_hours), 2) if response_hours else None
    )

    return AnalyticsSummary(
        timezone="Asia/Kolkata",
        total_records=len(records),
        applied_denominator=applied_count,
        applications_per_day=dict(sorted(per_day.items())),
        applications_per_week=dict(sorted(per_week.items())),
        applications_per_month=dict(sorted(per_month.items())),
        conversion_funnel=funnel,
        interview_conversion_rate=round(interview_count / applied_count, 4) if applied_count > 0 else 0.0,
        rejection_rate=round(rejected_count / applied_count, 4) if applied_count > 0 else 0.0,
        response_rate=round(responded_count / applied_count, 4) if applied_count > 0 else 0.0,
        average_response_time_hours=avg_response,
        pending_follow_ups=pending_follow_ups,
        upcoming_deadlines=upcoming_deadlines,
        source_performance=_compute_group_performance(records, lambda r: r.source_provider),
        role_performance=_compute_group_performance(records, lambda r: r.role_category),
        resume_version_performance=_compute_group_performance(
            records, lambda r: r.resume_version_id or "unassigned"
        ),
    )
