from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from prism.ingestion.models import PolicyDocument


class DeltaType(str, Enum):
    NEW_REQUIREMENT = "new_requirement"
    MODIFIED_REQUIREMENT = "modified_requirement"
    REFERENCES_CONTROL = "references_control"
    POTENTIALLY_IMPACTS = "potentially_impacts"


@dataclass
class ControlMapping:
    """A single policy-to-control mapping with confidence scoring."""
    control_id: str          # e.g. "AC-2"
    control_title: str
    family: str              # e.g. "AC"
    family_name: str         # e.g. "Access Control"
    delta_type: DeltaType
    confidence: float        # 0.0–1.0
    matched_keywords: list[str] = field(default_factory=list)
    matched_snippets: list[str] = field(default_factory=list)
    needs_review: bool = False

    def __post_init__(self) -> None:
        self.needs_review = self.confidence < 0.65


@dataclass
class PolicyDelta:
    """All control mappings derived from a single policy document."""
    document: PolicyDocument
    mappings: list[ControlMapping] = field(default_factory=list)
    overall_confidence: float = 0.0
    needs_review: bool = False

    def mappings_by_family(self) -> dict[str, list[ControlMapping]]:
        result: dict[str, list[ControlMapping]] = {}
        for m in self.mappings:
            result.setdefault(m.family, []).append(m)
        return result

    def high_confidence_mappings(self) -> list[ControlMapping]:
        return [m for m in self.mappings if m.confidence >= 0.65]

    def low_confidence_mappings(self) -> list[ControlMapping]:
        return [m for m in self.mappings if m.confidence < 0.65]
