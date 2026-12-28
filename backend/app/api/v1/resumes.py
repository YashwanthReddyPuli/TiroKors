"""Owner-only resume snapshots and per-opportunity matching."""

from io import BytesIO
from uuid import UUID, uuid4
from zipfile import BadZipFile, ZipFile

from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app.api.v1.core import read_preferences
from app.core.database import get_session_factory
from app.core.queue import enqueue
from app.discovery.normalizer import extract_skills
from app.discovery.store import load
from app.documents.extractor import MAX_UPLOAD_BYTES, DocumentExtractionError, extract_document_text
from app.models import Opportunity, Resume, Shortlist, Task
from app.rankings import compare, lock_rankings, refresh, snapshots

router = APIRouter(tags=["resumes"])


def describe(row):
    return {
        "id": row.id,
        "name": row.name,
        "created_at": row.created_at,
        "skills": extract_skills(row.content),
    }


@router.get("/resumes")
def list_resumes():
    with get_session_factory()() as db:
        return [
            describe(row) for row in db.scalars(select(Resume).order_by(Resume.created_at.desc()))
        ]


@router.post("/resumes")
def upload(file: UploadFile):
    name = (file.filename or "").replace(chr(92), "/").split("/")[-1].strip()
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Maximum file size is 10 MB")
    if not name or len(name) > 180 or chr(0) in name:
        raise HTTPException(422, "Invalid file name")
    try:
        if name.lower().endswith(".docx"):
            with ZipFile(BytesIO(data)) as archive:
                if (
                    len(archive.filelist) > 1000
                    or sum(x.file_size for x in archive.filelist) > 40000000
                ):
                    raise HTTPException(422, "Document expands beyond the size limit")
        doc = extract_document_text(name, data)
    except (DocumentExtractionError, BadZipFile, ValueError):
        raise HTTPException(422, "Upload a readable PDF or DOCX file") from None
    if (
        doc.is_scanned_or_unreadable
        or not 25 <= len(doc.raw_text) <= 200000
        or chr(0) in doc.raw_text
    ):
        raise HTTPException(422, "Use a text-based resume with 25 to 200,000 characters")
    with get_session_factory().begin() as db:
        lock_rankings(db)
        stmt = insert(Resume).values(name=name, digest=doc.sha256, content=doc.raw_text)
        if db.scalar(stmt.on_conflict_do_nothing(index_elements=["digest"]).returning(Resume.id)):
            refresh(db, load(db))
        return describe(db.scalar(select(Resume).where(Resume.digest == doc.sha256)))


class MatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resume_id: UUID
    ai: bool = False
    embedding_model: str | None = None
    provider: str | None = None


@router.post("/opportunities/{opportunity_id}/match", status_code=202)
def match(opportunity_id: UUID, body: MatchRequest):
    from app.matching import requirements

    prefs = read_preferences()
    if body.embedding_model and body.embedding_model != prefs.embedding_model:
        raise HTTPException(409, "Embedding model changed. Refresh and confirm your selection.")
    if body.ai and body.provider != prefs.ai_provider:
        raise HTTPException(409, "Provider changed. Refresh and confirm your selection.")
    with get_session_factory().begin() as db:
        opp = db.get(Opportunity, opportunity_id)
        if not opp or not db.get(Resume, body.resume_id, with_for_update=True):
            raise HTTPException(404, "Opportunity or resume unavailable")
        payload = {
            "resume_id": str(body.resume_id),
            "opportunity_id": str(opp.id),
            "required": requirements(opp.description),
            "skills": extract_skills(opp.title + "\n" + (opp.description or "")),
            "provider": prefs.ai_provider if body.ai else None,
            "embedding_model": body.embedding_model,
            "model": prefs.ai_model if body.ai else "",
        }
        return {"task_id": enqueue(db, "match", "match:" + str(uuid4()), payload)}


@router.delete("/resumes/{resume_id}")
def remove(resume_id: UUID):
    with get_session_factory().begin() as db:
        lock_rankings(db)
        row = db.get(Resume, resume_id, with_for_update=True)
        if not row:
            raise HTTPException(404, "Resume unavailable")
        db.execute(
            delete(Task).where(
                Task.kind == "match", Task.payload["resume_id"].as_string() == str(resume_id)
            )
        )
        db.delete(row)
        db.flush()
        refresh(db, load(db))
    return {"removed": True}


@router.get("/opportunities/{opportunity_id}/resume-ranking")
def rank_resumes(opportunity_id: UUID):
    """Compare snapshots locally, with no saved task or external model calls."""
    from app.matching import requirements

    with get_session_factory()() as db:
        opp = db.get(Opportunity, opportunity_id)
        if not opp:
            raise HTTPException(404, "Opportunity unavailable")
        cached = db.get(Shortlist, opportunity_id)
        if cached and cached.reports:
            names = {str(uid): name for uid, name in db.execute(select(Resume.id, Resume.name))}
            return [
                dict(report, name=names[report["id"]])
                for report in cached.reports
                if report["id"] in names
            ]
        rows = snapshots(db)
        names = {str(row.id): row.name for row in rows}
        skills = extract_skills(opp.title + "\n" + (opp.description or ""))
        return [
            dict(report, name=names[report["id"]])
            for report in compare(rows, skills, requirements(opp.description))
        ]
