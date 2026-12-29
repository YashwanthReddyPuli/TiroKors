"""Pydantic schemas for normalized opportunities, source health, and discovery runs."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, computed_field

from app.discovery.academic import AcademicRequirements, AcademicStatus, HostType
from app.discovery.risk import warnings

WorkMode = Literal["remote", "hybrid", "onsite", "unknown"]
EligibilityStatus = Literal["eligible", "ineligible", "needs_review"]
ListingStatus = Literal["active", "saved", "dismissed", "expired", "unknown"]
PolicyStatus = Literal["verified", "unverified", "unsupported", "manual_only"]
ConnectorHealthStatus = Literal["operational", "degraded", "unsupported", "unconfigured"]


class RawPosting(BaseModel):
    """Unnormalized posting returned by a source connector."""

    external_id: str
    title: str
    company: str
    company_domain: str | None = None
    location: str | None = None
    work_mode_hint: str | None = None
    employment_type: str | None = None
    description: str | None = None
    apply_url: str | None = None
    source_url: str | None = None
    source_name: str
    source_provider: str
    source_key: str
    posted_at: datetime | None = None
    deadline: datetime | None = None
    is_remote_hint: bool | None = None
    academic_requirements: AcademicRequirements | None = None
    host_type: HostType = "unknown"
    raw_metadata: dict[str, object] = Field(default_factory=dict)


class NormalizedOpportunity(BaseModel):
    """Canonical opportunity representation; unknown fields remain None."""

    id: str | None = None
    external_id: str
    title: str
    company: str
    company_domain: str | None = None
    location: str | None = None
    country_code: str | None = None
    work_mode: WorkMode = "unknown"
    employment_type: str | None = None
    internship_duration: str | None = None
    stipend_min: int | None = None
    stipend_max: int | None = None
    currency: str | None = None
    stipend_period: str | None = None
    description: str | None = None
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    role_category: str | None = None
    eligibility_status: EligibilityStatus = "needs_review"
    eligibility_reason: str | None = None
    academic_requirements: AcademicRequirements | None = None
    academic_status: AcademicStatus = "needs_review"
    academic_reasons: list[str] = Field(
        default_factory=lambda: ["No structured academic criteria published."]
    )
    host_type: HostType = "unknown"
    apply_url: str | None = None
    source_url: str | None = None
    source_name: str
    source_provider: str
    source_key: str
    posted_at: datetime | None = None
    deadline: datetime | None = None
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None
    best_match: dict | None = None
    listing_status: ListingStatus = "active"
    provenance: list[dict[str, str | None]] = Field(default_factory=list)

    @computed_field
    @property
    def review_warnings(self) -> list[str]:
        return warnings(self.title, self.description, self.apply_url)


class SourceCapability(BaseModel):
    """Registry entry describing a job source or company board and its verification state."""

    provider: str
    external_key: str
    display_name: str
    policy_status: PolicyStatus
    integration_method: str
    auth_required: bool = False
    availability: str
    usage_restrictions: str
    rate_limit_note: str
    data_quality: str
    enabled: bool = False
    notes: str | None = None


class ConnectorHealth(BaseModel):
    """Runtime health and last execution telemetry for a source."""

    provider: str
    external_key: str
    display_name: str
    policy_status: PolicyStatus
    status: ConnectorHealthStatus
    enabled: bool
    integration_method: str
    auth_required: bool
    rate_limit_note: str
    last_success_at: datetime | None = None
    last_error: str | None = None
    listings_count: int = 0


class DiscoveryRunError(BaseModel):
    """Structured non-fatal error for a single source during a discovery run."""

    provider: str
    external_key: str
    error_type: str
    message: str


class DiscoveryRunResult(BaseModel):
    """Summary of a discovery execution across configured sources."""

    run_id: str
    started_at: datetime
    finished_at: datetime
    rejection_counts: dict[str, int] = Field(default_factory=dict)
    aicte_pages: int = 0
    aicte_total: int | None = None
    aicte_partial: bool = False
    sources_checked: int
    sources_succeeded: int
    sources_failed: int
    raw_fetched: int
    internships_kept: int
    india_eligible_kept: int
    created_count: int
    updated_count: int
    deduplicated_count: int
    errors: list[DiscoveryRunError] = Field(default_factory=list)


class ManualImportPayload(BaseModel):
    """Validated user-submitted opportunity import (never fetched server-side)."""

    title: str = Field(min_length=2, max_length=300)
    company: str = Field(min_length=1, max_length=250)
    apply_url: HttpUrl | None = None
    source_url: HttpUrl | None = None
    location: str | None = Field(default=None, max_length=250)
    work_mode: WorkMode = "unknown"
    description: str | None = Field(default=None, max_length=50000)
    stipend_min: int | None = Field(default=None, ge=0)
    stipend_max: int | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=10)
    stipend_period: str | None = Field(default=None, max_length=32)
    eligibility: str | None = Field(default=None, max_length=500)
    academic_requirements: AcademicRequirements | None = None
    host_type: HostType = "unknown"
    posted_at: datetime | None = None
    deadline: datetime | None = None
