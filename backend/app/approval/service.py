"""Application preparation, version-bound human approval, and submission confirmation service."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime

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


class ApprovalWorkflowError(ValueError):
    """Raised on invalid state transitions, stale approvals, or missing readiness."""


_VALID_TRANSITIONS: dict[ApprovalStatus, frozenset[ApprovalStatus]] = {
    "draft": frozenset({"needs_review", "rejected"}),
    "needs_review": frozenset({"approved", "changes_requested", "rejected"}),
    "changes_requested": frozenset({"needs_review", "draft", "rejected"}),
    "approved": frozenset({"ready_for_manual_submission", "needs_review", "rejected"}),
    "ready_for_manual_submission": frozenset(
        {"manually_confirmed_submitted", "needs_review", "rejected"}
    ),
    "manually_confirmed_submitted": frozenset(),
    "rejected": frozenset(),
}


def compute_package_version_hash(
    snapshot: InternshipSnapshot,
    matching_ref: MatchingSummaryRef | None,
    documents_ref: DocumentBundleRef | None,
    answers: list[ApplicationQuestion],
) -> str:
    """Compute a deterministic SHA-256 hash binding approval to exact package contents."""
    payload = {
        "snapshot": snapshot.model_dump(mode="json"),
        "matching_ref": matching_ref.model_dump(mode="json") if matching_ref else None,
        "documents_ref": documents_ref.model_dump(mode="json") if documents_ref else None,
        "answers": [a.model_dump(mode="json") for a in answers],
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def evaluate_readiness(
    snapshot: InternshipSnapshot,
    documents_ref: DocumentBundleRef | None,
    answers: list[ApplicationQuestion],
) -> ReadinessChecklist:
    """Evaluate readiness without fabricating missing fields."""
    missing: list[str] = []
    listing_valid = snapshot.listing_status == "active"
    if not listing_valid:
        missing.append(f"Listing is {snapshot.listing_status}")

    documents_attached = documents_ref is not None and bool(documents_ref.resume_version_id)
    if not documents_attached:
        missing.append("No resume version selected")

    has_destination = bool(snapshot.apply_url and snapshot.apply_url.strip())
    if not has_destination:
        missing.append("No official application URL")

    unanswered_mandatory = [
        q.question_id for q in answers if q.mandatory and (not q.answer or not q.answer.strip())
    ]
    if unanswered_mandatory:
        missing.append(f"Unanswered mandatory questions: {', '.join(unanswered_mandatory)}")

    is_ready = listing_valid and documents_attached and has_destination and not unanswered_mandatory
    return ReadinessChecklist(
        is_ready=is_ready,
        listing_valid=listing_valid,
        documents_attached=documents_attached,
        has_destination_url=has_destination,
        unanswered_mandatory_questions=unanswered_mandatory,
        missing_items=missing,
    )


def populate_answers_from_verified_facts(
    questions: list[ApplicationQuestion],
    verified_facts: dict[str, tuple[str, list[str]]] | None = None,
) -> list[ApplicationQuestion]:
    """Fill answers only from verified profile facts; leave unknown questions unanswered."""
    facts = verified_facts or {}
    populated: list[ApplicationQuestion] = []
    for q in questions:
        if q.answer and q.answer.strip():
            populated.append(q)
            continue
        fact = facts.get(q.question_id)
        if fact and fact[0].strip() and fact[1]:
            populated.append(
                q.model_copy(
                    update={
                        "answer": fact[0].strip(),
                        "evidence_ids": list(fact[1]),
                        "source": "verified_profile",
                    }
                )
            )
        else:
            populated.append(q.model_copy(update={"source": "unanswered"}))
    return populated


class ApplicationApprovalService:
    """Manages application preparation, version-bound approval, and manual submission confirmation."""

    def __init__(
        self,
        repository: ApprovalRepositoryInterface | None = None,
        matching_provider: MatchingProviderInterface | None = None,
        documents_provider: DocumentsProviderInterface | None = None,
    ) -> None:
        self.repo: ApprovalRepositoryInterface = repository or InMemoryApprovalRepository()
        self.matching_provider = matching_provider
        self.documents_provider = documents_provider

    def _require(self, application_id: str) -> ApplicationPackage:
        pkg = self.repo.get(application_id)
        if pkg is None:
            raise ApprovalWorkflowError(f"Application '{application_id}' not found.")
        return pkg

    def _record_transition(
        self,
        pkg: ApplicationPackage,
        *,
        to_status: ApprovalStatus,
        actor: str,
        action: str,
        note: str | None = None,
    ) -> ApplicationPackage:
        if to_status not in _VALID_TRANSITIONS[pkg.status]:
            raise ApprovalWorkflowError(
                f"Invalid state transition from '{pkg.status}' to '{to_status}'."
            )
        now = datetime.now(UTC)
        event = AuditEvent(
            event_id=str(uuid.uuid4()),
            timestamp=now,
            actor="owner" if actor == "owner" else "system",
            action=action,
            from_status=pkg.status,
            to_status=to_status,
            version_hash=pkg.version_hash,
            note=note,
        )
        pkg.status = to_status
        pkg.updated_at = now
        pkg.audit_history.append(event)
        return self.repo.save(pkg)

    def prepare_application(
        self,
        *,
        snapshot: InternshipSnapshot,
        resume_version_id: str | None = None,
        matching_ref: MatchingSummaryRef | None = None,
        documents_ref: DocumentBundleRef | None = None,
        questions: list[ApplicationQuestion] | None = None,
        verified_facts: dict[str, tuple[str, list[str]]] | None = None,
    ) -> ApplicationPackage:
        now = datetime.now(UTC)
        resolved_match = matching_ref
        if resolved_match is None and self.matching_provider is not None:
            resolved_match = self.matching_provider.get_match_summary(snapshot.opportunity_id)

        resolved_docs = documents_ref
        if resolved_docs is None and self.documents_provider is not None and resume_version_id:
            resolved_docs = self.documents_provider.get_document_bundle(
                snapshot.opportunity_id, resume_version_id
            )

        populated_answers = populate_answers_from_verified_facts(questions or [], verified_facts)
        readiness = evaluate_readiness(snapshot, resolved_docs, populated_answers)
        version_hash = compute_package_version_hash(
            snapshot, resolved_match, resolved_docs, populated_answers
        )
        initial_status: ApprovalStatus = "needs_review" if readiness.is_ready else "draft"

        pkg = ApplicationPackage(
            id=str(uuid.uuid4()),
            version_number=1,
            version_hash=version_hash,
            snapshot=snapshot,
            matching_ref=resolved_match,
            documents_ref=resolved_docs,
            answers=populated_answers,
            readiness=readiness,
            status=initial_status,
            audit_history=[
                AuditEvent(
                    event_id=str(uuid.uuid4()),
                    timestamp=now,
                    actor="system",
                    action="prepared_application",
                    from_status=None,
                    to_status=initial_status,
                    version_hash=version_hash,
                )
            ],
            created_at=now,
            updated_at=now,
        )
        return self.repo.save(pkg)

    def submit_for_review(self, application_id: str) -> ApplicationPackage:
        pkg = self._require(application_id)
        if not pkg.readiness.is_ready:
            raise ApprovalWorkflowError(
                f"Application is not ready for review: {'; '.join(pkg.readiness.missing_items)}"
            )
        return self._record_transition(
            pkg, to_status="needs_review", actor="owner", action="submitted_for_review"
        )

    def update_package(
        self,
        application_id: str,
        *,
        snapshot: InternshipSnapshot | None = None,
        documents_ref: DocumentBundleRef | None = None,
        answers: list[ApplicationQuestion] | None = None,
    ) -> ApplicationPackage:
        """Apply material edits; invalidates any prior approval if version_hash changes."""
        pkg = self._require(application_id)
        if pkg.status == "manually_confirmed_submitted":
            raise ApprovalWorkflowError("Cannot modify an already submitted application.")

        new_snapshot = snapshot or pkg.snapshot
        new_docs = documents_ref if documents_ref is not None else pkg.documents_ref
        new_answers = answers if answers is not None else pkg.answers
        new_hash = compute_package_version_hash(
            new_snapshot, pkg.matching_ref, new_docs, new_answers
        )
        if new_hash == pkg.version_hash:
            return pkg

        now = datetime.now(UTC)
        old_status = pkg.status
        was_approved = pkg.approved_version_hash is not None or pkg.status in (
            "approved",
            "ready_for_manual_submission",
        )
        pkg.snapshot = new_snapshot
        pkg.documents_ref = new_docs
        pkg.answers = new_answers
        pkg.readiness = evaluate_readiness(new_snapshot, new_docs, new_answers)
        pkg.version_number += 1
        pkg.version_hash = new_hash
        pkg.approved_version_hash = None
        pkg.approved_at = None
        pkg.status = "needs_review" if pkg.readiness.is_ready else "draft"
        pkg.updated_at = now
        pkg.audit_history.append(
            AuditEvent(
                event_id=str(uuid.uuid4()),
                timestamp=now,
                actor="owner",
                action="approval_invalidated_on_change" if was_approved else "package_updated",
                from_status=old_status,
                to_status=pkg.status,
                version_hash=new_hash,
            )
        )
        return self.repo.save(pkg)

    def approve(self, application_id: str, *, expected_version_hash: str) -> ApplicationPackage:
        """One-time approval bound strictly to expected_version_hash."""
        pkg = self._require(application_id)
        if pkg.approved_version_hash == pkg.version_hash and pkg.status in (
            "approved",
            "ready_for_manual_submission",
            "manually_confirmed_submitted",
        ):
            raise ApprovalWorkflowError("Duplicate approval rejected: this version is already approved.")
        if expected_version_hash != pkg.version_hash:
            raise ApprovalWorkflowError(
                "Stale approval rejected: expected_version_hash does not match current package."
            )
        if not pkg.readiness.is_ready:
            raise ApprovalWorkflowError(
                f"Cannot approve incomplete/invalid package: {'; '.join(pkg.readiness.missing_items)}"
            )

        pkg.approved_version_hash = pkg.version_hash
        pkg.approved_at = datetime.now(UTC)
        return self._record_transition(
            pkg,
            to_status="approved",
            actor="owner",
            action="approved_exact_version",
        )

    def request_changes(self, application_id: str, note: str) -> ApplicationPackage:
        pkg = self._require(application_id)
        pkg.approved_version_hash = None
        pkg.approved_at = None
        return self._record_transition(
            pkg,
            to_status="changes_requested",
            actor="owner",
            action="changes_requested",
            note=note,
        )

    def reject(self, application_id: str, note: str | None = None) -> ApplicationPackage:
        pkg = self._require(application_id)
        pkg.approved_version_hash = None
        pkg.approved_at = None
        return self._record_transition(
            pkg, to_status="rejected", actor="owner", action="rejected", note=note
        )

    def mark_ready_for_manual_submission(self, application_id: str) -> ApplicationPackage:
        pkg = self._require(application_id)
        if pkg.approved_version_hash != pkg.version_hash:
            raise ApprovalWorkflowError("Approval missing or invalidated for current version.")
        if pkg.snapshot.listing_status != "active":
            raise ApprovalWorkflowError(f"Listing is {pkg.snapshot.listing_status}.")
        return self._record_transition(
            pkg,
            to_status="ready_for_manual_submission",
            actor="owner",
            action="marked_ready_for_manual_submission",
        )

    def confirm_manual_submission(
        self,
        application_id: str,
        *,
        outcome: SubmissionOutcome = "submitted",
        note: str | None = None,
    ) -> ApplicationPackage:
        """Separate post-approval confirmation of manual submission."""
        pkg = self._require(application_id)
        if pkg.status == "manually_confirmed_submitted":
            raise ApprovalWorkflowError("Duplicate submission confirmation rejected.")
        if pkg.status != "ready_for_manual_submission":
            raise ApprovalWorkflowError(
                "Submission confirmation requires status 'ready_for_manual_submission'."
            )
        if pkg.approved_version_hash != pkg.version_hash:
            raise ApprovalWorkflowError("Approval does not match current version hash.")

        pkg.submission_confirmed_at = datetime.now(UTC)
        pkg.submission_outcome = outcome
        pkg.submission_note = note
        return self._record_transition(
            pkg,
            to_status="manually_confirmed_submitted",
            actor="owner",
            action="confirmed_manual_submission",
            note=note,
        )

    def generate_copy_ready_summary(self, application_id: str) -> CopyReadySummary:
        pkg = self._require(application_id)
        answers_lines = [
            f"- {q.prompt}: {q.answer or '[UNANSWERED]'}" for q in pkg.answers
        ]
        return CopyReadySummary(
            application_id=pkg.id,
            version_hash=pkg.version_hash,
            company=pkg.snapshot.company,
            title=pkg.snapshot.title,
            destination_url=pkg.snapshot.apply_url,
            resume_version_id=pkg.documents_ref.resume_version_id if pkg.documents_ref else None,
            tailored_resume_version_id=(
                pkg.documents_ref.tailored_resume_version_id if pkg.documents_ref else None
            ),
            cover_letter_subject=(
                pkg.documents_ref.cover_letter_subject if pkg.documents_ref else None
            ),
            cover_letter_body=(
                pkg.documents_ref.cover_letter_body if pkg.documents_ref else None
            ),
            answers_text="\n".join(answers_lines),
            checklist_passed=pkg.readiness.is_ready,
        )
