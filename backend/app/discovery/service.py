"""Orchestrates discovery runs, normalization, filtering, deduplication, and persistence."""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections import Counter
from datetime import UTC, datetime
from typing import Protocol

import httpx

from app.discovery import screen, store
from app.discovery.academic import AcademicProfile, assess, deadline_utc, urgency_key
from app.discovery.base import BaseConnector, ConnectorConfig, ConnectorError
from app.discovery.catalog import CS_ROLES, FAMILIES, categories_for
from app.discovery.connectors import (
    AshbyConnector,
    GreenhouseConnector,
    LeverConnector,
    ManualConnector,
)
from app.discovery.connectors.aicte import AICTEConnector
from app.discovery.deduplication import deduplicate_opportunities
from app.discovery.india_expansion import SmartRecruitersAdapter
from app.discovery.india_expansion.base import ExpansionHttpConfig
from app.discovery.normalizer import normalize_posting
from app.discovery.pacing import ProviderGate
from app.discovery.quality.internship import evaluate_internship_eligibility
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
from app.skill_terms import mentions

logger = logging.getLogger("tirokors.discovery.service")

DEFAULT_PREFERENCES: dict[str, object] = {
    "roles": list(CS_ROLES),
    "keywords": [],
    "excluded_keywords": [],
    "required_skills": [],
    "preferred_skills": ["PyTorch", "FastAPI", "LangGraph", "Docker"],
    "locations": [
        "India",
        "Bengaluru",
        "Hyderabad",
        "Pune",
        "Mumbai",
        "Delhi NCR",
        "Remote (India)",
    ],
    "work_modes": ["remote", "hybrid", "onsite"],
    "stipend_min_inr": 0,
    "duration_months": [],
    "discovery_frequency_hours": 12,
    "ai_provider": "gemini",
    "ai_model": "",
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
        self.aicte = AICTEConnector(config=self.config, transport=transport)
        self._connectors: dict[str, BaseConnector] = {
            "smartrecruiters": SmartRecruitersAdapter(
                config=ExpansionHttpConfig(
                    timeout_seconds=15, max_pages=5, max_retries=self.config.max_retries
                ),
                transport=transport,
            ),
            "aicte": self.aicte,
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
            from app.api.v1.core import read_preferences

            return read_preferences().model_dump()
        return dict(self._preferences)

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
        sort: str = "match",
        min_score: int = 0,
        hide_applied: bool = False,
        academic_status: str | None = None,
        host_type: str | None = None,
    ) -> list[NormalizedOpportunity]:
        items = list(self._opportunities)
        if self.use_db:
            items = store.listings(hide_applied=hide_applied)

        filtered: list[NormalizedOpportunity] = []
        q_lower = q.lower().strip() if q else None
        loc_lower = location.lower().strip() if location else None

        role_filter = (
            FAMILIES.get(role[6:], {})
            if role and role.startswith("group:")
            else (categories_for([role]) if role else {})
        )
        if role == "group:CS only":
            role_filter = categories_for(CS_ROLES)
        preferred = (
            self.get_preferences().get("preferred_skills", []) if sort == "preferred" else []
        )
        profile = AcademicProfile.model_validate(self.get_preferences().get("academic_profile", {}))
        now = datetime.now(UTC)
        for opp in items:
            if screen.is_aicte(opp) and not screen.meets_aicte_stipend(opp):
                continue
            opp = opp.model_copy()
            opp.academic_status, opp.academic_reasons = assess(opp.academic_requirements, profile)
            if academic_status and opp.academic_status != academic_status:
                continue
            if host_type and opp.host_type != host_type:
                continue
            if opp.deadline and deadline_utc(opp.deadline) < now and opp.listing_status == "active":
                opp.listing_status = "expired"
            if not status and opp.listing_status == "expired":
                continue
            if min_score and (not opp.best_match or opp.best_match["score"] < min_score):
                continue
            if india_only and opp.eligibility_status != "eligible":
                continue
            if status and opp.listing_status != status:
                continue
            if not status and opp.listing_status == "dismissed":
                continue
            if (
                role
                and opp.role_category not in role_filter
                and (not role_filter or not screen.role(opp, role_filter, []))
            ):
                continue
            if work_mode and opp.work_mode != work_mode:
                continue
            if source and opp.source_provider != source:
                if not (
                    source == "aicte"
                    and (
                        opp.source_provider == "gmail"
                        and opp.source_key == "aicte-india.org"
                        or any(
                            p.get("provider") == "gmail"
                            and p.get("source_key") == "aicte-india.org"
                            for p in opp.provenance
                        )
                    )
                ):
                    continue
            if loc_lower and loc_lower not in (opp.location or "").lower():
                continue
            if q_lower:
                haystack = f"{opp.title} {opp.company} {opp.location or ''} {opp.description or ''}".lower()
                if q_lower not in haystack:
                    continue
            if preferred:
                text = opp.title + " " + (opp.description or "")
                opp = opp.model_copy(
                    update={
                        "preferred_skills": [
                            s for s in dict.fromkeys(preferred) if mentions(text, s)
                        ]
                    }
                )
            filtered.append(opp)

        if sort == "company":
            filtered.sort(key=lambda o: o.company.lower())
        elif sort == "title":
            filtered.sort(key=lambda o: o.title.lower())
        else:
            filtered.sort(
                key=lambda o: o.posted_at or o.first_seen_at or datetime.min.replace(tzinfo=UTC),
                reverse=True,
            )
        if sort == "match":
            filtered.sort(
                key=lambda item: item.best_match["score"] if item.best_match else -1, reverse=True
            )
        elif sort == "urgent":
            filtered.sort(key=lambda item: urgency_key(item, now))
        elif sort == "deadline":
            filtered.sort(
                key=lambda item: deadline_utc(item.deadline) or datetime.max.replace(tzinfo=UTC)
            )
        elif sort == "stipend":
            filtered.sort(
                key=lambda item: (
                    (item.stipend_min or item.stipend_max or 0)
                    if item.currency == "INR" and item.stipend_period == "monthly"
                    else -1
                ),
                reverse=True,
            )
        if preferred:
            filtered.sort(key=lambda item: len(item.preferred_skills), reverse=True)
        return filtered

    def update_lifecycle(
        self, opp_id: str, lifecycle: ListingStatus
    ) -> NormalizedOpportunity | None:
        if self.use_db:
            return store.set_status(opp_id, lifecycle)
        for opp in self._opportunities:
            if opp.id == opp_id:
                opp.listing_status = lifecycle
                return opp
        return None

    def import_manual(self, payload: ManualImportPayload) -> NormalizedOpportunity:
        raw = self._manual.build_raw_posting(payload)
        normalized = normalize_posting(raw)
        normalized.role_category = screen.role(normalized, None, [])
        screen.locate(normalized)
        if not normalized.id:
            normalized.id = str(uuid.uuid4())

        if self.use_db:
            store.merge([normalized])
        else:
            self._opportunities, *_ = deduplicate_opportunities(self._opportunities, [normalized])
        items = store.listings() if self.use_db else self._opportunities
        return next(item for item in items if item.id == normalized.id)

    async def run_discovery(
        self,
        providers: list[str] | None = None,
        include_unverified: bool = False,
        preferences: dict[str, object] | None = None,
    ) -> DiscoveryRunResult:
        """Execute discovery across enabled, permitted ATS sources with bounded concurrency."""
        started_at = datetime.now(UTC)
        prefs = preferences if preferences is not None else self.get_preferences()
        modes = prefs.get("work_modes") or []
        self.aicte.filters = {}
        if 0 < len(modes) < 3:
            self.aicte.filters["mode"] = ",".join(m.title() for m in modes)
        if prefs.get("aicte_skills"):
            self.aicte.filters["skills"] = ",".join(prefs["aicte_skills"])
        excluded = prefs.get("excluded_keywords")
        excluded_list = [str(x) for x in excluded] if isinstance(excluded, list) else None
        custom_cats_raw = prefs.get("custom_categories")
        custom_categories = (
            {
                str(k): [str(kw) for kw in v]
                for k, v in custom_cats_raw.items()
                if isinstance(v, list)
            }
            if isinstance(custom_cats_raw, dict)
            else None
        )

        if not custom_categories:
            custom_categories = categories_for(prefs.get("roles") or CS_ROLES)
        targets = [
            s
            for s in self.catalog
            if s.provider in self._connectors
            and s.enabled
            and (s.policy_status == "verified" or include_unverified or s.provider == "aicte")
            and (not providers or s.provider in providers)
        ]

        # Do not let one provider occupy every global slot while queued for pacing.
        limits = {key: asyncio.Semaphore(2) for key in self._connectors}
        for connector in self._connectors.values():
            connector.gate = ProviderGate()
        semaphore = asyncio.Semaphore(self.config.max_concurrency)
        errors: list[DiscoveryRunError] = []
        raw_fetched = 0
        internships_kept = 0
        india_eligible_kept = 0
        succeeded = 0
        failed = 0
        incoming: list[NormalizedOpportunity] = []
        rejected = Counter()

        async def _fetch_one(cap: SourceCapability) -> list[NormalizedOpportunity]:
            nonlocal raw_fetched, internships_kept, india_eligible_kept, succeeded, failed
            connector = self._connectors[cap.provider]
            health = self._health[(cap.provider, cap.external_key)]
            async with limits[cap.provider], semaphore:
                try:
                    try:
                        async with asyncio.timeout(
                            210 if connector is self.aicte and self.aicte.full_sync else 40
                        ):
                            raw_list = await connector.fetch_postings(
                                cap.external_key, cap.display_name
                            )
                    except TimeoutError as exc:
                        raise ConnectorError(
                            "timeout", "Board exceeded its fetch time budget"
                        ) from exc
                    if cap.provider == "smartrecruiters":
                        raw_list, _ = raw_list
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
                except Exception:
                    failed += 1
                    health.status = "degraded"
                    health.last_error = "Unexpected connector failure"
                    errors.append(
                        DiscoveryRunError(
                            provider=cap.provider,
                            external_key=cap.external_key,
                            error_type="unexpected_error",
                            message="Unexpected connector failure",
                        )
                    )
                    return []

            succeeded += 1
            raw_fetched += len(raw_list)
            kept_for_source: list[NormalizedOpportunity] = []

            detail_budget = 12
            missing_details = 0
            for raw in raw_list:
                try:
                    info = evaluate_internship_eligibility(
                        raw.title,
                        employment_type=raw.employment_type,
                        description=raw.description,
                        deadline=raw.deadline,
                    )
                    if info.is_expired or not info.is_internship:
                        rejected["expired" if info.is_expired else "non_internship"] += 1
                        continue
                    internships_kept += 1
                    norm = normalize_posting(raw)
                    norm.internship_duration = info.duration or norm.internship_duration
                    norm.role_category = screen.role(norm, custom_categories, excluded_list)
                    if not norm.role_category and cap.provider == "aicte":
                        norm.role_category = screen.catalogue_role(
                            norm,
                            raw.raw_metadata.get("catalogue_skills"),
                            custom_categories,
                            excluded_list,
                        )
                    if not norm.role_category:
                        rejected["role"] += 1
                        continue
                    screen.locate(norm)
                    if norm.eligibility_status != "eligible":
                        rejected[norm.eligibility_status] += 1
                        continue
                    if cap.provider == "smartrecruiters" and not raw.description:
                        if detail_budget:
                            detail_budget -= 1
                            try:
                                async with limits[cap.provider], semaphore, asyncio.timeout(7):
                                    raw.description = await connector.description(
                                        cap.external_key, raw.external_id
                                    )
                            except (ConnectorError, TimeoutError):
                                detail_budget = 0
                        if not raw.description:
                            missing_details += 1
                        else:
                            norm = normalize_posting(raw)
                            norm.role_category = screen.role(norm, custom_categories, excluded_list)
                            if not norm.role_category:
                                rejected["role"] += 1
                                continue
                            screen.locate(norm)
                            enriched = evaluate_internship_eligibility(
                                raw.title,
                                employment_type=raw.employment_type,
                                description=norm.description,
                                deadline=raw.deadline,
                            )
                            norm.internship_duration = enriched.duration or norm.internship_duration
                            if not enriched.is_internship:
                                rejected["non_internship"] += 1
                                continue
                    reason = screen.preference_rejection(norm, prefs)
                    if reason:
                        rejected[reason] += 1
                        continue
                    if not screen.compensation(norm, prefs.get("stipend_min_inr", 0)):
                        rejected["stipend"] += 1
                        continue
                except (ValueError, TypeError, OverflowError):
                    rejected["malformed"] += 1
                    continue
                india_eligible_kept += 1
                norm.id = str(uuid.uuid4())
                kept_for_source.append(norm)

            coverage = getattr(connector, "coverage_note", None)
            health.status = "degraded" if missing_details or coverage else "operational"
            health.last_success_at = datetime.now(UTC)
            health.last_error = (
                f"{missing_details} posting descriptions unavailable"
                if missing_details
                else coverage
            )
            health.listings_count = len(kept_for_source)
            return kept_for_source

        results = await asyncio.gather(*(_fetch_one(cap) for cap in targets))
        for batch in results:
            incoming.extend(batch)

        if self.use_db:
            _, created_count, updated_count, deduplicated_count = store.merge(incoming)
        else:
            self._opportunities, created_count, updated_count, deduplicated_count = (
                deduplicate_opportunities(self._opportunities, incoming)
            )

        finished_at = datetime.now(UTC)
        summary = DiscoveryRunResult(
            aicte_pages=self.aicte.pages_read,
            aicte_total=self.aicte.total,
            aicte_partial=bool(self.aicte.coverage_note),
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
            rejection_counts=dict(rejected),
        )
        self._last_run = summary
        return summary
