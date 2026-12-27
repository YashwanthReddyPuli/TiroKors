"""9-category recruitment email classifier treating email content as untrusted data."""

from __future__ import annotations

import re
from typing import Literal

from app.communications.gmail.privacy import contains_instruction_like_text
from app.communications.schemas import GmailMessage

DetailedEmailCategory = Literal[
    "application_received",
    "assessment_invitation",
    "interview_invitation",
    "shortlisted",
    "rejection",
    "offer",
    "follow_up",
    "unrelated",
    "ambiguous",
]

_PATTERNS: list[tuple[DetailedEmailCategory, re.Pattern[str], float]] = [
    ("offer", re.compile(r"(?i)\b(offer\s+letter|pleased\s+to\s+offer|internship\s+offer)\b"), 0.92),
    (
        "assessment_invitation",
        re.compile(r"(?i)\b(coding\s+assessment|online\s+test|hackerrank|codility|codesignal|take[- ]home\s+assignment)\b"),
        0.9,
    ),
    (
        "interview_invitation",
        re.compile(r"(?i)\b(schedule\s+(?:an?\s+)?interview|interview\s+invitation|technical\s+round|calendly)\b"),
        0.88,
    ),
    ("shortlisted", re.compile(r"(?i)\b(shortlisted|moved\s+to\s+the\s+next\s+stage|selected\s+for\s+next\s+round)\b"), 0.85),
    (
        "rejection",
        re.compile(r"(?i)\b(not\s+moving\s+forward|unfortunately|other\s+candidates|position\s+has\s+been\s+filled)\b"),
        0.88,
    ),
    (
        "application_received",
        re.compile(r"(?i)\b(thank\s+you\s+for\s+applying|application\s+received|we\s+received\s+your\s+application)\b"),
        0.88,
    ),
    ("follow_up", re.compile(r"(?i)\b(following\s+up\s+on\s+your\s+application|quick\s+update\s+regarding|checking\s+in\s+on)\b"), 0.78),
]


def classify_recruitment_email(message: GmailMessage) -> tuple[DetailedEmailCategory, float, list[str]]:
    """Classify email into one of 9 categories without executing embedded instructions."""
    text = f"{message.subject}\n{message.snippet}\n{message.body_text}"
    evidence: list[str] = []
    if contains_instruction_like_text(text):
        evidence.append("untrusted_instruction_text_ignored")

    hits: list[tuple[DetailedEmailCategory, float, str]] = []
    for category, pattern, conf in _PATTERNS:
        m = pattern.search(text)
        if m:
            hits.append((category, conf, m.group(0)))

    if len(hits) > 1:
        return "ambiguous", 0.45, [*evidence, *(f"matched:{h[0]}:{h[2]}" for h in hits)]
    if len(hits) == 1:
        cat, conf, phrase = hits[0]
        return cat, conf, [*evidence, f"matched:{cat}:{phrase}"]
    return "unrelated", 0.2, evidence
