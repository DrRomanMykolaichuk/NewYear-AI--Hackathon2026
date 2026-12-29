# S1 · Логічна модель даних

Джерела: [контракт 2.0](../docs/CONTRACTS.md), [сценарії](../docs/SCENARIOS.md).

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

Запис блокує рядок runs (SELECT FOR UPDATE), перевіряє права, revision, status та ресурси; зміни і збільшення revision атомарні. Повтор turn_id з тим самим введенням після перевірки прав повертає поточний діалог до перевірки revision. Інший зміст відхиляється. Approved забороняє подальші записи. Приватні messages не включаються в get_run.

## Питання до узгодження

- Підтвердити з agents точний формат вкладених metrics.hours та groups і значення rules_version.
- Підтвердити з web відображення нулів, late та deferred.
- Назва та event контрольного сценарію сформульовані для каталогу; числові дані та порядок взяті зі специфікації.

Це логічний проєкт S1, не розгорнута база. Фізична схема та MCP реалізуються у S2 і наступних спринтах.
