#!/usr/bin/env bash
set -euo pipefail

# Usage: ./restore.sh <backup_dir> <target_compose_project> [env_file] [db_user] [db_name]
BACKUP_DIR="${1:?Usage: restore.sh <backup_dir> <target_compose_project>}"
TARGET_PROJECT="${2:?Usage: restore.sh <backup_dir> <target_compose_project>}"
ENV_FILE="${3:-}"
DB_USER="${4:-tirokors}"
DB_NAME="${5:-tirokors}"
ALLOW_OVERWRITE="${ALLOW_OVERWRITE:-0}"
CONFIRM_TOKEN="${CONFIRM_TOKEN:-}"
DRY_RUN="${DRY_RUN:-0}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 "${SCRIPT_DIR}/verify_manifest.py" "${BACKUP_DIR}/manifest.json"

if [ "${DRY_RUN}" = "1" ]; then
  echo "[DRY-RUN] Manifest verified. Would restore postgres.dump into ${TARGET_PROJECT} (${DB_NAME})."
  exit 0
fi

COMPOSE_ARGS=(compose -p "${TARGET_PROJECT}")
if [ -n "${ENV_FILE}" ]; then
  COMPOSE_ARGS+=(--env-file "${ENV_FILE}")
fi

EXISTING="$(docker "${COMPOSE_ARGS[@]}" exec -T db psql -U "${DB_USER}" -d "${DB_NAME}" -tAc "SELECT COALESCE((SELECT count(*) FROM opportunities), 0) + COALESCE((SELECT count(*) FROM applications), 0)" | tr -d '[:space:]')"
if [ "${EXISTING:-0}" -gt 0 ] && [ "${ALLOW_OVERWRITE}" != "1" ]; then
  echo "Refusing to overwrite non-empty database (${EXISTING} rows). Set ALLOW_OVERWRITE=1 CONFIRM_TOKEN=RESTORE-${TARGET_PROJECT}." >&2
  exit 1
fi
if [ "${ALLOW_OVERWRITE}" = "1" ] && [ "${CONFIRM_TOKEN}" != "RESTORE-${TARGET_PROJECT}" ]; then
  echo "Invalid CONFIRM_TOKEN. Expected RESTORE-${TARGET_PROJECT}." >&2
  exit 1
fi

docker "${COMPOSE_ARGS[@]}" exec -T db pg_restore -U "${DB_USER}" -d "${DB_NAME}" --clean --if-exists --no-owner --no-acl < "${BACKUP_DIR}/postgres.dump"
docker "${COMPOSE_ARGS[@]}" exec -T db psql -U "${DB_USER}" -d "${DB_NAME}" -c "SELECT 'opportunities' AS tbl, count(*) FROM opportunities UNION ALL SELECT 'resumes', count(*) FROM resumes UNION ALL SELECT 'applications', count(*) FROM applications;"
