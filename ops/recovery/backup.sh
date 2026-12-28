#!/usr/bin/env bash
set -euo pipefail
umask 077

# Usage: ./backup.sh <compose_project> <output_root> [env_file] [db_user] [db_name] [--dry-run]
COMPOSE_PROJECT="${1:?Usage: backup.sh <compose_project> <output_root>}"
OUTPUT_ROOT="${2:?Usage: backup.sh <compose_project> <output_root>}"
ENV_FILE="${3:-}"
DB_USER="${4:-tirokors}"
DB_NAME="${5:-tirokors}"
DRY_RUN="${6:-}"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_DIR="${OUTPUT_ROOT}/tirokors-backup-${COMPOSE_PROJECT}-${STAMP}"

echo "Target Compose project: ${COMPOSE_PROJECT} (DB: ${DB_NAME})"
echo "Backup directory: ${BACKUP_DIR}"

if [ "${DRY_RUN}" = "--dry-run" ]; then
  echo "[DRY-RUN] Would create ${BACKUP_DIR} and run pg_dump (no .env or secrets)."
  exit 0
fi

mkdir -p "${BACKUP_DIR}"
COMPOSE_ARGS=(compose -p "${COMPOSE_PROJECT}")
if [ -n "${ENV_FILE}" ]; then
  COMPOSE_ARGS+=(--env-file "${ENV_FILE}")
fi

ALEMBIC_REV="$(docker "${COMPOSE_ARGS[@]}" exec -T db psql -U "${DB_USER}" -d "${DB_NAME}" -tAc "SELECT version_num FROM alembic_version LIMIT 1" | tr -d '[:space:]' || echo "unknown")"
docker "${COMPOSE_ARGS[@]}" exec -T db pg_dump -U "${DB_USER}" -d "${DB_NAME}" --exclude-table-data=owner_sessions --exclude-table-data=mail_connection --exclude-table-data=worker_status --format=custom --no-owner --no-acl > "${BACKUP_DIR}/postgres.dump"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 - "$SCRIPT_DIR" "$BACKUP_DIR" "$COMPOSE_PROJECT" "$ALEMBIC_REV" <<'PY'
import json
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from verify_manifest import build_manifest

m = build_manifest(
    backup_dir=Path(sys.argv[2]),
    project_name=sys.argv[3],
    alembic_revision=sys.argv[4],
    db_dump_file="postgres.dump",
)
(Path(sys.argv[2]) / "manifest.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
PY
echo "Backup completed at ${BACKUP_DIR}"
