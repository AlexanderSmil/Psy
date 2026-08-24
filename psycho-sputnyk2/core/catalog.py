"""Load author questionnaire catalog (not licensed YSQ-S3)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

_PATH = Path(__file__).with_name("catalog.json")
_CACHE: Dict[str, Any] | None = None


def load_catalog() -> Dict[str, Any]:
    global _CACHE
    if _CACHE is None:
        _CACHE = json.loads(_PATH.read_text(encoding="utf-8"))
    return _CACHE


def schema_keys() -> List[str]:
    return [s["key"] for s in load_catalog()["schemas"]]


def reverse_map() -> Dict[str, List[int]]:
    return {s["key"]: list(s["reverse_indices"]) for s in load_catalog()["schemas"]}


def domain_map() -> Dict[str, List[str]]:
    return {d["key"]: list(d["schemas"]) for d in load_catalog()["domains"]}


def schema_uk_names() -> Dict[str, str]:
    return {s["key"]: s["name_uk"] for s in load_catalog()["schemas"]}


def mode_keys() -> List[str]:
    return [m["key"] for m in load_catalog()["modes"]]


def mode_uk_names() -> Dict[str, str]:
    return {m["key"]: m["name_uk"] for m in load_catalog()["modes"]}


def thresholds() -> Dict[str, float]:
    return dict(load_catalog()["thresholds"])
