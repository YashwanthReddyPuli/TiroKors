# Development status

TK-35 brings password setup, recovery and session revocation into #53. TK-36 in #54 checks the local worker and frontend, restores database restart behavior and tests the Windows helper, backup and login after restart. The current catalog has 126 enabled feeds after retiring one stale endpoint. [Local acceptance checklist](guides/14-feature-status.md). PR #55 consolidates the local v1.0.0 release. Hosted deployment remains out of scope.

## TK-37 · Persistent resume rankings

Codex · feat/persistent-resume-ranking. Automatic local comparisons, best-first Discover and Saved, matching defaults, and draft overrides. Verification includes migrated PostgreSQL tests and synthetic browser checks on desktop and mobile.

## Original sprint
Target v0.1.0 release candidate, not a guarantee. Codex lead; Antigravity independent ticket batches. Up to available concurrency; only one leader. No background persistence assumed. Update statuses from actual test evidence.

| Ticket | Owner / branch | Window | Dependencies | Acceptance |
|---|---|---|---|---|
| TK-01 | Codex lead / foundation | 0–3h | — | repo, docs, contracts, compose, CI, clean install |
| TK-02 | Codex backend / feat/backend-core | 3–10h | TK-01 | API DB health, migrations, owner auth, queue, preferences |
| TK-03 | Supporting / feat/discovery | 3–18h | contracts, TK-02 | permitted ATS adapters, source health, real data where reachable, repeat dedupe |
| TK-04 | Supporting / feat/frontend | 3–18h | contracts | responsive inbox/filters/settings, wire real endpoints, empty/error |
| TK-05 | Lead QA / test/discovery | 18–24h | TK-02–04 | clean vertical slice, source proof and tests |
| TK-06 | Codex AI / feat/matching | 24–33h | TK-05 | profile, multiple resumes, four provider configs, explainable scores/fallback |
| TK-07 | Supporting / feat/documents | 24–42h | TK-06 | true PDF/DOCX tailoring, cover/recruiter drafts, risk evidence |
| TK-08 | Codex application / feat/applications | 24–42h | TK-05 | single-use approval, manual/verified outcome, event history |
| TK-09 | Supporting / feat/communications | 24–42h | TK-08 contract | Gmail OAuth/classification, Telegram/email/dash reminders, dedupe |
| TK-10 | Frontend / feat/workspace | 33–48h | TK-06–09 | resume versions, application board, analytics/settings |
| TK-11 | Lead / API | 48–56h | TK-10 | authenticated API |
| TK-12 | QA / test/release | 48–64h | TK-11 | security, accessibility, backups, restore, no hidden failures |
| TK-13 | Lead / release/v0.1.0 | 64–72h | TK-12 | clean install, versioned RC, release notes and owner sign-off |

## Cut rules
P0 all core workflow including configurable providers and honest unconnected integration states. P1 twelve direct automated portal connectors and platform-specific autofill/submit only if approved and verified. Never sacrifice privacy, data correctness or tests for deadline. If blocked, report RC with exact unsatisfied gates.
## Agent handoff prompt
Read AGENTS.md and assigned ticket. Inspect repo; work only own branch/path. Implement original, functional code with tests and real evidence. Update issue with branch, commit, tests, blockers. Do not merge or publish without lead/owner approval. Do not access credentials or execute real applications.
## Integration status
See the [integration audit](INTEGRATION.md) for the work included in draft PR #40, dependencies, duplicate implementations and remaining acceptance checks. TK-13 is on hold for owner approval.

TK-14 in draft PR #42 builds on #41. Discovery uses India hiring evidence from #43, with 17 additional boards. Local resume ranking, tailored drafts and safety warnings are included. External provider checks and Windows validation remain open.

TK-15 in #42 adapts the offline tests from [AGY’s audit](https://github.com/YashwanthReddyPuli/TiroKors/pull/44) into backend CI. Explicit foreign locations leave the review bucket. A work arrangement or time zone alone remains ambiguous. Repeat imports preserve distinct posting IDs. The live audit script stays separate from offline CI.

TK-16 in #42 adapts [AGY’s provider tests](https://github.com/YashwanthReddyPuli/TiroKors/pull/45) into offline backend CI. A null model must preserve local scoring. Matching imports without Cairo. PDF export still requires Cairo. The worker now reports configuration presence and last check-in to Settings. Live credentials and Windows installation remain unverified.

Draft PR #48 adds local shortlisting, labeled Gmail alerts and opt-in private Telegram summaries. Follow-up work aligns tie-breaking, highlights explicit requirements and handles deleted messages and expired Gmail pages. Live email templates and private delivery remain unverified. TK-21 and TK-23 stay with Antigravity.

PR #48 follow-up adds related project evidence, optional host-side embeddings, nine email link patterns and synthetic Gmail-to-Telegram database integration coverage. Live message formats, owner delivery and installed model quality need owner-environment verification. AGY's company source work remains independent.

TK-30/31 in draft PR #51 integrate 51 verified boards from #49. Requests are paced per ATS with bounded SmartRecruiters pagination. TK-32/33 add an Azure VM template, encrypted backup and health timers with disposable recovery checks. TK-34 includes the sidebar and Settings changes from #50. Password integration awaits the separate authentication handoff. No cloud resources provisioned.

## TK-38 · Academic discovery (v1.1.0 groundwork)

Academic profile, independent eligibility status, structured requirements, host-type and urgency filters, AICTE authenticated Gmail link handling. Experimental anonymous catalogue connector is contract-tested and disabled by default pending permission; bounded live public JSON observations are documented. See [access investigation](AICTE-access.md).
