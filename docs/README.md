# Документація кваліфікаційного проєкту

**Тема:** Проєктування та розробка вебсистеми бронювання робочих місць у коворкінгу

**Topic:** Design and Development of a Web-Based Coworking Workspace Reservation System

| Параметр | Значення |
| --- | --- |
| Студент | Клевач Василь Романович |
| Науковий керівник | Когут Олег Васильович |
| Спеціальність | F2 (121) «Інженерія програмного забезпечення» |
| Архітектурний напрям | Розподілені системи та Cloud-Native архітектури |
| Стек | FastAPI, PostgreSQL, Redis, React, Docker, GitHub Actions |
| Ключова функція | Конкурентне бронювання без перетинів + бонусна програма лояльності (5 балів/год, 100 балів → безкоштовна година) + Smart Booking Assistant (текстовий запит → обмеження → оптимальний підбір з поясненням) |

## Структура пояснювальної записки

| Файл | Розділ | Зміст | Статус |
| --- | --- | --- | --- |
| [0_intro.md](0_intro.md) | Вступ | Актуальність, об'єкт, предмет, мета, завдання | Done |
| [1_analysis.md](1_analysis.md) | Розділ 1 | Підходи, аналоги, модель As-Is, модель To-Be, FR-1…FR-16 і NFRs | Done |
| [2_design.md](2_design.md) | Розділ 2 | 2.1 стиль і патерни, 2.2 C4 L1–L2, 2.3 C4 L3, серверне ядро й алгоритми, 2.4 AppSec, 2.5 контракти й топологія API, 2.6 прецеденти, 2.7 моделі даних, 2.8 інтеграційний аудит | Done |
| [3_implementation.md](3_implementation.md) | Розділ 3 | Інтерфейс, тестування, розгортання | To Do |
| [4_conclusions.md](4_conclusions.md) | Висновки | Загальні висновки | To Do |

## Архітектурна документація

