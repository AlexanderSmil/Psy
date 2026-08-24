from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.knowledge_registry import KnowledgeRegistry  # noqa: E402


registry = KnowledgeRegistry(ROOT)
items = registry.scan()
for item in items:
    state = item.status.upper()
    print(f"{state:7} {item.key:20} {item.path}")

required_missing = [x.key for x in items if x.required and x.status != "ok"]

print()
knowledge = registry.load()
print(f"schemas loaded:  {len(knowledge.schemas):3}  <- {knowledge.sources['schemas']}")
print(f"questions loaded:{len(knowledge.questions):4}  <- {knowledge.sources['questions']}")
print(
    f"scoring config:  moderate={knowledge.scoring.moderate_threshold} "
    f"expressed={knowledge.scoring.expressed_threshold} "
    f"top_n={knowledge.scoring.top_n} "
    f"<- {knowledge.sources['scoring']}"
)

if required_missing:
    print("\nMissing required canonical sources:", ", ".join(required_missing))
    raise SystemExit(2)

print("\nKnowledge registry validation: PASSED")
