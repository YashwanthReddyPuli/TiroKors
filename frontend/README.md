# TiroKors frontend

React + TypeScript + Vite foundation. Four navigable workspace sections, readable responsive empty states, and a real API connectivity check. The discovery, application, resume and preferences APIs are intentionally not mocked.

## Local development

Start the FastAPI server on port 8000, then run:

```sh
npm ci
npm run dev
```

Vite listens on loopback port 5173 and proxies `/api` to the backend. Use `npm run typecheck` and `npm run build` before merging. Run `npm audit` to check dependencies.

## Docker

The build stage compiles the frontend and an unprivileged Nginx container serves production assets on port 8080. Compose should map the selected local port to 8080, keep the backend service name `backend` on the internal network and expose the backend at port 8000 internally. Nginx forwards `/api/` requests unchanged, avoiding cross-origin setup for the browser.

## Integration contract

The shell requests `GET /api/v1/health` on mount and when the owner requests a new check. Failed, timed out, non-JSON or non-`ok` status responses are reported as unavailable. UI navigation is client-side via URL hash, so refresh retains the chosen section. Add actual discovery/application/resume/settings API clients only after their typed contracts are agreed.
