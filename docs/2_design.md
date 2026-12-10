# РОЗДІЛ 2. ПРОЄКТУВАННЯ АРХІТЕКТУРИ СИСТЕМИ

Архітектуру спроєктовано за методологією C4 Model (Simon Brown) на основі контракту вимог [SRS](srs.md) за принципом Diagrams-as-Code: діаграми описано мовою Mermaid.js і рендеряться безпосередньо інтерфейсом GitHub. Ключові компроміси зафіксовано в [ADR](adr/README.md). Підрозділи 2.4–2.7 деталізують систему на мікрорівні: модель даних (Data-as-Code), контракт API (API-First Design), алгоритми критичних вузлів і наскрізний інтеграційний аудит.

## 2.1 Контекстне та контейнерне моделювання системи (C4 Model)

<a id="diagram-level1"></a>

### 2.1.1 Рівень 1. System Context Diagram

```mermaid
C4Context
  title Рівень 1. System Context — CoWork Booking System

  Person(resident, "Резидент", "Бронює місця вручну та через AI-асистента")
  Person(admin, "Адміністратор коворкінгу", "Керує каталогом і сусідством місць")
  System(cws, "CoWork Booking System", "Бронювання, ліміт 8 год, бонуси, Smart Booking Assistant")
  System_Ext(llm, "LLM Provider", "OpenAI-сумісний API, Structured Output")
  System_Ext(smtp, "Email Service", "Зовнішній SMTP-relay")

  Rel(resident, cws, "Бронює місця, надсилає текстові запити", "HTTPS / REST JSON")
  Rel(admin, cws, "Керує каталогом", "HTTPS / REST JSON")
  Rel(cws, llm, "Текст запиту → BookingConstraints", "HTTPS :443, JSON Schema")
  Rel(cws, smtp, "Листи-сповіщення", "SMTP + STARTTLS :587")
  Rel(smtp, resident, "Лист про 100 балів", "Email")

  UpdateRelStyle(resident, cws, $offsetX="80", $offsetY="-190")
  UpdateRelStyle(cws, llm, $offsetX="-190", $offsetY="-10")
  UpdateRelStyle(cws, smtp, $offsetX="10", $offsetY="10")
  UpdateRelStyle(smtp, resident, $offsetX="40", $offsetY="60")
  UpdateLayoutConfig($c4ShapeInRow="2", $c4BoundaryInRow="1")
```

