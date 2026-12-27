# Document Quality & Rendering (`backend/app/documents/quality`)

Stacked on `feat/documents` (PR #16). Enhances resume tailoring, single-column ATS PDF/DOCX generation, quality auditing, and grounded application assistance without recreating resume storage, matching, or AI providers.

## Integration Guide for Codex
- **Inputs:** `StructuredResume` (from `app.documents`), `job_title`, `company`, `job_description`, `required_skills`, optional `TextGenerationProvider` (implemented by Codex's AI provider layer; defaults to `DeterministicTestProvider`), and optional `verified_profile_facts`.
- **Outputs:**
  - `tailor_and_reorder(...) -> TailoredResumePlan` (reordered skills/projects, evidence-checked `tailored_claims`, `unified_diff`).
  - `render_ats_pdf_bytes(...)` / `render_ats_docx_bytes(...)` -> single-column, word-wrapped, multi-page PDF/DOCX bytes.
  - `audit_document_quality(...) -> QualityAuditReport` (missing sections, broken extraction, unsupported claims, excessive length, unresolved placeholders, keyword stuffing, explicit ATS limitations note).
  - `build_application_assistance(...) -> ApplicationAssistanceBundle` (company-specific cover letter, recruiter draft, grounded Q&A flagging missing info).
- **Versioning:** Immutable `ResumeVersion` hashing remains owned by `app.documents.service.DocumentService`.
- **Dependencies:** Same as `backend/app/documents/requirements.txt` (`pypdf>=6.0,<8`, `reportlab>=4.2,<6`, `python-docx>=1.1,<2`).
