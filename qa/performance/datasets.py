"""Synthetic dataset generators for local performance and reliability benchmarks."""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta

from app.analytics.schemas import ApplicationAnalyticsRecord
from app.discovery.schemas import RawPosting
from docx import Document as DocxDocument

_CITIES = ("Bengaluru, India", "Hyderabad, India", "Pune, India", "Remote - India", "San Francisco, CA")
_ROLES = (
    "Machine Learning Intern",
    "Agentic AI Intern",
    "Data Science Intern",
    "Data Analytics Intern",
    "Generative AI Research Intern",
)


def generate_synthetic_postings(count: int) -> list[RawPosting]:
    now = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)
    items: list[RawPosting] = []
    for i in range(count):
        city = _CITIES[i % len(_CITIES)]
        role = _ROLES[i % len(_ROLES)]
        items.append(
            RawPosting(
                external_id=f"syn-{i}",
                title=role,
                company=f"SyntheticOrg-{i % 50}",
                location=city,
                work_mode_hint="remote" if "Remote" in city else "onsite",
                employment_type="Intern",
                description=(
                    f"<p>Synthetic posting #{i}. Python, PyTorch, FastAPI, SQL, Docker. "
                    f"Stipend: ₹{20000 + (i % 5) * 5000}/month for 6 months.</p>"
                ),
                apply_url=f"https://boards.greenhouse.io/syn{i % 50}/jobs/{i}",
                source_name="Synthetic Benchmark",
                source_provider="greenhouse",
                source_key=f"syn{i % 50}",
                posted_at=now - timedelta(hours=i % 720),
            )
        )
    return items


def generate_synthetic_application_history(count: int) -> list[ApplicationAnalyticsRecord]:
    base = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    statuses = ("applied", "interview", "rejected", "offer", "prepared")
    records: list[ApplicationAnalyticsRecord] = []
    for i in range(count):
        st = statuses[i % len(statuses)]
        applied_at = base + timedelta(hours=i * 2) if st != "prepared" else None
        resp_at = applied_at + timedelta(hours=18 + (i % 48)) if applied_at and st in ("interview", "rejected", "offer") else None
        records.append(
            ApplicationAnalyticsRecord(
                application_id=f"syn-app-{i}",
                company=f"SyntheticOrg-{i % 25}",
                title=_ROLES[i % len(_ROLES)],
                source_provider=("greenhouse", "lever", "ashby")[i % 3],
                role_category=("Machine Learning", "Agentic AI", "Data Science")[i % 3],
                resume_version_id=f"ver-{i % 4}",
                status=st,  # type: ignore[arg-type]
                applied_at=applied_at,
                first_response_at=resp_at,
                interview_at=(resp_at + timedelta(days=2)) if st == "interview" and resp_at else None,
            )
        )
    return records


def generate_synthetic_docx_bytes(version_index: int) -> bytes:
    doc = DocxDocument()
    doc.add_heading(f"Synthetic Candidate v{version_index}", level=1)
    doc.add_paragraph("candidate@example.edu.in | Bengaluru, India")
    doc.add_heading("Skills", level=2)
    doc.add_paragraph("Python, PyTorch, FastAPI, SQL, Docker, LangGraph, RAG")
    doc.add_heading("Experience", level=2)
    doc.add_paragraph(f"ML Intern at SyntheticOrg-{version_index}: built RAG evaluation pipeline.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
