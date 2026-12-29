# Логічна модель даних · S1–S3.2

[Контракт 2.1](../docs/CONTRACTS.md) · [Сценарії](../docs/SCENARIOS.md) · [Інструкція модуля](README.md)

## Каталог

| Сутність | Ключ | Поля та зв'язки |
|---|---|---|
| scenarios | id | title, event, budget |
| windows | scenario_id, number | FK scenarios |
| staff | scenario_id, id | name, position |
| capacity | scenario_id, staff_id, window | hours; FK staff, windows |
| tasks | scenario_id, id | title, area, hours, cost, due, priority, position; FK windows |
| eligibility | scenario_id, task_id, staff_id | candidate_order; FK tasks, staff; унікальний порядок для завдання |

Порядок staff, tasks та eligibility зберігається явно. Години та витрати невід'ємні. Каталог завантажується ідемпотентно. JSON week-01 відповідає формату get_scenario; ключі capacity у JSON є рядками.

## Стан спроби

| Сутність | Ключ | Поля |
|---|---|---|
| runs | run_id UUID | scenario_snapshot JSONB, rules_version, revision, status, created_at |
| plans | run_id, plan_id | повний JSONB плану з assignments, metrics, notes |
| dialogue | run_id | negotiation, working_plan, pending |
| turns | run_id, turn_id | input, replies, dialogue_state, candidate, revision |
| messages | run_id, seq | turn_id, author, recipient, text, created_at, kind, offer_id |
| recommendations | run_id, role | plan_id, reason, updated_at |
| recommendation_history | run_id, revision | role, plan_id, reason, updated_at |
| decisions | run_id | plan_id, reason, approved_by, approved_at, metrics |

Усі дочірні записи посилаються на спробу; рекомендації та рішення посилаються на план тієї самої спроби. Окремий ключ decisions.run_id гарантує не більше одного рішення.

## Незмінність і транзакції

create_run копіює повний каталог у scenario_snapshot і зберігає перевірені A/B в одній транзакції. Подальші читання та перевірки використовують тільки цей знімок, а не актуальний каталог. Зміни каталогу не впливають на старі спроби. C створюється лише після погодженого завершення переговорів.

Запис спільної зміни блокує рядок runs (SELECT FOR UPDATE), перевіряє права, revision, status та ресурси; зміни і збільшення revision атомарні. Повтор turn_id з тим самим введенням після перевірки прав повертає поточний діалог до перевірки revision. Інший зміст відхиляється. Approved забороняє подальші записи. Приватні messages не включаються в get_run.

## Доповнення S3.1 · Знімок та показники

- У каталозі три сценарії. Для кожного завдання строк посилається на вікно свого сценарію. У week-01 лише вікно 1. У grant-01 та course-01 потрібно по два ліміти на кожного виконавця.
- У `metrics.hours` ключі — ID працівника й рядковий номер вікна. У `groups` зберігаються `total` та `ontime` для кожної обов’язкової групи. Числові приклади й формат `rules_version` наведено у [контракті](../docs/CONTRACTS.md). Нулі не пропускати.
- Міграція не змінює знімків S2. Прогнати повторне завантаження та перевірити, що старі спроби зберегли каталог і A/B.

## Доповнення S3.2 · Чернетка й зафіксований план

Цільова модель для майбутньої міграції. Реалізувати її окремим PR у папці mcp_db.

| Дані | Ключ та інваріант |
|---|---|
| runs.mode | Незмінний `standard` або `human_first`. Старі спроби отримують `standard` |
| manual_drafts | Один рядок на run_id до фіксації. Джерело blank, A або B, список призначень, draft_revision і час зміни. Відсутній рядок до першого запису означає порожній список і версію 0 |
| plans | Розширити обмеження ID на A, B, C, D для чинної БД та нової інсталяції. Зберегти унікальність пари run_id і plan_id. При створенні дозволені тільки A/B |
| Походження D | У записі D окремо від payload зберігати джерело, час фіксації та номер зафіксованої чернетки. Для human_first джерело тільки blank |
| Стан для клієнта | Визначати fixed за наявністю D, інакше pending. Плани видимі за standard або за наявності D. Для approved без D редагування також закрите |

При збереженні й фіксації блокувати рядок спроби, перевіряти роль head, стан open, відсутність D, очікувані revision і draft_revision. Збереження змінює тільки чернетку та її версію. Фіксація перевіряє непорожні призначення кандидата за останньою чернеткою й незалежно обчислені показники за знімком. Записати D із походженням, прибрати редаговану копію, додати подію і збільшити спільну revision на 1 в одній транзакції. За відмови відкотити весь запис. Читання має бачити узгоджений знімок до або після транзакції.

У `create_run` та `get_run` ніколи не віддавати чернетку. У `human_first` до фіксації не видавати і A/B, їхні підсумки чи пояснення. Для приватного читання використовувати `get_manual_draft`. Після перезапуску відновлювати режим, видимість і версії з БД. Перевірки описано в [T25–T32](../docs/ACCEPTANCE.md).
