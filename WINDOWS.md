# TiroKors on Windows

Use Git, PowerShell 5.1 or newer and Docker Desktop with Linux containers. Use a private local directory outside cloud sync. The first build downloads images and packages. No local Node, Python, AI account or cloud subscription is required to run the app.

## Fresh installation

Check Docker Desktop first. The first command should print `linux`. The second should show Compose 2.20.2 or newer. Use a current Docker Desktop if Compose rejects the health check options.

```powershell
docker info --format '{{.OSType}}'
docker compose version
```

Follow the [quick start](README.md#start-on-windows). The helper records the Compose project name in a Git-ignored `.tirokors-project` file during Prepare or Start. A missing .env or a changed project name then blocks startup. Older copies without the marker need a manual check before first use. Startup waits for PostgreSQL, migration, API, worker check-in and the dashboard proxy. On the first visit, use **CopyToken** only to copy the setup secret. Never paste secrets or recovery codes into chat. [Login and recovery](docs/guides/02-first-run.md) explains how to recover access.

## Everyday commands

Run these from your installation folder. Use only the command you need.

| Action | PowerShell |
| --- | --- |
| Start or apply a configuration change | `.\scripts\local.ps1` |
| Start without opening a browser | `.\scripts\local.ps1 -NoBrowser` |
| Check running services and the anonymous session endpoint | `.\scripts\local.ps1 -Action Check` |
| Inspect stopped and running containers | `.\scripts\local.ps1 -Action Status` |
| Stop and keep the database | `.\scripts\local.ps1 -Action Stop` |
| Back up the running database | `pwsh -File .\scripts\local.ps1 -Action Backup` |

Backup requires PowerShell 7.4+ and Python 3.12. It defaults to `$HOME\TiroKorsBackups`. Use `-BackupRoot D:\PrivateBackups` to choose another private directory outside Git. The default helper expects the standard database name and user. [Verify the backup](docs/guides/10-backup-restore.md) before updating.

## Update an existing installation

1. In the original checkout run `git status --short --branch`, `docker compose ls -a` and `docker compose ps -a`. Confirm that you recognize the project and its database. If the old setup used an explicit `-p`, keep using that same project name on every Compose command. Stop if the original configuration is missing.
2. While the existing database is running, use the [backup guide](docs/guides/10-backup-restore.md). Save a private copy of your original `.env` separately. Preserve the signing key, database credentials and project name.
3. Review the target changes. For a clean checkout **already on release/v1.0.0-rc.1**, run `git pull --ff-only origin release/v1.0.0-rc.1`. For older branches, fetch the reviewed commit and check ancestry first. If a fast-forward fails, preserve the checkout and resolve the branch difference before updating. Never reset local work to force an upgrade.
4. Rerun the same startup method. The helper recognizes its generated `tirokors-<12 hex digits>` project names. For manual installations use `docker compose up -d --build --wait` with your original project options. Migration runs before the app starts.
5. Visit [the local dashboard](http://127.0.0.1:8080). An older installation may ask for its existing owner token once to set a password. Verify saved listings, resumes and settings. If an initialized installation unexpectedly asks for first setup or looks empty, stop and check the project and volume before entering anything.

## When startup fails

A completed migration exits with code 0. The other four services should be healthy. Check [troubleshooting](docs/guides/11-troubleshooting.md) for Docker, ports and login errors. Never run smoke tests, restore tests or volume removal commands against personal data.
