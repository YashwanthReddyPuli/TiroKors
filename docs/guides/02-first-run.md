# 02 — First Run, Login, Shutdown & Updates

## 1. Open the Dashboard
Open your browser to:
```text
http://127.0.0.1:8080
```
TiroKors binds to `127.0.0.1` (loopback only) for single-owner local use.

## 2. First-Time Setup, Sign In & Recovery
1. **Fresh installation:** Enter your `BOOTSTRAP_SECRET` (from `.env`) once, choose a strong owner password (minimum 12 characters, passphrases up to 128 characters supported), save the 8 single-use recovery codes shown once, and confirm storage. Setup is permanently disabled afterward.
2. **Existing `OWNER_TOKEN` deployments:** After upgrading and running migrations (`0009_password_auth`), open the dashboard and enter your existing `OWNER_TOKEN` once as proof of ownership to set your password and generate recovery codes. Legacy `OWNER_TOKEN` Bearer login is disabled afterward.
3. **Normal sign in:** Enter your password (optionally check **Remember this device for 30 days**; default session is 12 hours).
4. **Account security & recovery:** Open **Settings → Security** (`/#settings/security`) to change your password, view/revoke active sessions, sign out of all devices, or regenerate recovery codes. If you lose both your password and all recovery codes, run `docker compose exec backend python -m app.core.auth_cli reset-password` on the host machine.

If you close setup before confirming the codes, enter the original setup secret and the same password again. Save the replacement codes and discard the earlier set. If you forgot either secret, use the host-only password reset above.

Back up the database and keep the matching .env separately in secure storage. Recovery codes depend on the exact SESSION_SECRET (or OWNER_TOKEN on legacy installations without SESSION_SECRET). Preserve that key across upgrades and restores. Restoring an older backup can restore an old password or previously used codes. Change the password and regenerate codes after restoring.

## 3. Safe Shutdown & Restart
To stop TiroKors while preserving your PostgreSQL data volume (`pgdata`):
```powershell
docker compose down
```
To start again later:
```powershell
docker compose up -d
```

## 4. Updating your installation

Follow the [upgrade checklist](../../WINDOWS.md#update-an-existing-installation). Keep the original project name and credentials. Compose runs Alembic before the backend and worker start. After setup you can clear BOOTSTRAP_SECRET and recreate the backend. Keep SESSION_SECRET unchanged. If the old OWNER_TOKEN is still providing the signing key, keep it private and unchanged as well.
