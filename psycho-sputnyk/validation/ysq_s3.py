"""Isolated YSQ-S3 validation pipeline.

This module NEVER contains licensed YSQ-S3 item text.
It only accepts already-scored paired means:

    { schema_key: {"ours": float, "ysq": float} }

Use only with official licensed YSQ-S3 administered separately.
"""

from __future__ import annotations

from typing import Dict, List, Tuple


def pearson(xs: List[float], ys: List[float]) -> float:
    n = len(xs)
    if n < 3 or n != len(ys):
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = sum((x - mx) ** 2 for x in xs) ** 0.5
    dy = sum((y - my) ** 2 for y in ys) ** 0.5
    if dx == 0 or dy == 0:
        return 0.0
    return num / (dx * dy)


def cronbach_alpha(item_rows: List[List[float]]) -> float:
    """item_rows: respondents × items."""
    if not item_rows or len(item_rows[0]) < 2:
        return 0.0
    k = len(item_rows[0])
    n = len(item_rows)
    item_vars = []
    for j in range(k):
        col = [row[j] for row in item_rows]
        m = sum(col) / n
        item_vars.append(sum((x - m) ** 2 for x in col) / n)
    totals = [sum(row) for row in item_rows]
    mt = sum(totals) / n
    var_total = sum((t - mt) ** 2 for t in totals) / n
    if var_total == 0:
        return 0.0
    return (k / (k - 1)) * (1 - sum(item_vars) / var_total)


def validate_pairs(pairs: Dict[str, Dict[str, float]]) -> Dict[str, object]:
    """Construct validity vs official YSQ-S3 means (external)."""
    ours = [v["ours"] for v in pairs.values()]
    ysq = [v["ysq"] for v in pairs.values()]
    r = pearson(ours, ysq)
    per_schema = {
        k: {"ours": v["ours"], "ysq": v["ysq"], "delta": round(v["ours"] - v["ysq"], 2)}
        for k, v in pairs.items()
    }
    return {
        "n_schemas": len(pairs),
        "pearson_r": round(r, 3),
        "meets_construct_floor": r >= 0.50,
        "meets_preferred": r >= 0.70,
        "per_schema": per_schema,
        "note": (
            "Авторські пункти ≠ YSQ-S3. Кореляції збираються лише з офіційним "
            "ліцензованим інструментом. Цей модуль не містить пунктів YSQ."
        ),
    }


PROXY_NOTES = {
    "statement": (
        "Авторські пункти створені за мотивами моделі Янга. "
        "Офіційний YSQ-S3 є ліцензованим. Цей пайплайн ізольований і не імпортує пункти YSQ."
    ),
    "recommended_validation_steps": [
        "Паралельне адміністрування з офіційним YSQ-S3",
        "Pearson r ≥ 0.50–0.70 по 18 схемах",
        "Cronbach α ≥ 0.70 по схемах",
        "Test-retest 2–4 тижні",
        "Факторний аналіз 5 доменів",
    ],
}
