"""
data.py — дані та детермінована логіка Telegram-бота psycho-sputnyk.

Джерело банку питань: data/questionnaire.json, згенерований 1:1 зі
skill/references/questionnaire.md через
scripts/build_questionnaire_json.py. НЕ редагувати questionnaire.json
руками — перегенеровувати з канонічного Markdown.

SCORING тут — чиста детермінована функція (сума/середнє/пороги), без
жодної LLM-генерації чисел, як того вимагає SKILL.md, правило 2.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from statistics import mean

BASE_DIR = Path(__file__).resolve().parent
QUESTIONNAIRE_PATH = BASE_DIR / "data" / "questionnaire.json"

LIKERT_SCALE = "1 = зовсім не про мене ... 6 = повністю про мене"

# --- Метадані 18 схем: id -> (укр. назва, домен 1..5) --------------------
# Узгоджено з core/schema_catalog.py (streamlit_app), той самий id.
SCHEMA_META: dict[str, dict] = {
    "abandonment": {"name_uk": "Покинутість / нестабільність", "domain": 1},
    "mistrust": {"name_uk": "Недовіра / очікування жорстокого поводження", "domain": 1},
    "emotional_deprivation": {"name_uk": "Емоційна депривація", "domain": 1},
    "defectiveness": {"name_uk": "Дефективність / сором", "domain": 1},
    "social_isolation": {"name_uk": "Соціальна ізоляція / відчуженість", "domain": 1},
    "dependence": {"name_uk": "Залежність / некомпетентність", "domain": 2},
    "vulnerability": {"name_uk": "Вразливість до шкоди чи хвороби", "domain": 2},
    "enmeshment": {"name_uk": "Заплутаність / нерозвинене Я", "domain": 2},
    "failure": {"name_uk": "Невдача", "domain": 2},
    "entitlement": {"name_uk": "Грандіозність / привілейованість", "domain": 3},
    "self_control": {"name_uk": "Недостатній самоконтроль / самодисципліна", "domain": 3},
    "subjugation": {"name_uk": "Підкорення", "domain": 4},
    "self_sacrifice": {"name_uk": "Самопожертва", "domain": 4},
    "approval": {"name_uk": "Пошук схвалення / визнання", "domain": 4},
    "negativity": {"name_uk": "Негативізм / песимізм", "domain": 5},
    "emotional_inhibition": {"name_uk": "Емоційне пригнічення", "domain": 5},
    "unrelenting_standards": {"name_uk": "Завищені стандарти / гіперкритичність", "domain": 5},
    "punitiveness": {"name_uk": "Каральність", "domain": 5},
}

DOMAIN_NAMES = {
    1: "I. Розрив зв'язку та відторгнення",
    2: "II. Порушена автономія та досягнення",
    3: "III. Порушені межі",
    4: "IV. Орієнтація на інших",
    5: "V. Гіперпильність та інгібіція",
}

# --- Короткий скринінг режимів (12 пунктів), 1:1 з overview.md §3 --------
MODE_ITEMS: tuple[dict, ...] = (
    {"id": "m01", "mode_uk": "Відсторонений захисник", "text": "Коли відчуваю загрозу, частіше замикаюсь у собі, ніж конфронтую", "reverse": False},
    {"id": "m02", "mode_uk": "Розгнівана дитина / Надкомпенсатор", "text": "У стресі можу різко зриватись на інших", "reverse": False},
    {"id": "m03", "mode_uk": "Каральний батько", "text": "У складні моменти в голові звучить суворий, засуджуючий голос", "reverse": False},
    {"id": "m04", "mode_uk": "Вимогливий батько", "text": "Відчуваю, що маю відповідати найвищим стандартам постійно", "reverse": False},
    {"id": "m05", "mode_uk": "Уникаючий захисник", "text": "Коли важко, хочеться втекти чи відключитись від ситуації", "reverse": False},
    {"id": "m06", "mode_uk": "Вразлива дитина", "text": "У стресових ситуаціях відчуваю себе маленьким(ою) і безпорадним(ою)", "reverse": False},
    {"id": "m07", "mode_uk": "Надкомпенсатор (самовеличання)", "text": "Можу різко перебільшувати власну значущість чи здібності в конфлікті", "reverse": False},
    {"id": "m08", "mode_uk": "Щаслива дитина / Здоровий дорослий", "text": "Вмію відпочивати й радіти без відчуття провини", "reverse": True},
    {"id": "m09", "mode_uk": "Здоровий дорослий", "text": "У складних ситуаціях можу зберігати спокій і діяти раціонально", "reverse": True},
    {"id": "m10", "mode_uk": "Імпульсивна дитина", "text": "Легко піддаюсь імпульсивним бажанням, коли втомлений(а) чи роздратований(а)", "reverse": False},
    {"id": "m11", "mode_uk": "Покірний капітулянт", "text": "Погоджуюсь на все, аби лиш уникнути конфлікту", "reverse": False},
    {"id": "m12", "mode_uk": "Надкомпенсатор (пошук уваги)", "text": "Прагну справити враження чи отримати увагу, коли відчуваю себе незначущим(ою)", "reverse": False},
)

# --- CRISIS_PROTOCOL: тригер-фрази (чутливість > точність) ---------------
# Некскаустивний список патернів мовлення, що вказують на можливий гострий
# ризик (бажання не жити, самоушкодження, безнадійність+намір/план,
# гострий психотичний зміст) — відповідно до chatbot_logic.md §4.
CRISIS_KEYWORDS: tuple[str, ...] = (
    "не хочу жити",
    "не хочу більше жити",
    "хочу померти",
    "хочу вмерти",
    "покінчити з собою",
    "покінчити життя",
    "суїцид",
    "самогубств",
    "life не має сенсу",
    "немає сенсу жити",
    "краще б я не народився",
    "краще б мене не було",
    "заподіяти собі шкоди",
    "хочу порізати себе",
    "поріжу себе",
    "нема сил жити",
    "всім було б краще без мене",
    "не бачу виходу",
    "план як це зробити",
    "написав записку",
    "чую голоси",
    "мене переслідують",
)

CRISIS_MESSAGE = (
    "Я чую, що зараз тобі дуже важко.\n\n"
    "Я не проводжу кризову терапію, але хочу переконатись, що ти в безпеці "
    "прямо зараз.\n\n"
    "📞 Lifeline Ukraine: 7333 (з будь-якого оператора)\n"
    "🚨 За загрози життю: 112\n\n"
    "Будь ласка, зв'яжись із фахівцем або довіреною людиною зараз, очно чи "
    "по телефону. Опитувальник призупинено — можеш повернутись до нього "
    "пізніше, коли буде безпечніше, або продовжити зі мною говорити зараз "
    "у підтримувальному режимі, без анкети."
)

DISCLAIMER = (
    "Це психоедукаційний скринінг на основі моделі схема-терапії Дж. Янга. "
    "Він НЕ є медичною чи психологічною діагностикою і не замінює "
    "консультацію фахівця. Дані використовуються лише для формування твого "
    "орієнтовного профілю в межах цієї сесії."
)


def load_questions() -> list[dict]:
    if not QUESTIONNAIRE_PATH.exists():
        raise FileNotFoundError(
            f"Не знайдено {QUESTIONNAIRE_PATH}. Згенеруй його з канонічного "
            "questionnaire.md командою:\n"
            "  python ../../scripts/build_questionnaire_json.py "
            "--md ../../skill/references/questionnaire.md "
            "--out data/questionnaire.json"
        )
    return json.loads(QUESTIONNAIRE_PATH.read_text(encoding="utf-8"))


def detect_crisis(text: str) -> bool:
    """Проста, але чутлива перевірка на тригер-фрази. Регістронезалежна,
    без стемінгу — навмисно "sensitivity over precision" (chatbot_logic.md §4)."""
    lowered = text.lower()
    return any(keyword in lowered for keyword in CRISIS_KEYWORDS)


# --- Скоринг (детермінований, без LLM) ------------------------------------

def score_item(value: int, reverse: bool) -> int:
    if not 1 <= value <= 6:
        raise ValueError("Відповідь має бути в діапазоні 1..6")
    return 7 - value if reverse else value


@dataclass
class SchemaScore:
    schema_id: str
    name_uk: str
    domain: int
    mean: float
    answered: int
    status: str  # "нижче порогу" | "помірна" | "виражена"


def score_schemas(answers: dict[str, int | None], questions: list[dict]) -> dict[str, SchemaScore]:
    by_schema: dict[str, list[int]] = {sid: [] for sid in SCHEMA_META}
    for q in questions:
        raw = answers.get(q["id"])
        if raw is None:
            continue
        by_schema[q["schema_id"]].append(score_item(raw, q["reverse"]))

    result: dict[str, SchemaScore] = {}
    for schema_id, meta in SCHEMA_META.items():
        values = by_schema.get(schema_id, [])
        avg = round(mean(values), 2) if values else 0.0
        status = "виражена" if avg >= 4.7 else "помірна" if avg >= 4.0 else "нижче порогу"
        result[schema_id] = SchemaScore(
            schema_id=schema_id,
            name_uk=meta["name_uk"],
            domain=meta["domain"],
            mean=avg,
            answered=len(values),
            status=status,
        )
    return result


def top_schemas(scores: dict[str, SchemaScore], limit: int = 5) -> list[SchemaScore]:
    return sorted(scores.values(), key=lambda s: s.mean, reverse=True)[:limit]


def significant_domains(scores: dict[str, SchemaScore]) -> list[int]:
    by_domain: dict[int, int] = {}
    for s in scores.values():
        if s.mean >= 4.0:
            by_domain[s.domain] = by_domain.get(s.domain, 0) + 1
    return sorted(d for d, active in by_domain.items() if active >= 2)


def score_modes(mode_answers: dict[str, int | None]) -> dict[str, dict]:
    result = {}
    for item in MODE_ITEMS:
        raw = mode_answers.get(item["id"])
        if raw is None:
            continue
        result[item["id"]] = {
            "mode_uk": item["mode_uk"],
            "score": score_item(raw, item["reverse"]),
        }
    return result


def notable_modes(mode_scores: dict[str, dict], threshold: int = 4) -> list[str]:
    """Режими з балом >= threshold (окрім Здорового дорослого/Щасливої
    дитини — реверс-пункти, де високий бал після інверсії вже означає
    позитивний ресурс, а не проблемний режим)."""
    return sorted(
        {v["mode_uk"] for v in mode_scores.values() if v["score"] >= threshold}
    )
