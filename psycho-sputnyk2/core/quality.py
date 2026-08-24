"""Response quality: missing answers, completion, reverse consistency, acquiescence."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .catalog import reverse_map, thresholds as load_thresholds


def invert(score: int) -> int:
    return 7 - score


def missing_answers(
    responses: Dict[str, List[Optional[int]]],
    expected_len: int,
) -> Dict[str, List[int]]:
    """Return 0-based indices of missing/invalid items per schema."""
    out: Dict[str, List[int]] = {}
    for schema, scores in responses.items():
        miss: List[int] = []
        padded = list(scores) + [None] * max(0, expected_len - len(scores))
        for i in range(expected_len):
            r = padded[i] if i < len(padded) else None
            if r is None or not isinstance(r, (int, float)) or not (1 <= r <= 6):
                miss.append(i)
        if miss:
            out[schema] = miss
    return out


def compute_quality(
    responses: Dict[str, List[Optional[int]]],
    mode: str = "full",
) -> Dict[str, Any]:
    th = load_thresholds()
    expected_len = 12 if mode == "full" else 2
    rev_map = reverse_map() if mode == "full" else {}

    total_items = 0
    answered = 0
    variances: List[float] = []
    reverse_flags: List[str] = []
    missing = missing_answers(responses, expected_len)

    for schema, scores in responses.items():
        if not scores:
            continue
        non_null = [int(s) for s in scores if s is not None and 1 <= s <= 6]
        total_items += max(len(scores), expected_len)
        answered += len(non_null)

        if len(non_null) >= 2:
            m = sum(non_null) / len(non_null)
            var = sum((x - m) ** 2 for x in non_null) / len(non_null)
            variances.append(var)

        if mode == "full" and schema in rev_map:
            idxs = rev_map[schema]
            if idxs and idxs[0] < len(scores) and scores[idxs[0]] is not None:
                rev_val = invert(int(scores[idxs[0]]))
                others = [
                    int(scores[i])
                    for i in range(len(scores))
                    if i not in idxs and scores[i] is not None and 1 <= scores[i] <= 6
                ]
                if others:
                    others_mean = sum(others) / len(others)
                    if abs(rev_val - others_mean) > th["reverse_flag_delta"]:
                        reverse_flags.append(schema)

    completion = (answered / total_items) if total_items else 0.0
    mean_var = (sum(variances) / len(variances)) if variances else 0.0

    low_confidence = (
        completion < th["completion_ok"]
        or len(reverse_flags) >= int(th["reverse_flag_limit"])
        or (mean_var < th["variance_acquiescence"] and answered > th["acquiescence_min_answered"])
    )

    if completion >= th["completion_high"] and not reverse_flags and mean_var >= th["variance_acquiescence"]:
        quality_label = "висока"
        quality_hint_uk = "Відповіді повні та узгоджені. Інтерпретація має високу впевненість."
    elif low_confidence:
        quality_label = "низька"
        quality_hint_uk = (
            "Низька повнота відповідей або ознаки неузгодженості. "
            "Результати варто трактувати обережно і обговорити з фахівцем."
        )
    else:
        quality_label = "середня"
        quality_hint_uk = "Помірні пропуски або варіативність. Основні тенденції видно, деталі потребують уточнення."

    return {
        "completion_rate": round(completion, 3),
        "mean_within_schema_variance": round(mean_var, 3),
        "reverse_inconsistency_schemas": reverse_flags,
        "missing": missing,
        "missing_count": sum(len(v) for v in missing.values()),
        "low_confidence": low_confidence,
        "answered_items": answered,
        "total_items": total_items,
        "quality_label": quality_label,
        "quality_hint_uk": quality_hint_uk,
        "thresholds": th,
    }
