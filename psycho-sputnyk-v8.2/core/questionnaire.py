from __future__ import annotations

import json
import re
from pathlib import Path

from .models import Question


def load_questions(base_dir: Path) -> list[Question]:
    """
    Load the project's questionnaire without embedding a copyrighted YSQ.
    Supported sources:
      1) data/questionnaire.json
      2) knowledge/questionnaire-r.md
    """
    json_path = base_dir / "data" / "questionnaire.json"
    md_path = base_dir / "knowledge" / "questionnaire-r.md"

    if json_path.exists():
        data = json.loads(json_path.read_text(encoding="utf-8"))
        return [
            Question(
                id=str(item["id"]),
                schema_id=str(item["schema_id"]),
                text=str(item["text"]),
                reverse=bool(item.get("reverse", False)),
            )
            for item in data
        ]

    if md_path.exists():
        return parse_questionnaire_markdown(md_path)

    return []


def parse_questionnaire_markdown(path: Path) -> list[Question]:
    """
    Conservative parser for common project formats:
      ### schema_id
      1. Text
      2. Text (R)
    or
      - [schema_id] Text (R)
    """
    questions: list[Question] = []
    current_schema: str | None = None
    index = 0

    heading = re.compile(r"^#{2,4}\s+(.+?)\s*$")
    numbered = re.compile(r"^\s*(\d+)[.)]\s+(.+?)\s*$")
    bracketed = re.compile(r"^\s*-\s*\[([A-Za-z0-9_-]+)\]\s+(.+?)\s*$")

    for line in path.read_text(encoding="utf-8").splitlines():
        h = heading.match(line)
        if h:
            current_schema = h.group(1).strip().lower().replace(" ", "_")
            continue

        m = numbered.match(line)
        if m and current_schema:
            text = m.group(2).strip()
            reverse = bool(re.search(r"\(\s*R\s*\)\s*$", text, re.I))
            text = re.sub(r"\s*\(\s*R\s*\)\s*$", "", text, flags=re.I).strip()
            index += 1
            questions.append(
                Question(f"q{index:03d}", current_schema, text, reverse)
            )
            continue

        m = bracketed.match(line)
        if m:
            current_schema = m.group(1).strip()
            text = m.group(2).strip()
            reverse = bool(re.search(r"\(\s*R\s*\)\s*$", text, re.I))
            text = re.sub(r"\s*\(\s*R\s*\)\s*$", "", text, flags=re.I).strip()
            index += 1
            questions.append(
                Question(f"q{index:03d}", current_schema, text, reverse)
            )

    return questions
