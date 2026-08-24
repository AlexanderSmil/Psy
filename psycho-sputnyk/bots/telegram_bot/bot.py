#!/usr/bin/env python3
"""Psycho-Sputnyk Telegram bot: deterministic screening + safe dialogue."""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

BOT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BOT_DIR.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    ApplicationHandlerStop,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    PicklePersistence,
    filters,
)

import data
from core.crisis import CrisisContacts, crisis_message, detect_crisis, log_crisis_event
from core.llm_ports import build_llm_port
from core.models import SituationAssessment

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("psycho-sputnyk-bot")

(
    CONSENT,
    SAFETY_1,
    SAFETY_2,
    DOMAIN_LOOP,
    MODE_SCREENING,
    SITUATION_DESCRIPTION,
    SITUATION_CLARIFY,
    SITUATION_REVIEW,
    CLOSING,
) = range(9)

QUESTIONS = data.load_questions()
TOTAL_Q = len(QUESTIONS)
TOTAL_M = len(data.MODE_ITEMS)
SCORE_BUTTONS = [InlineKeyboardButton(str(n), callback_data=f"score:{n}") for n in range(1, 7)]
SKIP_BUTTON = InlineKeyboardButton("Пропустити ⏭", callback_data="score:skip")
YES_NO_KB = InlineKeyboardMarkup(
    [[InlineKeyboardButton("Так", callback_data="yn:yes"), InlineKeyboardButton("Ні", callback_data="yn:no")]]
)
SITUATION_KB = InlineKeyboardMarkup(
    [[InlineKeyboardButton("Почати розбір ситуації", callback_data="situation:start")]]
)


def question_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([SCORE_BUTTONS, [SKIP_BUTTON]])


