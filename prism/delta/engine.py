from __future__ import annotations
import logging
import re
from typing import Iterator

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from prism.ingestion.models import PolicyDocument
from .models import ControlMapping, DeltaType, PolicyDelta
from .nist_loader import NISTCatalog

logger = logging.getLogger(__name__)

# Controls with these IDs in the document text are near-certain explicit references
_CONTROL_ID_RE = re.compile(
    r"\b(AC|AT|AU|CA|CM|CP|IA|IR|MA|MP|PE|PL|PS|PT|RA|SA|SC|SI|SR)"
    r"[-–]\d{1,3}(?:\(\d+\))?\b"
)

# Impact level keywords that boost confidence in applicability
_IMPACT_MODIFIERS = {
    "critical": 0.15,
    "high": 0.10,
    "severe": 0.10,
    "emergency": 0.12,
    "mandatory": 0.10,
    "required": 0.08,
    "shall": 0.08,
}


class ControlDeltaEngine:
    """
    Maps policy documents to NIST 800-53 controls using three methods:
    1. Explicit control ID extraction (highest confidence)
    2. TF-IDF semantic similarity against control descriptions
    3. Keyword matching against control keyword lists
    """

    # Minimum similarity score to include a TF-IDF match
    TFIDF_THRESHOLD = 0.12
    # Minimum keyword hits for a keyword match
    KEYWORD_MIN_HITS = 1

    def __init__(self, catalog: NISTCatalog) -> None:
        self._catalog = catalog
        self._vectorizer, self._ctrl_matrix, self._ctrl_ids = self._build_tfidf_index()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def analyze(self, document: PolicyDocument) -> PolicyDelta:
        """Produce a PolicyDelta for a single document."""
        text = document.searchable_text()
        mappings: dict[str, ControlMapping] = {}

        # Pass 1: explicit control ID references (confidence ~0.95)
        for ctrl_id in self._extract_explicit_ids(text):
            ctrl = self._catalog.get_control(ctrl_id)
            if ctrl:
                mappings[ctrl_id] = ControlMapping(
                    control_id=ctrl_id,
                    control_title=ctrl["title"],
                    family=ctrl["family"],
                    family_name=ctrl["family_name"],
                    delta_type=DeltaType.REFERENCES_CONTROL,
                    confidence=0.95,
                    matched_keywords=[ctrl_id],
                    matched_snippets=self._extract_snippet(text, ctrl_id),
                )

        # Pass 2: TF-IDF semantic similarity
        for ctrl_id, score, snippets in self._tfidf_matches(text):
            if ctrl_id not in mappings:
                ctrl = self._catalog.get_control(ctrl_id)
                if ctrl:
                    confidence = self._adjust_confidence(score, text)
                    mappings[ctrl_id] = ControlMapping(
                        control_id=ctrl_id,
                        control_title=ctrl["title"],
                        family=ctrl["family"],
                        family_name=ctrl["family_name"],
                        delta_type=DeltaType.POTENTIALLY_IMPACTS,
                        confidence=confidence,
                        matched_snippets=snippets,
                    )

        # Pass 3: keyword matching (fills gaps, can upgrade existing entries)
        for ctrl_id, kws, snippets in self._keyword_matches(text):
            ctrl = self._catalog.get_control(ctrl_id)
            if not ctrl:
                continue
            kw_confidence = min(0.5 + len(kws) * 0.08, 0.85)
            if ctrl_id not in mappings:
                mappings[ctrl_id] = ControlMapping(
                    control_id=ctrl_id,
                    control_title=ctrl["title"],
                    family=ctrl["family"],
                    family_name=ctrl["family_name"],
                    delta_type=DeltaType.POTENTIALLY_IMPACTS,
                    confidence=kw_confidence,
                    matched_keywords=kws,
                    matched_snippets=snippets,
                )
            else:
                # Combine keyword evidence with existing entry
                existing = mappings[ctrl_id]
                existing.matched_keywords = list(set(existing.matched_keywords + kws))
                existing.confidence = min(existing.confidence + 0.05 * len(kws), 0.99)
                existing.matched_snippets = (existing.matched_snippets + snippets)[:3]
                existing.needs_review = existing.confidence < 0.65

        sorted_mappings = sorted(mappings.values(), key=lambda m: -m.confidence)

        overall = (
            float(np.mean([m.confidence for m in sorted_mappings]))
            if sorted_mappings else 0.0
        )
        # Dampen by the document's own extraction confidence
        overall = round(overall * document.overall_confidence, 3)

        return PolicyDelta(
            document=document,
            mappings=sorted_mappings,
            overall_confidence=overall,
            needs_review=overall < 0.65 or document.needs_review,
        )

    def analyze_batch(self, documents: list[PolicyDocument]) -> Iterator[PolicyDelta]:
        for doc in documents:
            logger.info("Analyzing '%s' (%s)", doc.title[:60], doc.id)
            yield self.analyze(doc)

    # ------------------------------------------------------------------
    # Internal methods
    # ------------------------------------------------------------------

    def _extract_explicit_ids(self, text: str) -> list[str]:
        raw = _CONTROL_ID_RE.findall(text.upper())
        # Reconstruct full IDs — regex returns the family prefix only
        ids = []
        for m in _CONTROL_ID_RE.finditer(text.upper()):
            ids.append(m.group(0).replace("–", "-"))
        return list(set(ids))

    def _tfidf_matches(self, text: str) -> list[tuple[str, float, list[str]]]:
        try:
            vec = self._vectorizer.transform([text])
            scores = cosine_similarity(vec, self._ctrl_matrix)[0]
        except Exception as exc:
            logger.warning("TF-IDF scoring failed: %s", exc)
            return []

        results = []
        for idx, score in enumerate(scores):
            if score >= self.TFIDF_THRESHOLD:
                ctrl_id = self._ctrl_ids[idx]
                snippets = self._extract_snippet(text, self._catalog.get_control(ctrl_id)["title"])
                results.append((ctrl_id, float(score), snippets))

        results.sort(key=lambda x: -x[1])
        return results[:20]  # cap at top-20

    def _keyword_matches(self, text: str) -> list[tuple[str, list[str], list[str]]]:
        results = []
        for ctrl_id, ctrl in self._catalog.all_controls().items():
            keywords: list[str] = ctrl.get("keywords", [])
            hit_kws = [kw for kw in keywords if kw.lower() in text]
            if len(hit_kws) >= self.KEYWORD_MIN_HITS:
                snippets = []
                for kw in hit_kws[:2]:
                    snippets += self._extract_snippet(text, kw)
                results.append((ctrl_id, hit_kws, snippets[:2]))
        return results

    def _build_tfidf_index(self):
        controls = self._catalog.all_controls()
        ctrl_ids = list(controls.keys())
        # Combine title + description + keywords for each control
        corpus = [
            f"{c['title']} {c['description']} {' '.join(c.get('keywords', []))}"
            for c in controls.values()
        ]
        vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            stop_words="english",
            max_features=5000,
        )
        matrix = vectorizer.fit_transform(corpus)
        return vectorizer, matrix, ctrl_ids

    def _adjust_confidence(self, base_score: float, text: str) -> float:
        """Boost TF-IDF score based on impact modifier keywords."""
        adjusted = base_score
        for word, boost in _IMPACT_MODIFIERS.items():
            if word in text.lower():
                adjusted += boost
        return round(min(adjusted, 0.99), 3)

    def _extract_snippet(self, text: str, term: str, window: int = 100) -> list[str]:
        """Return up to 2 context snippets around `term` in `text`."""
        lower_text = text.lower()
        lower_term = term.lower()
        snippets = []
        start = 0
        for _ in range(2):
            idx = lower_text.find(lower_term, start)
            if idx == -1:
                break
            s = max(0, idx - window)
            e = min(len(text), idx + len(term) + window)
            snippets.append(f"…{text[s:e].strip()}…")
            start = idx + 1
        return snippets
