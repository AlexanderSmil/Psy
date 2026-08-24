from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from .act import as_dict, build_act_plan
from .crisis import detect_crisis
from .knowledge_registry import KnowledgeRegistry
from .models import AppState, Session
from .report import build_report
from .scoring import score_schemas, top_schemas
from .state_machine import StateMachine


class PsychoSputnykEngine:
    """Canonical domain engine shared by Streamlit, Telegram and Ollama.

    All schema metadata, scoring thresholds and questionnaire content are
    obtained through a single KnowledgeRegistry.load() call. Nothing in this
    class hardcodes schema lists, reverse indices or thresholds — those
    belong to data/registry.json (or knowledge/ canonical sources) and, only
    as a last-resort fallback, to core/schema_catalog.py.
    """

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir
        self.registry = KnowledgeRegistry(base_dir)
        self.knowledge = self.registry.load()
        self.questions = self.knowledge.questions
        self.schemas = self.knowledge.schemas
        self.schema_by_id = {s.id: s for s in self.schemas}
        self.scoring_config = self.knowledge.scoring
        self.machine = StateMachine()

    def new_session(self, user_id: str) -> Session:
        return Session(session_id=uuid4().hex, user_id=user_id)

    def start(self, session: Session) -> AppState:
        return self.machine.transition(session, "start")

    def set_consent(self, session: Session, accepted: bool) -> AppState:
        event = "consent_yes" if accepted else "consent_no"
        return self.machine.transition(session, event)

    def safety_check(self, session: Session, text: str, safe: bool) -> AppState:
        if detect_crisis(text) or not safe:
            session.crisis_triggered = True
            session.state = AppState.CRISIS
            return session.state
        session.safety_ok = True
        return self.machine.transition(session, "safe")

    def answer(
        self,
        session: Session,
        question_id: str,
        value: int | None,
        note: str = "",
    ) -> AppState:
        if session.state != AppState.QUESTIONNAIRE:
            raise ValueError("Questionnaire is not the current state")
        if detect_crisis(note):
            session.crisis_triggered = True
            session.state = AppState.CRISIS
            return session.state
        if value is not None and not 1 <= value <= 6:
            raise ValueError("Answer must be 1..6 or None")
        session.answers[question_id] = value
        return session.state

    def finish_questionnaire(self, session: Session) -> AppState:
        return self.machine.transition(session, "questionnaire_done")

    def set_modes(self, session: Session, modes: dict[str, int]) -> AppState:
        session.mode_scores = {
            key: max(1, min(6, int(value))) for key, value in modes.items()
        }
        return self.machine.transition(session, "modes_done")

    def calculate(self, session: Session) -> AppState:
        session.scores = score_schemas(
            self.questions,
            self.schemas,
            session.answers,
            moderate_threshold=self.scoring_config.moderate_threshold,
            expressed_threshold=self.scoring_config.expressed_threshold,
        )
        top_ids = [
            schema_id
            for schema_id, _ in top_schemas(session.scores, self.scoring_config.top_n)
        ]
        session.act_results = as_dict(build_act_plan(top_ids, self.schema_by_id))
        return self.machine.transition(session, "scored")

    def finish_act(self, session: Session) -> AppState:
        return self.machine.transition(session, "act_done")

    def report(self, session: Session) -> str:
        return build_report(
            session.scores,
            self.schemas,
            session.act_results,
            session.completed,
            session.crisis_triggered,
        )

    def finish(self, session: Session) -> AppState:
        session.completed = True
        return self.machine.transition(session, "finish")
