"""Serialize merges in PostgreSQL, keeping network requests outside transactions."""

from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import defer

from app.core.database import get_session_factory
from app.discovery.deduplication import deduplicate_opportunities
from app.discovery.schemas import NormalizedOpportunity
from app.models import Application, Opportunity, OpportunitySource, Shortlist, Source
from app.rankings import attach, lock_rankings, refresh


def load(db):
    return [
        NormalizedOpportunity.model_validate(row.details | {"listing_status": row.lifecycle})
        for row in db.scalars(select(Opportunity).where(Opportunity.details.is_not(None)))
    ]


def listings(*, hide_applied=False):
    with get_session_factory()() as db:
        items = load(db)
        if hide_applied:
            sent = {
                str(uid)
                for uid in db.scalars(
                    select(Application.opportunity_id).where(Application.outcome == "applied")
                )
            }
            items = [item for item in items if item.id not in sent]
        matches = {
            str(m.opportunity_id): m
            for m in db.scalars(select(Shortlist).options(defer(Shortlist.reports)))
        }
        for item in items:
            attach(item, matches.get(item.id))
        return items


def set_status(uid, status):
    try:
        key = UUID(uid)
    except ValueError:
        return None
    with get_session_factory().begin() as db:
        lock_rankings(db)
        row = db.get(Opportunity, key, with_for_update=True)
        if not row or not row.details:
            return None
        row.lifecycle = status
        item = NormalizedOpportunity.model_validate(row.details | {"listing_status": status})
        return attach(item, refresh(db, [item]).get(key))


def merge(incoming):
    with get_session_factory().begin() as db:
        return merge_in_session(db, incoming)


def merge_in_session(db, incoming):
    db.execute(text("SELECT pg_advisory_xact_lock(74005)"))
    lock_rankings(db)
    result = deduplicate_opportunities(load(db), incoming)
    touched = {item.id for item in incoming}
    for item in result[0]:
        if item.id not in touched:
            continue
        values = dict(
            details=item.model_dump(mode="json"),
            last_seen_at=item.last_seen_at,
            description=item.description,
            apply_url=item.apply_url,
        )
        stmt = insert(Opportunity).values(
            id=UUID(item.id),
            title=item.title[:300],
            company=item.company[:250],
            location=(item.location or "")[:250] or None,
            country_code=item.country_code,
            employment_type=(item.employment_type or "")[:50] or None,
            lifecycle=item.listing_status,
            posted_at=item.posted_at,
            first_seen_at=item.first_seen_at,
            **values,
        )
        db.execute(stmt.on_conflict_do_update(index_elements=["id"], set_=values))
    for item in incoming:
        source = insert(Source).values(
            provider=item.source_provider,
            external_key=item.source_key,
            display_name=item.source_name[:250],
        )
        sid = db.scalar(
            source.on_conflict_do_update(
                index_elements=["provider", "external_key"],
                set_={"display_name": source.excluded.display_name},
            ).returning(Source.id)
        )
        link = insert(OpportunitySource).values(
            source_id=sid,
            opportunity_id=UUID(item.id),
            external_id=item.external_id,
            original_url=item.source_url,
            last_seen_at=item.last_seen_at,
        )
        db.execute(
            link.on_conflict_do_update(
                index_elements=["source_id", "external_id"],
                set_={"last_seen_at": item.last_seen_at},
            )
        )
    refresh(db, [item for item in result[0] if item.id in touched])
    return result
