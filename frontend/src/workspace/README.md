# Frontend Workspace Components (`frontend/src/workspace`) — TK-10 & Polish

Standalone, typed React components for Codex to wire into the TiroKors shell (`App.tsx`).

## Component Integration Map (for Codex)
| Component | Target Route / Section | Backend Dependencies |
|---|---|---|
| `ResumeLibrary` | `#resumes` | `GET/POST /api/v1/resumes`, `/tailor`, `/export` (TK-06 / TK-07) |
| `ApplicationBoard` | `#applications` (left/main) | `GET /api/v1/applications` (TK-08) |
| `ApplicationReviewPanel` | `#applications` (detail pane) | `/approve`, `/confirm-submission`, `PATCH` (TK-08) |
| `AnalyticsPanel` | `#applications` (analytics tab) | `GET /api/v1/analytics` (PR #25 / PR #32) |
| `SettingsPanel` | `#settings` (integrations/privacy) | `GET/PATCH /api/v1/preferences`, `/sources` (TK-02 / TK-09) |
| `WorkspaceSkeleton` / `WorkspaceStateBanner` | All workspace sections | Shared loading / empty / unavailable / error states |

## Accessibility & Responsive Guarantees
- Breakpoints verified via CSS grid/media queries for `360px`, `390px`, `768px`, `1366px`, and `1920px`.
- `AnalyticsPanel` provides an accessible tabular toggle (`Show accessible tables`) alongside visual bars.
- `WorkspaceSkeleton` respects `prefers-reduced-motion: reduce`.
- Secrets are never stored or rendered in the frontend.
