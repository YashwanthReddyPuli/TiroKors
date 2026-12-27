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

## Tailored downloads
Choose a listing and a resume in Discover. Expand **Review tailored resume and drafts**. Check the text, changes, quality warnings, cover letter and recruiter draft. Local tailoring prioritizes existing evidence. The extracted text can lose layout or section boundaries, so compare against the original.

When available, download a PDF or DOCX. To approve the revised version, upload it as a new resume and select it in the application draft. A download alone never changes the approved packet. Sending drafts remains manual.
