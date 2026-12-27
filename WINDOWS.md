# TiroKors first run on Windows

This deployment helper uses the application from cec205af17e65daf8b421743aef3464f4f72cdf4. Feature development is frozen. No external credentials are needed. Keep your installation directory and .env private, outside shared or cloud-synced folders.

## Local agent checklist

1. Check Git, PowerShell 5.1 or later, WSL 2, virtualization, disk space and Docker Desktop with Compose v2. Start Docker Desktop and wait for Linux containers. Ask the owner if administrator access, a license acceptance, a restart or BIOS changes are required. Do not reboot automatically.
2. Use a fresh clone in $HOME/TiroKors-Local. Preserve existing folders, development work and Docker volumes. If this helper already owns the installation, reuse its directory and .env. Never replace a missing .env on a previous installation without locating its old credentials and volume. For unrelated installations, stop and report the conflict. Check that port 8080 is available or belongs to this install. Never stop unrelated services.
3. Verify the checkout SHA against the handoff. Confirm that only this guide, scripts/local.ps1 and .github/workflows/windows-bootstrap.yml differ from the application commit. Check git status and git check-ignore .env. Inspect scripts/local.ps1 before running it. Do not change execution policy permanently or bypass organizational restrictions.
4. Run from the checkout in PowerShell. The first command starts the stack and runs one public search. The second displays service status.

```powershell
.\scripts\local.ps1 -Discover
.\scripts\local.ps1 -Action Status
```

Expect db and backend healthy, frontend and worker running, migrate exited 0. The script verifies both health endpoints, creates a temporary login session, checks 72 role choices, optionally polls one search and signs its session out. The dashboard stays running on http://127.0.0.1:8080. Zero listings is valid. If all sources fail, report a connectivity problem separately from local startup. Check the dashboard returns HTTP 200 and anonymous /api/v1/auth/session returns 401.

5. Leave the dashboard open. The owner can copy their token locally with the command below, paste into Owner token, choose Sign in and clear the clipboard. Treat clipboard history as sensitive. Never put secrets in chat or logs.

```powershell
.\scripts\local.ps1 -Action CopyToken
# After login
Set-Clipboard -Value ' '
```

6. Report directory, SHA, service states, verification outcomes, source counts and any blockers. No feature work, real applications, outreach, account connections, database resets, synthetic test records, Git pushes, merges or releases. Do not run CI smoke or restore scripts on personal data. If startup fails, keep .env, inspect limited redacted logs, fix only local setup issues and retry. Use Start without -Discover for subsequent starts.

## Everyday commands

```powershell
.\scripts\local.ps1
.\scripts\local.ps1 -Action Status
.\scripts\local.ps1 -Action Stop
```

The helper uses a unique Compose project saved in .env. For troubleshooting run docker compose logs --tail 40 worker from this directory. Never use down -v. For backups use the actual printed project name in place of tirokors in the [recovery guide](docs/guides/10-backup-restore.md). Automatic discovery and optional integrations stay disabled on first install.
