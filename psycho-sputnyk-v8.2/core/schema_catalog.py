from __future__ import annotations

from .models import Schema

# v8.2: this module is a LAST-RESORT FALLBACK only, used by
# KnowledgeRegistry.load() when data/registry.json is absent. Nothing in
# core/engine.py imports SCHEMAS/BY_ID directly anymore — go through
# KnowledgeRegistry.load() instead so there is one place, not two, that can
# drift out of sync. The actual questionnaire items are loaded separately
# from questionnaire-r.md / questionnaire.json supplied by the project.
SCHEMAS: tuple[Schema, ...] = (
    Schema("abandonment", "Покинутість / нестабільність", "Abandonment / Instability", 1,
           "стабільність, надійна прив'язаність", ("acceptance", "present_moment", "values")),
    Schema("mistrust", "Недовіра / очікування насильства", "Mistrust / Abuse", 1,
           "безпека, довіра, захист", ("defusion", "present_moment")),
    Schema("emotional_deprivation", "Емоційна депривація", "Emotional Deprivation", 1,
           "емоційна турбота, розуміння, підтримка", ("acceptance", "values")),
    Schema("defectiveness", "Дефективність / сором", "Defectiveness / Shame", 1,
           "прийняття, повага, безумовна цінність", ("defusion", "self_as_context", "values")),
    Schema("social_isolation", "Соціальна ізоляція / відчуженість", "Social Isolation / Alienation", 1,
           "належність, прийняття групою", ("present_moment", "values", "committed_action")),
    Schema("dependence", "Залежність / некомпетентність", "Dependence / Incompetence", 2,
           "автономія, компетентність", ("defusion", "committed_action")),
    Schema("vulnerability", "Вразливість до шкоди / хвороби", "Vulnerability to Harm / Illness", 2,
           "безпека без надмірного контролю", ("acceptance", "present_moment", "defusion")),
    Schema("enmeshment", "Заплутаність / нерозвинене Я", "Enmeshment / Undeveloped Self", 2,
           "автономія, окремість", ("self_as_context", "values")),
    Schema("failure", "Невдача", "Failure", 2,
           "реалістична компетентність, підтримка розвитку", ("defusion", "committed_action")),
    Schema("entitlement", "Грандіозність / привілейованість", "Entitlement / Grandiosity", 3,
           "реалістичні межі, взаємність", ("present_moment", "values", "committed_action")),
    Schema("self_control", "Недостатній самоконтроль / самодисципліна", "Insufficient Self-Control", 3,
           "саморегуляція, послідовність", ("acceptance", "committed_action")),
    Schema("subjugation", "Підкорення", "Subjugation", 4,
           "право на голос, межі, автономія", ("defusion", "values", "committed_action")),
    Schema("self_sacrifice", "Самопожертва", "Self-Sacrifice", 4,
           "баланс турботи про інших і себе", ("acceptance", "values", "committed_action")),
    Schema("approval", "Пошук схвалення / визнання", "Approval Seeking", 4,
           "внутрішня опора, автентичність", ("defusion", "self_as_context", "values")),
    Schema("negativity", "Негативізм / песимізм", "Negativity / Pessimism", 5,
           "реалістичний баланс, надія", ("defusion", "present_moment", "values")),
    Schema("emotional_inhibition", "Емоційне пригнічення", "Emotional Inhibition", 5,
           "безпечне вираження емоцій", ("acceptance", "present_moment", "values")),
    Schema("unrelenting_standards", "Завищені стандарти / гіперкритичність", "Unrelenting Standards", 5,
           "гнучкість, відпочинок, достатність", ("acceptance", "defusion", "values")),
    Schema("punitiveness", "Каральність", "Punitiveness", 5,
           "співчуття, людяність, пропорційність", ("defusion", "self_as_context", "values")),
)

BY_ID = {s.id: s for s in SCHEMAS}
