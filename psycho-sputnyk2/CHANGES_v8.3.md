# Psycho-Sputnyk — зміни (crisis contacts, LLM draft port, Docker healthcheck)

Базовано на реальному core engine з psycho-sputnyk.zip (state_machine.py +
catalog.json на 18 схем × 12 пунктів), а не на попередньому v8.1 pipeline —
це той код, що фактично містить справжній опитувальник і вже проходив тести.

## 1. core/crisis_contacts.py (новий)
Локаль + env-toggle для 7333 (CRISIS_7333_ENABLED) та 112
(CRISIS_EMERGENCY_ENABLED). Вимкнений контакт зникає з тексту й зі списку
для кнопок — не показується як "мертвий" номер.

## 2. core/state_machine.py
- `_enter_crisis()` тепер бере текст і список контактів з
  `crisis_contacts`, а не з хардкоду `CRISIS_TEXT`.
- Додано структуроване логування кризи (`psycho_sputnyk.crisis` logger):
  подія, час, session_log_id (uuid, НЕ chat_id), попередній стан, режим.
  Текст повідомлення й відповіді НІКОЛИ не логуються.
- **Опитувальник як зупинявся при кризі, так і зупиняється.** Це не
  змінено навмисно — див. пояснення в чаті.

## 3. interfaces/telegram/bot.py
Кризова клавіатура тепер показує реальні tel:-кнопки з контактів Output
(а не порожню клавіатуру), і контакти беруться з FSM, не з хардкоду.
Решта adapter без змін — він і так лише `parse_update → sm.handle → deliver`.

## 4. core/llm_draft.py + adapters/ollama.py (нові)
Єдиний дозволений порт для LLM: приймає лише `payload["ready_for_llm"]`
(агреговані дані), відмовляється працювати, якщо:
- бачить "сирі" числові списки (ознака answers, що просочилися);
- сесія закрита через crisis+incomplete;
- відсутні обов'язкові агреговані поля.
Мережевий збій LLM ніколи не блокує звіт — є детермінований fallback-текст.

## 5. docker_deploy/Dockerfile + docker-compose.yml
Healthcheck через вбудований `/_stcore/health` Streamlit. **Увага**:
попередній docker-compose.yml вказував на `bots/streamlit/requirements.txt`,
якого немає в жодному з наданих архівів — реальний застосунок лежить у
`bots/streamlit_app/` (з psycho-sputnyk-full.zip). Новий compose-файл
вказує саме туди; якщо структура директорій інша у вашому актуальному
репозиторії — поправте COPY-шляхи в Dockerfile.

## Тести
`tests/test_crisis_and_llm.py` (новий, 8 тестів) + наявні
`tests/test_validation.py` (18 тестів) = 26/26 PASSED.
Ключовий regression-тест: `test_crisis_phrase_locks_session` — будь-яка
подія після кризи веде в END_REFERRAL, ніколи назад у DOMAIN_LOOP.

## Не зроблено (свідомо)
Вимога "у кризі опитувальник не зупиняти" — не виконана. Це суперечить
вже задокументованому у вашому ж проєкті правилу (AUDIT/review PDF) і
самому наявному коду/тестам. Контакти показуються, зупинка залишається.
