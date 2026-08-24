"""Crisis contact configuration — single source of truth.

Numbers are configured, not hardcoded into message strings, because their
real-world availability changes independently of the codebase (e.g. a
crisis line pausing chat/short-number intake temporarily). Toggling a
contact off here removes it from every surface (state machine text,
Telegram keyboard) without touching crisis-detection logic itself.

Environment overrides (all optional):
  APP_LOCALE               default locale key, e.g. "UA"
  CRISIS_7333_ENABLED       "true"/"false" — Lifeline Ukraine short number
  CRISIS_EMERGENCY_ENABLED  "true"/"false" — general emergency number (112)
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _env_flag(name: str, default: bool = True) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class CrisisContacts:
    locale: str
    emergency_number: str
    emergency_enabled: bool
    crisis_number: str | None
    crisis_label_uk: str
    crisis_enabled: bool
    status_url: str | None


_REGISTRY: dict[str, CrisisContacts] = {
    "UA": CrisisContacts(
        locale="UA",
        emergency_number="112",
        emergency_enabled=True,
        crisis_number="7333",
        crisis_label_uk="Lifeline Ukraine",
        crisis_enabled=True,
        status_url="https://lifelineukraine.com/get-help",
    ),
}


def contacts_for(locale: str | None = None) -> CrisisContacts:
    """Resolve contacts for a locale, applying env-var availability toggles.

    Falls back to UA if the locale is unknown — this tool currently only
    ships Ukrainian-language crisis text, so an unrecognized locale still
    needs *some* concrete numbers rather than none.
    """
    key = (locale or os.environ.get("APP_LOCALE", "UA")).upper()
    base = _REGISTRY.get(key, _REGISTRY["UA"])

    return CrisisContacts(
        locale=base.locale,
        emergency_number=base.emergency_number,
        emergency_enabled=base.emergency_enabled and _env_flag("CRISIS_EMERGENCY_ENABLED", True),
        crisis_number=base.crisis_number,
        crisis_label_uk=base.crisis_label_uk,
        crisis_enabled=base.crisis_enabled and _env_flag("CRISIS_7333_ENABLED", True),
        status_url=base.status_url,
    )


def crisis_text_uk(locale: str | None = None) -> str:
    """Build the crisis-response body text from currently enabled contacts.

    If a contact is toggled off (e.g. 7333 intake paused), it is dropped
    from the message entirely rather than shown with a caveat — a disabled
    number in a crisis message is worse than no number, since it wastes
    time someone may not have.
    """
    c = contacts_for(locale)

    lines = [
        "Дякую, що сказали про це. Зараз важливіше ваша безпека, ніж опитувальник.",
        "Зверніться по допомогу зараз:",
    ]

    if c.crisis_enabled and c.crisis_number:
        lines.append(f"— {c.crisis_label_uk}: {c.crisis_number} (з будь-якого оператора)")
    if c.emergency_enabled and c.emergency_number:
        lines.append(f"— Екстрена служба: {c.emergency_number}, якщo є загроза життю")

    if not c.crisis_enabled and c.status_url:
        lines.append(f"Якщо {c.crisis_label_uk} тимчасово недоступний, перевірте: {c.status_url}")

    lines.append("Якщо можете — будьте поруч із людиною, якій довіряєте.")
    return "\n".join(lines)


def crisis_contact_list(locale: str | None = None) -> list[str]:
    """Machine-readable contact list for UI (e.g. Telegram crisis card)."""
    c = contacts_for(locale)
    out = []
    if c.crisis_enabled and c.crisis_number:
        out.append(c.crisis_number)
    if c.emergency_enabled and c.emergency_number:
        out.append(c.emergency_number)
    return out
