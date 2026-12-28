"""Formula-injection-safe CSV and JSON export helpers for analytics reports."""

from __future__ import annotations

import csv
import io

from app.analytics.insights import ExtendedAnalyticsReport
from app.analytics.schemas import ApplicationAnalyticsRecord

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: object) -> str:
    """Neutralize spreadsheet formula injection by prefixing dangerous leading characters."""
    text = "" if value is None else str(value)
    if text and (
        text[0] in _FORMULA_PREFIXES or text.lstrip().startswith(_FORMULA_PREFIXES) or "\r" in text
    ):
        return "'" + text
    return text


def export_applications_csv(records: list[ApplicationAnalyticsRecord]) -> str:
    """Export application analytics records to a formula-safe CSV string."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "application_id",
            "company",
            "title",
            "source_provider",
            "role_category",
            "resume_version_id",
            "status",
            "applied_at",
            "first_response_at",
            "interview_at",
        ]
    )
    for rec in records:
        writer.writerow(
            [
                sanitize_csv_cell(rec.application_id),
                sanitize_csv_cell(rec.company),
                sanitize_csv_cell(rec.title),
                sanitize_csv_cell(rec.source_provider),
                sanitize_csv_cell(rec.role_category),
                sanitize_csv_cell(rec.resume_version_id),
                sanitize_csv_cell(rec.status),
                sanitize_csv_cell(rec.applied_at.isoformat() if rec.applied_at else ""),
                sanitize_csv_cell(
                    rec.first_response_at.isoformat() if rec.first_response_at else ""
                ),
                sanitize_csv_cell(rec.interview_at.isoformat() if rec.interview_at else ""),
            ]
        )
    return buf.getvalue()


def export_report_json(report: ExtendedAnalyticsReport) -> str:
    """Export an ExtendedAnalyticsReport as deterministic indented JSON."""
    return report.model_dump_json(indent=2)
