import asyncio

from fastapi.testclient import TestClient

from app.discovery import screen
from app.discovery.catalog import PRESETS, categories_for
from app.discovery.registry import get_full_source_catalog
from app.discovery.schemas import NormalizedOpportunity
from app.main import app
from app.mcp_server import mcp


def sample(location="Bengaluru, IN", title="AI/ML Intern"):
    return NormalizedOpportunity(
        title=title,
        company="Synthetic",
        location=location,
        source_key="demo",
        source_name="demo",
        source_provider="manual",
        external_id="test",
    )


def test_catalog_and_access():
    boards = [s for s in get_full_source_catalog() if s.enabled and s.provider != "manual"]
    assert all(s.policy_status == "verified" for s in boards)
    assert len({(s.provider, s.external_key.casefold()) for s in boards}) == len(boards) >= 71
    client = TestClient(app)
    for path in ("notifications", "analytics?format=csv", "opportunities/x/materials/y"):
        assert client.get("/api/v1/" + path).status_code == 401
    assert client.post("/api/v1/gmail/connect").status_code == 403
    assert {t.name for t in asyncio.run(mcp.list_tools())} == {
        "internships",
        "application_counts",
        "due_followups",
    }


def test_screening_rules():
    for location, eligible in [
        ("Remote - India", True),
        ("IN", True),
        ("Gurugram", True),
        ("Remote APAC", False),
        ("Indianapolis, IN", False),
        ("Berlin, Germany", False),
    ]:
        row = sample(location)
        screen.locate(row)
        assert (row.eligibility_status == "eligible") == eligible
    job = sample()
    assert screen.role(job, None, []) == "Machine Learning"
    assert not screen.role(job, None, ["AI/ML"])
    assert not screen.compensation(job, 1)
    job.description = "INR 240000 per year"
    assert screen.compensation(job, 20000)
    assert not screen.compensation(job, 20001)


def test_boilerplate_is_not_role_evidence():
    for title in (
        "Talent Acquisition Intern",
        "Product Management Intern",
        "Software Engineer (CPD) - Winter Intern",
        "Sales Agents Intern",
    ):
        row = sample(title=title)
        row.description = "Our AI agents use machine learning and data analytics."
        assert screen.role(row, categories_for(PRESETS["AI & Data"]), []) is None
        if title.startswith(("Talent", "Sales")):
            assert screen.role(row, None, []) is None
    for title in (
        "AI & ML Intern",
        "AIML Internship",
        "Data-Analyst Intern",
        "Product Data Intern",
        "Agentic AI Intern",
        "ML Research Intern",
    ):
        assert screen.role(sample(title=title), None, [])
    assert screen.role(sample(title="GIS Intern"), {"Maps": ["GIS"]}, []) == "Maps"


def test_owner_filters_and_ambiguity():
    job = sample()
    job.description = "Python, PyTorch and SQL"
    screen.locate(job)
    check = screen.preference_rejection
    assert not check(job, {"locations": ["Bangalore"], "keywords": ["Java", "Python"]})
    assert check(job, {"required_skills": ["SQL", "C++"]}) == "required_skills"
    assert check(job, {"keywords": ["Java"]}) == "keywords"
    assert check(job, {"locations": ["Mumbai"]}) == "location"
    assert check(job, {"work_modes": ["remote"]}) == "work_mode"
    for location in ("Remote worldwide except India", "Carmel, IN", "WORK IN PARIS"):
        row = sample(location)
        screen.locate(row)
        assert row.eligibility_status != "eligible"


def test_duration_and_guaranteed_stipend():
    row = sample()
    row.description = "Stipend INR 15000 - 30000 / month"
    assert not screen.compensation(row, 20000)
    assert screen.compensation(row, 15000)
    row.internship_duration = "3 months"
    assert not screen.preference_rejection(row, {"duration_months": [3]})
    assert screen.preference_rejection(row, {"duration_months": [6]}) == "duration"


