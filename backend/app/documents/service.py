"""Standalone document extraction, versioning, tailoring, and export service."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime

from app.documents.extractor import extract_document_text, parse_structured_resume
from app.documents.generator import render_docx_bytes, render_pdf_bytes, render_resume_text
from app.documents.schemas import (
    CoverLetterDraft,
    ExtractedDocument,
    RecruiterEmailDraft,
    ResumeDiff,
    ResumeVersion,
    TextGenerationProvider,
)
from app.documents.tailoring import (
    DeterministicTestProvider,
    build_cover_letter_draft,
    build_recruiter_email_draft,
    compute_ats_heuristics,
    diff_resume_versions,
    validate_evidence_claims,
)


class DocumentService:
    """Manages resume ingestion, immutable versions, tailoring, diffs, and exports."""

    def __init__(self, provider: TextGenerationProvider | None = None) -> None:
        self.provider: TextGenerationProvider = provider or DeterministicTestProvider()
        self._versions: dict[str, ResumeVersion] = {}

    def ingest_resume(self, filename: str, content: bytes) -> tuple[ExtractedDocument, ResumeVersion]:
        """Extract PDF/DOCX, parse structured facts, and create initial immutable version."""
        extracted = extract_document_text(filename, content)
        structured = parse_structured_resume(extracted)
        rendered = render_resume_text(structured)
        version = ResumeVersion(
            version_id=str(uuid.uuid4()),
            parent_version_id=None,
            content_sha256=hashlib.sha256(rendered.encode("utf-8")).hexdigest(),
            created_at=datetime.now(UTC),
            structured_resume=structured,
            tailored_claims=[],
            rendered_text=rendered,
            review_required=True,
        )
        self._versions[version.version_id] = version
        return extracted, version

    def tailor_for_opportunity(
        self,
        *,
        base_version_id: str,
        job_title: str,
        company: str,
        job_description: str,
        required_skills: list[str],
        preferred_skills: list[str] | None = None,
    ) -> tuple[ResumeVersion, CoverLetterDraft, RecruiterEmailDraft]:
        """Create a tailored immutable resume version, cover letter, and recruiter email draft."""
        base = self._versions[base_version_id]
        resume = base.structured_resume
        raw_out = self.provider.generate_tailored_materials(
            resume=resume,
            job_title=job_title,
            company=company,
            job_description=job_description,
            required_skills=required_skills,
        )

        raw_claims = raw_out.get("tailored_claims")
        claims_list = raw_claims if isinstance(raw_claims, list) else []
        accepted_claims, rejected_claims = validate_evidence_claims(claims_list, resume)

        rendered = render_resume_text(resume, accepted_claims)
        ats_report = compute_ats_heuristics(
            resume_text=rendered,
            required_skills=required_skills,
            preferred_skills=preferred_skills,
            extraction_warnings=resume.extraction_warnings,
        )
        tailored_version = ResumeVersion(
            version_id=str(uuid.uuid4()),
            parent_version_id=base.version_id,
            content_sha256=hashlib.sha256(rendered.encode("utf-8")).hexdigest(),
            created_at=datetime.now(UTC),
            structured_resume=resume,
            tailored_claims=accepted_claims,
            rendered_text=rendered,
            ats_report=ats_report,
            review_required=True,
        )
        self._versions[tailored_version.version_id] = tailored_version

        raw_cl = raw_out.get("cover_letter")
        cl_dict = raw_cl if isinstance(raw_cl, dict) else {}
        cover_letter = build_cover_letter_draft(cl_dict, resume, rejected_claims)

        raw_re = raw_out.get("recruiter_email")
        re_dict = raw_re if isinstance(raw_re, dict) else {}
        recruiter_email = build_recruiter_email_draft(re_dict, resume)

        return tailored_version, cover_letter, recruiter_email

    def diff_versions(self, base_version_id: str, target_version_id: str) -> ResumeDiff:
        return diff_resume_versions(
            self._versions[base_version_id],
            self._versions[target_version_id],
        )

    def export_pdf(self, version_id: str) -> bytes:
        version = self._versions[version_id]
        return render_pdf_bytes(version.structured_resume, version.tailored_claims)

    def export_docx(self, version_id: str) -> bytes:
        version = self._versions[version_id]
        return render_docx_bytes(version.structured_resume, version.tailored_claims)
