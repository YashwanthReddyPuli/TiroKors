"""Application assistance: company-specific cover letter, recruiter draft, and Q&A."""

from __future__ import annotations

from app.documents.quality.schemas import ApplicationAssistanceBundle, QuestionDraft
from app.documents.schemas import StructuredResume, TextGenerationProvider
from app.documents.tailoring import (
    DeterministicTestProvider,
    build_cover_letter_draft,
    build_recruiter_email_draft,
)


def build_application_assistance(
    *,
    resume: StructuredResume,
    job_title: str,
    company: str,
    job_description: str,
    required_skills: list[str],
    questions: list[tuple[str, str]] | None = None,
    verified_profile_facts: dict[str, tuple[str, list[str]]] | None = None,
    provider: TextGenerationProvider | None = None,
) -> ApplicationAssistanceBundle:
    """Generate company-specific drafts and grounded Q&A without guessing missing facts."""
    active_provider = provider or DeterministicTestProvider()
    raw = active_provider.generate_tailored_materials(
        resume=resume,
        job_title=job_title,
        company=company,
        job_description=job_description,
        required_skills=required_skills,
    )
    cl_dict = raw.get("cover_letter") if isinstance(raw.get("cover_letter"), dict) else {}
    re_dict = raw.get("recruiter_email") if isinstance(raw.get("recruiter_email"), dict) else {}

    cover_letter = build_cover_letter_draft(cl_dict, resume, rejected_claims=[])
    recruiter_msg = build_recruiter_email_draft(re_dict, resume)

    facts = verified_profile_facts or {}
    drafts: list[QuestionDraft] = []
    for q_id, prompt in questions or []:
        if q_id in facts and facts[q_id][0].strip() and facts[q_id][1]:
            ans, ev_ids = facts[q_id]
            drafts.append(
                QuestionDraft(
                    question_id=q_id,
                    prompt=prompt,
                    answer=ans.strip(),
                    evidence_ids=list(ev_ids),
                    missing_info_flag=False,
                )
            )
        else:
            drafts.append(
                QuestionDraft(
                    question_id=q_id,
                    prompt=prompt,
                    answer=None,
                    evidence_ids=[],
                    missing_info_flag=True,
                    missing_reason="No verified profile fact available; owner input required.",
                )
            )

    return ApplicationAssistanceBundle(
        cover_letter=cover_letter,
        recruiter_message=recruiter_msg,
        question_drafts=drafts,
    )