def test_specific_labels_override_ai_fallback():
    roles = {"Artificial Intelligence": ["ai"], "Agentic AI": ["agentic"]}
    assert screen.role(sample(title="Agentic AI Intern"), roles, []) == "Agentic AI"


def test_invalid_gmail_key_is_unconfigured(monkeypatch):
    from app.communications import live

    for name in live.GMAIL:
        monkeypatch.setenv(name, "invalid")
    assert not live.configured()


def test_all_cs_quant_and_custom_presets():
    from app.api.v1.core import Preferences

    roles = Preferences().roles
    assert roles == PRESETS["CS only"]
    cs = categories_for(roles)
    for title in ("Product Management", "Quant Trading", "Business Analyst", "UI/UX Design"):
        assert screen.role(sample(title=title + " Intern"), cs, []) is None
    for title in ("Quant Developer", "AI Engineer", "DevOps", "Cybersecurity", "IoT"):
        assert screen.role(sample(title=title + " Intern"), cs, []) is not None
    all_cs = categories_for(PRESETS["All CS + Quant"])
    for title, category in [
        ("Cybersecurity Intern", "Cybersecurity"),
        ("Intern - Cyber Security", "Cybersecurity"),
        ("IoT Engineering Internship", "IoT"),
        ("Internet of Things Intern", "IoT"),
        ("Full-Stack Developer Intern", "Full Stack"),
        ("DevOps Intern", "DevOps"),
        ("Software Engineer (CPD) - Winter Intern", "Software Engineer (SWE)"),
        ("Quant Research Intern", "Quant Research"),
        ("Quantitative Developer Intern", "Quant Development"),
        ("SDE Intern", "Software Development Engineer (SDE)"),
        ("Backend Software Engineer Intern", "Backend"),
        ("Embedded Firmware Intern", "Embedded Systems"),
        ("Data Engineer Intern", "Data Engineering"),
        ("Distributed Systems Intern", "Backend"),
        ("AI/ML Intern", "Machine Learning"),
    ]:
        job = sample(title=title)
        assert screen.role(job, all_cs, []) == category
        assert bool(screen.role(job, categories_for(PRESETS["Quant only"]), [])) == (
            category in PRESETS["Quant only"]
        )
    assert screen.role(sample(title="XR developer intern"), categories_for(["XR developer"]), [])
    assert not screen.role(sample(title="Sales Intern"), all_cs, [])


def test_remote_aliases_hybrid_and_unknown():
    from app.discovery.normalizer import classify_work_mode

    for location, title, expected in [
        ("Online - India", "IoT Intern", "remote"),
        ("Mumbai", "SDE Online Internship", "remote"),
        ("Remote India", "DevOps Intern", "remote"),
        ("Pune (Hybrid)", "Quant Intern", "hybrid"),
        ("Hyderabad - On-site", "Full stack intern", "onsite"),
        ("India", "Distributed Systems Intern", "unknown"),
        ("India", "Online Payments Backend Intern", "unknown"),
    ]:
        assert classify_work_mode(None, None, location, title) == expected
        row = sample(location, title)
        screen.locate(row)
        assert row.work_mode == expected
        assert not screen.preference_rejection(row, {"work_modes": ["remote", "hybrid", "onsite"]})
        assert bool(screen.preference_rejection(row, {"work_modes": ["remote"]})) == (
            expected != "remote"
        )


def test_updated_board_work_mode_preserves_saved_status():
    from app.discovery.deduplication import deduplicate_opportunities

    saved = sample()
    saved.source_provider = "lever"
    saved.work_mode = "onsite"
    saved.listing_status = "saved"
    latest = saved.model_copy(update={"work_mode": "remote", "listing_status": "active"})
    results, _, _, _ = deduplicate_opportunities([saved], [latest])
    assert results[0].listing_status == "saved"
    assert results[0].work_mode == "remote"
