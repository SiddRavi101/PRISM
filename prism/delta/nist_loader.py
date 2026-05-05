from __future__ import annotations
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class NISTCatalog:
    """Loads and indexes the NIST 800-53 Rev 5 control catalog."""

    def __init__(self, path: Path) -> None:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        self._families: dict[str, dict[str, Any]] = data["catalog"]["families"]
        self._flat: dict[str, dict[str, Any]] = {}  # control_id → enriched record

        for family_id, family in self._families.items():
            family_name = family["name"]
            for ctrl_id, ctrl in family["controls"].items():
                self._flat[ctrl_id] = {
                    "family": family_id,
                    "family_name": family_name,
                    **ctrl,
                }

        logger.info("Loaded %d NIST 800-53 Rev 5 controls", len(self._flat))

    def get_control(self, ctrl_id: str) -> dict | None:
        return self._flat.get(ctrl_id)

    def all_controls(self) -> dict[str, dict]:
        return dict(self._flat)

    def families(self) -> dict[str, dict]:
        return dict(self._families)

    def controls_for_impact(self, level: str) -> list[str]:
        """Return control IDs that are in the baseline for the given impact level."""
        level = level.lower()
        return [
            cid for cid, ctrl in self._flat.items()
            if ctrl.get("impact_baseline", {}).get(level, False)
        ]
