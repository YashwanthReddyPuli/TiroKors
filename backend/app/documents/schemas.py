"""Document extraction, structured resume, versioning, and tailoring schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Protocol

from pydantic import BaseModel, Field

DocumentFormat = Literal["pdf", "docx", "txt"]
FactCategory = Literal["summary", "skill", "experience", "project", "education", "certification"]


class ExtractedDocument(BaseModel):
    """Raw extracted text and integrity metadata from an uploaded resume."""

    filename: str
    file_format: DocumentFormat
    raw_text: str
    page_count: int = 1
    is_scanned_or_unreadable: bool = False
    extraction_warnings: list[str] = Field(default_factory=list)
    sha256: str


class ResumeFact(BaseModel):
    """Single verifiable fact extracted from the candidate's base resume."""

    fact_id: str
    category: FactCategory
    text: str
    source_section: str


class StructuredResume(BaseModel):
    """Structured representation of a candidate's resume grounded in extracted facts."""

    candidate_name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    experience: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    facts: list[ResumeFact] = Field(default_factory=list)
    source_sha256: str
    extraction_warnings: list[str] = Field(default_factory=list)


class TailoredClaim(BaseModel):
    """A tailored bullet or summary statement backed by verified fact IDs."""

    text: str
    evidence_ids: list[str] = Field(min_length=1)


class ATSHeuristicReport(BaseModel):
    """Heuristic ATS readability and keyword coverage report (never a guarantee)."""

    score_estimate: int = Field(ge=0, le=100)
    keyword_coverage: float = Field(ge=0.0, le=1.0)
    matched_keywords: list[str] = Field(default_factory=list)
    missing_keywords: list[str] = Field(default_factory=list)
    readability_flags: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)


class ResumeDiff(BaseModel):
    """Before/after comparison between two immutable resume versions."""

    base_version_id: str
    target_version_id: str
    unified_diff: str
    added_lines: list[str] = Field(default_factory=list)
    removed_lines: list[str] = Field(default_factory=list)


class ResumeVersion(BaseModel):
    """Immutable versioned resume artifact."""

    version_id: str
    parent_version_id: str | None = None
    content_sha256: str
    created_at: datetime
    structured_resume: StructuredResume
    tailored_claims: list[TailoredClaim] = Field(default_factory=list)
    rendered_text: str
    ats_report: ATSHeuristicReport | None = None
    review_required: bool = True


class CoverLetterDraft(BaseModel):
    """Evidence-backed cover letter draft requiring human review."""

    subject: str
    body: str
    evidence_ids: list[str] = Field(default_factory=list)
    rejected_unverified_claims: list[str] = Field(default_factory=list)
    review_required: bool = True


class RecruiterEmailDraft(BaseModel):
    """Evidence-backed recruiter outreach draft requiring explicit user approval."""

    subject: str
    body: str
    evidence_ids: list[str] = Field(default_factory=list)
    review_required: bool = True


class TextGenerationProvider(Protocol):
    """Provider interface implemented by Codex's AI provider layer (or deterministic test double)."""

    def generate_tailored_materials(
        self,
        *,
        resume: StructuredResume,
        job_title: str,
        company: str,
        job_description: str,
        required_skills: list[str],
    ) -> dict[str, object]:
        """Return structured tailored claims, cover letter, and recruiter email using only resume.facts."""
