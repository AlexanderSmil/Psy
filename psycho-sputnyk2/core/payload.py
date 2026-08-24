"""Single SCORING entry for the state machine — no extra wrappers."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .modes import render_modes_visualization, score_modes
from .scoring import score_full_profile


def build_report_payload(
    schema_responses: Dict[str, List[Optional[int]]],
    mode_responses: Optional[Dict[str, List[Optional[int]]]] = None,
    mode: str = "full",
) -> Dict[str, Any]:
    schema_profile = score_full_profile(schema_responses, mode=mode)
    mode_profile = None
    mode_viz = None
    if mode_responses:
        mode_profile = score_modes(mode_responses, adaptive=True)
        mode_viz = render_modes_visualization(mode_profile)

    quality = schema_profile.get("quality") or {}
    return {
        "schema_profile": schema_profile,
        "mode_profile": mode_profile,
        "mode_visualization": mode_viz,
        "quality": quality,
        "ready_for_llm": {
            "top_schemas": schema_profile.get("top_schemas"),
            "domain_significance": schema_profile.get("domain_significance"),
            "activated_count": schema_profile.get("activated_count"),
            "quality_label": quality.get("quality_label"),
            "quality_hint_uk": quality.get("quality_hint_uk"),
            "mode_dominant": (mode_profile or {}).get("dominant_modes"),
            "mode_adaptive_hint_uk": (mode_viz or {}).get("adaptive_hint_uk"),
            "mode_clusters": (mode_profile or {}).get("clusters"),
            "note": schema_profile.get("note"),
        },
    }
