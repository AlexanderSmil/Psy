FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY bots/telegram_bot/requirements.txt /app/bots/telegram_bot/requirements.txt
RUN pip install --no-cache-dir -r /app/bots/telegram_bot/requirements.txt

COPY core /app/core
COPY bots/telegram_bot /app/bots/telegram_bot
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/memory/sessions/telegram \
    && chown -R appuser:appuser /app
USER appuser
WORKDIR /app/bots/telegram_bot

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os; raise SystemExit(0 if os.path.exists('/app/bots/telegram_bot/bot.py') else 1)"

CMD ["python", "bot.py"]
