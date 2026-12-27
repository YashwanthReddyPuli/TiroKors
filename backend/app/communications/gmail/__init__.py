"""Isolated read-only Gmail OAuth, sync, classification, and correlation adapters."""

from app.communications.gmail.classifier import DetailedEmailCategory, classify_recruitment_email
from app.communications.gmail.correlator import CorrelationOutcome, correlate_email_to_applications
from app.communications.gmail.oauth import (
    GMAIL_READONLY_SCOPE,
    CredentialStoreInterface,
    GmailOAuthAdapter,
    GmailOAuthError,
    InMemoryEncryptedTestStore,
    OAuthTokenBundle,
)
from app.communications.gmail.privacy import (
    contains_instruction_like_text,
    minimize_email_text,
    redact_log_text,
)
from app.communications.gmail.sync import GmailSyncAdapter, GmailSyncResult, GmailSyncState

__all__ = [
    "CorrelationOutcome",
    "CredentialStoreInterface",
    "DetailedEmailCategory",
    "GMAIL_READONLY_SCOPE",
    "GmailOAuthAdapter",
    "GmailOAuthError",
    "GmailSyncAdapter",
    "GmailSyncResult",
    "GmailSyncState",
    "InMemoryEncryptedTestStore",
    "OAuthTokenBundle",
    "classify_recruitment_email",
    "contains_instruction_like_text",
    "correlate_email_to_applications",
    "minimize_email_text",
    "redact_log_text",
]
