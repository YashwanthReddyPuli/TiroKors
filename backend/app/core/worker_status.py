"""Report worker configuration presence without probing external services."""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert

from app.core.database import get_session_factory
from app.models import WorkerStatus


def smtp_port():
    value = os.getenv("SMTP_PORT", "465").strip()
    return int(value) if value in {"465", "587"} else None


def configuration():
    def present(*names):
        return all(os.getenv(name, "").strip() for name in names)

    return {
        "auto_discovery": os.getenv("AUTO_DISCOVERY") == "1",
        "telegram": present("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"),
        "email": smtp_port() is not None
        and present("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "OWNER_EMAIL"),
        "gemini": present("GEMINI_API_KEY"),
        "groq": present("GROQ_API_KEY"),
        "openai": present("OPENAI_API_KEY"),
    }


def check_in():
    values = dict(checked_at=datetime.now(UTC), **configuration())
    with get_session_factory().begin() as db:
        db.execute(
            insert(WorkerStatus)
            .values(id=1, **values)
            .on_conflict_do_update(index_elements=["id"], set_=values)
        )

    # Publish liveness only after the database transaction has committed.
    marker = os.getenv("WORKER_HEARTBEAT_FILE")
    if marker:
        Path(marker).touch()


def snapshot(db):
    row = db.get(WorkerStatus, 1)
    if row is None:
        return {"state": "waiting"}
    age = datetime.now(UTC) - row.checked_at
    if not timedelta(0) <= age <= timedelta(minutes=10):
        return {"state": "stale", "checked_at": row.checked_at}
    return {
        "state": "recent",
        "checked_at": row.checked_at,
        "auto_discovery": row.auto_discovery,
        "telegram": row.telegram,
        "email": row.email,
        "providers": {"gemini": row.gemini, "groq": row.groq, "openai": row.openai},
    }
