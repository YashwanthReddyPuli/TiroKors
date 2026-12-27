"""Orchestrates discovery runs, normalization, filtering, deduplication, and persistence."""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC, datetime
from typing import Protocol

import httpx
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_session_factory
from app.discovery.base import BaseConnector, ConnectorConfig, ConnectorError
from app.discovery.connectors import (
    AshbyConnector,
    GreenhouseConnector,
    LeverConnector,
    ManualConnector,
)
from app.discovery.deduplication import deduplicate_opportunities
from app.discovery.eligibility import evaluate_india_eligibility
from app.discovery.filters import classify_role_category, is_internship_posting
from app.discovery.normalizer import normalize_posting
from app.discovery.registry import get_full_source_catalog
from app.discovery.schemas import (
    ConnectorHealth,
    DiscoveryRunError,
    DiscoveryRunResult,
    ListingStatus,
    ManualImportPayload,
    NormalizedOpportunity,
    SourceCapability,
)
from app.models import Opportunity, OpportunitySource, Preference, Source

logger = logging.getLogger("tirokors.discovery.service")

DEFAULT_PREFERENCES: dict[str, object] = {
    "roles": [
        "Artificial Intelligence",
        "Machine Learning",
        "Data Science",
        "Data Analytics",
        "Data Engineering",
        "Agentic AI",
        "Generative AI",
        "Large Language Models",
        "Retrieval Augmented Generation",
        "Computer Vision",
        "Natural Language Processing",
        "Deep Learning",
        "MLOps",
        "AI Research",
        "Applied AI",
        "AI Engineering",
        "AI Automation",
    ],
    "keywords": ["intern", "internship", "python", "pytorch", "llm", "rag"],
    "excluded_keywords": ["senior", "staff", "principal", "director", "10+ years"],
    "required_skills": ["Python", "SQL"],
    "preferred_skills": ["PyTorch", "FastAPI", "LangGraph", "Docker"],
    "locations": ["India", "Bengaluru", "Hyderabad", "Pune", "Mumbai", "Delhi NCR", "Remote (India)"],
    "work_modes": ["remote", "hybrid", "onsite"],
    "stipend_min_inr": 0,
    "duration_months": [2, 3, 6],
    "discovery_frequency_hours": 12,
    "ai_provider": "gemini",
    "ai_model": "gemini-2.5-flash",
    "notifications": {"telegram": False, "email": False, "digest": True},
}


class DiscoveryPersistenceAdapter(Protocol):
    """Adapter contract for persisting discovery listings, provenance, and lifecycle changes."""

    def load_opportunities(self) -> list[NormalizedOpportunity]: ...

    def persist_opportunities(self, items: list[NormalizedOpportunity]) -> None: ...

    def update_lifecycle(self, opp_id: str, lifecycle: ListingStatus) -> None: ...


