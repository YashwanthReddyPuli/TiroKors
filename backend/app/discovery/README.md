# Discovery Module (`backend/app/discovery`)

## Runtime Dependencies
- `httpx>=0.28,<1` is required at runtime by `app/discovery/base.py` (currently listed only under `[project.optional-dependencies] dev` in `backend/pyproject.toml`, which caused the Docker `compose` CI check to fail when building without dev extras).

## Injected Preferences Contract
`DiscoveryService.run_discovery(..., preferences=...)` accepts an optional `dict[str, object]` injected by the backend core/preferences owner (TK-02):
- `excluded_keywords: list[str]` — terms that exclude a posting from classification.
- `custom_categories: dict[str, list[str]]` — optional override mapping category names to keyword lists.

When `preferences` is `None`, `DiscoveryService` falls back to `DEFAULT_PREFERENCES` (or reads `Preference(id=1)` if DB is reachable).

## Persistence Adapter Contract
`DiscoveryPersistenceAdapter` (in `service.py`) defines the interface required to persist listings, provenance, and lifecycle transitions without coupling discovery logic to migrations:
1. `load_opportunities() -> list[NormalizedOpportunity]`: Hydrates existing canonical listings and `OpportunitySource` provenance.
2. `persist_opportunities(items: list[NormalizedOpportunity]) -> None`: Upserts `Source`, `Opportunity`, and `OpportunitySource` (deduplicated on `(source_id, external_id)`), updating `last_seen_at` and preserving all provenance links.
3. `update_lifecycle(opp_id: str, lifecycle: ListingStatus) -> None`: Persists `active`, `saved`, `dismissed`, or `expired` transitions.

Rich normalized fields (`work_mode`, `stipend_min`, `stipend_max`, `currency`, `stipend_period`, `role_category`, `eligibility_status`, `eligibility_reason`, `required_skills`) are currently held on `NormalizedOpportunity` and should be mapped to extended DB columns when TK-02 migrations land.
