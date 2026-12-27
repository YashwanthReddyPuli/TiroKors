# TiroKors Local Backup & Recovery Tooling (`ops/recovery`)

Standalone backup, manifest integrity verification, and isolated restore utilities for TiroKors PostgreSQL (`db` service in `compose.yaml`) and optional local document folders.

## Safety & Privacy Rules
- **Never commit backup dumps or manifests** (`ops/recovery/.gitignore` excludes `backups/`, `*.dump`, `*.sql`, `*.zip`, `.env*`).
- **Private storage:** Store backups outside the repository (e.g. `D:\TiroKorsBackups\` or `~/.tirokors-backups/` with restricted OS permissions).
- **No `.env` or secret inclusion:** `verify_manifest.py` and `backup.ps1` explicitly exclude `.env`, `*token*`, `*secret*`, `*key*`, and `*credential*`.
- **No accidental overwrites:** `restore.ps1` / `restore.sh` refuse to overwrite a non-empty database unless `-AllowOverwrite` and `-ConfirmToken RESTORE-<project>` are passed.

## Windows PowerShell Usage
```powershell
# 1. Dry-run backup
.\ops\recovery\backup.ps1 -ComposeProject tirokors -OutputRoot D:\TiroKorsBackups -DryRun

# 2. Execute backup
.\ops\recovery\backup.ps1 -ComposeProject tirokors -OutputRoot D:\TiroKorsBackups

# 3. Verify manifest integrity
python .\ops\recovery\verify_manifest.py D:\TiroKorsBackups\tirokors-backup-tirokors-<stamp>\manifest.json

# 4. Restore into a fresh isolated Compose project
.\ops\recovery\restore.ps1 -BackupDir D:\TiroKorsBackups\tirokors-backup-tirokors-<stamp> -TargetComposeProject tirokors-restore-test
```

## Linux Usage
```bash
./ops/recovery/backup.sh tirokors ~/.tirokors-backups
python3 ./ops/recovery/verify_manifest.py ~/.tirokors-backups/tirokors-backup-tirokors-<stamp>/manifest.json
./ops/recovery/restore.sh ~/.tirokors-backups/tirokors-backup-tirokors-<stamp> tirokors-restore-test
```

## Retention Guidance
- Keep **7 daily** backups, **4 weekly** backups, and **3 monthly** backups in encrypted/private local storage; prune older backups after verifying the newest manifest passes `verify_manifest.py`.

## Failure Handling
- **Checksum mismatch:** Do not restore; re-run `backup.ps1` or fall back to the previous verified backup.
- **Alembic revision mismatch:** Run `docker compose -p <target> run --rm migrate` to align schema, or restore into a matching code checkout.
