from __future__ import annotations

from .crisis import detect_crisis
from .models import AppState, Session


TRANSITIONS: dict[tuple[AppState, str], AppState] = {
    (AppState.START, "start"): AppState.CONSENT,
    (AppState.CONSENT, "consent_yes"): AppState.SAFETY_CHECK,
    (AppState.CONSENT, "consent_no"): AppState.END,
    (AppState.SAFETY_CHECK, "safe"): AppState.QUESTIONNAIRE,
    (AppState.SAFETY_CHECK, "unsafe"): AppState.CRISIS,
    (AppState.QUESTIONNAIRE, "questionnaire_done"): AppState.MODE_SCREENING,
    (AppState.MODE_SCREENING, "modes_done"): AppState.SCORING,
    (AppState.SCORING, "scored"): AppState.ACT,
    (AppState.ACT, "act_done"): AppState.REPORT,
    (AppState.REPORT, "finish"): AppState.END,
}


class StateMachine:
    """Single deterministic state-transition authority for all adapters."""

    def transition(self, session: Session, event: str) -> AppState:
        if session.crisis_triggered or session.state == AppState.CRISIS:
            session.state = AppState.CRISIS
            return session.state

        target = TRANSITIONS.get((session.state, event))
        if target is None:
            raise ValueError(f"Invalid transition: {session.state}+{event}")

        if target == AppState.CONSENT:
            session.consent = False
        elif target == AppState.SAFETY_CHECK:
            session.consent = True
        elif target == AppState.CRISIS:
            session.crisis_triggered = True

        session.state = target
        return target

    def inspect_text(self, session: Session, text: str) -> bool:
        """Run the global crisis gate before normal message processing."""
        if detect_crisis(text):
            session.crisis_triggered = True
            session.state = AppState.CRISIS
            return True
        return False
