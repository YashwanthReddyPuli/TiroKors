# 14 — Feature Status Matrix

| Feature / Capability | Status | Reference |
|---|---|---|
| Local Docker Compose stack (`db`, `migrate`, `backend`, `worker`, `frontend`) | **Implemented & verified (CI)** | `compose.yaml` |
| Owner auth (`OWNER_TOKEN`, HMAC session cookie, `X-TiroKors` CSRF) | **Implemented & verified** | PR #17 / PR #20 / PR #21 |
| Public ATS discovery (Greenhouse, Lever, Ashby) + manual import + dedupe | **Implemented & verified** | PR #14 / PR #20 / PR #21 |
| Resume PDF/DOCX upload, skill extraction & local/AI matching | **Implemented but unverified in live Docker locally** | PR #22 / PR #25 |
| Application draft, one-time approval, edit invalidation, confirm, history, analytics | **Implemented but unverified in live Docker locally** | PR #25 / PR #34 |
| India-expanded 26 ATS boards + SmartRecruiters adapter | **Standalone & awaiting integration** | PR #27 |
| Discovery quality fixes (standalone `IN`, `AI/ML`, trainee/boilerplate fixes) | **Standalone & awaiting integration** | PR #28 |
| Tailored resume PDF/DOCX generation, quality audit & cover letter/Q&A | **Standalone & awaiting integration** | PR #16 / PR #29 |
| Read-only Gmail OAuth, incremental sync & 9-category classifier | **Standalone & awaiting integration** | PR #18 / PR #30 |
| Telegram & SMTP notification adapters, IST quiet hours & daily digest | **Standalone & awaiting integration** | PR #18 / PR #31 |
| Extended analytics insights & formula-safe CSV/JSON export | **Standalone & awaiting integration** | PR #32 |
| Local backup & restore scripts (`ops/recovery/`) | **Standalone & awaiting integration** | PR #36 |
| Full read-only MCP server (`TK-11`) | **Planned** | Issue #12 |
| Automated scraping of LinkedIn, Internshala, Naukri, Indeed, Wellfound, Unstop, AICTE | **Unsupported** | `docs/architecture.md` |

## Suggested Links for Codex (`README.md`)
- [Installation Guide](docs/guides/01-installation.md)
- [First Run & Updates](docs/guides/02-first-run.md)
- [Discovery & Manual Imports](docs/guides/03-discovery.md)
- [Resumes & Matching](docs/guides/04-resumes.md)
- [Applications & Approval](docs/guides/06-applications.md)
- [Backup & Recovery](docs/guides/10-backup-restore.md)
- [Troubleshooting](docs/guides/11-troubleshooting.md)
- [Feature Status](docs/guides/14-feature-status.md)
