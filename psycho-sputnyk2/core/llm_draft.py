"""LLM wording layer — the ONLY port through which an LLM may touch this app.

Contract:
  - Input is exclusively `payload["ready_for_llm"]` (see core/payload.py),
    which already contains rounded means, thresholds-applied labels, and
    quality flags computed deterministically by core/scoring.py and
    core/quality.py. Raw per-item answers are never passed in.
  - The LLM is never asked to compute, estimate, or adjust a number. The
    system prompt says so explicitly and the function refuses to run if
    the payload looks like it contains raw answer data instead of the
    aggregated ready_for_llm shape (see _validate_payload).
  - If the session ever reached CRISIS_PROTOCOL, this function refuses to
    draft anything. Crisis handling is deterministic template text from
    core.crisis_contacts, not something an LLM should rephrase.
  - This module has no network calls of its own — it delegates to an
    injected `generate` callable so it can be tested (or swapped to a
    different backend) without touching Ollama.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

SYSTEM_PROMPT = (
    "You are the wording layer of Psycho-Sputnyk, a psychoeducational "
    "schema-therapy screening tool. A deterministic engine has already "
    "computed every number you will see below — scores, thresholds, "
    "quality flags. You must never invent, recompute, adjust, or guess "
    "any numeric value. You do not have access to raw answers and must "
    "not claim to. Never state or imply a clinical diagnosis. Write only "
    "in the language of the summary provided. Keep the tone warm, "
    "non-alarming, and clearly psychoeducational — this is not therapy "
    "and not a medical assessment."
)

_REQUIRED_KEYS = {
    "top_schemas",
    "quality_label",
    "note",
}


class UnsafeLLMInputError(ValueError):
    """Raised when the payload doesn't look like the safe, aggregated shape."""


@dataclass(frozen=True)
class DraftResult:
    text: str
    used_fallback: bool


def _validate_payload(ready_for_llm: Dict[str, Any]) -> None:
    missing = _REQUIRED_KEYS - set(ready_for_llm.keys())
    if missing:
        raise UnsafeLLMInputError(
            f"ready_for_llm payload is missing expected aggregated fields: {sorted(missing)}. "
            "This function only accepts payload['ready_for_llm'] from core.payload.build_report_payload; "
            "raw answers or a hand-built dict are not a safe input."
        )

    # Refuse anything that looks like a raw per-item answer map (int/None
    # values keyed by question id) rather than the aggregated shape.
    for key, value in ready_for_llm.items():
        if isinstance(value, list):
            for item in value:
                if isinstance(item, (int, float)):
                    raise UnsafeLLMInputError(
                        f"Field '{key}' contains bare numeric values, which suggests raw "
                        "per-item answers leaked into the LLM payload. Refusing to draft."
                    )


def _build_prompt(ready_for_llm: Dict[str, Any]) -> str:
    lines = ["Deterministic summary (do not alter any values):"]

    top = ready_for_llm.get("top_schemas") or []
    if top:
        lines.append("Provincial schemas (name: mean score):")
        for item in top:
            name = item.get("name_uk") or item.get("key") or "?"
            mean = item.get("mean")
            lines.append(f"  - {name}: {mean}")

    if ready_for_llm.get("mode_dominant"):
        lines.append(f"Dominant modes: {ready_for_llm['mode_dominant']}")

    lines.append(f"Quality label: {ready_for_llm.get('quality_label')}")
    if ready_for_llm.get("quality_hint_uk"):
        lines.append(f"Quality note: {ready_for_llm['quality_hint_uk']}")

    lines.append(
        "\nWrite a short (120-180 words) psychoeducational summary in Ukrainian "
        "based only on the above. End with one gentle, concrete, low-effort "
        "next step. Do not add facts, numbers, or interpretations not present above."
    )

    return "\n".join(lines)


def _fallback_text(ready_for_llm: Dict[str, Any]) -> str:
    """Deterministic, non-LLM fallback so the report is never empty."""
    top = ready_for_llm.get("top_schemas") or []
    lines = ["Провідні схеми:"]
    for item in top:
        name = item.get("name_uk") or item.get("key") or "?"
        lines.append(f"  • {name}: {item.get('mean')}")
    note = ready_for_llm.get("note")
    if note:
        lines.append(note)
    return "\n".join(lines)


def draft_summary(
    payload: Dict[str, Any],
    *,
    generate: Optional[Callable[[str, str], str]] = None,
) -> DraftResult:
    """Produce wording for a report from a safe, already-scored payload.

    `payload` must be the full dict returned by
    core.payload.build_report_payload (i.e. session.payload), not just the
    ready_for_llm sub-dict, so this function can check the crisis/incomplete
    flags before doing anything else.

    `generate(system, prompt) -> str` is injected so this module has no
    hard dependency on any particular LLM backend; pass e.g.
    adapters.ollama.OllamaClient(...).generate for a real call.
    """
    if payload.get("incomplete") and payload.get("crisis"):
        raise UnsafeLLMInputError(
            "Refusing to draft a summary for a session that ended via crisis protocol."
        )

    ready_for_llm = payload.get("ready_for_llm")
    if not isinstance(ready_for_llm, dict):
        raise UnsafeLLMInputError("payload['ready_for_llm'] is missing or not a dict.")

    _validate_payload(ready_for_llm)

    if generate is None:
        return DraftResult(text=_fallback_text(ready_for_llm), used_fallback=True)

    prompt = _build_prompt(ready_for_llm)

    try:
        text = generate(SYSTEM_PROMPT, prompt)
    except Exception:
        # Never let an LLM/network failure block report delivery — the
        # deterministic fallback is always available.
        return DraftResult(text=_fallback_text(ready_for_llm), used_fallback=True)

    text = (text or "").strip()
    if not text:
        return DraftResult(text=_fallback_text(ready_for_llm), used_fallback=True)

    return DraftResult(text=text, used_fallback=False)
