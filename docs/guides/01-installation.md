# 01 — Installation (Windows & Docker Desktop)

For the automated installer use the [Windows helper](../../WINDOWS.md). The manual steps below are for a fresh checkout. Use [the upgrade path](../../WINDOWS.md#update-an-existing-installation) if you already have data.

## System Requirements
- **OS:** Windows 10/11 (64-bit) with WSL 2 enabled (or Linux/macOS)
- **Git:** Git for Windows
- **Docker:** Docker Desktop with Docker Compose 2.20.2 or newer (`docker compose version`)
- **Optional (local AI):** Ollama running on your host machine

## 1. Install and Start Docker Desktop
1. Install Docker Desktop for Windows and enable the WSL 2 backend.
2. Start **Docker Desktop** and wait until the engine status shows **Running**.
3. Verify Docker in PowerShell:
```powershell
docker info --format "{{.ServerVersion}}"
docker compose version
```

## 2. Clone the Repository
```powershell
git clone --branch release/v1.0.0-rc.1 https://github.com/YashwanthReddyPuli/TiroKors.git
cd TiroKors
```

## 3. Create `.env` and Generate Secure Credentials
Copy `.env.example` to `.env` (never commit `.env` to Git):
```powershell
Copy-Item .env.example .env
```

In a private PowerShell window, generate the database password and two independent secrets. The next block prints them. Keep your terminal private and avoid transcripts.
```powershell
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$b1 = New-Object byte[] 24; $rng.GetBytes($b1)
$b2 = New-Object byte[] 24; $rng.GetBytes($b2)
$pgPass = [Convert]::ToBase64String($b1) -replace "[^a-zA-Z0-9]", "a"
$b3 = New-Object byte[] 32; $rng.GetBytes($b3)
$sessionKey = [Convert]::ToBase64String($b2) -replace "[^a-zA-Z0-9]", "b"
Write-Host "POSTGRES_PASSWORD=$pgPass"
Write-Host "SESSION_SECRET=$sessionKey"
Write-Host "BOOTSTRAP_SECRET=$([BitConverter]::ToString($b3).Replace('-',''))"
```
Paste those values into `.env` so `POSTGRES_PASSWORD`, `DATABASE_URL`, `SESSION_SECRET` and `BOOTSTRAP_SECRET` are configured:
```ini
POSTGRES_DB=tirokors
POSTGRES_USER=tirokors
POSTGRES_PASSWORD=<generated-pg-password>
DATABASE_URL=postgresql+psycopg://tirokors:<generated-pg-password>@db:5432/tirokors
SESSION_SECRET=<session-key>
BOOTSTRAP_SECRET=<setup-secret>
AUTO_DISCOVERY=0
```

## 4. Build and Start TiroKors
```powershell
docker compose up -d --build --wait
```
This starts `db` (PostgreSQL 16), runs one-shot `migrate` (`alembic upgrade head`), and starts `backend`, `worker`, and `frontend` on `127.0.0.1:8080`.
