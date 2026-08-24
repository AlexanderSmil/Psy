from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from . import schema_catalog
from .models import Question, Schema
from .questionnaire import load_questions


@dataclass(frozen=True)
class KnowledgeSource:
    key: str
    path: Path
    required: bool
    sha256: str | None
    status: str


CANONICAL_SOURCES = {
    "questionnaire": ("knowledge/questionnaire-r.md", True),
    "schemas": ("knowledge/18-schemas.md", True),
    "modes": ("knowledge/modes.md", True),
    "act": ("knowledge/act-flexibility.md", True),
    "emotional_states": ("knowledge/emotional-states.md", False),
    "integrations": ("knowledge/integrations.md", False),
    "report_template": ("knowledge/report-template.md", False),
}

# Canonical scoring values as fixed by the questionnaire spec (moderate=4.0,
# expressed=4.7). This is the single place that default is allowed to live;
# everything else (core.scoring, core.engine) must receive it as a parameter
# instead of hardcoding its own copy.
DEFAULT_SCORING = {
    "reverse_formula": "7 - score",
    "moderate_threshold": 4.0,
    "expressed_threshold": 4.7,
    "top_n": 5,
    "significant_domain_min_active_schemas": 2,
}


@dataclass(frozen=True)
class ScoringConfig:
    reverse_formula: str
    moderate_threshold: float
    expressed_threshold: float
    top_n: int
    significant_domain_min_active_schemas: int


@dataclass(frozen=True)
class CanonicalKnowledge:
    """Everything the engine needs, assembled from a single load() call."""

    schemas: tuple[Schema, ...]
    questions: list[Question]
    scoring: ScoringConfig
    sources: dict[str, str]  # component -> where it actually came from


class KnowledgeRegistry:
    """Canonical manifest for project knowledge; never fabricates missing sources."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    def scan(self) -> list[KnowledgeSource]:
        result: list[KnowledgeSource] = []
        for key, (relative, required) in CANONICAL_SOURCES.items():
            path = self.base_dir / relative
            if not path.is_file():
                result.append(KnowledgeSource(key, path, required, None, "missing"))
                continue
            result.append(
                KnowledgeSource(
                    key,
                    path,
                    required,
                    self._sha256(path),
                    "ok",
                )
            )
        return result

    def validate(self, *, require_all: bool = True) -> None:
        missing = [
            item.key
            for item in self.scan()
            if item.status == "missing" and (require_all or item.required)
        ]
        if missing:
            raise FileNotFoundError(
                "Missing canonical knowledge sources: " + ", ".join(missing)
            )

    # ------------------------------------------------------------------
    # v8.2: single load() path for schemas + scoring config + questions.
    # ------------------------------------------------------------------

    def _load_registry_json(self) -> dict | None:
        path = self.base_dir / "data" / "registry.json"
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def load(self) -> CanonicalKnowledge:
        sources: dict[str, str] = {}
        raw = self._load_registry_json()

        if raw is not None:
            schemas = tuple(
                Schema(
                    id=item["id"],
                    name_uk=item["name_uk"],
                    name_en=item["name_en"],
                    domain=int(item["domain"]),
                    need=item["need"],
                    act_targets=tuple(item.get("act_targets", ())),
                )
                for item in raw["schemas"]
            )
            scoring_raw = {**DEFAULT_SCORING, **raw.get("scoring", {})}
            sources["schemas"] = "data/registry.json"
            sources["scoring"] = "data/registry.json"
        else:
            # Fallback: the same schema metadata that shipped hardcoded in
            # v8.1's core/schema_catalog.py, kept only as a last resort.
            schemas = schema_catalog.SCHEMAS
            scoring_raw = dict(DEFAULT_SCORING)
            sources["schemas"] = "core/schema_catalog.py (fallback, no data/registry.json)"
            sources["scoring"] = "core/knowledge_registry.DEFAULT_SCORING (fallback)"

        scoring = ScoringConfig(
            reverse_formula=str(scoring_raw["reverse_formula"]),
            moderate_threshold=float(scoring_raw["moderate_threshold"]),
            expressed_threshold=float(scoring_raw["expressed_threshold"]),
            top_n=int(scoring_raw["top_n"]),
            significant_domain_min_active_schemas=int(
                scoring_raw["significant_domain_min_active_schemas"]
            ),
        )

        questions = load_questions(self.base_dir)
        if (self.base_dir / "data" / "questionnaire.json").is_file():
            sources["questions"] = "data/questionnaire.json"
        elif (self.base_dir / "knowledge" / "questionnaire-r.md").is_file():
            sources["questions"] = "knowledge/questionnaire-r.md"
        else:
            sources["questions"] = "none (no canonical questionnaire installed)"

        return CanonicalKnowledge(
            schemas=schemas,
            questions=questions,
            scoring=scoring,
            sources=sources,
        )
