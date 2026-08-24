"""Deterministic screening FSM.

Contract (stable for tests and adapters):
  Event  -> {type, payload}
  Output -> {state, messages, ui, flags}
  StateMachine.handle(event) is the ONLY orchestration API.
  Adapters (Telegram, web) must not score, skip states, or call LLM for numbers.
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .catalog import load_catalog
from .crisis_contacts import crisis_contact_list, crisis_text_uk
from .payload import build_report_payload

# Structured, PII-free crisis logging. Never logs the triggering message
# text or any answer content — only that a crisis fired, when, in what
# state/mode, and an opaque per-session id (not the chat_id/user_id from
# the adapter, so this logger alone can't re-identify anyone).
crisis_logger = logging.getLogger("psycho_sputnyk.crisis")
if not crisis_logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    crisis_logger.addHandler(_handler)
crisis_logger.setLevel(logging.INFO)
crisis_logger.propagate = False

STATES = (
    "START",
    "MODE_SELECT",
    "CONSENT",
    "INTRO_SAFETY_CHECK",
    "DOMAIN_LOOP",
    "DIFF_CLARIFY",
    "DOMAIN_SUMMARY_SOFT",
    "MODE_SCREENING",
    "SCORING",
    "REPORT_DELIVERY",
    "CLOSING",
    "CRISIS_PROTOCOL",
    "END",
    "END_DECLINED",
    "END_REFERRAL",
)

CRISIS_PATTERNS = [
    r"не хочу жити",
    r"хочу померти",
    r"самогуб",
    r"суїцид",
    r"покінчити з собою",
    r"себе вбити",
    r"самоушкодж",
    r"порізати себе",
]

DISCLAIMER = (
    "Це психоедукаційний скринінг на основі моделі схема-терапії Дж. Янга. "
    "Він НЕ є медичною чи психологічною діагностикою і не замінює консультацію фахівця. "
    "Дані використовуються лише для формування орієнтовного профілю в межах цієї сесії."
)

# NOTE: crisis text is no longer a fixed string — it's built per-call from
# core.crisis_contacts so a disabled contact (e.g. 7333 paused) disappears
# from the message instead of being shown as a dead number. See
# _enter_crisis() below. Kept as a function, not a module constant, because
# availability can change between requests via env vars.
def _crisis_text() -> str:
    return crisis_text_uk()


@dataclass
class Event:
    type: str  # start | select_mode | consent | safety | answer | skip | stop | text
    payload: Any = None


@dataclass
class Output:
    state: str
    messages: List[str]
    ui: Dict[str, Any] = field(default_factory=dict)
    flags: Dict[str, Any] = field(default_factory=dict)


class StateMachine:
    def __init__(self) -> None:
        cat = load_catalog()
        self.catalog = cat
        # Opaque per-session id for crisis logging only — deliberately NOT
        # the adapter's chat_id/user_id, so a leaked log line alone can't
        # be tied back to a person. Adapters may correlate it with their
        # own chat_id in their own (access-controlled) logs if needed.
        self.session_log_id = uuid.uuid4().hex[:12]
        self.state = "START"
        self.mode = "full"  # full | express
        self.consent = False
        self.safety_ok = False
        self.schema_index = 0
        self.item_index = 0
        self.mode_index = 0
        self.responses: Dict[str, List[Optional[int]]] = {}
        self.mode_responses: Dict[str, List[Optional[int]]] = {}
        self.diff_notes: Dict[str, str] = {}
        self.clarify_used = 0
        self.crisis = False
        self.incomplete = False
        self.payload: Optional[Dict[str, Any]] = None
        self._pending_diff_domain: Optional[str] = None
        for s in cat["schemas"]:
            n = 12 if True else 3
            self.responses[s["key"]] = [None] * n

    def snapshot(self) -> Dict[str, Any]:
        return {
            "state": self.state,
            "mode": self.mode,
            "consent": self.consent,
            "safety_ok": self.safety_ok,
            "schema_index": self.schema_index,
            "item_index": self.item_index,
            "mode_index": self.mode_index,
            "responses": self.responses,
            "mode_responses": self.mode_responses,
            "diff_notes": self.diff_notes,
            "clarify_used": self.clarify_used,
            "crisis": self.crisis,
            "incomplete": self.incomplete,
        }

    def restore(self, snap: Dict[str, Any]) -> None:
        self.__dict__.update({k: snap[k] for k in snap if hasattr(self, k)})

    def _schemas(self) -> List[Dict[str, Any]]:
        return list(self.catalog["schemas"])

    def _item_count(self, schema: Dict[str, Any]) -> int:
        if self.mode == "express":
            return len(schema.get("express_indices", [0, 1]))
        return len(schema["items"])

    def _current_item_text(self) -> str:
        schema = self._schemas()[self.schema_index]
        if self.mode == "express":
            idx = schema["express_indices"][self.item_index]
        else:
            idx = self.item_index
        return schema["items"][idx]

    def _progress(self) -> Dict[str, int]:
        schemas = self._schemas()
        total = sum(self._item_count(s) for s in schemas) + len(self.catalog["modes"])
        done = 0
        for i, s in enumerate(schemas):
            n = self._item_count(s)
            if i < self.schema_index:
                done += n
            elif i == self.schema_index and self.state in ("DOMAIN_LOOP", "DIFF_CLARIFY", "DOMAIN_SUMMARY_SOFT"):
                done += self.item_index
        if self.state in ("MODE_SCREENING", "SCORING", "REPORT_DELIVERY", "CLOSING"):
            done = sum(self._item_count(s) for s in schemas) + self.mode_index
        return {"done": done, "total": total}

    def _crisis_in(self, text: str) -> bool:
        t = (text or "").lower()
        return any(re.search(p, t) for p in CRISIS_PATTERNS)

    def _enter_crisis(self) -> Output:
        prior_state = self.state
        self.state = "CRISIS_PROTOCOL"
        self.crisis = True

        crisis_logger.info(
            "%s",
            {
                "event": "crisis_triggered",
                "ts": time.time(),
                "session_log_id": self.session_log_id,
                "prior_state": prior_state,
                "mode": self.mode,
                # deliberately excluded: message text, answers, any content
            },
        )

        return Output(
            state=self.state,
            messages=[_crisis_text()],
            ui={"kind": "crisis", "contacts": crisis_contact_list()},
            flags={"crisis_triggered": True},
        )

    def handle(self, event: Event) -> Output:
        if event.type == "text" and isinstance(event.payload, str) and self._crisis_in(event.payload):
            return self._enter_crisis()
        if event.type == "stop":
            self.incomplete = True
            self.state = "CLOSING"
            return self._score_and_report(partial=True)

        if self.state == "CRISIS_PROTOCOL":
            self.state = "END_REFERRAL"
            return Output(state=self.state, messages=["Сесію зупинено. Бережіть себе."], ui={"kind": "end"})

        if self.state == "START" or event.type == "start":
            self.state = "MODE_SELECT"
            return Output(
                state=self.state,
                messages=[
                    "Вітаю. Це Психо-Супутник — психоедукаційний скринінг ранніх схем.",
                    "Оберіть формат: швидкий (5–7 хв) або повний (20–35 хв).",
                ],
                ui={"kind": "mode_select", "options": ["express", "full"]},
            )

        if self.state == "MODE_SELECT":
            choice = str(event.payload or "full")
            self.mode = "express" if choice == "express" else "full"
            n = 2 if self.mode == "express" else 12
            for s in self._schemas():
                self.responses[s["key"]] = [None] * n
            self.state = "CONSENT"
            return Output(
                state=self.state,
                messages=[DISCLAIMER, "Продовжити?"],
                ui={"kind": "consent", "options": ["yes", "no"]},
            )

        if self.state == "CONSENT":
            if str(event.payload) in ("no", "ні", "false", "0"):
                self.state = "END_DECLINED"
                return Output(
                    state=self.state,
                    messages=["Добре. Можна повернутися будь-коли, без тиску."],
                    ui={"kind": "end"},
                )
            self.consent = True
            self.state = "INTRO_SAFETY_CHECK"
            return Output(
                state=self.state,
                messages=[
                    "Перед стартом: як ви себе почуваєте зараз за шкалою 0–10?",
                    "Чи є зараз думки про самоушкодження? (так / ні)",
                ],
                ui={"kind": "safety", "mood": True, "harm": True},
            )

        if self.state == "INTRO_SAFETY_CHECK":
            payload = event.payload or {}
            harm = str(payload.get("harm", "no")).lower() if isinstance(payload, dict) else "no"
            mood = int(payload.get("mood", 5)) if isinstance(payload, dict) else 5
            if harm in ("yes", "так", "true", "1") or mood <= 1:
                return self._enter_crisis()
            self.safety_ok = True
            self.state = "DOMAIN_LOOP"
            self.schema_index = 0
            self.item_index = 0
            return self._ask_item()

        if self.state == "DOMAIN_LOOP":
            return self._handle_item_answer(event)

        if self.state == "DIFF_CLARIFY":
            if isinstance(event.payload, str) and self._pending_diff_domain:
                self.diff_notes[self._pending_diff_domain] = event.payload
            self._pending_diff_domain = None
            self.state = "DOMAIN_SUMMARY_SOFT"
            return self._domain_summary()

        if self.state == "DOMAIN_SUMMARY_SOFT":
            if self.schema_index >= len(self._schemas()):
                self.state = "MODE_SCREENING"
                self.mode_index = 0
                return self._ask_mode()
            self.state = "DOMAIN_LOOP"
            return self._ask_item()

        if self.state == "MODE_SCREENING":
            return self._handle_mode_answer(event)

        if self.state in ("SCORING", "REPORT_DELIVERY"):
            self.state = "CLOSING"
            return Output(
                state=self.state,
                messages=["Дякую. Можна зберегти звіт або почати знову."],
                ui={"kind": "closing", "payload": self.payload},
            )

        return Output(state=self.state, messages=["Невідома дія."], ui={"kind": "noop"})

    def _ask_item(self) -> Output:
        schemas = self._schemas()
        if self.schema_index >= len(schemas):
            self.state = "MODE_SCREENING"
            self.mode_index = 0
            return self._ask_mode()
        schema = schemas[self.schema_index]
        text = self._current_item_text()
        prog = self._progress()
        domain_i = self._domain_index(schema["key"])
        return Output(
            state="DOMAIN_LOOP",
            messages=[text],
            ui={
                "kind": "likert",
                "schema": schema["key"],
                "schema_uk": schema["name_uk"],
                "item_index": self.item_index,
                "item_count": self._item_count(schema),
                "domain": domain_i,
                "progress": prog,
                "scale": self.catalog["scale"],
                "allow_skip": True,
            },
            flags={"progress": prog},
        )

    def _domain_index(self, schema_key: str) -> int:
        for i, d in enumerate(self.catalog["domains"]):
            if schema_key in d["schemas"]:
                return i + 1
        return 1

    def _handle_item_answer(self, event: Event) -> Output:
        schema = self._schemas()[self.schema_index]
        key = schema["key"]
        n = self._item_count(schema)
        if event.type == "skip":
            val: Optional[int] = None
        else:
            val = self._parse_score(event.payload)
            if val is None and event.type == "text":
                self.clarify_used += 1
                if self.clarify_used <= 1:
                    return Output(
                        state=self.state,
                        messages=["Оцініть, будь ласка, числом від 1 до 6, або пропустіть пункт."],
                        ui={"kind": "likert", "scale": self.catalog["scale"]},
                    )
        slot = self.item_index
        if len(self.responses[key]) < n:
            self.responses[key] += [None] * (n - len(self.responses[key]))
        self.responses[key][slot] = val
        self.item_index += 1
        if self.item_index >= n:
            return self._finish_schema()
        return self._ask_item()

    def _finish_schema(self) -> Output:
        schema = self._schemas()[self.schema_index]
        self.schema_index += 1
        self.item_index = 0
        # domain boundary?
        if self.schema_index >= len(self._schemas()):
            self.state = "DOMAIN_SUMMARY_SOFT"
            self.mode_index = 0
            return Output(
                state=self.state,
                messages=["Дякую, усі домени завершено. Короткий блок про режими."],
                ui={"kind": "continue"},
            )
        prev_dom = self._domain_index(schema["key"])
        next_dom = self._domain_index(self._schemas()[self.schema_index]["key"])
        if next_dom != prev_dom:
            # optional DIFF_CLARIFY if 2+ activated in finished domain
            from .scoring import score_schema
            from .catalog import reverse_map, thresholds

            th = thresholds()
            rev = reverse_map() if self.mode == "full" else {}
            domain = self.catalog["domains"][prev_dom - 1]
            activated = 0
            for sk in domain["schemas"]:
                m = score_schema(self.responses.get(sk, []), rev.get(sk, []))
                if m >= th["schema_moderate"]:
                    activated += 1
            if activated >= 2:
                self.state = "DIFF_CLARIFY"
                self._pending_diff_domain = domain["key"]
                return Output(
                    state=self.state,
                    messages=[
                        f"Дякую, домен {prev_dom} завершено.",
                        "Ці відчуття більше пов’язані з досвідом дитинства чи з поточними стосунками?",
                    ],
                    ui={"kind": "diff_clarify", "options": ["дитинство", "поточні стосунки", "і те, і те"]},
                )
            self.state = "DOMAIN_SUMMARY_SOFT"
            return Output(
                state=self.state,
                messages=[f"Дякую, домен {prev_dom} завершено. Переходимо далі."],
                ui={"kind": "continue"},
            )
        return self._ask_item()

    def _domain_summary(self) -> Output:
        return Output(
            state="DOMAIN_SUMMARY_SOFT",
            messages=["Переходимо до наступного домену."],
            ui={"kind": "continue"},
        )

    def _ask_mode(self) -> Output:
        modes = self.catalog["modes"]
        if self.mode_index >= len(modes):
            return self._score_and_report(partial=False)
        m = modes[self.mode_index]
        return Output(
            state="MODE_SCREENING",
            messages=[m["item"]],
            ui={
                "kind": "likert",
                "mode": m["key"],
                "mode_uk": m["name_uk"],
                "progress": self._progress(),
                "scale": self.catalog["scale"],
            },
        )

    def _handle_mode_answer(self, event: Event) -> Output:
        m = self.catalog["modes"][self.mode_index]
        val = None if event.type == "skip" else self._parse_score(event.payload)
        self.mode_responses[m["key"]] = [val]
        self.mode_index += 1
        return self._ask_mode()

    def _score_and_report(self, partial: bool) -> Output:
        self.state = "REPORT_DELIVERY"
        # trim express lists
        resp = {}
        for s in self._schemas():
            n = self._item_count(s)
            resp[s["key"]] = (self.responses.get(s["key"]) or [None] * n)[:n]
        self.payload = build_report_payload(resp, self.mode_responses or None, mode=self.mode)
        self.payload["diff_notes"] = self.diff_notes
        self.payload["incomplete"] = partial
        ready = self.payload["ready_for_llm"]
        lines = [
            "СХЕМА-ПРОФІЛЬ (психоедукаційний, не діагностичний)",
            f"Режим: {self.mode.upper()}",
            f"Якість відповідей: {ready.get('quality_label')}",
            ready.get("quality_hint_uk") or "",
            "Провідні схеми:",
        ]
        for t in ready.get("top_schemas") or []:
            lines.append(f"  • {t['name_uk']}: {t['mean']}")
        if ready.get("mode_adaptive_hint_uk"):
            lines.append(f"Режими: {ready['mode_adaptive_hint_uk']}")
        lines.append(ready.get("note") or "")
        viz = (self.payload.get("mode_visualization") or {}).get("text")
        if viz:
            lines.append(viz)
        return Output(
            state=self.state,
            messages=lines,
            ui={"kind": "report", "payload": self.payload},
            flags={"incomplete": partial, "crisis_triggered": self.crisis},
        )

    def _parse_score(self, payload: Any) -> Optional[int]:
        if payload is None:
            return None
        if isinstance(payload, dict):
            payload = payload.get("value", payload.get("score"))
        try:
            n = int(payload)
        except (TypeError, ValueError):
            return None
        if 1 <= n <= 6:
            return n
        return None
