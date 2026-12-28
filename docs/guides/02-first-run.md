# 02 — First Run, Login, Shutdown & Updates

## 1. Open the Dashboard
Open your browser to:
```text
http://127.0.0.1:8080
```
TiroKors binds to `127.0.0.1` (loopback only) for single-owner local use.

## 2. Sign In and Workspace Defaults
1. Enter the `OWNER_TOKEN` from your `.env` file into **Owner token**.
2. Click **Sign in**.
3. The topbar displays **API online** when `/api/v1/health` is reachable. Click **Sign out** when finished to revoke your session cookie (`tk_session`).
4. In a fresh browser profile (when `tirokors-theme` is not yet set in `localStorage`), TiroKors defaults to **Light** mode with a unified light palette across all workspace and Settings views. Switch to **Dark** or **System** anytime under **Settings → Appearance** (`/#settings/appearance`).
5. Deep-linked routes are supported for primary views (`/#overview`, `/#discover`, `/#saved`, `/#applications`, `/#interviews`, `/#resumes`, `/#analytics`, `/#notifications`, `/#settings`) and individual Settings tabs (`/#settings/general`, `/#settings/appearance`, `/#settings/discovery`, `/#settings/roles`, `/#settings/ai`, `/#settings/gmail`, `/#settings/notifications`, `/#settings/privacy`, `/#settings/advanced`).
6. On desktop screens, the navigation sidebar rests as a compact `68px` icon rail and expands smoothly to `224px` when hovered or navigated by keyboard focus; on smaller viewports (`<= 820px`), open it from the topbar menu button.

## 3. Safe Shutdown & Restart
To stop TiroKors while preserving your PostgreSQL data volume (`pgdata`):
```powershell
docker compose down
```
To start again later:
```powershell
docker compose up -d
```

## 4. Updating Your Installation
```powershell
git pull origin main
docker compose up -d --build --wait
```
`migrate` automatically runs `alembic upgrade head` before `backend` starts.
