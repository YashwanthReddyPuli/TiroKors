"""Manual application tracking. No outbound transport or submission worker."""

import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl
from sqlalchemy import select

from app.analytics import compute_application_analytics
from app.analytics.exports import export_applications_csv, export_report_json
from app.analytics.insights import DiscoveryAnalyticsRecord, compute_extended_insights
from app.analytics.insights import ExtendedApplicationRecord as ApplicationAnalyticsRecord
from app.approval.schemas import DocumentBundleRef, InternshipSnapshot
from app.approval.service import evaluate_readiness
from app.core.database import get_session_factory
from app.discovery.risk import warnings
from app.models import Application, ApplicationEvent, Opportunity, Resume

router = APIRouter(tags=["applications"])
NEXT = {
    "prepared": ["withdrawn"],
    "approved": ["withdrawn"],
    "applied": ["interview", "offer", "rejected", "withdrawn"],
    "interview": ["offer", "rejected", "withdrawn"],
    "offer": ["withdrawn"],
    "needs_review": ["applied", "failed"],
    "failed": ["withdrawn"],
}
CLOSED = {"withdrawn", "rejected", "offer", "failed"}


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Draft(Input):
    opportunity_id: UUID
    resume_id: UUID
    destination: HttpUrl
    cover_letter: str = Field(default="", max_length=12000)
    revision: int | None = None


class Version(Input):
    revision: int = Field(ge=1)


class Approval(Version):
    payload_hash: str = Field(pattern="^[0-9a-f]{64}$")


class Confirmation(Approval):
    outcome: Literal["applied", "failed", "needs_review"]
    note: str = Field(default="", max_length=1000)


class Change(Version):
    status: Literal["applied", "interview", "offer", "rejected", "withdrawn", "failed"] | None = (
        None
    )
    interview_at: AwareDatetime | None = None
    follow_up_at: AwareDatetime | None = None
    note: str = Field(default="", max_length=1000)


