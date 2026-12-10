# РОЗДІЛ 2. ОБҐРУНТУВАННЯ АРХІТЕКТУРНИХ РІШЕНЬ ТА ПРОЄКТУВАННЯ СИСТЕМИ

Розділ обґрунтовує архітектурні рішення вебсистеми бронювання робочих місць у коворкінгу CoWork Booking System і фіксує проєкт системи на макро- та мікрорівні. Вихідними даними є контракт вимог [SRS](srs.md) (34 функціональні вимоги, 14 бізнес-правил, 30 нефункціональних вимог), технічне завдання [proposal.md](proposal.md) та журнал архітектурних рішень [ADR](adr/README.md). Діаграми C4 Model, модель даних і блок-схеми алгоритмів описано мовою Mermaid.js за принципом Diagrams-as-Code; контракт API — у специфікації [OpenAPI 3.1](api/openapi.yaml); модель прецедентів — у файлі StarUML [usecase.mdj](uml/usecase.mdj).

Структура розділу:

| Підрозділ | Зміст | Джерело | Артефакт |
| --- | --- | --- | --- |
| [2.1](#21-обґрунтування-архітектурного-стилю-та-патернів-проєктування) | Обґрунтування архітектурного стилю та патернів проєктування | ЛР №7, завд. 1 | ADR-001…ADR-006 |
| [2.2](#22-контекстне-та-контейнерне-моделювання-системи-c4-model-рівні-12) | Контекстне та контейнерне моделювання (C4, рівні 1–2) | ЛР №5, завд. 2 | Mermaid C4Context, C4Container |
| [2.3](#23-компонентне-моделювання-та-опис-серверного-ядра-c4-model-рівень-3) | Компонентне моделювання, серверне ядро, алгоритми критичних вузлів | ЛР №5, завд. 3; ЛР №6, завд. 3; ЛР №7, завд. 4 | Mermaid C4Component, блок-схеми A-1…A-3 |
| [2.4](#24-контур-безпеки-програмного-рішення-application-security) | Контур безпеки (Application Security) | ЛР №7, завд. 4 | Матриці OWASP API Top 10, OWASP LLM Top 10 |
| [2.5](#25-специфікація-міжсервісних-контрактів-та-топологія-api-маршрутів) | Контракти API та топологія маршрутів | ЛР №6, завд. 2; ЛР №7, завд. 3 | [openapi.yaml](api/openapi.yaml), матриця API-01…API-24 |
| [2.6](#26-моделювання-користувацького-досвіду-та-транзакційних-сценаріїв-use-cases) | Прецеденти та транзакційні сценарії | ЛР №7, завд. 2 | [usecase.mdj](uml/usecase.mdj), UC-04, UC-05, UC-09 |
| [2.7](#27-проєктування-та-документування-моделей-даних-erd) | Моделі даних (ERD) | ЛР №6, завд. 1 | Mermaid erDiagram, план індексування |
| [2.8](#28-інтеграційний-аудит-та-висновок-про-готовність-архітектури-до-реалізації) | Інтеграційний аудит і готовність до реалізації | ЛР №6, завд. 4; ЛР №7, завд. 5 | Production Readiness Report, матриця трасування |

## 2.1 Обґрунтування архітектурного стилю та патернів проєктування

### 2.1.1 Вибір архітектурного стилю

Для системи обрано стиль **модульного моноліту з окремим фоновим процесом** (Modular Monolith + Scheduler Worker); рішення зафіксовано в [ADR-005](adr/0005-modular-monolith.md). Застосунок API — це один процес Python, що розгортається як контейнер Docker у двох і більше репліках; усередині він поділений на модулі `auth`, `catalog`, `bookings`, `bonus`, `assistant`, кожен з яких має власні роутери, прикладні сервіси та репозиторії, а взаємодіє з іншими модулями лише через публічні інтерфейси сервісів. Scheduler Worker використовує ту саму кодову базу й доменні політики, але має іншу точку входу та запускається в одному екземплярі.

Вибір зумовлений трьома групами чинників.

**Консистентність даних.** Ключові операції змінюють кілька агрегатів в одній транзакції: створення бронювання перевіряє денний ліміт 8 год і блокує рядок бонусного рахунку ([SRS-NFR-CONS-02](srs.md#srs-nfr-cons-02)); використання безкоштовної години одночасно створює бонусне бронювання й обнуляє баланс ([SRS-FUN-22](srs.md#srs-fun-22)); підтвердження пропозиції Smart Booking Assistant створює до 6 бронювань за принципом «усе або нічого» ([SRS-FUN-32](srs.md#srs-fun-32)). У моноліті з однією базою PostgreSQL ці інваріанти забезпечуються ACID-транзакцією та обмеженнями БД (`EXCLUDE`, `CHECK`, `UNIQUE`). У мікросервісній архітектурі ті самі операції потребували б розподілених транзакцій або патерну Saga з компенсаційними діями, а гарантія відсутності подвійного бронювання ([SRS-NFR-CONS-01](srs.md#srs-nfr-cons-01)) залежала б від коректності коду кількох сервісів.

**Масштаб і ресурси.** Цільове навантаження — до 200 RPS читання та 50 RPS запису ([SRS-NFR-PERF-01](srs.md#srs-nfr-perf-01), [SRS-NFR-PERF-02](srs.md#srs-nfr-perf-02)); його обслуговують дві репліки API без стану в пам'яті процесу ([SRS-NFR-SCAL-01](srs.md#srs-nfr-scal-01)). Систему розробляє одна особа в межах календарного плану, тому витрати на мережеву взаємодію сервісів, окремі конвеєри CI/CD, розподілене трасування та узгодження версій контрактів не мають обґрунтування.

**Різний профіль навантаження.** Періодичні завдання (завершення бронювань, нарахування балів, email-сповіщення) не повинні конкурувати з обробкою HTTP-запитів і не повинні виконуватися паралельно в кількох репліках. Тому вони винесені в окремий процес Scheduler Worker, а захист від паралельного виконання забезпечує `SELECT … FOR UPDATE SKIP LOCKED` ([SRS-NFR-CONS-03](srs.md#srs-nfr-cons-03)).

| Стиль | Консистентність бронювань і рахунків | Складність експлуатації | Відповідність NFR | Рішення |
| --- | --- | --- | --- | --- |
| Шаровий моноліт без модулів | ACID-транзакції | Низька | Висока зв'язність коду ускладнює [SRS-NFR-MAINT-01](srs.md#srs-nfr-maint-01) | Відхилено |
| **Модульний моноліт + Worker** | **ACID-транзакції, обмеження БД** | **Низька (Docker Compose)** | **Усі M-вимоги** | **Обрано** |
| Мікросервіси (Booking, Bonus, Assistant) | Saga / розподілені транзакції | Висока | Ризик для [SRS-NFR-CONS-01](srs.md#srs-nfr-cons-01)–[SRS-NFR-CONS-04](srs.md#srs-nfr-cons-04) | Відхилено |
| Serverless-функції | Обмежена (холодний старт, ліміти з'єднань з БД) | Середня, залежність від постачальника | Ризик для [SRS-NFR-PERF-02](srs.md#srs-nfr-perf-02) | Відхилено |

Межі модулів проведено так, щоб за зростання навантаження модуль `assistant` (зовнішній LLM, найбільша затримка) можна було виділити в окремий сервіс без зміни інших модулів: він звертається до бронювань лише через інтерфейс `BookingService`.

### 2.1.2 Внутрішня організація: Clean Architecture

Кожен модуль організовано за принципами Clean Architecture (Robert C. Martin) у варіанті Ports and Adapters (Alistair Cockburn). Залежності спрямовані лише всередину:

| Шар | Вміст | Від чого залежить | Що заборонено |
| --- | --- | --- | --- |
| Inbound (вхідні адаптери) | Роутери FastAPI, схеми DTO Pydantic, Auth Guard, middleware, обробник помилок | Core | SQL, Redis, бізнес-правила |
| Core (ядро) | Прикладні сервіси (use cases), доменні політики, порти (`typing.Protocol`) | Нічого зовнішнього | Імпорт FastAPI, SQLAlchemy, redis-py, httpx |
| Outbound (вихідні адаптери) | Репозиторії SQLAlchemy, Unit of Work, адаптери Redis, клієнт LLM, SMTP-клієнт | Порти Core | Бізнес-рішення |
| Wiring | Composition Root (`dependencies.py`) | Усі шари | — |

Правило залежностей перевіряється автоматично інструментом `import-linter` у CI: контракт забороняє імпорт пакетів `app.adapters` і сторонніх фреймворків з пакета `app.core`.

### 2.1.3 Патерни проєктування

| Патерн | Де застосовано | Яку проблему розв'язує | Вимоги / ADR |
| --- | --- | --- | --- |
| Repository | `BookingRepository`, `WalletRepository`, `WorkspaceRepository`, `ProposalRepository` | Ізолює SQL від прикладних сервісів; сервіси тестуються з реалізаціями в пам'яті | [SRS-NFR-MAINT-01](srs.md#srs-nfr-maint-01) |
| Unit of Work | `SqlAlchemyUnitOfWork` (одна `AsyncSession` на use case) | Одна транзакція на бізнес-операцію: бронювання + рахунок + журнал | [SRS-FUN-22](srs.md#srs-fun-22), [SRS-FUN-32](srs.md#srs-fun-32), [ADR-002](adr/0002-bonus-wallet-model.md) |
| Dependency Injection + Composition Root | `Depends()` FastAPI, фабрики в `dependencies.py` | Сервіси отримують порти, а не конкретні класи; заміна адаптерів у тестах | [SRS-NFR-MAINT-01](srs.md#srs-nfr-maint-01) |
| Ports and Adapters | Порти `HoldStore`, `IdempotencyStore`, `RateLimitStore`, `ConstraintExtractor`, `Notifier` | Незалежність ядра від Redis, LLM і SMTP | [ADR-001](adr/0001-choice-of-technology.md), [ADR-004](adr/0004-llm-isolation.md) |
| Strategy | `AllocationStrategy` → `HeuristicAllocationStrategy`; `ConstraintExtractor` → `LlmConstraintExtractor` / `RuleBasedConstraintExtractor` | Заміна алгоритму підбору (наприклад, на CP-SAT) і способу розбору тексту без змін сервісу | [ADR-003](adr/0003-allocation-optimizer.md), [ADR-004](adr/0004-llm-isolation.md) |
| Circuit Breaker | Обгортка клієнта LLM Provider (5 помилок поспіль → 60 с на резервному парсері) | Захист від каскадних затримок за недоступності зовнішнього API | [SRS-NFR-REL-06](srs.md#srs-nfr-rel-06) |
| Idempotency Key | Заголовок `Idempotency-Key` для `POST /bookings`, `/bonus/redemptions`, `/assistant/proposals/{id}/confirm` | Повторна доставка запиту не створює дубліката бронювання | [SRS-FUN-12](srs.md#srs-fun-12) |
| Database Constraint as Invariant | `EXCLUDE USING gist`, `CHECK (balance BETWEEN 0 AND 100)`, `UNIQUE (booking_id, type)` | Інваріанти виконуються незалежно від кількості реплік і помилок коду | [ADR-001](adr/0001-choice-of-technology.md), [ADR-002](adr/0002-bonus-wallet-model.md) |
| Pessimistic Lock | `SELECT … FROM bonus_wallets … FOR UPDATE` | Серіалізує паралельні запити одного користувача для перевірки ліміту 8 год | [SRS-NFR-CONS-02](srs.md#srs-nfr-cons-02) |
| Optimistic Lock | Поле `workspaces.version`, `PATCH` з перевіркою версії → 409 `VERSION_MISMATCH` | Захист від втрати змін за одночасного редагування каталогу | [SRS-FUN-07](srs.md#srs-fun-07) |
| Competing Consumers | `FOR UPDATE SKIP LOCKED` у Scheduler Worker | Повторний або паралельний запуск завдання не нараховує бали двічі | [SRS-NFR-CONS-03](srs.md#srs-nfr-cons-03) |
| Problem Details | Глобальний обробник винятків, RFC 9457 | Єдиний формат помилок без розкриття стеку викликів | [SRS-NFR-SEC-04](srs.md#srs-nfr-sec-04) |

### 2.1.4 Журнал архітектурних рішень

| ID | Рішення | Статус |
| --- | --- | --- |
| [ADR-001](adr/0001-choice-of-technology.md) | Запобігання подвійному бронюванню: PostgreSQL `EXCLUDE USING gist` + Redis hold | Approved |
| [ADR-002](adr/0002-bonus-wallet-model.md) | Модель бонусного рахунку: баланс з `CHECK` + журнал транзакцій з `UNIQUE` | Approved |
| [ADR-003](adr/0003-allocation-optimizer.md) | Алгоритм підбору місць: фільтр hard-обмежень, зважена оцінка, жадібний пошук груп у графі сусідства | Approved |
| [ADR-004](adr/0004-llm-isolation.md) | Ізоляція LLM: Structured Output + детермінована перевірка обмежень | Approved |
| [ADR-005](adr/0005-modular-monolith.md) | Модульний моноліт + окремий Scheduler Worker | Approved |
| [ADR-006](adr/0006-idempotency-keys.md) | Ідемпотентність мутацій: `Idempotency-Key` у Redis, TTL 24 год | Approved |

## 2.2 Контекстне та контейнерне моделювання системи (C4 Model, рівні 1–2)

<a id="diagram-level1"></a>

### 2.2.1 Рівень 1. System Context Diagram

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

### 2.2.2 Рівень 2. Container Diagram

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

## 2.3 Компонентне моделювання та опис серверного ядра (C4 Model, рівень 3)

<a id="diagram-level3"></a>

Для декомпозиції обрано контейнер **API Application**, оскільки він містить логіку конкурентного бронювання, бонусної програми та Smart Booking Assistant. Щоб діаграма залишалася читабельною, рівень 3 подано двома діаграмами одного контейнера: модулі бронювань і бонусів (2.3.1, нотація Mermaid C4Component) та модуль асистента (2.3.2). Для модуля асистента використано блок-схему Mermaid з кольоровою легендою C4 (світло-синій — компонент, синій — контейнер, сірий — зовнішня система), оскільки автоматичне розміщення C4Component для 10 компонентів дає перетини зв'язків з блоками; семантика елементів відповідає рівню 3 C4 Model.

### 2.3.1 Модулі bookings і bonus

```mermaid
C4Component
  title Рівень 3. Component — API Application: bookings, bonus

  Container(proxy, "Reverse Proxy", "Nginx 1.27")

  Container_Boundary(api, "API Application") {
    Component(mw, "Middleware Pipeline", "Starlette middleware", "RequestID, логи, метрики, rate limit, 16 KiB")
    Component(ctrl, "Booking and Bonus Routers", "FastAPI APIRouter", "/holds, /bookings, /bonus")
    Component(dto, "DTO Schemas", "Pydantic v2", "Валідація, extra=forbid")
    Component(guard, "Auth Guard", "FastAPI Depends, PyJWT", "JWT, RBAC, власник")
    Component(err, "Global Error Handler", "FastAPI exception handlers", "RFC 9457: 409, 422, 429")
    Component(bs, "BookingService", "Application service", "hold, create, cancel")
    Component(bonus, "BonusService", "Application service", "Рахунок, cap, безкоштовна година")
    Component(policy, "Domain Policies", "Pure Python", "Ліміт 8 год; 5 балів/год; cap 100")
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

### 2.3.2 Модуль assistant (Smart Booking Assistant)

```mermaid
flowchart TB
  proxy["<b>Reverse Proxy</b><br/>[Container: Nginx 1.27]"]:::cont

  subgraph api["API Application [Container: FastAPI, Uvicorn]"]
    direction TB
    ar["<b>AssistantRouter</b><br/>[Component: FastAPI APIRouter]<br/>/assistant/proposals, /confirm"]:::comp
    asvc["<b>AssistantService</b><br/>[Component: Application service]<br/>Оркестрація конвеєра"]:::comp
    val["<b>ConstraintValidator</b><br/>[Component: Pydantic, Domain Policies]<br/>Схема, години, ліміт 8 год"]:::comp
    search["<b>AvailabilitySearch</b><br/>[Component: SQL, GiST]<br/>Hard-фільтр кандидатів"]:::comp
    strat["<b>HeuristicAllocationStrategy</b><br/>[Component: Strategy]<br/>Оцінка, групи в графі"]:::comp
    expl["<b>ExplanationBuilder</b><br/>[Component: Pure Python]<br/>Пояснення зі складових оцінки"]:::comp
    port["<b>ConstraintExtractor</b><br/>[Port: typing.Protocol]<br/>Текст → BookingConstraints"]:::comp
    llmx["<b>LlmConstraintExtractor</b><br/>[Adapter: httpx, Circuit Breaker]<br/>Structured Output, 5 с"]:::comp
    rules["<b>RuleBasedConstraintExtractor</b><br/>[Adapter: регулярні вирази]<br/>Резервний парсер"]:::comp
    bs["<b>BookingService</b><br/>[Component: Application service]<br/>hold, confirm «усе або нічого»"]:::comp
  end

  llm["<b>LLM Provider</b><br/>[Software System]<br/>OpenAI-сумісний API"]:::ext
  db[("<b>PostgreSQL</b><br/>[Container: PostgreSQL 17]")]:::cont
  redis[("<b>Redis</b><br/>[Container: Redis 7]")]:::cont

  proxy -->|"POST [HTTP/1.1]"| ar
  ar -->|"Викликає [Depends]"| asvc
  asvc -->|"1. extract(text)"| port
  llmx -.->|реалізує| port
  rules -.->|реалізує| port
  llmx -->|"chat/completions [HTTPS :443]"| llm
  asvc -->|"2. перевірка"| val
  asvc -->|"3. кандидати"| search
  asvc -->|"4. ранжування"| strat
  asvc -->|"5. пояснення"| expl
  asvc -->|"6. hold / confirm"| bs
  search -->|"SELECT [asyncpg]"| db
  bs -->|"INSERT bookings [asyncpg]"| db
  bs -->|"SET NX PX [RESP]"| redis

  classDef comp fill:#85bbf0,stroke:#5d82a8,color:#000
  classDef cont fill:#438dd5,stroke:#2e6295,color:#fff
  classDef ext fill:#999999,stroke:#6b6b6b,color:#fff
  style api fill:#ffffff,stroke:#444,stroke-dasharray:5 5
```

### 2.3.3 Опис серверного ядра: Inbound → Core → Outbound

Серверне ядро (API Application) обробляє кожен HTTP-запит у трьох шарах. Шари відповідають колонкам таблиці нижче, а межі між ними — портам Clean Architecture (підрозділ 2.1.2).

**Inbound — приймання та нормалізація запиту.** Запит проходить ланцюжок middleware у фіксованому порядку: (1) `RequestIdMiddleware` бере `X-Request-ID` від Nginx або генерує UUID і додає його до контексту журналювання; (2) `BodySizeLimitMiddleware` відхиляє тіло понад 16 KiB з кодом 413 (друга лінія після `client_max_body_size` Nginx); (3) `RateLimitMiddleware` збільшує лічильник у Redis і повертає 429 з заголовком `Retry-After`; (4) `MetricsMiddleware` фіксує тривалість і статус для Prometheus. Далі роутер FastAPI викликає залежності: `current_user` (перевірка JWT), `require_role("admin")` для адміністративних маршрутів, `idempotency_key` для мутацій із заголовком `Idempotency-Key`. Тіло перетворюється на DTO Pydantic з `extra = "forbid"`; помилка валідації → 422 у форматі RFC 9457. Роутер не містить бізнес-логіки й не має доступу до сесії БД.

**Core — бізнес-рішення.** Прикладний сервіс (`BookingService`, `BonusService`, `AssistantService`, `CatalogService`, `AuthService`) реалізує один варіант використання: відкриває Unit of Work, читає агрегати через репозиторії, викликає доменні політики (`QuotaPolicy`, `BonusPolicy`, `OpeningHoursPolicy`, `HeuristicAllocationStrategy`) і фіксує транзакцію. Доменні політики — чисті функції без вводу-виводу, тому покриваються модульними та property-based тестами. Помилки ядра виражено доменними винятками (`BookingConflict`, `DailyLimitExceeded`, `OutsideOpeningHours`, `BonusUnavailable`, `ProposalExpired`, `VersionMismatch`), а не HTTP-кодами.

**Outbound — взаємодія з інфраструктурою.** Адаптери реалізують порти ядра: `SqlAlchemyUnitOfWork` і репозиторії транслюють SQLSTATE `23P01` (порушення `EXCLUDE`) у `BookingConflict`, `23514` (порушення `CHECK`) — у `BonusUnavailable`, `23505` (`UNIQUE`) — у ідемпотентний результат; `RedisHoldStore` виконує `SET NX PX` і Lua-зняття з перевіркою токена; `LlmConstraintExtractor` викликає LLM Provider через `httpx.AsyncClient` з тайм-аутом і Circuit Breaker; `SmtpNotifier` (лише у Worker) надсилає листи. Глобальний обробник помилок перетворює доменні винятки на відповіді RFC 9457.

| Доменний виняток | HTTP | `code` у Problem Details | Джерело |
| --- | --- | --- | --- |
| `BookingConflict` | 409 | `BOOKING_CONFLICT` | SQLSTATE `23P01`, зайнятий hold |
| `DailyLimitExceeded` | 422 | `DAILY_LIMIT_EXCEEDED` | `QuotaPolicy` |
| `OutsideOpeningHours` | 422 | `OUTSIDE_OPENING_HOURS` | `OpeningHoursPolicy` |
| `BonusUnavailable` | 409 | `BONUS_UNAVAILABLE` | Баланс < 100 або бронювання завершене |
| `VersionMismatch` | 409 | `VERSION_MISMATCH` | Оптимістичне блокування каталогу |
| `ProposalExpired` | 410 | `PROPOSAL_EXPIRED` | Минуло 120 с від створення пропозиції |
| `ClarificationRequired` | 200 | `CLARIFICATION_REQUIRED` | Неповні обмеження ([SRS-FUN-26](srs.md#srs-fun-26)) |
| `HoldUnavailable` | 503 | `HOLD_UNAVAILABLE` | Redis недоступний ([SRS-NFR-REL-02](srs.md#srs-nfr-rel-02)) |
| `RateLimited` | 429 | `RATE_LIMITED` | `RateLimitStore` |
| `NotFound` / чужий ресурс | 404 | `NOT_FOUND` | Перевірка власника (BOLA) |

**Межі транзакцій.** Транзакція PostgreSQL відкривається в прикладному сервісі й охоплює одну бізнес-операцію; виклики зовнішніх систем (LLM Provider, SMTP) виконуються **поза** транзакцією, щоб тривалий мережевий виклик не утримував блокування рядків. Hold у Redis встановлюється до транзакції, а знімається після `COMMIT`.

**Потік `POST /api/v1/bookings`:** Middleware (request_id, 16 KiB, rate limit) → Router → DTO `BookingCreate` → Auth Guard → `IdempotencyStore.get` → `BookingService.create` → UnitOfWork: `SELECT … FROM bonus_wallets … FOR UPDATE` → `OpeningHoursPolicy` → `QuotaPolicy.check` → `INSERT INTO bookings` (обмеження `EXCLUDE`) → `INSERT INTO audit_log` → `COMMIT` → `HoldStore.release` → `BonusService.cap_warnings` → `IdempotencyStore.put` → 201 з `warnings[]`.

**Опис компонентів (Рівень 3):**

| Шар | Компонент | Роль | Вимоги |
| --- | --- | --- | --- |
| Inbound | Middleware Pipeline | `request_id`, ліміт тіла 16 KiB, rate limit, JSON-журнали, метрики | [SRS-NFR-OBS-01](srs.md#srs-nfr-obs-01), [SRS-NFR-OBS-02](srs.md#srs-nfr-obs-02), [SRS-NFR-SCAL-02](srs.md#srs-nfr-scal-02) |
| Inbound | Routers (Booking, Bonus, Assistant, Catalog, Auth) | 24 операції [OpenAPI](api/openapi.yaml), матриця — підрозділ 2.5 | [SRS-NFR-MAINT-02](srs.md#srs-nfr-maint-02) |
| Inbound | DTO Schemas | Тривалість 1–8 год, початок кратний 30 хв, текст ≤ 500 символів, `extra = "forbid"` | [SRS-FUN-13](srs.md#srs-fun-13), [SRS-FUN-25](srs.md#srs-fun-25) |
| Inbound | Auth Guard | Підпис і `exp` JWT, роль `user`/`admin`, власник ресурсу | [SRS-FUN-04](srs.md#srs-fun-04), [SRS-NFR-SEC-01](srs.md#srs-nfr-sec-01), [SRS-NFR-SEC-04](srs.md#srs-nfr-sec-04) |
| Inbound | Global Error Handler | Доменні винятки → RFC 9457 без стеку викликів | [SRS-FUN-11](srs.md#srs-fun-11), [SRS-FUN-14](srs.md#srs-fun-14) |
| Core | BookingService | hold, create, cancel, confirm пропозиції в одній транзакції | [SRS-FUN-10](srs.md#srs-fun-10)–[SRS-FUN-15](srs.md#srs-fun-15), [SRS-FUN-32](srs.md#srs-fun-32) |
| Core | BonusService | Стан рахунку, попередження, безкоштовна година, відновлення балансу | [SRS-FUN-19](srs.md#srs-fun-19)–[SRS-FUN-23](srs.md#srs-fun-23), [ADR-002](adr/0002-bonus-wallet-model.md) |
| Core | AssistantService | Конвеєр: розбір → перевірка → пошук → оптимізація → пояснення → hold | [SRS-FUN-25](srs.md#srs-fun-25)–[SRS-FUN-31](srs.md#srs-fun-31) |
| Core | ConstraintValidator | Схема, робочі години, ліміт 8 год, кількість місць 1–6 | [SRS-FUN-26](srs.md#srs-fun-26), [SRS-BR-10](srs.md#srs-br-10) |
| Core | HeuristicAllocationStrategy | Оцінка `score`, жадібне розширення груп, детермінований порядок | [SRS-FUN-28](srs.md#srs-fun-28), [SRS-FUN-29](srs.md#srs-fun-29), [ADR-003](adr/0003-allocation-optimizer.md) |
| Core | ExplanationBuilder | Пояснення з тих самих складових оцінки | [SRS-FUN-30](srs.md#srs-fun-30) |
| Core | Domain Policies | `QuotaPolicy`, `BonusPolicy`, `OpeningHoursPolicy` | [SRS-BR-02](srs.md#srs-br-02)–[SRS-BR-04](srs.md#srs-br-04), [SRS-NFR-MAINT-01](srs.md#srs-nfr-maint-01) |
| Core | Ports | `BookingRepository`, `WalletRepository`, `ProposalRepository`, `HoldStore`, `IdempotencyStore`, `RateLimitStore`, `ConstraintExtractor`, `UnitOfWork` | — |
| Wiring | Composition Root | Створення адаптерів, вибір реалізації `ConstraintExtractor` за конфігурацією | — |
| Outbound | SQLAlchemy Adapters | Репозиторії, UoW, `FOR UPDATE`, мапінг SQLSTATE | [SRS-NFR-CONS-01](srs.md#srs-nfr-cons-01), [SRS-NFR-CONS-02](srs.md#srs-nfr-cons-02) |
| Outbound | Redis Adapters | `HoldStore`, `IdempotencyStore` (TTL 24 год), `RateLimitStore` | [SRS-FUN-10](srs.md#srs-fun-10), [SRS-FUN-12](srs.md#srs-fun-12), [SRS-NFR-REL-02](srs.md#srs-nfr-rel-02) |
| Outbound | LlmConstraintExtractor | Structured Output, температура 0, тайм-аут 5 с, Circuit Breaker | [SRS-FUN-33](srs.md#srs-fun-33), [SRS-NFR-REL-06](srs.md#srs-nfr-rel-06), [ADR-004](adr/0004-llm-isolation.md) |
| Outbound | RuleBasedConstraintExtractor | Резервний розбір дати, часу, кількості місць і характеристик | [SRS-FUN-33](srs.md#srs-fun-33) |

### 2.3.4 Алгоритми критичних вузлів серверного ядра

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

#### 2.3.4.1 Алгоритм A-1. Транзакція створення бронювання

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

#### 2.3.4.2 Алгоритм A-2. Розбір текстового запиту (NL → BookingConstraints) з Circuit Breaker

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

#### 2.3.4.3 Алгоритм A-3. Підбір місць і груп (HeuristicAllocationStrategy)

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
| Стан змінився між пропозицією та підтвердженням | Hold 120 с і `EXCLUDE` під час `confirm` (UC-05, EF-05B) |

## 2.4 Контур безпеки програмного рішення (Application Security)

Модель загроз побудовано для активів «бронювання та бонусні рахунки», «облікові записи», «ключі та секрети», «бюджет LLM API». Контролі нижче забезпечують [SRS-NFR-SEC-01](srs.md#srs-nfr-sec-01)–[SRS-NFR-SEC-09](srs.md#srs-nfr-sec-09) і відповідають OWASP API Security Top 10 (2023) та OWASP Top 10 for LLM Applications (2025).

### 2.4.1 Автентифікація та зберігання паролів

| Контроль | Реалізація | Вимога |
| --- | --- | --- |
| Хешування паролів | Argon2id (`argon2-cffi`): `memory_cost = 19456` KiB (19 MiB), `time_cost = 2`, `parallelism = 1`, сіль 16 байт, хеш 32 байти; параметри збігаються з мінімумом OWASP Password Storage Cheat Sheet | [SRS-NFR-SEC-02](srs.md#srs-nfr-sec-02) |
| Оновлення параметрів | Під час успішного входу `check_needs_rehash()`; за зміни параметрів хеш перераховується прозоро для користувача | [SRS-NFR-SEC-02](srs.md#srs-nfr-sec-02) |
| Політика пароля | 12–128 символів (схема `RegisterRequest`), без обмежень на склад символів, перевірка на збіг з email | [SRS-FUN-01](srs.md#srs-fun-01) |
| Захист від перебору облікових записів | Однакова відповідь 401 для неіснуючого email і неправильного пароля; для неіснуючого email виконується перевірка фіктивного хешу (вирівнювання часу відповіді) | [SRS-NFR-SEC-04](srs.md#srs-nfr-sec-04) |
| JWT | HS256, алгоритм фіксовано на сервері (`algorithms=["HS256"]`), ключ ≥ 256 біт; claims `sub`, `role`, `iat`, `exp`, `jti`, `iss`, `aud`; access 15 хв | [SRS-NFR-SEC-01](srs.md#srs-nfr-sec-01) |
| Refresh-токени | 7 діб, у БД зберігається лише SHA-256 токена; ротація при кожному оновленні; повторне використання відкликаного токена відкликає всю родину (`family_id`) і фіксується в аудиті | [SRS-FUN-03](srs.md#srs-fun-03) |

### 2.4.2 Авторизація: guards і RBAC

Авторизація виконується на двох рівнях. **Рольовий (RBAC):** залежність `require_role("admin")` підключається до всіх маршрутів каталогу (`POST /coworkings`, `/zones`, `/workspaces`, `PATCH /workspaces/{id}`, `PUT /workspaces/{id}/neighbors`); роль береться з перевіреного JWT. **Об'єктний (BOLA/IDOR):** кожен запит до ресурсу користувача фільтрується за власником на рівні SQL, а не після вибірки.

| Ресурс | Правило доступу | Реалізація | Відповідь для чужого ресурсу |
| --- | --- | --- | --- |
| `bookings/{booking_id}` | Власник або `admin` | `WHERE id = :id AND (user_id = :sub OR :role = 'admin')` | 404 (не розкриває існування) |
| `holds/{hold_token}` | Лише власник | Значення ключа Redis містить `user_id`; Lua-скрипт порівнює перед `DEL` | 404 |
| `assistant/proposals/{proposal_id}` | Лише власник | `WHERE id = :id AND user_id = :sub` | 404 |
| `bonus/wallets/{coworking_id}` | Лише власний рахунок | `user_id` береться з токена, у шляху відсутній | — |
| `bonus/redemptions` | Лише власне бронювання | `booking_id` перевіряється запитом з `user_id = :sub` | 404 |
| `users/me` | Лише поточний користувач | Ідентифікатор з токена | — |

### 2.4.3 DTO і захист від mass assignment

Для кожної операції визначено окремі схеми запиту й відповіді (`BookingCreate` / `Booking`, `WorkspacePatch` / `Workspace`). Схеми запиту мають `model_config = ConfigDict(extra="forbid")` (в OpenAPI — `additionalProperties: false`), тому поле, яке клієнт не має права задавати, спричиняє 422, а не тихе ігнорування. Поля `id`, `user_id`, `role`, `status` (окрім `cancelled` у `BookingCancel`), `kind`, `balance`, `version` у відповіді, `created_at` встановлюються лише сервером. ORM-моделі ніколи не створюються з `**request.dict()`: сервіс явно переносить дозволені поля. `PATCH /workspaces/{id}` приймає лише `monitors`, `near_window`, `is_active` і обов'язкове `version`.

### 2.4.4 Rate limiting і обмеження ресурсів

| Група маршрутів | Ліміт | Ключ | Відповідь |
| --- | --- | --- | --- |
| `POST /auth/login`, `POST /auth/register` | 5 запитів / хв | IP-адреса (з `X-Forwarded-For`, довірений лише Nginx) | 429 + `Retry-After` |
| Усі автентифіковані маршрути | 100 запитів / хв | `user_id` | 429 |
| `POST /assistant/proposals` | 20 запитів / год | `user_id` | 429 (контроль витрат LLM API) |
| Тіло запиту | ≤ 16 KiB | Nginx `client_max_body_size 16k` + middleware | 413 |
| Текст запиту асистента | 3–500 символів | Схема `AssistantRequest` | 422 |
| Пагінація | `limit` 1–50 (типово 20), непрозорий курсор ≤ 128 символів | Схеми `Limit`, `Cursor` | 422 |

Лічильники зберігаються в Redis (`INCR` + `EXPIRE`), тому ліміт спільний для всіх реплік ([SRS-NFR-SCAL-02](srs.md#srs-nfr-scal-02)).

### 2.4.5 Журналювання аудиту

Технічні журнали (JSON у stdout, [SRS-NFR-OBS-01](srs.md#srs-nfr-obs-01)) і журнал аудиту розділено. Журнал аудиту — таблиця `audit_log` у PostgreSQL з правом лише `INSERT` для ролі застосунку (`REVOKE UPDATE, DELETE ON audit_log FROM app_user`), строк зберігання 12 місяців.

| Подія | Поля, що фіксуються | Що не фіксується |
| --- | --- | --- |
| `auth.login.succeeded` / `auth.login.failed` | `actor_user_id` (якщо відомий), хеш IP, `request_id` | Пароль, email у відкритому вигляді |
| `auth.refresh.reuse_detected` | `user_id`, `family_id` | Токени |
| `user.deleted` | `user_id` | Персональні дані |
| `booking.created` / `booking.cancelled` | `booking_id`, `workspace_id`, інтервал, `kind` | — |
| `bonus.redeemed` / `bonus.restored` | `booking_id`, баланс до і після | — |
| `assistant.proposal.created` / `assistant.proposal.confirmed` | `proposal_id`, тип парсера (`llm` / `rules`), довжина тексту, SHA-256 тексту | Текст запиту |
| `admin.workspace.updated` / `admin.neighbors.set` | `workspace_id`, змінені поля, стара й нова `version` | — |

### 2.4.6 Керування секретами

| Секрет | Де зберігається | Ротація |
| --- | --- | --- |
| `JWT_SIGNING_KEY` | Змінна середовища / Docker secret; у CI — GitHub Secrets | Два ключі (`current`, `previous`) з полем `kid` у заголовку JWT; ротація без розлогінення |
| `DATABASE_URL`, `REDIS_URL` | Змінні середовища | Під час зміни пароля ролі БД |
| `SMTP_PASSWORD` | Змінна середовища Worker | За політикою постачальника |
| `LLM_API_KEY` | Змінна середовища API; ключ з обмеженням витрат на боці постачальника | Щоквартально або за підозри на витік |

У репозиторії зберігається лише `.env.example` без значень; `.env` додано до `.gitignore`. Сканер `gitleaks` запускається в pre-commit і в CI ([SRS-NFR-SEC-06](srs.md#srs-nfr-sec-06)). Секрети не потрапляють у журнали: фільтр логера маскує поля `password`, `token`, `authorization`, `api_key`.

### 2.4.7 Безпека ланцюга постачання (SCA)

| Інструмент | Що перевіряє | Критерій зупинки конвеєра |
| --- | --- | --- |
| `pip-audit`, `npm audit` | Відомі вразливості залежностей Python і JavaScript | Critical / High ([SRS-NFR-SEC-05](srs.md#srs-nfr-sec-05)) |
| Trivy | Образи Docker (ОС і бібліотеки) | Critical / High |
| Dependabot | Щотижневі PR з оновленнями | — |
| CycloneDX | SBOM для кожного релізу | — |
| Bandit, Semgrep | SAST коду Python | High |
| OWASP ZAP (baseline) | DAST розгорнутого стенду | High |

Версії залежностей фіксуються з хешами (`uv lock` / `pip-compile --generate-hashes`), базові образи — за digest.

### 2.4.8 Заголовки, CORS і транспорт

Nginx встановлює `Strict-Transport-Security: max-age=31536000; includeSubDomains`, `Content-Security-Policy: default-src 'self'; frame-ancestors 'none'`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`. SPA і API обслуговуються з одного origin, тому у production запити не є cross-origin; `CORSMiddleware` дозволяє лише origin SPA зі змінної `CORS_ALLOWED_ORIGINS` (у розробці — `http://localhost:5173`), методи `GET, POST, PUT, PATCH, DELETE`, заголовки `Authorization, Content-Type, Idempotency-Key, X-Request-ID`, `allow_credentials = false` (токен передається заголовком, а не cookie).

### 2.4.9 Загрози, специфічні для LLM

| Ризик OWASP LLM Top 10 (2025) | Контроль | Вимога |
| --- | --- | --- |
| LLM01 Prompt Injection | Вихід моделі приймається лише як JSON за схемою `BookingConstraints` з `extra = "forbid"`; модель не має інструментів | [SRS-NFR-SEC-08](srs.md#srs-nfr-sec-08) |
| LLM02 Sensitive Information Disclosure | До LLM передаються лише текст, дата й часовий пояс; текст не зберігається в журналах | [SRS-NFR-SEC-09](srs.md#srs-nfr-sec-09) |
| LLM05 Improper Output Handling | Обмеження перевіряються `ConstraintValidator`; користувач бачить розпізнані обмеження до підтвердження | [SRS-FUN-26](srs.md#srs-fun-26) |
| LLM06 Excessive Agency | Бронювання створює лише детермінований код після явного `confirm` власником | [ADR-004](adr/0004-llm-isolation.md) |
| LLM10 Unbounded Consumption | 20 запитів / год на користувача, `max_tokens = 300`, тайм-аут 5 с, ліміт витрат на ключі | [SRS-NFR-REL-06](srs.md#srs-nfr-rel-06) |

### 2.4.10 Відповідність OWASP API Security Top 10 (2023)

| Ризик | Контроль у системі | Підрозділ |
| --- | --- | --- |
| API1 Broken Object Level Authorization | Фільтр за власником у SQL, 404 для чужих ресурсів | 2.4.2 |
| API2 Broken Authentication | Argon2id, JWT з фіксованим алгоритмом, ротація refresh, ліміт входу | 2.4.1, 2.4.4 |
| API3 Broken Object Property Level Authorization | DTO з `extra = "forbid"`, окремі схеми відповіді | 2.4.3 |
| API4 Unrestricted Resource Consumption | Rate limit, 16 KiB, пагінація ≤ 50, ліміт асистента | 2.4.4 |
| API5 Broken Function Level Authorization | `require_role("admin")` на маршрутах каталогу | 2.4.2 |
| API6 Unrestricted Access to Sensitive Business Flows | Ліміт 8 год / добу, hold 120 с, `Idempotency-Key` | 2.5.4 |
| API7 Server Side Request Forgery | Адреса LLM Provider задається лише конфігурацією; URL від клієнта не приймаються | 2.3.3 |
| API8 Security Misconfiguration | Заголовки безпеки, CORS лише для SPA, RFC 9457 без стеку | 2.4.8 |
| API9 Improper Inventory Management | Єдиний контракт [OpenAPI](api/openapi.yaml), префікс версії `/api/v1` | 2.5 |
| API10 Unsafe Consumption of APIs | Валідація відповіді LLM за схемою, Circuit Breaker | 2.4.9 |

## 2.5 Специфікація міжсервісних контрактів та топологія API-маршрутів

### 2.5.1 Контракт OpenAPI 3.1

Контракт взаємодії розроблено за підходом API-First Design у форматі **OpenAPI 3.1** (YAML). Деталізовану специфікацію операцій зафіксовано у файлі [openapi.yaml](api/openapi.yaml); файл проходить валідацію `openapi-spec-validator` і придатний для генерації серверних заглушок (FastAPI) та клієнтського SDK (TypeScript) для Web SPA.

#### 2.5.1.1 Межі контракту

| Взаємодія (C4, рівень 2) | Протокол | Контракт |
| --- | --- | --- |
| Web SPA → Reverse Proxy → API Application | HTTPS, REST JSON, `Authorization: Bearer <JWT>` | [openapi.yaml](api/openapi.yaml), 24 операції, префікс `/api/v1` |
| Prometheus → API Application | HTTP GET `/metrics` (формат Prometheus) | Поза контрактом REST, лише внутрішня мережа |
| API Application → LLM Provider | HTTPS, OpenAI-сумісний `POST /v1/chat/completions` | Вихідна схема `BookingConstraints` з того самого файлу ([ADR-004](adr/0004-llm-isolation.md)) |
| Scheduler Worker → Email Service | SMTP + STARTTLS | Поза контрактом REST |

#### 2.5.1.2 Склад контракту

| Тег | Операції | Ресурси (іменники у множині) |
| --- | --- | --- |
| `auth` | 5 | `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/users/me` |
| `catalog` | 6 | `/coworkings`, `/coworkings/{coworking_id}/zones`, `/zones/{zone_id}/workspaces`, `/workspaces/{workspace_id}`, `/workspaces/{workspace_id}/neighbors` |
| `bookings` | 7 | `/coworkings/{coworking_id}/availability`, `/holds`, `/holds/{hold_token}`, `/bookings`, `/bookings/{booking_id}` |
| `bonus` | 2 | `/bonus/wallets/{coworking_id}`, `/bonus/redemptions` |
| `assistant` | 2 | `/assistant/proposals`, `/assistant/proposals/{proposal_id}/confirm` |
| `health` | 2 | `/health/live`, `/health/ready` |

Методи HTTP відповідають семантиці ресурсів: `GET` — читання без побічних ефектів, `POST` — створення ресурсу (бронювання, hold, пропозиції, використання бонусу), `PATCH` — часткова зміна (скасування бронювання, зміна місця), `PUT` — повна заміна множини сусідів місця, `DELETE` — зняття hold і видалення облікового запису. Дія «підтвердити пропозицію» моделюється як створення бронювань із ресурсу пропозиції (`POST …/confirm`), оскільки вона не є ідемпотентною зміною стану одного ресурсу.

#### 2.5.1.3 Безпека та обробка помилок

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

#### 2.5.1.4 Фрагмент контракту: створення бронювання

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

### 2.5.2 Матриця маршрутів API (карта інтерфейсних маршрутів)

Матриця відповідає специфікації [openapi.yaml](api/openapi.yaml) (OpenAPI 3.1, 24 операції, версія 1.2.0). Відповідність перевіряється скриптом [check_api_matrix.py](../scripts/check_api_matrix.py): кожна пара «метод + URI» специфікації повинна бути в таблиці, і навпаки. Колонка «Доступ»: `public` — без токена, `user` — будь-який автентифікований користувач, `admin` — лише адміністратор.

| ID | Метод | URI | Payload (тіло / параметри) | Доступ | Призначення | Контейнер / компонент | Вимоги |
| --- | --- | --- | --- | --- | --- | --- | --- |
| API-01 | POST | `/api/v1/auth/register` | `RegisterRequest {email, password, full_name}` | public | Реєстрація | API Application / AuthRouter → AuthService | [SRS-FUN-01](srs.md#srs-fun-01) |
| API-02 | POST | `/api/v1/auth/login` | `LoginRequest {email, password}` | public | Видача пари JWT | API Application / AuthRouter → AuthService | [SRS-FUN-02](srs.md#srs-fun-02) |
| API-03 | POST | `/api/v1/auth/refresh` | `RefreshRequest {refresh_token}` | public | Ротація refresh-токена | API Application / AuthRouter → AuthService | [SRS-FUN-03](srs.md#srs-fun-03) |
| API-04 | POST | `/api/v1/auth/logout` | `RefreshRequest {refresh_token}` | user | Відкликання refresh-токена | API Application / AuthRouter → AuthService | [SRS-FUN-03](srs.md#srs-fun-03) |
| API-05 | DELETE | `/api/v1/users/me` | — | user | Видалення облікового запису з анонімізацією | API Application / AuthRouter → AuthService | [SRS-FUN-05](srs.md#srs-fun-05) |
| API-06 | GET | `/api/v1/coworkings` | `cursor`, `limit` | user | Перелік коворкінгів | API Application / CatalogRouter → CatalogService | [SRS-FUN-09](srs.md#srs-fun-09) |
| API-07 | POST | `/api/v1/coworkings` | `CoworkingCreate {name, timezone, opens_at, closes_at, assistant_weights?}` | admin | Створення коворкінгу | API Application / CatalogRouter → CatalogService | [SRS-FUN-06](srs.md#srs-fun-06) |
| API-08 | POST | `/api/v1/coworkings/{coworking_id}/zones` | `ZoneCreate {name, is_quiet}` | admin | Створення зони | API Application / CatalogRouter → CatalogService | [SRS-FUN-06](srs.md#srs-fun-06) |
| API-09 | POST | `/api/v1/zones/{zone_id}/workspaces` | `WorkspaceCreate {code, type, monitors, near_window}` | admin | Створення місця з характеристиками | API Application / CatalogRouter → CatalogService | [SRS-FUN-06](srs.md#srs-fun-06), [SRS-FUN-34](srs.md#srs-fun-34) |
| API-10 | PATCH | `/api/v1/workspaces/{workspace_id}` | `WorkspacePatch {version, monitors?, near_window?, is_active?}` | admin | Зміна / деактивація місця | API Application / CatalogRouter → CatalogService | [SRS-FUN-07](srs.md#srs-fun-07), [SRS-FUN-08](srs.md#srs-fun-08) |
| API-11 | PUT | `/api/v1/workspaces/{workspace_id}/neighbors` | `NeighborsUpdate {neighbor_ids[≤ 8]}` | admin | Задання сусідства місця | API Application / CatalogRouter → CatalogService | [SRS-FUN-34](srs.md#srs-fun-34) |
| API-12 | GET | `/api/v1/coworkings/{coworking_id}/availability` | `start`, `end`, `zone_id`, `type`, `min_monitors`, `quiet`, `near_window`, `cursor`, `limit` | user | Вільні місця для інтервалу | API Application / BookingRouter → AvailabilitySearch | [SRS-FUN-09](srs.md#srs-fun-09), [SRS-NFR-PERF-01](srs.md#srs-nfr-perf-01) |
| API-13 | POST | `/api/v1/holds` | `HoldRequest {workspace_id, interval}` | user | Hold місця на 120 с | API Application / BookingRouter → BookingService → Redis | [SRS-FUN-10](srs.md#srs-fun-10) |
| API-14 | DELETE | `/api/v1/holds/{hold_token}` | — | user | Зняття власного hold | API Application / BookingRouter → BookingService → Redis | [SRS-FUN-10](srs.md#srs-fun-10) |
| API-15 | POST | `/api/v1/bookings` | `BookingCreate {workspace_id, interval, hold_token?}` + `Idempotency-Key` | user | Створення бронювання | API Application / BookingRouter → BookingService → PostgreSQL | [SRS-FUN-11](srs.md#srs-fun-11)–[SRS-FUN-14](srs.md#srs-fun-14), [SRS-FUN-20](srs.md#srs-fun-20), [SRS-FUN-21](srs.md#srs-fun-21) |
| API-16 | GET | `/api/v1/bookings` | `coworking_id`, `zone_id`, `status`, `date`, `cursor`, `limit` | user / admin | Історія бронювань; фільтри для admin | API Application / BookingRouter → BookingService | [SRS-FUN-16](srs.md#srs-fun-16) |
| API-17 | GET | `/api/v1/bookings/{booking_id}` | — | user (власник) / admin | Перегляд бронювання | API Application / BookingRouter → BookingService | [SRS-FUN-16](srs.md#srs-fun-16), [SRS-NFR-SEC-04](srs.md#srs-nfr-sec-04) |
| API-18 | PATCH | `/api/v1/bookings/{booking_id}` | `BookingCancel {status: "cancelled"}` | user (власник) | Скасування бронювання | API Application / BookingRouter → BookingService | [SRS-FUN-15](srs.md#srs-fun-15), [SRS-FUN-23](srs.md#srs-fun-23) |
| API-19 | GET | `/api/v1/bonus/wallets/{coworking_id}` | — | user | Стан бонусного рахунку | API Application / BonusRouter → BonusService | [SRS-FUN-19](srs.md#srs-fun-19), [SRS-NFR-PERF-03](srs.md#srs-nfr-perf-03) |
| API-20 | POST | `/api/v1/bonus/redemptions` | `RedemptionRequest {booking_id}` + `Idempotency-Key` | user (власник) | Безкоштовна година | API Application / BonusRouter → BonusService | [SRS-FUN-22](srs.md#srs-fun-22) |
| API-21 | POST | `/api/v1/assistant/proposals` | `AssistantRequest {coworking_id, text ≤ 500}` | user | Розбір запиту, підбір, пояснення, hold | API Application / AssistantRouter → AssistantService → LLM Provider | [SRS-FUN-25](srs.md#srs-fun-25)–[SRS-FUN-31](srs.md#srs-fun-31), [SRS-FUN-33](srs.md#srs-fun-33) |
| API-22 | POST | `/api/v1/assistant/proposals/{proposal_id}/confirm` | `ProposalConfirm {rank: 1–3}` + `Idempotency-Key` | user (власник) | Бронювання пропозиції «усе або нічого» | API Application / AssistantRouter → BookingService | [SRS-FUN-32](srs.md#srs-fun-32) |
| API-23 | GET | `/health/live` | — | public (внутрішня мережа) | Liveness | API Application | [SRS-NFR-REL-03](srs.md#srs-nfr-rel-03) |
| API-24 | GET | `/health/ready` | — | public (внутрішня мережа) | Readiness: PostgreSQL і Redis | API Application | [SRS-NFR-REL-03](srs.md#srs-nfr-rel-03) |

Маршрути `/health/*` і `/metrics` не проксіюються Nginx назовні та доступні лише в мережі Docker.

### 2.5.3 Потоки даних (Data Flows)

**DF-01. Бронювання вручну (критичний пакет — `POST /api/v1/bookings`).**

1. Web SPA формує JSON `BookingCreate` (≈ 200 байт) і надсилає HTTPS `POST /api/v1/bookings` із заголовками `Authorization: Bearer <JWT>`, `Idempotency-Key: <UUID>`, `Content-Type: application/json`. SPA і API мають один origin, тому preflight CORS не виконується.
2. Nginx термінує TLS 1.2+, перевіряє `client_max_body_size 16k` (перевищення → 413), додає `X-Request-ID`, `X-Forwarded-For` і проксіює запит на `api:8000` у внутрішній мережі Docker.
3. Middleware API повторно перевіряє розмір тіла, збільшує лічильник `rl:user:{user_id}:{minute}` у Redis (понад 100 / хв → 429 з `Retry-After`).
4. Auth Guard перевіряє підпис HS256, `exp`, `aud`, `iss`; `user_id` береться лише з токена, у тілі чи URL його немає (захист від IDOR).
5. DTO `BookingCreate` (`extra = "forbid"`) відхиляє зайві поля (захист від mass assignment); значення передаються в SQL лише параметрами asyncpg (захист від SQL-ін'єкцій).
6. `BookingService` виконує транзакцію PostgreSQL (алгоритм A-1); результат — 201 `BookingCreated` або RFC 9457 з `request_id`.
7. Відповідь проходить назад через Nginx; у журналах фіксуються метод, шлях, статус, тривалість, `request_id`, без тіла запиту і токена.

**DF-02. Бронювання через Smart Booking Assistant.**

```mermaid
sequenceDiagram
  autonumber
  actor R as Резидент
  participant SPA as Web SPA
  participant API as API Application
  participant LLM as LLM Provider
  participant RD as Redis
  participant PG as PostgreSQL
  R->>SPA: Текст запиту
  SPA->>API: POST /assistant/proposals {coworking_id, text}
  API->>RD: INCR rl:assistant:{user_id}
  API->>LLM: text, дата, часовий пояс (JSON Schema)
  LLM-->>API: BookingConstraints JSON
  API->>PG: SELECT кандидатів (hard-фільтр)
  API->>API: Оцінка, групи, пояснення
  API->>RD: SET hold:{ws}:{start} NX PX 120000
  API->>PG: INSERT assistant_proposals
  API-->>SPA: 201 Proposal (до 3 варіантів)
  R->>SPA: Обирає варіант
  SPA->>API: POST /proposals/{id}/confirm {rank} + Idempotency-Key
  API->>PG: BEGIN … INSERT bookings … COMMIT
  API->>RD: Зняття hold (Lua)
  API-->>SPA: 201 Booking[]
```

**DF-03. Завершення та нарахування балів (Scheduler Worker).** Кожні 60 с Worker вибирає `SELECT … FROM bookings WHERE status = 'confirmed' AND upper(period) <= now() FOR UPDATE SKIP LOCKED LIMIT 100`, переводить їх у `completed`, нараховує `min(5 × години, 100 − баланс)` з записом `accrual` (`UNIQUE (booking_id, type)`) і за досягнення 100 надсилає лист через SMTP поза транзакцією.

### 2.5.4 Наскрізні правила обміну даними

| Правило | Значення | Де забезпечується |
| --- | --- | --- |
| Max Body Size | 16 KiB | Nginx `client_max_body_size 16k` → 413; `BodySizeLimitMiddleware`; відповідь `PayloadTooLarge` в OpenAPI |
| Формат даних | `application/json`, UTF-8; помилки — `application/problem+json` (RFC 9457) | FastAPI, глобальний обробник |
| Час | ISO 8601 з часовим поясом; зберігання `timestamptz` (UTC); правила доби — у часовому поясі коворкінгу | DTO, `QuotaPolicy` |
| Пагінація | Курсорна: `cursor` (непрозорий, base64 від `(created_at, id)`), `limit` 1–50, типово 20; відповідь містить `next_cursor` | Схеми `Cursor`, `Limit` |
| CORS | Лише origin SPA; `allow_credentials = false` | `CORSMiddleware` (2.4.8) |
| IDOR / BOLA | Фільтр за власником у SQL; 404 для чужого ресурсу; UUID v4 як ідентифікатори | Auth Guard, репозиторії (2.4.2) |
| Ідемпотентність | `Idempotency-Key` (UUID) обов'язковий для API-15, API-20, API-22; результат першої обробки зберігається 24 год; той самий ключ з іншим тілом → 422 | `IdempotencyStore` |
| Автентифікація | `Authorization: Bearer <JWT>` для всіх маршрутів, крім API-01–API-03, API-23, API-24 | Auth Guard |
| Кореляція | `X-Request-ID` у запиті та відповіді, поле `request_id` у Problem Details | Middleware |

## 2.6 Моделювання користувацького досвіду та транзакційних сценаріїв (Use Cases)

### 2.6.1 Діаграма прецедентів

Діаграму побудовано в CASE-інструменті StarUML за нотацією UML 2.5 (файл моделі [usecase.mdj](uml/usecase.mdj)); зображення нижче — експорт тієї самої моделі. Межа системи (Subject) — прямокутник «CoWork Booking System». Первинні актори, що ініціюють прецеденти, розміщені ліворуч; вторинні актори, до яких звертається система, — праворуч. Асоціації спрямовані: від первинного актора до прецедента і від прецедента до вторинного актора.

![Діаграма прецедентів CoWork Booking System](uml/usecase.png)

| Актор | Тип | Опис |
| --- | --- | --- |
| Гість | Первинний | Неавтентифікований відвідувач: реєстрація та вхід |
| Резидент | Первинний | Автентифікований користувач з роллю `user` |
| Адміністратор | Первинний | Наслідує всі прецеденти Резидента (узагальнення) і керує каталогом |
| Таймер (Scheduler) | Первинний | Scheduler Worker, що ініціює завершення бронювань за розкладом |
| LLM Provider | Вторинний | Зовнішній API, до якого система звертається для розбору тексту |
| Email Service | Вторинний | Зовнішній SMTP-relay для сповіщень |

| Відношення | Значення | Обґрунтування |
| --- | --- | --- |
| UC-04, UC-05 «include» UC-14, UC-12 | Hold і перевірка ліміту 8 год обов'язкові для будь-якого бронювання (спільний код) | [SRS-FUN-10](srs.md#srs-fun-10), [SRS-FUN-14](srs.md#srs-fun-14) |
| UC-05 «include» UC-13, UC-16 | Розбір запиту та оптимізація — обов'язкові кроки асистента | [SRS-FUN-25](srs.md#srs-fun-25), [SRS-FUN-28](srs.md#srs-fun-28) |
| UC-09 «extend» UC-04 | Безкоштовна година — необов'язкове продовження бронювання за балансу 100 | [SRS-FUN-22](srs.md#srs-fun-22) |
| UC-15 «extend» UC-05 | Уточнення лише за неповних обмежень | [SRS-FUN-26](srs.md#srs-fun-26) |
| UC-06 «extend» UC-05 | Підбір групи лише за запиту на 2–6 місць | [SRS-FUN-29](srs.md#srs-fun-29) |
| UC-18 «extend» UC-13 | Резервний розбір лише за відмови LLM Provider (EF-05A) | [SRS-FUN-33](srs.md#srs-fun-33) |
| UC-17 «extend» UC-11 | Сповіщення лише в момент досягнення 100 балів | [SRS-FUN-24](srs.md#srs-fun-24) |
| Адміністратор → Резидент (узагальнення) | Адміністратор має права Резидента | [SRS-FUN-04](srs.md#srs-fun-04) |

Нижче наведено специфікації трьох критичних прецедентів: UC-04 (конкурентне бронювання), UC-05 (Smart Booking Assistant) і UC-09 (бонусна програма). Альтернативні потоки (AF) мають тип 1 — зміна бізнес-параметрів користувачем, або тип 2 — помилка бізнес-валідації на сервері; прості помилки інтерфейсу (порожні поля, некоректний формат) блокуються на рівні UI і DTO та до AF не входять. Виняткові потоки (EF) описують технічні збої, за яких мета прецедента не досягається.

### 2.6.2 Специфікація UC-04 «Забронювати місце вручну»

| Атрибут | Значення |
| --- | --- |
| ID та назва | UC-04: Забронювати місце вручну |
| Первинний актор | Резидент (або Адміністратор через узагальнення) |
| Вторинні актори | — |
| Короткий опис | Резидент обирає конкретне місце й інтервал і отримує гарантоване бронювання без перетину з іншими; система перевіряє робочі години, денний ліміт 8 год і повідомляє про стан бонусної шкали |
| Вимоги | [SRS-FUN-10](srs.md#srs-fun-10)–[SRS-FUN-14](srs.md#srs-fun-14), [SRS-FUN-20](srs.md#srs-fun-20), [SRS-FUN-21](srs.md#srs-fun-21), [SRS-NFR-CONS-01](srs.md#srs-nfr-cons-01), [SRS-NFR-CONS-02](srs.md#srs-nfr-cons-02) |
| Передумови (продуктові) | Резидент автентифікований, роль `user` або `admin`; відкрито екран пошуку місць коворкінгу; у коворкінгу є хоча б одне активне місце (`workspaces.is_active = true`); обраний інтервал лежить у межах робочих годин і не в минулому |
| Передумови (інфраструктурні) | Access-токен дійсний (`exp` > now); `GET /health/ready` повертає 200 (PostgreSQL і Redis доступні); обмеження `bookings_no_overlap` і розширення `btree_gist` створено міграцією; рядок `bonus_wallets` для пари (користувач, коворкінг) існує або створюється в кроці 6 |
| Тригер | Резидент обирає місце й інтервал у списку вільних місць |

**Main Success Scenario (Happy Path):**

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | Обирає коворкінг, дату 27.11.2026 та інтервал 10:00–13:00 | SPA викликає `GET /api/v1/coworkings/{coworking_id}/availability?start=2026-11-27T10:00:00+02:00&end=2026-11-27T13:00:00+02:00&limit=20`; Auth Guard перевіряє JWT; API виконує `SELECT w.id, w.code FROM workspaces w JOIN zones z ON z.id = w.zone_id WHERE z.coworking_id = :c AND w.is_active AND NOT EXISTS (SELECT 1 FROM bookings b WHERE b.workspace_id = w.id AND b.status <> 'cancelled' AND b.period && tstzrange(:s, :e, '[)'))` (GiST-індекс) і повертає 200 зі сторінкою місць і `next_cursor` |
| 2 | Обирає місце A-07 | SPA викликає `POST /api/v1/holds {workspace_id, interval}`; API виконує `SET hold:{workspace_id}:2026-11-27T08:00Z '{"token","user_id"}' NX PX 120000` і повертає 201 `{hold_token, expires_at}`; SPA показує таймер 120 с |
| 3 | Натискає «Підтвердити» | SPA викликає `POST /api/v1/bookings {workspace_id, interval, hold_token}` із заголовком `Idempotency-Key: <UUID>` |
| 4 | — | Middleware перевіряє розмір тіла (≤ 16 KiB) і `INCR rl:user:{user_id}:{minute}` ≤ 100; DTO `BookingCreate` перевіряє тривалість 3 год ∈ [1; 8] і кратність 30 хв; `GET idem:{user_id}:{key}` повертає `nil` |
| 5 | — | Hold належить користувачу (`HoldStore.owner = user_id`) |
| 6 | — | `BEGIN`; `INSERT INTO bonus_wallets (user_id, coworking_id, balance) VALUES (:u, :c, 0) ON CONFLICT DO NOTHING`; `SELECT balance FROM bonus_wallets WHERE user_id = :u AND coworking_id = :c FOR UPDATE` → 90 |
| 7 | — | `OpeningHoursPolicy`: 10:00–13:00 ⊂ `opens_at`–`closes_at`; `QuotaPolicy`: `SELECT COALESCE(SUM(upper(period) - lower(period)), '0') FROM bookings WHERE user_id = :u AND coworking_id = :c AND kind = 'regular' AND status IN ('confirmed', 'completed') AND period && tstzrange(:day_start, :day_end)` = 2 год; 2 + 3 ≤ 8 |
| 8 | — | `INSERT INTO bookings (id, user_id, workspace_id, period, kind, status) VALUES (:id, :u, :w, tstzrange(:s, :e, '[)'), 'regular', 'confirmed')` (тригер заповнює `coworking_id`, `EXCLUDE` не порушено); `INSERT INTO audit_log (action, resource_type, resource_id, actor_user_id, request_id) VALUES ('booking.created', 'booking', :id, :u, :rid)`; `COMMIT` |
| 9 | — | Lua-скрипт знімає hold з перевіркою токена; `BonusService.cap_warnings(balance = 90, hours = 3)` → `BONUS_CAP_PARTIAL`, `points_to_accrue = 10`; `SET idem:{user_id}:{key} {response} EX 86400` |
| 10 | Бачить підтвердження і шкалу бонусів | API повертає 201 `BookingCreated {booking, warnings[]}`; SPA показує бронювання і попередження |

**Постумови:** у `bookings` існує рівно один запис `confirmed` для місця A-07 та інтервалу; сумарна оплачувана тривалість користувача за добу — 5 год ≤ 8; hold знято (ключ Redis видалено); у `audit_log` є запис `booking.created`; ключ ідемпотентності зберігає відповідь 24 год, тому повтор запиту не створить дубль; бонусний баланс не змінився (бали нараховуються лише після завершення, UC-11).

**Альтернативні потоки:**

| Атрибут | AF-04A |
| --- | --- |
| Тип | 1 — зміна бізнес-параметрів |
| Старт із кроку Happy Path | 9 |
| Умова-тригер | `balance = 100` (шкалу заповнено) |
| Повернення на крок | 10 або UC-09 |

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | — | `BonusService.cap_warnings` додає `BONUS_CAP_REACHED` з діями `redeem_now`, `keep` |
| 2 | Обирає «Використати зараз» | SPA запускає UC-09 для створеного бронювання |
| 3 | Обирає «Залишити» | Запит не надсилається; повернення на крок 10 |

| Атрибут | AF-04B |
| --- | --- |
| Тип | 2 — помилка бізнес-валідації |
| Старт із кроку Happy Path | 7 |
| Умова-тригер | `used + d > 8` (перевищено денний ліміт) |
| Повернення на крок | 1 |

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | — | `ROLLBACK`; 422 `DAILY_LIMIT_EXCEEDED`, `detail`: «Доступно 1 год на 27.11.2026» |
| 2 | Зменшує інтервал або обирає іншу дату | Повернення на крок 1 з новими параметрами |

| Атрибут | AF-04C |
| --- | --- |
| Тип | 2 — помилка бізнес-валідації |
| Старт із кроку Happy Path | 7 |
| Умова-тригер | Інтервал виходить за `opens_at`–`closes_at` |
| Повернення на крок | 1 |

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | — | `ROLLBACK`; 422 `OUTSIDE_OPENING_HOURS` з робочими годинами коворкінгу |
| 2 | Обирає інтервал у межах робочих годин | Повернення на крок 1 |

| Атрибут | AF-04D |
| --- | --- |
| Тип | 2 — помилка бізнес-валідації |
| Старт із кроку Happy Path | 2 |
| Умова-тригер | Місце утримує інший користувач (`SET NX` повернув `nil`) |
| Повернення на крок | 1 |

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | — | 409 `BOOKING_CONFLICT`; SPA оновлює список вільних місць |
| 2 | Обирає інше місце | Повернення на крок 2 |

**Виняткові потоки:**

| Атрибут | EF-04A |
| --- | --- |
| Назва збою | Паралельне бронювання того самого місця |
| Умова тригеру | Інша транзакція зафіксувала перетинний інтервал між кроками 2 і 8 (hold не встановлено або прострочено); `INSERT` повертає SQLSTATE `23P01` |

| Крок | Дії для UI / користувача | Технічні дії сервера та БД |
| --- | --- | --- |
| 1 | — | `ROLLBACK` усієї транзакції: рядок рахунку розблоковано, запис аудиту не створено |
| 2 | Повідомлення «Місце щойно зайняли. Оберіть інше» | Адаптер перетворює `23P01` на `BookingConflict` → 409; ключ ідемпотентності зберігає відповідь 409, тому повтор не змінює стан |

| Атрибут | EF-04B |
| --- | --- |
| Назва збою | Втрата з'єднання з PostgreSQL або взаємне блокування |
| Умова тригеру | Під час кроків 6–8 SQLSTATE `08006` (з'єднання) або `40P01` (deadlock) |

| Крок | Дії для UI / користувача | Технічні дії сервера та БД |
| --- | --- | --- |
| 1 | Індикатор очікування | `ROLLBACK` (або відкат сервером БД за розриву з'єднання); до 3 спроб транзакції з паузами 200 і 400 мс між ними (алгоритм A-1) |
| 2 | Якщо повтори невдалі: «Сервіс тимчасово недоступний, спробуйте ще раз» | 503 `SERVICE_UNAVAILABLE`; ключ ідемпотентності не зберігається; hold не знімається і спливає через 120 с; помилка з `request_id` у журналі та метрика `db_errors_total` |
| 3 | Повторне натискання «Підтвердити» | Той самий `Idempotency-Key`; повернення на крок 4 Happy Path |

| Атрибут | EF-04C |
| --- | --- |
| Назва збою | Відмова Redis |
| Умова тригеру | `SET … NX PX` або `GET idem:*` завершується помилкою з'єднання |

| Крок | Дії для UI / користувача | Технічні дії сервера та БД |
| --- | --- | --- |
| 1 | Повідомлення «Попереднє утримання місця недоступне» | `POST /holds` → 503 `HOLD_UNAVAILABLE`; подія в журналі |
| 2 | Підтверджує бронювання без таймера | `POST /bookings` без `hold_token`; перевірка ідемпотентності пропускається; гарантію відсутності перетинів дає `EXCLUDE` (кроки 6–8 без змін) |

### 2.6.3 Специфікація UC-05 «Забронювати через AI-асистента»

| Атрибут | Значення |
| --- | --- |
| ID та назва | UC-05: Забронювати через AI-асистента |
| Первинний актор | Резидент |
| Вторинні актори | LLM Provider (через UC-13) |
| Короткий опис | Резидент формулює потребу звичайним текстом; система перетворює текст на обмеження, підбирає до 3 оптимальних варіантів (окремі місця або групу поруч), пояснює вибір і бронює обраний варіант за принципом «усе або нічого» |
| Вимоги | [SRS-FUN-25](srs.md#srs-fun-25)–[SRS-FUN-33](srs.md#srs-fun-33), [SRS-BR-10](srs.md#srs-br-10)–[SRS-BR-14](srs.md#srs-br-14), [SRS-NFR-PERF-04](srs.md#srs-nfr-perf-04), [SRS-NFR-REL-06](srs.md#srs-nfr-rel-06), [SRS-NFR-SEC-08](srs.md#srs-nfr-sec-08) |
| Передумови (продуктові) | Резидент автентифікований (роль `user`); відкрито форму асистента; адміністратор задав характеристики місць і граф сусідства ([SRS-FUN-34](srs.md#srs-fun-34)); за останню годину Резидент надіслав менше 20 запитів асистенту |
| Передумови (інфраструктурні) | Access-токен дійсний; PostgreSQL і Redis доступні (`/health/ready` = 200); `LLM_API_KEY` налаштовано, стан Circuit Breaker (`cb:llm`) — закритий; у `coworkings.assistant_weights` є ваги оцінки |
| Тригер | Резидент вводить текстовий запит і натискає «Підібрати» |

**Main Success Scenario (Happy Path):**

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | Вводить «Завтра з 10 до 14 два місця поруч біля вікна, бажано в тихій зоні» | SPA викликає `POST /api/v1/assistant/proposals {"coworking_id": "…", "text": "…"}` |
| 2 | — | Middleware: тіло ≤ 16 KiB, `INCR rl:assistant:{user_id}:{hour}` = 3 ≤ 20; Auth Guard перевіряє JWT; DTO `AssistantRequest` (3–500 символів, `extra = "forbid"`) |
| 3 | — | `LlmConstraintExtractor` викликає `POST {LLM_BASE_URL}/v1/chat/completions` з `temperature = 0`, `max_tokens = 300`, `response_format = {type: "json_schema", schema: BookingConstraints}`; повідомлення — системна інструкція, текст, дата 26.11.2026, часовий пояс `Europe/Kyiv`; тайм-аут 5 с (алгоритм A-2) |
| 4 | — | `BookingConstraints.model_validate_json(...)` → `{date: "2026-11-27", start_time: "10:00", end_time: "14:00", seats: 2, required: ["near_window"], preferred: ["quiet"]}`; `cb.failures := 0` |
| 5 | — | `ConstraintValidator`: 4 год ∈ [1; 8]; 10:00–14:00 ⊂ робочі години; денний ліміт: наявні 0 год + 2 місця × 4 год = 8 ≤ 8 (запит з кроку 7 UC-04) |
| 6 | — | `AvailabilitySearch`: `SELECT w.id, w.monitors, w.near_window, z.is_quiet FROM workspaces w JOIN zones z ON z.id = w.zone_id WHERE z.coworking_id = :c AND w.is_active AND w.type = 'desk' AND w.near_window AND NOT EXISTS (SELECT 1 FROM bookings b WHERE b.workspace_id = w.id AND b.status <> 'cancelled' AND b.period && tstzrange(:s, :e, '[)'))`; `MGET hold:{id}:{start}` відкидає місця з чужим hold → 14 кандидатів |
| 7 | — | `SELECT workspace_id, neighbor_id FROM workspace_neighbors WHERE workspace_id = ANY(:ids) OR neighbor_id = ANY(:ids)`; `HeuristicAllocationStrategy` обчислює `score` кожного кандидата і будує групи з 2 сусідніх місць (алгоритм A-3, ≤ 150 мс) |
| 8 | — | `ExplanationBuilder`: «Обидва місця біля вікна (обов'язково), у тихій зоні (+3 × 2), не створюють вільних вікон коротших за 1 год; варіант 2 нижчий, бо залишає вікно 30 хв (−4 × 0,5)» |
| 9 | — | Для місць кожного варіанта `SET hold:{ws}:{start} NX PX 120000`; `INSERT INTO assistant_proposals (id, user_id, coworking_id, constraints, parser, options, status, expires_at) VALUES (…, 'llm', …, 'pending', now() + interval '120 seconds')`; аудит `assistant.proposal.created` (довжина і SHA-256 тексту) |
| 10 | Бачить до 3 карток з поясненнями й таймером | API повертає 201 `Proposal {proposal_id, constraints, parser: "llm", options[], expires_at}` |
| 11 | Обирає варіант 1 | SPA викликає `POST /api/v1/assistant/proposals/{proposal_id}/confirm {"rank": 1}` з `Idempotency-Key` |
| 12 | — | `BEGIN`; `SELECT … FROM assistant_proposals WHERE id = :p AND user_id = :u AND status = 'pending' AND expires_at > now() FOR UPDATE`; `SELECT … FROM bonus_wallets … FOR UPDATE`; повторна перевірка ліміту 8 год |
| 13 | — | `INSERT INTO bookings (…) VALUES (:id1, …, 'regular', 'confirmed'), (:id2, …, 'regular', 'confirmed')`; `UPDATE assistant_proposals SET status = 'confirmed' WHERE id = :p`; аудит `assistant.proposal.confirmed`; `COMMIT` |
| 14 | Бачить підтвердження двох бронювань | Lua знімає hold усіх варіантів пропозиції; API повертає 201 `BookingCreatedList {bookings[2], warnings[]}` |

**Постумови:** створено 2 бронювання в одній транзакції (або жодного); пропозиція має статус `confirmed`; hold усіх варіантів знято; у журналі аудиту є записи створення і підтвердження пропозиції без тексту запиту; лічильник запитів асистента збільшено на 1.

**Альтернативні потоки:**

| Атрибут | AF-05A |
| --- | --- |
| Тип | 2 — помилка бізнес-валідації |
| Старт із кроку Happy Path | 4 |
| Умова-тригер | Обмеження неповні: `M := {date, start_time, end_time} ∩ {f \| C.f = NULL} ≠ ∅` |
| Повернення на крок | 1 |

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | — | 200 `Clarification {code: "CLARIFICATION_REQUIRED", missing: ["start_time", "end_time"], question: "На який час потрібні місця?"}` (UC-15); стан не змінюється |
| 2 | Доповнює текст: «з 10 до 14» | Повернення на крок 1 |

| Атрибут | AF-05B |
| --- | --- |
| Тип | 1 — зміна бізнес-параметрів |
| Старт із кроку Happy Path | 1 |
| Умова-тригер | Запит на одне місце (`seats = 1`) |
| Повернення на крок | 8 |

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | Вводить «завтра з 9 до 12 місце з двома моніторами» | Кроки 2–6 без змін; UC-06 не виконується |
| 2 | — | A-3 ранжує окремі місця (гілка `N = 1`); повернення на крок 8 |

| Атрибут | AF-05C |
| --- | --- |
| Тип | 2 — помилка бізнес-валідації |
| Старт із кроку Happy Path | 5 |
| Умова-тригер | `used + seats · d > 8` (наприклад, 3 місця × 4 год) |
| Повернення на крок | 1 |

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | — | 422 `DAILY_LIMIT_EXCEEDED` з доступним залишком годин |
| 2 | Зменшує кількість місць або тривалість | Повернення на крок 1 |

| Атрибут | AF-05D |
| --- | --- |
| Тип | 2 — помилка бізнес-валідації |
| Старт із кроку Happy Path | 7 |
| Умова-тригер | Немає кандидатів або зв'язної групи з `N` місць (`P = ∅`) |
| Повернення на крок | 1 |

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | — | 200 `Clarification` з пропозицією послабити обмеження («Без умови “біля вікна” доступні 3 групи») |
| 2 | Змінює текст запиту | Повернення на крок 1 |

| Атрибут | AF-05E |
| --- | --- |
| Тип | 1 — зміна бізнес-параметрів |
| Старт із кроку Happy Path | 11 |
| Умова-тригер | Резидент обирає варіант 2 або 3 |
| Повернення на крок | 12 |

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | Натискає «Забронювати» на картці варіанта 2 | `POST …/confirm {"rank": 2}`; повернення на крок 12 |

**Виняткові потоки:**

| Атрибут | EF-05A |
| --- | --- |
| Назва збою | Відмова або тайм-аут LLM Provider |
| Умова тригеру | Немає відповіді за 5 с після 1 повтору, HTTP 5xx або JSON не відповідає схемі `BookingConstraints` |

| Крок | Дії для UI / користувача | Технічні дії сервера та БД |
| --- | --- | --- |
| 1 | Індикатор «Аналізую запит» | `cb.failures := cb.failures + 1` у Redis; за `cb.failures ≥ 5` → `cb.open_until := now() + 60 с` (наступні запити не звертаються до LLM) |
| 2 | — | Розбір виконує `RuleBasedConstraintExtractor` (UC-18); у відповіді `parser: "rules"`; метрика `assistant_fallback_total` |
| 3 | Бачить пропозиції з позначкою «Розібрано спрощеним парсером» | Повернення на крок 5 Happy Path; якщо резервний розбір неповний — AF-05A |

| Атрибут | EF-05B |
| --- | --- |
| Назва збою | Місце зайняте паралельним бронюванням під час підтвердження |
| Умова тригеру | Крок 13: `INSERT` хоча б одного бронювання повертає SQLSTATE `23P01` (hold не встановлено через EF-05D або чужий запит без hold) |

| Крок | Дії для UI / користувача | Технічні дії сервера та БД |
| --- | --- | --- |
| 1 | — | `ROLLBACK` усіх `INSERT` групи: жодне бронювання не створено, статус пропозиції `pending` |
| 2 | «Одне з місць щойно зайняли. Оберіть інший варіант» | 409 `BOOKING_CONFLICT` з `workspace_id`; SPA вимикає картку варіанта; повернення на крок 11 або 1 |

| Атрибут | EF-05C |
| --- | --- |
| Назва збою | Пропозицію прострочено |
| Умова тригеру | Крок 12: `expires_at ≤ now()` |

| Крок | Дії для UI / користувача | Технічні дії сервера та БД |
| --- | --- | --- |
| 1 | «Час на підтвердження минув» | `ROLLBACK`; 410 `PROPOSAL_EXPIRED`; Worker переводить пропозицію в `expired` (індекс `assistant_proposals_expiry`) |
| 2 | Натискає «Підібрати знову» | Повернення на крок 1 |

| Атрибут | EF-05D |
| --- | --- |
| Назва збою | Відмова Redis під час створення пропозиції |
| Умова тригеру | Крок 9: `SET … NX PX` завершується помилкою з'єднання |

| Крок | Дії для UI / користувача | Технічні дії сервера та БД |
| --- | --- | --- |
| 1 | Попередження «Місця не зарезервовано, підтвердьте швидше» | Пропозиція зберігається без hold (деградація за [SRS-NFR-REL-02](srs.md#srs-nfr-rel-02)); подія в журналі; ліміт асистента в цьому стані не рахується |
| 2 | — | Коректність забезпечує `EXCLUDE` на кроці 13; конфлікт обробляється за EF-05B |

### 2.6.4 Специфікація UC-09 «Використати безкоштовну годину»

| Атрибут | Значення |
| --- | --- |
| ID та назва | UC-09: Використати безкоштовну годину |
| Первинний актор | Резидент |
| Вторинні актори | — |
| Короткий опис | Резидент обмінює 100 бонусних балів на годину продовження власного бронювання на тому самому місці одразу після його завершення, понад денний ліміт 8 год |
| Вимоги | [SRS-FUN-20](srs.md#srs-fun-20), [SRS-FUN-22](srs.md#srs-fun-22), [SRS-FUN-23](srs.md#srs-fun-23), [SRS-BR-06](srs.md#srs-br-06)–[SRS-BR-09](srs.md#srs-br-09), [SRS-NFR-CONS-04](srs.md#srs-nfr-cons-04), [ADR-002](adr/0002-bonus-wallet-model.md) |
| Передумови (продуктові) | Резидент автентифікований; баланс рахунку (Резидент, коворкінг) = 100; у Резидента є власне оплачуване бронювання зі статусом `confirmed`, що ще не завершилося; відкрито діалог `BONUS_CAP_REACHED` або картку бронювання |
| Передумови (інфраструктурні) | Access-токен дійсний; PostgreSQL доступний; обмеження `bonus_wallets_balance_range`, `bonus_tx_once`, `bookings_one_bonus_per_parent` створено міграцією |
| Тригер | Резидент натискає «Використати зараз» (AF-04A) |

**Main Success Scenario (Happy Path):**

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | Натискає «Використати зараз» для бронювання 10:00–13:00 | SPA викликає `POST /api/v1/bonus/redemptions {"booking_id": "…"}` з `Idempotency-Key` |
| 2 | — | Middleware, Auth Guard, DTO `RedemptionRequest`; `GET idem:{user_id}:{key}` → `nil` |
| 3 | — | `BEGIN`; `SELECT id, workspace_id, coworking_id, period FROM bookings WHERE id = :b AND user_id = :u AND kind = 'regular' AND status = 'confirmed' AND upper(period) > now() FOR UPDATE` |
| 4 | — | `SELECT balance FROM bonus_wallets WHERE user_id = :u AND coworking_id = :c FOR UPDATE` → 100; `OpeningHoursPolicy`: 13:00–14:00 закінчується не пізніше `closes_at` |
| 5 | — | `INSERT INTO bookings (id, user_id, workspace_id, period, kind, parent_booking_id, status) VALUES (:nb, :u, :w, tstzrange(upper(:period), upper(:period) + interval '1 hour', '[)'), 'bonus', :b, 'confirmed')` |
| 6 | — | `UPDATE bonus_wallets SET balance = 0, updated_at = now() WHERE user_id = :u AND coworking_id = :c`; `INSERT INTO bonus_transactions (booking_id, type, points) VALUES (:nb, 'redemption', -100)`; аудит `bonus.redeemed`; `COMMIT` |
| 7 | Бачить бронювання 13:00–14:00 з позначкою «Бонус» і шкалу 0 % | API повертає 201 `Booking {kind: "bonus", parent_booking_id}`; `SET idem:{user_id}:{key} … EX 86400` |

**Постумови:** існує бонусне бронювання тривалістю 1 год, що починається в момент закінчення батьківського; баланс = 0; у `bonus_transactions` рівно один запис `redemption` для бонусного бронювання; бонусне бронювання не враховується в денний ліміт ([SRS-BR-07](srs.md#srs-br-07)) і не нараховує бали ([SRS-BR-05](srs.md#srs-br-05)).

**Альтернативні потоки:**

| Атрибут | AF-09A |
| --- | --- |
| Тип | 1 — зміна бізнес-параметрів |
| Старт із кроку Happy Path | 1 |
| Умова-тригер | Резидент обирає «Залишити» (`keep`) |
| Повернення на крок | Кінець прецедента (повторний запуск з кроку 1 — пізніше) |

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | Натискає «Залишити» | Запит не надсилається; баланс 100 зберігається, нові бали не нараховуються до використання |

| Атрибут | AF-09B |
| --- | --- |
| Тип | 1 — зміна бізнес-параметрів |
| Старт із кроку Happy Path | 7 |
| Умова-тригер | Резидент скасовує бонусне бронювання до його початку |
| Повернення на крок | 1 (передумови відновлено) |

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | Натискає «Скасувати» на бонусному бронюванні | `PATCH /api/v1/bookings/{nb} {"status": "cancelled"}` |
| 2 | — | `BEGIN`; `UPDATE bookings SET status = 'cancelled' WHERE id = :nb AND user_id = :u AND lower(period) > now()`; `UPDATE bonus_wallets SET balance = 100`; `INSERT INTO bonus_transactions (booking_id, type, points) VALUES (:nb, 'restore', 100)`; `COMMIT` ([SRS-FUN-23](srs.md#srs-fun-23)) |
| 3 | Бачить шкалу 100 % | 200; повернення на крок 1 |

| Атрибут | AF-09C |
| --- | --- |
| Тип | 2 — помилка бізнес-валідації |
| Старт із кроку Happy Path | 4 |
| Умова-тригер | Година продовження виходить за `closes_at` |
| Повернення на крок | 1 (інше бронювання) |

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | — | `ROLLBACK`; 422 `OUTSIDE_OPENING_HOURS`; баланс 100 зберігається |
| 2 | Обирає бронювання, що закінчується раніше | Повернення на крок 1 |

| Атрибут | AF-09D |
| --- | --- |
| Тип | 2 — помилка бізнес-валідації |
| Старт із кроку Happy Path | 3–4 |
| Умова-тригер | Баланс < 100 (паралельний запит уже використав години) або бронювання чуже, бонусне, скасоване чи завершене |
| Повернення на крок | Кінець прецедента |

| Крок | Дія актора | Реакція та відповідь системи |
| --- | --- | --- |
| 1 | — | `ROLLBACK`; 409 `BONUS_UNAVAILABLE` (баланс, стан) або 404 (чуже бронювання, захист від BOLA) |

**Виняткові потоки:**

| Атрибут | EF-09A |
| --- | --- |
| Назва збою | Година продовження зайнята іншим бронюванням |
| Умова тригеру | Крок 5: `INSERT` повертає SQLSTATE `23P01` |

| Крок | Дії для UI / користувача | Технічні дії сервера та БД |
| --- | --- | --- |
| 1 | — | `ROLLBACK`: баланс залишається 100, запис `redemption` не створено ([SRS-BR-08](srs.md#srs-br-08)) |
| 2 | «Наступна година на цьому місці зайнята. Бали збережено» | 409 `BOOKING_CONFLICT`; Резидент може використати бали з іншим бронюванням |

| Атрибут | EF-09B |
| --- | --- |
| Назва збою | 20 паралельних запитів одного користувача (подвійне натискання, кілька вкладок) |
| Умова тригеру | Кілька транзакцій одночасно доходять до кроку 4 |

| Крок | Дії для UI / користувача | Технічні дії сервера та БД |
| --- | --- | --- |
| 1 | — | `FOR UPDATE` на рядку `bonus_wallets` серіалізує транзакції: перша завершується успішно, наступні бачать `balance = 0` → AF-09D |
| 2 | Одне бронювання «Бонус» | Друга лінія захисту: `CHECK (balance BETWEEN 0 AND 100)`, `bookings_one_bonus_per_parent`, `UNIQUE (booking_id, type)` ([SRS-NFR-CONS-04](srs.md#srs-nfr-cons-04)) |

| Атрибут | EF-09C |
| --- | --- |
| Назва збою | Втрата з'єднання з PostgreSQL після `COMMIT` до відповіді клієнту |
| Умова тригеру | Транзакція зафіксована, але HTTP-відповідь не дійшла (тайм-аут мережі) |

| Крок | Дії для UI / користувача | Технічні дії сервера та БД |
| --- | --- | --- |
| 1 | Помилка мережі в SPA | Стан у БД узгоджений: бонусне бронювання створено, баланс 0 |
| 2 | SPA автоматично повторює запит з тим самим `Idempotency-Key` | Відповідь повертається з Redis; якщо ключ не встиг зберегтися — крок 3 повертає `BONUS_UNAVAILABLE`, а SPA перечитує `GET /bookings` і показує створене бонусне бронювання |

## 2.7 Проєктування та документування моделей даних (ERD)

Шар збереження даних спроєктовано для контейнерів **PostgreSQL 17** (джерело істини) і **Redis 7** (тимчасовий стан), визначених на рівні 2 C4 Model. Реляційну модель описано за принципом Data-as-Code мовою Mermaid.js (`erDiagram`, нотація Crow's Foot). Модель задовольняє третю нормальну форму, крім одного свідомого відхилення (поле `bookings.coworking_id`, див. 2.7.3). Ідентифікатори — UUID v4 (`uuid`), час — `timestamptz` у UTC, інтервали — `tstzrange` з межами `[)`.

### 2.7.1 Реляційна модель (ERD)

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

### 2.7.2 Специфікація таблиць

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

### 2.7.3 Нормалізація та обмеження цілісності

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

### 2.7.4 План індексування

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

## 2.8 Інтеграційний аудит та висновок про готовність архітектури до реалізації

Наскрізну перевірку виконано для трьох артефактів: схеми даних (ERD), контракту [openapi.yaml](api/openapi.yaml) та алгоритмів A-1…A-3. Частину перевірок автоматизовано: скрипт [check_data_contract.py](../scripts/check_data_contract.py) звіряє значення переліків ERD і OpenAPI, валідатор `openapi-spec-validator` перевіряє синтаксис контракту.

### 2.8.1 Автоматизовані перевірки узгодженості

| Перевірка | Метод | Результат |
| --- | --- | --- |
| Кожна операція OpenAPI є в матриці 2.5.2 і навпаки | [check_api_matrix.py](../scripts/check_api_matrix.py) | 24 / 24 |
| Переліки ERD збігаються з переліками OpenAPI | [check_data_contract.py](../scripts/check_data_contract.py) | 5 / 5 |
| Специфікація OpenAPI валідна | `openapi-spec-validator` | Без помилок |
| Відносні посилання та якорі між документами коректні | [check_links.py](../scripts/check_links.py) | Без битих посилань |
| Документація відповідає правилам стилю і термінології | `markdownlint-cli2`, перевірка транслітерацій у [docs-linter.yml](../.github/workflows/docs-linter.yml) | Перевірки PR — зелені |
| Діаграми Mermaid компілюються | `mermaid-cli` | 9 діаграм без помилок |

### 2.8.2 Відповідність типів «API ↔ БД»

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

### 2.8.3 Виявлені розбіжності та їх усунення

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
| I-9 | SRS → API | [SRS-NFR-PERF-01](srs.md#srs-nfr-perf-01) посилалася на `GET /api/v1/workspaces/availability`, а контракт — на `/api/v1/coworkings/{coworking_id}/availability` | SRS і Розділ 1 приведено до контракту |
| I-10 | SRS → логіка | Перевірка робочих годин була лише в правилах асистента ([SRS-BR-10](srs.md#srs-br-10)) | Доповнено [SRS-FUN-13](srs.md#srs-fun-13) і [SRS-BR-06](srs.md#srs-br-06); `OpeningHoursPolicy`, код `OUTSIDE_OPENING_HOURS` |
| I-11 | C4 → SRS | На діаграмах C4 був відсутній LLM Provider | LLM Provider додано на рівні 1, 2 і 3 |
| I-12 | UC → логіка | Не визначено, як рахується денний ліміт для групи місць | Сума тривалостей усіх бронювань групи (UC-05, крок 5; AF-05C) |
| I-13 | Дані | Повторна безкоштовна година для того самого бронювання не була заблокована в БД | Частковий унікальний індекс `bookings_one_bonus_per_parent` |
| I-14 | UC → API | Перша версія EF-05 повертала `expires_at = null`, хоча поле обов'язкове | Пропозиція без hold зберігає `expires_at` (EF-05D) |

### 2.8.4 Висновок про готовність (Production Readiness Report)

| Критерій | Результат |
| --- | --- |
| Кожне поле запитів і відповідей API має джерело в схемі БД або правило обчислення | Виконано |
| Кожна сутність і атрибут, які використовують алгоритми A-1…A-3, присутні в ERD і контракті | Виконано |
| Переліки статусів і типів збігаються в ERD і OpenAPI | Виконано, перевіряється автоматично |
| Інваріанти (немає перетинів, баланс 0–100, одна безкоштовна година на бронювання) забезпечені обмеженнями БД | Виконано |
| Цикли алгоритмів мають ліміти ітерацій і тайм-аути | Виконано: A-1 — 3 спроби, A-2 — 2 спроби по 5 с, A-3 — `n ≤ 200`, `N − 1 ≤ 5` |
| Відмови зовнішніх систем обробляються без втрати цілісності | Виконано: Redis — деградація без hold, LLM — резервний парсер, PostgreSQL — відкат і 503 |
| Блокери (showstoppers) | Відсутні |
| Критичні прецеденти специфіковано з альтернативними та винятковими потоками | Виконано: UC-04, UC-05, UC-09 |
| Контролі безпеки зіставлено з OWASP | Виконано: 2.4.10, 2.4.9 |
| Архітектурні рішення зафіксовано | ADR-001…ADR-006 — Approved |

**Висновок:** специфікації шару даних, контракту API та логіки критичних вузлів узгоджені й готові до передачі в реалізацію (Розділ 3). Залишкові ризики: ваги оптимізатора потребують калібрування на реальних даних; актуальність графа сусідства залежить від адміністратора; міграція `EXCLUDE` на заповнену таблицю потребує попереднього усунення перетинів.

### 2.8.5 Матриця трасування вимог в архітектуру

| Вимоги | Контейнер ([L2](#diagram-level2)) | Компоненти ([L3](#diagram-level3)) | API | UC | Алгоритм | Рішення | Верифікація |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [SRS-FUN-01](srs.md#srs-fun-01)–[SRS-FUN-05](srs.md#srs-fun-05) | API Application | AuthRouter, Auth Guard, SQLAlchemy Adapters | API-01–API-05 | UC-01, UC-02 | — | — | Pytest + HTTPX |
| [SRS-FUN-06](srs.md#srs-fun-06)–[SRS-FUN-09](srs.md#srs-fun-09), [SRS-FUN-34](srs.md#srs-fun-34) | API Application, PostgreSQL | CatalogRouter, DTO Schemas | API-06–API-12 | UC-03, UC-10 | — | — | Pytest + HTTPX |
| [SRS-FUN-10](srs.md#srs-fun-10)–[SRS-FUN-14](srs.md#srs-fun-14) | API Application, PostgreSQL, Redis | BookingService, Domain Policies, Redis Adapters | API-13–API-15 | UC-04, UC-12, UC-14 | A-1 | [ADR-001](adr/0001-choice-of-technology.md) | k6 (100 VU), Pytest |
| [SRS-FUN-15](srs.md#srs-fun-15), [SRS-FUN-16](srs.md#srs-fun-16) | API Application | BookingService, Auth Guard | API-16–API-18 | UC-07 | — | — | Pytest + HTTPX |
| [SRS-FUN-17](srs.md#srs-fun-17), [SRS-FUN-18](srs.md#srs-fun-18), [SRS-FUN-24](srs.md#srs-fun-24) | Scheduler Worker, PostgreSQL, Email Service | Domain Policies | — | UC-11, UC-17 | — | [ADR-002](adr/0002-bonus-wallet-model.md) | Pytest + freezegun, Mailpit |
| [SRS-FUN-19](srs.md#srs-fun-19)–[SRS-FUN-23](srs.md#srs-fun-23) | Web SPA, API Application, PostgreSQL | BonusService, Domain Policies | API-19, API-20 | UC-08, UC-09 | A-1 | [ADR-002](adr/0002-bonus-wallet-model.md) | Pytest, asyncio.gather |
| [SRS-FUN-25](srs.md#srs-fun-25)–[SRS-FUN-33](srs.md#srs-fun-33) | API Application, LLM Provider, PostgreSQL, Redis | AssistantService, ConstraintExtractor, HeuristicAllocationStrategy, ExplanationBuilder | API-21, API-22 | UC-05, UC-06, UC-13, UC-15, UC-16 | A-2, A-3 | [ADR-003](adr/0003-allocation-optimizer.md), [ADR-004](adr/0004-llm-isolation.md) | Pytest, Hypothesis, еталонний набір 100 запитів |
| [SRS-NFR-PERF-01](srs.md#srs-nfr-perf-01)–[SRS-NFR-PERF-04](srs.md#srs-nfr-perf-04), [SRS-NFR-SCAL-01](srs.md#srs-nfr-scal-01) | Reverse Proxy, API Application | Middleware Pipeline, HeuristicAllocationStrategy | API-12, API-15, API-19, API-21 | — | A-1, A-3 | [ADR-001](adr/0001-choice-of-technology.md), [ADR-003](adr/0003-allocation-optimizer.md) | k6, pytest-benchmark |
| [SRS-NFR-SEC-01](srs.md#srs-nfr-sec-01)–[SRS-NFR-SEC-09](srs.md#srs-nfr-sec-09) | Reverse Proxy, API Application | Auth Guard, Middleware Pipeline, LlmConstraintExtractor | Усі | — | A-2 | [ADR-004](adr/0004-llm-isolation.md) | OWASP ZAP, Trivy, Bandit, gitleaks |
| [SRS-NFR-OBS-01](srs.md#srs-nfr-obs-01), [SRS-NFR-OBS-02](srs.md#srs-nfr-obs-02) | API Application, Scheduler Worker, Prometheus, Grafana | Middleware Pipeline | `/metrics` | — | — | — | Pytest, `/metrics` |

## Висновки до розділу 2

Для системи обрано модульний моноліт з окремим процесом Scheduler Worker і внутрішньою структурою Clean Architecture. Вибір визначено не масштабом, а вимогами консистентності: бронювання, перевірка денного ліміту 8 год, бонусний рахунок і групове підтвердження пропозиції асистента мають виконуватися в одній ACID-транзакції PostgreSQL, а інваріанти — гарантуватися обмеженнями БД (`EXCLUDE`, `CHECK`, `UNIQUE`). Архітектуру описано трьома рівнями C4 Model, серверне ядро — як конвеєр Inbound → Core → Outbound з явними межами транзакцій, а рішення зафіксовано в шести ADR.

Smart Booking Assistant спроєктовано як детермінований конвеєр, у якому LLM лише перетворює текст на валідовану структуру `BookingConstraints`, а перевірку обмежень, пошук доступності, оптимізацію розподілу і пояснення виконує код. Логіку критичних вузлів (транзакція бронювання, розбір запиту з Circuit Breaker, підбір місць і груп у графі сусідства) формалізовано блок-схемами з обмеженими циклами й описаними крайовими випадками. Контур безпеки охоплює Argon2id, JWT з ротацією refresh-токенів, RBAC і захист від BOLA, DTO проти mass assignment, rate limiting, журнал аудиту, керування секретами, SCA та специфічні для LLM загрози.

Контракт API (OpenAPI 3.1, 24 операції), модель даних (11 таблиць з планом індексування), специфікації прецедентів UC-04, UC-05, UC-09 і алгоритми A-1…A-3 узгоджено між собою: інтеграційний аудит виявив і усунув 14 розбіжностей, а частину перевірок закріплено скриптами в конвеєрі GitHub Actions. Критичних блокерів немає, тому архітектура готова до реалізації в Розділі 3.
