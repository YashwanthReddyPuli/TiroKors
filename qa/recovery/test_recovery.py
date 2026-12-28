"""Unit tests for backup manifest creation, SHA-256 verification, and secret exclusion."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
RECOVERY_DIR = REPO_ROOT / "ops" / "recovery"
if str(RECOVERY_DIR) not in sys.path:
    sys.path.insert(0, str(RECOVERY_DIR))

from verify_manifest import build_manifest, compare_table_counts, verify_manifest


def test_manifest_build_and_verify_round_trip(tmp_path: Path):
    dump = tmp_path / "postgres.dump"
    dump.write_bytes(b"PGDMP-synthetic-test-payload")
    docs = tmp_path / "documents.zip"
    docs.write_bytes(b"PK-synthetic-docs")

    manifest = build_manifest(
        backup_dir=tmp_path,
        project_name="tirokors-qa-test",
        alembic_revision="0005_applications",
        db_dump_file="postgres.dump",
        docs_archive_file="documents.zip",
        table_counts={"opportunities": 3, "resumes": 2, "applications": 1},
    )
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    verified = verify_manifest(manifest_path, expected_alembic_revision="0005_applications")
    assert verified["compose_project"] == "tirokors-qa-test"
    assert verified["table_counts"]["opportunities"] == 3


def test_manifest_rejects_tampered_dump_version_mismatch_and_secrets(tmp_path: Path):
    dump = tmp_path / "postgres.dump"
    dump.write_bytes(b"PGDMP-original")
    manifest = build_manifest(
        backup_dir=tmp_path,
        project_name="tirokors-qa-test",
        alembic_revision="0005_applications",
        db_dump_file="postgres.dump",
    )
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    # Tamper with dump
    dump.write_bytes(b"PGDMP-tampered")
    with pytest.raises(ValueError, match="Checksum mismatch"):
        verify_manifest(manifest_path)

    # Version mismatch
    dump.write_bytes(b"PGDMP-original")
    with pytest.raises(ValueError, match="Alembic revision mismatch"):
        verify_manifest(manifest_path, expected_alembic_revision="0004_resumes")

    # Secret filename exclusion
    env_file = tmp_path / ".env"
    env_file.write_text("OWNER_TOKEN=secret", encoding="utf-8")
    with pytest.raises(ValueError, match="Refusing to include sensitive file"):
        build_manifest(
            backup_dir=tmp_path,
            project_name="tirokors-qa-test",
            alembic_revision="0005_applications",
            db_dump_file=".env",
        )


def test_compare_table_counts():
    ok, mismatches = compare_table_counts(
        {"opportunities": 3, "resumes": 2},
        {"opportunities": 3, "resumes": 2},
    )
    assert ok is True
    assert mismatches == []

    ok2, mismatches2 = compare_table_counts(
        {"opportunities": 3, "resumes": 2},
        {"opportunities": 2, "resumes": 2},
    )
    assert ok2 is False
    assert "opportunities" in mismatches2[0]
