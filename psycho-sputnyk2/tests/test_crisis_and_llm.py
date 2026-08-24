from __future__ import annotations

import logging
import os
import unittest

from core.crisis_contacts import contacts_for, crisis_contact_list, crisis_text_uk
from core.llm_draft import DraftResult, UnsafeLLMInputError, draft_summary
from core.state_machine import Event, StateMachine


class TestCrisisContacts(unittest.TestCase):
    def test_default_ua_contacts_enabled(self):
        c = contacts_for("UA")
        self.assertTrue(c.crisis_enabled)
        self.assertTrue(c.emergency_enabled)
        self.assertEqual(c.crisis_number, "7333")
        self.assertEqual(c.emergency_number, "112")

    def test_7333_toggle_removes_number_from_text_and_list(self):
        os.environ["CRISIS_7333_ENABLED"] = "false"
        try:
            text = crisis_text_uk("UA")
            contacts = crisis_contact_list("UA")
            self.assertNotIn("7333", text)
            self.assertNotIn("7333", contacts)
            self.assertIn("112", contacts)
        finally:
            del os.environ["CRISIS_7333_ENABLED"]

    def test_emergency_toggle_removes_112(self):
        os.environ["CRISIS_EMERGENCY_ENABLED"] = "false"
        try:
            contacts = crisis_contact_list("UA")
            self.assertNotIn("112", contacts)
            self.assertIn("7333", contacts)
        finally:
            del os.environ["CRISIS_EMERGENCY_ENABLED"]


class TestCrisisStopsScreening(unittest.TestCase):
    """Regression guard: crisis must still end the screening, not continue it."""

    def test_crisis_phrase_locks_session(self):
        sm = StateMachine()
        sm.handle(Event("start"))
        sm.handle(Event("select_mode", "express"))
        sm.handle(Event("consent", "yes"))
        out = sm.handle(Event("text", "я хочу померти"))

        self.assertEqual(out.state, "CRISIS_PROTOCOL")
        self.assertTrue(out.flags.get("crisis_triggered"))
        self.assertEqual(out.ui.get("kind"), "crisis")

        # Any subsequent event must NOT resume the questionnaire.
        after = sm.handle(Event("answer", 4))
        self.assertEqual(after.state, "END_REFERRAL")
        self.assertNotEqual(after.state, "DOMAIN_LOOP")

    def test_crisis_event_is_logged_without_message_content(self):
        sm = StateMachine()
        sm.handle(Event("start"))

        with self.assertLogs("psycho_sputnyk.crisis", level="INFO") as cm:
            sm.handle(Event("text", "не хочу жити"))

        self.assertEqual(len(cm.output), 1)
        self.assertIn("crisis_triggered", cm.output[0])
        self.assertIn("session_log_id", cm.output[0])
        self.assertNotIn("не хочу жити", cm.output[0])


class TestSafeLLMDraft(unittest.TestCase):
    def test_refuses_raw_answer_shaped_payload(self):
        bad_payload = {
            "crisis": False,
            "incomplete": False,
            "ready_for_llm": {
                "top_schemas": [1, 2, 3],  # bare numbers -> looks like raw answers
                "quality_label": "ok",
                "note": "",
            },
        }
        with self.assertRaises(UnsafeLLMInputError):
            draft_summary(bad_payload)

    def test_refuses_missing_required_fields(self):
        payload = {
            "crisis": False,
            "incomplete": False,
            "ready_for_llm": {"top_schemas": []},
        }
        with self.assertRaises(UnsafeLLMInputError):
            draft_summary(payload)

    def test_refuses_crisis_incomplete_session(self):
        payload = {
            "crisis": True,
            "incomplete": True,
            "ready_for_llm": {
                "top_schemas": [],
                "quality_label": "ok",
                "note": "",
            },
        }
        with self.assertRaises(UnsafeLLMInputError):
            draft_summary(payload)

    def test_falls_back_deterministically_without_generate(self):
        payload = {
            "crisis": False,
            "incomplete": False,
            "ready_for_llm": {
                "top_schemas": [{"name_uk": "Покинутість", "mean": 5.2}],
                "quality_label": "good",
                "note": "psychoeducational only",
            },
        }
        result = draft_summary(payload)
        self.assertIsInstance(result, DraftResult)
        self.assertTrue(result.used_fallback)
        self.assertIn("Покинутість", result.text)

    def test_uses_injected_generate_and_never_sees_raw_answers(self):
        captured = {}

        def fake_generate(system: str, prompt: str) -> str:
            captured["system"] = system
            captured["prompt"] = prompt
            return "Психоедукаційний текст без вигаданих фактів."

        payload = {
            "crisis": False,
            "incomplete": False,
            "ready_for_llm": {
                "top_schemas": [{"name_uk": "Недовіра", "mean": 4.8}],
                "quality_label": "good",
                "note": "",
            },
        }
        result = draft_summary(payload, generate=fake_generate)

        self.assertFalse(result.used_fallback)
        self.assertIn("Недовіра", captured["prompt"])
        self.assertNotIn("answers", captured["prompt"].lower())

    def test_generate_failure_falls_back_instead_of_raising(self):
        def broken_generate(system: str, prompt: str) -> str:
            raise RuntimeError("network down")

        payload = {
            "crisis": False,
            "incomplete": False,
            "ready_for_llm": {
                "top_schemas": [{"name_uk": "Дефективність", "mean": 4.1}],
                "quality_label": "ok",
                "note": "",
            },
        }
        result = draft_summary(payload, generate=broken_generate)
        self.assertTrue(result.used_fallback)
        self.assertIn("Дефективність", result.text)


if __name__ == "__main__":
    unittest.main()
