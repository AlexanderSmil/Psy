"""Map Telegram updates → FSM Event. No orchestration."""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

from core.state_machine import Event


def parse_update(update: Dict[str, Any]) -> Tuple[Optional[str], Event]:
    """Return (chat_id, Event)."""
    msg = update.get("message") or update.get("edited_message") or {}
    cb = update.get("callback_query")
    if cb:
        chat_id = str(cb.get("message", {}).get("chat", {}).get("id", ""))
        data = str(cb.get("data") or "")
        return chat_id, _from_callback(data)
    chat_id = str(msg.get("chat", {}).get("id", ""))
    text = (msg.get("text") or "").strip()
    if not chat_id:
        return None, Event("text", text)
    return chat_id, _from_text(text)


def _from_callback(data: str) -> Event:
    if data.startswith("mode:"):
        return Event("select_mode", data.split(":", 1)[1])
    if data.startswith("consent:"):
        return Event("consent", data.split(":", 1)[1])
    if data.startswith("score:"):
        return Event("answer", int(data.split(":", 1)[1]))
    if data == "skip":
        return Event("skip")
    if data == "stop":
        return Event("stop")
    if data.startswith("safety:"):
        # safety:mood:harm  e.g. safety:7:no
        parts = data.split(":")
        mood = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 5
        harm = parts[2] if len(parts) > 2 else "no"
        return Event("safety", {"mood": mood, "harm": harm})
    if data.startswith("diff:"):
        return Event("answer", data.split(":", 1)[1])
    if data == "next":
        return Event("answer", "next")
    if data == "start":
        return Event("start")
    return Event("text", data)


def _from_text(text: str) -> Event:
    low = text.lower()
    if low in ("/start", "старт", "почати"):
        return Event("start")
    if low in ("/stop", "стоп", "зупинись", "закінчити"):
        return Event("stop")
    if low in ("пропустити", "skip"):
        return Event("skip")
    if text.isdigit():
        n = int(text)
        if 1 <= n <= 6:
            return Event("answer", n)
        if 0 <= n <= 10:
            return Event("safety", {"mood": n, "harm": "no"})
    if low in ("так", "yes", "y"):
        return Event("consent", "yes")
    if low in ("ні", "no", "n"):
        return Event("consent", "no")
    return Event("text", text)
