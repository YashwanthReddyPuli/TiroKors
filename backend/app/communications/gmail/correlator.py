"""Application correlation by company, job title, reference ID, and recruiter domain."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.communications.gmail.classifier import DetailedEmailCategory, classify_recruitment_email
from app.communications.schemas import ApplicationRef, GmailMessage


class CorrelationOutcome(BaseModel):
    message_id: str
    category: DetailedEmailCategory
    confidence: float
    matched_application_id: str | None = None
    candidate_application_ids: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    requires_manual_review: bool = False
    reason: str


def correlate_email_to_applications(
    message: GmailMessage,
    applications: list[ApplicationRef],
) -> CorrelationOutcome:
    category, cls_conf, cls_evidence = classify_recruitment_email(message)
    haystack = f"{message.sender}\n{message.subject}\n{message.snippet}\n{message.body_text}".lower()
    sender_lower = message.sender.lower()

    scored: list[tuple[int, str, list[str]]] = []
    for app in applications:
        score = 0
        ev: list[str] = []
        if app.application_id.lower() in haystack:
            score += 4
            ev.append(f"ref:{app.application_id}")
        if app.company.lower() in haystack:
            score += 2
            ev.append(f"company:{app.company}")
        if app.role_title.lower() in haystack:
            score += 2
            ev.append(f"title:{app.role_title}")
        if app.company_domain and app.company_domain.lower() in sender_lower:
            score += 2
            ev.append(f"domain:{app.company_domain}")
        if score > 0:
            scored.append((score, app.application_id, ev))

    if category == "unrelated" and not scored:
        return CorrelationOutcome(
            message_id=message.message_id,
            category="unrelated",
            confidence=cls_conf,
            evidence=cls_evidence,
            requires_manual_review=False,
            reason="No recruitment signals or tracked application matches.",
        )

    scored.sort(key=lambda x: x[0], reverse=True)
    candidate_ids = [item[1] for item in scored]

    if category == "ambiguous" or len(scored) == 0:
        return CorrelationOutcome(
            message_id=message.message_id,
            category=category,
            confidence=min(cls_conf, 0.5),
            candidate_application_ids=candidate_ids,
            evidence=cls_evidence,
            requires_manual_review=True,
            reason="Ambiguous event or no matching application record.",
        )

    if len(scored) > 1 and scored[0][0] == scored[1][0]:
        return CorrelationOutcome(
            message_id=message.message_id,
            category=category,
            confidence=0.5,
            candidate_application_ids=candidate_ids,
            evidence=[*cls_evidence, *scored[0][2], *scored[1][2]],
            requires_manual_review=True,
            reason="Multiple applications tied in correlation score; manual review required.",
        )

    best_score, best_id, best_ev = scored[0]
    combined_conf = round(min(0.99, (cls_conf + min(1.0, best_score / 4.0)) / 2.0), 2)
    return CorrelationOutcome(
        message_id=message.message_id,
        category=category,
        confidence=combined_conf,
        matched_application_id=best_id,
        candidate_application_ids=candidate_ids,
        evidence=[*cls_evidence, *best_ev],
        requires_manual_review=False,
        reason=f"Correlated to {best_id} ({category}).",
    )
