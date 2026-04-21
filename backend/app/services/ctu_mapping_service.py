from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Optional, Tuple

from ..core.config import MAPPINGS_DIR


@lru_cache(maxsize=1)
def load_ctu_mapping() -> dict[str, object]:
    path = MAPPINGS_DIR / "ctu_scenario_mapping.json"
    if not path.exists():
        return {"scenarios": [], "activity_to_behavior": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def _normalize_text(value: str) -> str:
    return value.strip().lower()


def _parse_scenario_id(raw_value: str) -> Optional[int]:
    if not raw_value:
        return None
    match = re.search(r"(\d{1,2})", raw_value)
    if not match:
        return None
    scenario_id = int(match.group(1))
    if 1 <= scenario_id <= 13:
        return scenario_id
    return None


def _find_scenario_entry(scenario_id: int) -> Optional[dict[str, object]]:
    for entry in load_ctu_mapping().get("scenarios", []):
        if int(entry.get("scenario_id", -1)) == scenario_id:
            return entry
    return None


def _find_family_entry(family_value: str) -> Optional[dict[str, object]]:
    family_text = _normalize_text(family_value)
    if not family_text:
        return None
    for entry in load_ctu_mapping().get("scenarios", []):
        family = _normalize_text(str(entry.get("family", "")))
        if family and family in family_text:
            return entry
    return None


def _match_activity_tags(raw_text: str) -> Optional[str]:
    text = _normalize_text(raw_text)
    if not text:
        return None

    mapping = load_ctu_mapping().get("activity_to_behavior", {})
    keyword_aliases = {
        "ddos": "DDoS",
        "dos": "DDoS",
        "port scan": "PS",
        "scan": "PS",
        "spam": "SPAM",
        "click fraud": "CF",
        "cf": "CF",
        "http": "HTTP",
        "irc": "IRC",
        "p2p": "P2P",
        "peer": "P2P",
    }
    for keyword, code in keyword_aliases.items():
        if keyword in text and code in mapping:
            return str(mapping[code])
    return None


def resolve_ctu_behavior(
    scenario_value: str,
    family_value: str,
    attack_text: str,
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    scenario_id = _parse_scenario_id(scenario_value)
    if scenario_id is not None:
        entry = _find_scenario_entry(scenario_id)
        if entry is not None:
            return (
                str(entry.get("primary_behavior", "")) or None,
                str(entry.get("family", "")) or None,
                f"scenario-{scenario_id}",
            )

    family_entry = _find_family_entry(family_value)
    if family_entry is not None:
        return (
            str(family_entry.get("primary_behavior", "")) or None,
            str(family_entry.get("family", "")) or None,
            "family",
        )

    attack_behavior = _match_activity_tags(attack_text)
    if attack_behavior is not None:
        return attack_behavior, None, "activity-tag"

    return None, None, None
