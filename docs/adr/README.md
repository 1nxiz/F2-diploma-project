# Architecture Decision Records

Журнал архітектурних рішень за шаблоном Michael Nygard (Title, Status, Context, Alternatives, Decision, Consequences).

| ID | Рішення | Статус | Дата |
| --- | --- | --- | --- |
| [ADR-001](0001-choice-of-technology.md) | Механізм запобігання подвійному бронюванню: PostgreSQL `EXCLUDE USING gist` + Redis hold | Approved | 11.11.2026 |
| [ADR-002](0002-bonus-wallet-model.md) | Модель бонусного рахунку: баланс з `CHECK` + журнал транзакцій з `UNIQUE` | Approved | 11.11.2026 |
| [ADR-003](0003-allocation-optimizer.md) | Алгоритм підбору місць Smart Booking Assistant: фільтр hard-обмежень, зважена оцінка, жадібний пошук груп у графі сусідства | Approved | 26.11.2026 |
| [ADR-004](0004-llm-isolation.md) | Ізоляція LLM: Structured Output + детермінована перевірка обмежень | Approved | 26.11.2026 |
| [ADR-005](0005-modular-monolith.md) | Модульний моноліт + окремий Scheduler Worker | Approved | 10.12.2026 |
| [ADR-006](0006-idempotency-keys.md) | Ідемпотентність мутацій: `Idempotency-Key` у Redis, TTL 24 год | Approved | 10.12.2026 |
