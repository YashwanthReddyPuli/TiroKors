> Historical QA snapshot from an earlier branch. See [current feature status](../../docs/guides/14-feature-status.md) before acting on these findings.

# Test Evidence Summary

| Suite / Branch | Command | Executed / Result | Notes / Scope |
|---|---|---|---|
| PR #14 (`feat/discovery`) | `pytest -q` & `ruff check .` | 17 passed, lint clean | Mocked HTTPX connectors + API endpoints; live 10-board probe 10/10 ok (2383 raw → 205 interns → 51 India/review) |
| PR #15 (`feat/frontend`) | `npm run typecheck && npm run build` | 0 TS errors, 33 modules built | Static build check |
| PR #16 (`feat/documents`) | `pytest -q` & `ruff check .` | 9 passed, lint clean | PDF/DOCX generation + re-extraction round-trips |
| PR #18 (`feat/communications`) | `pytest -q` & `ruff check .` | 8 passed, lint clean | Mock transports & synthetic emails |
| PR #19 (`feat/workspace`) | `npm run typecheck && npm run build && node --test` | 0 errors, 3/3 unit passed | Formatters & TS compilation |
| PR #21 (`qa/discovery-browser`) | GitHub Actions run `52067065427` | **4/4 Playwright tests passed** (`9.8s`) | Isolated Compose + Chromium; live discovery: 10/10 ok, 2383 raw, 205 interns, 0 India-eligible |
| PR #23 (`feat/application-approval`) | `pytest -q` & `ruff check .` | 26 passed, 4 DB-skipped, lint clean | 3 approval tests + base suite |
| PR #24 (`feat/application-analytics`) | `pytest tests/test_analytics.py -v` | 2 passed, lint clean | Empty-data + IST bucketing |
| PR #26 (`qa/discovery-accuracy`) | `pytest -q test_discovery_accuracy.py` | 2 passed, lint clean | Live diagnostic: 2383 raw, 0 India-eligible |
| PR #27 (`feat/discovery-india-expansion`) | `pytest tests/test_india_expansion.py -v` | 4 passed, lint clean | Bounded live run: 26/26 ok, 6080 raw → 187 interns → 10 India-eligible |
| PR #28 (`feat/discovery-quality`) | `pytest tests/test_discovery_quality.py -v` | 5 passed, lint clean | 100% accuracy on 9-case labeled synthetic set |
| PR #29 (`feat/document-quality`) | `pytest tests/test_documents.py tests/test_document_quality.py -v` | 7 passed, lint clean | Short + 54-project multi-page PDF/DOCX round-trip |
| PR #30 (`feat/gmail-adapters`) | `pytest tests/test_communications.py tests/test_gmail_adapters.py -v` | 5 passed, lint clean | Mocked Google OAuth & Gmail REST API |
| PR #31 (`feat/notification-adapters`) | `pytest tests/test_communications.py tests/test_notification_adapters.py -v` | 6 passed, lint clean | Mocked Telegram & fake SMTP client |
| PR #32 (`feat/analytics-insights`) | `pytest tests/test_analytics.py tests/test_analytics_insights.py -v` | 6 passed, lint clean | Formula-safe CSV + insights |
| PR #33 (`feat/workspace-polish`) | `npm run typecheck && npm run build && node --test` | 0 errors, 3/3 unit passed | Added `AnalyticsPanel`, `SettingsPanel`, `WorkspaceSkeleton` |
| PR #34 (`qa/application-journey`) | `npx playwright test --list` | 1 test listed (unexecuted live) | Blocked locally: Docker Desktop not running |
| PR #35 (`qa/privacy-readiness`) | `pytest -v test_privacy_readiness.py` | 8 passed, lint clean | FastAPI `TestClient` + static scans |
| PR #36 (`feat/local-recovery`) | `pytest -v qa/recovery/test_recovery.py` + `backup.ps1 -DryRun` | 3 passed, dry-run ok | Live `pg_dump`/`pg_restore` unexecuted (no Docker) |
| PR #37 (`qa/performance`) | `pytest -v test_performance_and_reliability.py` | 2 passed (`29.65s`), lint clean | 100/1k/10k benchmarks + mocked failure recovery |
| PR #38 (`docs/user-guides`) | PowerShell token check + file verification | 14 guides verified | Live Compose commands unexecuted locally |
