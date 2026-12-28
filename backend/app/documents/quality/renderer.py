"""Single-column ATS-friendly PDF and DOCX renderer with wrapping, pagination, and Unicode."""

from __future__ import annotations

import io

from docx import Document as DocxDocument
from docx.shared import Pt

from app.documents.pdf import render_pdf_bytes as render_ats_pdf_bytes
from app.documents.schemas import StructuredResume, TailoredClaim

__all__ = ["render_ats_pdf_bytes", "render_ats_docx_bytes"]


def render_ats_docx_bytes(
    resume: StructuredResume,
    tailored_claims: list[TailoredClaim] | None = None,
) -> bytes:
    """Render a clean single-column DOCX with consistent headings and spacing."""
    doc = DocxDocument()
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10.5)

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
