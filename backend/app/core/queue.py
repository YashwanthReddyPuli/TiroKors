"""Transactional PostgreSQL queue. Use one short transaction per operation."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Task

LIMIT = 3
LEASE = timedelta(minutes=5)


def enqueue(db: Session, kind: str, key: str, payload: dict) -> UUID:
    statement = insert(Task).values(kind=kind, payload=payload, idempotency_key=key)
    db.execute(statement.on_conflict_do_nothing(index_elements=[Task.idempotency_key]))
    task = db.scalars(select(Task).where(Task.idempotency_key == key)).one()
    if task.kind != kind or task.payload != payload:
        raise ValueError("Idempotency key already used for different work")
    return task.id


def claim(db: Session, kinds: list[str]) -> Task | None:
    if "discovery" in kinds:
        # Serialize discovery claims with request_run, even with multiple workers.
        db.execute(select(func.pg_advisory_xact_lock(74006)))
        running = db.scalar(
            select(Task.id).where(
                Task.kind == "discovery", Task.status == "running", Task.lease_until > func.now()
            ).limit(1)
        )
        if running:
            kinds = [kind for kind in kinds if kind != "discovery"]
            if not kinds:
                return None
    expired = and_(Task.status == "running", Task.lease_until <= func.now())
    db.execute(
        update(Task)
        .where(expired, Task.attempts >= LIMIT, Task.kind.in_(kinds))
        .values(status="failed", error_summary="Lease expired", lease_until=None)
    )
    row = db.scalar(
        select(Task)
        .where(
            Task.kind.in_(kinds),
            Task.attempts < LIMIT,
            or_(and_(Task.status == "pending", Task.run_after <= func.now()), expired),
        )
        .order_by(Task.run_after, Task.id)
        .with_for_update(skip_locked=True)
        .limit(1)
        .execution_options(populate_existing=True)
    )
    if row:
        row.status = "running"
        row.attempts += 1
        row.lease_until = db.scalar(select(func.now())) + LEASE
        row.error_summary = None
        db.flush()
    return row


def transition(
    db: Session, task_id: UUID, attempt: int, action: str, report: dict | None = None
) -> bool:
    """A stale attempt cannot complete work reclaimed by another worker."""
    if action == "heartbeat":
        values = dict(lease_until=func.now() + LEASE)
    elif action == "success":
        values = dict(status="completed", report=report, lease_until=None, error_summary=None)
    elif action == "failure":
        values = dict(
            status="failed" if attempt >= LIMIT else "pending",
            run_after=func.now() + timedelta(seconds=10 * 2 ** min(attempt, LIMIT)),
            lease_until=None,
            error_summary="Handler failed",
        )
    else:
        raise ValueError("Invalid task action")
    result = db.execute(
        update(Task)
        .where(
            Task.id == task_id,
            Task.attempts == attempt,
            Task.status == "running",
            Task.lease_until > func.now(),
        )
        .values(**values)
    )
    return result.rowcount == 1


def run_once(handlers: dict, factory) -> bool:
    """Execute one registered short, idempotent job outside the claim transaction.

    Requires a session factory with expire_on_commit=False. Return False if idle.
    Only process explicitly registered jobs. Long handlers must renew their lease.
    """
    if not handlers:
        return False
    with factory.begin() as db:
        row = claim(db, list(handlers))
        if row is None:
            return False
        uid, attempt, kind, payload = row.id, row.attempts, row.kind, row.payload

    def heartbeat():
        with factory.begin() as db:
            return transition(db, uid, attempt, "heartbeat")

    report = None
    try:
        report = handlers[kind](payload, heartbeat)
    except Exception:
        action = "failure"
    else:
        action = "success"
    with factory.begin() as db:
        transition(db, uid, attempt, action, report)
    return True
