> Historical QA snapshot from an earlier branch. See [current feature status](../../docs/guides/14-feature-status.md) before acting on these findings.

# Duplicate Implementation & Integration Matrix

## Explicit Overlap & Superseded PR Analysis
1. **#16 (`feat/documents`) vs #22 (`feat/matching`):**
   - `#22` integrated `backend/app/documents/extractor.py` and `schemas.py` (`pypdf`, `python-docx` extraction) for `POST /api/v1/resumes`.
   - `#16` and `#29` (`feat/document-quality`) still own **tailored PDF/DOCX generation (`reportlab`), `tailor_and_reorder`, `audit_document_quality`, and `build_application_assistance`**, which are NOT yet in `#22` or `#25`.
2. **#19 (`feat/workspace`) vs #25 (`feat/applications`):**
   - `#25` integrated `ApplicationBoard`, `ApplicationReviewPanel`, `ResumeLibrary`, `WorkspaceStateBanner`, and `format.ts` from `#19` into `Tracker.tsx`.
   - `#33` (`feat/workspace-polish`) adds **new** `AnalyticsPanel`, `SettingsPanel`, and `WorkspaceSkeleton` not yet in `#25`.
3. **#23 (`feat/application-approval`) vs #25 (`feat/applications`):**
   - `#25` already integrated `backend/app/approval/` (`evaluate_readiness`, `DocumentBundleRef`, `InternshipSnapshot`). **Close #23** as superseded.
4. **#24 (`feat/application-analytics`) vs #25 (`feat/applications`):**
   - `#25` integrated and refined `backend/app/analytics/` (`needs_review`, `failed` statuses). **Close #24** as superseded; merge **#32 (`feat/analytics-insights`)** which stacks cleanly on `#25`.
5. **Communications (#18, #30, #31) vs Existing Services:**
   - Isolated under `backend/app/communications/` (`gmail/`, `notifications/`). Zero overlap with `#25`; ready for Codex to wire into `main.py`, `worker.py`, and `OwnerSession`/encrypted credential storage.
6. **Discovery (#14, #26, #27, #28) vs Current Integration (#20):**
   - `#20` integrated `#14`. `#26` is QA audit only. `#27` (`india_expansion/`) and `#28` (`quality/`) are isolated packages ready to wire into `registry.py`, `base.py`, `filters.py`, and `eligibility.py`.

## Recommended Codex Integration Sequence
1. `#20` (`test/discovery`) → `#22` (`feat/matching`) → `#25` (`feat/applications`)
2. `#27` (India boards + SmartRecruiters) + `#28` (PR #26 bug fixes) + `#26`
3. `#16` + `#29` (document generation & quality checks)
4. `#32` (analytics insights & formula-safe CSV/JSON exports)
5. `#33` (`AnalyticsPanel`, `SettingsPanel`, `WorkspaceSkeleton`)
6. `#18` → `#30` (Gmail read-only) → `#31` (Telegram/SMTP/In-App notifications)
7. `#36` (`ops/recovery/`), `#38` (`docs/guides/`), and QA suites (`#21`, `#34`, `#35`, `#37`)
