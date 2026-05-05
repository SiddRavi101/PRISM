from __future__ import annotations
import logging
from abc import ABC, abstractmethod
from typing import Iterator

import requests

from .models import PolicyDocument

logger = logging.getLogger(__name__)


class BaseIngester(ABC):
    """Base class for all policy ingestion sources."""

    TIMEOUT = 15

    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "PRISM/0.1 (Policy Regulatory Intelligence and System Mapping; research)",
            "Accept": "application/json, application/xml, text/html;q=0.9",
        })

    @abstractmethod
    def fetch(self) -> Iterator[PolicyDocument]:
        """Yield normalized PolicyDocument objects from the source."""

    def _get(self, url: str, **kwargs) -> requests.Response:
        try:
            resp = self.session.get(url, timeout=self.TIMEOUT, **kwargs)
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
            logger.error("HTTP error fetching %s: %s", url, exc)
            raise

    def _safe_get(self, url: str, **kwargs) -> requests.Response | None:
        """Like _get but returns None instead of raising on failure."""
        try:
            return self._get(url, **kwargs)
        except requests.RequestException:
            return None
