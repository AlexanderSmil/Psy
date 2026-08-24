from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.engine import PsychoSputnykEngine
from core.models import AppState


BASE_DIR = Path(__file__).resolve().parents[2]


@st.cache_resource
def get_engine() -> PsychoSputnykEngine:
    return PsychoSputnykEngine(BASE_DIR)


def get_session():
    engine = get_engine()
    if "session" not in st.session_state:
        st.session_state.session = engine.new_session("streamlit")
        engine.start(st.session_state.session)
    return engine, st.session_state.session


def main() -> None:
    st.set_page_config(page_title="Psycho-Sputnyk", layout="centered")
    st.title("Psycho-Sputnyk v8.1")
    engine, session = get_session()

    if session.state == AppState.CONSENT:
        st.write("Інструмент має психоедукаційний характер і не встановлює діагнозів.")
        if st.button("Погоджуюсь і продовжую"):
            engine.set_consent(session, True)
            st.rerun()
        return

    if session.state == AppState.SAFETY_CHECK:
        text = st.text_area("Як ви почуваєтесь зараз?", key="safety_text")
        if st.button("Продовжити"):
            engine.safety_check(session, text, safe=True)
            st.rerun()
        return

    if session.state == AppState.QUESTIONNAIRE:
        if not engine.questions:
            st.error("Canonical questionnaire is not installed in knowledge/.")
            return
        q = engine.questions[session.question_index]
        value = st.radio(q.text, options=[1, 2, 3, 4, 5, 6], horizontal=True)
        if st.button("Далі"):
            engine.answer(session, q.id, value)
            session.question_index += 1
            if session.question_index >= len(engine.questions):
                engine.finish_questionnaire(session)
            st.rerun()
        return

    if session.state == AppState.MODE_SCREENING:
        if st.button("Завершити screening режимів"):
            engine.set_modes(session, {})
            engine.calculate(session)
            st.rerun()
        return

    if session.state == AppState.ACT:
        st.subheader("ACT")
        for item in session.act_results:
            st.write(f"**{item['label_uk']}** — {item['suggested_practice']}")
        if st.button("Сформувати звіт"):
            engine.finish_act(session)
            st.rerun()
        return

    if session.state == AppState.REPORT:
        st.markdown(engine.report(session))
        if st.button("Завершити"):
            engine.finish(session)
            st.rerun()
        return

    if session.state == AppState.CRISIS:
        st.error("CRISIS_PROTOCOL активовано. Подальший screening зупинено.")
        return

    st.info(f"State: {session.state.value}")


if __name__ == "__main__":
    main()
