#!/usr/bin/env bash
set -euo pipefail
target="restorecheck-${GITHUB_RUN_ID:-$$}"
root="$(mktemp -d)"
trap 'docker compose -p "$target" down -v; rm -rf "$root"' EXIT
bash ops/recovery/backup.sh tirokors "$root" .env
docker compose -p "$target" up --wait db
bash ops/recovery/restore.sh "$root"/tirokors-backup-* "$target" .env
check="$(docker compose -p "$target" exec -T db psql -U tirokors -d tirokors -tAc "SELECT (SELECT count(*) FROM applications),(SELECT count(*) FROM resumes),(SELECT count(*) FROM owner_sessions),(SELECT count(*) FROM mail_connection)")"
test "$check" = '1|1|0|0'
if bash ops/recovery/restore.sh "$root"/tirokors-backup-* "$target" .env; then exit 1; fi
