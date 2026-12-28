#!/usr/bin/env bash
# Only for the disposable CI deployment after scripts/smoke.py.
set -euo pipefail
umask 077
root="$(mktemp -d)"
target="agecheck-${GITHUB_RUN_ID:-$$}"
trap 'docker compose -p "$target" down -v; rm -rf -- "$root"' EXIT
age-keygen -o "$root/key" 2>/dev/null
age-keygen -y "$root/key" > "$root/public"
bash ops/azure/backup.sh "$root/archives" "$root/public"
bash ops/azure/check.sh "$root/archives"
mkdir "$root/restore"
age -d -i "$root/key" "$root"/archives/*.tar.age | tar -xf - -C "$root/restore"
docker compose -p "$target" up -d --wait db
bash ops/recovery/restore.sh "$root/restore" "$target" .env
rows="$(docker compose -p "$target" exec -T db psql -U tirokors -d tirokors -tAc 'SELECT count(*) FROM applications')"
test "$rows" = 1
printf 'broken' >> "$root/restore/postgres.dump"
if python3 ops/recovery/verify_manifest.py "$root/restore/manifest.json"; then
  echo 'Manifest verification accepted a corrupted backup' >&2
  exit 1
fi
