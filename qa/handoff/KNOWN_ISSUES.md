> Historical QA snapshot from an earlier branch. See [current feature status](../../docs/guides/14-feature-status.md) before acting on these findings.

# Known Issues & Prioritized Findings

## P0 — Prevents Safe Basic Operation / Release Blockers
- **[P0-1] Local Docker Desktop Unavailable for Live E2E Verification (`#34`, `#36`, `#37`):** Live PostgreSQL `pg_dump`/`pg_restore`, 23-step `journey.spec.ts`, and `DELETE /resumes/{id}` DB cascade remain unverified locally.
- **[P0-2] Zero India-Eligible Internships on Default 10 Boards (`#26`):** `test/discovery` enables 10 US/EU-centric boards yielding `0` India-eligible results in live runs until `#27` (26 India-hiring boards) and `#28` (quality fixes) are integrated.

## P1 — Important Incomplete Functionality
- **[P1-1] Missing CI Secret & Dependency Vulnerability Gates (`#35`):** `.github/workflows/ci.yml` lacks `gitleaks` and `pip-audit`/`npm audit`.
- **[P1-2] Tailored PDF/DOCX Generation Not Wired (`#16`, `#29`):** Resume upload/matching exists in `#22`/`#25`, but tailored PDF/DOCX export and cover letter/Q&A generation are still standalone.
- **[P1-3] Gmail & Notifications Not Wired (`#18`, `#30`, `#31`):** OAuth credential store, sync worker, and Telegram/SMTP scheduler are standalone.

## P2 — Improvements & Polish
- **[P2-1] `confirm` clears `approved_at` (`applications.py:270`):** `row.approved_at = None` hides `approvalState.approved` after confirmation.
- **[P2-2] Performance Bottlenecks (`#37`):** `extract_skills` compiles 35 regexes per posting (`3.35s` at 10k items); `deduplicate_opportunities` deep-copies every item (`1.52s` at 10k items).
- **[P2-3] `OwnerSession` Expiry Cleanup:** Expired sessions are only pruned on `login`, not on a periodic worker tick.
