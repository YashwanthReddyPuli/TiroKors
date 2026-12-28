# 11 — Troubleshooting (Windows & Docker)

## 1. `dockerDesktopLinuxEngine: The system cannot find the file specified`
- **Cause:** Docker Desktop is not running.
- **Fix:** Start **Docker Desktop**, wait until the whale icon reports **Running**, and retry `docker compose up -d`.

## 2. Port `8080` Already in Use
- **Cause:** Another local service is bound to `127.0.0.1:8080`.
- **Fix:** Identify the owner with `Get-NetTCPConnection -LocalPort 8080 | Select-Object OwningProcess`. Check `docker compose ls -a` for an existing TiroKors installation before starting another. Leave unrelated services alone.

## 3. Setup or sign-in returns 503
- Check SESSION_SECRET (at least 32 random characters) and BOOTSTRAP_SECRET for a fresh installation.
- On upgrades restore the original .env including the legacy OWNER_TOKEN if used. Run `docker compose up -d`.

## 4. `503 {"status":"not_ready","database":"unavailable"}`
- **Cause:** PostgreSQL is still starting or `DATABASE_URL` in `.env` does not match `POSTGRES_PASSWORD`.
- **Fix:** Check `docker compose logs db migrate backend` and verify `.env`.

## 5. Worker unavailable or stale

Run `.\scripts\local.ps1 -Action Status` in a helper checkout. In a manual checkout run `docker compose ps -a`. The worker checks in after a successful database write. Check its recent logs locally with `docker compose logs --tail 40 worker` using the original project options. If Docker restarted after sleep, rerun the normal startup command and wait for a fresh check-in before starting another search.

## 6. `403 Missing X-TiroKors header` or `409 Application changed`
- **Cause:** Mutating API calls require the `X-TiroKors: 1` CSRF header (sent automatically by the UI), or the application revision changed after your last page load.
- **Fix:** Refresh the page in the browser and retry.