class DiscoveryService:
    """Coordinates source connectors, normalization, deduplication, and storage."""

    def __init__(
        self,
        catalog: list[SourceCapability] | None = None,
        config: ConnectorConfig | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        use_db: bool = True,
    ) -> None:
        self.catalog = catalog if catalog is not None else get_full_source_catalog()
        self.config = config or ConnectorConfig()
        self._transport = transport
        self.use_db = use_db
        self._connectors: dict[str, BaseConnector] = {
            "greenhouse": GreenhouseConnector(config=self.config, transport=transport),
            "lever": LeverConnector(config=self.config, transport=transport),
            "ashby": AshbyConnector(config=self.config, transport=transport),
        }
        self._manual = ManualConnector()
        self._opportunities: list[NormalizedOpportunity] = []
        self._health: dict[tuple[str, str], ConnectorHealth] = {
            (s.provider, s.external_key): ConnectorHealth(
                provider=s.provider,
                external_key=s.external_key,
                display_name=s.display_name,
                policy_status=s.policy_status,
                status="unsupported"
                if s.policy_status == "unsupported"
                else ("operational" if s.policy_status == "manual_only" else "unconfigured"),
                enabled=s.enabled,
                integration_method=s.integration_method,
                auth_required=s.auth_required,
                rate_limit_note=s.rate_limit_note,
            )
            for s in self.catalog
        }
        self._preferences: dict[str, object] = dict(DEFAULT_PREFERENCES)
        self._last_run: DiscoveryRunResult | None = None

    def list_sources(self) -> list[ConnectorHealth]:
        return list(self._health.values())

    def get_last_run(self) -> DiscoveryRunResult | None:
        return self._last_run

    def get_preferences(self) -> dict[str, object]:
        if self.use_db:
            try:
                with get_session_factory()() as session:
                    pref = session.get(Preference, 1)
                    if pref and isinstance(pref.settings, dict):
                        self._preferences = {**DEFAULT_PREFERENCES, **pref.settings}
            except (SQLAlchemyError, ValueError):
                pass
        return dict(self._preferences)

    def update_preferences(self, patch: dict[str, object]) -> dict[str, object]:
        current = self.get_preferences()
        updated = {**current, **patch}
        self._preferences = updated
        if self.use_db:
            try:
                with get_session_factory()() as session:
                    pref = session.get(Preference, 1)
                    if pref is None:
                        pref = Preference(id=1, settings=updated)
                        session.add(pref)
                    else:
                        pref.settings = updated
                    session.commit()
            except (SQLAlchemyError, ValueError):
                pass
        return dict(updated)

    def list_opportunities(
        self,
        *,
        q: str | None = None,
        role: str | None = None,
        location: str | None = None,
        work_mode: str | None = None,
        source: str | None = None,
        status: str | None = None,
        india_only: bool = True,
        sort: str = "newest",
    ) -> list[NormalizedOpportunity]:
        items = list(self._opportunities)
        if not items and self.use_db:
            items = self._load_from_db()

        filtered: list[NormalizedOpportunity] = []
        q_lower = q.lower().strip() if q else None
        loc_lower = location.lower().strip() if location else None

        for opp in items:
            if india_only and opp.eligibility_status == "ineligible":
                continue
            if status and opp.listing_status != status:
                continue
            if not status and opp.listing_status == "dismissed":
                continue
            if role and opp.role_category != role:
                continue
            if work_mode and opp.work_mode != work_mode:
                continue
            if source and opp.source_provider != source:
                continue
            if loc_lower and loc_lower not in (opp.location or "").lower():
                continue
            if q_lower:
                haystack = f"{opp.title} {opp.company} {opp.location or ''} {opp.description or ''}".lower()
                if q_lower not in haystack:
                    continue
            filtered.append(opp)

        if sort == "company":
            filtered.sort(key=lambda o: o.company.lower())
        elif sort == "title":
            filtered.sort(key=lambda o: o.title.lower())
        else:
            filtered.sort(
                key=lambda o: (o.posted_at or o.first_seen_at or datetime.min.replace(tzinfo=UTC)),
                reverse=True,
            )
        return filtered

    def update_lifecycle(self, opp_id: str, lifecycle: ListingStatus) -> NormalizedOpportunity | None:
        for opp in self._opportunities:
            if opp.id == opp_id:
                opp.listing_status = lifecycle
                if self.use_db:
                    self._update_db_lifecycle(opp_id, lifecycle)
                return opp
        return None

    def import_manual(self, payload: ManualImportPayload) -> NormalizedOpportunity:
        raw = self._manual.build_raw_posting(payload)
        normalized = normalize_posting(raw)
        normalized.role_category = classify_role_category(normalized) or "Artificial Intelligence"
        elig_status, elig_reason, country_code = evaluate_india_eligibility(normalized)
        normalized.eligibility_status = elig_status
        normalized.eligibility_reason = elig_reason
        normalized.country_code = country_code
        if not normalized.id:
            normalized.id = str(uuid.uuid4())

        merged, _, _, _ = deduplicate_opportunities(self._opportunities, [normalized])
        self._opportunities = merged
        if self.use_db:
            self._persist_opportunities([normalized])

        for item in self._opportunities:
            if (
                item.source_provider == normalized.source_provider
                and item.external_id == normalized.external_id
            ):
                return item
        return normalized

    async def run_discovery(
        self,
        providers: list[str] | None = None,
        include_unverified: bool = False,
        preferences: dict[str, object] | None = None,
    ) -> DiscoveryRunResult:
        """Execute discovery across enabled, permitted ATS sources with bounded concurrency."""
        started_at = datetime.now(UTC)
        prefs = preferences if preferences is not None else self.get_preferences()
        excluded = prefs.get("excluded_keywords")
        excluded_list = [str(x) for x in excluded] if isinstance(excluded, list) else None
        custom_cats_raw = prefs.get("custom_categories")
        custom_categories = (
            {str(k): [str(kw) for kw in v] for k, v in custom_cats_raw.items() if isinstance(v, list)}
            if isinstance(custom_cats_raw, dict)
            else None
        )

        targets = [
            s
            for s in self.catalog
            if s.provider in self._connectors
            and s.enabled
            and (s.policy_status == "verified" or include_unverified)
            and (not providers or s.provider in providers)
        ]

        semaphore = asyncio.Semaphore(self.config.max_concurrency)
        errors: list[DiscoveryRunError] = []
        raw_fetched = 0
        internships_kept = 0
        india_eligible_kept = 0
        succeeded = 0
        failed = 0
        incoming: list[NormalizedOpportunity] = []

        async def _fetch_one(cap: SourceCapability) -> list[NormalizedOpportunity]:
            nonlocal raw_fetched, internships_kept, india_eligible_kept, succeeded, failed
            connector = self._connectors[cap.provider]
            health = self._health[(cap.provider, cap.external_key)]
            async with semaphore:
                try:
                    raw_list = await connector.fetch_postings(cap.external_key, cap.display_name)
                except ConnectorError as exc:
                    failed += 1
                    health.status = "degraded"
                    health.last_error = exc.message
                    errors.append(
                        DiscoveryRunError(
                            provider=cap.provider,
                            external_key=cap.external_key,
                            error_type=exc.error_type,
                            message=exc.message,
                        )
                    )
                    return []
                except Exception as exc:
                    failed += 1
                    health.status = "degraded"
                    health.last_error = str(exc)
                    errors.append(
                        DiscoveryRunError(
                            provider=cap.provider,
                            external_key=cap.external_key,
                            error_type="unexpected_error",
                            message=str(exc),
                        )
                    )
                    return []

            succeeded += 1
            raw_fetched += len(raw_list)
            kept_for_source: list[NormalizedOpportunity] = []

            for raw in raw_list:
                if not is_internship_posting(raw.title, raw.employment_type, raw.description):
                    continue
                internships_kept += 1
                norm = normalize_posting(raw)
                category = classify_role_category(
                    norm,
                    custom_categories=custom_categories,
                    excluded_keywords=excluded_list,
                )
                if category is None:
                    continue
                norm.role_category = category
                elig_status, elig_reason, country_code = evaluate_india_eligibility(norm)
                norm.eligibility_status = elig_status
                norm.eligibility_reason = elig_reason
                norm.country_code = country_code
                if elig_status == "ineligible":
                    continue
                india_eligible_kept += 1
                norm.id = str(uuid.uuid4())
                kept_for_source.append(norm)

            health.status = "operational"
            health.last_success_at = datetime.now(UTC)
            health.last_error = None
            health.listings_count = len(kept_for_source)
            return kept_for_source

        results = await asyncio.gather(*(_fetch_one(cap) for cap in targets))
        for batch in results:
            incoming.extend(batch)

        merged, created_count, updated_count, deduplicated_count = deduplicate_opportunities(
            self._opportunities, incoming
        )
        self._opportunities = merged
        if self.use_db and incoming:
            self._persist_opportunities(incoming)

        finished_at = datetime.now(UTC)
        summary = DiscoveryRunResult(
            run_id=str(uuid.uuid4()),
            started_at=started_at,
            finished_at=finished_at,
            sources_checked=len(targets),
            sources_succeeded=succeeded,
            sources_failed=failed,
            raw_fetched=raw_fetched,
            internships_kept=internships_kept,
            india_eligible_kept=india_eligible_kept,
            created_count=created_count,
            updated_count=updated_count,
            deduplicated_count=deduplicated_count,
            errors=errors,
        )
        self._last_run = summary
        return summary

    def _persist_opportunities(self, items: list[NormalizedOpportunity]) -> None:
        try:
            with get_session_factory()() as session:
                for item in items:
                    source = self._get_or_create_source(session, item)
                    existing_link = session.execute(
                        select(OpportunitySource).where(
                            OpportunitySource.source_id == source.id,
                            OpportunitySource.external_id == item.external_id,
                        )
                    ).scalar_one_or_none()
                    if existing_link:
                        opp = session.get(Opportunity, existing_link.opportunity_id)
                        if opp:
                            opp.last_seen_at = datetime.now(UTC)
                            existing_link.last_seen_at = datetime.now(UTC)
                            item.id = str(opp.id)
                    else:
                        opp_uuid = uuid.UUID(item.id) if item.id else uuid.uuid4()
                        opp = Opportunity(
                            id=opp_uuid,
                            title=item.title[:300],
                            company=item.company[:250],
                            location=item.location[:250] if item.location else None,
                            country_code=item.country_code,
                            employment_type=item.employment_type[:50]
                            if item.employment_type
                            else "Internship",
                            description=item.description,
                            apply_url=item.apply_url,
                            lifecycle=item.listing_status,
                            posted_at=item.posted_at,
                        )
                        session.add(opp)
                        session.flush()
                        link = OpportunitySource(
                            source_id=source.id,
                            opportunity_id=opp.id,
                            external_id=item.external_id[:300],
                            original_url=item.source_url,
                        )
                        session.add(link)
                        item.id = str(opp.id)
                session.commit()
        except (SQLAlchemyError, ValueError) as exc:
            logger.warning("Skipping DB persistence (database unavailable): %s", exc)

    def _get_or_create_source(self, session: Session, item: NormalizedOpportunity) -> Source:
        source = session.execute(
            select(Source).where(
                Source.provider == item.source_provider,
                Source.external_key == item.source_key,
            )
        ).scalar_one_or_none()
        if source is None:
            source = Source(
                provider=item.source_provider,
                external_key=item.source_key,
                display_name=item.source_name,
                policy_status="verified" if item.source_provider != "manual" else "manual_only",
                enabled=True,
                config={},
            )
            session.add(source)
            session.flush()
        return source

    def _update_db_lifecycle(self, opp_id: str, lifecycle: ListingStatus) -> None:
        try:
            with get_session_factory()() as session:
                opp = session.get(Opportunity, uuid.UUID(opp_id))
                if opp:
                    opp.lifecycle = lifecycle
                    session.commit()
        except (SQLAlchemyError, ValueError):
            pass

    def _load_from_db(self) -> list[NormalizedOpportunity]:
        try:
            with get_session_factory()() as session:
                rows = session.execute(select(Opportunity)).scalars().all()
                loaded: list[NormalizedOpportunity] = []
                for row in rows:
                    loaded.append(
                        NormalizedOpportunity(
                            id=str(row.id),
                            external_id=str(row.id),
                            title=row.title,
                            company=row.company,
                            location=row.location,
                            country_code=row.country_code,
                            employment_type=row.employment_type,
                            description=row.description,
                            apply_url=row.apply_url,
                            source_name="Database",
                            source_provider="database",
                            source_key="persisted",
                            posted_at=row.posted_at,
                            first_seen_at=row.first_seen_at,
                            last_seen_at=row.last_seen_at,
                            listing_status=row.lifecycle,  # type: ignore[arg-type]
                        )
                    )
                self._opportunities = loaded
                return loaded
        except (SQLAlchemyError, ValueError):
            return []
