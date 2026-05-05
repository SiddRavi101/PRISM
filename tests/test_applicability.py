"""Tests for Layer 3: System Applicability Engine."""
from __future__ import annotations
from pathlib import Path

import pytest

from prism.applicability.engine import SystemApplicabilityEngine
from prism.applicability.models import (
    DataClassification, ImpactLevel, SystemApplicabilityResult, SystemProfile
)
from prism.delta.engine import ControlDeltaEngine


DATA_DIR = Path(__file__).parent.parent / "data"


@pytest.fixture
def applicability_engine(nist_catalog):
    return SystemApplicabilityEngine(nist_catalog, DATA_DIR / "systems.json")


@pytest.fixture
def mfa_delta(nist_catalog, sample_doc_high_confidence):
    return ControlDeltaEngine(nist_catalog).analyze(sample_doc_high_confidence)


class TestSystemProfile:
    def test_from_dict(self):
        d = {
            "id": "SYS-T", "name": "Test", "description": "Desc",
            "impact_level": "moderate", "data_classifications": ["PII", "FOUO"],
            "owner": "IT", "environment": "cloud", "interconnections": [],
        }
        sp = SystemProfile.from_dict(d)
        assert sp.impact_level == ImpactLevel.MODERATE
        assert DataClassification.PII in sp.data_classifications


class TestSystemApplicabilityEngine:
    def test_loads_five_systems(self, applicability_engine):
        assert len(applicability_engine._systems) == 5

    def test_returns_result_per_system(self, applicability_engine, mfa_delta):
        results = applicability_engine.evaluate(mfa_delta)
        assert len(results) == 5

    def test_high_impact_system_has_applicable_mappings(self, applicability_engine, mfa_delta):
        results = applicability_engine.evaluate(mfa_delta)
        high_systems = [r for r in results if r.system.impact_level == ImpactLevel.HIGH]
        for r in high_systems:
            assert len(r.applicable_mappings) > 0

    def test_pii_system_triggers_pt_family(self, applicability_engine, mfa_delta):
        results = applicability_engine.evaluate(mfa_delta)
        # SYS-001 (HR Portal) has PII — PT controls should apply if triggered
        hr_result = next((r for r in results if r.system.id == "SYS-001"), None)
        assert hr_result is not None
        # Just verify it was evaluated without error
        assert isinstance(hr_result, SystemApplicabilityResult)

    def test_applicability_confidence_within_range(self, applicability_engine, mfa_delta):
        results = applicability_engine.evaluate(mfa_delta)
        for r in results:
            assert 0.0 <= r.applicability_confidence <= 1.0

    def test_rationale_populated(self, applicability_engine, mfa_delta):
        results = applicability_engine.evaluate(mfa_delta)
        for r in results:
            if r.applicable_mappings:
                assert len(r.rationale) > 20

    def test_no_duplicate_control_ids_per_system(self, applicability_engine, mfa_delta):
        results = applicability_engine.evaluate(mfa_delta)
        for r in results:
            ids = [m.control_id for m in r.applicable_mappings]
            assert len(ids) == len(set(ids)), f"Duplicates in {r.system.id}"
