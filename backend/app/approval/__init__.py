"""TK-08 isolated application preparation and version-bound human approval engine."""

from app.approval.interfaces import (
    ApprovalRepositoryInterface,
    DocumentsProviderInterface,
    InMemoryApprovalRepository,
    MatchingProviderInterface,
)
from app.approval.schemas import (
    ApplicationPackage,
    ApplicationQuestion,
    ApprovalStatus,
    AuditEvent,
    CopyReadySummary,
    DocumentBundleRef,
    InternshipSnapshot,
    MatchingSummaryRef,
    ReadinessChecklist,
    SubmissionOutcome,
)
from app.approval.service import ApplicationApprovalService, ApprovalWorkflowError

__all__ = [
    "ApplicationApprovalService",
    "ApplicationPackage",
    "ApplicationQuestion",
    "ApprovalRepositoryInterface",
    "ApprovalStatus",
    "ApprovalWorkflowError",
    "AuditEvent",
    "CopyReadySummary",
    "DocumentBundleRef",
    "DocumentsProviderInterface",
    "InMemoryApprovalRepository",
    "InternshipSnapshot",
    "MatchingProviderInterface",
    "MatchingSummaryRef",
    "ReadinessChecklist",
    "SubmissionOutcome",
]
