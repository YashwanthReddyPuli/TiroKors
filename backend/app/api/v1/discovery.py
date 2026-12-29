"""Discovery, opportunity inbox, source health, and preferences endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select

from app.core.database import get_session_factory
from app.discovery.catalog import FAMILIES, PRESETS
from app.discovery.schemas import (
    ConnectorHealth,
    DiscoveryRunResult,
    ListingStatus,
    ManualImportPayload,
    NormalizedOpportunity,
)
from app.discovery.service import DiscoveryService
from app.discovery.worker import request_run
from app.models import Task

router = APIRouter(tags=["discovery"])


def get_discovery_service() -> DiscoveryService:
    return DiscoveryService()


class LifecycleUpdateRequest(BaseModel):
    status: ListingStatus


class OpportunitiesResponse(BaseModel):
    items: list[NormalizedOpportunity]
    total: int


class SourcesResponse(BaseModel):
    items: list[ConnectorHealth]
    last_run: DiscoveryRunResult | None = None


@router.get("/discovery/role-presets")
def role_presets():
    return {"presets": PRESETS, "groups": {k: list(v) for k, v in FAMILIES.items()}}


@router.get("/opportunities", response_model=OpportunitiesResponse)
def list_opportunities(
    q: str | None = Query(default=None, max_length=200),
    role: str | None = Query(default=None, max_length=100),
    location: str | None = Query(default=None, max_length=100),
    work_mode: str | None = Query(default=None, max_length=32),
    source: str | None = Query(default=None, max_length=64),
    status: str | None = Query(default=None, max_length=32),
    india_only: bool = Query(default=True),
    sort: str = Query(default="match"),
    min_score: int = Query(default=0, ge=0, le=100),
    hide_applied: bool = False,
    academic_status: str | None = Query(default=None, max_length=32),
    host_type: str | None = Query(default=None, max_length=32),
) -> OpportunitiesResponse:
    service = get_discovery_service()
    items = service.list_opportunities(
        q=q,
        role=role,
        location=location,
        work_mode=work_mode,
        source=source,
        status=status,
        india_only=india_only,
        sort=sort,
        min_score=min_score,
        hide_applied=hide_applied,
        academic_status=academic_status,
        host_type=host_type,
    )
    return OpportunitiesResponse(items=items, total=len(items))


@router.post("/opportunities/import", response_model=NormalizedOpportunity, status_code=201)
def import_opportunity(payload: ManualImportPayload) -> NormalizedOpportunity:
    service = get_discovery_service()
    return service.import_manual(payload)


@router.patch("/opportunities/{opportunity_id}/lifecycle", response_model=NormalizedOpportunity)
def update_opportunity_lifecycle(
    opportunity_id: str, payload: LifecycleUpdateRequest
) -> NormalizedOpportunity:
    service = get_discovery_service()
    updated = service.update_lifecycle(opportunity_id, payload.status)
    if updated is None:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    return updated


@router.get("/sources", response_model=SourcesResponse)
def list_sources() -> SourcesResponse:
    service = get_discovery_service()
    if not service.use_db:
        return SourcesResponse(items=service.list_sources(), last_run=service.get_last_run())
    with get_session_factory()() as db:
        report = db.scalar(
            select(Task.report)
            .where(Task.kind == "discovery", Task.status == "completed")
            .order_by(Task.created_at.desc())
            .limit(1)
        )
    if report:
        return SourcesResponse(items=report["sources"], last_run=report["summary"])
    return SourcesResponse(items=service.list_sources())


@router.post("/discovery/runs", status_code=202)
def trigger_discovery_run(full_sync: bool = False):
    return {"task_id": request_run(full_sync=full_sync)}
