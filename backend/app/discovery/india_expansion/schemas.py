"""Schemas for India-focused source expansion metadata and adapter health."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ExpandedSourceType = Literal["greenhouse", "lever", "ashby", "smartrecruiters"]
ConnectorLifecycleStatus = Literal["verified", "degraded", "unsupported", "manual_only"]


class ExpandedSourceMetadata(BaseModel):
    """Provenance and verification record for an India-hiring public ATS board."""

    company_name: str
    official_careers_url: str
    source_type: ExpandedSourceType
    verified_board_id: str
    verification_date: str
    india_hiring_evidence: str
    connector_status: ConnectorLifecycleStatus = "verified"
    supported_pagination: str
    known_limitations: str
    enabled: bool = True


class AdapterHealthReport(BaseModel):
    """Per-source execution and health telemetry."""

    source_type: str
    verified_board_id: str
    company_name: str
    status: Literal["operational", "degraded"]
    pages_fetched: int = 0
    raw_fetched: int = 0
    india_eligible_count: int = 0
    last_success_at: datetime | None = None
    error_type: str | None = None
    error_message: str | None = None


class ExpansionRunReport(BaseModel):
    """Aggregated report across all executed expansion sources."""

    sources_checked: int
    sources_succeeded: int
    sources_failed: int
    total_raw_fetched: int
    total_internships: int
    total_india_eligible: int
    deduplicated_count: int
    source_health: list[AdapterHealthReport] = Field(default_factory=list)
