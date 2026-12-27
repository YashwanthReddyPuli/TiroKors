"""Backup manifest creation, SHA-256 integrity verification, and version compatibility."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

SUPPORTED_SCHEMA_VERSION = 1
EXCLUDED_PATTERNS = (".env", "token", "secret", "credential", "key")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def is_excluded_secret_filename(name: str) -> bool:
    lower = name.lower()
    return any(pat in lower for pat in EXCLUDED_PATTERNS)


def build_manifest(
    *,
    backup_dir: Path,
    project_name: str,
    alembic_revision: str,
    db_dump_file: str,
    docs_archive_file: str | None = None,
    table_counts: dict[str, int] | None = None,
) -> dict[str, object]:
    artifacts: dict[str, dict[str, object]] = {}
    for rel in [db_dump_file, *( [docs_archive_file] if docs_archive_file else [] )]:
        if is_excluded_secret_filename(rel):
            raise ValueError(f"Refusing to include sensitive file in backup manifest: {rel}")
        target = backup_dir / rel
        if not target.is_file():
            raise FileNotFoundError(f"Missing backup artifact: {target}")
        artifacts[rel] = {
            "sha256": sha256_file(target),
            "size_bytes": target.stat().st_size,
        }

    return {
        "manifest_schema_version": SUPPORTED_SCHEMA_VERSION,
        "created_at_utc": datetime.now(UTC).isoformat(),
        "compose_project": project_name,
        "alembic_revision": alembic_revision,
        "artifacts": artifacts,
        "table_counts": table_counts or {},
    }


def verify_manifest(
    manifest_path: Path,
    *,
    expected_alembic_revision: str | None = None,
) -> dict[str, object]:
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if data.get("manifest_schema_version") != SUPPORTED_SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported manifest_schema_version: {data.get('manifest_schema_version')}"
        )
    if expected_alembic_revision and data.get("alembic_revision") != expected_alembic_revision:
        raise ValueError(
            f"Alembic revision mismatch: backup={data.get('alembic_revision')} "
            f"vs target={expected_alembic_revision}"
        )

    backup_dir = manifest_path.parent
    artifacts = data.get("artifacts", {})
    if not isinstance(artifacts, dict) or not artifacts:
        raise ValueError("Manifest contains no artifacts.")

    if "postgres.dump" not in artifacts:
        raise ValueError("Missing postgres.dump checksum")
    for rel, meta in artifacts.items():
        if rel not in ("postgres.dump","documents.zip") or (backup_dir/rel).is_symlink():
            raise ValueError("Unexpected artifact")
        if is_excluded_secret_filename(str(rel)):
            raise ValueError(f"Disallowed secret-like artifact in manifest: {rel}")
        target = backup_dir / str(rel)
        if not target.is_file():
            raise FileNotFoundError(f"Artifact missing: {target}")
        actual_hash = sha256_file(target)
        expected_hash = meta.get("sha256")
        if actual_hash != expected_hash:
            raise ValueError(f"Checksum mismatch for {rel}: expected {expected_hash}, got {actual_hash}")
    return data


def compare_table_counts(
    before: dict[str, int],
    after: dict[str, int],
) -> tuple[bool, list[str]]:
    mismatches: list[str] = []
    for table, expected_count in before.items():
        actual = after.get(table)
        if actual != expected_count:
            mismatches.append(f"{table}: expected {expected_count}, got {actual}")
    return len(mismatches) == 0, mismatches


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify TiroKors backup manifest and checksums.")
    parser.add_argument("manifest", type=Path, help="Path to manifest.json")
    parser.add_argument("--expected-alembic", default=None, help="Expected Alembic revision")
    args = parser.parse_args()
    try:
        data = verify_manifest(args.manifest, expected_alembic_revision=args.expected_alembic)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"VERIFICATION FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
    print(f"VERIFICATION PASSED: {len(data['artifacts'])} artifact(s) verified.")


if __name__ == "__main__":
    main()
