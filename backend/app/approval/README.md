# Application Approval Engine (`backend/app/approval`) — TK-08

Isolated preparation, version-bound human approval, and manual submission confirmation service.

## Integration Contracts (for Codex)
- `MatchingProviderInterface`: `get_match_summary(opportunity_id) -> MatchingSummaryRef | None` (TK-06)
- `DocumentsProviderInterface`: `get_document_bundle(opportunity_id, resume_version_id) -> DocumentBundleRef | None` (TK-07)
- `ApprovalRepositoryInterface`: `get`, `save`, `list_all` (reference `InMemoryApprovalRepository` provided)

## Integrity Guarantees
- Approval is bound to `ApplicationPackage.version_hash` (SHA-256 of snapshot, matching ref, document refs, and answers).
- Any material change via `update_package(...)` increments `version_number`, recomputes `version_hash`, and invalidates prior approval.
- Duplicate approvals, duplicate submission confirmations, stale `expected_version_hash`, expired/withdrawn listings, and invalid state transitions raise `ApprovalWorkflowError`.
