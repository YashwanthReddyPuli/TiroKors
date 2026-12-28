"""Offline regression tests for TK-21 + TK-23 company discovery audit."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

AUDIT_DIR = Path(__file__).resolve().parent
if str(AUDIT_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIT_DIR))

import audit_companies as audit


def test_offline_catalog_has_no_high_duplicate_conflicts() -> None:
    summary = audit.run_offline_check()
    assert summary["existing_enabled_ats"] == 76
    assert summary["spreadsheet_candidates"] == 44
    assert summary["big_tech_candidates"] == 8
    assert summary["high_duplicate_conflicts"] == []


def test_classification_rules_cover_verified_hold_and_rejected() -> None:
    gh_spec = audit.CandidateSpec(
        "SyntheticCorp",
        "additional_research",
        "AI",
        "greenhouse",
        "syntheticcorp",
        "https://job-boards.greenhouse.io/syntheticcorp",
    )
    assert audit.classify_probe_result(
        gh_spec, ok=True, raw_count=10, india_count=3, error_message=None, duplicate_risk="None detected"
    )[0] == "VERIFIED"
    assert audit.classify_probe_result(
        gh_spec, ok=True, raw_count=0, india_count=0, error_message=None, duplicate_risk="None detected"
    )[0] == "HOLD"
    assert audit.classify_probe_result(
        gh_spec, ok=True, raw_count=10, india_count=0, error_message=None, duplicate_risk="None detected"
    )[0] == "HOLD"
    assert audit.classify_probe_result(
        gh_spec,
        ok=False,
        raw_count=0,
        india_count=0,
        error_message="ConnectorError: Board not found (404)",
        duplicate_risk="None detected",
    )[0] == "REJECTED"
    assert audit.classify_probe_result(
        gh_spec,
        ok=True,
        raw_count=10,
        india_count=3,
        error_message=None,
        duplicate_risk="HIGH: Exact (greenhouse, syntheticcorp) already enabled in registry",
    )[0] == "HOLD"

    wd_spec = audit.CandidateSpec(
        "BigTech",
        "big_tech",
        "Semiconductor",
        "workday",
        "bigtech-wd",
        "https://careers.example.com",
        portal_note="No documented public API",
    )
    assert audit.classify_probe_result(
        wd_spec, ok=False, raw_count=0, india_count=0, error_message=None, duplicate_risk="None detected"
    )[0] == "HOLD"


def test_csv_formula_sanitization_neutralizes_dangerous_prefixes() -> None:
    assert audit.sanitize_csv_cell("=HYPERLINK(\"http://bad\")").startswith("'")
    assert audit.sanitize_csv_cell("+SUM(A1:A2)").startswith("'")
    assert audit.sanitize_csv_cell("-1+1").startswith("'")
    assert audit.sanitize_csv_cell("@cmd").startswith("'")
    assert audit.sanitize_csv_cell("Greenhouse") == "Greenhouse"


def test_deliverables_schema_and_counts_if_present() -> None:
    manifest_path = AUDIT_DIR / "company_manifest.json"
    if not manifest_path.exists():
        return
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["existing_enabled_ats_boards"] == 76
    assert 100 <= manifest["total_unique_verified_employers"] <= 150
    required_keys = {
        "official_careers_url",
        "ats_provider",
        "public_board_id",
        "documented_api_or_feed",
        "automation_permission_evidence",
        "india_hiring_evidence",
        "supported_access_method",
        "raw_listing_count",
        "india_listing_count",
        "eligible_cs_internship_count",
        "duplicate_risk",
        "verification_date",
        "classification",
        "classification_reason",
    }
    for row in manifest["records"]:
        assert required_keys.issubset(row.keys())

    with (AUDIT_DIR / "verified_companies.csv").open(encoding="utf-8") as fh:
        verified_rows = list(csv.DictReader(fh))
    assert len(verified_rows) == manifest["newly_verified_count"]
    assert all(r["classification"] == "VERIFIED" for r in verified_rows)
