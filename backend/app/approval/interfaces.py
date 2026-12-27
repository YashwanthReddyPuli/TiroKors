"""Integration interfaces for matching, documents, and persistence."""

from __future__ import annotations

from typing import Protocol

from app.approval.schemas import ApplicationPackage, DocumentBundleRef, MatchingSummaryRef


class MatchingProviderInterface(Protocol):
    """Contract for reading matching results from TK-06."""

    def get_match_summary(self, opportunity_id: str) -> MatchingSummaryRef | None: ...


class DocumentsProviderInterface(Protocol):
    """Contract for reading generated document bundles from TK-07."""

    def get_document_bundle(
        self, opportunity_id: str, resume_version_id: str
    ) -> DocumentBundleRef | None: ...


class ApprovalRepositoryInterface(Protocol):
    """Repository contract for persisting application packages and audit events."""

    def get(self, application_id: str) -> ApplicationPackage | None: ...

    def save(self, package: ApplicationPackage) -> ApplicationPackage: ...

    def list_all(self) -> list[ApplicationPackage]: ...


class InMemoryApprovalRepository:
    """In-memory repository implementation for isolated testing and reference."""

    def __init__(self) -> None:
        self._items: dict[str, ApplicationPackage] = {}

    def get(self, application_id: str) -> ApplicationPackage | None:
        item = self._items.get(application_id)
        return item.model_copy(deep=True) if item else None

    def save(self, package: ApplicationPackage) -> ApplicationPackage:
        stored = package.model_copy(deep=True)
        self._items[stored.id] = stored
        return stored.model_copy(deep=True)

    def list_all(self) -> list[ApplicationPackage]:
        return [item.model_copy(deep=True) for item in self._items.values()]
