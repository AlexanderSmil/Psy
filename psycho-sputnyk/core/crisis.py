from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone

logger = logging.getLogger("psycho-sputnyk.crisis")

# Conservative safety gate. This is not a clinical risk assessment.
CRISIS_PATTERNS = (
    r"\bне\s+хочу\s+жити\b",
    r"\bхочу\s+померти\b",
    r"\bпокінчити\s+з\s+собою\b",
    r"\bсуїцид\w*\b",
    r"\bсамоушкод\w*\b",
    r"\bпоріз(ати|аю|ав)\s+себе\b",
    r"\bзаподіяти\s+собі\s+шкоду\b",
    r"\bголоси\s+наказують\b",
    r"\bбачу\s+те[, ]\s*чого\s+немає\b",
)


@dataclass(frozen=True)
class CrisisContacts:
    lifeline_7333: bool = True
    emergency_112: bool = True

    @classmethod
    def from_env(cls) -> "CrisisContacts":
        return cls(
            lifeline_7333=_env_bool("CRISIS_7333_ENABLED", True),
            emergency_112=_env_bool("CRISIS_112_ENABLED", True),
        )


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on", "так"}


def detect_crisis(text: str) -> bool:
    normalized = " ".join(text.lower().split())
    return any(re.search(pattern, normalized) for pattern in CRISIS_PATTERNS)


def log_crisis_event(
    *,
    event: str,
    state: str,
    action: str,
    chat_id: int | str | None = None,
    contacts: CrisisContacts | None = None,
) -> None:
    """Log only safety metadata; never log the user's crisis text."""
    contact_state = contacts or CrisisContacts.from_env()
    logger.warning(
        "crisis_event event=%s state=%s action=%s chat_id=%s contacts_7333=%s contacts_112=%s timestamp=%s",
        event,
        state,
        action,
        chat_id if chat_id is not None else "-",
        contact_state.lifeline_7333,
        contact_state.emergency_112,
        datetime.now(timezone.utc).isoformat(),
    )


def crisis_message(contacts: CrisisContacts | None = None) -> str:
    contacts = contacts or CrisisContacts.from_env()
    lines = [
        "⚠️ Я призупинив опитувальник, бо в повідомленні є ознаки можливого гострого ризику.",
        "",
        "Я не буду зараз проводити психологічний аналіз цієї ситуації. Якщо небезпека є безпосередньо зараз, важливо отримати допомогу від людини поруч або екстреної служби.",
        "",
    ]
    if contacts.lifeline_7333:
        lines.append("📞 7333 — кризова підтримка Lifeline Ukraine")
    if contacts.emergency_112:
        lines.append("🚨 112 — екстрена допомога")
    lines += [
        "",
        "Опитувальник не продовжується автоматично. Якщо хочеш, можеш просто написати мені, що зараз відбувається — я залишуся в режимі безпечної розмови.",
    ]
    return "\n".join(lines)
