# Application Journey QA Coverage & Bug Report

**Target Branch:** `origin/feat/applications` (`d9f7cb0`, PR #25)

## Step-by-Step Coverage Matrix (Steps 1–23)
- **Steps 1–6 (Auth, Settings, Import, Dedupe, Save):** Implemented & covered in `tests/journey.spec.ts`.
- **Steps 7–11 (Synthetic PDF/DOCX Upload, Resume Selection, Local Match, ATS Heuristic, Skill Gap):** Implemented (`POST /api/v1/resumes`, `POST /api/v1/opportunities/{id}/match`, `ResumeTools.tsx`) & covered in `tests/journey.spec.ts`.
- **Steps 12–21 (Draft, Validation, Approval, Invalidation on Edit, Duplicate Approval Block, Manual Outcome, History, Interview, Follow-up, Analytics):** Implemented (`backend/app/api/v1/applications.py`, `Tracker.tsx`) & covered in `tests/journey.spec.ts`.
- **Steps 22–23 (Restart Persistence, Mobile/Keyboard, Logout/401):** Covered in `tests/journey.spec.ts`.
- **Unintegrated / Blocked External Features (Out of Scope for Live Run):**
  - **BLOCKED:** Tailored PDF/DOCX export endpoints (`TK-07`, PR #16/#29) — not yet wired into `applications.py` / `resumes.py`.
  - **BLOCKED:** Gmail OAuth sync & Telegram/SMTP alerts (`TK-09`, PR #18/#30/#31) — not yet wired into `main.py` / `applications.py`.

## Environment Execution Status
- **Blocker:** Docker Desktop Linux engine pipe (`//./pipe/dockerDesktopLinuxEngine`) is not running locally, and `qa/application-journey` has no authorized CI workflow change (modifying CI is disallowed without separate authorization). Therefore live Compose execution of `tests/journey.spec.ts` remains **unexecuted** locally.

## Identified Potential Defects (Code Inspection)
1. **[Medium] `confirm` endpoint clears `approved_at = None` upon recording outcome (`applications.py:270`):**
   - **Expected:** Retaining `approved_at` timestamp on `Application` (or reading from `ApplicationEvent`) makes audit inspection clearer after submission.
   - **Actual:** `row.approved_at = None` is set when `confirm` transitions status to `applied`/`failed`/`needs_review`, so `approvalState.approved` becomes `false` in `view(row)` even though `ApplicationEvent` retains the approval event.
