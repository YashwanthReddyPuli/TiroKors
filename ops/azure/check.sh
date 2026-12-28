#!/usr/bin/env bash
set -euo pipefail
root="${1:?private backup directory}"
curl --noproxy '*' --fail --silent --show-error --max-time 10 http://127.0.0.1:8080/api/v1/ready >/dev/null
docker compose exec -T worker python - <<'PY'
from app.core.database import get_session_factory
from app.core.worker_status import snapshot

with get_session_factory()() as db:
    if snapshot(db)["state"] != "recent":
        raise SystemExit("Missing or stale worker heartbeat")
PY
find "$root" -maxdepth 1 -type f -name 'tirokors-backup-tirokors-????????T??????Z.tar.age' -size +0c -mmin -1560 -print -quit | grep -q . || {
  echo 'No encrypted backup in the last 26 hours' >&2
  exit 1
}
df -P "$root" /var/lib | awk 'NR > 1 && $5+0 >= 90 {print "Low disk space on " $6; exit 1}'
