from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class PolicySource(str, Enum):
    FEDERAL_REGISTER = "federal_register"
    CISA = "cisa"


class DocumentType(str, Enum):
    RULE = "rule"
    PROPOSED_RULE = "proposed_rule"
    NOTICE = "notice"
    ADVISORY = "advisory"
    GUIDANCE = "guidance"
    UNKNOWN = "unknown"


@dataclass
class ExtractionMetadata:
    """Confidence scoring and provenance for an extracted field."""
    confidence: float          # 0.0–1.0
    method: str                # e.g. "rss_field", "html_scrape", "regex"
    raw_value: Optional[str] = None
    needs_review: bool = False

    def __post_init__(self) -> None:
        self.needs_review = self.confidence < 0.65


@dataclass
class PolicyDocument:
    """Normalized policy document from any ingestion source."""
    id: str
    source: PolicySource
    doc_type: DocumentType
    title: str
    abstract: str
    full_text: str
    url: str
    publication_date: Optional[datetime]
    agencies: list[str]

    # Confidence scores for key extracted fields
    title_meta: ExtractionMetadata = field(default_factory=lambda: ExtractionMetadata(1.0, "structured"))
    abstract_meta: ExtractionMetadata = field(default_factory=lambda: ExtractionMetadata(1.0, "structured"))
    full_text_meta: ExtractionMetadata = field(default_factory=lambda: ExtractionMetadata(1.0, "structured"))

    # Raw source payload for auditability
    raw_payload: dict = field(default_factory=dict)

    @property
    def overall_confidence(self) -> float:
        scores = [self.title_meta.confidence, self.abstract_meta.confidence, self.full_text_meta.confidence]
        return round(sum(scores) / len(scores), 3)

    @property
    def needs_review(self) -> bool:
        return (
            self.title_meta.needs_review
            or self.abstract_meta.needs_review
            or self.full_text_meta.needs_review
        )

    def searchable_text(self) -> str:
        return f"{self.title} {self.abstract} {self.full_text}".lower()
