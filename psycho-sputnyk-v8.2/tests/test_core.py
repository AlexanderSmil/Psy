import tempfile
import unittest
from pathlib import Path

from core.crisis import detect_crisis
from core.engine import PsychoSputnykEngine
from core.knowledge import HybridKnowledgeBase
from core.models import Question
from core.schema_catalog import SCHEMAS
from core.scoring import score_question, score_schemas


class TestCore(unittest.TestCase):
    def test_reverse(self):
        self.assertEqual(score_question(1, True), 6)

    def test_crisis(self):
        self.assertTrue(detect_crisis("не хочу жити"))
        self.assertFalse(detect_crisis("я втомився"))

    def test_score(self):
        questions = [
            Question("a", "abandonment", "x"),
            Question("b", "abandonment", "y", True),
        ]
        scores = score_schemas(
            questions,
            SCHEMAS,
            {"a": 6, "b": 1},
            moderate_threshold=4.0,
            expressed_threshold=4.7,
        )
        self.assertEqual(scores["abandonment"]["mean"], 6)

    def test_rag(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            knowledge = root / "knowledge"
            knowledge.mkdir()
            (knowledge / "a.md").write_text(
                "# ACT\nкогнітивна дефузія",
                encoding="utf-8",
            )
            kb = HybridKnowledgeBase(root / "db.sqlite3", knowledge)
            self.assertEqual(kb.rebuild(), 1)
            self.assertTrue(kb.search("дефузія"))

    def test_engine_import_and_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            knowledge = root / "knowledge"
            knowledge.mkdir()
            (knowledge / "questionnaire-r.md").write_text(
                "## abandonment\n1. Test item\n2. Reverse item (R)",
                encoding="utf-8",
            )
            engine = PsychoSputnykEngine(root)
            session = engine.new_session("test")
            self.assertEqual(engine.start(session).value, "CONSENT")
            self.assertEqual(engine.set_consent(session, True).value, "SAFETY_CHECK")
            self.assertEqual(engine.safety_check(session, "", True).value, "QUESTIONNAIRE")
            engine.answer(session, "q001", 6)
            engine.answer(session, "q002", 1)
            self.assertEqual(engine.finish_questionnaire(session).value, "MODE_SCREENING")
            self.assertEqual(engine.set_modes(session, {}).value, "SCORING")
            self.assertEqual(engine.calculate(session).value, "ACT")

    def test_crisis_preempts_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "knowledge").mkdir()
            engine = PsychoSputnykEngine(root)
            session = engine.new_session("test")
            engine.start(session)
            engine.set_consent(session, True)
            self.assertEqual(
                engine.safety_check(session, "не хочу жити", True).value,
                "CRISIS",
            )


if __name__ == "__main__":
    unittest.main()

class TestKnowledgeRegistry(unittest.TestCase):
    def test_registry_reports_missing_canonical_sources(self):
        from pathlib import Path
        from core.knowledge_registry import KnowledgeRegistry

        with tempfile.TemporaryDirectory() as tmp:
            registry = KnowledgeRegistry(Path(tmp))
            statuses = {item.key: item.status for item in registry.scan()}
            self.assertEqual(statuses["questionnaire"], "missing")
            self.assertEqual(statuses["act"], "missing")
