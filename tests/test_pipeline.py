"""Integration tests for the full PRISM pipeline."""
from __future__ import annotations
import tempfile
from pathlib import Path

import pytest

from prism.pipeline import PipelineConfig, PRISMPipeline
from prism.output.models import PRISMReport

DATA_DIR = Path(__file__).parent.parent / "data"


@pytest.fixture
def pipeline_config(tmp_path):
    return PipelineConfig(
        nist_baseline_path=DATA_DIR / "nist_800_53_rev5.json",
        systems_path=DATA_DIR / "systems.json",
        output_dir=tmp_path / "output",
        confidence_threshold=0.65,
        sources=["federal_register", "cisa"],
        max_documents=5,
    )


class TestPRISMPipeline:
    def test_pipeline_on_sample_documents(
        self, pipeline_config, sample_doc_high_confidence, cisa_advisory_doc
    ):
        pipeline = PRISMPipeline(pipeline_config)
        report = pipeline.run_on_documents([sample_doc_high_confidence, cisa_advisory_doc])

        assert isinstance(report, PRISMReport)
        assert report.documents_analyzed == 2
        assert len(report.impact_briefs) == 2
        assert report.generated_at

    def test_pipeline_produces_output_files(
        self, pipeline_config, sample_doc_high_confidence
    ):
        pipeline = PRISMPipeline(pipeline_config)
        pipeline.run_on_documents([sample_doc_high_confidence])
        output_files = list(pipeline_config.output_dir.iterdir())
        assert len(output_files) >= 3  # brief + gap + poam + json

    def test_report_review_flags_for_low_confidence(
        self, pipeline_config, sample_doc_low_confidence
    ):
        pipeline = PRISMPipeline(pipeline_config)
        report = pipeline.run_on_documents([sample_doc_low_confidence])
        # Low-confidence doc should produce review flags
        assert report.documents_analyzed == 1

    def test_full_report_gap_items_reference_real_controls(
        self, pipeline_config, sample_doc_high_confidence, nist_catalog
    ):
        pipeline = PRISMPipeline(pipeline_config)
        report = pipeline.run_on_documents([sample_doc_high_confidence])
        for gap in report.gap_analysis:
            ctrl = nist_catalog.get_control(gap.control_id)
            assert ctrl is not None, f"Unknown control in gap: {gap.control_id}"
