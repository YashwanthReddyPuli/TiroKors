# Frontend Workspace Components (`frontend/src/workspace`) — TK-10

Standalone, typed React components for Codex to wire into the TiroKors shell (`App.tsx`) once backend contracts (TK-06, TK-07, TK-08, TK-09) are connected.

## Exported Components
- `ResumeLibrary`: Displays immutable resume versions, extraction warnings (e.g. scanned PDFs), ATS heuristic keyword gaps, and before/after version diffs.
- `ApplicationBoard`: List and Kanban views across `saved`, `prepared`, `approved`, `applied`, `interview`, `offer`, `rejected`, and `withdrawn`, with `Asia/Kolkata` timestamps, INR stipends, and keyboard navigation (`ArrowUp`/`ArrowDown`/`j`/`k`).
- `ApplicationReviewPanel`: Displays selected resume version (`contentSha256`), destination channel/URL, risk indicators, and exact draft payload before approval. Enforces **separate** one-time payload approval (`onApprovePayload`) and submission confirmation (`onConfirmSubmission`).
- `WorkspaceStateBanner`: Honest `loading`, `empty`, `unavailable`, and `error` state UI.

## Callback Shapes
- `ResumeLibraryProps`: `onSelectVersion(versionId)`, `onCompareVersions(baseId, targetId)`, `onUploadResume(file)`, `onTailorResume(versionId)`, `onExportDocument(versionId, "pdf" | "docx")`.
- `ApplicationBoardProps`: `onSelectApplication(applicationId)`.
- `ApplicationReviewPanelProps`: `onApprovePayload(applicationId, payloadHash)`, `onConfirmSubmission(applicationId, outcome, notes)`, `onUpdateStatus(applicationId, status)`.

## Missing Backend API Contracts (to wire by Codex)
- `GET/POST /api/v1/resumes`, `POST /api/v1/resumes/{id}/tailor`, `GET /api/v1/resumes/{id}/export` (TK-06 / TK-07)
- `GET/POST /api/v1/applications`, `POST /api/v1/applications/{id}/approve`, `POST /api/v1/applications/{id}/confirm-submission`, `PATCH /api/v1/applications/{id}` (TK-08)
- Follow-up reminders & Gmail correlation review items (TK-09)
