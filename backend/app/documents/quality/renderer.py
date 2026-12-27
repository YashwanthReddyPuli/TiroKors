"""Single-column ATS-friendly PDF and DOCX renderer with wrapping, pagination, and Unicode."""

from __future__ import annotations

import html
import io

from docx import Document as DocxDocument
from docx.shared import Pt
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.documents.schemas import StructuredResume, TailoredClaim


def _select_pdf_font() -> str:
    """Use a Unicode TTF font if present on the OS, falling back to Helvetica."""
    candidates = [
        ("DejaVuSans", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ("ArialUnicode", "C:/Windows/Fonts/arial.ttf"),
    ]
    for name, path in candidates:
        try:
            if name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(name, path))
            return name
        except Exception:
            continue
    return "Helvetica"


def render_ats_pdf_bytes(
    resume: StructuredResume,
    tailored_claims: list[TailoredClaim] | None = None,
) -> bytes:
    """Render a clean single-column PDF with automatic word-wrap and page breaks."""
    buffer = io.BytesIO()
    font_name = _select_pdf_font()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=44,
        rightMargin=44,
        topMargin=42,
        bottomMargin=42,
    )
    styles = getSampleStyleSheet()
    name_style = ParagraphStyle(
        "TkName",
        parent=styles["Heading1"],
        fontName=font_name,
        fontSize=15,
        leading=19,
        spaceAfter=4,
    )
    heading_style = ParagraphStyle(
        "TkHeading",
        parent=styles["Heading2"],
        fontName=font_name,
        fontSize=11,
        leading=14,
        spaceBefore=8,
        spaceAfter=3,
        keepWithNext=True,
    )
    body_style = ParagraphStyle(
        "TkBody",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=9.5,
        leading=13,
        spaceAfter=3,
    )

    story: list[object] = []
    if resume.candidate_name:
        story.append(Paragraph(html.escape(resume.candidate_name), name_style))
    contact = " | ".join(p for p in (resume.email, resume.phone, resume.location) if p)
    if contact:
        story.append(Paragraph(html.escape(contact), body_style))

    def _add_section(title: str, items: list[str], bullet: bool = True) -> None:
        if not items:
            return
        story.append(Spacer(1, 4))
        story.append(Paragraph(html.escape(title), heading_style))
        for item in items:
            prefix = "• " if bullet else ""
            story.append(Paragraph(f"{prefix}{html.escape(item)}", body_style))

    if resume.summary:
        _add_section("Summary", [resume.summary], bullet=False)
    if tailored_claims:
        _add_section("Tailored Highlights", [c.text for c in tailored_claims])
    if resume.skills:
        _add_section("Skills", [", ".join(resume.skills)], bullet=False)
    _add_section("Experience", resume.experience)
    _add_section("Projects", resume.projects)
    _add_section("Education", resume.education)

    doc.build(story)
    return buffer.getvalue()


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
