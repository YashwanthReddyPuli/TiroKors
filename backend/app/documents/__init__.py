"""TK-07 document extraction, tailoring, versioning, and PDF/DOCX generation."""

from app.documents.extractor import (
    DocumentExtractionError,
    extract_document_text,
    parse_structured_resume,
)
from app.documents.generator import render_docx_bytes, render_pdf_bytes, render_resume_text
from app.documents.schemas import (
    ATSHeuristicReport,
    CoverLetterDraft,
    ExtractedDocument,
    RecruiterEmailDraft,
    ResumeDiff,
    ResumeFact,
    ResumeVersion,
    StructuredResume,
    TailoredClaim,
    TextGenerationProvider,
)
from app.documents.service import DocumentService
from app.documents.tailoring import DeterministicTestProvider

__all__ = [
    "ATSHeuristicReport",
    "CoverLetterDraft",
    "DeterministicTestProvider",
    "DocumentExtractionError",
    "DocumentService",
    "ExtractedDocument",
    "RecruiterEmailDraft",
    "ResumeDiff",
    "ResumeFact",
    "ResumeVersion",
    "StructuredResume",
    "TailoredClaim",
    "TextGenerationProvider",
    "extract_document_text",
    "parse_structured_resume",
    "render_docx_bytes",
    "render_pdf_bytes",
    "render_resume_text",
]
