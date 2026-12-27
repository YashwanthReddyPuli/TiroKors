"""Discovery, opportunity inbox, source health, and preferences endpoints."""

from __future__ import annotations

from functools import lru_cache

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.discovery.schemas import (
    ConnectorHealth,
    DiscoveryRunResult,
    ListingStatus,
    ManualImportPayload,
    NormalizedOpportunity,
)
from app.discovery.service import DiscoveryService

router = APIRouter(tags=["discovery"])


@lru_cache
def get_discovery_service() -> DiscoveryService:
    return DiscoveryService()


class DiscoveryRunRequest(BaseModel):
    providers: list[str] | None = None
    include_unverified: bool = False


class LifecycleUpdateRequest(BaseModel):
    status: ListingStatus


class OpportunitiesResponse(BaseModel):
    items: list[NormalizedOpportunity]
    total: int


class SourcesResponse(BaseModel):
    items: list[ConnectorHealth]
    last_run: DiscoveryRunResult | None = None


@router.get("/opportunities", response_model=OpportunitiesResponse)
def list_opportunities(
    q: str | None = Query(default=None, max_length=200),
    role: str | None = Query(default=None, max_length=100),
    location: str | None = Query(default=None, max_length=100),
    work_mode: str | None = Query(default=None, max_length=32),
    source: str | None = Query(default=None, max_length=64),
    status: str | None = Query(default=None, max_length=32),
    india_only: bool = Query(default=True),
    sort: str = Query(default="newest"),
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
    return SourcesResponse(items=service.list_sources(), last_run=service.get_last_run())


@router.post("/discovery/runs", response_model=DiscoveryRunResult, status_code=202)
async def trigger_discovery_run(
    payload: DiscoveryRunRequest | None = None,
) -> DiscoveryRunResult:
    service = get_discovery_service()
    req = payload or DiscoveryRunRequest()
    return await service.run_discovery(
        providers=req.providers,
        include_unverified=req.include_unverified,
    )


@router.get("/preferences")
def get_preferences() -> dict[str, object]:
    return get_discovery_service().get_preferences()


@router.patch("/preferences")
def patch_preferences(patch: dict[str, object]) -> dict[str, object]:
    return get_discovery_service().update_preferences(patch)
