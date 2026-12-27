"""Safe PDF and DOCX text extraction, validation, and structured resume parsing."""

from __future__ import annotations

import hashlib
import io
import re

from docx import Document as DocxDocument
from pypdf import PdfReader

from app.documents.schemas import (
    DocumentFormat,
    ExtractedDocument,
    ResumeFact,
    StructuredResume,
)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+91[\s-]?)?[6-9]\d{9}\b")

_SECTION_ALIASES: dict[str, str] = {
    "summary": "summary",
    "profile": "summary",
    "objective": "summary",
    "skills": "skills",
    "technical skills": "skills",
    "experience": "experience",
    "work experience": "experience",
    "internships": "experience",
    "projects": "projects",
    "education": "education",
    "certifications": "certifications",
}


class DocumentExtractionError(ValueError):
    """Raised when an uploaded document is invalid, oversized, or malformed."""


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def detect_format(filename: str, content: bytes) -> DocumentFormat:
    """Validate file extension and magic header."""
    if not content:
        raise DocumentExtractionError("Uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise DocumentExtractionError("Uploaded file exceeds 10 MB limit.")

    lower = filename.lower().strip()
    if lower.endswith(".pdf"):
        if not content.lstrip().startswith(b"%PDF-"):
            raise DocumentExtractionError("Malformed PDF: missing %PDF- header.")
        return "pdf"
    if lower.endswith(".docx"):
        if not content.startswith(b"PK"):
            raise DocumentExtractionError("Malformed DOCX: invalid ZIP container header.")
        return "docx"
    raise DocumentExtractionError("Unsupported file type. Only PDF and DOCX are supported.")


def extract_document_text(filename: str, content: bytes) -> ExtractedDocument:
    """Extract text from PDF or DOCX bytes, flagging scanned or unreadable files."""
    fmt = detect_format(filename, content)
    digest = _sha256_bytes(content)
    warnings: list[str] = []

    if fmt == "pdf":
        try:
            reader = PdfReader(io.BytesIO(content))
            pages = [page.extract_text() or "" for page in reader.pages]
        except Exception as exc:
            raise DocumentExtractionError(f"Malformed or unreadable PDF: {exc}") from exc

        raw_text = "\n".join(p.strip() for p in pages if p.strip()).strip()
        is_scanned = len(reader.pages) > 0 and len(raw_text) < 25
        if is_scanned:
            warnings.append(
                "No sufficient extractable text found; PDF may be scanned or image-only."
            )
        return ExtractedDocument(
            filename=filename,
            file_format="pdf",
            raw_text=raw_text,
            page_count=max(len(reader.pages), 1),
            is_scanned_or_unreadable=is_scanned,
            extraction_warnings=warnings,
            sha256=digest,
        )

    try:
        doc = DocxDocument(io.BytesIO(content))
    except Exception as exc:
        raise DocumentExtractionError(f"Malformed or unreadable DOCX: {exc}") from exc

    chunks: list[str] = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            row_cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
            if row_cells:
                chunks.append(" | ".join(row_cells))

    raw_text = "\n".join(chunks).strip()
    is_unreadable = len(raw_text) < 15
    if is_unreadable:
        warnings.append("DOCX contains no readable text content.")

    return ExtractedDocument(
        filename=filename,
        file_format="docx",
        raw_text=raw_text,
        page_count=1,
        is_scanned_or_unreadable=is_unreadable,
        extraction_warnings=warnings,
        sha256=digest,
    )


def parse_structured_resume(extracted: ExtractedDocument) -> StructuredResume:
    """Parse extracted text into structured sections and verifiable ResumeFact records."""
    lines = [line.strip() for line in extracted.raw_text.splitlines() if line.strip()]
    candidate_name = lines[0] if lines else None
    email_match = _EMAIL_RE.search(extracted.raw_text)
    phone_match = _PHONE_RE.search(extracted.raw_text)

    sections: dict[str, list[str]] = {
        "summary": [],
        "skills": [],
        "experience": [],
        "projects": [],
        "education": [],
    }
    current_section: str | None = None

    for line in lines[1:]:
        normalized_heading = line.rstrip(":").strip().lower()
        if normalized_heading in _SECTION_ALIASES:
            current_section = _SECTION_ALIASES[normalized_heading]
            continue
        if current_section and current_section in sections:
            sections[current_section].append(line.lstrip("-•* ").strip())

    skills: list[str] = []
    for entry in sections["skills"]:
        for token in re.split(r"[,|;/]", entry):
            clean = token.strip()
            if clean and clean not in skills:
                skills.append(clean)

    facts: list[ResumeFact] = []
    if sections["summary"]:
        summary_text = " ".join(sections["summary"])
        facts.append(
            ResumeFact(
                fact_id="fact-summary-1",
                category="summary",
                text=summary_text,
                source_section="summary",
            )
        )
    else:
        summary_text = None

    for idx, skill in enumerate(skills, start=1):
        facts.append(
            ResumeFact(
                fact_id=f"fact-skill-{idx}",
                category="skill",
                text=skill,
                source_section="skills",
            )
        )
    for idx, item in enumerate(sections["experience"], start=1):
        facts.append(
            ResumeFact(
                fact_id=f"fact-exp-{idx}",
                category="experience",
                text=item,
                source_section="experience",
            )
        )
    for idx, item in enumerate(sections["projects"], start=1):
        facts.append(
            ResumeFact(
                fact_id=f"fact-proj-{idx}",
                category="project",
                text=item,
                source_section="projects",
            )
        )
    for idx, item in enumerate(sections["education"], start=1):
        facts.append(
            ResumeFact(
                fact_id=f"fact-edu-{idx}",
                category="education",
                text=item,
                source_section="education",
            )
        )

    return StructuredResume(
        candidate_name=candidate_name,
        email=email_match.group(0) if email_match else None,
        phone=phone_match.group(0) if phone_match else None,
        summary=summary_text,
        skills=skills,
        experience=sections["experience"],
        projects=sections["projects"],
        education=sections["education"],
        facts=facts,
        source_sha256=extracted.sha256,
        extraction_warnings=list(extracted.extraction_warnings),
    )
