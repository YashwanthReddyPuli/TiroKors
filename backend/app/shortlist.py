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
from app.matching import rank_key, requirements, score
from app.models import Application, Notice, Preference, Resume, Shortlist
from app.related import VERSION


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


def best_resume(resumes, skills, required=()):
    return max(
        ((r, score(r.content, skills, required=required)) for r in resumes),
        key=lambda pair: rank_key(pair[1]),
    )


def safe(value):
    return re.sub(r"[^\w +#&(),/-]", " ", value or "")[:80].strip()


def alert_details(item, match, skills, required):
    details = [safe(item.location)]
    if item.work_mode != "unknown":
        details.append(item.work_mode.capitalize())
    if (
        item.currency == "INR"
        and item.stipend_min
        and item.stipend_period in {"month", "year", "week"}
    ):
        details.append(f"₹{item.stipend_min:,}/{item.stipend_period}")
    if item.deadline:
        from app.communications.notifications.scheduler import IST

        details.append("Apply by " + item.deadline.astimezone(IST).strftime("%d %b %Y"))
    lines = [" · ".join(filter(None, details)), f"Resume {match.resume_id.hex[:8]}"]
    matched = [s for s in skills if s not in match.missing]
    if matched:
        lines.append("Matched: " + ", ".join(matched[:4]))
    gaps = [s for s in match.missing if s in required]
    if match.missing:
        lines.append(
            ("Required gaps: " if gaps else "Gaps: ") + ", ".join((gaps or match.missing)[:3])
        )
    return "\n".join(lines)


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
            required = requirements(item.description)
            signature = hashlib.sha256(
                json.dumps([VERSION, skills, required, [r.digest for r in resumes]]).encode()
            ).hexdigest()
            if not match or match.signature != signature:
                resume, result = best_resume(resumes, skills, required)
                match = match or Shortlist(opportunity_id=uid)
                match.resume_id = resume.id
                match.signature = signature
                match.score = result["score"]
                match.missing = sorted(result["missing"], key=lambda s: s not in required)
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
                body = alert_details(item, match, skills, required)

                pending.append((key, message, body + "\nReview in TiroKors → Discover"))
    return pending
