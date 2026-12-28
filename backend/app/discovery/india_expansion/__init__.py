"""India-focused internship source expansion adapters and verified manifest."""

from app.discovery.india_expansion.manifest import (
    INDIA_EXPANSION_MANIFEST,
    to_source_capabilities,
)
from app.discovery.india_expansion.schemas import (
    AdapterHealthReport,
    ExpandedSourceMetadata,
    ExpansionRunReport,
)
from app.discovery.india_expansion.service import IndiaExpansionService
from app.discovery.india_expansion.smartrecruiters import SmartRecruitersAdapter

__all__ = [
    "AdapterHealthReport",
    "ExpandedSourceMetadata",
    "ExpansionRunReport",
    "INDIA_EXPANSION_MANIFEST",
    "IndiaExpansionService",
    "SmartRecruitersAdapter",
    "to_source_capabilities",
]
