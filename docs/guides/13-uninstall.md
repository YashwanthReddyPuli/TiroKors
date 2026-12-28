# 13 — Uninstall & Data Removal

## Safe Stop (Preserves All Data)
```powershell
docker compose down
```
Your PostgreSQL volume (`<project>_pgdata`), `.env`, and local backups remain intact.

## Complete Removal (Destructive)
> [!CAUTION]
> Passing `-v` permanently deletes the `pgdata` PostgreSQL volume, including all saved opportunities, uploaded resumes, preferences, and application history. Create a verified backup first (`10-backup-restore.md`).

```powershell
docker compose down -v
```

To remove the repository and local configuration completely:
1. Delete `.env` (contains your local `POSTGRES_PASSWORD` and authentication secrets).
2. Delete the cloned `TiroKors` folder.
3. Separately delete any private backups in `D:\TiroKorsBackups\` if no longer needed.
