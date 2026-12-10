# Протокол роботи з ШІ (AI Insights / AI Disclosure), ЛР №6

Документ фіксує використання генеративного ШІ під час виконання ЛР №6 «Проєктування та документування даних, міжсервісних контрактів та алгоритмів критичних вузлів». Для кожного завдання наведено первинну версію артефакту, звіт ШІ-аудитора та опис рефакторингу.

| Параметр | Значення |
| --- | --- |
| Інструмент | Claude (Anthropic), агентний режим з доступом до репозиторію |
| Ролі ШІ | Data Layer Reviewer, API Reviewer (API Gatekeeper), Algorithm & Flowchart Auditor, Data & Logic Gatekeeper — промпти з методичних вказівок ЛР №6 |
| Відповідальність | Рішення про прийняття змін і зміст пояснювальної записки — автор роботи |
| Обмеження | Аудит виконано тією самою моделлю, що допомагала з чернетками; автоматичні перевірки (`openapi-spec-validator`, `check_data_contract.py`, `check_links.py`, `mermaid-cli`) підтверджують результат незалежно від моделі |
| Хронологія | Первинні версії взято з історії Git (PR #5 від 26.11.2026), рефакторинг виконано 10.12.2026 |

Критичність: **H** — порушує цілісність даних, контракт або вимогу; **M** — впливає на продуктивність чи реалізацію; **L** — оформлення.

## Завдання 1. Модель даних (Data Layer Reviewer)

**Вхідні дані для аудитора:** СУБД PostgreSQL 17 + Redis 7; первинний код `erDiagram` (11 таблиць).

**Первинна версія (фрагмент):**

```text
users { uuid id PK; citext email UK; text password_hash; text full_name; user_role role; timestamptz created_at; timestamptz deleted_at }
coworkings { uuid id PK; text name; text timezone; time opens_at; time closes_at; jsonb assistant_weights }
workspaces { uuid id PK; uuid zone_id FK; text code UK; workspace_type type; smallint monitors; boolean near_window; boolean is_active; integer version }
bookings { uuid id PK; uuid user_id FK; uuid workspace_id FK; uuid coworking_id FK; tstzrange period; booking_kind kind; uuid parent_booking_id FK; booking_status status; timestamptz created_at }
audit_log { bigint id PK; timestamptz occurred_at; uuid actor_user_id; text action; text resource_type; uuid resource_id; text request_id; jsonb details }
```

**Звіт ШІ-аудитора (Data Review):**

| № | Зауваження | Крит. | Рішення |
| --- | --- | :---: | --- |
| D-1 | `bookings.coworking_id` транзитивно залежить від `workspace_id` через `zones` — порушення 3NF, ризик аномалії оновлення | H | Прийнято з обґрунтуванням: поле залишено для запиту денного ліміту, узгодженість гарантує тригер `bookings_set_coworking` (2.4.3) |
| D-2 | Рядкові поля `text` без меж, хоча API обмежує довжину | M | Прийнято: `varchar(120)`, `varchar(64)`, `varchar(16)`, `CHECK (length(email) <= 254)` |
| D-3 | `workspaces.code` позначено `UK` глобально, але коди повторюються в різних зонах | H | Прийнято: `UNIQUE (zone_id, code)` |
| D-4 | Відсутні `updated_at` у таблицях, що змінюються; немає `created_at` у `zones`, `refresh_tokens` | M | Прийнято |
| D-5 | `audit_log.actor_user_id` без зовнішнього ключа; немає поля для джерела запиту | M | Прийнято: FK з `ON DELETE SET NULL`, поле `ip_hash` (хеш, а не IP) |
| D-6 | Для пошуку сусідів з боку `neighbor_id` немає індексу | M | Прийнято: `workspace_neighbors_rev` |
| D-7 | Журнал аудиту з B-Tree за часом росте швидко | L | Прийнято: BRIN `audit_log_time` |
| D-8 | Рекомендовано GIN для `jsonb` | L | Відхилено: поля `jsonb` читаються лише за первинним ключем |
| D-9 | Рекомендовано винести `bonus_wallets.balance` як суму журналу (уникнути денормалізації) | M | Відхилено: потрібен `CHECK 0..100` і блокування рядка ([ADR-002](../adr/0002-bonus-wallet-model.md)) |
| D-10 | Немає опису ключів Redis | M | Прийнято: таблиця ключів з TTL (2.4.2) |

**Рефакторинг:** схему переписано в коді Mermaid (2.4.1), додано специфікацію полів кожної таблиці (2.4.2), DDL обмежень і тригера (2.4.3), план із 11 індексів з обґрунтуванням (2.4.4). Рендеринг перевірено `mermaid-cli`.

## Завдання 2. Контракт API (API Reviewer)

**Вхідні дані для аудитора:** OpenAPI 3.1 (YAML); первинний каркас із 3 операцій.

**Первинний каркас:**

```yaml
openapi: 3.1.0
info: { title: CoWork Booking API, version: 0.1.0 }
paths:
  /api/v1/bookings:
    post:
      summary: Створити бронювання
      requestBody:
        content:
          application/json:
            schema:
              type: object
              properties:
                workspace_id: { type: string }
                start: { type: string }
                end: { type: string }
      responses:
        '200': { description: OK }
  /api/v1/bookings/{id}/cancel:
    post:
      responses:
        '200': { description: OK }
  /api/v1/getAvailability:
    get:
      responses:
        '200': { description: OK }
```

**Звіт ШІ-аудитора (API Review):**

| № | Зауваження | Крит. | Рішення |
| --- | --- | :---: | --- |
| A-1 | Створення ресурсу повертає 200 замість 201 | M | Прийнято |
| A-2 | `/bookings/{id}/cancel` — дієслово в шляху; скасування — це зміна стану ресурсу | M | Прийнято: `PATCH /bookings/{booking_id}` з тілом `{status: "cancelled"}` |
| A-3 | `/getAvailability` порушує іменування ресурсів | M | Прийнято: `GET /coworkings/{coworking_id}/availability` |
| A-4 | Немає `securitySchemes`; незрозуміло, які операції захищені | H | Прийнято: `bearerAuth` (JWT) глобально, `security: []` для публічних |
| A-5 | Немає негативних сценаріїв (401, 409, 422, 429) і єдиного формату помилок | H | Прийнято: RFC 9457, компоненти відповідей, 59 відповідей додано скриптом |
| A-6 | Поля без форматів і меж: `workspace_id` без `uuid`, `start`/`end` без `date-time` | H | Прийнято: `format: uuid`, схема `Interval`, `additionalProperties: false`, `maxLength` |
| A-7 | Повтор `POST` після мережевого збою створить дубль | H | Прийнято: заголовок `Idempotency-Key` |
| A-8 | Списки без пагінації | M | Прийнято: курсор і `limit` 1–50 |
| A-9 | Використовувати 400 для помилок валідації | L | Відхилено: 422 з переліком полів (поведінка FastAPI); рішення описано в 2.5.3 |

**Рефакторинг:** каркас розширено до 24 операцій ([openapi.yaml](../api/openapi.yaml), версія 1.2.0); результат проходить `openapi-spec-validator`.

## Завдання 3. Алгоритми критичних вузлів (Algorithm & Flowchart Auditor)

**Первинний опис (фрагмент A-3):**

```text
для кожного місця w score = сума ваг бажаних характеристик - штраф
сортуємо місця
для групи: беремо перше місце і додаємо сусіда з найбільшим score поки група не повна
сусіди = select neighbor_id from workspace_neighbors where workspace_id in ids
якщо місць немає і запит на групу то повертаємо помилку
```

**Звіт ШІ-нормоконтролера:**

| № | Зауваження | Крит. | Рішення |
| --- | --- | :---: | --- |
| L-1 | `=` використано для присвоювання (`score = …`) | H | Прийнято: `:=` у всіх блоках, `=` лише в умовах |
| L-2 | Розмовні умови («якщо місць немає і запит на групу») | H | Прийнято: `n = 0 OR n < N` |
| L-3 | Немає індексів елементів | M | Прийнято: `W[i]`, `score[i]`, `B[j]`, `P[k]` |
| L-4 | Цикл «поки група не повна» не завершується, якщо сусідів немає | H | Прийнято: умова `C = ∅` і лічильник `j < N` |
| L-5 | Вибірка сусідів лише за `workspace_id` втрачає ребра, збережені як `(neighbor_id, workspace_id)` | H | Прийнято: вибірка за обома полями (I-1) |
| L-6 | A-1: повтор транзакції без ліміту при взаємному блокуванні | H | Прийнято: не більше 3 спроб з експоненційною паузою, далі 503 |
| L-7 | A-2: немає поведінки для порожнього тексту та невалідного JSON від LLM | H | Прийнято: 422 до виклику, перевірка схеми, резервний парсер |
| L-8 | A-2: Circuit Breaker без умови закриття | M | Прийнято: `cb.failures := 0` після успішної відповіді, `open_until` — 60 с |
| L-9 | Рівні оцінки дають недетермінований результат | M | Прийнято: порядок за `id` ([SRS-BR-14](../srs.md#srs-br-14)) |

**Рефакторинг:** три алгоритми переписано з `:=`, `AND`/`OR`/`NOT` та індексами; побудовано блок-схеми `flowchart TD` з фігурами ДСТУ ГОСТ 19.701 (термінатор, процес, рішення, дані, визначений процес, межа циклу) і таблиці крайових випадків (2.6).

## Завдання 4. Інтеграційний аудит (Data & Logic Gatekeeper)

**Вхідні дані:** фінальна ERD (2.4), [openapi.yaml](../api/openapi.yaml), описи A-1…A-3.

| № | Розбіжність, виявлена ШІ | Дія автора |
| --- | --- | --- |
| I-1 | A-3 оперує ребрами графа, але вибірка ребер неповна | Виправлено запит, додано індекс |
| I-2 | Ваги `wt` в A-3 не можна задати через API | Схема `AssistantWeights` |
| I-3 | Коди 503 і `IDEMPOTENCY_KEY_REUSED` з A-1 відсутні в контракті | Додано в OpenAPI |
| I-4 | Довжини рядків у БД не обмежені, у API обмежені | `varchar(n)` |
| I-5 | Ліміт 8 год вимагає з'єднань у кожній транзакції | `bookings.coworking_id` + тригер + індекс |
| I-6 | Адмінський список бронювань без власника | `Booking.user_id` |
| I-7 | Немає технічних міток часу та поля для IP в аудиті | Додано |
| I-8 | Неповний набір кодів помилок | 59 відповідей |

**Звіт Production Readiness:** блокерів немає; специфікації готові до реалізації (2.7.3). Узгодженість переліків перевіряється скриптом `check_data_contract.py`.

## Завдання 5. Docs-as-Code

| Крок | Результат |
| --- | --- |
| Гілка | `feature/chapter2-architecture` (робоча гілка Розділу 2 з ЛР №5) |
| Файли | `docs/2_design.md` (2.4–2.7), `docs/api/openapi.yaml`, `scripts/check_data_contract.py`, `scripts/check_links.py`, цей протокол |
| Коміт | `docs: complete chapter 2 data models, API specs and mathematical algorithms` (Conventional Commits) |
| Навігація | `docs/README.md`: етап 3 — Done; посилання README → 2_design → srs → adr перевірено скриптом `check_links.py` |
| Pull Request | Відкрито в `main`, не зливається до захисту |
