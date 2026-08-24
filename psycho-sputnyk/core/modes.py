"""SMI-style mode scoring and text visualization (not licensed SMI)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .catalog import mode_uk_names
from .scoring import score_schema

MODE_REVERSE = {"happy_child", "healthy_adult"}
CHILD = ["vulnerable_child", "angry_child", "impulsive_child"]
PARENT = ["punitive_parent", "demanding_parent"]
COPING = [
    "compliant_surrenderer",
    "detached_protector",
    "avoidant_protector",
    "overcompensator",
]
ORDER = [
    "vulnerable_child",
    "angry_child",
    "impulsive_child",
    "punitive_parent",
    "demanding_parent",
    "compliant_surrenderer",
    "detached_protector",
    "avoidant_protector",
    "overcompensator",
    "happy_child",
    "healthy_adult",
]
HINT_UK = {
    "resource_dominant": "Ресурсний профіль (Здоровий дорослий / Щаслива дитина)",
    "parent_modes_high": "Виражені батьківські режими (Каральний / Вимогливий)",
    "coping_modes_high": "Виражені копінг-режими (захисники / капітулянт / надкомпенсатор)",
    "child_modes_high": "Виражені дитячі режими",
    "balanced_or_low": "Збалансований або низький профіль",
}


def _avg(means: Dict[str, float], keys: List[str]) -> float:
    present = [means[k] for k in keys if k in means]
    return round(sum(present) / len(present), 2) if present else 0.0


def score_modes(
    mode_responses: Dict[str, List[Optional[int]]],
    adaptive: bool = True,
) -> Dict[str, Any]:
    names = mode_uk_names()
    means: Dict[str, float] = {}
    for key, scores in mode_responses.items():
        means[key] = round(score_schema(scores, reverse_indices=[]), 2)

    non_resource = {k: v for k, v in means.items() if k not in MODE_REVERSE}
    dominant = sorted(non_resource.items(), key=lambda x: x[1], reverse=True)[:3]
    resource = {k: means.get(k, 0.0) for k in MODE_REVERSE}

    clusters = {
        "child_activation": _avg(means, CHILD),
        "parent_activation": _avg(means, PARENT),
        "coping_activation": _avg(means, COPING),
        "healthy_adult": means.get("healthy_adult", 0.0),
    }

    adaptive_hint = "balanced_or_low"
    if adaptive:
        if clusters["healthy_adult"] >= 4.0 and clusters["child_activation"] < 3.5:
            adaptive_hint = "resource_dominant"
        elif clusters["parent_activation"] >= 4.0:
            adaptive_hint = "parent_modes_high"
        elif clusters["coping_activation"] >= 4.0:
            adaptive_hint = "coping_modes_high"
        elif clusters["child_activation"] >= 4.0:
            adaptive_hint = "child_modes_high"

    return {
        "mode_means": means,
        "dominant_modes": [
            {"key": k, "mean": m, "name_uk": names.get(k, k)} for k, m in dominant
        ],
        "resource_modes": {
            k: {"mean": v, "name_uk": names.get(k, k)} for k, v in resource.items()
        },
        "clusters": clusters,
        "adaptive_hint": adaptive_hint,
        "note": "Психоедукаційний скринінг режимів (SMI-style). Не клінічний інструмент.",
    }


def _bar(value: float, max_val: float = 6.0, width: int = 12) -> str:
    if max_val <= 0:
        return "░" * width
    filled = max(0, min(width, int(round((value / max_val) * width))))
    return "█" * filled + "░" * (width - filled)


def render_modes_visualization(mode_profile: Dict[str, Any]) -> Dict[str, Any]:
    means = mode_profile.get("mode_means", {})
    clusters = mode_profile.get("clusters", {})
    names = mode_uk_names()
    dominant_keys = {d["key"] for d in mode_profile.get("dominant_modes", [])}
    lines = ["=== Режими (SMI-style) ==="]
    chart_data = []
    for key in ORDER:
        if key not in means:
            continue
        m = means[key]
        name = names.get(key, key)
        marker = "◀" if key in dominant_keys else " "
        lines.append(f"{marker} {name:28s} {_bar(m)} {m:.1f}")
        chart_data.append({"mode": name, "mean": m, "key": key})
    lines.append("")
    lines.append("--- Кластери ---")
    for ck, label in [
        ("child_activation", "Дитячі режими"),
        ("parent_activation", "Батьківські"),
        ("coping_activation", "Копінг"),
        ("healthy_adult", "Здоровий дорослий"),
    ]:
        v = clusters.get(ck, 0.0)
        lines.append(f"  {label:20s} {_bar(v)} {v:.1f}")
    hint = mode_profile.get("adaptive_hint", "")
    hint_uk = HINT_UK.get(hint, hint)
    lines.append("")
    lines.append(f"Адаптивний орієнтир: {hint_uk}")
    return {
        "text": "\n".join(lines),
        "chart_data": chart_data,
        "clusters_bars": {
            k: {"mean": clusters.get(k, 0.0), "bar": _bar(clusters.get(k, 0.0))}
            for k in ("child_activation", "parent_activation", "coping_activation", "healthy_adult")
        },
        "adaptive_hint_uk": hint_uk,
    }
