#!/usr/bin/env bash
set -euo pipefail
target="restorecheck-${GITHUB_RUN_ID:-$$}"
root="$(mktemp -d)"
trap 'docker compose -p "$target" down -v; rm -rf "$root"' EXIT
if [[ "${1:-}" == pwsh ]]; then
  pwsh -NoProfile -File ops/recovery/backup.ps1 -ComposeProject tirokors -OutputRoot "$root"
  restore() {
    pwsh -NoProfile -File ops/recovery/restore.ps1 -BackupDir "$root"/tirokors-backup-* -TargetComposeProject "$target"
  }
else
  bash ops/recovery/backup.sh tirokors "$root" .env
  restore() {
    bash ops/recovery/restore.sh "$root"/tirokors-backup-* "$target" .env
  }
fi
docker compose -p "$target" up --wait db
restore
check="$(docker compose -p "$target" exec -T db psql -U tirokors -d tirokors -tAc "SELECT (SELECT count(*) FROM applications),(SELECT count(*) FROM resumes),(SELECT count(*) FROM owner_sessions),(SELECT count(*) FROM mail_connection),(SELECT count(*) FROM owner_auth WHERE setup_completed),(SELECT count(*) FROM owner_recovery_codes WHERE used_at IS NULL)")"
test "$check" = '1|1|0|0|1|8'
if restore; then exit 1; fi
