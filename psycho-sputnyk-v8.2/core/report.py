from __future__ import annotations

from .models import Schema


def build_report(scores, schemas, act_results, completed: bool, crisis: bool) -> str:
    if crisis:
        return (
            "# Результат\n\n"
            "Опитування було зупинено через спрацювання safety-протоколу. "
            "Схема- та ACT-інтерпретація в цій ситуації не формується."
        )

    ranked = sorted(
        scores.items(),
        key=lambda x: float(x[1]["mean"]),
        reverse=True,
    )

    lines = [
        "# Психоедукаційний звіт",
        "",
        "> Це орієнтовний самозвіт, а не клінічна діагностика. "
        "Результати не встановлюють розлад або діагноз.",
        "",
        f"**Статус:** {'повний' if completed else 'частковий'}",
        "",
        "## Провідні схеми",
    ]

    for schema_id, data in ranked[:5]:
        schema = next(s for s in schemas if s.id == schema_id)
        lines.append(
            f"- **{schema.name_uk}** — середній бал {data['mean']:.2f}; "
            f"{data['status']}; відповідей {data['answered']}."
        )

    lines += ["", "## ACT-напрямки"]
    if act_results:
        for item in act_results:
            lines.append(
                f"- **{item.label_uk}** — {item.interpretation}. "
                f"Практика: {item.suggested_practice}"
            )
    else:
        lines.append("- Недостатньо даних для персоналізації ACT-напрямку.")

    lines += [
        "",
        "## Важливе обмеження",
        "Високий бал означає лише більшу вираженість відповідей у цьому "
        "самозвіті. Він не доводить наявність схеми як клінічного діагнозу.",
    ]
    return "\n".join(lines)
