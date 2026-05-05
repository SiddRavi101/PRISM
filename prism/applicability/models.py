from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from prism.delta.models import ControlMapping, PolicyDelta


class ImpactLevel(str, Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class DataClassification(str, Enum):
    PUBLIC = "PUBLIC"
    FOUO = "FOUO"                        # For Official Use Only
    CUI = "CUI"                          # Controlled Unclassified Information
    PII = "PII"                          # Personally Identifiable Information
    CONTROLLED_UNCLASSIFIED = "CONTROLLED_UNCLASSIFIED"


@dataclass
class SystemProfile:
    id: str
    name: str
    description: str
    impact_level: ImpactLevel
    data_classifications: list[DataClassification]
    owner: str
    environment: str                     # "cloud", "on-premise", "hybrid"
    interconnections: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: dict) -> "SystemProfile":
        return cls(
            id=d["id"],
            name=d["name"],
            description=d["description"],
            impact_level=ImpactLevel(d["impact_level"]),
            data_classifications=[DataClassification(c) for c in d["data_classifications"]],
            owner=d["owner"],
            environment=d["environment"],
            interconnections=d.get("interconnections", []),
        )


@dataclass
class SystemControlGap:
    """A single control that is required but not confirmed implemented."""
    control_id: str
    control_title: str
    family: str
    family_name: str
    required_by_baseline: bool
    triggered_by_policy: bool
    confidence: float
    needs_review: bool


@dataclass
class SystemApplicabilityResult:
    """Applicability analysis for one system against one policy delta."""
    system: SystemProfile
    policy_delta: PolicyDelta
    applicable_mappings: list[ControlMapping]
    control_gaps: list[SystemControlGap]
    applicability_confidence: float
    needs_review: bool
    rationale: str = ""

    @property
    def system_id(self) -> str:
        return self.system.id

    @property
    def system_name(self) -> str:
        return self.system.name
