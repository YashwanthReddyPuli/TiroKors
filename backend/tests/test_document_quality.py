"""Tests for TK-07 document quality, single-column PDF/DOCX rendering, and assistance."""

from __future__ import annotations

from app.documents import ResumeFact, StructuredResume, TailoredClaim, extract_document_text
from app.documents.quality import (
    audit_document_quality,
    build_application_assistance,
    render_ats_docx_bytes,
    render_ats_pdf_bytes,
    tailor_and_reorder,
)


def _synthetic_resume(*, long: bool = False) -> StructuredResume:
    projects = [
        "Built SQL analytics dashboard for campus placement cell (2025).",
        "Built multi-agent LangGraph RAG pipeline in Python and FastAPI (2026).",
    ]
    if long:
        projects.extend(
            [
                f"Synthetic Project #{i}: evaluated PyTorch transformer latency by 18% (2025)."
                for i in range(1, 55)
            ]
        )
    facts = [
        ResumeFact(fact_id="fact-exp-1", category="experience", text="ML Intern at DemoAI (May–Aug 2025): improved RAG recall by 14%.", source_section="experience"),
        ResumeFact(fact_id="fact-proj-1", category="project", text=projects[0], source_section="projects"),
        ResumeFact(fact_id="fact-proj-2", category="project", text=projects[1], source_section="projects"),
    ]
    return StructuredResume(
        candidate_name="Rohan Deshmukh",
        email="rohan.deshmukh@example.edu.in",
        phone="+91 9820012345",
        location="Pune, India",
        summary="B.Tech AI & Data Science candidate (2023–2027).",
        skills=["Tableau", "SQL", "Python", "FastAPI", "LangGraph"],
        experience=["ML Intern at DemoAI (May–Aug 2025): improved RAG recall by 14%."],
        projects=projects,
        education=["B.Tech AI & DS, COEP Pune (2023–2027)"],
        facts=facts,
        source_sha256="synthetic-doc-quality-sha",
    )


def test_tailor_reorders_skills_and_projects_preserving_metrics():
    resume = _synthetic_resume()
    plan = tailor_and_reorder(
        resume,
        job_title="Agentic AI Intern",
        company="Sarvam AI",
        job_description="Build LangGraph agents in Python and FastAPI.",
        required_skills=["Python", "FastAPI", "LangGraph"],
    )
    # Relevant skills & projects move to the front without losing any entries or dates
    assert plan.tailored_resume.skills[:3] == ["Python", "FastAPI", "LangGraph"]
    assert "LangGraph" in plan.tailored_resume.projects[0]
    assert "May–Aug 2025" in plan.after_text
    assert "14%" in plan.after_text
    assert "Tailored Highlights" in plan.unified_diff


def test_single_column_pdf_and_docx_round_trip_short_and_multipage():
    # Short 1-page round trip with Unicode
    short_resume = _synthetic_resume(long=False)
    pdf_bytes = render_ats_pdf_bytes(short_resume)
    docx_bytes = render_ats_docx_bytes(short_resume)

    ext_pdf = extract_document_text("rohan_short.pdf", pdf_bytes)
    ext_docx = extract_document_text("rohan_short.docx", docx_bytes)
    assert ext_pdf.is_scanned_or_unreadable is False
    assert ext_docx.is_scanned_or_unreadable is False
    assert "Rohan Deshmukh" in ext_pdf.raw_text
    assert "LangGraph" in ext_docx.raw_text

    # Long multi-page resume wraps cleanly and spans > 1 page
    long_resume = _synthetic_resume(long=True)
    long_pdf = render_ats_pdf_bytes(long_resume)
    ext_long = extract_document_text("rohan_long.pdf", long_pdf)
    assert ext_long.page_count >= 2
    assert "Synthetic Project #54" in ext_long.raw_text


def test_quality_audit_catches_placeholders_stuffing_and_unsupported_claims():
    resume = _synthetic_resume()
    bad_text = (
        "Rohan Deshmukh\n"
        "Applying to [COMPANY] for {{ROLE}} TBD.\n"
        + ("Python " * 7)
    )
    report = audit_document_quality(
        resume=resume,
        rendered_text=bad_text,
        tailored_claims=[TailoredClaim(text="Invented award", evidence_ids=["fact-missing"])],
        page_count=3,
        broken_extraction=False,
    )
    assert report.passed is False
    assert "[COMPANY]" in report.unresolved_placeholders
    assert "TBD" in report.unresolved_placeholders
    assert "Invented award" in report.unsupported_claims
    assert report.excessive_length is True
    assert any("python" in f.lower() for f in report.keyword_stuffing_flags)
    assert "heuristics only" in report.ats_limitations_note.lower()


def test_application_assistance_never_guesses_missing_answers():
    resume = _synthetic_resume()
    bundle = build_application_assistance(
        resume=resume,
        job_title="AI Engineering Intern",
        company="Sarvam AI",
        job_description="Python and FastAPI",
        required_skills=["Python", "FastAPI"],
        questions=[
            ("q-rag", "Describe your RAG experience."),
            ("q-stipend", "What is your expected stipend?"),
        ],
        verified_profile_facts={"q-rag": ("Improved RAG recall by 14% at DemoAI.", ["fact-exp-1"])},
    )
    assert "Sarvam AI" in bundle.cover_letter.body
    assert bundle.cover_letter.review_required is True
    assert bundle.recruiter_message.review_required is True
    assert bundle.question_drafts[0].missing_info_flag is False
    assert bundle.question_drafts[1].missing_info_flag is True
    assert bundle.question_drafts[1].answer is None
