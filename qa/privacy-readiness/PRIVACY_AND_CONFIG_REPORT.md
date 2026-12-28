> Historical QA snapshot from an earlier branch. See [current feature status](../../docs/guides/14-feature-status.md) before acting on these findings.

# Defensive Privacy & Configuration Validation Report

**Target Branch:** `origin/feat/applications` (`d9f7cb0`, PR #25)

## 1. Privacy & Security Checklist
| Area | Status | Evidence / Notes |
|---|---|---|
| Owner authentication on protected routes | PASS | `opportunities`, `sources`, `preferences`, `resumes`, `applications`, `analytics` all return `401` unauthenticated. |
| CSRF protection on mutating routes | PASS | `require_owner` enforces `X-TiroKors: 1` on non-`GET`/`HEAD` (`403` when missing). |
| Cookie configuration & session hashing | PASS | `owner.py` stores HMAC-SHA256 digests in `OwnerSession`, sets `httponly=True`, `samesite="strict"`, `path="/api"`, `max_age=43200`. |
| Client-side secret storage | PASS | Static scan of `frontend/src/` confirms `localStorage` only stores `tirokors-theme`. |
| Sensitive info in logs & errors | PASS | `Settings` uses `SecretStr`; `/ready` returns generic `database: unavailable`; `redact_sensitive` masks tokens. |
| Upload size, type & ZIP bomb guards | PASS | `resumes.py` enforces 10 MB limit (`413`), `.pdf`/`.docx` magic checks, DOCX ZIP expansion limits (`<= 1000` files, `<= 40 MB`), `25–200,000` chars, no null bytes, no temp files left on disk. |
| Resume deletion behavior | PASS | `DELETE /api/v1/resumes/{id}` deletes associated `match` tasks and `Resume` row. |
| Notification opt-in & local AI defaults | PASS | `Preferences` defaults `telegram=False`, `email=False`, `ai_provider="ollama"`. |
| External connector disabled states | PASS | All `unsupported` portals in `INVESTIGATED_PORTAL_CATALOG` have `enabled=False`. |
| Gmail read-only permissions | PASS (PR #30) | `GmailOAuthAdapter` enforces `gmail.readonly` allowlist (awaiting merge into `feat/applications`). |
| Approval audit & duplicate prevention | PASS | `applications.py` records `ApplicationEvent` per revision and enforces optimistic locking (`409`). |

## 2. Dependency & Secret-Check Tooling Review
- **Current CI (`.github/workflows/ci.yml`):** Runs `pytest`, `npm run typecheck`, `npm run build`, and Docker Compose smoke tests.
- **Gap:** No automated secret scanner (`gitleaks` / `detect-secrets`) or dependency vulnerability audit (`pip-audit` / `npm audit`) runs in CI yet.

## 3. Configuration Recommendations & Prioritized Corrective Actions
1. **[P1 — Release-Blocking for Public/Networked Exposure] Enforce `OWNER_TOKEN` entropy & HTTPS `Secure` cookie in production:** Ensure deployment docs/compose warn against HTTP exposure outside `127.0.0.1` since `secure=request.url.scheme == "https"`.
2. **[P1 — Release-Blocking] Add `gitleaks` + `pip-audit` / `npm audit` CI checks:** Prevent accidental `.env` or secret commits and catch vulnerable transitive dependencies before v0.1.0 release.
3. **[P2] Retain `approved_at` on `Application` after `confirm` (`applications.py:270`):** Currently `row.approved_at = None` clears the approval timestamp upon confirmation.
4. **[P2] Add automated `OwnerSession` expiry cleanup on worker/periodic tick** (currently cleaned on `login`).

## 4. Explicitly Unverified Checks
- Live PostgreSQL session expiry (`expires_at <= func.now()`), live `login` -> `logout` cookie round-trip, and `DELETE /resumes/{id}` cascading DB behavior were **not** executed against a live Postgres container because Docker Desktop is not running locally.
- Live Google OAuth consent and external AI provider transmission were not executed (no external accounts accessed).
