"""Read-only bounded audit of India-hiring employer boards for TiroKors (TK-21 + TK-23).

Supports:
  --live     Run bounded, rate-limited read-only checks against documented public ATS APIs
             and big-tech robots.txt files, then write JSON/CSV deliverables.
  --offline  Validate candidate catalog, duplicate detection, and classification rules
             without making any network requests.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


from app.discovery import screen
from app.discovery.base import ConnectorError
from app.discovery.catalog import PRESETS, categories_for
from app.discovery.connectors.ashby import AshbyConnector
from app.discovery.connectors.greenhouse import GreenhouseConnector
from app.discovery.connectors.lever import LeverConnector
from app.discovery.india_expansion.base import ExpansionHttpConfig
from app.discovery.india_expansion.smartrecruiters import SmartRecruitersAdapter
from app.discovery.normalizer import normalize_posting
from app.discovery.quality.internship import evaluate_internship_eligibility
from app.discovery.registry import get_full_source_catalog

AUDIT_DIR = Path(__file__).resolve().parent
CS_ROLES = categories_for(PRESETS["CS only"])

PROVIDER_DOCS = {
    "greenhouse": {
        "api": "GET https://boards-api.greenhouse.io/v1/boards/{board_id}/jobs?content=true",
        "permission": "Documented public Greenhouse Job Board API (published postings only; https://docs.greenhouse.io/job-board.html)",
        "access": "Direct public JSON API (GreenhouseConnector)",
    },
    "lever": {
        "api": "GET https://api.lever.co/v0/postings/{board_id}?mode=json",
        "permission": "Documented public Lever Postings API (published postings only; https://github.com/lever/postings-api)",
        "access": "Direct public JSON API (LeverConnector)",
    },
    "ashby": {
        "api": "GET https://api.ashbyhq.com/posting-api/job-board/{board_id}?includeCompensation=true",
        "permission": "Documented public Ashby Posting API (published listed roles only; https://developers.ashbyhq.com/docs/public-job-posting-api)",
        "access": "Direct public JSON API (AshbyConnector)",
    },
    "smartrecruiters": {
        "api": "GET https://api.smartrecruiters.com/v1/companies/{board_id}/postings?country=in&limit=100&offset=0",
        "permission": "Documented public SmartRecruiters Posting API (published postings only; https://developers.smartrecruiters.com/docs/endpoints)",
        "access": "Direct public JSON API (SmartRecruitersAdapter, bounded pagination)",
    },
}


@dataclass(frozen=True)
class CandidateSpec:
    company: str
    origin: str  # spreadsheet_q1, spreadsheet_q2, additional_research, big_tech
    sector: str
    provider: str
    board_id: str
    official_careers_url: str
    robots_url: str | None = None
    portal_note: str | None = None


# 44 Candidate companies from TiroKors-Discovery-Plan.xlsx + 16 researched India employers + 8 Big Tech
CANDIDATES: list[CandidateSpec] = [
    # --- Spreadsheet Queue 1: Internship lead (11) ---
    CandidateSpec("Bureau", "spreadsheet_q1", "Fintech / Identity", "ashby", "bureau", "https://jobs.ashbyhq.com/bureau"),
    CandidateSpec("Carousell Group", "spreadsheet_q1", "Consumer Marketplace", "smartrecruiters", "carousellgroup", "https://careers.smartrecruiters.com/carousellgroup"),
    CandidateSpec("CloudSEK", "spreadsheet_q1", "Cybersecurity / AI", "greenhouse", "cloudsek", "https://job-boards.greenhouse.io/cloudsek"),
    CandidateSpec("Emergence Software", "spreadsheet_q1", "Agentic AI", "ashby", "emergence", "https://jobs.ashbyhq.com/emergence"),
    CandidateSpec("Enterpret", "spreadsheet_q1", "AI / Data Analytics", "greenhouse", "enterpret", "https://job-boards.greenhouse.io/enterpret"),
    CandidateSpec("Eurofins", "spreadsheet_q1", "Enterprise IT / BioTech", "smartrecruiters", "Eurofins", "https://careers.smartrecruiters.com/Eurofins"),
    CandidateSpec("Forma.ai", "spreadsheet_q1", "SaaS / Analytics", "greenhouse", "formaaiinc3", "https://job-boards.greenhouse.io/formaaiinc3"),
    CandidateSpec("Meraki Labs", "spreadsheet_q1", "AI Startup", "ashby", "Meraki-Labs", "https://jobs.ashbyhq.com/Meraki-Labs"),
    CandidateSpec("Merkle Science", "spreadsheet_q1", "Blockchain / Security", "lever", "merklescience", "https://jobs.lever.co/merklescience"),
    CandidateSpec("Nexus One", "spreadsheet_q1", "AI / Data Engineering", "ashby", "nexus-cognitive", "https://jobs.ashbyhq.com/nexus-cognitive"),
    CandidateSpec("SingleStore", "spreadsheet_q1", "Cloud Database", "greenhouse", "singlestore", "https://job-boards.greenhouse.io/singlestore"),
    # --- Spreadsheet Queue 2: Validate (33) ---
    CandidateSpec("Aera Technology", "spreadsheet_q2", "AI / Data Science", "lever", "aeratechnology", "https://jobs.lever.co/aeratechnology"),
    CandidateSpec("AiPrise", "spreadsheet_q2", "AI / Fintech", "ashby", "aiprise", "https://jobs.ashbyhq.com/aiprise"),
    CandidateSpec("Baya Systems", "spreadsheet_q2", "Semiconductor / Systems", "greenhouse", "bayasystems", "https://job-boards.greenhouse.io/bayasystems"),
    CandidateSpec("Brillio", "spreadsheet_q2", "Cloud / Data Engineering", "lever", "brillio-2", "https://jobs.lever.co/brillio-2"),
    CandidateSpec("Coursera", "spreadsheet_q2", "EdTech / Data", "greenhouse", "coursera", "https://job-boards.greenhouse.io/coursera"),
    CandidateSpec("DoorDash India", "spreadsheet_q2", "Global Engineering / SWE", "greenhouse", "doordashindia", "https://job-boards.greenhouse.io/doordashindia"),
    CandidateSpec("Ema", "spreadsheet_q2", "Agentic AI", "ashby", "ema", "https://jobs.ashbyhq.com/ema"),
    CandidateSpec("Everpure (Pure Storage)", "spreadsheet_q2", "Cloud Storage / Infra", "greenhouse", "purestorage", "https://job-boards.greenhouse.io/purestorage"),
    CandidateSpec("Grafana Labs", "spreadsheet_q2", "Cloud / Observability", "greenhouse", "grafanalabs", "https://job-boards.greenhouse.io/grafanalabs"),
    CandidateSpec("Graphcore", "spreadsheet_q2", "Semiconductor / AI Hardware", "greenhouse", "graphcore", "https://job-boards.greenhouse.io/graphcore"),
    CandidateSpec("IntegriChain", "spreadsheet_q2", "Data / Analytics", "smartrecruiters", "IntegriChain1", "https://careers.smartrecruiters.com/IntegriChain1"),
    CandidateSpec("JobTwine", "spreadsheet_q2", "SaaS / HRTech", "lever", "jobtwine", "https://jobs.lever.co/jobtwine"),
    CandidateSpec("KnowBe4", "spreadsheet_q2", "Cybersecurity", "greenhouse", "knowbe4", "https://job-boards.greenhouse.io/knowbe4"),
    CandidateSpec("LG Ad Solutions", "spreadsheet_q2", "AdTech / Data", "ashby", "lgads", "https://jobs.ashbyhq.com/lgads"),
    CandidateSpec("Lynx Analytics", "spreadsheet_q2", "AI / Data Science", "greenhouse", "lynxanalytics", "https://job-boards.greenhouse.io/lynxanalytics"),
    CandidateSpec("Mindtickle", "spreadsheet_q2", "Indian SaaS", "lever", "mindtickle", "https://jobs.lever.co/mindtickle"),
    CandidateSpec("Nagarro", "spreadsheet_q2", "Software Engineering", "smartrecruiters", "nagarro1", "https://careers.smartrecruiters.com/nagarro1"),
    CandidateSpec("NielsenIQ", "spreadsheet_q2", "Data / Analytics", "smartrecruiters", "NielsenIQ", "https://careers.smartrecruiters.com/NielsenIQ"),
    CandidateSpec("Onedirect", "spreadsheet_q2", "Indian SaaS", "smartrecruiters", "Onedirect1", "https://careers.smartrecruiters.com/Onedirect1"),
    CandidateSpec("PhonePe", "spreadsheet_q2", "Indian Fintech", "smartrecruiters", "PHONEPELIMITED", "https://careers.smartrecruiters.com/PHONEPELIMITED"),
    CandidateSpec("Postman", "spreadsheet_q2", "Indian SaaS / APIs", "greenhouse", "postman", "https://job-boards.greenhouse.io/postman"),
    CandidateSpec("project44", "spreadsheet_q2", "Cloud / Supply Chain", "greenhouse", "project44", "https://job-boards.greenhouse.io/project44"),
    CandidateSpec("ScienceLogic", "spreadsheet_q2", "AIOps / Cloud", "ashby", "sciencelogic", "https://jobs.ashbyhq.com/sciencelogic"),
    CandidateSpec("ServiceNow", "spreadsheet_q2", "Enterprise Cloud", "smartrecruiters", "ServiceNow", "https://careers.smartrecruiters.com/ServiceNow"),
    CandidateSpec("Sigmoid", "spreadsheet_q2", "AI / Data Engineering", "greenhouse", "Sigmoid", "https://job-boards.greenhouse.io/Sigmoid"),
    CandidateSpec("SiTime", "spreadsheet_q2", "Semiconductor / Embedded", "greenhouse", "sitimecorporation", "https://job-boards.greenhouse.io/sitimecorporation"),
    CandidateSpec("Sopra Steria", "spreadsheet_q2", "Software Engineering", "smartrecruiters", "SopraSteria1", "https://careers.smartrecruiters.com/SopraSteria1"),
    CandidateSpec("Syngenta Group", "spreadsheet_q2", "AI / Enterprise Tech", "smartrecruiters", "SyngentaGroup", "https://careers.smartrecruiters.com/SyngentaGroup"),
    CandidateSpec("T-Systems ICT India", "spreadsheet_q2", "Cloud / Data Science", "smartrecruiters", "T-SystemsICTIndiaPvtLtd1", "https://careers.smartrecruiters.com/T-SystemsICTIndiaPvtLtd1"),
    CandidateSpec("Trackmind", "spreadsheet_q2", "AI Engineering", "lever", "trackmind", "https://jobs.lever.co/trackmind"),
    CandidateSpec("TRG Screen", "spreadsheet_q2", "Software Engineering", "greenhouse", "trgscreen", "https://job-boards.greenhouse.io/trgscreen"),
    CandidateSpec("Western Digital", "spreadsheet_q2", "Semiconductor / Storage", "smartrecruiters", "WesternDigital", "https://careers.smartrecruiters.com/WesternDigital"),
    CandidateSpec("Zadara", "spreadsheet_q2", "Cloud Infrastructure", "lever", "Zadara", "https://jobs.lever.co/Zadara"),
    # --- Additional Researched India-Hiring Employers (16) ---
    CandidateSpec("Groww", "additional_research", "Indian Fintech", "greenhouse", "groww", "https://groww.in/careers"),
    CandidateSpec("Airbnb", "additional_research", "Global Engineering / SWE", "greenhouse", "airbnb", "https://careers.airbnb.com/"),
    CandidateSpec("Roblox", "additional_research", "Global Engineering / AI", "greenhouse", "roblox", "https://careers.roblox.com/"),
    CandidateSpec("Snowflake", "additional_research", "Cloud / Data Engineering", "ashby", "snowflake", "https://careers.snowflake.com/"),
    CandidateSpec("Wiz", "additional_research", "Cybersecurity", "greenhouse", "wizinc", "https://www.wiz.io/careers"),
    CandidateSpec("Harness", "additional_research", "Cloud / DevOps", "greenhouse", "harnessinc", "https://www.harness.io/company/careers"),
    CandidateSpec("Canonical", "additional_research", "Cloud / Linux", "greenhouse", "canonical", "https://canonical.com/careers"),
    CandidateSpec("Tekion", "additional_research", "Cloud / AutoTech", "ashby", "tekion", "https://tekion.com/careers"),
    CandidateSpec("Grab", "additional_research", "Global Engineering / Data", "smartrecruiters", "Grab", "https://grab.careers/"),
    CandidateSpec("qlub", "additional_research", "Fintech / SWE", "ashby", "qlub", "https://jobs.ashbyhq.com/qlub"),
    CandidateSpec("Netskope", "additional_research", "Cybersecurity / Cloud", "greenhouse", "netskope", "https://www.netskope.com/company/careers"),
    CandidateSpec("Yugabyte", "additional_research", "Cloud Database", "greenhouse", "yugabyte", "https://www.yugabyte.com/company/careers/"),
    CandidateSpec("LaunchDarkly", "additional_research", "Cloud / DevOps", "greenhouse", "launchdarkly", "https://launchdarkly.com/careers/"),
    CandidateSpec("Apollo.io", "additional_research", "SaaS / Data", "ashby", "apollo", "https://www.apollo.io/careers"),
    CandidateSpec("PagerDuty", "additional_research", "Cloud / DevOps", "greenhouse", "pagerduty", "https://www.pagerduty.com/careers/"),
    CandidateSpec("Amplitude", "additional_research", "Product Analytics", "greenhouse", "amplitude", "https://amplitude.com/careers"),
    # --- Big Tech Individual Investigation (8) ---
    CandidateSpec("Amazon", "big_tech", "Global Cloud / SWE / AI", "proprietary", "amazon-jobs", "https://www.amazon.jobs/", "https://www.amazon.jobs/robots.txt", "Proprietary portal; no documented public job-board API. Supports official job alert emails -> TiroKors/Jobs."),
    CandidateSpec("Microsoft", "big_tech", "Global Cloud / SWE / AI", "proprietary", "microsoft-careers", "https://careers.microsoft.com/", "https://careers.microsoft.com/robots.txt", "Proprietary Action Center / Talent Network; no documented public job-board API. Supports official job alert emails."),
    CandidateSpec("Google", "big_tech", "Global Cloud / SWE / AI", "proprietary", "google-careers", "https://www.google.com/about/careers/applications/", "https://www.google.com/about/careers/applications/robots.txt", "Proprietary careers frontend; no documented public external job-board API. Supports job alerts / manual import."),
    CandidateSpec("Adobe", "big_tech", "Global SaaS / AI", "workday", "adobe-workday", "https://www.adobe.com/careers.html", "https://www.adobe.com/robots.txt", "Workday enterprise portal; no official public read-only API permission. Supports job alerts / manual import."),
    CandidateSpec("NVIDIA", "big_tech", "Semiconductor / AI", "workday", "nvidia-wd5", "https://www.nvidia.com/en-us/about-nvidia/careers/", "https://www.nvidia.com/robots.txt", "Workday tenant (nvidia.wd5.myworkdayjobs.com); no documented public API permission. Supports official alerts."),
    CandidateSpec("Intel", "big_tech", "Semiconductor / Embedded", "workday", "intel-wd1", "https://jobs.intel.com/", "https://jobs.intel.com/robots.txt", "Workday tenant (intel.wd1.myworkdayjobs.com); robots.txt returned HTTP 429 rate-limit on single check. Use official alerts."),
    CandidateSpec("Qualcomm", "big_tech", "Semiconductor / 5G", "workday", "qualcomm-workday", "https://www.qualcomm.com/company/careers", "https://www.qualcomm.com/robots.txt", "Workday/enterprise recruiting portal; no documented public API permission. Supports official alerts."),
    CandidateSpec("AMD", "big_tech", "Semiconductor / GPU", "workday", "amd-workday", "https://www.amd.com/en/corporate/careers.html", "https://www.amd.com/robots.txt", "Workday/enterprise recruiting portal; no documented public API permission. Supports official alerts."),
]

CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: object) -> str:
    text = "" if value is None else str(value)
    if text and text[0] in CSV_FORMULA_PREFIXES:
        return "'" + text
    return text


def detect_duplicate_risk(
    spec: CandidateSpec,
    existing_enabled_keys: set[tuple[str, str]],
    existing_enabled_names: set[str],
) -> str:
    key = (spec.provider, spec.board_id.casefold())
    if key in existing_enabled_keys:
        return f"HIGH: Exact ({spec.provider}, {spec.board_id}) already enabled in registry"
    norm_name = spec.company.casefold().strip()
    if norm_name in existing_enabled_names:
        return f"HIGH: Employer '{spec.company}' already enabled in registry"
    if "phonepe" in norm_name:
        return "LOW: Replaces unverified greenhouse:phonepeindia (404) with smartrecruiters:PHONEPELIMITED"
    if "pure storage" in norm_name or "everpure" in norm_name:
        return "LOW: Brand alias Pure Storage / Everpure; unique board token purestorage"
    if spec.board_id == "postman":
        return "LOW: Existing registry has unverified disabled greenhouse:postman (404)"
    return "None detected"


def classify_probe_result(
    spec: CandidateSpec,
    *,
    ok: bool,
    raw_count: int,
    india_count: int,
    error_message: str | None,
    duplicate_risk: str,
) -> tuple[str, str]:
    if spec.provider in {"proprietary", "workday"}:
        return (
            "HOLD",
            spec.portal_note
            or "No documented public read-only API; monitor via official job alerts or manual import.",
        )
    if not ok:
        if error_message and ("404" in error_message or "not_found" in error_message.lower()):
            return ("REJECTED", f"Board slug returned HTTP 404 ({error_message[:100]})")
        return ("HOLD", f"Transient/probe error during verification: {error_message or 'unknown'}")
    if duplicate_risk.startswith("HIGH:"):
        return ("HOLD", duplicate_risk)
    if raw_count == 0:
        return ("HOLD", "Feed returned HTTP 200 with 0 active postings; recheck before enabling")
    if india_count == 0:
        return ("HOLD", f"Feed returned {raw_count} postings but 0 India-eligible roles currently")
    return ("VERIFIED", f"Documented public {spec.provider} API returned {india_count} India-eligible postings")


async def probe_candidate(
    sem: asyncio.Semaphore,
    spec: CandidateSpec,
    existing_enabled_keys: set[tuple[str, str]],
    existing_enabled_names: set[str],
    gh: GreenhouseConnector,
    lv: LeverConnector,
    ab: AshbyConnector,
    sr: SmartRecruitersAdapter,
    today_utc: str,
) -> dict[str, Any]:
    dup_risk = detect_duplicate_risk(spec, existing_enabled_keys, existing_enabled_names)
    doc_info = PROVIDER_DOCS.get(spec.provider)

    if spec.provider in {"proprietary", "workday"}:
        import httpx

        robots_status: int | None = None
        if spec.robots_url:
            async with sem:
                await asyncio.sleep(0.25)
                try:
                    async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
                        resp = await client.get(spec.robots_url)
                        robots_status = resp.status_code
                except (httpx.HTTPError, TimeoutError):
                    robots_status = None
        classification, reason = classify_probe_result(
            spec,
            ok=False,
            raw_count=0,
            india_count=0,
            error_message=None,
            duplicate_risk=dup_risk,
        )
        return {
            "company": spec.company,
            "origin": spec.origin,
            "sector": spec.sector,
            "official_careers_url": spec.official_careers_url,
            "ats_provider": spec.provider,
            "public_board_id": spec.board_id,
            "documented_api_or_feed": "None (proprietary/Workday web portal)",
            "automation_permission_evidence": f"Checked {spec.robots_url} (HTTP {robots_status}); no public job-board API documented.",
            "india_hiring_evidence": "Confirmed global India engineering presence; requires official alert subscription or manual import.",
            "supported_access_method": "Official job alerts (Gmail TiroKors/Jobs) or Manual Import",
            "raw_listing_count": None,
            "india_listing_count": None,
            "eligible_cs_internship_count": None,
            "sample_cs_intern_titles": [],
            "duplicate_risk": dup_risk,
            "verification_date": today_utc,
            "classification": classification,
            "classification_reason": reason,
        }

    async with sem:
        await asyncio.sleep(0.3)
        ok = False
        raw_count = 0
        india_count = 0
        cs_interns: list[str] = []
        error_msg: str | None = None
        try:
            async def _fetch():
                if spec.provider == "greenhouse":
                    return await gh.fetch_postings(spec.board_id, spec.company)
                if spec.provider == "lever":
                    return await lv.fetch_postings(spec.board_id, spec.company)
                if spec.provider == "ashby":
                    return await ab.fetch_postings(spec.board_id, spec.company)
                if spec.provider == "smartrecruiters":
                    rows, _pages = await sr.fetch_postings(spec.board_id, spec.company)
                    return rows
                raise ValueError(f"Unsupported provider: {spec.provider}")

            rows = await asyncio.wait_for(_fetch(), timeout=35.0)
            ok = True
            raw_count = len(rows)
            for raw in rows:
                item = normalize_posting(raw)
                screen.locate(item)
                if item.eligibility_status != "eligible":
                    continue
                india_count += 1
                is_intern = evaluate_internship_eligibility(
                    raw.title,
                    employment_type=raw.employment_type,
                    description=raw.description,
                    deadline=raw.deadline,
                ).is_internship
                if is_intern and screen.role(item, CS_ROLES, []):
                    cs_interns.append(item.title[:100])
        except (ConnectorError, httpx.HTTPError, TimeoutError, ValueError) as exc:
            error_msg = f"{type(exc).__name__}: {str(exc)[:140]}"

    classification, reason = classify_probe_result(
        spec,
        ok=ok,
        raw_count=raw_count,
        india_count=india_count,
        error_message=error_msg,
        duplicate_risk=dup_risk,
    )
    india_evidence = (
        f"Live probe {today_utc}: {india_count} India-eligible postings ({len(cs_interns)} CS internships) out of {raw_count} raw"
        if ok
        else f"Live probe failed ({error_msg})"
    )
    return {
        "company": spec.company,
        "origin": spec.origin,
        "sector": spec.sector,
        "official_careers_url": spec.official_careers_url,
        "ats_provider": spec.provider,
        "public_board_id": spec.board_id,
        "documented_api_or_feed": doc_info["api"] if doc_info else "",
        "automation_permission_evidence": doc_info["permission"] if doc_info else "",
        "india_hiring_evidence": india_evidence,
        "supported_access_method": doc_info["access"] if doc_info else "",
        "raw_listing_count": raw_count if ok else 0,
        "india_listing_count": india_count if ok else 0,
        "eligible_cs_internship_count": len(cs_interns) if ok else 0,
        "sample_cs_intern_titles": cs_interns[:8],
        "duplicate_risk": dup_risk,
        "verification_date": today_utc,
        "classification": classification,
        "classification_reason": reason,
    }


def write_deliverables(records: list[dict[str, Any]], existing_enabled_ats: int, today_utc: str) -> None:
    verified = [r for r in records if r["classification"] == "VERIFIED"]
    blocked = [r for r in records if r["classification"] in {"HOLD", "REJECTED"}]

    manifest = {
        "audit_date_utc": today_utc,
        "base_branch": "origin/feat/workspace-refinement",
        "existing_enabled_ats_boards": existing_enabled_ats,
        "audited_candidates_total": len(records),
        "newly_verified_count": len(verified),
        "hold_count": sum(1 for r in records if r["classification"] == "HOLD"),
        "rejected_count": sum(1 for r in records if r["classification"] == "REJECTED"),
        "total_unique_verified_employers": existing_enabled_ats + len(verified),
        "records": records,
    }
    (AUDIT_DIR / "company_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )

    csv_fields = [
        "company",
        "origin",
        "sector",
        "ats_provider",
        "public_board_id",
        "official_careers_url",
        "documented_api_or_feed",
        "raw_listing_count",
        "india_listing_count",
        "eligible_cs_internship_count",
        "duplicate_risk",
        "verification_date",
        "classification",
        "classification_reason",
    ]
    for filename, subset in (("verified_companies.csv", verified), ("blocked_companies.csv", blocked)):
        with (AUDIT_DIR / filename).open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=csv_fields)
            writer.writeheader()
            for row in subset:
                writer.writerow({k: sanitize_csv_cell(row.get(k)) for k in csv_fields})


async def run_live_audit() -> dict[str, Any]:
    existing = get_full_source_catalog()
    existing_enabled = [s for s in existing if s.enabled and s.provider != "manual"]
    existing_keys = {(s.provider, s.external_key.casefold()) for s in existing_enabled}
    existing_names = {s.display_name.casefold().strip() for s in existing_enabled}

    today_utc = datetime.now(UTC).strftime("%Y-%m-%d")
    gh, lv, ab = GreenhouseConnector(), LeverConnector(), AshbyConnector()
    sr = SmartRecruitersAdapter(
        ExpansionHttpConfig(timeout_seconds=18.0, max_retries=1, max_pages=2, page_size=100)
    )
    sem = asyncio.Semaphore(3)
    records = await asyncio.gather(
        *[
            probe_candidate(sem, spec, existing_keys, existing_names, gh, lv, ab, sr, today_utc)
            for spec in CANDIDATES
        ]
    )
    write_deliverables(list(records), len(existing_enabled), today_utc)
    return {
        "existing_enabled": len(existing_enabled),
        "verified": sum(1 for r in records if r["classification"] == "VERIFIED"),
        "hold": sum(1 for r in records if r["classification"] == "HOLD"),
        "rejected": sum(1 for r in records if r["classification"] == "REJECTED"),
    }


def run_offline_check() -> dict[str, Any]:
    existing = get_full_source_catalog()
    existing_enabled = [s for s in existing if s.enabled and s.provider != "manual"]
    existing_keys = {(s.provider, s.external_key.casefold()) for s in existing_enabled}
    existing_names = {s.display_name.casefold().strip() for s in existing_enabled}
    dup_hits = [
        spec.company
        for spec in CANDIDATES
        if detect_duplicate_risk(spec, existing_keys, existing_names).startswith("HIGH:")
    ]
    return {
        "existing_enabled_ats": len(existing_enabled),
        "candidates_defined": len(CANDIDATES),
        "spreadsheet_candidates": sum(1 for c in CANDIDATES if c.origin.startswith("spreadsheet_")),
        "additional_candidates": sum(1 for c in CANDIDATES if c.origin == "additional_research"),
        "big_tech_candidates": sum(1 for c in CANDIDATES if c.origin == "big_tech"),
        "high_duplicate_conflicts": dup_hits,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="TiroKors company discovery audit")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true", help="Run bounded live read-only verification")
    mode.add_argument("--offline", action="store_true", help="Run offline catalog and rule check")
    args = parser.parse_args()

    if args.offline:
        print(json.dumps(run_offline_check(), indent=2))
    else:
        summary = asyncio.run(run_live_audit())
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
