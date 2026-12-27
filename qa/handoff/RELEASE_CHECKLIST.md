# TiroKors v0.1.0 Release-Readiness Matrix

| Area | Status | Notes |
|---|---|---|
| Clean installation | **PASS (CI)** / **NOT VERIFIED (Local)** | Verified in GitHub Actions `compose` & `discovery-qa.yml` (`52067065427`); Docker Desktop not running locally |
| Owner authentication | **PASS** | Verified in PR #21 Actions run + PR #35 `test_privacy_readiness.py` |
| Persistent preferences | **PASS** | Verified in PR #21 Actions run (`Settings` reload persistence) |
| Live India internship discovery | **BLOCKED (needs #27 + #28)** | 10/10 boards succeed in PR #21, but 0 India-eligible until #27/#28 integrated |
| Source health | **PASS** | Verified in PR #21 (`Sources` drawer + honest `unsupported` status) |
| Resume management | **NOT VERIFIED (Live DB)** | Unit/API tested in `#22`; live Compose E2E (`#34`) pending |
| AI matching | **NOT VERIFIED (Live AI)** | Local deterministic match tested; live Ollama/Gemini/Groq/OpenAI unverified |
| Document generation | **BLOCKED (Integration)** | Implemented & unit-tested in `#16`/`#29`; awaiting wiring into `resumes.py` |
| Application approval | **NOT VERIFIED (Live DB)** | Implemented in `#25` & `#23`; live Compose E2E (`#34`) pending |
| Application tracking | **NOT VERIFIED (Live DB)** | Implemented in `#25`; live Compose E2E (`#34`) pending |
| Interview management | **NOT VERIFIED (Live DB)** | Implemented in `#25`; live Compose E2E (`#34`) pending |
| Analytics | **PASS (Unit)** / **NOT VERIFIED (Live DB)** | Core in `#25` + insights/exports in `#32` unit-tested |
| Gmail | **BLOCKED (Integration + OAuth)** | Standalone in `#30` (mocked HTTP); requires Codex wiring + owner Google Cloud project |
| Notifications | **BLOCKED (Integration)** | Standalone in `#31` (mocked HTTP/SMTP); requires Codex scheduler wiring |
| MCP | **NOT IMPLEMENTED** | `TK-11` owned by Codex |
| Privacy | **PASS (Unit/Static)** | 8/8 checks pass in `#35`; CI `gitleaks`/`pip-audit` still recommended |
| Backup and recovery | **PASS (Unit)** / **NOT VERIFIED (Live DB)** | Manifest/checksums pass in `#36`; live `pg_dump`/`pg_restore` pending Docker |
| Performance | **PASS (Local Synthetic)** | 100/1k/10k baseline measured in `#37` |
| Mobile support | **PASS (Discover)** / **NOT VERIFIED (Workspace)** | `390x844` Discover overflow verified in PR #21; `#33` workspace breakpoints visual check pending |
| Documentation | **PASS** | 14 Windows-first guides in `#38` (`docs/guides/`) |

## Required Owner Decisions
1. Approve closing superseded PRs (`#14`, `#15`, `#23`, `#24`) and merging Codex stack (`#20`, `#22`, `#25`).
2. Confirm whether `TK-11` (MCP) and `TK-09` (Gmail/Telegram) are required for `v0.1.0` or deferred to `v0.2.0`.
3. Provide Google Cloud OAuth test-user consent and Telegram/SMTP credentials only when ready for live external testing.
