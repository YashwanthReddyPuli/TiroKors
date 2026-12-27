"""Local preview and download only. No resume content is sent to a model."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response

from app.core.database import get_session_factory
from app.discovery.normalizer import extract_skills
from app.documents import ExtractedDocument, parse_structured_resume
from app.documents.quality.assistance import build_application_assistance
from app.documents.quality.checks import audit_document_quality
from app.documents.quality.renderer import render_ats_docx_bytes, render_ats_pdf_bytes
from app.documents.quality.tailor import tailor_and_reorder
from app.models import Opportunity, Resume

router = APIRouter(tags=["materials"])


class LocalDrafts:
    """Use only the highest-ranked original project. No application is implied."""

    def generate_tailored_materials(self, *, resume, job_title, company, **kwargs):
        project = next(iter(resume.projects), None)
        evidence = [f.fact_id for f in resume.facts if project and f.text == project]
        line = f"\n\nOne of my projects involved the following work.\n{project}" if evidence else ""
        intro = f"Dear {company} hiring team,\n\n"
        end = "\n\nThank you for your time."
        return {
            "tailored_claims": [],
            "cover_letter": {
                "subject": job_title,
                "body": intro + f"I would like to apply for the {job_title} position." + line + end,
                "evidence_ids": evidence,
            },
            "recruiter_email": {
                "subject": job_title,
                "body": intro
                + f"Could you share the next steps for the {job_title} position?"
                + line
                + end,
                "evidence_ids": evidence,
            },
        }


@router.get("/opportunities/{oid}/materials/{rid}")
def materials(
    oid: UUID, rid: UUID, response: Response, format: Literal["preview", "pdf", "docx"] = "preview"
):
    with get_session_factory()() as db:
        opp = db.get(Opportunity, oid)
        row = db.get(Resume, rid)
        if not row or not opp:
            raise HTTPException(404, "Resume or opportunity missing")
        resume = parse_structured_resume(
            ExtractedDocument(
                filename=row.name, file_format="txt", raw_text=row.content, sha256=row.digest
            )
        )
        args = dict(
            job_title=opp.title,
            company=opp.company,
            job_description=opp.description or "",
            required_skills=extract_skills(opp.title + " " + (opp.description or "")),
            provider=LocalDrafts(),
        )
    plan = tailor_and_reorder(resume, **args)
    ready = bool(resume.facts)
    if format == "preview":
        response.headers["Cache-Control"] = "no-store"
        drafts = build_application_assistance(resume=plan.tailored_resume, **args)
        audit = audit_document_quality(resume=resume, rendered_text=plan.after_text)
        return dict(
            text=plan.after_text,
            diff=plan.unified_diff,
            quality=audit,
            can_export=ready,
            cover=drafts.cover_letter.body,
            recruiter=drafts.recruiter_message.body,
        )
    if not ready:
        raise HTTPException(422, "No recognized resume sections. Check the preview.")
    data = (
        render_ats_pdf_bytes(plan.tailored_resume)
        if format == "pdf"
        else render_ats_docx_bytes(plan.tailored_resume)
    )
    mime = (
        "application/pdf"
        if format == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return Response(
        data,
        media_type=mime,
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="resume.{format}"',
        },
    )