| Артефакт | Опис |
| --- | --- |
| [srs.md](srs.md) | Специфікація вимог за ISO/IEC/IEEE 29148: System Context, 34 функціональні вимоги, 14 бізнес-правил (бонуси, Smart Booking), 30 NFR, критерії верифікації, глосарій |
| [2_design.md](2_design.md) | C4 Model: [Рівень 1 — System Context](2_design.md#diagram-level1), [Рівень 2 — Container](2_design.md#diagram-level2), [Рівень 3 — Component](2_design.md#diagram-level3); ERD, контракт API, алгоритми A-1…A-3, Production Readiness Report, матриця трасування |
| [api/openapi.yaml](api/openapi.yaml) | Контракт REST API (OpenAPI 3.1, 24 операції, JWT, RFC 9457) |
| [ai/lr6_ai_audit.md](ai/lr6_ai_audit.md) | Протокол роботи з ШІ-аудиторами даних, API, алгоритмів та інтеграції (ЛР №6) |
| [ai/lr7_ai_audit.md](ai/lr7_ai_audit.md) | Протокол краш-тестів архітектурного обґрунтування, прецедентів, API та AppSec (ЛР №7) |
| [uml/usecase.mdj](uml/usecase.mdj) | Модель прецедентів StarUML і експорт [usecase.png](uml/usecase.png); генератор — [uml/src](uml/src/gen_mdj.py) |
| [adr/](adr/README.md) | Architecture Decision Records: [ADR-001](adr/0001-choice-of-technology.md) (запобігання подвійному бронюванню), [ADR-002](adr/0002-bonus-wallet-model.md) (модель бонусного рахунку), [ADR-003](adr/0003-allocation-optimizer.md) (алгоритм підбору місць), [ADR-004](adr/0004-llm-isolation.md) (ізоляція LLM), [ADR-005](adr/0005-modular-monolith.md) (модульний моноліт), [ADR-006](adr/0006-idempotency-keys.md) (ідемпотентність) |
| [proposal.md](proposal.md) | Thesis Proposal (ЛР №1, доповнено бонусною програмою) |

## Робочі документи в Google Drive

Папка (доступ «Коментатор» за посиланням): [F2 Diploma — Клевач В. Р.](https://drive.google.com/drive/folders/115YhKryqAKjlZWUPCCfmWvs2Hd2C5VQK)

| Документ | Зміст |
| --- | --- |
| [F2_Diploma_Chapter1_Клевач](https://docs.google.com/document/d/1NkcRoruu8kRjw5roId7ScxTO1OYbodlD8Ze9lwYWmXo/edit?usp=sharing) | Розділ 1 (ЛР №4) |
| [F2_Diploma_Chapter2_Клевач](https://docs.google.com/document/d/1VbMz8VFq-7GQ_ku0mwdI1BxQrhUOZyWELYJPcqnYDRU/edit?usp=sharing) | Розділ 2: C4 L1–L3 (рисунки), ADR-001, ADR-002, трасування (ЛР №5) |
| [F2_LR5_SRS_Клевач](https://docs.google.com/document/d/1zXwniSNlJfzpxBOHGjQvPUN3Z_G68jEFvcQCUbd2xPc/edit?usp=sharing) | SRS за ISO/IEC/IEEE 29148 (ЛР №5) |
| [F2_LR5_AI_Disclosure_Клевач](https://docs.google.com/document/d/1XpNeurhz12Y3wPVQ6K7uIQSZyWLdZMdQV5oevauwWHc/edit?usp=sharing) | Протокол роботи з ШІ-аудиторами (ЛР №5) |
| [F2_LR6_Розділ 2 (2.4–2.7)_Клевач](https://docs.google.com/document/d/1wAi0uQ28w2tStQ-pPeM8VYTIOFQgjOyn2uwFuyn1r7w/edit?usp=sharing) | PKM ЛР №6: 2.4 модель даних, 2.5 контракт API (повний `openapi.yaml` у додатку), 2.6 алгоритми, 2.7 інтеграційний аудит |
| [F2_LR6_AI_Insights_Клевач](https://docs.google.com/document/d/1fAGtLi2zzB_v6Clk8ANFRsd4Id_PAzyOYz8kCYhHD3s/edit?usp=sharing) | AI Insights ЛР №6: аудит даних, API, алгоритмів та інтеграції |
| [F2_Diploma_Розділи 1–2_Клевач (моноліт, ЛР №7)](https://docs.google.com/document/d/17TmF7InsLGA-7mzgU9YHHn2y-l3vadkmXak0bCDJDyc/edit?usp=sharing) | **Зведений моноліт Розділів 1 і 2** (вступ, 1.1–1.5, 2.1–2.8, висновки) |
| [F2_LR7_AI_Insights_Клевач (v2)](https://docs.google.com/document/d/1SYGW7JQIyLoTjnQ8nwhEYMCsYKDWTn8BUt0GNdy24wk/edit?usp=sharing) | AI Insights ЛР №7: краш-тести 2.1, 2.6, 2.5, 2.3–2.4, лог налаштування лінтера |

## Зведений документ Розділів 1–2

Монолітний документ першої половини пояснювальної записки (вступ, Розділ 1, Розділ 2 «Обґрунтування архітектурних рішень та проєктування системи» з підрозділами 2.1–2.8 і висновками):

- Google Docs (доступ «Коментатор» за посиланням): [F2_Diploma_Розділи 1–2_Клевач](https://docs.google.com/document/d/17TmF7InsLGA-7mzgU9YHHn2y-l3vadkmXak0bCDJDyc/edit?usp=sharing)
- файл у репозиторії: [F2_Diploma_Chapters1-2_Klevach.docx](F2_Diploma_Chapters1-2_Klevach.docx)
- контроль якості документації: GitHub Actions [Docs Linter](https://github.com/1nxiz/F2-diploma-project/actions/workflows/docs-linter.yml)

## Нефункціональні вимоги (NFRs Matrix)

| ID | Категорія | Цільове значення |
| --- | --- | --- |
| NFR-1 | Продуктивність | p95 Latency `GET /availability` ≤ 200 мс при 200 RPS |
| NFR-2 | Продуктивність | p95 Latency `POST /bookings` ≤ 300 мс при 50 RPS |
| NFR-3 | Консистентність | 0 подвійних бронювань: 100 VU на одне місце → 1 × 201, 99 × 409 |
| NFR-4 | Надійність | Error rate (5xx) < 0,1 % |
| NFR-5 | Масштабованість | Stateless API, ≥ 2 репліки, спільний стан у PostgreSQL і Redis |
| NFR-6 | Масштабованість | Rate limit 100 запитів/хв на користувача (Redis), 429 |
| NFR-7 | Безпека | JWT (RFC 7519) Bearer: access 15 хв, refresh 7 діб з ротацією |
| NFR-8 | Безпека | Argon2id, TLS 1.2+, секрети в env / GitHub Secrets |
| NFR-9 | Комплаєнс | OWASP API Security Top 10 (2023): API1, API2, API4; GDPR |
| NFR-10 | Надійність | Відмова Redis не призводить до подвійного бронювання (`EXCLUDE USING gist`) |
| NFR-11 | Надійність | Health-checks, щодобовий `pg_dump`, RPO ≤ 24 год, RTO ≤ 1 год |
| NFR-12 | Якість коду | Покриття тестами ≥ 70 %, CI блокує merge |
| NFR-13 | Консистентність бонусів | 1 нарахування на бронювання; 20 паралельних використань бонусу → 1 успіх; баланс 0–100 |

## Календарний план

| № з/п | Назва етапу кваліфікаційної роботи | Термін виконання | Статус |
| :---: | --- | --- | :---: |
| 1 | Аналіз предметної області та програмних аналогів, формування технічного завдання | 01.10.2026 – 15.11.2026 | Done |
| 2 | Обґрунтування технологічного стеку та фіксація архітектурних рішень (ADR) | 16.11.2026 – 06.12.2026 | Done |
| 3 | Проєктування архітектури системи (UML, C4 Model) та логічної моделі даних | 07.12.2026 – 17.01.2027 | Done |
| 4 | Алгоритмізація конкурентного бронювання з блокуванням у Redis і бонусної програми, реалізація базового backend | 18.01.2027 – 26.02.2027 | To Do |
| 5 | Реалізація клієнтського інтерфейсу, контейнеризація (Docker Compose) та конвеєр CI/CD | 01.03.2027 – 28.03.2027 | To Do |
| 6 | Інструментальний аудит якості коду: модульне, інтеграційне та навантажувальне тестування | 29.03.2027 – 18.04.2027 | To Do |
| 7 | Науково-практична апробація: підготовка статті або тез доповіді | 12.04.2027 – 30.04.2027 | To Do |

> Травень 2027 р. зарезервовано під фінальний нормоконтроль і передзахист.
