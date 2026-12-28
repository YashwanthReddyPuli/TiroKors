#!/usr/bin/env bash
# Run from the checkout root. The recipient file must contain public keys only.
set -euo pipefail
umask 077
root="${1:?private backup directory}"
recipient="${2:?age recipients file}"
mkdir -p "$root"
exec 9>"$root/.backup.lock"
flock -n 9
work="$(mktemp -d "$root/.pending.XXXXXXXX")"
trap 'rm -rf -- "$work"' EXIT
bash ops/recovery/backup.sh tirokors "$work" .env
dump=("$work"/tirokors-backup-*)
test "${#dump[@]}" -eq 1
python3 ops/recovery/verify_manifest.py "${dump[0]}/manifest.json"
tar -C "${dump[0]}" -cf - manifest.json postgres.dump |
  age -R "$recipient" -o "$work/archive.age"
test -s "$work/archive.age"
target="$root/$(basename "${dump[0]}").tar.age"
ln "$work/archive.age" "$target"
echo "Encrypted archive ready: $target"
# Rotate only this project's completed archives after a new archive succeeded.
find "$root" -maxdepth 1 -type f -name 'tirokors-backup-tirokors-????????T??????Z.tar.age' -mtime +13 -delete
