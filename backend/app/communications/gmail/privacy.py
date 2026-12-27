"""Privacy minimization, untrusted email sanitization, and log redaction."""

from __future__ import annotations

import html
import re

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_SCRIPT_STYLE_RE = re.compile(r"(?is)<(?:script|style).*?>.*?</(?:script|style)>")
_SECRET_RE = re.compile(
    r"(?i)(access_token|refresh_token|authorization|bearer|client_secret|code_verifier)\s*[:=]\s*([^\s&\"',;]+)"
)
_PROMPT_INJECTION_RE = re.compile(
    r"(?i)(ignore\s+previous\s+instructions|system\s+prompt|auto[- ]approve|execute\s+command|click\s+this\s+link)"
)

MAX_SNIPPET_CHARS = 400
MAX_BODY_CHARS = 2500


def redact_log_text(text: str) -> str:
    """Redact OAuth tokens, secrets, and bearer headers from logs."""
    return _SECRET_RE.sub(r"\1=[REDACTED]", text)


def minimize_email_text(raw_text: str | None, *, max_chars: int = MAX_BODY_CHARS) -> str:
    """Strip scripts/HTML, bound length, and never fetch embedded links."""
    if not raw_text:
        return ""
    cleaned = _SCRIPT_STYLE_RE.sub(" ", raw_text)
    cleaned = html.unescape(cleaned)
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_chars]


def contains_instruction_like_text(text: str) -> bool:
    """Detect untrusted prompt-injection phrases inside inbound email payloads."""
    return bool(_PROMPT_INJECTION_RE.search(text))
