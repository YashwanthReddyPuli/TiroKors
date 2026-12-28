# Documents Module (`backend/app/documents`)

Standalone Python service for TK-07: PDF/DOCX resume extraction, structured resume facts, immutable versioned tailoring, before/after diffs, ATS heuristics, cover letters, and recruiter email drafts.

## Dependencies & System Packages
- Python packages (see `requirements.txt`):
  - `pypdf>=6.0,<8` (BSD-3-Clause, pure Python PDF text extraction)
  - `cairocffi>=1.7,<2` (requires libcairo2 and fonts-dejavu-core)
  - `python-docx>=1.1,<2` (MIT, DOCX extraction and generation; pulls `lxml`)
- System packages: **None required** for pure-Python PDF/DOCX extraction and generation. (OCR for scanned image-only PDFs is intentionally not bundled; scanned PDFs are flagged with `is_scanned_or_unreadable=True`.)

## Provider Integration (Codex / TK-06)
`DocumentService(provider=...)` accepts any object implementing `TextGenerationProvider` (`generate_tailored_materials(...)`).
`DeterministicTestProvider` is provided for offline/unit tests.

## Evidence & Safety Guarantees
- Every `TailoredClaim` must reference at least one valid `fact_id` in `StructuredResume.facts`; unverified claims are rejected into `rejected_unverified_claims`.
- All generated documents and drafts set `review_required=True`.
