"""Deterministic EMS scoring. LLM must never compute these numbers."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from .catalog import domain_map, reverse_map, schema_uk_names, thresholds
from .quality import compute_quality, invert


def score_schema(
    responses: List[Optional[int]],
    reverse_indices: Optional[List[int]] = None,
) -> float:
    if reverse_indices is None:
        reverse_indices = []
    valid: List[int] = []
    for i, r in enumerate(responses):
        if r is None:
            continue
        if not isinstance(r, (int, float)) or not (1 <= r <= 6):
            raise ValueError(f"Score out of range or invalid type: {r}")
        val = invert(int(r)) if i in reverse_indices else int(r)
        valid.append(val)
    if not valid:
        return 0.0
    return sum(valid) / len(valid)


def interpret(mean_score: float) -> str:
    th = thresholds()
    if mean_score >= th["schema_high"]:
        return "виражено активована"
    if mean_score >= th["schema_moderate"]:
        return "помірно активована"
    return "низька активація"


def score_full_profile(
    responses: Dict[str, List[Optional[int]]],
    mode: str = "full",
) -> Dict[str, Any]:
    rev = reverse_map() if mode == "full" else {}
    names = schema_uk_names()
    th = thresholds()

    schema_means: Dict[str, float] = {}
    schema_interp: Dict[str, str] = {}
    activated: List[Tuple[str, float]] = []

    for schema, scores in responses.items():
        m = score_schema(scores, rev.get(schema, []))
        schema_means[schema] = round(m, 2)
        schema_interp[schema] = interpret(m)
        if m >= th["schema_moderate"]:
            activated.append((schema, m))

    domain_sig: Dict[str, bool] = {}
    for dom, schemas in domain_map().items():
        count = sum(1 for s in schemas if schema_means.get(s, 0) >= th["schema_moderate"])
        domain_sig[dom] = count >= 2

    top = sorted(schema_means.items(), key=lambda x: x[1], reverse=True)[:5]
    quality = compute_quality(responses, mode)

    note = (
        "Психоедукаційний скринінг. Не клінічний діагноз. "
        "Верифікація — сертифікований схема-терапевт (ISST)."
    )
    if quality["low_confidence"]:
        note += " [низька впевненість через якість відповідей]"

    return {
        "mode": mode,
        "schema_means": schema_means,
        "schema_interpretation": schema_interp,
        "domain_significance": domain_sig,
        "top_schemas": [
            {"key": k, "mean": m, "name_uk": names.get(k, k)} for k, m in top
        ],
        "activated_count": len(activated),
        "quality": quality,
        "note": note,
    }
