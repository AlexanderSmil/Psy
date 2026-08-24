"""
Contract tests for v8.2 Knowledge Integration.

These do not test the real (still-missing) canonical questionnaire content —
that must come from the project's actual questionnaire-r.md / 18-schemas.md /
modes.md / act-flexibility.md. What they DO guarantee, with small synthetic
fixtures, is the structural contract requested for v8.2:

  1. core.scoring has no hardcoded threshold opinion of its own.
  2. KnowledgeRegistry.load() is the only place schemas/scoring/questions
     are assembled from, and data/registry.json (when present) wins over
     the core/schema_catalog.py fallback.
  3. Loading the same questionnaire content via data/questionnaire.json vs
     knowledge/questionnaire-r.md produces identical Question objects, so
     Markdown -> JSON -> Core is a lossless, single-source pipeline.
  4. core.engine.PsychoSputnykEngine actually uses the registry-provided
     thresholds (not a hardcoded 4.5) when scoring a session.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from core.engine import PsychoSputnykEngine
from core.knowledge_registry import DEFAULT_SCORING, KnowledgeRegistry
from core.models import Question, Schema
from core.scoring import score_schemas


class TestScoringHasNoHardcodedThresholds(unittest.TestCase):
    def test_thresholds_are_required_arguments(self):
        questions = [Question("a", "s", "x")]
        with self.assertRaises(TypeError):
            score_schemas(questions, [Schema("s", "S", "S", 1, "need")], {"a": 6})  # type: ignore[call-arg]

    def test_expressed_must_not_be_below_moderate(self):
        questions = [Question("a", "s", "x")]
        with self.assertRaises(ValueError):
            score_schemas(
                questions,
                [Schema("s", "S", "S", 1, "need")],
                {"a": 6},
                moderate_threshold=5.0,
                expressed_threshold=4.0,
            )


class TestRegistryLoadIsSingleSource(unittest.TestCase):
    def test_fallback_matches_canonical_default_scoring(self):
        # No data/registry.json anywhere -> registry.load() must fall back
        # to the documented canonical 4.0/4.7 spec, not the old buggy 4.5.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "knowledge").mkdir()
            knowledge = KnowledgeRegistry(root).load()
            self.assertEqual(knowledge.scoring.moderate_threshold, 4.0)
            self.assertEqual(knowledge.scoring.expressed_threshold, 4.7)
            self.assertIn("fallback", knowledge.sources["scoring"])

    def test_data_registry_json_overrides_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "knowledge").mkdir()
            (root / "data").mkdir()
            custom = {
                "scoring": {
                    **DEFAULT_SCORING,
                    "moderate_threshold": 3.0,
                    "expressed_threshold": 5.0,
                },
                "schemas": [
                    {
                        "id": "custom_schema",
                        "name_uk": "Тестова",
                        "name_en": "Custom",
                        "domain": 9,
                        "need": "test",
                        "act_targets": ["acceptance"],
                    }
                ],
            }
            (root / "data" / "registry.json").write_text(
                json.dumps(custom), encoding="utf-8"
            )
            knowledge = KnowledgeRegistry(root).load()
            self.assertEqual(knowledge.scoring.moderate_threshold, 3.0)
            self.assertEqual(knowledge.scoring.expressed_threshold, 5.0)
            self.assertEqual([s.id for s in knowledge.schemas], ["custom_schema"])
            self.assertEqual(knowledge.sources["schemas"], "data/registry.json")


class TestMarkdownAndJsonQuestionnaireParity(unittest.TestCase):
    """Same logical questionnaire, two source formats -> identical Questions."""

    def test_md_and_json_produce_equivalent_questions(self):
        with tempfile.TemporaryDirectory() as tmp_md, tempfile.TemporaryDirectory() as tmp_json:
            md_root = Path(tmp_md)
            (md_root / "knowledge").mkdir()
            (md_root / "knowledge" / "questionnaire-r.md").write_text(
                "## abandonment\n1. Test item\n2. Reverse item (R)",
                encoding="utf-8",
            )
            md_questions = KnowledgeRegistry(md_root).load().questions

            json_root = Path(tmp_json)
            (json_root / "knowledge").mkdir()
            (json_root / "data").mkdir()
            (json_root / "data" / "questionnaire.json").write_text(
                json.dumps(
                    [
                        {
                            "id": "q001",
                            "schema_id": "abandonment",
                            "text": "Test item",
                            "reverse": False,
                        },
                        {
                            "id": "q002",
                            "schema_id": "abandonment",
                            "text": "Reverse item",
                            "reverse": True,
                        },
                    ]
                ),
                encoding="utf-8",
            )
            json_questions = KnowledgeRegistry(json_root).load().questions

            self.assertEqual(
                [(q.id, q.schema_id, q.text, q.reverse) for q in md_questions],
                [(q.id, q.schema_id, q.text, q.reverse) for q in json_questions],
            )

    def test_json_source_is_preferred_over_markdown_when_both_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "knowledge").mkdir()
            (root / "data").mkdir()
            (root / "knowledge" / "questionnaire-r.md").write_text(
                "## abandonment\n1. Markdown wins? No.",
                encoding="utf-8",
            )
            (root / "data" / "questionnaire.json").write_text(
                json.dumps(
                    [{"id": "q001", "schema_id": "abandonment", "text": "From JSON", "reverse": False}]
                ),
                encoding="utf-8",
            )
            knowledge = KnowledgeRegistry(root).load()
            self.assertEqual(knowledge.sources["questions"], "data/questionnaire.json")
            self.assertEqual(len(knowledge.questions), 1)
            self.assertEqual(knowledge.questions[0].text, "From JSON")


class TestEngineUsesRegistryThresholds(unittest.TestCase):
    """Prove the engine no longer hardcodes 4.5 anywhere in its own code."""

    def _make_engine_with_thresholds(self, root: Path, moderate: float, expressed: float) -> PsychoSputnykEngine:
        (root / "knowledge").mkdir()
        (root / "data").mkdir()
        (root / "knowledge" / "questionnaire-r.md").write_text(
            "## abandonment\n1. Item one\n2. Item two",
            encoding="utf-8",
        )
        registry = {
            "scoring": {
                **DEFAULT_SCORING,
                "moderate_threshold": moderate,
                "expressed_threshold": expressed,
            },
            "schemas": [
                {
                    "id": "abandonment",
                    "name_uk": "Покинутість",
                    "name_en": "Abandonment",
                    "domain": 1,
                    "need": "стабільність",
                    "act_targets": ["acceptance"],
                }
            ],
        }
        (root / "data" / "registry.json").write_text(json.dumps(registry), encoding="utf-8")
        return PsychoSputnykEngine(root)

    def test_status_boundaries_follow_configured_thresholds_not_hardcoded_ones(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Deliberately non-canonical thresholds (3.0 / 5.0) to prove the
            # engine is reading them from data/registry.json, not from a
            # constant baked into core.engine or core.scoring.
            engine = self._make_engine_with_thresholds(root, moderate=3.0, expressed=5.0)
            session = engine.new_session("contract-test")
            engine.start(session)
            engine.set_consent(session, True)
            engine.safety_check(session, "", True)
            engine.answer(session, "q001", 4)  # mean 4.0 -> "помірна" under 3.0/5.0
            engine.answer(session, "q002", 4)
            engine.finish_questionnaire(session)
            engine.set_modes(session, {})
            engine.calculate(session)

            self.assertEqual(session.scores["abandonment"]["status"], "помірна")
            self.assertNotEqual(
                session.scores["abandonment"]["status"],
                "нижче порогу",
                "4.0 should be active under a 3.0 moderate threshold",
            )

    def test_no_stray_activation_threshold_4_5_kwarg_in_engine(self):
        import inspect

        source = inspect.getsource(PsychoSputnykEngine.calculate)
        self.assertNotIn("4.5", source)
        self.assertNotIn("activation_threshold", source)


if __name__ == "__main__":
    unittest.main()
