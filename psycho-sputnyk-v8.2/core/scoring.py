from __future__ import annotations

from collections import defaultdict
from statistics import mean
from typing import Iterable

from .models import Question, Schema


def score_question(value: int, reverse: bool) -> int:
    """Score a 1..6 response, reversing it when the item is marked R."""
    if not 1 <= value <= 6:
        raise ValueError("Response must be between 1 and 6.")
    return 7 - value if reverse else value


def score_schemas(
    questions: Iterable[Question],
    schemas: Iterable[Schema],
    answers: dict[str, int | None],
    *,
    moderate_threshold: float,
    expressed_threshold: float,
) -> dict[str, dict[str, float | int | str]]:
    """Deterministic 1..6 (reverse-adjusted) mean scoring per schema.

    Thresholds are intentionally required, not defaulted here: core.scoring
    must never carry its own opinion about what "moderate" or "expressed"
    means. That value lives in exactly one place, the canonical scoring
    config assembled by KnowledgeRegistry.load(), and is passed in by the
    caller (normally core.engine).
    """
    if expressed_threshold < moderate_threshold:
        raise ValueError("expressed_threshold must be >= moderate_threshold")

    by_schema: dict[str, list[int]] = defaultdict(list)

    for q in questions:
        raw = answers.get(q.id)
        if raw is None:
            continue
        by_schema[q.schema_id].append(score_question(raw, q.reverse))

    result: dict[str, dict[str, float | int | str]] = {}
    for schema in schemas:
        values = by_schema.get(schema.id, [])
        avg = round(mean(values), 3) if values else 0.0
        status = (
            "виражена" if avg >= expressed_threshold
            else "помірна" if avg >= moderate_threshold
            else "нижче порогу"
        )
        result[schema.id] = {
            "mean": avg,
            "answered": len(values),
            "status": status,
        }
    return result


def top_schemas(scores: dict[str, dict[str, float | int | str]], limit: int = 5):
    return sorted(
        scores.items(),
        key=lambda item: float(item[1]["mean"]),
        reverse=True,
    )[:limit]


def domain_summary(
    scores,
    schemas,
    *,
    moderate_threshold: float,
    significant_domain_min_active_schemas: int,
):
    domains = defaultdict(list)
    for schema in schemas:
        domains[schema.domain].append(scores[schema.id])
    out = {}
    for domain, items in domains.items():
        active = sum(float(x["mean"]) >= moderate_threshold for x in items)
        out[domain] = {
            "active_schemas": active,
            "significant": active >= significant_domain_min_active_schemas,
        }
    return out
