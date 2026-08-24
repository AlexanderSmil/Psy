# Аудит пакета Psycho-Sputnyk — звіт

Дата аудиту: 2026-08-23
Перевірено 13 завантажених файлів. Нижче — що залишено, що прибрано і чому,
та що досі відсутнє для повної працездатності.

---

## 1. Точні дублікати (видалено)

| Файл | Статус | Причина |
|---|---|---|
| `SKILL1.md` | ❌ видалено | Побайтово ідентичний `SKILL.md` (однаковий MD5-хеш). Залишено лише `SKILL.md` як канонічний. |

## 2. Змістовні дублі — стара версія проти нової (видалено стару)

| Файл | Статус | Причина |
|---|---|---|
| `schema_chatbot_logic.md` | ❌ видалено (застаріла версія) | Ідентичний `chatbot_logic.md` до §6 включно, але **не містить §7 "Опційні модулі"** (щоденник тригерів, трекер звички, легкі техніки, пам'ять між сесіями) — цей розділ додано пізніше й активно посилається на нього `SKILL.md` (правила 6–7) і `techniques.md`. Залишено `chatbot_logic.md` як актуальну, повнішу версію. |
| `schema_therapy_project_instructions.md` | ❌ видалено (застарілий монолітний чернетковий файл) | Це рання версія всього проєкту "одним файлом": короткий опитувальник (по 2 пункти на схему замість 12), без CRISIS_PROTOCOL стейт-машини, без правил 6–7 (межа "пояснення vs проведення" для IFS/imagery rescripting/chair work, правило про пам'ять між сесіями). Увесь корисний зміст цього файлу вже перекрито й розширено парою `overview.md` + `questionnaire.md` + `chatbot_logic.md`, на які й посилається актуальний `SKILL.md`. Тримати обидві версії поруч — джерело розсинхронізації (наприклад, хтось відредагує лише один опис дисклеймера). |

## 3. Відновлені reference-файли (яких бракувало як окремих файлів)

`SKILL.md` явно посилається на `references/overview.md` і
`references/questionnaire.md`, але ці два файли не були завантажені як
окремі документи — їх зміст існував лише в проєктному контексті. Я
виділив цей текст у власні файли, щоб структура `skill/`, яку описує сам
`SKILL.md`, реально існувала на диску:

- `skill/references/overview.md` — роль, етика, теорія, шаблон звіту (§1–7).
- `skill/references/questionnaire.md` — повний банк 216 пунктів (18 схем × 12), реверсивні пункти, формули підрахунку.

## 4. Файли без змін (актуальні, залишені як є)

- `SKILL.md` — канонічний skill-файл, 7 правил, посилання на всі reference/template/script.
- `skill/references/chatbot_logic.md` — стейт-машина + CRISIS_PROTOCOL + §7 опційні модулі.
- `skill/references/techniques.md` — легкі self-help техніки + чітка межа "пояснення, не проведення" для IFS/imagery rescripting/chair work/EMDR.
- `skill/templates/habit_tracker.md`, `skill/templates/trigger_diary.md` — шаблони без проблем.
- `skill/scripts/habit_counter.py` — синтаксично коректний, без мережевих викликів, без прихованої телеметрії (перевірено).
- `streamlit_app/core/models.py`, `schema_catalog.py`, `scoring.py` — синтаксично коректні, логіка scoring (інверсія реверсивних пунктів, пороги 4.0/4.7) відповідає формулам з `questionnaire.md`.
- `streamlit_app/README.md` — опис архітектури Streamlit-версії.

## 5. Критична прогалина — Streamlit-застосунок НЕ запуститься

`streamlit_app/app.py` імпортує 5 модулів, яких серед завантажених
файлів не було:

```python
from core.act import build_act_plan
from core.crisis import crisis_message, detect_crisis
from core.knowledge import KnowledgeBase
from core.questionnaire import load_questions
from core.report import build_report
```

Тобто `app.py` посилається на `core/act.py`, `core/crisis.py`,
`core/knowledge.py`, `core/questionnaire.py`, `core/report.py` — жодного
з них немає в пакеті. Синтаксично `app.py` коректний, але **запустити
`streamlit run app.py` зараз неможливо** — впаде на `ImportError` уже на
кроці імпортів.

Також відсутні: `knowledge/questionnaire-r.md` (чи `data/questionnaire.json`)
і сама `data/knowledge.sqlite3` (створюється автоматично, тому не критично).

**Це не входило в обсяг цього аудиту** (ви просили прибрати дублі й
навести лад у наявному, а не дописати відсутню логіку) — тому я не
вигадував ці 5 модулів "навмання". Якщо потрібно — можу окремо
спроєктувати й написати `act.py` / `crisis.py` / `knowledge.py` /
`questionnaire.py` / `report.py` на основі вже наявних
`chatbot_logic.md` (CRISIS_PROTOCOL, §4), `scoring.py` (детермінований
підрахунок) і `references/questionnaire.md` (банк питань) — скажіть, і
візьмусь.

## 6. Поза межами цього пакета (згадувались у контексті, файлів немає)

У попередніх повідомленнях проєкту згадувались: `act-flexibility.md`,
`questionnaire-r.md`, Telegram-бот (`bot.py`, `data.py`),
`docker-compose.yml`, `Modelfile`, `system-full.txt`,
`auto-summary.py`, `pattern-analysis.py`. Жодного з цих файлів у
поточному завантаженні не було — їх не можу перевірити чи включити.
Якщо вони існують окремо, завантажте — включу в наступний прохід аудиту.

## 7. Підсумкова структура пакета

```
psycho-sputnyk/
├── AUDIT_REPORT.md              ← цей звіт
├── skill/
│   ├── SKILL.md
│   ├── references/
│   │   ├── overview.md
│   │   ├── questionnaire.md
│   │   ├── chatbot_logic.md
│   │   └── techniques.md
│   ├── templates/
│   │   ├── habit_tracker.md
│   │   └── trigger_diary.md
│   └── scripts/
│       └── habit_counter.py
└── streamlit_app/
    ├── README.md
    ├── app.py                   ← потребує 5 відсутніх core-модулів (див. §5)
    └── core/
        ├── __init__.py
        ├── models.py
        ├── schema_catalog.py
        └── scoring.py
```

Прибрано з активного пакета: `SKILL1.md`, `schema_chatbot_logic.md`,
`schema_therapy_project_instructions.md` (3 файли — точні або
змістовні дублі/застарілі версії).

---

## Оновлення (наступний прохід)

### 1. `questionnaire.md` → `questionnaire.json` (1:1, автоматично)

Додано `scripts/build_questionnaire_json.py` — парсить канонічний
`skill/references/questionnaire.md` і генерує JSON. **Це не ручний
передрук**: питання, `schema_id` (узгоджені з `core/schema_catalog.py`),
номер домену й прапорець `reverse` виводяться безпосередньо з Markdown.
Якщо хтось відредагує `questionnaire.md` — досить перезапустити скрипт,
і JSON у Streamlit (`streamlit_app/data/questionnaire.json`) та
Telegram-боті (`bots/telegram_bot/data/questionnaire.json`) знову
синхронізується з єдиним джерелом правди.

Вбудована валідація перевіряє: рівно 216 пунктів, усі 18 схем присутні,
у кожній схемі рівно 12 пунктів і рівно 1 реверсивний — прогнано,
пройшло без помилок.

Також додано `streamlit_app/core/questionnaire.py` (`load_questions()`)
— це закриває **одну з п'яти** відсутніх залежностей `app.py`,
задокументованих у попередньому проході аудиту. Залишаються відсутніми:
`core/act.py`, `core/crisis.py`, `core/knowledge.py`, `core/report.py`
— `streamlit run app.py` досі впаде на імпорті, доки їх не буде
написано (за потреби — окремим запитом).

### 2. Повний Telegram-бот (`bots/telegram_bot/`) — без заглушок

Реалізовано реальну стейт-машину на `python-telegram-bot==21.6`
(`ConversationHandler`), 1:1 із `chatbot_logic.md`:

- `CONSENT` → `SAFETY_CHECK` (2 питання) → `DOMAIN_LOOP` (216 пунктів
  по одному, інлайн-кнопки 1–6 + «Пропустити») → `DOMAIN_SUMMARY_SOFT`
  при переході між 5 доменами → `MODE_SCREENING` (12 пунктів) →
  детермінований `SCORING` (`data.py`, без LLM) → `REPORT_GENERATION` →
  `CLOSING`.
- **`CRISIS_MONITOR`** зареєстрований в окремій групі хендлерів
  (`group=-1`) з вищим пріоритетом за саму стейт-машину — перевіряє
  кожне текстове повідомлення незалежно від поточного стану опитування
  і при спрацюванні миттєво зупиняє анкету через `ApplicationHandlerStop`
  (не просто "повертає інший стан" — фізично блокує подальшу обробку
  цього повідомлення стейт-машиною).
- `/stop` — дострокове завершення з частковим звітом (позначається як
  неповний).
- `data.py` — самодостатній модуль: метадані 18 схем, 12 пунктів
  режимів, тригер-фрази кризи, детермінований скоринг (інверсія
  реверсивних пунктів, пороги 4.0/4.7, топ-5, значущі домени).

**Перевірено реальним прогоном** (не лише `py_compile`): симуляція
повного проходження ботом 216 + 12 відповідей через мок-об'єкти
Telegram API підтвердила коректні переходи станів на кожному кроці,
успішну генерацію звіту з усіма очікуваними секціями, і — окремо —
що `CRISIS_MONITOR` дійсно перериває обробку на фразі "хочу померти,
вже написав записку" (не пропускає) і не реагує на нейтральний текст.

**Відоме обмеження (документовано в `bots/telegram_bot/README.md`):**
сесія зберігається лише в пам'яті процесу — без `PicklePersistence`
чи БД перезапуск бота скидає незавершені анкети користувачів. Для
production потрібно підключити персистентність.

## Реалізація v8.1.1 — наступний прохід

Додано канонічний shared `core/` у корені проєкту. Streamlit і Telegram
використовують одну модель `AppState`, кризовий safety gate, scoring,
questionnaire parser та LLM port; окремих дубльованих `streamlit_app/core`
більше немає.

Telegram отримав `/situation`, окрему state machine для розбору ситуації,
конфігураційні перемикачі 7333/112, persistence сесій та безпечний
опційний Ollama adapter. LLM не бере участі у scoring і не замінює
crisis detector.

Для Streamlit додано реальний `core/` набір модулів, відсутній у попередньому
пакеті, та Docker healthcheck через `/_stcore/health`.
