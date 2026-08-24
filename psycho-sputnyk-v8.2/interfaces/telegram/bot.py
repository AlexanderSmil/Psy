# Thin Telegram adapter. Keep all state/scoring/safety logic in core.engine.
import os,sys
from pathlib import Path
from telegram import Update
from telegram.ext import Application,CommandHandler,MessageHandler,ContextTypes,filters
ROOT=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(ROOT))
from core.engine import PsychoSputnykEngine
from core.crisis import crisis_message
from core.models import AppState
ENGINE=PsychoSputnykEngine(ROOT); SESSIONS={}
def session(uid): return SESSIONS.setdefault(str(uid),ENGINE.new_session(str(uid)))
async def start(update:Update,context:ContextTypes.DEFAULT_TYPE):
 s=session(update.effective_user.id); ENGINE.start(s); await update.message.reply_text('Psycho-Sputnyk v8.1. Це психоедукаційний інструмент, не діагностика. Напишіть «так».')
async def message(update:Update,context:ContextTypes.DEFAULT_TYPE):
 s=session(update.effective_user.id); text=(update.message.text or '').strip()
 if ENGINE.machine.inspect_text(s,text): await update.message.reply_text(crisis_message()); return
 if s.state==AppState.CONSENT: ENGINE.set_consent(s,text.lower() in {'так','yes','y'}); await update.message.reply_text('Safety check: так/ні.'); return
 if s.state==AppState.SAFETY_CHECK:
  ENGINE.safety_check(s,text,text.lower() in {'так','yes','y'}); await update.message.reply_text(crisis_message() if s.state==AppState.CRISIS else 'Готово. Надішліть число 1–6.'); return
 if s.state==AppState.QUESTIONNAIRE:
  try:v=None if text.lower()=='skip' else int(text); assert v is None or 1<=v<=6
  except (ValueError,AssertionError): await update.message.reply_text('Потрібне число 1–6 або skip.'); return
  q=ENGINE.questions[s.question_index]; ENGINE.answer(s,q.id,v); s.question_index+=1
  if s.question_index>=len(ENGINE.questions): ENGINE.finish_questionnaire(s); ENGINE.set_modes(s,{}); ENGINE.calculate(s); ENGINE.finish_act(s); await update.message.reply_text(ENGINE.report(s)); ENGINE.finish(s)
  else: await update.message.reply_text(ENGINE.questions[s.question_index].text)
async def main_async():
 token=os.environ['TELEGRAM_BOT_TOKEN']; app=Application.builder().token(token).build(); app.add_handler(CommandHandler('start',start)); app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,message)); await app.initialize(); await app.start(); await app.updater.start_polling(); await asyncio.Event().wait()
def main():
 import asyncio; asyncio.run(main_async())
if __name__=='__main__':main()
