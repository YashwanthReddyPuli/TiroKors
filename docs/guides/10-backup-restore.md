# 10 — Backup & Recovery (Windows & Linux)

Backups are stored **outside** the Git repository in a private local folder (e.g., `D:\TiroKorsBackups\`). Never commit `.dump`, `.sql`, or `.env` files.

## Back up a Windows helper installation

Use PowerShell 7.4+ and Python 3.12. From the original project folder with the database running, use the project-aware command below. The default destination is outside the checkout.

```powershell
pwsh -File .\scripts\local.ps1 -Action Backup
```

Save a separate secure copy of the matching .env. A local dump is unencrypted and contains private data, password hashes and recovery code digests. Store it on an encrypted device. The dump omits sessions, worker health and Gmail credentials. A restored database can bring back an earlier password and recovery codes. Reset them after recovery.

## Back up a manual installation or an older checkout

Run from the original checkout. Use the exact Compose project name from `docker compose ls -a`. The sample below assumes the default project `tirokors`. Replace both occurrences if yours differs. Supply `-DbUser` and `-DbName` for custom databases.
```powershell
# Dry-run first
.\ops\recovery\backup.ps1 -ComposeProject tirokors -OutputRoot D:\TiroKorsBackups -DryRun

# Create verified backup with SHA-256 manifest
.\ops\recovery\backup.ps1 -ComposeProject tirokors -OutputRoot D:\TiroKorsBackups
```

## Verifying Backup Integrity

Replace the sample folder with the exact directory printed by the backup. Check that the manifest contains your expected Compose project and migration revision.
```powershell
python .\ops\recovery\verify_manifest.py D:\TiroKorsBackups\tirokors-backup-tirokors-<stamp>\manifest.json
```

## Restoring into a Fresh Isolated Environment
Use a new project name. Sessions and Gmail credentials are excluded. Sign in again and reconnect Gmail after restoring. Protect dumps as private data. The checksum verifies integrity only.
`restore.ps1` refuses to overwrite a non-empty database unless you pass `-AllowOverwrite` and `-ConfirmToken RESTORE-<project>`.
```powershell
docker compose -p tirokors-restore up -d --wait db
.\ops\recovery\restore.ps1 -BackupDir D:\TiroKorsBackups\tirokors-backup-tirokors-<stamp> -TargetComposeProject tirokors-restore
```

## Recommended Retention
Keep **7 daily**, **4 weekly**, and **3 monthly** verified backups in a private OS-restricted directory.
