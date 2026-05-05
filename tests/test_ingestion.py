"""Tests for Layer 1: Policy Ingestion Engine."""
from __future__ import annotations
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

from prism.ingestion.models import (
    DocumentType, ExtractionMetadata, PolicyDocument, PolicySource
)


class TestExtractionMetadata:
    def test_needs_review_below_threshold(self):
        meta = ExtractionMetadata(confidence=0.50, method="test")
        assert meta.needs_review is True

    def test_needs_review_above_threshold(self):
        meta = ExtractionMetadata(confidence=0.80, method="test")
        assert meta.needs_review is False

    def test_needs_review_at_threshold(self):
        meta = ExtractionMetadata(confidence=0.65, method="test")
        assert meta.needs_review is False


class TestPolicyDocument:
    def test_overall_confidence_average(self):
        doc = PolicyDocument(
            id="T1", source=PolicySource.FEDERAL_REGISTER,
            doc_type=DocumentType.RULE, title="Test", abstract="", full_text="",
            url="", publication_date=None, agencies=[],
            title_meta=ExtractionMetadata(0.9, "test"),
            abstract_meta=ExtractionMetadata(0.7, "test"),
            full_text_meta=ExtractionMetadata(0.5, "test"),
        )
        assert doc.overall_confidence == pytest.approx(0.7, abs=0.01)

    def test_needs_review_when_any_field_low(self):
        doc = PolicyDocument(
            id="T2", source=PolicySource.FEDERAL_REGISTER,
            doc_type=DocumentType.RULE, title="Test", abstract="", full_text="",
            url="", publication_date=None, agencies=[],
            title_meta=ExtractionMetadata(0.9, "test"),
            abstract_meta=ExtractionMetadata(0.3, "test"),   # low
            full_text_meta=ExtractionMetadata(0.9, "test"),
        )
        assert doc.needs_review is True

    def test_searchable_text_lowercased(self):
        doc = PolicyDocument(
            id="T3", source=PolicySource.CISA, doc_type=DocumentType.ADVISORY,
            title="CRITICAL", abstract="ADVISORY", full_text="PATCH",
            url="", publication_date=None, agencies=[],
        )
        assert doc.searchable_text() == "critical advisory patch"

    def test_needs_review_all_high_confidence(self):
        doc = PolicyDocument(
            id="T4", source=PolicySource.FEDERAL_REGISTER,
            doc_type=DocumentType.RULE, title="Test", abstract="text", full_text="text",
            url="", publication_date=None, agencies=[],
            title_meta=ExtractionMetadata(0.95, "api"),
            abstract_meta=ExtractionMetadata(0.90, "api"),
            full_text_meta=ExtractionMetadata(0.88, "api"),
        )
        assert doc.needs_review is False
