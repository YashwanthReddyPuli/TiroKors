"""Durable local-only comparisons. Resume snapshots are immutable."""

import hashlib
import json
from uuid import UUID

from sqlalchemy import select, text

from app.discovery.normalizer import extract_skills
from app.matching import rank_key, requirements, score
from app.models import Resume, Shortlist
from app.related import VERSION


def lock_rankings(db):
    db.execute(text("SELECT pg_advisory_xact_lock(74008)"))


def snapshots(db):
    return db.scalars(select(Resume).order_by(Resume.created_at.desc(), Resume.id.desc())).all()


def compare(resumes, skills, required, previous=()):
    saved = {report["id"]: report for report in previous}
    reports = []
    for resume in resumes:
        key = str(resume.id)
        reports.append(
            saved.get(key) or dict(id=key, **score(resume.content, skills, required=required))
        )
    return sorted(reports, key=rank_key, reverse=True)


def refresh(db, items):
    """Caller holds the ranking lock. Reuse scores when only the resume set changes."""
    if not items:
        return {}
    resumes = snapshots(db)
    ids = {UUID(item.id) for item in items}
    stored = {
        row.opportunity_id: row
        for row in db.scalars(select(Shortlist).where(Shortlist.opportunity_id.in_(ids)))
    }
    current = {}
    for item in items:
        uid = UUID(item.id)
        row = stored.get(uid)
        skills = extract_skills(f"{item.title}\n{item.description or ''}")
        if not resumes or not skills or item.listing_status not in ("active", "saved"):
            if row:
                db.delete(row)
            continue
        required = requirements(item.description)
        signature = hashlib.sha256(json.dumps([VERSION, skills, required]).encode()).hexdigest()
        row = row or Shortlist(opportunity_id=uid)
        previous = row.reports if row.signature == signature and row.reports else []
        reports = compare(resumes, skills, required, previous)
        first = reports[0]
        row.resume_id = UUID(first["id"])
        row.signature = signature
        row.score = first["score"]
        row.missing = sorted(first["missing"], key=lambda s: s not in required)
        row.reports = reports
        db.add(row)
        current[uid] = row
    return current


def attach(item, row):
    if row:
        item.best_match = dict(
            resume_id=str(row.resume_id),
            score=row.score,
            missing=row.missing,
            revision=row.signature,
        )
    return item
