# 02 — First Run, Login, Shutdown & Updates

## 1. Open the Dashboard
Open your browser to:
```text
http://127.0.0.1:8080
```
TiroKors binds to `127.0.0.1` (loopback only) for single-owner local use.

## 2. Sign In
1. Enter the `OWNER_TOKEN` from your `.env` file into **Owner token**.
2. Click **Sign in**.
3. The topbar displays **API online** when `/api/v1/health` is reachable. Click **Sign out** when finished to revoke your session cookie (`tk_session`).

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