def digest(row):
    return hashlib.sha256(
        json.dumps(row.packet, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def view(row):
    p = row.packet
    key = digest(row)
    return dict(
        id=row.id,
        opportunityId=row.opportunity_id,
        reviewWarnings=p.get("warnings", []),
        revision=row.revision,
        title=p["title"],
        company=p["company"],
        location=p["location"],
        stipendMin=p["stipend_min"],
        stipendMax=p["stipend_max"],
        currency=p["currency"],
        stipendPeriod=p["period"],
        applyUrl=p["destination"],
        destinationChannel="manual",
        selectedResumeVersionId=p["resume_id"],
        selectedResumeLabel=p["resume"],
        selectedResumeSha256=p["digest"],
        draftPayload=dict(
            payloadHash=key, tailoredHighlights=[], evidenceIds=[], coverLetterBody=p["letter"]
        ),
        approvalState=dict(
            approved=row.approved_at is not None,
            approvedAt=row.approved_at,
            approvedPayloadHash=key if row.approved_at else None,
        ),
        submissionState=dict(
            confirmed=row.outcome is not None,
            outcome=row.outcome,
        ),
        status=row.status,
        interviewAt=row.interview_at,
        followUpDueAt=row.follow_up_at,
        updatedAt=row.updated_at,
        transitions=NEXT.get(row.status, []),
        resumeAvailable=bool(row.resume_id),
    )


def record(db, row, action, note=""):
    row.updated_at = datetime.now(UTC)
    row.revision += 1
    db.flush()
    from app.communications.live import notice

    notice(
        db,
        f"app:{row.id}:{row.revision}",
        f"{row.packet['company']} · {row.status.replace('_', ' ')}",
    )
    db.add(
        ApplicationEvent(
            application_id=row.id,
            revision=row.revision,
            action=action,
            status=row.status,
            at=row.updated_at,
            digest=digest(row),
            note=note,
        )
    )
    return view(row)


def require(ok, detail="Application changed. Refresh before continuing."):
    if not ok:
        raise HTTPException(409, detail)


def locked(db, uid, body):
    row = db.get(Application, uid, with_for_update=True)
    if row is None:
        raise HTTPException(404, "Application unavailable")
    require(row.revision == body.revision)
    if isinstance(body, Approval):
        require(body.payload_hash == digest(row))
    return row


@router.post("/applications")
def prepare(body: Draft):
    if body.destination.username or body.destination.password or body.destination.scheme != "https":
        raise HTTPException(422, "Use an HTTPS destination without embedded credentials")
    with get_session_factory().begin() as db:
        opp = db.get(Opportunity, body.opportunity_id, with_for_update=True)
        resume = db.get(Resume, body.resume_id, with_for_update=True)
        if not opp or not resume:
            raise HTTPException(404, "Opportunity or resume unavailable")
        row = db.scalar(
            select(Application).where(Application.opportunity_id == opp.id).with_for_update()
        )
        if row:
            require(
                row.revision == body.revision and row.status in ("prepared", "approved", "failed"),
                "Already tracked. Open Applications to review the current record.",
            )
        else:
            require(body.revision is None)
            row = Application(id=uuid4(), opportunity_id=opp.id, revision=0)
            db.add(row)
        row.packet = dict(
            title=opp.title,
            company=opp.company,
            location=opp.location,
            stipend_min=(opp.details or {}).get("stipend_min"),
            stipend_max=(opp.details or {}).get("stipend_max"),
            currency=(opp.details or {}).get("currency"),
            period=(opp.details or {}).get("stipend_period"),
            opportunity_id=str(opp.id),
            resume_id=str(resume.id),
            resume=resume.name,
            digest=resume.digest,
            listing_url=opp.apply_url,
            warnings=warnings(opp.title, opp.description, opp.apply_url, body.destination),
            destination=str(body.destination),
            letter=body.cover_letter,
        )
        row.resume_id = resume.id
        row.approved_at = None
        row.outcome = None
        row.status = "prepared"
        return record(db, row, "prepared")


@router.get("/applications")
def applications():
    with get_session_factory()() as db:
        return [
            view(row)
            for row in db.scalars(select(Application).order_by(Application.updated_at.desc()))
        ]


@router.get("/applications/{uid}/history")
def history(uid: UUID):
    with get_session_factory()() as db:
        return [
            dict(
                revision=e.revision,
                at=e.at,
                action=e.action,
                status=e.status,
                note=e.note,
                digest=e.digest,
            )
            for e in db.scalars(
                select(ApplicationEvent)
                .where(ApplicationEvent.application_id == uid)
                .order_by(ApplicationEvent.revision.desc())
            )
        ]


@router.post("/applications/{uid}/approve")
def approve(uid: UUID, body: Approval):
    with get_session_factory().begin() as db:
        # Lock in the same order as draft edits to serialize status and listing changes.
        oid = db.scalar(select(Application.opportunity_id).where(Application.id == uid))
        if oid is None:
            raise HTTPException(404, "Application unavailable")
        opp = db.get(Opportunity, oid, with_for_update=True)
        row = locked(db, uid, body)
        require(row.status == "prepared")
        packet = row.packet
        require(
            (opp.title, opp.company, opp.apply_url)
            == (packet["title"], packet["company"], packet["listing_url"]),
            "Listing changed. Review and save the draft again.",
        )
        require(
            packet.get("warnings", [])
            == warnings(opp.title, opp.description, opp.apply_url, packet["destination"]),
            "Listing warnings changed. Review and save the draft again.",
        )
        snapshot = InternshipSnapshot(
            opportunity_id=str(oid),
            title=opp.title,
            company=opp.company,
            apply_url=packet["destination"],
            deadline=(opp.details or {}).get("deadline"),
            listing_status="active" if opp.lifecycle in ("active", "saved") else "withdrawn",
        )
        if snapshot.deadline and snapshot.deadline.replace(
            tzinfo=snapshot.deadline.tzinfo or UTC
        ) <= datetime.now(UTC):
            snapshot.listing_status = "expired"
        docs = (
            DocumentBundleRef(
                resume_version_id=str(row.resume_id),
                resume_sha256=packet["digest"],
                cover_letter_body=packet["letter"],
            )
            if row.resume_id
            else None
        )
        checks = evaluate_readiness(snapshot, docs, [])
        require(checks.is_ready, ", ".join(checks.missing_items))
        row.status = "approved"
        row.approved_at = datetime.now(UTC)
        return record(db, row, "approved")


@router.post("/applications/{uid}/confirm")
def confirm(uid: UUID, body: Confirmation):
    with get_session_factory().begin() as db:
        row = locked(db, uid, body)
        require(row.status == "approved")
        row.outcome = body.outcome
        row.status = body.outcome
        row.approved_at = None
        return record(db, row, "recorded", body.note)


@router.patch("/applications/{uid}")
def update(uid: UUID, body: Change):
    with get_session_factory().begin() as db:
        row = locked(db, uid, body)
        if body.status:
            require(body.status in NEXT.get(row.status, []), "Invalid status change")
            if row.status == "needs_review":
                require(bool(body.note), "Record how the uncertain outcome was verified")
                row.outcome = body.status
            row.status = body.status
            row.approved_at = None
        if "interview_at" in body.model_fields_set:
            require(row.status == "interview", "Move to interview before scheduling")
            row.interview_at = body.interview_at
        if "follow_up_at" in body.model_fields_set:
            require(
                row.status in ("interview", "applied"), "Follow-ups require an active application"
            )
            row.follow_up_at = body.follow_up_at
        if row.status in CLOSED:
            row.follow_up_at = None
        require(
            body.status or body.note or {"interview_at", "follow_up_at"} & body.model_fields_set
        )
        return record(db, row, "updated", body.note)


@router.get("/analytics")
def analytics(format: Literal["summary", "csv", "json"] = "summary"):
    with get_session_factory()() as db:
        # Read each first milestone once. Later withdrawals retain actual application history.
        first = {}
        for uid, status, at in db.execute(
            select(
                ApplicationEvent.application_id, ApplicationEvent.status, ApplicationEvent.at
            ).order_by(ApplicationEvent.revision)
        ):
            first.setdefault((uid, status), at)
            if status in ("interview", "offer", "rejected"):
                first.setdefault((uid, "response"), at)
        rows = []
        records = []
        for row, details in db.execute(select(Application, Opportunity.details).join(Opportunity)):
            rows.append(row)
            info = details or {}
            records.append(
                ApplicationAnalyticsRecord(
                    application_id=str(row.id),
                    company=row.packet["company"],
                    title=row.packet["title"],
                    source_provider=info.get("source_provider") or "unknown",
                    role_category=info.get("role_category") or "Uncategorized",
                    resume_version_id=row.packet["resume_id"],
                    status=row.status,
                    applied_at=first.get((row.id, "applied")),
                    first_response_at=first.get((row.id, "response")),
                    interview_at=first.get((row.id, "interview")),
                    follow_up_due_at=row.follow_up_at,
                    deadline_at=info.get("deadline"),
                )
            )

        if format != "summary":
            if format == "csv":
                body = export_applications_csv(records)
            else:
                from app.models import Task

                scores = {
                    task.payload["opportunity_id"]: task.report["summary"]["score"]
                    for task in db.scalars(
                        select(Task)
                        .where(Task.kind == "match", Task.status == "completed")
                        .order_by(Task.created_at)
                    )
                    if task.report
                }
                listings = [
                    DiscoveryAnalyticsRecord(
                        opportunity_id=str(o.id),
                        first_seen_at=o.first_seen_at,
                        source_provider=o.details["source_provider"],
                        role_category=o.details.get("role_category"),
                        eligibility_status=o.details["eligibility_status"],
                        match_score=scores.get(str(o.id)),
                    )
                    for o in db.scalars(select(Opportunity))
                    if o.details
                ]
                body = export_report_json(compute_extended_insights(records, listings=listings))
            return Response(
                body,
                media_type="text/csv" if format == "csv" else "application/json",
                headers={
                    "Cache-Control": "no-store",
                    "Content-Disposition": f'attachment; filename="analytics.{format}"',
                },
            )
        now = datetime.now(UTC)
        return dict(
            summary=compute_application_analytics(records, now),
            total=len(rows),
            by_status=Counter(r.status for r in rows),
            due=[r.id for r in rows if r.follow_up_at and r.follow_up_at <= now],
            upcoming=[
                r.id
                for r in rows
                if r.status == "interview" and r.interview_at and r.interview_at >= now
            ],
        )
