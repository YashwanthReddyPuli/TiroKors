"""Schemas for application tracking analytics and breakdowns."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

TrackedStatus = Literal[
    "saved",
    "needs_review",
    "failed",
    "prepared",
    "approved",
    "applied",
    "interview",
    "offer",
    "rejected",
    "withdrawn",
]


class ApplicationAnalyticsRecord(BaseModel):
    """Input record representing a tracked application's lifecycle timestamps."""

    application_id: str
    company: str
    title: str
    source_provider: str = "unknown"
    role_category: str = "Uncategorized"
    resume_version_id: str | None = None
    status: TrackedStatus
    applied_at: datetime | None = None
    first_response_at: datetime | None = None
    interview_at: datetime | None = None
    deadline_at: datetime | None = None
    follow_up_due_at: datetime | None = None
    follow_up_completed: bool = False


class GroupPerformance(BaseModel):
    """Conversion metrics grouped by source, role category, or resume version."""

    key: str
    total: int
    applied: int
    interviews: int
    offers: int
    rejections: int
    interview_rate: float = Field(ge=0.0, le=1.0)


class DeadlineAlert(BaseModel):
    """Upcoming application deadline."""

    application_id: str
    company: str
    title: str
    deadline_at: datetime


class FollowUpItem(BaseModel):
    """Pending follow-up reminder."""

    application_id: str
    company: str
    title: str
    follow_up_due_at: datetime


class AnalyticsSummary(BaseModel):
    """Complete application tracking analytics report."""

    timezone: str = "Asia/Kolkata"
    total_records: int
    applied_denominator: int
    applications_per_day: dict[str, int] = Field(default_factory=dict)
    applications_per_week: dict[str, int] = Field(default_factory=dict)
    applications_per_month: dict[str, int] = Field(default_factory=dict)
    conversion_funnel: dict[str, int] = Field(default_factory=dict)
    interview_conversion_rate: float = 0.0
    rejection_rate: float = 0.0
    response_rate: float = 0.0
    average_response_time_hours: float | None = None
    pending_follow_ups: list[FollowUpItem] = Field(default_factory=list)
    upcoming_deadlines: list[DeadlineAlert] = Field(default_factory=list)
    source_performance: list[GroupPerformance] = Field(default_factory=list)
    role_performance: list[GroupPerformance] = Field(default_factory=list)
    resume_version_performance: list[GroupPerformance] = Field(default_factory=list)
