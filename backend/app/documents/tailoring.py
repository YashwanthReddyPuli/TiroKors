"""Evidence-grounded tailoring, ATS heuristics, diffing, and draft generation."""

from __future__ import annotations

import difflib
import re

from app.documents.schemas import (
    ATSHeuristicReport,
    CoverLetterDraft,
    RecruiterEmailDraft,
    ResumeDiff,
    ResumeVersion,
    StructuredResume,
    TailoredClaim,
)


class DeterministicTestProvider:
    """Deterministic test implementation of TextGenerationProvider.

    Selects only verified facts from StructuredResume without inventing skills or metrics.
    """

    def generate_tailored_materials(
        self,
        *,
        resume: StructuredResume,
        job_title: str,
        company: str,
        job_description: str,
        required_skills: list[str],
    ) -> dict[str, object]:
        jd_tokens = set(re.findall(r"[a-z0-9+#]+", job_description.lower()))
        req_tokens = {s.lower() for s in required_skills}
        target_tokens = jd_tokens | req_tokens

        scored_facts: list[tuple[int, str, str]] = []
        for fact in resume.facts:
            if fact.category not in ("experience", "project"):
                continue
            fact_tokens = set(re.findall(r"[a-z0-9+#]+", fact.text.lower()))
            overlap = len(fact_tokens & target_tokens)
            scored_facts.append((overlap, fact.fact_id, fact.text))

        scored_facts.sort(key=lambda item: item[0], reverse=True)
        selected = scored_facts[:3]
        claims = [
            {"text": text, "evidence_ids": [fid]}
            for _, fid, text in selected
        ]

        evidence_ids = [fid for _, fid, _ in selected]
        top_highlights = "; ".join(text for _, _, text in selected)
        body = (
            f"Dear {company} Hiring Team,\n\n"
            f"I am applying for the {job_title} internship at {company}. "
            + (f"My relevant background includes: {top_highlights}." if top_highlights else "My verified profile is attached.")
            + "\n\nThank you for your consideration."
        )
        email_body = (
            f"Hello {company} Recruiting Team,\n\n"
            f"I recently applied for the {job_title} internship. "
            + (f"Specifically, I have worked on: {top_highlights}." if top_highlights else "")
            + "\n\nBest regards,\n"
            + (resume.candidate_name or "Candidate")
        )
        return {
            "tailored_claims": claims,
            "cover_letter": {
                "subject": f"Application for {job_title} at {company}",
                "body": body,
                "evidence_ids": evidence_ids,
            },
            "recruiter_email": {
                "subject": f"{job_title} Internship Application — {resume.candidate_name or 'Candidate'}",
                "body": email_body,
                "evidence_ids": evidence_ids,
            },
        }


def validate_evidence_claims(
    raw_claims: list[dict[str, object]],
    resume: StructuredResume,
) -> tuple[list[TailoredClaim], list[str]]:
    """Verify every tailored claim cites valid fact_ids from the base resume."""
    valid_fact_ids = {f.fact_id for f in resume.facts}
    accepted: list[TailoredClaim] = []
    rejected: list[str] = []

    for item in raw_claims:
        text = str(item.get("text", "")).strip()
        raw_ids = item.get("evidence_ids")
        if not text or not isinstance(raw_ids, list):
            if text:
                rejected.append(text)
            continue
        valid_ids = [str(fid) for fid in raw_ids if str(fid) in valid_fact_ids]
        if not valid_ids:
            rejected.append(text)
            continue
        accepted.append(TailoredClaim(text=text, evidence_ids=valid_ids))

    return accepted, rejected


def compute_ats_heuristics(
    *,
    resume_text: str,
    required_skills: list[str],
    preferred_skills: list[str] | None = None,
    extraction_warnings: list[str] | None = None,
) -> ATSHeuristicReport:
    """Compute heuristic ATS keyword coverage and readability flags."""
    lower_text = resume_text.lower()
    all_targets = list(dict.fromkeys([*required_skills, *(preferred_skills or [])]))

    matched: list[str] = []
    missing: list[str] = []
    for kw in all_targets:
        pattern = re.compile(rf"(?<!\w){re.escape(kw.lower())}(?!\w)")
        if pattern.search(lower_text):
            matched.append(kw)
        else:
            missing.append(kw)

    coverage = len(matched) / len(all_targets) if all_targets else 1.0
    readability_flags: list[str] = []
    risk_flags: list[str] = list(extraction_warnings or [])

    if len(resume_text) < 120:
        readability_flags.append("Resume text is very short (< 120 characters).")
    if "@" not in resume_text:
        readability_flags.append("No email address detected in resume text.")
    if missing:
        risk_flags.append(f"Missing target keywords: {', '.join(missing[:5])}")

    score = int(round(coverage * 80)) + (20 if not readability_flags else 10)
    score = max(0, min(100, score))

    return ATSHeuristicReport(
        score_estimate=score,
        keyword_coverage=round(coverage, 3),
        matched_keywords=matched,
        missing_keywords=missing,
        readability_flags=readability_flags,
        risk_flags=risk_flags,
    )


def diff_resume_versions(base: ResumeVersion, target: ResumeVersion) -> ResumeDiff:
    """Compute unified diff and added/removed lines between two resume versions."""
    base_lines = base.rendered_text.splitlines()
    target_lines = target.rendered_text.splitlines()
    diff_lines = list(
        difflib.unified_diff(
            base_lines,
            target_lines,
            fromfile=f"version:{base.version_id}",
            tofile=f"version:{target.version_id}",
            lineterm="",
        )
    )
    added = [line[1:] for line in diff_lines if line.startswith("+") and not line.startswith("+++")]
    removed = [line[1:] for line in diff_lines if line.startswith("-") and not line.startswith("---")]
    return ResumeDiff(
        base_version_id=base.version_id,
        target_version_id=target.version_id,
        unified_diff="\n".join(diff_lines),
        added_lines=added,
        removed_lines=removed,
    )


def build_cover_letter_draft(
    raw_draft: dict[str, object],
    resume: StructuredResume,
    rejected_claims: list[str],
) -> CoverLetterDraft:
    valid_ids = {f.fact_id for f in resume.facts}
    raw_ids = raw_draft.get("evidence_ids")
    evidence_ids = (
        [str(fid) for fid in raw_ids if str(fid) in valid_ids]
        if isinstance(raw_ids, list)
        else []
    )
    return CoverLetterDraft(
        subject=str(raw_draft.get("subject", "Internship Application")),
        body=str(raw_draft.get("body", "")),
        evidence_ids=evidence_ids,
        rejected_unverified_claims=rejected_claims,
        review_required=True,
    )


def build_recruiter_email_draft(
    raw_draft: dict[str, object],
    resume: StructuredResume,
) -> RecruiterEmailDraft:
    valid_ids = {f.fact_id for f in resume.facts}
    raw_ids = raw_draft.get("evidence_ids")
    evidence_ids = (
        [str(fid) for fid in raw_ids if str(fid) in valid_ids]
        if isinstance(raw_ids, list)
        else []
    )
    return RecruiterEmailDraft(
        subject=str(raw_draft.get("subject", "Internship Application Follow-up")),
        body=str(raw_draft.get("body", "")),
        evidence_ids=evidence_ids,
        review_required=True,
    )
