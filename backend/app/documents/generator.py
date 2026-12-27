"""PDF and DOCX resume generation using ReportLab and python-docx."""

from __future__ import annotations

import io

from docx import Document as DocxDocument
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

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


def render_pdf_bytes(
    resume: StructuredResume,
    tailored_claims: list[TailoredClaim] | None = None,
) -> bytes:
    """Generate a clean, ATS-readable PDF resume in memory."""
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y = height - 48

    text = render_resume_text(resume, tailored_claims)
    pdf.setFont("Helvetica", 10)

    for raw_line in text.splitlines():
        if y < 48:
            pdf.showPage()
            pdf.setFont("Helvetica", 10)
            y = height - 48
        if raw_line in {"Summary", "Tailored Highlights", "Skills", "Experience", "Projects", "Education"}:
            pdf.setFont("Helvetica-Bold", 11)
            pdf.drawString(48, y, raw_line)
            pdf.setFont("Helvetica", 10)
        else:
            pdf.drawString(48, y, raw_line[:105])
        y -= 15

    pdf.save()
    return buffer.getvalue()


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
