"""Tests for Layer 4: Output Engine."""
from __future__ import annotations
from pathlib import Path
import tempfile

import pytest

from prism.applicability.engine import SystemApplicabilityEngine
from prism.delta.engine import ControlDeltaEngine
from prism.output.brief_generator import ImpactBriefGenerator
from prism.output.engine import OutputEngine
from prism.output.gap_analyzer import GapAnalyzer
from prism.output.models import ImpactBrief, ControlGapItem, POAMItem, POAMPriority, POAMStatus
from prism.output.poam_generator import POAMGenerator

DATA_DIR = Path(__file__).parent.parent / "data"


@pytest.fixture
def full_pipeline_data(nist_catalog, sample_doc_high_confidence):
    delta = ControlDeltaEngine(nist_catalog).analyze(sample_doc_high_confidence)
    engine = SystemApplicabilityEngine(nist_catalog, DATA_DIR / "systems.json")
    results = engine.evaluate(delta)
    return delta, results, nist_catalog


class TestImpactBriefGenerator:
    def test_generates_brief(self, full_pipeline_data):
        delta, results, _ = full_pipeline_data
        brief = ImpactBriefGenerator().generate(delta, results)
        assert isinstance(brief, ImpactBrief)
        assert len(brief.executive_summary) > 50
        assert brief.policy_id == delta.document.id

    def test_brief_flags_review_when_doc_low_confidence(
        self, nist_catalog, sample_doc_low_confidence
    ):
        delta = ControlDeltaEngine(nist_catalog).analyze(sample_doc_low_confidence)
        engine = SystemApplicabilityEngine(nist_catalog, DATA_DIR / "systems.json")
        results = engine.evaluate(delta)
        brief = ImpactBriefGenerator().generate(delta, results)
        assert brief.needs_review is True

    def test_key_findings_populated(self, full_pipeline_data):
        delta, results, _ = full_pipeline_data
        brief = ImpactBriefGenerator().generate(delta, results)
        assert len(brief.key_findings) >= 1

    def test_stats_consistent(self, full_pipeline_data):
        delta, results, _ = full_pipeline_data
        brief = ImpactBriefGenerator().generate(delta, results)
        assert brief.high_confidence_count + brief.low_confidence_count <= brief.total_controls_triggered


class TestGapAnalyzer:
    def test_produces_gap_items(self, full_pipeline_data):
        delta, results, nist_catalog = full_pipeline_data
        gaps = GapAnalyzer(nist_catalog).analyze(results, delta)
        assert isinstance(gaps, list)

    def test_gap_items_have_recommendation(self, full_pipeline_data):
        delta, results, nist_catalog = full_pipeline_data
        gaps = GapAnalyzer(nist_catalog).analyze(results, delta)
        for gap in gaps:
            assert len(gap.recommendation) > 0

    def test_gap_confidence_within_range(self, full_pipeline_data):
        delta, results, nist_catalog = full_pipeline_data
        gaps = GapAnalyzer(nist_catalog).analyze(results, delta)
        for gap in gaps:
            assert 0.0 <= gap.confidence <= 1.0


class TestPOAMGenerator:
    def test_generates_poam_items(self, full_pipeline_data):
        delta, results, _ = full_pipeline_data
        items = POAMGenerator().generate(results, delta)
        assert isinstance(items, list)

    def test_poam_items_have_required_fields(self, full_pipeline_data):
        delta, results, _ = full_pipeline_data
        items = POAMGenerator().generate(results, delta)
        for item in items:
            assert item.poam_id.startswith("POAM-")
            assert item.system_id
            assert item.control_id
            assert item.status == POAMStatus.OPEN
            assert len(item.milestones) == 4

    def test_high_impact_gets_higher_priority(self, full_pipeline_data):
        delta, results, _ = full_pipeline_data
        items = POAMGenerator().generate(results, delta)
        high_items = [i for i in items if "Financial" in i.system_name or "Research" in i.system_name]
        if high_items:
            for item in high_items:
                assert item.priority in (POAMPriority.CRITICAL, POAMPriority.HIGH)

    def test_low_confidence_items_flagged(self, nist_catalog, sample_doc_low_confidence):
        delta = ControlDeltaEngine(nist_catalog).analyze(sample_doc_low_confidence)
        engine = SystemApplicabilityEngine(nist_catalog, DATA_DIR / "systems.json")
        results = engine.evaluate(delta)
        items = POAMGenerator().generate(results, delta)
        for item in items:
            if item.needs_review:
                assert "⚠" in item.comments


class TestOutputEngine:
    def test_writes_output_files(self, full_pipeline_data):
        delta, results, nist_catalog = full_pipeline_data
        with tempfile.TemporaryDirectory() as tmpdir:
            engine = OutputEngine(nist_catalog, Path(tmpdir))
            brief_path, gap_path, poam_path = engine.generate(delta, results)
            assert Path(brief_path).exists()
            assert Path(gap_path).exists()
            assert Path(poam_path).exists()

    def test_brief_markdown_contains_expected_sections(self, full_pipeline_data):
        delta, results, nist_catalog = full_pipeline_data
        with tempfile.TemporaryDirectory() as tmpdir:
            engine = OutputEngine(nist_catalog, Path(tmpdir))
            brief_path, _, _ = engine.generate(delta, results)
            content = Path(brief_path).read_text(encoding="utf-8")
            assert "# PRISM Impact Brief" in content
            assert "Executive Summary" in content
            assert "Key Findings" in content

    def test_json_summary_written(self, full_pipeline_data):
        delta, results, nist_catalog = full_pipeline_data
        with tempfile.TemporaryDirectory() as tmpdir:
            engine = OutputEngine(nist_catalog, Path(tmpdir))
            engine.generate(delta, results)
            json_files = list(Path(tmpdir).glob("summary_*.json"))
            assert len(json_files) == 1
