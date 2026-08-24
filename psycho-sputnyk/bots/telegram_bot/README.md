# Psycho-Sputnyk — Telegram-бот v8.1.1

Бот поєднує детермінований скринінг і окремий безпечний режим розбору ситуації.

## Режими

- `/start` — CONSENT → SAFETY_CHECK → 216 пунктів → 12 режимів → детермінований звіт.
- `/situation` — опис ситуації → уточнення → структура тригерів/емоцій/думок/дій/наслідків → обережний психоедукаційний драфт → 1–2 безпечні наступні кроки.
- `/stop` — зупинка поточної сесії.

LLM не бере участі у scoring і не визначає кризу. Safety gate виконується до LLM.
За замовчуванням LLM вимкнений; у такому разі працює детермінований fallback. Для локального Ollama: `LLM_DRAFT_ENABLED=1`.

## Кризовий протокол

Кожне текстове повідомлення проходить через `core.crisis.detect_crisis` до звичайної state machine. При тригері:

- опитувальник призупиняється;
- показуються доступні контакти 7333 і 112;
- бот переходить у безпечний режим розмови;
- сирий текст кризового повідомлення не пишеться в лог;
- повернення до анкети можливе лише після явної дії користувача.

Доступність контактів керується:

```text
CRISIS_7333_ENABLED=1
CRISIS_112_ENABLED=1
```

## Persistence

Сесії зберігаються у `memory/sessions/telegram/telegram_sessions.pkl`. Це містить `context.user_data`, тому каталог слід вважати чутливим і захищати правами доступу. Для production бажано перейти на окреме зашифроване сховище з контрольованим retention.

## Docker

```bash
cp .env.example .env
# встановити BOT_TOKEN

docker compose -f telegram/docker-compose.bot.yml up -d --build
docker logs -f psycho-telegram-bot
```

Або:

```bash
docker compose --profile bot up -d --build
docker compose --profile full up -d --build
```

`questionnaire.json` монтується read-only, тому його можна оновлювати на хості без rebuild.
