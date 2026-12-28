"""Compute local coverage and reserve private notifications before network I/O."""

import hashlib
import json
import re
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert

from app.api.v1.core import Preferences
from app.core.database import get_session_factory
from app.discovery import screen
from app.discovery.catalog import CS_ROLES, categories_for
from app.discovery.normalizer import extract_skills
from app.discovery.quality.internship import evaluate_internship_eligibility
from app.discovery.store import load
from app.matching import score
from app.models import Application, Notice, Preference, Resume, Shortlist


def eligible(item, prefs, now):
    if item.listing_status not in ("active", "saved") or item.review_warnings:
        return False
    result = evaluate_internship_eligibility(
        item.title,
        employment_type=item.employment_type,
        description=item.description,
        deadline=item.deadline,
        now=now,
    )
    if not result.is_internship or result.is_expired:
        return False
    screen.locate(item)
    item.role_category = screen.role(
        item, categories_for(prefs.roles or CS_ROLES), prefs.excluded_keywords
    )
    return bool(
        item.eligibility_status == "eligible"
        and item.role_category
        and screen.compensation(item, prefs.stipend_min_inr)
        and not screen.preference_rejection(item, prefs.model_dump())
    )


def best_resume(resumes, skills):
    return max(((r, score(r.content, skills)) for r in resumes), key=lambda pair: pair[1]["score"])


def safe(value):
    return re.sub(r"[^\w +#&(),/-]", " ", value or "")[:80].strip()


def refresh_matches(now, send=False):
    pending = []
    with get_session_factory().begin() as db:
        db.execute(text("SELECT pg_advisory_xact_lock(74008)"))
        owner = db.get(Preference, 1, with_for_update=True)
        prefs = Preferences.model_validate(owner.settings if owner else {})
        alerts = prefs.notifications
        since = owner.alerts_since if owner and alerts.telegram and alerts.match_alerts else None
        resumes = db.scalars(
            select(Resume).order_by(Resume.created_at.desc(), Resume.id.desc())
        ).all()
        applied = set(db.scalars(select(Application.opportunity_id)))
        cached = {m.opportunity_id: m for m in db.scalars(select(Shortlist))}
        for item in load(db):
            uid = UUID(item.id)
            match = cached.get(uid)
            skills = extract_skills(f"{item.title}\n{item.description or ''}")
            if not resumes or len(skills) < 2 or not eligible(item, prefs, now):
                if match:
                    db.delete(match)
                continue
            signature = hashlib.sha256(
                json.dumps([skills, [r.digest for r in resumes]]).encode()
            ).hexdigest()
            if not match or match.signature != signature:
                resume, result = best_resume(resumes, skills)
                match = match or Shortlist(opportunity_id=uid)
                match.resume_id = resume.id
                match.signature = signature
                match.score = result["score"]
                match.missing = result["missing"]
                db.add(match)
            if (
                not send
                or not since
                or not item.first_seen_at
                or item.first_seen_at < since
                or uid in applied
                or match.score < alerts.threshold
                or len(pending) >= 5
            ):
                continue
            key = f"match:{uid}"
            message = f"{match.score}% skill coverage · {safe(item.title)} · {safe(item.company)}"
            stmt = insert(Notice).values(
                key=key, message=message, delivery={"telegram": "outcome_unknown"}
            )
            if db.scalar(stmt.on_conflict_do_nothing().returning(Notice.key)):
                body = f"{safe(item.location)} · Resume {match.resume_id.hex[:8]}"
                if match.missing:
                    body += "\nGaps: " + ", ".join(match.missing[:3])
                pending.append((key, message, body + "\nReview in TiroKors → Discover"))
    return pending
