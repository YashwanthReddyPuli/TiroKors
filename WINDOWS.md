# TiroKors first run on Windows

Keep the checkout and .env private, outside shared or cloud-synced folders. No external credentials are required to start.

## Local agent checklist

1. Check Git, PowerShell 5.1 or later, WSL 2, virtualization, disk space and Docker Desktop with Compose v2. Start Docker Desktop and wait for Linux containers. Ask the owner if administrator access, a license acceptance, a restart or BIOS changes are required. Do not reboot automatically.
2. Use a fresh clone in $HOME/TiroKors-Local. Preserve existing folders, development work and Docker volumes. If this helper already owns the installation, reuse its directory and .env. Never replace a missing .env on a previous installation without locating its old credentials and volume. For unrelated installations, stop and report the conflict. Check that port 8080 is available or belongs to this install. Never stop unrelated services.
3. Verify the checkout SHA against the handoff. Check git status and git check-ignore .env. Inspect scripts/local.ps1 before running it. Do not change execution policy permanently or bypass organizational restrictions.
4. Run from the checkout in PowerShell. The first command starts the stack. The second displays service status.

```powershell
.\scripts\local.ps1
.\scripts\local.ps1 -Action Status
```

Expect db and backend healthy, frontend and worker running, migrate exited 0. The helper checks health, database readiness and public authentication status. Open http://127.0.0.1:8080. An anonymous GET /api/v1/auth/session returns authenticated=false.

5. On first use only, the owner can copy the setup secret locally with the command below. Paste it into setup, choose a password and save all eight recovery codes privately before confirming. Clear clipboard history. Later sign-ins use the password alone. Start discovery in the dashboard after signing in.

```powershell
.\scripts\local.ps1 -Action CopyToken
# After login
Set-Clipboard -Value ' '
```

6. Report directory, SHA, service states, verification outcomes, source counts and any blockers. No feature work, real applications, outreach, account connections, database resets, synthetic test records, Git pushes, merges or releases. Do not run CI smoke or restore scripts on personal data. If startup fails, keep .env, inspect limited redacted logs, fix only local setup issues and retry. Use Start for subsequent starts.

## Everyday commands

```powershell
.\scripts\local.ps1
.\scripts\local.ps1 -Action Status
.\scripts\local.ps1 -Action Stop
```

The helper uses a unique Compose project saved in .env. For troubleshooting run docker compose logs --tail 40 worker from this directory. Never use down -v. For backups use the actual printed project name in place of tirokors in the [recovery guide](docs/guides/10-backup-restore.md). Automatic discovery and optional integrations stay disabled on first install.
