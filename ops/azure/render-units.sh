#!/usr/bin/env bash
# Render units for the chosen, non-root VM administrator. Does not install them.
set -euo pipefail
account="${1:?VM administrator}"
dest="${2:?empty output directory}"
[[ "$account" =~ ^[a-z_][a-z0-9_-]{0,31}$ && "$account" != root ]] || exit 2
test -d "$dest"
set -C
for job in backup check; do
  sed "s/^User=.*/User=$account/" "ops/azure/tirokors-$job.service" > "$dest/tirokors-$job.service"
  cat "ops/azure/tirokors-$job.timer" > "$dest/tirokors-$job.timer"
done
