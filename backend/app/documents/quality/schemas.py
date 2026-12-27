"""Schemas for enhanced document tailoring, quality checks, and application assistance."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.documents.schemas import (
    CoverLetterDraft,
    RecruiterEmailDraft,
    StructuredResume,
    TailoredClaim,
)


class TailoredResumePlan(BaseModel):
    """Result of reordering skills/projects and selecting verified experience."""

    tailored_resume: StructuredResume
    tailored_claims: list[TailoredClaim] = Field(default_factory=list)
    rejected_unsupported_claims: list[str] = Field(default_factory=list)
    before_text: str
    after_text: str
    unified_diff: str


class QualityAuditReport(BaseModel):
    """Comprehensive document quality and truthfulness audit."""

    passed: bool
    missing_sections: list[str] = Field(default_factory=list)
    broken_extraction: bool = False
    unsupported_claims: list[str] = Field(default_factory=list)
    excessive_length: bool = False
    word_count: int = 0
    estimated_pages: int = 1
    unresolved_placeholders: list[str] = Field(default_factory=list)
    keyword_stuffing_flags: list[str] = Field(default_factory=list)
    ats_limitations_note: str = (
        "ATS checks are structural and keyword heuristics only; they do not guarantee "
        "vendor-specific parsing or interview selection."
    )


class QuestionDraft(BaseModel):
    """Drafted answer to a common application question, never guessed."""

    question_id: str
    prompt: str
    answer: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    missing_info_flag: bool = False
    missing_reason: str | None = None


class ApplicationAssistanceBundle(BaseModel):
    """Company-specific cover letter, recruiter draft, and grounded question answers."""

    cover_letter: CoverLetterDraft
    recruiter_message: RecruiterEmailDraft
    question_drafts: list[QuestionDraft] = Field(default_factory=list)
