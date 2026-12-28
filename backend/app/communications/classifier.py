"""Rule-based Gmail recruitment event classifier with ambiguity detection."""

from __future__ import annotations

import re

from app.communications.schemas import (
    ApplicationRef,
    ClassificationResult,
    EmailEventType,
    GmailMessage,
    ReviewQueueItem,
)

_OFFER_RE = re.compile(r"(?i)\b(offer\s+letter|pleased\s+to\s+offer|internship\s+offer|compensation\s+package)\b")
_INTERVIEW_RE = re.compile(
    r"(?i)\b(interview|schedule\s+a\s+call|technical\s+round|coding\s+assessment|hackerrank|calendly)\b"
)
_REJECTION_RE = re.compile(
    r"(?i)\b(not\s+moving\s+forward|unfortunately|other\s+candidates|decided\s+not\s+to\s+proceed|position\s+has\s+been\s+filled)\b"
)
_CONFIRMATION_RE = re.compile(
    r"(?i)\b(thank\s+you\s+for\s+applying|application\s+received|we\s+received\s+your\s+application|successfully\s+applied)\b"
)


def _classify_event_type(text: str) -> tuple[EmailEventType, float]:
    hits: list[tuple[EmailEventType, float]] = []
    if _OFFER_RE.search(text):
        hits.append(("offer", 0.9))
    if _INTERVIEW_RE.search(text):
        hits.append(("interview_invite", 0.85))
    if _REJECTION_RE.search(text):
        hits.append(("rejection", 0.85))
    if _CONFIRMATION_RE.search(text):
        hits.append(("application_confirmation", 0.85))

    if len(hits) > 1:
        return "ambiguous", 0.45
    if len(hits) == 1:
        return hits[0]
    return "unrelated", 0.2


def _correlate_applications(
    message: GmailMessage, applications: list[ApplicationRef]
) -> list[str]:
    haystack = f"{message.sender}\n{message.subject}\n{message.snippet}\n{message.body_text}".lower()
    matched_ids: list[str] = []
    for app in applications:
        company_match = app.company.lower() in haystack
        domain_match = bool(app.company_domain and app.company_domain.lower() in message.sender.lower())
        if company_match or domain_match:
            matched_ids.append(app.application_id)
    return matched_ids


def classify_gmail_message(
    message: GmailMessage, applications: list[ApplicationRef]
) -> tuple[ClassificationResult, ReviewQueueItem | None]:
    """Classify an inbound Gmail message and route ambiguous matches to review."""
    combined = f"{message.subject}\n{message.snippet}\n{message.body_text}"
    event_type, confidence = _classify_event_type(combined)
    candidates = _correlate_applications(message, applications)

    if event_type == "unrelated" and not candidates:
        return (
            ClassificationResult(
                message_id=message.message_id,
                event_type="unrelated",
                confidence=confidence,
                matched_application_id=None,
                candidate_application_ids=[],
                requires_manual_review=False,
                reason="No recruitment signals or tracked company match.",
            ),
            None,
        )

    if event_type == "ambiguous" or len(candidates) != 1:
        reason = (
            "Multiple recruitment signals detected."
            if event_type == "ambiguous"
            else (
                f"Matched {len(candidates)} applications; requires owner confirmation."
                if len(candidates) > 1
                else "Recruitment signal detected without an exact application match."
            )
        )
        result = ClassificationResult(
            message_id=message.message_id,
            event_type="ambiguous" if event_type == "ambiguous" else event_type,
            confidence=min(confidence, 0.5),
            matched_application_id=None,
            candidate_application_ids=candidates,
            requires_manual_review=True,
            reason=reason,
        )
        review_item = ReviewQueueItem(
            message_id=message.message_id,
            sender=message.sender,
            subject=message.subject,
            event_type=result.event_type,
            candidate_application_ids=candidates,
            reason=reason,
            received_at=message.received_at,
        )
        return result, review_item

    return (
        ClassificationResult(
            message_id=message.message_id,
            event_type=event_type,
            confidence=confidence,
            matched_application_id=candidates[0],
            candidate_application_ids=candidates,
            requires_manual_review=False,
            reason=f"Matched single application ({candidates[0]}) with {event_type}.",
        ),
        None,
    )
