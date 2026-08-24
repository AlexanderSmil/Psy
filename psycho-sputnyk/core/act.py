from __future__ import annotations

from dataclasses import asdict

from .models import ActResult

ACT_PROCESSES = {
    "acceptance": ("Прийняття", "готовність дати складному досвіду бути присутнім без боротьби за його негайне усунення"),
    "defusion": ("Когнітивна дефузія", "помічати думки як думки, а не як автоматичні факти або накази"),
    "present_moment": ("Контакт із теперішнім", "гнучко повертати увагу до того, що відбувається зараз"),
    "self_as_context": ("Я-контекст", "помічати досвід із ширшої перспективи, не зводячи себе до однієї думки чи ролі"),
    "values": ("Цінності", "визначати обраний напрям життя, а не лише цілі уникнення"),
    "committed_action": ("Віддана дія", "робити посильний крок у напрямку цінностей навіть за наявності дискомфорту"),
}

PRACTICES = {
    "acceptance": "Назви відчуття, емоцію і те, що ти робиш, щоб її уникнути. Запитай: «Чи можу я дати цьому бути тут ще 30 секунд?»",
    "defusion": "Додай до думки префікс: «Я помічаю думку, що…». Не сперечайся з нею; перевір, чи потрібно діяти за нею.",
    "present_moment": "30 секунд: назви 3 речі, які бачиш; 2 звуки; 1 тілесне відчуття. Потім повернись до поточного завдання.",
    "self_as_context": "Сформулюй: «Я зараз помічаю думку/емоцію/роль…». Це досвід, який я маю, а не повний опис того, ким я є.",
    "values": "Вибери одну якість, якою хочеш керуватися сьогодні: турбота, чесність, сміливість, розвиток, близькість тощо.",
    "committed_action": "Визнач одну дію до 10 хвилин, яка наближає до обраної цінності. Вона має бути конкретною і виконуваною сьогодні.",
}


def build_act_plan(top_schema_ids: list[str], schema_map) -> list[ActResult]:
    counts = {key: 0 for key in ACT_PROCESSES}
    for schema_id in top_schema_ids:
        schema = schema_map.get(schema_id)
        if not schema:
            continue
        for process in schema.act_targets:
            counts[process] += 1

    ranked = sorted(counts.items(), key=lambda item: item[1], reverse=True)
    max_count = max((count for _, count in ranked), default=0)

    results = []
    for process, count in ranked[:3]:
        label, interpretation = ACT_PROCESSES[process]
        score = round(count / max_count, 3) if max_count else 0.0
        results.append(
            ActResult(
                process=process,
                label_uk=label,
                score=score,
                interpretation=interpretation,
                suggested_practice=PRACTICES[process],
            )
        )
    return results


def as_dict(results: list[ActResult]):
    return [asdict(item) for item in results]
