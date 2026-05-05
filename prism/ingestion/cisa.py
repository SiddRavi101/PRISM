from __future__ import annotations
import logging
import re
from datetime import datetime
from typing import Iterator

import feedparser
from bs4 import BeautifulSoup
from dateutil import parser as dateutil_parser

from config.settings import CISA_ADVISORIES_RSS, CISA_NEWS_RSS
from .base import BaseIngester
from .models import (
    DocumentType, ExtractionMetadata, PolicyDocument, PolicySource
)

logger = logging.getLogger(__name__)

# CISA advisory IDs look like "AA24-317A" or "ICSA-24-123-01"
_ADVISORY_ID_RE = re.compile(r"(AA\d{2}-\d+[A-Z]?|ICSA-\d{2}-\d+-\d+)", re.IGNORECASE)


class CISAIngester(BaseIngester):
    """Ingests CISA cybersecurity advisories and news via RSS."""

    def fetch(self) -> Iterator[PolicyDocument]:
        yield from self._fetch_advisories()
        yield from self._fetch_news()

    # ------------------------------------------------------------------
    # Advisories RSS
    # ------------------------------------------------------------------

    def _fetch_advisories(self) -> Iterator[PolicyDocument]:
        logger.info("Fetching CISA advisories RSS")
        try:
            feed = feedparser.parse(CISA_ADVISORIES_RSS)
        except Exception as exc:
            logger.warning("CISA advisories RSS error: %s", exc)
            return

        for entry in feed.entries:
            doc = self._parse_advisory_entry(entry)
            if doc:
                yield doc

    def _parse_advisory_entry(self, entry) -> PolicyDocument | None:
        title = getattr(entry, "title", "")
        link = getattr(entry, "link", "")
        summary = getattr(entry, "summary", "")
        published_raw = getattr(entry, "published", None)

        if not title or not link:
            return None

        # Try to extract an advisory ID from title or link
        advisory_id = self._extract_advisory_id(title) or self._extract_advisory_id(link)
        doc_id = advisory_id or f"CISA-{abs(hash(link))}"

        pub_date, date_conf = self._parse_date(published_raw)

        # Attempt a richer scrape of the advisory page
        full_text, full_text_conf = self._scrape_advisory_page(link)

        return PolicyDocument(
            id=doc_id,
            source=PolicySource.CISA,
            doc_type=DocumentType.ADVISORY,
            title=title,
            abstract=summary or full_text[:500],
            full_text=full_text or summary,
            url=link,
            publication_date=pub_date,
            agencies=["CISA"],
            title_meta=ExtractionMetadata(0.9, "rss_field", raw_value=title),
            abstract_meta=ExtractionMetadata(
                0.75 if summary else 0.5, "rss_field", raw_value=summary
            ),
            full_text_meta=ExtractionMetadata(full_text_conf, "html_scrape"),
            raw_payload=dict(entry),
        )

    # ------------------------------------------------------------------
    # News RSS
    # ------------------------------------------------------------------

    def _fetch_news(self) -> Iterator[PolicyDocument]:
        logger.info("Fetching CISA news RSS")
        try:
            feed = feedparser.parse(CISA_NEWS_RSS)
        except Exception as exc:
            logger.warning("CISA news RSS error: %s", exc)
            return

        for entry in feed.entries:
            doc = self._parse_news_entry(entry)
            if doc:
                yield doc

    def _parse_news_entry(self, entry) -> PolicyDocument | None:
        title = getattr(entry, "title", "")
        link = getattr(entry, "link", "")
        summary = getattr(entry, "summary", "")
        published_raw = getattr(entry, "published", None)

        if not title or not link:
            return None

        # Skip non-cybersecurity news items
        if not self._is_security_relevant(title, summary):
            return None

        pub_date, _ = self._parse_date(published_raw)

        return PolicyDocument(
            id=f"CISA-NEWS-{abs(hash(link))}",
            source=PolicySource.CISA,
            doc_type=DocumentType.GUIDANCE,
            title=title,
            abstract=summary,
            full_text=summary,
            url=link,
            publication_date=pub_date,
            agencies=["CISA"],
            title_meta=ExtractionMetadata(0.85, "rss_field", raw_value=title),
            abstract_meta=ExtractionMetadata(0.7, "rss_field", raw_value=summary),
            full_text_meta=ExtractionMetadata(0.6, "rss_field"),
            raw_payload=dict(entry),
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _scrape_advisory_page(self, url: str) -> tuple[str, float]:
        """Return (text, confidence) from CISA advisory HTML page."""
        resp = self._safe_get(url)
        if not resp:
            return "", 0.3

        try:
            soup = BeautifulSoup(resp.text, "lxml")

            # CISA advisory pages use article or main content divs
            content = (
                soup.find("article")
                or soup.find("div", class_="views-element-container")
                or soup.find("main")
            )
            if content:
                text = content.get_text(separator="\n", strip=True)[:8000]
                return text, 0.8 if len(text) > 200 else 0.5

            # Generic fallback
            body = soup.find("body")
            if body:
                return body.get_text(separator="\n", strip=True)[:4000], 0.55
        except Exception as exc:
            logger.debug("CISA page scrape failed for %s: %s", url, exc)

        return "", 0.3

    def _extract_advisory_id(self, text: str) -> str | None:
        m = _ADVISORY_ID_RE.search(text)
        return m.group(0).upper() if m else None

    def _is_security_relevant(self, title: str, summary: str) -> bool:
        combined = (title + " " + summary).lower()
        keywords = [
            "cybersecurity", "cyber", "vulnerability", "patch", "exploit",
            "ransomware", "malware", "zero-day", "incident", "attack",
            "critical infrastructure", "advisory", "alert",
        ]
        return any(kw in combined for kw in keywords)

    def _parse_date(self, raw: str | None) -> tuple[datetime | None, float]:
        if not raw:
            return None, 0.3
        try:
            return dateutil_parser.parse(raw), 0.95
        except Exception:
            return None, 0.3
