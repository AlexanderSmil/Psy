from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

class AppState(str, Enum):
    START='START'; CONSENT='CONSENT'; SAFETY_CHECK='SAFETY_CHECK'; QUESTIONNAIRE='QUESTIONNAIRE'; MODE_SCREENING='MODE_SCREENING'; SCORING='SCORING'; ACT='ACT'; REPORT='REPORT'; CRISIS='CRISIS'; END='END'

@dataclass(frozen=True)
class Schema:
    id: str
    name_uk: str
    name_en: str
    domain: int
    need: str
    act_targets: tuple[str, ...] = ()

@dataclass(frozen=True)
class Question:
    id: str; schema_id: str; text: str; reverse: bool=False

@dataclass
class Session:
    session_id: str
    user_id: str
    state: AppState=AppState.START
    consent: bool=False
    safety_ok: bool|None=None
    crisis_triggered: bool=False
    question_index: int=0
    answers: dict[str,int|None]=field(default_factory=dict)
    mode_scores: dict[str,int]=field(default_factory=dict)
    scores: dict[str,dict[str,Any]]=field(default_factory=dict)
    act_results: list[dict[str,Any]]=field(default_factory=list)
    completed: bool=False

    def answered_count(self)->int:
        return sum(v is not None for v in self.answers.values())

@dataclass(frozen=True)
class ActResult:
    process: str
    label_uk: str
    score: float
    interpretation: str
    suggested_practice: str

@dataclass(frozen=True)
class KnowledgeChunk:
    chunk_id: str; source: str; title: str; text: str
    lexical_score: float=0.0; semantic_score: float=0.0; hybrid_score: float=0.0
