# 10 — Backup & Recovery (Windows & Linux)

Backups are stored **outside** the Git repository in a private local folder (e.g., `D:\TiroKorsBackups\`). Never commit `.dump`, `.sql`, or `.env` files.

## Creating a Backup (PowerShell 7.4 or newer)
```powershell
# Dry-run first
.\ops\recovery\backup.ps1 -ComposeProject tirokors -OutputRoot D:\TiroKorsBackups -DryRun

# Create verified backup with SHA-256 manifest
.\ops\recovery\backup.ps1 -ComposeProject tirokors -OutputRoot D:\TiroKorsBackups
```

## Verifying Backup Integrity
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
