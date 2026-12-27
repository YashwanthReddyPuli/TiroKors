"""Document quality checks: missing sections, placeholders, keyword stuffing, and length."""

from __future__ import annotations

import re
from collections import Counter

from app.documents.quality.schemas import QualityAuditReport
from app.documents.schemas import StructuredResume, TailoredClaim

_PLACEHOLDER_RE = re.compile(
    r"(?i)(\[[A-Z0-9_ ]{2,30}\]|\{\{[^}]+\}\}|<insert[^>]*>|\b(?:TBD|TODO)\b)"
)


def audit_document_quality(
    *,
    resume: StructuredResume,
    rendered_text: str,
    tailored_claims: list[TailoredClaim] | None = None,
    page_count: int = 1,
    broken_extraction: bool = False,
) -> QualityAuditReport:
    missing_sections: list[str] = []
    if not resume.email:
        missing_sections.append("contact_email")
    if not resume.skills:
        missing_sections.append("skills")
    if not resume.experience and not resume.projects:
        missing_sections.append("experience_or_projects")
    if not resume.education:
        missing_sections.append("education")

    valid_fact_ids = {f.fact_id for f in resume.facts}
    unsupported: list[str] = []
    for claim in tailored_claims or []:
        if not claim.evidence_ids or any(fid not in valid_fact_ids for fid in claim.evidence_ids):
            unsupported.append(claim.text)

    words = re.findall(r"\b[a-zA-Z0-9+#]{3,}\b", rendered_text)
    word_count = len(words)
    excessive_length = word_count > 1000 or page_count > 2

    placeholders = sorted({m.group(0) for m in _PLACEHOLDER_RE.finditer(rendered_text)})

    # Flag keyword stuffing when any skill is repeated >= 6 times
    lower_text = rendered_text.lower()
    stuffing_flags: list[str] = []
    for skill in resume.skills:
        count = len(re.findall(rf"(?<!\w){re.escape(skill.lower())}(?!\w)", lower_text))
        if count >= 6:
            stuffing_flags.append(f"'{skill}' repeated {count} times")

    # Also catch generic high-frequency non-stopword repetition >= 12
    stop = {"with", "and", "the", "for", "from", "using", "that", "this", "built"}
    counts = Counter(w.lower() for w in words if w.lower() not in stop)
    for tok, cnt in counts.items():
        if cnt >= 12 and all(tok not in f.lower() for f in stuffing_flags):
            stuffing_flags.append(f"'{tok}' repeated {cnt} times")

    passed = (
        not broken_extraction
        and not unsupported
        and not placeholders
        and not stuffing_flags
        and not excessive_length
    )
    return QualityAuditReport(
        passed=passed,
        missing_sections=missing_sections,
        broken_extraction=broken_extraction,
        unsupported_claims=unsupported,
        excessive_length=excessive_length,
        word_count=word_count,
        estimated_pages=page_count,
        unresolved_placeholders=placeholders,
        keyword_stuffing_flags=stuffing_flags,
    )