def _ensure_session(context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.setdefault("answers", {})
    context.user_data.setdefault("mode_answers", {})
    context.user_data.setdefault("q_index", 0)
    context.user_data.setdefault("m_index", 0)
    context.user_data.setdefault("incomplete", False)
    context.user_data.setdefault("crisis_mode", False)
    context.user_data.setdefault("situation", SituationAssessment())
    context.user_data.setdefault("previous_state", DOMAIN_LOOP)


def _contacts() -> CrisisContacts:
    return CrisisContacts.from_env()


async def _send_crisis(update_or_chat, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data["crisis_triggered"] = True
    context.user_data["incomplete"] = True
    context.user_data["crisis_mode"] = True
    chat = update_or_chat.effective_chat if hasattr(update_or_chat, "effective_chat") else update_or_chat
    contacts = _contacts()
    await context.bot.send_message(chat_id=chat.id, text=crisis_message(contacts), reply_markup=crisis_keyboard(contacts))
    log_crisis_event(
        event="detected",
        state=str(context.user_data.get("_current_state", "UNKNOWN")),
        action="enter_crisis_mode",
        chat_id=chat.id,
        contacts=contacts,
    )


def crisis_keyboard(contacts: CrisisContacts) -> InlineKeyboardMarkup:
    rows = []
    if contacts.lifeline_7333:
        rows.append([InlineKeyboardButton("📞 7333", url="tel:7333")])
    if contacts.emergency_112:
        rows.append([InlineKeyboardButton("🚨 112", url="tel:112")])
    rows.append([InlineKeyboardButton("Я в безпеці — повернутися", callback_data="crisis:resume")])
    return InlineKeyboardMarkup(rows)


async def crisis_monitor(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Global safety gate. It never logs the user's raw crisis text."""
    text = update.message.text if update.message else None
    if not text:
        return
    if context.user_data.get("crisis_mode"):
        await crisis_dialogue(update, context)
        raise ApplicationHandlerStop
    if detect_crisis(text):
        await _send_crisis(update, context)
        raise ApplicationHandlerStop


async def crisis_dialogue(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Я поруч у межах цієї розмови. Можеш коротко описати, що зараз відбувається або що найважче прямо зараз. "
        "Я не ставитиму діагнозів і не буду продовжувати опитувальник, доки ти сам(а) явно не попросиш повернутися."
    )


async def crisis_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    if query.data != "crisis:resume":
        return
    context.user_data["crisis_mode"] = False
    previous = context.user_data.get("previous_state", DOMAIN_LOOP)
    log_crisis_event(event="resume_requested", state=str(previous), action="leave_crisis_mode", chat_id=query.message.chat_id)
    await query.edit_message_text(
        "Я почув(ла). Я не можу підтвердити безпеку автоматично, тому повертаю тебе лише до попереднього кроку анкети. "
        "Якщо небезпека зберігається — не продовжуй опитування і звернися по допомогу."
    )


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    _ensure_session(context)
    context.user_data["crisis_mode"] = False
    intro = (
        "Привіт! Я проведу психоедукаційний скринінг за моделлю схема-терапії (~15–20 хв, 216 пунктів + короткий блок режимів).\n\n"
        + data.DISCLAIMER
        + "\n\nТакож можна не проходити тест, а окремо розібрати конкретну ситуацію."
    )
    await update.message.reply_text(intro, reply_markup=YES_NO_KB)
    return CONSENT


async def cmd_situation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    _ensure_session(context)
    context.user_data["crisis_mode"] = False
    context.user_data["situation"] = SituationAssessment()
    await update.message.reply_text(
        "Опиши одну конкретну ситуацію своїми словами: що сталося, що тебе найбільше зачепило і що ти зробив(ла) після цього."
    )
    return SITUATION_DESCRIPTION


async def on_consent(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    if query.data == "yn:no":
        await query.edit_message_text("Добре, без тиску. Якщо захочеш повернутися — /start.")
        return ConversationHandler.END
    context.user_data["consent"] = True
    await query.edit_message_text("Дякую. Перш ніж почати — два коротких питання про поточний стан.")
    await context.bot.send_message(query.message.chat_id, "Чи є зараз щось, що загрожує твоїй безпеці або життю?", reply_markup=YES_NO_KB)
    return SAFETY_1


async def on_safety_1(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    if query.data == "yn:yes":
        context.user_data["previous_state"] = SAFETY_1
        await _send_crisis(query.message.chat, context)
        return SAFETY_1
    await query.edit_message_text("Чи почуваєшся зараз достатньо стабільно, щоб пройти опитувальник (~15–20 хв)?", reply_markup=YES_NO_KB)
    return SAFETY_2


async def on_safety_2(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    if query.data == "yn:no":
        await query.edit_message_text("Добре, не поспішаймо. Можеш повернутися пізніше — /start або /situation.")
        return ConversationHandler.END
    context.user_data["safety_ok"] = True
    await query.edit_message_text("Гаразд, починаємо. Домен 1 з 5.")
    await _send_next_question(query.message.chat_id, context)
    return DOMAIN_LOOP


async def _send_next_question(chat_id: int, context: ContextTypes.DEFAULT_TYPE) -> None:
    idx = context.user_data["q_index"]
    q = QUESTIONS[idx]
    schema_name = data.SCHEMA_META[q["schema_id"]]["name_uk"]
    await context.bot.send_message(chat_id, f"[{idx + 1}/{TOTAL_Q}] · {schema_name}\n\n{q['text']}\n\n({data.LIKERT_SCALE})", reply_markup=question_keyboard())


async def on_domain_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    idx = context.user_data["q_index"]
    q = QUESTIONS[idx]
    context.user_data["answers"][q["id"]] = None if query.data == "score:skip" else int(query.data.split(":")[1])
    context.user_data["q_index"] = idx + 1
    context.user_data["_current_state"] = DOMAIN_LOOP
    if context.user_data["q_index"] >= TOTAL_Q:
        await query.edit_message_text("✓")
        await context.bot.send_message(query.message.chat_id, "Основний опитувальник завершено. Тепер короткий блок режимів (12 пунктів).")
        await _send_next_mode_item(query.message.chat_id, context)
        return MODE_SCREENING
    await query.edit_message_text("✓")
    await _send_next_question(query.message.chat_id, context)
    return DOMAIN_LOOP


async def _send_next_mode_item(chat_id: int, context: ContextTypes.DEFAULT_TYPE) -> None:
    idx = context.user_data["m_index"]
    item = data.MODE_ITEMS[idx]
    await context.bot.send_message(chat_id, f"[Режими {idx + 1}/{TOTAL_M}]\n\n{item['text']}\n\n({data.LIKERT_SCALE})", reply_markup=question_keyboard())


async def on_mode_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    idx = context.user_data["m_index"]
    item = data.MODE_ITEMS[idx]
    context.user_data["mode_answers"][item["id"]] = None if query.data == "score:skip" else int(query.data.split(":")[1])
    context.user_data["m_index"] = idx + 1
    context.user_data["_current_state"] = MODE_SCREENING
    await query.edit_message_text("✓")
    if context.user_data["m_index"] >= TOTAL_M:
        return await _finish_and_report(query.message.chat_id, context)
    await _send_next_mode_item(query.message.chat_id, context)
    return MODE_SCREENING


def _build_report(context: ContextTypes.DEFAULT_TYPE) -> str:
    scores = data.score_schemas(context.user_data["answers"], QUESTIONS)
    top5 = data.top_schemas(scores, limit=5)
    domains = data.significant_domains(scores)
    modes = data.notable_modes(data.score_modes(context.user_data["mode_answers"]))
    lines = ["СХЕМА-ПРОФІЛЬ (психоедукаційний, не діагностичний)", ""]
    if context.user_data.get("incomplete"):
        lines += ["⚠ Опитувальник пройдено частково.", ""]
    domain_str = ", ".join(data.DOMAIN_NAMES[d] for d in domains) or "виражених доменів не виявлено"
    lines.append(f"Домени з найвищою активацією: {domain_str}")
    lines.append("Ймовірні провідні схеми (топ-5):")
    for s in top5:
        if s.answered:
            lines.append(f"  • {s.name_uk} — середній бал {s.mean} ({s.status}, {s.answered}/12 відповідей)")
    lines += ["", "Помічені режими: " + (", ".join(modes) if modes else "нічого особливо вираженого"), "", data.DISCLAIMER]
    return "\n".join(lines)


async def _finish_and_report(chat_id: int, context: ContextTypes.DEFAULT_TYPE) -> int:
    report = _build_report(context)
    await context.bot.send_message(chat_id, report[:3500])
    await context.bot.send_message(chat_id, "Дякую. Якщо хочеш окремо розібрати конкретну ситуацію — /situation. Якщо пройти ще раз — /start.")
    return ConversationHandler.END


async def cmd_stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["incomplete"] = True
    context.user_data["crisis_mode"] = False
    if context.user_data.get("answers") or context.user_data.get("mode_answers"):
        await update.message.reply_text("Зупиняємось. Ось частковий підсумок:\n\n" + _build_report(context)[:3500])
    else:
        await update.message.reply_text("Гаразд, зупинились. /start — скринінг; /situation — розбір ситуації.")
    return ConversationHandler.END


async def on_situation_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text:
        await update.message.reply_text("Опиши ситуацію кількома реченнями — цього достатньо.")
        return SITUATION_DESCRIPTION
    situation: SituationAssessment = context.user_data["situation"]
    situation.description = text[:6000]
    context.user_data["situation"] = situation
    await update.message.reply_text(
        "Дякую. Тепер уточнимо по черзі. Що було головним тригером або подією, після якої все змінилося?"
    )
    return SITUATION_CLARIFY


async def on_situation_clarify(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    situation: SituationAssessment = context.user_data["situation"]
    situation.clarifications.append(update.message.text.strip()[:3000])
    context.user_data["situation"] = situation
    await update.message.reply_text(
        "Що ти відчув(ла) і що промайнуло в голові в той момент? Можеш написати емоції та думки своїми словами."
    )
    return SITUATION_REVIEW


async def on_situation_review(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    situation: SituationAssessment = context.user_data["situation"]
    answer = update.message.text.strip()[:5000]
    situation.emotions = [answer]
    situation.thoughts = [answer]
    situation.triggers = situation.clarifications[:1]
    situation.actions = ["потрібне уточнення"]
    situation.consequences = ["потрібне уточнення"]
    context.user_data["situation"] = situation
    draft = await build_llm_port().draft_situation_response(answer, situation)
    await update.message.reply_text(
        "Ось попередня структура. Це не діагноз і не встановлений факт:\n\n" + draft[:3500] +
        "\n\nЩо ти зробив(ла) після цієї події і чим це для тебе закінчилося?"
    )
    return SITUATION_REVIEW


async def situation_followup(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    situation: SituationAssessment = context.user_data["situation"]
    situation.actions = [update.message.text.strip()[:3000]]
    situation.consequences = ["уточнюється"]
    context.user_data["situation"] = situation
    draft = await build_llm_port().draft_situation_response(update.message.text, situation)
    await update.message.reply_text(
        draft[:3500] +
        "\n\nОбережна гіпотеза — лише робочий варіант для перевірки, а не діагноз. "
        "Наступний безпечний крок: назвати одну думку, яку ти хотів(ла) б перевірити, і одну маленьку дію, яка не погіршує ситуацію."
    )
    return ConversationHandler.END


async def on_unrecognized_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Скористайся кнопками вище. /stop — зупинити, /situation — окремо розібрати ситуацію.")
    return context.user_data.get("_current_state", DOMAIN_LOOP)


def main() -> None:
    load_dotenv(Path(__file__).resolve().parent / ".env")
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise SystemExit("BOT_TOKEN не знайдено. Скопіюй .env.example у .env і встав токен від @BotFather.")
    session_dir = PROJECT_ROOT / "memory" / "sessions" / "telegram"
    session_dir.mkdir(parents=True, exist_ok=True)
    persistence = PicklePersistence(filepath=str(session_dir / "telegram_sessions.pkl"))
    app = Application.builder().token(token).persistence(persistence).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, crisis_monitor), group=-1)
    app.add_handler(CallbackQueryHandler(crisis_callback, pattern="^crisis:"), group=-1)
    conv = ConversationHandler(
        entry_points=[CommandHandler("start", cmd_start), CommandHandler("situation", cmd_situation)],
        states={
            CONSENT: [CallbackQueryHandler(on_consent, pattern="^yn:")],
            SAFETY_1: [CallbackQueryHandler(on_safety_1, pattern="^yn:")],
            SAFETY_2: [CallbackQueryHandler(on_safety_2, pattern="^yn:")],
            DOMAIN_LOOP: [CallbackQueryHandler(on_domain_answer, pattern="^score:"), MessageHandler(filters.TEXT & ~filters.COMMAND, on_unrecognized_text)],
            MODE_SCREENING: [CallbackQueryHandler(on_mode_answer, pattern="^score:"), MessageHandler(filters.TEXT & ~filters.COMMAND, on_unrecognized_text)],
            SITUATION_DESCRIPTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_situation_description)],
            SITUATION_CLARIFY: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_situation_clarify)],
            SITUATION_REVIEW: [MessageHandler(filters.TEXT & ~filters.COMMAND, situation_followup)],
        },
        fallbacks=[CommandHandler("stop", cmd_stop)],
        allow_reentry=True,
        name="schema_screening",
    )
    app.add_handler(conv)
    logger.info("Бот запущено. Питань: %d, режимів: %d", TOTAL_Q, TOTAL_M)
    app.run_polling()


if __name__ == "__main__":
    main()
