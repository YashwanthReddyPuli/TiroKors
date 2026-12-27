"""Schemas for TK-08 application preparation, approval integrity, and audit history."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ApprovalStatus = Literal[
    "draft",
    "needs_review",
    "approved",
    "rejected",
    "changes_requested",
    "ready_for_manual_submission",
    "manually_confirmed_submitted",
]
ListingLifecycle = Literal["active", "expired", "withdrawn"]
SubmissionOutcome = Literal["submitted", "needs_review", "failed"]


class InternshipSnapshot(BaseModel):
    """Point-in-time snapshot of the target internship."""

    opportunity_id: str
    title: str
    company: str
    location: str | None = None
    work_mode: str | None = None
    apply_url: str | None = None
    listing_status: ListingLifecycle = "active"
    deadline: datetime | None = None
    stipend_min: int | None = None
    stipend_max: int | None = None
    currency: str | None = None
    stipend_period: str | None = None


class MatchingSummaryRef(BaseModel):
    """Reference to matching engine output (TK-06)."""

    match_id: str
    score: float = Field(ge=0.0, le=100.0)
    eligibility_status: str
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)


class DocumentBundleRef(BaseModel):
    """Reference to selected and tailored documents (TK-07)."""

    resume_version_id: str
    resume_sha256: str
    tailored_resume_version_id: str | None = None
    tailored_resume_sha256: str | None = None
    cover_letter_id: str | None = None
    cover_letter_subject: str | None = None
    cover_letter_body: str | None = None
    recruiter_email_subject: str | None = None
    recruiter_email_body: str | None = None


class ApplicationQuestion(BaseModel):
    """Application form question with optional verified-profile answer."""

    question_id: str
    prompt: str
    mandatory: bool = True
    answer: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    source: Literal["verified_profile", "owner_entered", "unanswered"] = "unanswered"


class ReadinessChecklist(BaseModel):
    """Pre-approval readiness verification."""

    is_ready: bool
    listing_valid: bool
    documents_attached: bool
    has_destination_url: bool
    unanswered_mandatory_questions: list[str] = Field(default_factory=list)
    missing_items: list[str] = Field(default_factory=list)


class AuditEvent(BaseModel):
    """Immutable audit log entry for application lifecycle transitions."""

    event_id: str
    timestamp: datetime
    actor: Literal["owner", "system"]
    action: str
    from_status: ApprovalStatus | None = None
    to_status: ApprovalStatus
    version_hash: str
    note: str | None = None


class ApplicationPackage(BaseModel):
    """Canonical application package with version-bound approval integrity."""

    id: str
    version_number: int = 1
    version_hash: str
    snapshot: InternshipSnapshot
    matching_ref: MatchingSummaryRef | None = None
    documents_ref: DocumentBundleRef | None = None
    answers: list[ApplicationQuestion] = Field(default_factory=list)
    readiness: ReadinessChecklist
    status: ApprovalStatus = "draft"
    approved_version_hash: str | None = None
    approved_at: datetime | None = None
    submission_confirmed_at: datetime | None = None
    submission_outcome: SubmissionOutcome | None = None
    submission_note: str | None = None
    audit_history: list[AuditEvent] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class CopyReadySummary(BaseModel):
    """Copy-ready summary for manual owner submission."""

    application_id: str
    version_hash: str
    company: str
    title: str
    destination_url: str | None = None
    resume_version_id: str | None = None
    tailored_resume_version_id: str | None = None
    cover_letter_subject: str | None = None
    cover_letter_body: str | None = None
    answers_text: str
    checklist_passed: bool
