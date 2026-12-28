# TK-05 Browser & Live-Source QA (`qa/discovery`)

Isolated Playwright end-to-end QA suite for TiroKors discovery, owner authentication, persistence across API restarts, settings, keyboard/mobile UX, and live verified-board discovery.

## Safety Rules
- Uses an isolated Docker Compose project (`tirokors-qa-<random>`) with a fresh PostgreSQL volume (`down -v` on cleanup).
- Generates temporary random database, session, setup and test login secrets at runtime; never reads personal `.env` files.
- `.gitignore` excludes `node_modules/`, `test-results/`, `playwright-report/`, `.env.qa*`, cookies, and traces.
- Never submits applications, visits external apply forms, or sends messages.

## Local Setup
```powershell
cd qa/discovery
npm ci
npx playwright install chromium
```

## Running the Isolated QA Suite
Start Docker Desktop. Use a clean PowerShell session with port 8080 available and no personal service variables. Then run from qa/discovery.
```powershell
.\scripts\run-isolated-qa.ps1
```

Or against an already-running isolated stack:
```powershell
$env:QA_OWNER_TOKEN = "<temporary-setup-secret>"
$env:QA_TEST_PASSWORD = "<temporary-password>"
$env:QA_BASE_URL = "http://127.0.0.1:8080"
npx playwright test
```
