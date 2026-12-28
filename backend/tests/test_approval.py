"""Tests for TK-08 application preparation, approval integrity, and state transitions."""

from __future__ import annotations

import pytest

from app.approval import (
    ApplicationApprovalService,
    ApplicationQuestion,
    ApprovalWorkflowError,
    DocumentBundleRef,
    InternshipSnapshot,
    MatchingSummaryRef,
)


class _FakeMatching:
    def get_match_summary(self, opportunity_id: str) -> MatchingSummaryRef | None:
        return MatchingSummaryRef(
            match_id="match-1",
            score=84.5,
            eligibility_status="eligible",
            matched_skills=["Python", "FastAPI"],
            missing_skills=[],
        )


class _FakeDocuments:
    def get_document_bundle(self, opportunity_id: str, resume_version_id: str) -> DocumentBundleRef | None:
        return DocumentBundleRef(
            resume_version_id=resume_version_id,
            resume_sha256="abc123sha",
            tailored_resume_version_id="ver-tailored-1",
            tailored_resume_sha256="def456sha",
            cover_letter_subject="AI Intern Application",
            cover_letter_body="Grounded cover letter body.",
        )


def _snapshot(status: str = "active") -> InternshipSnapshot:
    return InternshipSnapshot(
        opportunity_id="opp-1",
        title="AI Engineering Intern",
        company="Sarvam AI",
        location="Bengaluru, India",
        work_mode="onsite",
        apply_url="https://boards.greenhouse.io/sarvam/jobs/1",
        listing_status=status,  # type: ignore[arg-type]
        stipend_min=40000,
        stipend_max=60000,
        currency="INR",
        stipend_period="month",
    )


def test_full_approval_and_manual_submission_flow():
    svc = ApplicationApprovalService(
        matching_provider=_FakeMatching(),
        documents_provider=_FakeDocuments(),
    )
    questions = [
        ApplicationQuestion(question_id="q-python", prompt="Years of Python?", mandatory=True),
        ApplicationQuestion(question_id="q-salary", prompt="Expected stipend?", mandatory=False),
    ]
    pkg = svc.prepare_application(
        snapshot=_snapshot(),
        resume_version_id="ver-base-1",
        questions=questions,
        verified_facts={"q-python": ("2 academic projects using Python", ["fact-proj-1"])},
    )

    assert pkg.status == "needs_review"
    assert pkg.readiness.is_ready is True
    assert pkg.answers[0].source == "verified_profile"
    assert pkg.answers[1].source == "unanswered"  # never fabricated

    approved = svc.approve(pkg.id, expected_version_hash=pkg.version_hash)
    assert approved.status == "approved"
    assert approved.approved_version_hash == pkg.version_hash

    # Duplicate approval rejected
    with pytest.raises(ApprovalWorkflowError):
        svc.approve(pkg.id, expected_version_hash=pkg.version_hash)

    ready = svc.mark_ready_for_manual_submission(pkg.id)
    assert ready.status == "ready_for_manual_submission"

    summary = svc.generate_copy_ready_summary(pkg.id)
    assert summary.checklist_passed is True
    assert "Years of Python?" in summary.answers_text

    confirmed = svc.confirm_manual_submission(pkg.id, outcome="submitted", note="Submitted via portal")
    assert confirmed.status == "manually_confirmed_submitted"
    assert confirmed.submission_outcome == "submitted"
    assert len(confirmed.audit_history) == 4

    # Duplicate submission confirmation rejected
    with pytest.raises(ApprovalWorkflowError):
        svc.confirm_manual_submission(pkg.id)


def test_material_change_invalidates_approval_and_rejects_stale_hash():
    svc = ApplicationApprovalService(documents_provider=_FakeDocuments())
    pkg = svc.prepare_application(snapshot=_snapshot(), resume_version_id="ver-base-1")
    old_hash = pkg.version_hash
    svc.approve(pkg.id, expected_version_hash=old_hash)

    # Material change invalidates approval
    updated = svc.update_package(
        pkg.id,
        answers=[
            ApplicationQuestion(
                question_id="q-relocate",
                prompt="Can relocate to Bengaluru?",
                mandatory=True,
                answer="Yes",
                source="owner_entered",
            )
        ],
    )
    assert updated.version_number == 2
    assert updated.version_hash != old_hash
    assert updated.approved_version_hash is None
    assert updated.status == "needs_review"

    # Approving with stale hash fails
    with pytest.raises(ApprovalWorkflowError):
        svc.approve(pkg.id, expected_version_hash=old_hash)

    # Cannot mark ready without re-approving
    with pytest.raises(ApprovalWorkflowError):
        svc.mark_ready_for_manual_submission(pkg.id)


def test_expired_listing_and_unanswered_mandatory_questions_block_approval():
    svc = ApplicationApprovalService(documents_provider=_FakeDocuments())

    # Unanswered mandatory question
    incomplete = svc.prepare_application(
        snapshot=_snapshot("active"),
        resume_version_id="ver-base-1",
        questions=[ApplicationQuestion(question_id="q-elig", prompt="Graduating 2027?", mandatory=True)],
    )
    assert incomplete.status == "draft"
    assert incomplete.readiness.is_ready is False
    with pytest.raises(ApprovalWorkflowError):
        svc.approve(incomplete.id, expected_version_hash=incomplete.version_hash)

    # Expired listing
    expired = svc.prepare_application(
        snapshot=_snapshot("expired"),
        resume_version_id="ver-base-1",
    )
    assert expired.readiness.listing_valid is False
    with pytest.raises(ApprovalWorkflowError):
        svc.approve(expired.id, expected_version_hash=expired.version_hash)
