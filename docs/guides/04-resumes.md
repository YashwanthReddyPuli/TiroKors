# 04 — Resume Upload, Version Management & Matching

## Uploading Resumes
1. Navigate to **Resumes** in the left sidebar.
2. Click **Choose resume** and select a text-based `.pdf` or `.docx` file (maximum **10 MB**, 25–200,000 extracted characters).
3. Click **Add resume**.
4. TiroKors stores the extracted text and SHA-256 digest in PostgreSQL (`resumes` table) and displays recognized skills. Duplicate uploads of the exact same file are deduplicated.

> [!NOTE]
> Scanned or image-only PDFs cannot be extracted without OCR and are rejected with a clear message.

## Comparing a Resume Against an Internship
1. Open **Discover** and select an internship.
2. In the right-hand detail panel, choose a resume version and click **Compare** (local deterministic keyword & ATS heuristic) or optionally enable AI comparison if a provider is configured.
3. Review **Matched skills**, **Missing skills**, and **Heuristic ATS estimate** (estimates do not guarantee ATS outcomes).

## Resume Tailoring & PDF/DOCX Export Status
- **Implemented in integrated branch (`feat/applications`):** Uploading, listing, deleting, and local/AI matching.
- **Standalone & awaiting integration (TK-07, PR #16 / #29):** Automated tailored resume PDF/DOCX generation, before/after diffs, and cover letter drafting.
