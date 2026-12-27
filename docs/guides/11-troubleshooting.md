# 11 — Troubleshooting (Windows & Docker)

## 1. `dockerDesktopLinuxEngine: The system cannot find the file specified`
- **Cause:** Docker Desktop is not running.
- **Fix:** Start **Docker Desktop**, wait until the whale icon reports **Running**, and retry `docker compose up -d`.

## 2. Port `8080` Already in Use
- **Cause:** Another local service is bound to `127.0.0.1:8080`.
- **Fix:** Stop the conflicting local process (`Get-NetTCPConnection -LocalPort 8080`) before starting TiroKors.

## 3. `503 Configure OWNER_TOKEN in the server environment`
- **Cause:** `OWNER_TOKEN` in `.env` is missing or shorter than 32 characters.
- **Fix:** Set a 32+ character random `OWNER_TOKEN` in `.env` and run `docker compose up -d`.

## 4. `503 {"status":"not_ready","database":"unavailable"}`
- **Cause:** PostgreSQL is still starting or `DATABASE_URL` in `.env` does not match `POSTGRES_PASSWORD`.
- **Fix:** Check `docker compose logs db migrate backend` and verify `.env`.

## 5. `403 Missing X-TiroKors header` or `409 Application changed`
- **Cause:** Mutating API calls require the `X-TiroKors: 1` CSRF header (sent automatically by the UI), or the application revision changed after your last page load.
- **Fix:** Refresh the page in the browser and retry.
