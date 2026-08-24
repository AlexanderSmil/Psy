"""Thin Telegram Bot API adapter.

Does NOT score, interpret, or skip FSM states.
Flow: parse_update → StateMachine.handle → send Output.

Usage:
    bot = TelegramBot(token=os.environ["TELEGRAM_BOT_TOKEN"])
    bot.process_update(update_dict)
"""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any, Dict, Optional

from core.state_machine import Output, StateMachine
from interfaces.telegram.handlers import parse_update

API = "https://api.telegram.org/bot{token}/{method}"


class TelegramBot:
    def __init__(self, token: Optional[str] = None) -> None:
        self.token = token or os.environ.get("TELEGRAM_BOT_TOKEN", "")
        self.sessions: Dict[str, StateMachine] = {}

    def _machine(self, chat_id: str) -> StateMachine:
        if chat_id not in self.sessions:
            self.sessions[chat_id] = StateMachine()
        return self.sessions[chat_id]

    def process_update(self, update: Dict[str, Any]) -> Output:
        chat_id, event = parse_update(update)
        if not chat_id:
            return Output(state="START", messages=[])
        sm = self._machine(chat_id)
        if event.type == "start":
            sm.__init__()  # fresh session
            self.sessions[chat_id] = sm
        out = sm.handle(event)
        self._deliver(chat_id, out)
        return out

    def _deliver(self, chat_id: str, out: Output) -> None:
        text = "\n\n".join(m for m in out.messages if m)
        kb = self._keyboard(out)
        self._api("sendMessage", {
            "chat_id": chat_id,
            "text": text[:4000] or "…",
            "reply_markup": kb,
        })

    def _keyboard(self, out: Output) -> Dict[str, Any]:
        kind = out.ui.get("kind")
        if kind == "mode_select":
            return {"inline_keyboard": [[
                {"text": "Швидкий", "callback_data": "mode:express"},
                {"text": "Повний", "callback_data": "mode:full"},
            ]]}
        if kind == "consent":
            return {"inline_keyboard": [[
                {"text": "Продовжити", "callback_data": "consent:yes"},
                {"text": "Не зараз", "callback_data": "consent:no"},
            ]]}
        if kind == "likert":
            row = [{"text": str(i), "callback_data": f"score:{i}"} for i in range(1, 7)]
            return {"inline_keyboard": [row, [{"text": "Пропустити", "callback_data": "skip"}]]}
        if kind == "diff_clarify":
            return {"inline_keyboard": [[
                {"text": o, "callback_data": f"diff:{o}"} for o in out.ui.get("options", [])
            ]]}
        if kind == "continue":
            return {"inline_keyboard": [[{"text": "Далі", "callback_data": "next"}]]}
        if kind == "crisis":
            # Contacts come from the FSM Output (core.crisis_contacts), not
            # hardcoded here — a disabled contact simply won't be in the
            # list, so the adapter never has to know about availability
            # toggles itself. No Likert/skip/continue buttons: nothing in
            # this keyboard can route the person back into the screening.
            contacts = out.ui.get("contacts") or []
            buttons = [{"text": f"Подзвонити {number}", "url": f"tel:{number}"} for number in contacts]
            rows = [[b] for b in buttons]
            return {"inline_keyboard": rows}
        return {"inline_keyboard": []}

    def _api(self, method: str, payload: Dict[str, Any]) -> None:
        if not self.token:
            return  # dry-run / tests
        url = API.format(token=self.token, method=method)
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=15)
        except Exception:
            pass
