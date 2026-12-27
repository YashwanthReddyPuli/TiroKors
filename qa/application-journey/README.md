# Full Application Journey QA (`qa/application-journey`)

Repeatable 23-step Playwright + API end-to-end QA suite targeting `origin/feat/applications` (`d9f7cb0`).

## Local Setup & Execution
```powershell
cd qa/application-journey
npm install
npx playwright install chromium
```

Start an isolated Docker Compose project with temporary random credentials, then run:
```powershell
$env:QA_OWNER_TOKEN = "<temporary-random-token>"
$env:QA_BASE_URL = "http://127.0.0.1:8080"
$env:QA_COMPOSE_PROJECT = "<isolated-project-name>"
npx playwright test
```
