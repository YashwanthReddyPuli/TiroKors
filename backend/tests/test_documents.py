"""Tests for TK-07 document extraction, tailoring, evidence checks, and PDF/DOCX round-trips."""

from __future__ import annotations

import io

import pytest
from pypdf import PdfWriter

from app.documents import (
    DocumentExtractionError,
    DocumentService,
    StructuredResume,
    extract_document_text,
    render_docx_bytes,
    render_pdf_bytes,
)


def _sample_structured_resume() -> StructuredResume:
    return StructuredResume(
        candidate_name="Ananya Sharma",
        email="ananya.sharma@example.edu.in",
        phone="+91 9876543210",
        location="Bengaluru, India",
        summary="Final-year B.Tech student focused on Machine Learning and Agentic AI.",
        skills=["Python", "PyTorch", "FastAPI", "SQL", "Docker"],
        experience=[
            "ML Intern at DemoLabs: built RAG evaluation pipeline in Python and FastAPI.",
        ],
        projects=[
            "Built multi-agent document triage prototype using Python and SQL.",
        ],
        education=["B.Tech Computer Science, IIIT Bengaluru (2023-2027)"],
        source_sha256="synthetic-test-sha256",
    )


def test_pdf_and_docx_generation_and_reextraction_round_trip():
    base_resume = _sample_structured_resume()
    pdf_bytes = render_pdf_bytes(base_resume)
    docx_bytes = render_docx_bytes(base_resume)

    # Re-extract PDF
    extracted_pdf = extract_document_text("ananya_resume.pdf", pdf_bytes)
    assert extracted_pdf.file_format == "pdf"
    assert extracted_pdf.is_scanned_or_unreadable is False
    assert "Ananya Sharma" in extracted_pdf.raw_text
    assert "FastAPI" in extracted_pdf.raw_text

    # Re-extract DOCX through DocumentService
    service = DocumentService()
    extracted_docx, version = service.ingest_resume("ananya_resume.docx", docx_bytes)
    assert extracted_docx.file_format == "docx"
    assert extracted_docx.is_scanned_or_unreadable is False
    assert version.structured_resume.candidate_name == "Ananya Sharma"
    assert "Python" in version.structured_resume.skills
    assert len(version.structured_resume.facts) >= 5


def test_malformed_and_scanned_uploads_are_flagged_or_rejected():
    with pytest.raises(DocumentExtractionError):
        extract_document_text("empty.pdf", b"")

    with pytest.raises(DocumentExtractionError):
        extract_document_text("fake.pdf", b"not-a-pdf-header")

    with pytest.raises(DocumentExtractionError):
        extract_document_text("fake.docx", b"not-a-zip-header")

    with pytest.raises(DocumentExtractionError):
        extract_document_text("script.exe", b"MZ\x90\x00")

    with pytest.raises(DocumentExtractionError):
        extract_document_text("corrupt.pdf", b"%PDF-1.4\ncorrupted-body")

    # Scanned / blank-page PDF with no extractable text
    buf = io.BytesIO()
    c = PdfWriter()
    c.add_blank_page(width=595, height=842)
    c.write(buf)
    scanned = extract_document_text("scanned.pdf", buf.getvalue())
    assert scanned.is_scanned_or_unreadable is True
    assert any("scanned" in w.lower() for w in scanned.extraction_warnings)


def test_tailoring_requires_evidence_and_never_invents_claims():
    class HallucinatingProvider:
        def generate_tailored_materials(self, **kwargs):
            return {
                "tailored_claims": [
                    {"text": "Invented 10x revenue metric with Kubernetes", "evidence_ids": []},
                    {"text": "Fabricated claim citing missing fact", "evidence_ids": ["fact-999"]},
                    {"text": "Built RAG evaluation pipeline in Python and FastAPI.", "evidence_ids": ["fact-exp-1"]},
                ],
                "cover_letter": {
                    "subject": "ML Intern Application",
                    "body": "Grounded body.",
                    "evidence_ids": ["fact-exp-1", "fact-999"],
                },
                "recruiter_email": {
                    "subject": "Follow-up",
                    "body": "Hello team.",
                    "evidence_ids": ["fact-exp-1"],
                },
            }

    docx_bytes = render_docx_bytes(_sample_structured_resume())
    service = DocumentService(provider=HallucinatingProvider())
    _, base_ver = service.ingest_resume("base.docx", docx_bytes)

    tailored, cover_letter, recruiter_email = service.tailor_for_opportunity(
        base_version_id=base_ver.version_id,
        job_title="AI Engineering Intern",
        company="Sarvam AI",
        job_description="Looking for Python, FastAPI, and Kubernetes experience.",
        required_skills=["Python", "FastAPI", "Kubernetes"],
    )

    # Fabricated claims rejected
    assert len(tailored.tailored_claims) == 1
    assert tailored.tailored_claims[0].evidence_ids == ["fact-exp-1"]
    assert len(cover_letter.rejected_unverified_claims) == 2
    assert cover_letter.evidence_ids == ["fact-exp-1"]
    assert cover_letter.review_required is True
    assert recruiter_email.review_required is True

    # ATS skill gap
    assert tailored.ats_report is not None
    assert "Python" in tailored.ats_report.matched_keywords
    assert "Kubernetes" in tailored.ats_report.missing_keywords

    # Version diff
    diff = service.diff_versions(base_ver.version_id, tailored.version_id)
    assert "Tailored Highlights" in diff.unified_diff
    assert len(diff.added_lines) > 0

    # Export tailored PDF and DOCX
    assert service.export_pdf(tailored.version_id).startswith(b"%PDF-")
    assert service.export_docx(tailored.version_id).startswith(b"PK")


def test_pdf_text_survives_wrapping_and_unicode():
    resume = _sample_structured_resume()
    resume.projects = ["₹25,000 • Bengaluru " + "W" * 320 + " finalmarker"]
    text = extract_document_text("long.pdf", render_pdf_bytes(resume)).raw_text
    assert "₹25,000" in text and "finalmarker" in text
    assert "W" * 320 in "".join(text.split())
