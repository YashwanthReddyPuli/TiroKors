> Historical QA snapshot from an earlier branch. See [current feature status](../../docs/guides/14-feature-status.md) before acting on these findings.

# TiroKors — AGY Final Engineering Handoff

**Audit Branch:** `qa/agent-handoff` (based on `origin/feat/applications` `d9f7cb0`)
**Date:** `2026-12-27`

## Complete AGY & Codex PR Catalog (PR #14 – #38)
| PR | Branch | Head SHA | Base | Owner | Scope |
|---|---|---|---|---|---|
| [#14](https://github.com/YashwanthReddyPuli/TiroKors/pull/14) | `feat/discovery` | `f43c329` | `main` | AGY | TK-03 discovery engine (superseded in PR #20) |
| [#15](https://github.com/YashwanthReddyPuli/TiroKors/pull/15) | `feat/frontend` | `f823922` | `main` | AGY | TK-04 discovery dashboard (superseded in PR #20) |
| [#16](https://github.com/YashwanthReddyPuli/TiroKors/pull/16) | `feat/documents` | `5d9f8a3` | `main` | AGY | TK-07 PDF/DOCX extraction, tailoring & drafts (`app/documents/`) |
| [#17](https://github.com/YashwanthReddyPuli/TiroKors/pull/17) | `feat/backend-core` | `9aa9b91` | `main` | Codex | TK-02 owner auth, preferences, Postgres queue |
| [#18](https://github.com/YashwanthReddyPuli/TiroKors/pull/18) | `feat/communications` | `9e4164e` | `main` | AGY | TK-09 base Gmail classifier, review queue, mock transports |
| [#19](https://github.com/YashwanthReddyPuli/TiroKors/pull/19) | `feat/workspace` | `c506635` | `feat/frontend` | AGY | TK-10 standalone workspace React components (partially in PR #25) |
| [#20](https://github.com/YashwanthReddyPuli/TiroKors/pull/20) | `test/discovery` | `9f2dcb9` | `main` | Codex | TK-05 integrated auth + discovery + Postgres + UI |
| [#21](https://github.com/YashwanthReddyPuli/TiroKors/pull/21) | `qa/discovery-browser` | `839d3bd` | `test/discovery` | AGY | TK-05 Playwright browser QA + `discovery-qa.yml` (4/4 passed) |
| [#22](https://github.com/YashwanthReddyPuli/TiroKors/pull/22) | `feat/matching` | `5110d6c` | `test/discovery` | Codex | TK-06 resume upload/storage & AI/local matching |
| [#23](https://github.com/YashwanthReddyPuli/TiroKors/pull/23) | `feat/application-approval` | `85123dc` | `test/discovery` | AGY | TK-08 approval engine (already integrated in PR #25) |
| [#24](https://github.com/YashwanthReddyPuli/TiroKors/pull/24) | `feat/application-analytics` | `166ea48` | `test/discovery` | AGY | Base analytics (superseded by PR #25) |
| [#25](https://github.com/YashwanthReddyPuli/TiroKors/pull/25) | `feat/applications` | `d9f7cb0` | `feat/matching` | Codex | TK-08 integrated applications, approval, tracking & analytics |
| [#26](https://github.com/YashwanthReddyPuli/TiroKors/pull/26) | `qa/discovery-accuracy` | `a477e42` | `test/discovery` | AGY | Assignment 01 discovery accuracy & India eligibility audit |
| [#27](https://github.com/YashwanthReddyPuli/TiroKors/pull/27) | `feat/discovery-india-expansion` | `57bc16c` | `test/discovery` | AGY | Assignment 02 26 verified India-hiring boards + SmartRecruiters |
| [#28](https://github.com/YashwanthReddyPuli/TiroKors/pull/28) | `feat/discovery-quality` | `0534af2` | `test/discovery` | AGY | Assignment 03 normalization, PR #26 bug fixes, explainability |
| [#29](https://github.com/YashwanthReddyPuli/TiroKors/pull/29) | `feat/document-quality` | `5803900` | `feat/documents` | AGY | Assignment 04 single-column ATS PDF/DOCX, quality audit, Q&A |
| [#30](https://github.com/YashwanthReddyPuli/TiroKors/pull/30) | `feat/gmail-adapters` | `4e82114` | `feat/communications` | AGY | Assignment 05 read-only Gmail OAuth, sync, 9-class classifier |
| [#31](https://github.com/YashwanthReddyPuli/TiroKors/pull/31) | `feat/notification-adapters` | `cb5a4fa` | `feat/communications` | AGY | Assignment 06 Telegram, SMTP, In-App, IST quiet hours, digest |
| [#32](https://github.com/YashwanthReddyPuli/TiroKors/pull/32) | `feat/analytics-insights` | `67e9ea7` | `feat/applications` | AGY | Assignment 07 discovery/match insights & formula-safe CSV/JSON |
| [#33](https://github.com/YashwanthReddyPuli/TiroKors/pull/33) | `feat/workspace-polish` | `5d4ac6e` | `feat/workspace` | AGY | Assignment 08 AnalyticsPanel, SettingsPanel, Skeleton, reduced-motion |
| [#34](https://github.com/YashwanthReddyPuli/TiroKors/pull/34) | `qa/application-journey` | `a47d812` | `feat/applications` | AGY | Assignment 09 23-step application journey Playwright suite |
| [#35](https://github.com/YashwanthReddyPuli/TiroKors/pull/35) | `qa/privacy-readiness` | `2ecbc75` | `feat/applications` | AGY | Assignment 10 defensive privacy & config regression suite |
| [#36](https://github.com/YashwanthReddyPuli/TiroKors/pull/36) | `feat/local-recovery` | `198ae35` | `feat/applications` | AGY | Assignment 11 backup/restore scripts & manifest verifier |
| [#37](https://github.com/YashwanthReddyPuli/TiroKors/pull/37) | `qa/performance` | `a6b203d` | `feat/applications` | AGY | Assignment 12 bounded performance benchmarks & failure recovery |
| [#38](https://github.com/YashwanthReddyPuli/TiroKors/pull/38) | `docs/user-guides` | `1fc4e73` | `feat/applications` | AGY | Assignment 13 14 Windows-first user guides (`docs/guides/`) |

## Exact Next Actions for Codex
1. Close superseded AGY draft/open PRs (`#14`, `#15`, `#23`, `#24`) after confirming all needed code is in `#20` / `#25`.
2. Merge Codex integration stack `#17 -> #20 -> #22 -> #25` (or fast-forward `main` through `#25`).
3. Cherry-pick/merge additive AGY improvements onto the integrated branch in dependency order:
   - Discovery: `#27` (26 India boards + SmartRecruiters) + `#28` (quality/bug fixes) + `#21` (`qa/discovery-browser`).
   - Documents: `#16` + `#29` (add `reportlab`, `python-docx` to `pyproject.toml`; `pypdf` already added in `#22`).
   - Communications: `#18` + `#30` + `#31` (wire OAuth credential store, scheduler worker, and notification preferences).
   - Analytics & Workspace: `#32` + `#19` + `#33` (wire `AnalyticsPanel`, `SettingsPanel`, `ResumeLibrary`).
   - Ops, QA & Docs: `#36`, `#34`, `#35`, `#37`, `#38`.
4. Implement `TK-12` (full Docker Compose QA run + `gitleaks` / `pip-audit` CI gates).
