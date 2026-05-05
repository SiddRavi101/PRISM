from __future__ import annotations
import json
import logging
from pathlib import Path

from prism.delta.models import ControlMapping, PolicyDelta
from prism.delta.nist_loader import NISTCatalog
from .models import (
    DataClassification, ImpactLevel, SystemApplicabilityResult,
    SystemControlGap, SystemProfile,
)

logger = logging.getLogger(__name__)

# Data classifications that indicate higher sensitivity — used to boost impact
_SENSITIVE_CLASSIFICATIONS = {
    DataClassification.CUI,
    DataClassification.PII,
    DataClassification.CONTROLLED_UNCLASSIFIED,
}

# Controls that are ALWAYS applicable regardless of impact level when PII is present
_PII_MANDATORY_FAMILIES = {"PT", "AC", "SC", "AU"}


class SystemApplicabilityEngine:
    """
    Evaluates which systems are affected by a set of policy deltas.

    Logic:
    - A control mapping applies to a system if:
        (a) the control is in the NIST baseline for the system's impact level, OR
        (b) the system handles data classifications that trigger the control family
    - Confidence is modulated by the mapping confidence × system impact scoring
    """

    def __init__(self, catalog: NISTCatalog, systems_path: Path) -> None:
        self._catalog = catalog
        self._systems = self._load_systems(systems_path)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def evaluate(self, delta: PolicyDelta) -> list[SystemApplicabilityResult]:
        """Return applicability results for every system against a PolicyDelta."""
        results = []
        for system in self._systems:
            result = self._evaluate_one(system, delta)
            results.append(result)
        return results

    def evaluate_batch(
        self, deltas: list[PolicyDelta]
    ) -> dict[str, list[SystemApplicabilityResult]]:
        """Return {document_id: [SystemApplicabilityResult]} for all deltas."""
        return {delta.document.id: self.evaluate(delta) for delta in deltas}

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _evaluate_one(
        self, system: SystemProfile, delta: PolicyDelta
    ) -> SystemApplicabilityResult:
        applicable: list[ControlMapping] = []
        gaps: list[SystemControlGap] = []

        baseline_ctrl_ids = set(
            self._catalog.controls_for_impact(system.impact_level.value)
        )

        for mapping in delta.mappings:
            ctrl = self._catalog.get_control(mapping.control_id)
            if ctrl is None:
                continue

            in_baseline = mapping.control_id in baseline_ctrl_ids
            pii_trigger = (
                ctrl["family"] in _PII_MANDATORY_FAMILIES
                and DataClassification.PII in system.data_classifications
            )
            sensitive_trigger = bool(
                _SENSITIVE_CLASSIFICATIONS & set(system.data_classifications)
            )

            applies = in_baseline or pii_trigger or (
                sensitive_trigger and mapping.confidence >= 0.5
            )

            if applies:
                # Confidence adjustment: high-impact systems get a small boost
                impact_mult = {"low": 0.9, "moderate": 1.0, "high": 1.05}[
                    system.impact_level.value
                ]
                adjusted_conf = round(
                    min(mapping.confidence * impact_mult, 0.99), 3
                )

                effective_mapping = ControlMapping(
                    control_id=mapping.control_id,
                    control_title=mapping.control_title,
                    family=mapping.family,
                    family_name=mapping.family_name,
                    delta_type=mapping.delta_type,
                    confidence=adjusted_conf,
                    matched_keywords=mapping.matched_keywords,
                    matched_snippets=mapping.matched_snippets,
                )
                applicable.append(effective_mapping)

                # If required by baseline and no evidence of implementation → gap
                if in_baseline:
                    gaps.append(SystemControlGap(
                        control_id=mapping.control_id,
                        control_title=mapping.control_title,
                        family=ctrl["family"],
                        family_name=ctrl["family_name"],
                        required_by_baseline=True,
                        triggered_by_policy=True,
                        confidence=adjusted_conf,
                        needs_review=adjusted_conf < 0.65,
                    ))

        applicability_confidence = (
            round(sum(m.confidence for m in applicable) / len(applicable), 3)
            if applicable else 0.0
        )

        rationale = self._build_rationale(system, applicable, baseline_ctrl_ids)

        return SystemApplicabilityResult(
            system=system,
            policy_delta=delta,
            applicable_mappings=applicable,
            control_gaps=gaps,
            applicability_confidence=applicability_confidence,
            needs_review=applicability_confidence < 0.65 or delta.needs_review,
            rationale=rationale,
        )

    def _build_rationale(
        self,
        system: SystemProfile,
        applicable: list[ControlMapping],
        baseline_ids: set[str],
    ) -> str:
        families = list({m.family for m in applicable})
        high_conf = [m for m in applicable if m.confidence >= 0.65]
        low_conf = [m for m in applicable if m.confidence < 0.65]

        parts = [
            f"System '{system.name}' (impact: {system.impact_level.value}, "
            f"env: {system.environment}) is affected by {len(applicable)} control(s) "
            f"across {len(families)} famil{'y' if len(families) == 1 else 'ies'}.",
        ]
        if high_conf:
            parts.append(
                f"{len(high_conf)} control(s) have high confidence (≥0.65): "
                + ", ".join(m.control_id for m in high_conf[:5])
                + ("…" if len(high_conf) > 5 else ".")
            )
        if low_conf:
            parts.append(
                f"{len(low_conf)} control(s) are low-confidence and flagged for human review."
            )
        if DataClassification.PII in system.data_classifications:
            parts.append("PII data present — PT and privacy-adjacent controls apply.")

        return " ".join(parts)

    def _load_systems(self, path: Path) -> list[SystemProfile]:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        systems = [SystemProfile.from_dict(s) for s in data["systems"]]
        logger.info("Loaded %d system profiles", len(systems))
        return systems
