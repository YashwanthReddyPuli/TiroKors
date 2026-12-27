import asyncio

from fastapi.testclient import TestClient

from app.discovery import screen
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
    assert len({(s.provider, s.external_key.casefold()) for s in boards}) == len(boards) >= 36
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
