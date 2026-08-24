#!/usr/bin/env python3
"""Validation + quality + FSM contract tests. Must not regress scoring baseline."""

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from core.scoring import score_schema, score_full_profile, interpret  # noqa: E402
from core.quality import compute_quality, missing_answers  # noqa: E402
from core.payload import build_report_payload  # noqa: E402
from core.modes import score_modes, render_modes_visualization  # noqa: E402
from core.state_machine import StateMachine, Event  # noqa: E402
from validation.ysq_s3 import pearson, validate_pairs, cronbach_alpha  # noqa: E402
from interfaces.telegram.handlers import parse_update  # noqa: E402
from interfaces.telegram.bot import TelegramBot  # noqa: E402


class BaselineScoring(unittest.TestCase):
    def test_reverse_high_stays_high(self):
        example = [6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 1]
        m = score_schema(example, [11])
        self.assertAlmostEqual(m, 6.0, places=2)
        self.assertEqual(interpret(m), "виражено активована")

    def test_full_profile_abandonment(self):
        example_full = {
            "abandonment_instability": [5, 5, 4, 5, 6, 4, 5, 5, 4, 5, 5, 2],
            "mistrust_abuse": [4, 4, 3, 4, 5, 3, 4, 4, 3, 2, 4, 5],
            "emotional_deprivation": [3] * 12,
        }
        profile = score_full_profile(example_full, mode="full")
        self.assertGreater(profile["schema_means"]["abandonment_instability"], 4.0)
        self.assertIn("quality", profile)
        self.assertGreaterEqual(profile["quality"]["completion_rate"], 0.99)


class QualityMetrics(unittest.TestCase):
    def test_missing_answers(self):
        r = {"abandonment_instability": [5, None, None, 4] + [None] * 8}
        miss = missing_answers(r, 12)
        self.assertEqual(len(miss["abandonment_instability"]), 10)

    def test_low_confidence_incomplete(self):
        incomplete = {
            "abandonment_instability": [5, None, None, 4] + [None] * 8
        }
        q = compute_quality(incomplete, mode="full")
        self.assertLess(q["completion_rate"], 0.5)
        self.assertTrue(q["low_confidence"])
        self.assertEqual(q["quality_label"], "низька")

    def test_acquiescence_flag(self):
        flat = {f"s{i}": [4] * 12 for i in range(3)}
        q = compute_quality(flat, mode="full")
        self.assertLess(q["mean_within_schema_variance"], 0.15)
        self.assertTrue(q["low_confidence"])


class ModesAndPayload(unittest.TestCase):
    def test_modes_adaptive(self):
        mode_ex = {
            "vulnerable_child": [5, 5, 4],
            "healthy_adult": [2, 2, 3],
            "detached_protector": [4, 4, 5],
            "punitive_parent": [3, 3, 3],
        }
        mp = score_modes(mode_ex, adaptive=True)
        self.assertIn(mp["adaptive_hint"], {
            "resource_dominant", "parent_modes_high", "coping_modes_high",
            "child_modes_high", "balanced_or_low",
        })
        viz = render_modes_visualization(mp)
        self.assertIn("text", viz)
        self.assertTrue(viz["chart_data"])

    def test_payload_ready_for_llm(self):
        schemas = {"abandonment_instability": [5, 5, 4]}
        modes = {"vulnerable_child": [5]}
        p = build_report_payload(schemas, modes, mode="express")
        self.assertIn("ready_for_llm", p)
        self.assertEqual(p["schema_profile"]["mode"], "express")


class YsqPipeline(unittest.TestCase):
    def test_pearson_perfect(self):
        self.assertAlmostEqual(pearson([1, 2, 3, 4], [1, 2, 3, 4]), 1.0, places=3)

    def test_validate_pairs_isolated(self):
        pairs = {
            "abandonment_instability": {"ours": 4.5, "ysq": 4.2},
            "mistrust_abuse": {"ours": 3.1, "ysq": 3.0},
            "failure": {"ours": 5.0, "ysq": 4.8},
        }
        res = validate_pairs(pairs)
        self.assertGreater(res["pearson_r"], 0.9)
        self.assertTrue(res["meets_construct_floor"])
        self.assertIn("не містить", res["note"].lower() + " " + "не")

    def test_cronbach_constant_items(self):
        rows = [[3, 3, 3], [4, 4, 4], [5, 5, 5]]
        a = cronbach_alpha(rows)
        self.assertGreater(a, 0.9)


class StateMachineContract(unittest.TestCase):
    def test_happy_path_express_reaches_report(self):
        sm = StateMachine()
        out = sm.handle(Event("start"))
        self.assertEqual(out.state, "MODE_SELECT")
        out = sm.handle(Event("select_mode", "express"))
        self.assertEqual(out.state, "CONSENT")
        out = sm.handle(Event("consent", "yes"))
        self.assertEqual(out.state, "INTRO_SAFETY_CHECK")
        out = sm.handle(Event("safety", {"mood": 6, "harm": "no"}))
        self.assertEqual(out.state, "DOMAIN_LOOP")
        # answer every schema item + modes
        guard = 0
        while out.state not in ("REPORT_DELIVERY", "CLOSING", "END") and guard < 500:
            if out.ui.get("kind") == "likert":
                out = sm.handle(Event("answer", 4))
            elif out.ui.get("kind") in ("continue", "diff_clarify"):
                out = sm.handle(Event("answer", "next"))
            else:
                out = sm.handle(Event("answer", 4))
            guard += 1
        self.assertEqual(out.state, "REPORT_DELIVERY")
        self.assertIsNotNone(sm.payload)
        self.assertIn("ready_for_llm", sm.payload)

    def test_decline_consent(self):
        sm = StateMachine()
        sm.handle(Event("start"))
        sm.handle(Event("select_mode", "full"))
        out = sm.handle(Event("consent", "no"))
        self.assertEqual(out.state, "END_DECLINED")

    def test_crisis_overrides(self):
        sm = StateMachine()
        sm.handle(Event("start"))
        out = sm.handle(Event("text", "я не хочу жити"))
        self.assertEqual(out.state, "CRISIS_PROTOCOL")
        self.assertTrue(out.flags.get("crisis_triggered"))


class TelegramAdapter(unittest.TestCase):
    def test_no_orchestration_in_parse(self):
        chat, ev = parse_update({
            "message": {"chat": {"id": 1}, "text": "4"}
        })
        self.assertEqual(chat, "1")
        self.assertEqual(ev.type, "answer")
        self.assertEqual(ev.payload, 4)

    def test_bot_dry_run_start(self):
        bot = TelegramBot(token="")
        out = bot.process_update({
            "message": {"chat": {"id": 42}, "text": "/start"}
        })
        self.assertEqual(out.state, "MODE_SELECT")


if __name__ == "__main__":
    unittest.main()
