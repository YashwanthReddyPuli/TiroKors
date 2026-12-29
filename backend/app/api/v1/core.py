from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.dialects.postgresql import insert

from app.core.database import get_session_factory
from app.core.owner import require_owner
from app.discovery.academic import AcademicProfile
from app.discovery.catalog import CS_ROLES
from app.models import Preference, Task

router = APIRouter(dependencies=[Depends(require_owner)])
Term = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Terms = Annotated[list[Term], Field(max_length=100)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Alerts(Strict):
    telegram: bool = False
    email: bool = False
    digest: bool = True
    digest_hour: int = Field(9, ge=0, le=23)
    quiet_start: int = Field(22, ge=0, le=23)
    quiet_end: int = Field(7, ge=0, le=23)
    match_alerts: bool = False
    threshold: int = Field(85, ge=1, le=100)


class Preferences(Strict):
    academic_profile: AcademicProfile = Field(default_factory=AcademicProfile)
    match_sort: Literal[
        "match", "newest", "deadline", "urgent", "stipend", "preferred", "company", "title"
    ] = "match"
    match_minimum: int = Field(0, ge=0, le=100)
    hide_applied: bool = False
    select_best_resume: bool = True
    gmail_jobs: bool = False
    roles: Terms = list(CS_ROLES)
    keywords: Terms = []
    excluded_keywords: Terms = []
    aicte_skills: Terms = []
    required_skills: Terms = []
    preferred_skills: Terms = []
    locations: Terms = ["India"]
    work_modes: list[Literal["remote", "hybrid", "onsite"]] = ["remote", "hybrid", "onsite"]
    stipend_min_inr: int = Field(0, ge=0, le=10000000)
    duration_months: list[Annotated[int, Field(ge=1, le=60)]] = Field(
        default_factory=list, max_length=60
    )
    discovery_frequency_hours: int = Field(2, ge=1, le=720)
    ai_provider: Literal["gemini", "groq", "openai", "ollama"] = "ollama"
    embedding_model: str = Field("", max_length=120, pattern=r"^[A-Za-z0-9_./:-]*$")
    ai_model: str = Field("", max_length=150)
    notifications: Alerts = Field(default_factory=Alerts)


@router.get("/preferences")
def read_preferences() -> Preferences:
    with get_session_factory()() as db:
        row = db.get(Preference, 1)
        return Preferences.model_validate(row.settings if row else {})


@router.patch("/preferences")
def patch_preferences(patch: Preferences) -> Preferences:
    with get_session_factory().begin() as db:
        db.execute(insert(Preference).values(id=1, settings={}).on_conflict_do_nothing())
        row = db.get(Preference, 1, with_for_update=True)
        changes = patch.model_dump(exclude_unset=True)
        if "notifications" in changes:
            changes["notifications"] = (
                row.settings.get("notifications", {}) | changes["notifications"]
            )
        if "academic_profile" in changes:
            changes["academic_profile"] = (
                row.settings.get("academic_profile", {}) | changes["academic_profile"]
            )
        updated = Preferences.model_validate(row.settings | changes)
        previous = Preferences.model_validate(row.settings)
        if updated.gmail_jobs != previous.gmail_jobs:
            from app.models import MailConnection

            account = db.get(MailConnection, 1, with_for_update=True)
            if account:
                account.jobs_cursor = (
                    {"after": int(datetime.now(UTC).timestamp())} if updated.gmail_jobs else None
                )
        notify = updated.notifications
        if not (notify.telegram and notify.match_alerts):
            row.alerts_since = None
        elif row.alerts_since is None:
            row.alerts_since = datetime.now(UTC)
        row.settings = updated.model_dump()
        return updated


@router.get("/tasks/{task_id}")
def task_status(task_id: UUID):
    with get_session_factory()() as db:
        task = db.get(Task, task_id)
        if not task:
            raise HTTPException(404, "Unknown task")
        return {
            "id": task.id,
            "status": task.status,
            "kind": task.kind,
            "attempts": task.attempts,
            "run_after": task.run_after,
            "error": task.error_summary,
            "summary": (task.report or {}).get("summary")
            if task.kind in ("discovery", "match")
            else None,
        }
