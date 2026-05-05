from __future__ import annotations
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

from prism.applicability.engine import SystemApplicabilityEngine
from prism.applicability.models import SystemApplicabilityResult
from prism.delta.engine import ControlDeltaEngine
from prism.delta.models import PolicyDelta
from prism.delta.nist_loader import NISTCatalog
from prism.ingestion.cisa import CISAIngester
from prism.ingestion.federal_register import FederalRegisterIngester
from prism.ingestion.models import PolicyDocument
from prism.output.engine import OutputEngine
from prism.output.models import PRISMReport

logger = logging.getLogger(__name__)


@dataclass
class PipelineConfig:
    nist_baseline_path: Path
    systems_path: Path
    output_dir: Path
    confidence_threshold: float = 0.65
    sources: list[str] = field(default_factory=lambda: ["federal_register", "cisa"])
    max_documents: int = 50


class PRISMPipeline:
    """
    Full end-to-end pipeline:
      Ingest → Delta Analysis → Applicability → Output
    """

    def __init__(self, config: PipelineConfig) -> None:
        self._config = config
        self._catalog = NISTCatalog(config.nist_baseline_path)
        self._delta_engine = ControlDeltaEngine(self._catalog)
        self._applicability_engine = SystemApplicabilityEngine(
            self._catalog, config.systems_path
        )
        self._output_engine = OutputEngine(self._catalog, config.output_dir)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run(self) -> PRISMReport:
        """Execute the full pipeline and return a PRISMReport."""
        logger.info("=== PRISM Pipeline starting ===")

        # Layer 1 — Ingest
        documents = list(self._ingest())
        logger.info("Ingested %d documents", len(documents))

        # Layer 2 — Control Delta
        deltas = [self._delta_engine.analyze(doc) for doc in documents]
        logger.info("Produced %d policy deltas", len(deltas))

        # Layer 3 — System Applicability
        all_applicability: dict[str, list[SystemApplicabilityResult]] = {}
        for delta in deltas:
            results = self._applicability_engine.evaluate(delta)
            all_applicability[delta.document.id] = results

        # Layer 4 — Output
        for delta in deltas:
            results = all_applicability.get(delta.document.id, [])
            try:
                self._output_engine.generate(delta, results)
            except Exception as exc:
                logger.error("Output generation failed for %s: %s", delta.document.id, exc)

        report = self._output_engine.build_full_report(deltas, all_applicability)
        logger.info(
            "=== PRISM Pipeline complete: %d briefs, %d gaps, %d POA&M items ===",
            len(report.impact_briefs),
            len(report.gap_analysis),
            len(report.poam_items),
        )
        return report

    def run_on_documents(self, documents: list[PolicyDocument]) -> PRISMReport:
        """Run the pipeline on a pre-supplied document list (useful for testing)."""
        deltas = [self._delta_engine.analyze(doc) for doc in documents]
        all_applicability = {
            delta.document.id: self._applicability_engine.evaluate(delta)
            for delta in deltas
        }
        for delta in deltas:
            self._output_engine.generate(delta, all_applicability[delta.document.id])
        return self._output_engine.build_full_report(deltas, all_applicability)

    # ------------------------------------------------------------------
    # Ingestion
    # ------------------------------------------------------------------

    def _ingest(self) -> Iterator[PolicyDocument]:
        seen: set[str] = set()
        count = 0
        sources = self._config.sources

        if "federal_register" in sources:
            for doc in FederalRegisterIngester().fetch():
                if doc.id not in seen and count < self._config.max_documents:
                    seen.add(doc.id)
                    count += 1
                    yield doc

        if "cisa" in sources:
            for doc in CISAIngester().fetch():
                if doc.id not in seen and count < self._config.max_documents:
                    seen.add(doc.id)
                    count += 1
                    yield doc
