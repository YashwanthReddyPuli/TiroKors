"""PDF and DOCX resume generation using Cairo and python-docx."""

from __future__ import annotations

import io

from docx import Document as DocxDocument

from app.documents.pdf import render_pdf_bytes as render_pdf_bytes
from app.documents.schemas import StructuredResume, TailoredClaim


def render_resume_text(
    resume: StructuredResume,
    tailored_claims: list[TailoredClaim] | None = None,
) -> str:
    """Render a clean plain-text resume representation for diffing and PDF/DOCX output."""
    lines: list[str] = []
    if resume.candidate_name:
        lines.append(resume.candidate_name)
    contact = " | ".join(p for p in (resume.email, resume.phone, resume.location) if p)
    if contact:
        lines.append(contact)

    if resume.summary:
        lines.extend(["", "Summary", resume.summary])

    if tailored_claims:
        lines.extend(["", "Tailored Highlights"])
        for claim in tailored_claims:
            lines.append(f"- {claim.text}")

    if resume.skills:
        lines.extend(["", "Skills", ", ".join(resume.skills)])

    if resume.experience:
        lines.extend(["", "Experience"])
        for item in resume.experience:
            lines.append(f"- {item}")

    if resume.projects:
        lines.extend(["", "Projects"])
        for item in resume.projects:
            lines.append(f"- {item}")

    if resume.education:
        lines.extend(["", "Education"])
        for item in resume.education:
            lines.append(f"- {item}")

    return "\n".join(lines).strip()


def render_docx_bytes(
    resume: StructuredResume,
    tailored_claims: list[TailoredClaim] | None = None,
) -> bytes:
    """Generate a clean, ATS-readable DOCX resume in memory."""
    doc = DocxDocument()
    if resume.candidate_name:
        doc.add_heading(resume.candidate_name, level=1)
    contact = " | ".join(p for p in (resume.email, resume.phone, resume.location) if p)
    if contact:
        doc.add_paragraph(contact)

    if resume.summary:
        doc.add_heading("Summary", level=2)
        doc.add_paragraph(resume.summary)

    if tailored_claims:
        doc.add_heading("Tailored Highlights", level=2)
        for claim in tailored_claims:
            doc.add_paragraph(claim.text, style="List Bullet")

    if resume.skills:
        doc.add_heading("Skills", level=2)
        doc.add_paragraph(", ".join(resume.skills))

    if resume.experience:
        doc.add_heading("Experience", level=2)
        for item in resume.experience:
            doc.add_paragraph(item, style="List Bullet")

    if resume.projects:
        doc.add_heading("Projects", level=2)
        for item in resume.projects:
            doc.add_paragraph(item, style="List Bullet")

    if resume.education:
        doc.add_heading("Education", level=2)
        for item in resume.education:
            doc.add_paragraph(item, style="List Bullet")

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
