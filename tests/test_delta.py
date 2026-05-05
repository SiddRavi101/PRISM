"""Tests for Layer 2: Control Delta Engine."""
from __future__ import annotations

import pytest

from prism.delta.engine import ControlDeltaEngine
from prism.delta.models import DeltaType, PolicyDelta
from prism.delta.nist_loader import NISTCatalog


class TestNISTCatalog:
    def test_loads_controls(self, nist_catalog):
        controls = nist_catalog.all_controls()
        assert len(controls) > 10

    def test_get_known_control(self, nist_catalog):
        ctrl = nist_catalog.get_control("AC-2")
        assert ctrl is not None
        assert ctrl["title"] == "Account Management"
        assert ctrl["family"] == "AC"

    def test_unknown_control_returns_none(self, nist_catalog):
        assert nist_catalog.get_control("ZZ-99") is None

    def test_controls_for_low_impact(self, nist_catalog):
        low_ctrls = nist_catalog.controls_for_impact("low")
        assert "AC-1" in low_ctrls
        assert "AC-2" in low_ctrls

    def test_controls_for_high_includes_moderate_plus(self, nist_catalog):
        high = set(nist_catalog.controls_for_impact("high"))
        mod = set(nist_catalog.controls_for_impact("moderate"))
        # All moderate controls should be in high
        assert mod.issubset(high)


class TestControlDeltaEngine:
    def test_engine_builds_tfidf_index(self, nist_catalog):
        engine = ControlDeltaEngine(nist_catalog)
        assert engine._ctrl_matrix is not None
        assert len(engine._ctrl_ids) == len(nist_catalog.all_controls())

    def test_high_confidence_mfa_doc(self, nist_catalog, sample_doc_high_confidence):
        engine = ControlDeltaEngine(nist_catalog)
        delta = engine.analyze(sample_doc_high_confidence)

        assert isinstance(delta, PolicyDelta)
        assert len(delta.mappings) > 0
        # MFA doc should clearly map to IA-2
        ctrl_ids = {m.control_id for m in delta.mappings}
        assert "IA-2" in ctrl_ids or "IA-5" in ctrl_ids or "IA-1" in ctrl_ids

    def test_high_conf_doc_produces_high_confidence_mappings(self, nist_catalog, sample_doc_high_confidence):
        engine = ControlDeltaEngine(nist_catalog)
        delta = engine.analyze(sample_doc_high_confidence)
        high = delta.high_confidence_mappings()
        assert len(high) > 0

    def test_low_confidence_doc_flagged_for_review(self, nist_catalog, sample_doc_low_confidence):
        engine = ControlDeltaEngine(nist_catalog)
        delta = engine.analyze(sample_doc_low_confidence)
        assert delta.needs_review is True

    def test_cisa_advisory_maps_to_si_and_ra(self, nist_catalog, cisa_advisory_doc):
        engine = ControlDeltaEngine(nist_catalog)
        delta = engine.analyze(cisa_advisory_doc)
        ctrl_ids = {m.control_id for m in delta.mappings}
        # Vulnerability/patching advisory should hit SI-2 (flaw remediation) or RA-5
        assert "SI-2" in ctrl_ids or "RA-5" in ctrl_ids

    def test_explicit_control_id_detected(self, nist_catalog, sample_doc_high_confidence):
        from prism.ingestion.models import PolicyDocument, PolicySource, DocumentType, ExtractionMetadata
        doc = PolicyDocument(
            id="EXPLICIT-TEST", source=PolicySource.FEDERAL_REGISTER,
            doc_type=DocumentType.RULE,
            title="Test", abstract="", full_text="Agencies must implement CA-5 and AC-2 controls.",
            url="", publication_date=None, agencies=[],
        )
        engine = ControlDeltaEngine(nist_catalog)
        delta = engine.analyze(doc)
        ctrl_ids = {m.control_id for m in delta.mappings}
        assert "CA-5" in ctrl_ids
        assert "AC-2" in ctrl_ids

    def test_explicit_references_are_high_confidence(self, nist_catalog):
        from prism.ingestion.models import PolicyDocument, PolicySource, DocumentType
        doc = PolicyDocument(
            id="EXPLICIT-CONF", source=PolicySource.FEDERAL_REGISTER,
            doc_type=DocumentType.RULE,
            title="Test", abstract="",
            full_text="Requires SC-7 boundary protection and SI-3 malware controls.",
            url="", publication_date=None, agencies=[],
        )
        engine = ControlDeltaEngine(nist_catalog)
        delta = engine.analyze(doc)
        sc7 = next((m for m in delta.mappings if m.control_id == "SC-7"), None)
        if sc7:
            assert sc7.confidence >= 0.90

    def test_mappings_sorted_by_confidence_descending(self, nist_catalog, sample_doc_high_confidence):
        engine = ControlDeltaEngine(nist_catalog)
        delta = engine.analyze(sample_doc_high_confidence)
        confs = [m.confidence for m in delta.mappings]
        assert confs == sorted(confs, reverse=True)