| Елемент | Тип | Опис | Вимоги |
| --- | --- | --- | --- |
| Резидент | Person | Користувач з роллю `user`: пошук, бронювання вручну та через асистента, бонусний рахунок | [SRS-FUN-09](srs.md#srs-fun-09)–[SRS-FUN-33](srs.md#srs-fun-33) |
| Адміністратор коворкінгу | Person | Користувач з роллю `admin`: каталог, характеристики й сусідство місць, усі бронювання | [SRS-FUN-06](srs.md#srs-fun-06)–[SRS-FUN-08](srs.md#srs-fun-08), [SRS-FUN-16](srs.md#srs-fun-16), [SRS-FUN-34](srs.md#srs-fun-34) |
| CoWork Booking System | System | Система, що розробляється | [SRS](srs.md) |
| LLM Provider | System_Ext | Зовнішній API мовної моделі; отримує лише текст запиту, дату та часовий пояс | [SRS-FUN-25](srs.md#srs-fun-25), [SRS-NFR-SEC-09](srs.md#srs-nfr-sec-09), [ADR-004](adr/0004-llm-isolation.md) |
| Email Service | System_Ext | Зовнішній SMTP-relay; система не зберігає пошту | [SRS-FUN-24](srs.md#srs-fun-24) |

| Зв'язок | Протокол | Обґрунтування |
| --- | --- | --- |
| Резидент / Адміністратор → System | HTTPS (TLS 1.2+) / REST JSON | [SRS-NFR-SEC-03](srs.md#srs-nfr-sec-03) |
| System → LLM Provider | HTTPS :443, `response_format: json_schema`, тайм-аут 5 с | [SRS-NFR-REL-06](srs.md#srs-nfr-rel-06), [SRS-NFR-SEC-08](srs.md#srs-nfr-sec-08) |
| System → Email Service | SMTP + STARTTLS, порт 587 | Шифрування каналу передачі листів |

<a id="diagram-level2"></a>

### 2.1.2 Рівень 2. Container Diagram

```mermaid
C4Container
  title Рівень 2. Container — CoWork Booking System

  Person(resident, "Резидент", "Браузер")
  Person(admin, "Адміністратор", "Браузер")
  System_Ext(llm, "LLM Provider", "HTTPS API")
  System_Ext(smtp, "Email Service", "SMTP relay")

  System_Boundary(sys, "CoWork Booking System") {
    Container(spa, "Web SPA", "React, TypeScript", "UI, бонуси, асистент")
    Container(proxy, "Reverse Proxy", "Nginx 1.27", "TLS, статика, /api/v1")
    Container(api, "API Application", "FastAPI, Uvicorn", "REST API, 5 модулів")
    Container(worker, "Scheduler Worker", "Python, APScheduler", "Завершення, бали, email")
    ContainerDb(db, "PostgreSQL", "PostgreSQL 17", "Бронювання, рахунки")
    ContainerDb(redis, "Redis", "Redis 7", "Hold, rate limit, idempotency")
    Container(prom, "Prometheus", "Prometheus 3", "Збір метрик")
    Container(grafana, "Grafana", "Grafana 11", "Панелі моніторингу")
  }

  Rel(resident, proxy, "SPA і API", "HTTPS :443")
  Rel(admin, proxy, "SPA і API", "HTTPS :443")
  Rel(spa, proxy, "Викликає /api/v1", "REST JSON / HTTPS")
  Rel(proxy, api, "Проксіює /api/v1", "HTTP/1.1 :8000")
  Rel(api, db, "Транзакції", "SQL / TCP :5432")
  Rel(api, redis, "Hold, ліміти, ключі", "RESP / TCP :6379")
  Rel(api, llm, "Розбір запиту", "HTTPS :443, 5 с")
  Rel(worker, db, "Завершення, бали", "SQL / TCP :5432")
  Rel(worker, smtp, "Сповіщення", "SMTP + STARTTLS :587")
  Rel(prom, api, "Scrape", "HTTP GET /metrics")
  Rel(prom, worker, "Scrape", "HTTP GET /metrics :9100")
  Rel(grafana, prom, "PromQL", "HTTP :9090")

  UpdateRelStyle(spa, proxy, $offsetX="-40", $offsetY="-30")
  UpdateRelStyle(api, db, $offsetX="-150", $offsetY="10")
  UpdateRelStyle(api, redis, $offsetX="20", $offsetY="-40")
  UpdateRelStyle(api, llm, $offsetX="30", $offsetY="-50")
  UpdateRelStyle(worker, db, $offsetX="0", $offsetY="25")
  UpdateRelStyle(worker, smtp, $offsetX="-70", $offsetY="-60")
  UpdateRelStyle(prom, api, $offsetX="-90", $offsetY="40")
  UpdateRelStyle(prom, worker, $offsetX="10", $offsetY="60")
  UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")
```

**Опис контейнерів (Рівень 2).** Кожен контейнер — окремий сервіс Docker Compose.

| Контейнер | Технологія | Відповідальність | Вимоги |
| --- | --- | --- | --- |
| Web SPA | React, TypeScript, Vite (статичний бандл) | Пошук і бронювання, бонусна шкала 0–100 %, діалог `BONUS_CAP_REACHED`, форма запиту до асистента з картками пропозицій і поясненнями | [SRS-FUN-19](srs.md#srs-fun-19), [SRS-FUN-20](srs.md#srs-fun-20), [SRS-FUN-30](srs.md#srs-fun-30) |
| Reverse Proxy | Nginx 1.27 | Термінація TLS, HSTS і заголовки безпеки, статика SPA, проксіювання `/api/v1`, `client_max_body_size 16k` | [SRS-NFR-SEC-03](srs.md#srs-nfr-sec-03) |
| API Application | Python 3.12, FastAPI, Uvicorn | REST API модулів `auth`, `catalog`, `bookings`, `bonus`, `assistant`; stateless; 2+ репліки | [SRS-FUN-01](srs.md#srs-fun-01)–[SRS-FUN-16](srs.md#srs-fun-16), [SRS-FUN-19](srs.md#srs-fun-19)–[SRS-FUN-23](srs.md#srs-fun-23), [SRS-FUN-25](srs.md#srs-fun-25)–[SRS-FUN-34](srs.md#srs-fun-34), [SRS-NFR-SCAL-01](srs.md#srs-nfr-scal-01) |
| Scheduler Worker | Python 3.12, APScheduler (та сама кодова база, інша точка входу) | Завершення бронювань, нарахування балів, email-сповіщення; один екземпляр, захист — `FOR UPDATE SKIP LOCKED` | [SRS-FUN-17](srs.md#srs-fun-17), [SRS-FUN-18](srs.md#srs-fun-18), [SRS-FUN-24](srs.md#srs-fun-24), [SRS-NFR-REL-05](srs.md#srs-nfr-rel-05) |
| PostgreSQL | PostgreSQL 17 + `btree_gist` | Джерело істини: бронювання (`EXCLUDE`), рахунки (`CHECK`), журнал (`UNIQUE`), пропозиції асистента, журнал аудиту | [SRS-NFR-CONS-01](srs.md#srs-nfr-cons-01), [ADR-001](adr/0001-choice-of-technology.md), [ADR-002](adr/0002-bonus-wallet-model.md) |
| Redis | Redis 7 | Hold (`SET NX PX`), лічильники rate limit, ключі idempotency; не є джерелом істини | [SRS-FUN-10](srs.md#srs-fun-10), [SRS-FUN-12](srs.md#srs-fun-12), [SRS-NFR-SCAL-02](srs.md#srs-nfr-scal-02) |
| Prometheus | Prometheus 3 | Збір метрик з `/metrics` API і Worker | [SRS-NFR-OBS-02](srs.md#srs-nfr-obs-02) |
| Grafana | Grafana 11 | Панелі моніторингу RED, бізнес-метрики бонусної програми й асистента | [SRS-NFR-OBS-02](srs.md#srs-nfr-obs-02) |

**Специфікація зв'язків (Рівень 2):**

| Від → До | Протокол / порт | Призначення |
| --- | --- | --- |
| Резидент, Адміністратор → Reverse Proxy | HTTPS :443 | Завантаження SPA і виклики API |
| Web SPA → Reverse Proxy | REST JSON / HTTPS, `Authorization: Bearer <JWT>` | Виклики `/api/v1/*` |
| Reverse Proxy → API Application | HTTP/1.1 :8000 (внутрішня мережа Docker) | Проксіювання з заголовками `X-Request-ID`, `X-Forwarded-For` |
| API Application → PostgreSQL | SQL / TCP :5432 (asyncpg, пул 10 з'єднань на репліку) | Транзакції бронювань, рахунків і пропозицій |
| API Application → Redis | RESP / TCP :6379 | Hold, rate limit, idempotency |
| API Application → LLM Provider | HTTPS :443, тайм-аут 5 с, 1 повтор, Circuit Breaker | Розбір тексту запиту в `BookingConstraints` |
| Scheduler Worker → PostgreSQL | SQL / TCP :5432 | Завершення бронювань, нарахування балів |
| Scheduler Worker → Email Service | SMTP + STARTTLS :587 | Сповіщення про 100 балів |
| Prometheus → API Application, Scheduler Worker | HTTP GET `/metrics` (pull) | Збір метрик |
| Grafana → Prometheus | HTTP :9090, PromQL | Побудова панелей моніторингу |

## 2.2 Компонентне моделювання критичного сервісу системи

<a id="diagram-level3"></a>
Для декомпозиції обрано контейнер **API Application**, оскільки він містить усю логіку конкурентного бронювання та бонусної програми. Внутрішня структура відповідає Clean Architecture: вхідний шар → прикладні сервіси → доменні політики, а інфраструктура підключається через порти (Dependency Inversion).

```mermaid
C4Component
  title Рівень 3. Component — API Application (FastAPI)

  Container(proxy, "Reverse Proxy", "Nginx 1.27")

  Container_Boundary(api, "API Application") {
    Component(mw, "Middleware Pipeline", "Starlette middleware", "RequestID, логи, метрики, rate limit")
    Component(ctrl, "Booking and Bonus Routers", "FastAPI APIRouter", "/holds, /bookings, /bonus")
    Component(dto, "DTO Schemas", "Pydantic v2", "Валідація вхідних даних")
    Component(guard, "Auth Guard", "FastAPI Depends, PyJWT", "JWT, RBAC, власник")
    Component(err, "Global Error Handler", "FastAPI exception handlers", "RFC 9457: 409, 422, 429")
    Component(bs, "BookingService", "Application service", "hold, create, cancel")
    Component(bonus, "BonusService", "Application service", "Рахунок, cap, безкоштовна година")
    Component(policy, "Domain Policies", "Pure Python", "Quota 8 год; 5 балів/год; cap 100")
    Component(ports, "Ports", "typing.Protocol", "Репозиторії, сховища, UnitOfWork")
    Component(root, "Composition Root", "dependencies.py", "Зв'язує порти з адаптерами")
    Component(sql, "SQLAlchemy Adapters", "SQLAlchemy 2.0 async", "Репозиторії, UoW, FOR UPDATE")
    Component(radapt, "Redis Adapters", "redis-py asyncio", "Hold, idempotency, rate limit")
  }

  Boundary(stores, "Сховища даних (зовнішні контейнери)") {
    ContainerDb(db, "PostgreSQL", "PostgreSQL 17")
    ContainerDb(redis, "Redis", "Redis 7")
  }

  Rel(proxy, mw, "HTTP-запит", "HTTP/1.1, ASGI")
  Rel(mw, ctrl, "Передає запит", "ASGI call chain")
  Rel(ctrl, dto, "Валідує тіло", "Pydantic model_validate")
  Rel(ctrl, guard, "Автентифікує", "Depends()")
  Rel(ctrl, bs, "Викликає use case", "Depends(), DI")
  Rel(ctrl, bonus, "Викликає use case", "Depends(), DI")
  Rel(ctrl, err, "Доменні винятки", "raise, exception_handler")
  Rel(bs, policy, "Перевіряє ліміт", "виклик функції")
  Rel(bonus, policy, "Рахує бали", "виклик функції")
  Rel(bs, ports, "Залежить від абстракцій", "DIP")
  Rel(bonus, ports, "Залежить від абстракцій", "DIP")
  Rel(root, sql, "Інстанціює", "factory")
  Rel(root, radapt, "Інстанціює", "factory")
  Rel(sql, ports, "Реалізує", "Protocol")
  Rel(radapt, ports, "Реалізує", "Protocol")
  Rel(sql, db, "SQL", "asyncpg / TCP :5432")
  Rel(radapt, redis, "Команди", "RESP / TCP :6379")
  Rel(mw, radapt, "INCR лічильника", "RateLimitStore")

  UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")
```

**Опис компонентів (Рівень 3):**

| Шар | Компонент | Роль | Взаємодія | Вимоги |
| --- | --- | --- | --- | --- |
| Inbound | Middleware Pipeline | Генерація `request_id`, JSON-журналювання, метрики Prometheus, rate limit | Ланцюжок ASGI middleware; лічильник у Redis через `RateLimitStore` | [SRS-NFR-OBS-01](srs.md#srs-nfr-obs-01), [SRS-NFR-OBS-02](srs.md#srs-nfr-obs-02), [SRS-NFR-SCAL-02](srs.md#srs-nfr-scal-02) |
| Inbound | Booking and Bonus Routers | Ендпоїнти `POST /holds`, `POST /bookings`, `PATCH /bookings/{id}`, `GET /bonus/wallets/{coworking_id}`, `POST /bonus/redemptions` | Отримують сервіси та guard через `Depends()`; не мають доступу до БД | [SRS-FUN-10](srs.md#srs-fun-10)–[SRS-FUN-15](srs.md#srs-fun-15), [SRS-FUN-19](srs.md#srs-fun-19)–[SRS-FUN-22](srs.md#srs-fun-22) |
| Inbound | DTO Schemas | Валідація: тривалість 1–8 год, початок кратний 30 хв, ISO 8601; модель відповіді з полем `warnings` | `model_validate` до виклику сервісу; помилка → 422 | [SRS-FUN-13](srs.md#srs-fun-13), [SRS-FUN-20](srs.md#srs-fun-20), [SRS-FUN-21](srs.md#srs-fun-21) |
| Inbound | Auth Guard | Перевірка підпису та `exp` JWT, ролі (`user`/`admin`) і власника ресурсу | Залежність FastAPI `Depends(current_user)` | [SRS-FUN-04](srs.md#srs-fun-04), [SRS-NFR-SEC-01](srs.md#srs-nfr-sec-01), [SRS-NFR-SEC-04](srs.md#srs-nfr-sec-04) |
| Inbound | Global Error Handler | Мапінг доменних винятків у RFC 9457 Problem Details: `BookingConflict` → 409, `DailyLimitExceeded` → 422, `RateLimited` → 429 | `app.add_exception_handler`; приховує стек викликів | [SRS-FUN-11](srs.md#srs-fun-11), [SRS-FUN-14](srs.md#srs-fun-14) |
| Core | BookingService | Use cases hold / create / cancel; відкриває UnitOfWork, блокує рядок рахунку, перевіряє ліміт | Залежить лише від портів і політик | [SRS-FUN-10](srs.md#srs-fun-10)–[SRS-FUN-15](srs.md#srs-fun-15), [ADR-001](adr/0001-choice-of-technology.md) |
| Core | BonusService | Стан рахунку, попередження `BONUS_CAP_REACHED` / `BONUS_CAP_PARTIAL`, активація безкоштовної години, відновлення балансу | Залежить лише від портів і політик | [SRS-FUN-19](srs.md#srs-fun-19)–[SRS-FUN-23](srs.md#srs-fun-23), [ADR-002](adr/0002-bonus-wallet-model.md) |
| Core | Domain Policies | Чисті функції: `QuotaPolicy` (≤ 8 год/добу, [SRS-BR-02](srs.md#srs-br-02)), `BonusPolicy` (`min(5h, 100 − b)`, [SRS-BR-03](srs.md#srs-br-03), [SRS-BR-04](srs.md#srs-br-04)) | Виклик функції без I/O; покриття тестами ≥ 90 % | [SRS-NFR-MAINT-01](srs.md#srs-nfr-maint-01) |
| Core | Ports | Інтерфейси `BookingRepository`, `WalletRepository`, `HoldStore`, `IdempotencyStore`, `RateLimitStore`, `UnitOfWork` | `typing.Protocol`; реалізуються адаптерами | — |
| Wiring | Composition Root | Створення адаптерів і передача їх сервісам | Фабрики FastAPI-залежностей (`dependencies.py`) | — |
| Outbound | SQLAlchemy Adapters | Репозиторії, UnitOfWork (AsyncSession), `SELECT … FOR UPDATE`, мапінг SQLSTATE `23P01` → `BookingConflict` | SQL / asyncpg → PostgreSQL | [SRS-FUN-11](srs.md#srs-fun-11), [SRS-NFR-CONS-01](srs.md#srs-nfr-cons-01), [SRS-NFR-CONS-02](srs.md#srs-nfr-cons-02) |
| Outbound | Redis Adapters | `HoldStore` (`SET NX PX`, Lua-зняття з перевіркою токена), `IdempotencyStore` (TTL 24 год), `RateLimitStore` | RESP → Redis; за недоступності — `HoldUnavailable` → 503 | [SRS-FUN-10](srs.md#srs-fun-10), [SRS-FUN-12](srs.md#srs-fun-12), [SRS-NFR-REL-02](srs.md#srs-nfr-rel-02) |

**Потік `POST /api/v1/bookings`:** Middleware (request_id, rate limit) → Router → DTO-валідація → Auth Guard → `BookingService.create` → `IdempotencyStore.get` → UnitOfWork: блокування рядка `bonus_wallets` → `QuotaPolicy.check` → `BookingRepository.add` (обмеження `EXCLUDE`) → COMMIT → `HoldStore.release` → `BonusService.cap_warnings` → відповідь 201 з `warnings[]`.

## 2.3 Документування архітектурних рішень (Architecture Decision Records)

| ID | Рішення | Статус | Вимоги |
| --- | --- | --- | --- |
| [ADR-001](adr/0001-choice-of-technology.md) | Механізм запобігання подвійному бронюванню: PostgreSQL `EXCLUDE USING gist` + Redis hold | Approved | [SRS-FUN-10](srs.md#srs-fun-10), [SRS-FUN-11](srs.md#srs-fun-11), [SRS-NFR-CONS-01](srs.md#srs-nfr-cons-01), [SRS-NFR-PERF-02](srs.md#srs-nfr-perf-02), [SRS-NFR-REL-02](srs.md#srs-nfr-rel-02) |
| [ADR-002](adr/0002-bonus-wallet-model.md) | Модель бонусного рахунку: баланс з `CHECK` + журнал транзакцій з `UNIQUE` | Approved | [SRS-FUN-14](srs.md#srs-fun-14), [SRS-FUN-18](srs.md#srs-fun-18)–[SRS-FUN-23](srs.md#srs-fun-23), [SRS-NFR-CONS-02](srs.md#srs-nfr-cons-02)–[SRS-NFR-CONS-04](srs.md#srs-nfr-cons-04) |
| [ADR-003](adr/0003-allocation-optimizer.md) | Алгоритм підбору місць: фільтр hard-обмежень, зважена оцінка, жадібний пошук груп у графі сусідства | Approved | [SRS-FUN-27](srs.md#srs-fun-27)–[SRS-FUN-30](srs.md#srs-fun-30), [SRS-NFR-PERF-04](srs.md#srs-nfr-perf-04) |
| [ADR-004](adr/0004-llm-isolation.md) | Ізоляція LLM: Structured Output + детермінована перевірка обмежень | Approved | [SRS-FUN-25](srs.md#srs-fun-25), [SRS-FUN-33](srs.md#srs-fun-33), [SRS-NFR-SEC-08](srs.md#srs-nfr-sec-08) |

## 2.4. Проєктування та моделювання баз даних

Шар збереження даних спроєктовано для контейнерів **PostgreSQL 17** (джерело істини) і **Redis 7** (тимчасовий стан), визначених на рівні 2 C4 Model. Реляційну модель описано за принципом Data-as-Code мовою Mermaid.js (`erDiagram`, нотація Crow's Foot). Модель задовольняє третю нормальну форму, крім одного свідомого відхилення (поле `bookings.coworking_id`, див. 2.4.3). Ідентифікатори — UUID v4 (`uuid`), час — `timestamptz` у UTC, інтервали — `tstzrange` з межами `[)`.

### 2.4.1 Реляційна модель (ERD)

```mermaid
erDiagram
  users ||--o{ refresh_tokens : "має"
  users ||--o{ bookings : "створює"
  users ||--o{ bonus_wallets : "володіє"
  users ||--o{ assistant_proposals : "надсилає"
  coworkings ||--o{ zones : "містить"
  coworkings ||--o{ bonus_wallets : "веде рахунок"
  coworkings ||--o{ bookings : "денний ліміт"
  coworkings ||--o{ assistant_proposals : "у межах"
  zones ||--o{ workspaces : "містить"
  workspaces ||--o{ workspace_neighbors : "workspace_id"
  workspaces ||--o{ workspace_neighbors : "neighbor_id"
  workspaces ||--o{ bookings : "бронюється"
  bookings |o--o| bookings : "parent_booking_id"
  bookings ||--o{ bonus_transactions : "породжує"
  users |o--o{ audit_log : "actor_user_id"

  users {
    uuid id PK
    citext email UK "≤ 254"
    text password_hash "Argon2id, PHC-рядок"
    varchar_120 full_name
    user_role role "user | admin"
    timestamptz created_at
    timestamptz updated_at
    timestamptz deleted_at "м'яке видалення"
  }
  refresh_tokens {
    uuid id PK
    uuid user_id FK
    bytea token_hash UK "SHA-256, 32 байти"
    uuid family_id
    timestamptz created_at
    timestamptz expires_at
    timestamptz revoked_at
  }
  coworkings {
    uuid id PK
    varchar_120 name
    varchar_64 timezone "IANA, Europe/Kyiv"
    time opens_at
    time closes_at "CHECK closes_at > opens_at"
    jsonb assistant_weights "ваги оцінки"
    timestamptz created_at
    timestamptz updated_at
  }
  zones {
    uuid id PK
    uuid coworking_id FK
    varchar_120 name
    boolean is_quiet
    timestamptz created_at
  }
  workspaces {
    uuid id PK
    uuid zone_id FK
    varchar_16 code "UNIQUE (zone_id, code)"
    workspace_type type "desk | meeting_room"
    smallint monitors "CHECK 0..4"
    boolean near_window
    boolean is_active "м'яке вимкнення"
    integer version "оптимістичне блокування"
    timestamptz created_at
    timestamptz updated_at
  }
  workspace_neighbors {
    uuid workspace_id PK, FK "CHECK workspace_id < neighbor_id"
    uuid neighbor_id PK, FK
  }
  bookings {
    uuid id PK
    uuid user_id FK
    uuid workspace_id FK
    uuid coworking_id FK "денормалізовано, тригер"
    tstzrange period "EXCLUDE USING gist"
    booking_kind kind "regular | bonus"
    uuid parent_booking_id FK "лише для bonus"
    booking_status status "confirmed | cancelled | completed"
    timestamptz created_at
    timestamptz updated_at
  }
  bonus_wallets {
    uuid user_id PK, FK
    uuid coworking_id PK, FK
    smallint balance "CHECK 0..100"
    timestamptz cap_notified_at "лист про 100 балів"
    timestamptz updated_at
  }
  bonus_transactions {
    bigint id PK "identity"
    uuid booking_id FK "UNIQUE (booking_id, type)"
    bonus_tx_type type "accrual | redemption | restore"
    smallint points "CHECK -100..100"
    timestamptz created_at
  }
  assistant_proposals {
    uuid id PK
    uuid user_id FK
    uuid coworking_id FK
    jsonb constraints "BookingConstraints"
    parser_type parser "llm | rules"
    jsonb options "ProposalOption[1..3]"
    proposal_status status "pending | confirmed | expired"
    timestamptz created_at
    timestamptz expires_at "created_at + 120 с"
  }
  audit_log {
    bigint id PK "identity"
    timestamptz occurred_at
    uuid actor_user_id FK "NULL для системних подій"
    varchar_64 action
    varchar_32 resource_type
    uuid resource_id
    varchar_64 request_id
    bytea ip_hash "SHA-256 IP + сіль"
    jsonb details
  }
```

Mermaid не допускає дужок у назвах типів, тому `varchar_120` у діаграмі відповідає `varchar(120)` у DDL. Переліки (`user_role`, `workspace_type`, `booking_kind`, `booking_status`, `bonus_tx_type`, `parser_type`, `proposal_status`) реалізовано як типи `ENUM` PostgreSQL; значення збігаються з переліками [OpenAPI](api/openapi.yaml).

### 2.4.2 Специфікація таблиць

**`users`** — облікові записи ([SRS-FUN-01](srs.md#srs-fun-01)–[SRS-FUN-05](srs.md#srs-fun-05)).

| Поле | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| `id` | `uuid` | PK, `DEFAULT gen_random_uuid()` | Ідентифікатор користувача, `sub` у JWT |
| `email` | `citext` | `NOT NULL`, `UNIQUE`, `CHECK (length(email) <= 254)` | Логін без урахування регістру |
| `password_hash` | `text` | `NOT NULL` | PHC-рядок Argon2id з параметрами і сіллю |
| `full_name` | `varchar(120)` | `NOT NULL` | Ім'я; після видалення — анонімізується |
| `role` | `user_role` | `NOT NULL DEFAULT 'user'` | Роль для RBAC |
| `created_at`, `updated_at` | `timestamptz` | `NOT NULL DEFAULT now()` | Технічні мітки |
| `deleted_at` | `timestamptz` | `NULL` | М'яке видалення; email замінюється на `deleted-<id>@invalid` |

**`refresh_tokens`** — родини refresh-токенів ([SRS-FUN-03](srs.md#srs-fun-03)).

| Поле | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| `id` | `uuid` | PK | Ідентифікатор запису |
| `user_id` | `uuid` | FK → `users.id` `ON DELETE CASCADE`, `NOT NULL` | Власник |
| `token_hash` | `bytea` | `NOT NULL`, `UNIQUE`, `CHECK (octet_length(token_hash) = 32)` | SHA-256 токена; сам токен не зберігається |
| `family_id` | `uuid` | `NOT NULL` | Родина ротацій; повторне використання відкликає всю родину |
| `created_at`, `expires_at` | `timestamptz` | `NOT NULL` | Створення і закінчення (7 діб) |
| `revoked_at` | `timestamptz` | `NULL` | Момент відкликання |

**`coworkings`, `zones`** — каталог ([SRS-FUN-06](srs.md#srs-fun-06), [SRS-FUN-34](srs.md#srs-fun-34)).

| Таблиця.Поле | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| `coworkings.id` | `uuid` | PK | Ідентифікатор коворкінгу |
| `coworkings.name` | `varchar(120)` | `NOT NULL` | Назва |
| `coworkings.timezone` | `varchar(64)` | `NOT NULL`, перевірка за `pg_timezone_names` у застосунку | Часовий пояс для меж доби і робочих годин |
| `coworkings.opens_at`, `closes_at` | `time` | `NOT NULL`, `CHECK (closes_at > opens_at)` | Робочі години |
| `coworkings.assistant_weights` | `jsonb` | `NOT NULL DEFAULT '{"quiet":3,"near_window":3,"monitors":2,"fragmentation":4,"overprovision":2}'` | Ваги оцінки [ADR-003](adr/0003-allocation-optimizer.md) |
| `zones.id` | `uuid` | PK | Ідентифікатор зони |
| `zones.coworking_id` | `uuid` | FK → `coworkings.id` `ON DELETE RESTRICT`, `NOT NULL` | Коворкінг |
| `zones.name` | `varchar(120)` | `NOT NULL`, `UNIQUE (coworking_id, name)` | Назва зони |
| `zones.is_quiet` | `boolean` | `NOT NULL DEFAULT false` | Тиха зона (характеристика для асистента) |

**`workspaces`, `workspace_neighbors`** — місця і граф сусідства ([SRS-FUN-07](srs.md#srs-fun-07), [SRS-FUN-29](srs.md#srs-fun-29)).

| Таблиця.Поле | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| `workspaces.id` | `uuid` | PK | Ідентифікатор місця |
| `workspaces.zone_id` | `uuid` | FK → `zones.id` `ON DELETE RESTRICT`, `NOT NULL` | Зона |
| `workspaces.code` | `varchar(16)` | `NOT NULL`, `UNIQUE (zone_id, code)` | Позначення, наприклад `A-07` |
| `workspaces.type` | `workspace_type` | `NOT NULL` | `desk` або `meeting_room` |
| `workspaces.monitors` | `smallint` | `NOT NULL DEFAULT 0`, `CHECK (monitors BETWEEN 0 AND 4)` | Кількість моніторів |
| `workspaces.near_window` | `boolean` | `NOT NULL DEFAULT false` | Місце біля вікна |
| `workspaces.is_active` | `boolean` | `NOT NULL DEFAULT true` | Деактивоване місце не бронюється; рядок не видаляється (історія бронювань) |
| `workspaces.version` | `integer` | `NOT NULL DEFAULT 1` | Оптимістичне блокування: `UPDATE … WHERE id = :id AND version = :v` |
| `workspace_neighbors.workspace_id`, `neighbor_id` | `uuid` | PK (обидва поля), FK → `workspaces.id` `ON DELETE CASCADE`, `CHECK (workspace_id < neighbor_id)` | Неорієнтоване ребро графа; зберігається один раз |

**`bookings`** — бронювання ([SRS-FUN-11](srs.md#srs-fun-11)–[SRS-FUN-17](srs.md#srs-fun-17), [SRS-FUN-22](srs.md#srs-fun-22), [SRS-FUN-32](srs.md#srs-fun-32)).

| Поле | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| `id` | `uuid` | PK | Ідентифікатор бронювання |
| `user_id` | `uuid` | FK → `users.id` `ON DELETE RESTRICT`, `NOT NULL` | Власник |
| `workspace_id` | `uuid` | FK → `workspaces.id` `ON DELETE RESTRICT`, `NOT NULL` | Місце |
| `coworking_id` | `uuid` | FK → `coworkings.id`, `NOT NULL`; заповнюється тригером `bookings_set_coworking` з `workspaces → zones` | Денормалізація для запиту денного ліміту без двох з'єднань |
| `period` | `tstzrange` | `NOT NULL`, `CHECK (lower(period) < upper(period))`, `EXCLUDE USING gist (workspace_id WITH =, period WITH &&) WHERE (status <> 'cancelled')` | Інтервал `[start, end)` |
| `kind` | `booking_kind` | `NOT NULL DEFAULT 'regular'` | Оплачуване або бонусне |
| `parent_booking_id` | `uuid` | FK → `bookings.id`, `CHECK ((kind = 'bonus') = (parent_booking_id IS NOT NULL))` | Батьківське бронювання безкоштовної години |
| `status` | `booking_status` | `NOT NULL DEFAULT 'confirmed'` | Життєвий цикл |
| `created_at`, `updated_at` | `timestamptz` | `NOT NULL DEFAULT now()` | Технічні мітки |

**`bonus_wallets`, `bonus_transactions`** — бонусна програма ([SRS-FUN-18](srs.md#srs-fun-18)–[SRS-FUN-24](srs.md#srs-fun-24), [ADR-002](adr/0002-bonus-wallet-model.md)).

| Таблиця.Поле | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| `bonus_wallets.user_id`, `coworking_id` | `uuid` | PK (обидва поля), FK | Рахунок на пару «користувач — коворкінг» |
| `bonus_wallets.balance` | `smallint` | `NOT NULL DEFAULT 0`, `CHECK (balance BETWEEN 0 AND 100)` | Баланс шкали |
| `bonus_wallets.cap_notified_at` | `timestamptz` | `NULL` | Час листа про 100 балів; запобігає повторному листу |
| `bonus_wallets.updated_at` | `timestamptz` | `NOT NULL` | Технічна мітка |
| `bonus_transactions.id` | `bigint` | PK, `GENERATED ALWAYS AS IDENTITY` | Порядковий номер |
| `bonus_transactions.booking_id` | `uuid` | FK → `bookings.id`, `NOT NULL`, `UNIQUE (booking_id, type)` | Бронювання, що породило операцію |
| `bonus_transactions.type` | `bonus_tx_type` | `NOT NULL` | Нарахування, використання, відновлення |
| `bonus_transactions.points` | `smallint` | `NOT NULL`, `CHECK (points BETWEEN -100 AND 100)` | Зміна балансу (0 — нарахування за повної шкали) |
| `bonus_transactions.created_at` | `timestamptz` | `NOT NULL DEFAULT now()` | Час операції |

**`assistant_proposals`** — пропозиції Smart Booking Assistant ([SRS-FUN-31](srs.md#srs-fun-31), [SRS-FUN-32](srs.md#srs-fun-32)).

| Поле | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| `id` | `uuid` | PK | `proposal_id` в API |
| `user_id`, `coworking_id` | `uuid` | FK, `NOT NULL` | Власник і коворкінг |
| `constraints` | `jsonb` | `NOT NULL` | Розпізнані обмеження за схемою `BookingConstraints` |
| `parser` | `parser_type` | `NOT NULL` | `llm` або `rules` |
| `options` | `jsonb` | `NOT NULL`, `CHECK (jsonb_array_length(options) BETWEEN 1 AND 3)` | Варіанти з оцінками і поясненнями |
| `status` | `proposal_status` | `NOT NULL DEFAULT 'pending'` | Стан пропозиції |
| `created_at`, `expires_at` | `timestamptz` | `NOT NULL`, `CHECK (expires_at > created_at)` | Строк дії 120 с |

Текст запиту користувача в таблиці не зберігається ([SRS-NFR-SEC-09](srs.md#srs-nfr-sec-09)).

**`audit_log`** — журнал аудиту, лише `INSERT` для ролі застосунку.

| Поле | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| `id` | `bigint` | PK, `GENERATED ALWAYS AS IDENTITY` | Порядковий номер |
| `occurred_at` | `timestamptz` | `NOT NULL DEFAULT now()` | Час події |
| `actor_user_id` | `uuid` | FK → `users.id` `ON DELETE SET NULL`, `NULL` | Ініціатор; `NULL` для Scheduler Worker |
| `action` | `varchar(64)` | `NOT NULL` | Код події, наприклад `booking.created` |
| `resource_type`, `resource_id` | `varchar(32)`, `uuid` | `NULL` | Об'єкт події |
| `request_id` | `varchar(64)` | `NULL` | Кореляція з технічними журналами |
| `ip_hash` | `bytea` | `NULL` | SHA-256 від IP і секретної солі |
| `details` | `jsonb` | `NOT NULL DEFAULT '{}'` | Деталі без паролів, токенів і тексту запиту |

**Redis (ключ-значення)** — тимчасовий стан, не є джерелом істини.

| Ключ | Значення | TTL | Призначення |
| --- | --- | --- | --- |
| `hold:{workspace_id}:{start_utc}` | JSON `{"token", "user_id"}` | 120 с (`PX 120000`) | Hold місця ([SRS-FUN-10](srs.md#srs-fun-10)) |
| `idem:{user_id}:{Idempotency-Key}` | JSON `{"body_sha256", "status", "response"}` | 24 год | Ідемпотентність ([SRS-FUN-12](srs.md#srs-fun-12)) |
| `rl:{scope}:{subject}:{window}` | Лічильник `INCR` | Довжина вікна | Rate limiting |
| `cb:llm` | JSON `{"failures", "open_until"}` | 60 с | Стан Circuit Breaker LLM Provider |

### 2.4.3 Нормалізація та обмеження цілісності

Кожна таблиця має простий або складений первинний ключ; неключові атрибути залежать лише від ключа (3NF). Єдине свідоме відхилення — `bookings.coworking_id`, що транзитивно залежить від `workspace_id` через `zones`. Поле потрібне для запиту денного ліміту, який виконується в кожній транзакції бронювання; узгодженість гарантує тригер, а не код застосунку:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE FUNCTION bookings_set_coworking() RETURNS trigger AS $$
BEGIN
  SELECT z.coworking_id INTO NEW.coworking_id
  FROM workspaces w JOIN zones z ON z.id = w.zone_id
  WHERE w.id = NEW.workspace_id;
  RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER bookings_set_coworking
  BEFORE INSERT OR UPDATE OF workspace_id ON bookings
  FOR EACH ROW EXECUTE FUNCTION bookings_set_coworking();

ALTER TABLE bookings ADD CONSTRAINT bookings_no_overlap
  EXCLUDE USING gist (workspace_id WITH =, period WITH &&)
  WHERE (status <> 'cancelled');

ALTER TABLE bookings ADD CONSTRAINT bookings_bonus_has_parent
  CHECK ((kind = 'bonus') = (parent_booking_id IS NOT NULL));

ALTER TABLE bonus_wallets ADD CONSTRAINT bonus_wallets_balance_range
  CHECK (balance BETWEEN 0 AND 100);

ALTER TABLE bonus_transactions ADD CONSTRAINT bonus_tx_once
  UNIQUE (booking_id, type);

ALTER TABLE workspace_neighbors ADD CONSTRAINT neighbors_ordered
  CHECK (workspace_id < neighbor_id);

REVOKE UPDATE, DELETE ON audit_log FROM app_user;
```

Зв'язки «багато до багатьох» відсутні, крім графа сусідства, який реалізовано асоціативною таблицею `workspace_neighbors` з упорядкованою парою ключів. Каскадне видалення дозволено лише для залежних технічних даних (`refresh_tokens`, `workspace_neighbors`); бронювання, рахунки й журнали захищено `ON DELETE RESTRICT`, бо фізичне видалення користувача замінено анонімізацією.

### 2.4.4 План індексування

| Індекс | Таблиця | Тип | Поля / умова | Запит, який обслуговує | Обґрунтування |
| --- | --- | --- | --- | --- | --- |
| `bookings_no_overlap` | `bookings` | GiST (`btree_gist`) | `(workspace_id, period)` `WHERE status <> 'cancelled'` | Перетин інтервалів у пошуку доступності та `EXCLUDE` | B-Tree не підтримує оператор `&&` для діапазонів |
| `bookings_user_day` | `bookings` | B-Tree, частковий | `(user_id, coworking_id, lower(period))` `WHERE kind = 'regular' AND status IN ('confirmed', 'completed')` | Сума годин за добу (ліміт 8 год) | Запит у кожній транзакції бронювання, p95 ≤ 300 мс ([SRS-NFR-PERF-02](srs.md#srs-nfr-perf-02)) |
| `bookings_due` | `bookings` | B-Tree, частковий | `(upper(period))` `WHERE status = 'confirmed'` | Вибірка завершених бронювань Worker | Частковий індекс малий: лише активні бронювання |
| `bookings_one_bonus_per_parent` | `bookings` | B-Tree, унікальний частковий | `(parent_booking_id)` `WHERE kind = 'bonus' AND status <> 'cancelled'` | Заборона двох безкоштовних годин для одного бронювання | Інваріант на рівні БД |
| `bookings_user_created` | `bookings` | B-Tree | `(user_id, created_at DESC, id)` | `GET /bookings` з курсорною пагінацією | Курсор `(created_at, id)` без `OFFSET` |
| `workspaces_zone_active` | `workspaces` | B-Tree, частковий | `(zone_id)` `WHERE is_active` | Кандидати пошуку | Відсікає деактивовані місця |
| `workspace_neighbors_rev` | `workspace_neighbors` | B-Tree | `(neighbor_id)` | Сусіди місця з обох боків ребра | PK покриває лише пошук за `workspace_id` |
| `refresh_tokens_hash` | `refresh_tokens` | B-Tree, унікальний | `(token_hash)` | Пошук токена під час `POST /auth/refresh` | Hash-індекс не підтримує `UNIQUE` |
| `assistant_proposals_expiry` | `assistant_proposals` | B-Tree, частковий | `(expires_at)` `WHERE status = 'pending'` | Переведення прострочених пропозицій у `expired` | — |
| `audit_log_resource` | `audit_log` | B-Tree | `(resource_type, resource_id, occurred_at)` | Розслідування подій за об'єктом | Журнал лише доповнюється |
| `audit_log_time` | `audit_log` | BRIN | `(occurred_at)` | Вибірки за періодом | Дані вставляються в порядку часу; BRIN у сотні разів менший за B-Tree |

GIN-індекси для `jsonb` не створюються: поля `constraints`, `options`, `details` читаються лише за первинним ключем. Векторні індекси (HNSW, IVF) не потрібні: асистент не використовує семантичний пошук.

## 2.5. Специфікація міжсервісних контрактів (API)

Контракт взаємодії розроблено за підходом API-First Design у форматі **OpenAPI 3.1** (YAML). Деталізовану специфікацію операцій зафіксовано у файлі [openapi.yaml](api/openapi.yaml); файл проходить валідацію `openapi-spec-validator` і придатний для генерації серверних заглушок (FastAPI) та клієнтського SDK (TypeScript) для Web SPA.

### 2.5.1 Межі контракту

| Взаємодія (C4, рівень 2) | Протокол | Контракт |
| --- | --- | --- |
| Web SPA → Reverse Proxy → API Application | HTTPS, REST JSON, `Authorization: Bearer <JWT>` | [openapi.yaml](api/openapi.yaml), 24 операції, префікс `/api/v1` |
| Prometheus → API Application | HTTP GET `/metrics` (формат Prometheus) | Поза контрактом REST, лише внутрішня мережа |
| API Application → LLM Provider | HTTPS, OpenAI-сумісний `POST /v1/chat/completions` | Вихідна схема `BookingConstraints` з того самого файлу ([ADR-004](adr/0004-llm-isolation.md)) |
| Scheduler Worker → Email Service | SMTP + STARTTLS | Поза контрактом REST |

### 2.5.2 Склад контракту

| Тег | Операції | Ресурси (іменники у множині) |
| --- | --- | --- |
| `auth` | 5 | `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/users/me` |
| `catalog` | 6 | `/coworkings`, `/coworkings/{coworking_id}/zones`, `/zones/{zone_id}/workspaces`, `/workspaces/{workspace_id}`, `/workspaces/{workspace_id}/neighbors` |
| `bookings` | 7 | `/coworkings/{coworking_id}/availability`, `/holds`, `/holds/{hold_token}`, `/bookings`, `/bookings/{booking_id}` |
| `bonus` | 2 | `/bonus/wallets/{coworking_id}`, `/bonus/redemptions` |
| `assistant` | 2 | `/assistant/proposals`, `/assistant/proposals/{proposal_id}/confirm` |
| `health` | 2 | `/health/live`, `/health/ready` |

Методи HTTP відповідають семантиці ресурсів: `GET` — читання без побічних ефектів, `POST` — створення ресурсу (бронювання, hold, пропозиції, використання бонусу), `PATCH` — часткова зміна (скасування бронювання, зміна місця), `PUT` — повна заміна множини сусідів місця, `DELETE` — зняття hold і видалення облікового запису. Дія «підтвердити пропозицію» моделюється як створення бронювань із ресурсу пропозиції (`POST …/confirm`), оскільки вона не є ідемпотентною зміною стану одного ресурсу.

### 2.5.3 Безпека та обробка помилок

- **Автентифікація:** `components.securitySchemes.bearerAuth` (`type: http`, `scheme: bearer`, `bearerFormat: JWT`) застосовано глобально; публічні операції (`register`, `login`, `refresh`, `/health/*`) явно мають `security: []`.
- **Валідація входу:** усі схеми запитів мають `additionalProperties: false`; рядки — `maxLength`, числа — `minimum`/`maximum`, час — `pattern`, ідентифікатори — `format: uuid`.
- **Ідемпотентність:** обов'язковий заголовок `Idempotency-Key` (UUID) для `POST /bookings`, `POST /bonus/redemptions`, `POST /assistant/proposals/{proposal_id}/confirm`.
- **Помилки:** єдиний формат RFC 9457 (`application/problem+json`, схема `Problem` з полями `type`, `title`, `status`, `detail`, `code`, `request_id`).

| Код | Компонент відповіді | Коли повертається |
| --- | --- | --- |
| 401 | `Unauthorized` | Відсутній, прострочений або недійсний JWT |
| 403 | `Forbidden` | Роль `user` викликає операцію каталогу |
| 404 | `NotFound` | Ресурс не існує або належить іншому користувачу |
| 409 | `Conflict` | `BOOKING_CONFLICT`, `VERSION_MISMATCH`, `BONUS_UNAVAILABLE` |
| 410 | `Gone` | `PROPOSAL_EXPIRED` |
| 413 | `PayloadTooLarge` | Тіло запиту понад 16 KiB |
| 422 | `ValidationError` | Порушення схеми, `DAILY_LIMIT_EXCEEDED`, `OUTSIDE_OPENING_HOURS`, `IDEMPOTENCY_KEY_REUSED` |
| 429 | `TooManyRequests` | Перевищено rate limit, заголовок `Retry-After` |
| 503 | `ServiceUnavailable` | Redis недоступний для hold або вичерпано повтори транзакції |

Код 400 не використовується: помилки синтаксису JSON і схеми повертаються як 422 з переліком полів, що відповідає поведінці FastAPI.

### 2.5.4 Фрагмент контракту: створення бронювання

```yaml
/api/v1/bookings:
  post:
    tags: [bookings]
    operationId: createBooking
    summary: Створення бронювання (SRS-FUN-11–SRS-FUN-14, SRS-FUN-20, SRS-FUN-21)
    parameters:
      - $ref: '#/components/parameters/IdempotencyKey'
    requestBody:
      required: true
      content:
        application/json:
          schema: { $ref: '#/components/schemas/BookingCreate' }
    responses:
      '201':
        description: Бронювання створено; warnings містить BONUS_CAP_REACHED або BONUS_CAP_PARTIAL
        content:
          application/json:
            schema: { $ref: '#/components/schemas/BookingCreated' }
      '401': { $ref: '#/components/responses/Unauthorized' }
      '409': { $ref: '#/components/responses/Conflict' }
      '413': { $ref: '#/components/responses/PayloadTooLarge' }
      '422': { $ref: '#/components/responses/ValidationError' }
      '429': { $ref: '#/components/responses/TooManyRequests' }
      '503': { $ref: '#/components/responses/ServiceUnavailable' }

BookingCreate:
  type: object
  additionalProperties: false
  required: [workspace_id, interval]
  properties:
    workspace_id: { type: string, format: uuid }
    interval: { $ref: '#/components/schemas/Interval' }
    hold_token: { type: string, maxLength: 64 }
```

## 2.6. Моделювання логіки критичних вузлів

Алгоритмізовано три критичні вузли серверного ядра, у яких зосереджено координаційну та обчислювальну логіку: транзакцію створення бронювання (A-1), розбір текстового запиту з захистом від відмов LLM Provider (A-2) і підбір місць Smart Booking Assistant (A-3). Блок-схеми побудовано за ДСТУ ГОСТ 19.701:2014 (ISO 5807:1985); відповідність фігур Mermaid.js:

| Блок ДСТУ | Синтаксис Mermaid | Призначення |
| --- | --- | --- |
| Термінатор | `([…])` | Початок, кінець |
| Процес | `[…]` | Обчислення, присвоювання `:=` |
| Рішення | `{…}` | Умова з `AND`, `OR`, `NOT` |
| Дані | `[/…/]` | Введення, виведення |
| Визначений процес | `[[…]]` | Виклик підпрограми, SQL-запит, зовнішній API |
| Підготовка (межа циклу) | `{{…}}` | Ініціалізація та умова циклу |

Правила запису: `:=` — присвоювання; `=` — лише порівняння в блоках «Рішення»; логічні зв'язки — `AND`, `OR`, `NOT`; елементи колекцій — `W[i]`, `G[j]`; `|X|` — потужність множини; `∅` — порожня множина.

### 2.6.1 Алгоритм A-1. Транзакція створення бронювання

**Вхід:** `u` — ідентифікатор користувача з JWT; `w` — ідентифікатор місця; `[s, e)` — інтервал; `h` — hold-токен (може бути відсутній); `key` — `Idempotency-Key`. **Вихід:** HTTP 201 з бронюванням і попередженнями або код помилки RFC 9457. **Компоненти:** `BookingService`, `QuotaPolicy`, `OpeningHoursPolicy`, `BonusService` ([ADR-001](adr/0001-choice-of-technology.md), [ADR-002](adr/0002-bonus-wallet-model.md)).

1. `R := IdempotencyStore.get(u, key)`. Якщо `R ≠ NULL AND R.body_sha256 = sha256(body)` → повернути `R.response`. Якщо `R ≠ NULL AND R.body_sha256 ≠ sha256(body)` → 422.
2. `d := (e − s) / 1 год`. Якщо `d < 1 OR d > 8 OR d ∉ ℤ OR minute(s) ∉ {0, 30}` → 422.
3. Якщо `h ≠ NULL AND HoldStore.owner(w, s) ≠ u` → 409 `BOOKING_CONFLICT`.
4. `k := 1`. Повторювати, поки `k ≤ 3`:
   1. `BEGIN`; `b := SELECT balance FROM bonus_wallets WHERE user_id = u AND coworking_id = c FOR UPDATE`.
   2. Якщо `s_local < opens_at OR e_local > closes_at` → `ROLLBACK`, 422 `OUTSIDE_OPENING_HOURS`.
   3. `used := Σ (upper(B[j].period) − lower(B[j].period))` по бронюваннях `B[j]` користувача за добу (`kind = 'regular' AND status IN ('confirmed', 'completed')`).
   4. Якщо `used + d > 8` → `ROLLBACK`, 422 `DAILY_LIMIT_EXCEEDED`.
   5. `INSERT INTO bookings …`; якщо SQLSTATE = `23P01` → `ROLLBACK`, 409 `BOOKING_CONFLICT`.
   6. `COMMIT`; вихід із циклу.
   7. Якщо SQLSTATE ∈ {`40P01`, `08006`} (взаємне блокування, втрата з'єднання) → `ROLLBACK`; `k := k + 1`; пауза `50 · 2^k` мс.
5. Якщо `k > 3` → 503, ключ ідемпотентності не зберігається.
6. `HoldStore.release(w, s, h)`; `p := min(5 · d, 100 − b)`; якщо `b = 100` → `warn := BONUS_CAP_REACHED`; інакше якщо `p < 5 · d` → `warn := BONUS_CAP_PARTIAL`.
7. `IdempotencyStore.put(u, key, response, 24 год)`; повернути 201.

```mermaid
flowchart TD
  S(["Початок A-1"]) --> IN[/"Введення: u, w, s, e, h, key"/]
  IN --> I1[["R := IdempotencyStore.get(u, key)"]]
  I1 --> D1{"R ≠ NULL AND R.body_sha256 = sha256(body)"}
  D1 -- "Так" --> OUTR[/"Виведення: R.response"/] --> F(["Кінець"])
  D1 -- "Ні" --> D1b{"R ≠ NULL"}
  D1b -- "Так" --> E422K[/"Виведення: 422 IDEMPOTENCY_KEY_REUSED"/] --> F
  D1b -- "Ні" --> P1["d := (e − s) / 3600 с"]
  P1 --> D2{"d < 1 OR d > 8 OR d ∉ ℤ OR minute(s) ∉ {0, 30}"}
  D2 -- "Так" --> E422[/"Виведення: 422 VALIDATION_ERROR"/] --> F
  D2 -- "Ні" --> D3{"h ≠ NULL AND HoldStore.owner(w, s) ≠ u"}
  D3 -- "Так" --> E409H[/"Виведення: 409 BOOKING_CONFLICT"/] --> F
  D3 -- "Ні" --> L0{{"k := 1; повторювати, поки k ≤ 3"}}
  L0 --> T1[["BEGIN; b := SELECT balance … FOR UPDATE"]]
  T1 --> D4{"s_local < opens_at OR e_local > closes_at"}
  D4 -- "Так" --> E422H[/"ROLLBACK; виведення: 422 OUTSIDE_OPENING_HOURS"/] --> F
  D4 -- "Ні" --> Q1["used := Σ (upper(B[j].period) − lower(B[j].period)), j := 1..m"]
  Q1 --> D5{"used + d > 8"}
  D5 -- "Так" --> E422L[/"ROLLBACK; виведення: 422 DAILY_LIMIT_EXCEEDED"/] --> F
  D5 -- "Ні" --> T2[["INSERT INTO bookings; COMMIT"]]
  T2 --> D6{"SQLSTATE = 23P01"}
  D6 -- "Так" --> E409[/"ROLLBACK; виведення: 409 BOOKING_CONFLICT"/] --> F
  D6 -- "Ні" --> D7{"SQLSTATE = 40P01 OR SQLSTATE = 08006"}
  D7 -- "Так" --> P2["ROLLBACK; k := k + 1; пауза 50 · 2^k мс"]
  P2 --> D8{"k > 3"}
  D8 -- "Так" --> E503[/"Виведення: 503 SERVICE_UNAVAILABLE"/] --> F
  D8 -- "Ні" --> T1
  D7 -- "Ні" --> P3[["HoldStore.release(w, s, h)"]]
  P3 --> P4["p := min(5 · d, 100 − b)"]
  P4 --> D9{"b = 100"}
  D9 -- "Так" --> P5["warn := BONUS_CAP_REACHED"]
  D9 -- "Ні" --> D10{"p < 5 · d"}
  D10 -- "Так" --> P6["warn := BONUS_CAP_PARTIAL"]
  D10 -- "Ні" --> P7["warn := ∅"]
  P5 --> P8
  P6 --> P8
  P7 --> P8[["IdempotencyStore.put(u, key, response, 24 год)"]]
  P8 --> OUT[/"Виведення: 201 Booking, warnings := warn"/] --> F
```

| Крайній випадок | Обробка |
| --- | --- |
| Повтор запиту після мережевого збою | Крок 1 повертає збережену відповідь; нове бронювання не створюється |
| Той самий ключ з іншим тілом | 422 `IDEMPOTENCY_KEY_REUSED` |
| Redis недоступний | Кроки 1, 3, 6, 7 пропускаються з записом у журнал; гарантію дає `EXCLUDE` |
| Взаємне блокування або втрата з'єднання з PostgreSQL | Не більше 3 спроб з експоненційною паузою; далі 503 — нескінченний цикл неможливий |
| Паралельний запит на те саме місце | SQLSTATE `23P01` → 409 без повтору |
| Межа доби в часовому поясі коворкінгу | `used` рахується в інтервалі `[00:00, 24:00)` за `coworkings.timezone` |

### 2.6.2 Алгоритм A-2. Розбір текстового запиту (NL → BookingConstraints) з Circuit Breaker

**Вхід:** `t` — текст запиту; `tz` — часовий пояс коворкінгу; `today` — поточна дата. **Вихід:** `C` — обмеження `BookingConstraints` і `parser ∈ {llm, rules}` або `Clarification`. **Компоненти:** `LlmConstraintExtractor`, `RuleBasedConstraintExtractor`, `ConstraintValidator` ([ADR-004](adr/0004-llm-isolation.md)).

1. `t := trim(t)`. Якщо `length(t) < 3 OR length(t) > 500` → 422.
2. `cb := CircuitBreaker.state()`. Якщо `cb.open_until > now()` → перейти до кроку 5.
3. `k := 1`. Повторювати, поки `k ≤ 2`: `J := LLM.complete(t, today, tz, schema, timeout := 5 с)`; якщо відповідь отримано `AND J ≠ ∅ AND validate(J, BookingConstraints) = true` → `C := J`; `parser := llm`; `cb.failures := 0`; перейти до кроку 6. Інакше `k := k + 1`.
4. `cb.failures := cb.failures + 1`. Якщо `cb.failures ≥ 5` → `cb.open_until := now() + 60 с`.
5. `C := RuleBased.extract(t, today, tz)`; `parser := rules`.
6. `M := {f ∈ {date, start_time, end_time} | C.f = NULL}`. Якщо `M ≠ ∅` → повернути `Clarification(M)`.
7. Якщо `C.seats < 1 OR C.seats > 6 OR C.required ∩ C.preferred ≠ ∅` → `C.preferred := C.preferred \ C.required`; `C.seats := max(1, min(6, C.seats))`.
8. Повернути `(C, parser)`.

```mermaid
flowchart TD
  S(["Початок A-2"]) --> IN[/"Введення: t, today, tz"/]
  IN --> P0["t := trim(t)"]
  P0 --> D0{"length(t) < 3 OR length(t) > 500"}
  D0 -- "Так" --> E422[/"Виведення: 422 VALIDATION_ERROR"/] --> F(["Кінець"])
  D0 -- "Ні" --> P1[["cb := CircuitBreaker.state()"]]
  P1 --> D1{"cb.open_until > now()"}
  D1 -- "Так" --> RB
  D1 -- "Ні" --> L0{{"k := 1; повторювати, поки k ≤ 2"}}
  L0 --> X1[["J := LLM.complete(t, today, tz, schema), тайм-аут 5 с"]]
  X1 --> D2{"NOT timeout AND J ≠ ∅ AND validate(J) = true"}
  D2 -- "Так" --> P2["C := J; parser := llm; cb.failures := 0"]
  D2 -- "Ні" --> P3["k := k + 1"]
  P3 --> D3{"k ≤ 2"}
  D3 -- "Так" --> X1
  D3 -- "Ні" --> P4["cb.failures := cb.failures + 1"]
  P4 --> D4{"cb.failures ≥ 5"}
  D4 -- "Так" --> P5["cb.open_until := now() + 60 с"]
  D4 -- "Ні" --> RB
  P5 --> RB[["C := RuleBased.extract(t, today, tz); parser := rules"]]
  P2 --> P6
  RB --> P6["M := {f ∈ {date, start_time, end_time} | C.f = NULL}"]
  P6 --> D5{"M ≠ ∅"}
  D5 -- "Так" --> OUTC[/"Виведення: 200 Clarification(M)"/] --> F
  D5 -- "Ні" --> P7["C.preferred := C.preferred \ C.required; C.seats := max(1, min(6, C.seats))"]
  P7 --> OUT[/"Виведення: C, parser"/] --> F
```

| Крайній випадок | Обробка |
| --- | --- |
| Порожній текст або понад 500 символів | 422 до звернення до LLM |
| Тайм-аут або помилка мережі | Не більше 2 спроб, далі резервний парсер; затримка ≤ 10 с |
| Відповідь LLM не відповідає схемі (зайві поля, некоректні типи) | Вважається помилкою; модель не впливає на подальші кроки |
| 5 помилок поспіль | Circuit Breaker відкривається на 60 с; LLM не викликається |
| Обмеження неповні | `Clarification` зі списком полів `M` |
| Суперечливі обмеження (характеристика водночас обов'язкова і бажана) | Залишається лише в `required` |

### 2.6.3 Алгоритм A-3. Підбір місць і груп (HeuristicAllocationStrategy)

**Вхід:** `W[1..n]` — кандидати, що пройшли hard-фільтр; `N` — кількість місць (1–6); `wt` — ваги з `coworkings.assistant_weights`; `E` — ребра графа сусідства, `E := SELECT workspace_id, neighbor_id FROM workspace_neighbors WHERE workspace_id = ANY(:ids) OR neighbor_id = ANY(:ids)` (ребро зберігається один раз, тому вибірка за обома полями). **Вихід:** `P[1..r]`, `r ≤ 3` — варіанти з оцінками. **Компоненти:** `AvailabilitySearch`, `HeuristicAllocationStrategy`, `ExplanationBuilder` ([ADR-003](adr/0003-allocation-optimizer.md)).

1. Якщо `n = 0 OR n < N` → повернути `∅` (сервіс формує `Clarification`).
2. Для `i := 1..n`: `pref[i] := Σ wt[f] · has(W[i], f)` по `f ∈ preferred`; `frag[i] := Σ len(gap)` по вільних вікнах `gap` місця `W[i]` коротших за 1 год після розміщення інтервалу; `over[i] := scarcity(W[i])` для характеристик `W[i]`, яких немає в обмеженнях; `score[i] := pref[i] − wt.fragmentation · frag[i] − wt.overprovision · over[i]`.
3. Упорядкувати `W` за спаданням `score`, за рівних — за зростанням `id`.
4. Якщо `N = 1` → `P := [{W[1]}, {W[2]}, {W[3]}]` (перші `min(3, n)`); перейти до кроку 7.
5. Для `i := 1..n`: `G := {W[i]}`; `j := 1`; поки `|G| < N AND j < N`: `C := {x ∈ W | ∃ g ∈ G: (g, x) ∈ E} \ G`; якщо `C = ∅` → вихід із циклу; `G := G ∪ {argmax score(C)}`; `j := j + 1`. Якщо `|G| = N` → додати `G` до множини груп `Q`.
6. Видалити дублікати з `Q`; упорядкувати за `Σ score` (за рівних — за найменшим `id`); `P := перші min(3, |Q|)`. Якщо `Q = ∅` → повернути `∅`.
7. Для кожного `P[k]`: `explanation[k] := ExplanationBuilder(score-складові P[k])`; повернути `P`.

```mermaid
flowchart TD
  S(["Початок A-3"]) --> IN[/"Введення: W[1..n], N, wt, E"/]
  IN --> D0{"n = 0 OR n < N"}
  D0 -- "Так" --> OUT0[/"Виведення: ∅ → Clarification"/] --> F(["Кінець"])
  D0 -- "Ні" --> L1{{"i := 1..n"}}
  L1 --> P1["pref[i] := Σ wt[f] · has(W[i], f)"]
  P1 --> P2["frag[i] := Σ len(gap), gap < 1 год"]
  P2 --> P3["over[i] := Σ scarcity(f), f ∉ constraints"]
  P3 --> P4["score[i] := pref[i] − wt.fragmentation · frag[i] − wt.overprovision · over[i]"]
  P4 --> D1{"i < n"}
  D1 -- "Так" --> P4i["i := i + 1"] --> P1
  D1 -- "Ні" --> P5["Сортувати W за score ↓, за рівних — id ↑"]
  P5 --> D2{"N = 1"}
  D2 -- "Так" --> P6["P := [{W[1]}, …, {W[min(3, n)]}]"] --> EX
  D2 -- "Ні" --> L2{{"i := 1..n; Q := ∅"}}
  L2 --> P7["G := {W[i]}; j := 1"]
  P7 --> D3{"|G| < N AND j < N"}
  D3 -- "Так" --> P8["C := {x ∈ W | ∃ g ∈ G: (g, x) ∈ E} \ G"]
  P8 --> D4{"C = ∅"}
  D4 -- "Так" --> D5
  D4 -- "Ні" --> P9["G := G ∪ {argmax score(C)}; j := j + 1"] --> D3
  D3 -- "Ні" --> D5{"|G| = N"}
  D5 -- "Так" --> P10["Q := Q ∪ {G}"] --> D6
  D5 -- "Ні" --> D6{"i < n"}
  D6 -- "Так" --> P11["i := i + 1"] --> P7
  D6 -- "Ні" --> D7{"Q = ∅"}
  D7 -- "Так" --> OUT0
  D7 -- "Ні" --> P12["P := top-3 Q за Σ score ↓, за рівних — min(id) ↑"]
  P12 --> EX[["explanation[k] := ExplanationBuilder(P[k]), k := 1..|P|"]]
  EX --> OUT[/"Виведення: P[1..r], r ≤ 3"/] --> F
```

| Крайній випадок | Обробка |
| --- | --- |
| Кандидатів немає або їх менше за `N` | Порожній результат → `Clarification` з пропозицією послабити обмеження |
| Граф сусідства порожній або незв'язний | Внутрішній цикл завершується за умовою `C = ∅`; групи з `\|G\| < N` відкидаються |
| Обмеження циклів | Зовнішній цикл — `n ≤ 200` ітерацій, внутрішній — не більше `N − 1 ≤ 5`; складність `O(n · N · deg)` |
| Рівні оцінки | Детермінований порядок за `id` ([SRS-BR-14](srs.md#srs-br-14)) |
| Ваги відсутні в конфігурації коворкінгу | Значення за замовчуванням з `DEFAULT` колонки `assistant_weights` |
| Стан змінився між пропозицією та підтвердженням | Hold 120 с і `EXCLUDE` під час `confirm` (UC-05, EF-05.3) |

## 2.7. Інтеграційний аудит та верифікація цілісності доменів

Наскрізну перевірку виконано для трьох артефактів: схеми даних (ERD), контракту [openapi.yaml](api/openapi.yaml) та алгоритмів A-1…A-3. Частину перевірок автоматизовано: скрипт [check_data_contract.py](../scripts/check_data_contract.py) звіряє значення переліків ERD і OpenAPI, валідатор `openapi-spec-validator` перевіряє синтаксис контракту.

### 2.7.1 Відповідність типів «API ↔ БД»

| Сутність / поле | OpenAPI | PostgreSQL | Висновок |
| --- | --- | --- | --- |
| Ідентифікатори | `string`, `format: uuid` | `uuid` | Збігається |
| Інтервал бронювання | `Interval {start, end}`, `format: date-time` з часовим поясом | `tstzrange` з межами `[)` | Збігається; `end` не включається в інтервал |
| Робочі години | `string`, `pattern: ^\d{2}:\d{2}$` | `time` | Перетворення в DTO Pydantic (`datetime.time`) |
| `email`, `full_name`, `name`, `timezone`, `code` | `maxLength` 254 / 120 / 120 / 64 / 16 | `citext` + `CHECK`, `varchar(120)`, `varchar(120)`, `varchar(64)`, `varchar(16)` | Збігається після виправлення I-4 |
| `monitors` | `integer` 0–4 | `smallint`, `CHECK 0..4` | Збігається |
| `balance` | `integer` 0–100 | `smallint`, `CHECK 0..100` | Збігається |
| `points_to_accrue` | `integer` 0–40 | Обчислюється: `min(5 · d, 100 − balance)`, `d ≤ 8` | Збігається |
| Переліки ролей, типів місць, статусів, видів бронювань, парсерів | `enum` | `ENUM` PostgreSQL | Збігається (скрипт `check_data_contract.py`) |
| `BookingConstraints`, `ProposalOption` | Об'єкти JSON Schema | `jsonb` | Збігається; перевірка схеми — у DTO перед записом |
| `progress_percent`, `free_hour_available` | Поля відповіді | Не зберігаються | Обчислюються з `balance` |

### 2.7.2 Виявлені розбіжності та їх усунення

| ID | Тип | Розбіжність | Виправлення |
| --- | --- | --- | --- |
| I-1 | Логіка → дані | Перша версія A-3 вибирала ребра графа лише за `workspace_id = ANY(:ids)`, а ребро зберігається один раз (`workspace_id < neighbor_id`) — половина сусідств губилася | Вибірка за обома полями; індекс `workspace_neighbors_rev (neighbor_id)` |
| I-2 | Логіка → API | A-3 використовує ваги `wt`, але контракт не давав способу їх задати | Схема `AssistantWeights` у `Coworking` і `CoworkingCreate` (OpenAPI 1.2.0), колонка `assistant_weights` зі значенням за замовчуванням |
| I-3 | Логіка → API | A-1 повертає 503 після вичерпання повторів і 422 `IDEMPOTENCY_KEY_REUSED`, яких не було в контракті | Додано відповіді 503 і код помилки в схему `Problem` |
| I-4 | API → БД | Рядки з `maxLength` у контракті зберігалися як `text` без обмежень | Типи `varchar(n)` і `CHECK` з тими самими межами |
| I-5 | Логіка → дані | Перевірка денного ліміту в A-1 потребувала двох з'єднань `workspaces → zones` у кожній транзакції | Денормалізоване поле `bookings.coworking_id` з тригером і частковим індексом `bookings_user_day` |
| I-6 | API → БД | Адміністратор отримує список усіх бронювань, але схема `Booking` не містила власника | Поле `user_id` у схемі `Booking` |
| I-7 | Дані | Відсутні технічні поля `created_at`, `updated_at` у каталозі та бронюваннях; журнал аудиту не мав поля для IP | Додано мітки часу і `audit_log.ip_hash` (хеш, а не IP) |
| I-8 | API | Частина операцій не документувала 401, 413, 422, 429 | Додано 59 відповідей скриптом за правилом: захищена операція → 401, 429; операція з тілом → 413, 422 |

### 2.7.3 Висновок про готовність (Production Readiness Report)

| Критерій | Результат |
| --- | --- |
| Кожне поле запитів і відповідей API має джерело в схемі БД або правило обчислення | Виконано |
| Кожна сутність і атрибут, які використовують алгоритми A-1…A-3, присутні в ERD і контракті | Виконано |
| Переліки статусів і типів збігаються в ERD і OpenAPI | Виконано, перевіряється автоматично |
| Інваріанти (немає перетинів, баланс 0–100, одна безкоштовна година на бронювання) забезпечені обмеженнями БД | Виконано |
| Цикли алгоритмів мають ліміти ітерацій і тайм-аути | Виконано: A-1 — 3 спроби, A-2 — 2 спроби по 5 с, A-3 — `n ≤ 200`, `N − 1 ≤ 5` |
| Відмови зовнішніх систем обробляються без втрати цілісності | Виконано: Redis — деградація без hold, LLM — резервний парсер, PostgreSQL — відкат і 503 |
| Блокери (showstoppers) | Відсутні |

**Висновок:** специфікації шару даних, контракту API та логіки критичних вузлів узгоджені й готові до передачі в реалізацію (Розділ 3). Залишкові ризики: ваги оптимізатора потребують калібрування на реальних даних; актуальність графа сусідства залежить від адміністратора; міграція `EXCLUDE` на заповнену таблицю потребує попереднього усунення перетинів.

### 2.7.4 Матриця трасування вимог в архітектуру

| Вимоги | Контейнер ([L2](#diagram-level2)) | Компоненти ([L3](#diagram-level3)) | Таблиці БД | API | Алгоритм | Рішення |
| --- | --- | --- | --- | --- | --- | --- |
| [SRS-FUN-01](srs.md#srs-fun-01)–[SRS-FUN-05](srs.md#srs-fun-05) | API Application | Routers, Auth Guard | `users`, `refresh_tokens` | `/auth/*`, `/users/me` | — | — |
| [SRS-FUN-06](srs.md#srs-fun-06)–[SRS-FUN-09](srs.md#srs-fun-09), [SRS-FUN-34](srs.md#srs-fun-34) | API Application, PostgreSQL | Routers, DTO Schemas | `coworkings`, `zones`, `workspaces`, `workspace_neighbors` | `/coworkings`, `/zones`, `/workspaces`, `/availability` | — | — |
| [SRS-FUN-10](srs.md#srs-fun-10)–[SRS-FUN-14](srs.md#srs-fun-14) | API Application, PostgreSQL, Redis | BookingService, Domain Policies | `bookings`, `bonus_wallets`; Redis `hold:*`, `idem:*` | `/holds`, `/bookings` | A-1 | [ADR-001](adr/0001-choice-of-technology.md) |
| [SRS-FUN-15](srs.md#srs-fun-15)–[SRS-FUN-17](srs.md#srs-fun-17) | API Application, Scheduler Worker | BookingService | `bookings` | `/bookings/{booking_id}` | — | — |
| [SRS-FUN-18](srs.md#srs-fun-18)–[SRS-FUN-24](srs.md#srs-fun-24) | API Application, Scheduler Worker, Email Service | BonusService, Domain Policies | `bonus_wallets`, `bonus_transactions` | `/bonus/*` | A-1 (крок 6) | [ADR-002](adr/0002-bonus-wallet-model.md) |
| [SRS-FUN-25](srs.md#srs-fun-25)–[SRS-FUN-33](srs.md#srs-fun-33) | API Application, LLM Provider | AssistantService (модуль `assistant`) | `assistant_proposals`, `workspace_neighbors`; Redis `cb:llm` | `/assistant/*` | A-2, A-3 | [ADR-003](adr/0003-allocation-optimizer.md), [ADR-004](adr/0004-llm-isolation.md) |
| [SRS-NFR-CONS-01](srs.md#srs-nfr-cons-01)–[SRS-NFR-CONS-04](srs.md#srs-nfr-cons-04) | PostgreSQL | SQLAlchemy Adapters | `EXCLUDE`, `CHECK`, `UNIQUE` | `409` | A-1 | [ADR-001](adr/0001-choice-of-technology.md), [ADR-002](adr/0002-bonus-wallet-model.md) |
| [SRS-NFR-PERF-01](srs.md#srs-nfr-perf-01)–[SRS-NFR-PERF-04](srs.md#srs-nfr-perf-04) | Reverse Proxy, API Application | Middleware Pipeline | Індекси 2.4.4 | — | A-3 | [ADR-003](adr/0003-allocation-optimizer.md) |
| [SRS-NFR-SEC-01](srs.md#srs-nfr-sec-01)–[SRS-NFR-SEC-09](srs.md#srs-nfr-sec-09) | Reverse Proxy, API Application | Auth Guard, Middleware Pipeline | `audit_log`, `refresh_tokens` | `bearerAuth`, 401, 403, 404 | A-2 | [ADR-004](adr/0004-llm-isolation.md) |
