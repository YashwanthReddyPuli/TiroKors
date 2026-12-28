"""Evidence-preserving resume tailoring, skill/project reordering, and before/after diffs."""

from __future__ import annotations

import difflib
import re

from app.documents.generator import render_resume_text
from app.documents.quality.schemas import TailoredResumePlan
from app.documents.schemas import StructuredResume, TextGenerationProvider
from app.documents.tailoring import DeterministicTestProvider, validate_evidence_claims


def _relevance_score(text: str, target_tokens: set[str]) -> int:
    tokens = set(re.findall(r"[a-z0-9+#]+", text.lower()))
    return len(tokens & target_tokens)


def tailor_and_reorder(
    resume: StructuredResume,
    *,
    job_title: str,
    company: str,
    job_description: str,
    required_skills: list[str],
    provider: TextGenerationProvider | None = None,
) -> TailoredResumePlan:
    """Reorder skills/projects by relevance while preserving all dates, metrics, and facts."""
    active_provider = provider or DeterministicTestProvider()
    target_tokens = set(re.findall(r"[a-z0-9+#]+", f"{job_title}\n{job_description}".lower())) | {
        s.lower() for s in required_skills
    }

    reordered_skills = sorted(
        resume.skills,
        key=lambda s: (_relevance_score(s, target_tokens), -resume.skills.index(s)),
        reverse=True,
    )
    reordered_projects = sorted(
        resume.projects,
        key=lambda p: (_relevance_score(p, target_tokens), -resume.projects.index(p)),
        reverse=True,
    )

    tailored_resume = resume.model_copy(
        update={
            "skills": reordered_skills,
            "projects": reordered_projects,
        }
    )

    raw_out = active_provider.generate_tailored_materials(
        resume=tailored_resume,
        job_title=job_title,
        company=company,
        job_description=job_description,
        required_skills=required_skills,
    )
    raw_claims = raw_out.get("tailored_claims")
    claims_list = raw_claims if isinstance(raw_claims, list) else []
    accepted, rejected = validate_evidence_claims(claims_list, tailored_resume)

    before_text = render_resume_text(resume)
    after_text = render_resume_text(tailored_resume, accepted)
    diff = "\n".join(
        difflib.unified_diff(
            before_text.splitlines(),
            after_text.splitlines(),
            fromfile="base_resume",
            tofile="tailored_resume",
            lineterm="",
        )
    )
    return TailoredResumePlan(
        tailored_resume=tailored_resume,
        tailored_claims=accepted,
        rejected_unsupported_claims=rejected,
        before_text=before_text,
        after_text=after_text,
        unified_diff=diff,
    )
