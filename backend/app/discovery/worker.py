"""Local discovery worker. Scheduled network access is opt-in."""

import asyncio
import hashlib
import json
import logging
import os
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select, text

from app.api.v1.core import read_preferences
from app.core.database import get_session_factory
from app.core.queue import enqueue, run_once
from app.core.worker_status import check_in
from app.discovery.service import DiscoveryService
from app.matching import match_resume
from app.models import Task


def request_run(interval_hours=None, *, full_sync=False):
    with get_session_factory().begin() as db:
        db.execute(text("SELECT pg_advisory_xact_lock(74006)"))
        discovery = select(Task).where(Task.kind == "discovery").order_by(Task.created_at.desc())
        active = db.scalars(
            discovery.where(Task.status.in_(("pending", "running"))).with_for_update()
        ).all()
        for task in active:
            if not full_sync or task.payload.get("full_sync"):
                return task.id
        for task in active:
            if task.status == "pending":
                task.payload = {**task.payload, "full_sync": True}
                return task.id
        # A running worker already holds a copy of its payload. Queue one follow-up.
        if interval_hours:
            latest = db.scalar(discovery.limit(1))
            if latest and datetime.now(UTC) < latest.created_at + timedelta(hours=interval_hours):
                return latest.id
        return enqueue(db, "discovery", f"discovery:{uuid4()}", {"full_sync": full_sync})


def discover(payload, heartbeat):
    service = DiscoveryService()
    prefs = read_preferences().model_dump()
    signature = hashlib.sha256(
        json.dumps(
            {
                k: prefs.get(k)
                for k in (
                    "work_modes",
                    "roles",
                    "aicte_skills",
                    "keywords",
                    "excluded_keywords",
                    "required_skills",
                    "locations",
                    "duration_months",
                    "stipend_min_inr",
                )
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()
    previous = None
    if os.getenv("AICTE_PUBLIC_DISCOVERY", "1") == "1":
        with get_session_factory().begin() as db:
            previous = db.scalar(
                select(Task.report)
                .where(Task.kind == "discovery", Task.status == "completed")
                .order_by(Task.created_at.desc())
                .limit(1)
            )
        cursor = (previous or {}).get("aicte_next_page")
        if type(cursor) is int and cursor >= 2:
            service.aicte.next_page = cursor
        service.aicte.full_sync = bool(payload.get("full_sync")) or (
            (previous or {}).get("aicte_signature") != signature
        )
        if service.aicte.full_sync:
            service.aicte.next_page = 2

    async def execute():
        async with asyncio.timeout(240):
            return await service.run_discovery(preferences=prefs)

    result = asyncio.run(execute())
    if result.created_count:
        from app.communications.live import notice

        with get_session_factory().begin() as db:
            notice(
                db,
                "search:" + result.run_id,
                f"{result.created_count} new internship listings in Discover.",
            )
    return {
        "aicte_signature": signature
        if service.aicte.pages_read and not any(err.provider == "aicte" for err in result.errors)
        else None,
        "aicte_next_page": service.aicte.next_page,
        "summary": result.model_dump(mode="json"),
        "sources": [s.model_dump(mode="json") for s in service.list_sources()],
    }


def main():
    from app.communications.dispatch import tick

    next_tick = 0
    next_check = 0
    check_due = 0
    while True:
        try:
            if time.monotonic() >= next_check:
                next_check = time.monotonic() + 60
                try:
                    check_in()
                except Exception as exc:
                    logging.warning("Worker check-in failed (%s)", type(exc).__name__)
            if os.getenv("AUTO_DISCOVERY") == "1" and time.monotonic() >= check_due:
                request_run(read_preferences().discovery_frequency_hours)
                check_due = time.monotonic() + 60
            if time.monotonic() >= next_tick:
                next_tick = time.monotonic() + 300
                asyncio.run(tick())
            run_once({"discovery": discover, "match": match_resume}, get_session_factory())
        except Exception as exc:
            logging.error("Worker unavailable (%s)", type(exc).__name__)
        time.sleep(3)


if __name__ == "__main__":
    main()
