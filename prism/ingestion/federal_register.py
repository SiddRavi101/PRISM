from __future__ import annotations
import logging
from datetime import datetime
from typing import Iterator

import feedparser
from dateutil import parser as dateutil_parser

from config.settings import FEDERAL_REGISTER_RSS, FEDERAL_REGISTER_API, FEDERAL_REGISTER_PARAMS
from .base import BaseIngester
from .models import (
    DocumentType, ExtractionMetadata, PolicyDocument, PolicySource
)

logger = logging.getLogger(__name__)

_DOC_TYPE_MAP = {
    "RULE": DocumentType.RULE,
    "PRORULE": DocumentType.PROPOSED_RULE,
    "NOTICE": DocumentType.NOTICE,
}


class FederalRegisterIngester(BaseIngester):
    """Ingests documents from the Federal Register via RSS and REST API."""

    def fetch(self) -> Iterator[PolicyDocument]:
        yield from self._fetch_api()
        yield from self._fetch_rss()

    # ------------------------------------------------------------------
    # API path — richer structured data, higher confidence
    # ------------------------------------------------------------------

    def _fetch_api(self) -> Iterator[PolicyDocument]:
        logger.info("Fetching Federal Register API documents")
        try:
            resp = self._get(FEDERAL_REGISTER_API, params=FEDERAL_REGISTER_PARAMS)
            data = resp.json()
        except Exception as exc:
            logger.warning("Federal Register API unavailable: %s", exc)
            return

        for item in data.get("results", []):
            doc = self._parse_api_item(item)
            if doc:
                yield doc

    def _parse_api_item(self, item: dict) -> PolicyDocument | None:
        doc_id = item.get("document_number", "")
        if not doc_id:
            return None

        title = item.get("title", "")
        abstract = item.get("abstract") or ""
        url = item.get("html_url", "")
        agencies = [a.get("name", "") for a in item.get("agencies", [])]

        pub_date, date_confidence = self._parse_date(item.get("publication_date"))

        # Abstract may be absent — score lower
        abstract_confidence = 0.9 if abstract else 0.4
        if not abstract:
            abstract = self._fetch_abstract_from_url(url)
            abstract_confidence = 0.6 if abstract else 0.3

        doc_type = _DOC_TYPE_MAP.get(item.get("type", ""), DocumentType.UNKNOWN)

        return PolicyDocument(
            id=f"FR-{doc_id}",
            source=PolicySource.FEDERAL_REGISTER,
            doc_type=doc_type,
            title=title,
            abstract=abstract,
            full_text=abstract,  # Full XML fetch is expensive; abstract covers key intent
            url=url,
            publication_date=pub_date,
            agencies=agencies,
            title_meta=ExtractionMetadata(0.98, "api_field", raw_value=title),
            abstract_meta=ExtractionMetadata(abstract_confidence, "api_field", raw_value=abstract),
            full_text_meta=ExtractionMetadata(abstract_confidence * 0.9, "api_field"),
            raw_payload=item,
        )

    def _fetch_abstract_from_url(self, url: str) -> str:
        """Best-effort HTML scrape of abstract when API field is missing."""
        if not url:
            return ""
        try:
            from bs4 import BeautifulSoup
            resp = self._safe_get(url)
            if not resp:
                return ""
            soup = BeautifulSoup(resp.text, "lxml")
            # FR HTML pages use a specific div structure
            abstract_div = soup.find("div", {"id": "abstract"})
            if abstract_div:
                return abstract_div.get_text(separator=" ", strip=True)[:2000]
            # Fallback: first <p> in main content
            main = soup.find("div", class_="main-content")
            if main:
                first_p = main.find("p")
                if first_p:
                    return first_p.get_text(strip=True)[:2000]
        except Exception as exc:
            logger.debug("HTML abstract scrape failed for %s: %s", url, exc)
        return ""

    # ------------------------------------------------------------------
    # RSS path — lower confidence, good for freshness monitoring
    # ------------------------------------------------------------------

    def _fetch_rss(self) -> Iterator[PolicyDocument]:
        logger.info("Fetching Federal Register RSS feed")
        try:
            feed = feedparser.parse(FEDERAL_REGISTER_RSS)
        except Exception as exc:
            logger.warning("Federal Register RSS parse error: %s", exc)
            return

        seen: set[str] = set()
        for entry in feed.entries:
            doc = self._parse_rss_entry(entry)
            if doc and doc.id not in seen:
                seen.add(doc.id)
                yield doc

    def _parse_rss_entry(self, entry) -> PolicyDocument | None:
        link = getattr(entry, "link", "")
        # Extract document number from URL path
        parts = link.rstrip("/").split("/")
        doc_id = parts[-1] if parts else ""

        title = getattr(entry, "title", "")
        summary = getattr(entry, "summary", "")
        pub_date, _ = self._parse_date(getattr(entry, "published", None))

        if not title:
            return None

        return PolicyDocument(
            id=f"FR-RSS-{doc_id}" if doc_id else f"FR-RSS-{hash(link)}",
            source=PolicySource.FEDERAL_REGISTER,
            doc_type=DocumentType.UNKNOWN,
            title=title,
            abstract=summary,
            full_text=summary,
            url=link,
            publication_date=pub_date,
            agencies=[],
            title_meta=ExtractionMetadata(0.85, "rss_field", raw_value=title),
            abstract_meta=ExtractionMetadata(0.6, "rss_field", raw_value=summary),
            full_text_meta=ExtractionMetadata(0.5, "rss_field"),
            raw_payload=dict(entry),
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _parse_date(self, raw: str | None) -> tuple[datetime | None, float]:
        if not raw:
            return None, 0.3
        try:
            return dateutil_parser.parse(raw), 0.95
        except Exception:
            return None, 0.3
