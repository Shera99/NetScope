# 05. Системная архитектура NetScope

| Документ | Владелец (агент) | Модель | Дата | Статус | Основание |
|---|---|---|---|---|---|
| `05-system-architecture.md`: общая архитектура, компоненты, взаимодействия, архитектурные решения | netscope-principal-architect | Opus | 2026-12-15 | Stage 6 — финальная редакция (2026-12-15) | D-01, D-02, D-04, D-05, D-07, D-08, D-09, D-15, D-16, D-25, D-26, D-29; ADF §1, §2.1–2.6, §3.1, §3.5, §4.1–4.3, §7.1–7.6, §8.1–8.4; реестр 10.12 (FR-8, FR-15), 10.13 (R2-6), 10.14; ревизии R1–R3; ревизия 4 (10.15, 10.16) |

**ADF** — `research/stage4/architecture-decisions-final.md`, утверждённый источник истины (ревизия 4, включая часть 2). **Дайджест** — `research/stage4/handoff-digest.md`: термины, числа и глоссарий берутся оттуда без изменений, с учётом раздела «Изменения ревизии 4» (части 1 и 2).

## 0. Как читать этот документ

**Аудитория.** Команда, которая начинает Phase 0. После чтения у неё должны быть ответы на вопросы: из каких частей состоит система, где проходят границы модулей, какой процесс что исполняет, как идут данные, какие правила проверяются в CI, когда и что выносится из монолита.

**Правила.**
1. **Приоритет источников.** Реестры ADF 10.12–10.16 и разделы «Ревизия 1/2/3/4» (включая часть 2 ревизии 4) важнее текста разделов 1–9 ADF; из ревизий действует более поздняя (R4 > R3 > R2 > R1). Отчёты Stage 2 и 3 — только доказательства. Номера замечаний Stage 5 — S5-01…S5-76 (в `15-risks-and-limitations.md` §7 они ошибочно названы D-01…D-73), замечаний Stage 6 — S6-01…S6-43.
2. **Маркировка.** `[V]` — первоисточник, `[S]` — вторичный источник, `[U]` — не подтверждено, проверить до реализации, `[E]` — инженерная оценка. Все числа NFR и бюджетов — `[E]` из дайджеста §5, если не помечено иначе. Они калибруются в Phase 0 и не являются гарантиями.
3. **«Уточнение Stage 5»** — детализация в области этого документа, которая согласуется с утверждёнными решениями, но в ADF явно не записана. **Статус (S6-12):** уточнение действует, если не противоречит ADF — тексту, реестрам 10.12–10.16 и разделам «Ревизия N»; при противоречии действует ADF. Ратифицированные и исключения ведёт реестр ADF 10.16. Из уточнений этого документа ратифицированы: Squid, OpenTofu + cloud-init (выделенные хосты — bootstrap-скрипт), UNLOGGED-указатель `current_rib_version`, имена задач procrastinate и каналов `NOTIFY` (раздел 6.2). Не действуют: роль `rpki-rp`, staging, эфемерная ingest-VM и restore-test на Hetzner Cloud CPX, Tailscale как основной путь SSH, численный индекс confidence в MVP. Новых решений документ не принимает. Противоречия, найденные в Stage 5, собраны в разделе 13; все закрыты ревизией 4.
4. **Совпадающие обозначения.** «Уровень L3 (подстановка)» — уровень подстановки измерения; «слой лимитов L2» — rate limiting (§8.3 ADF); «слой кеша L1» — кеширование (D-05). «Точка B» — конечная точка; «уровень B (лицензия)» — лицензионный уровень; «фактор B» — фактор числового индекса confidence (Phase 2, условие №41; в MVP индекса нет, S6-41).

**Связанные документы.** Этот документ даёт каркас и ссылается на них, не повторяя содержания.

| Тема | Документ |
|---|---|
| Источники данных, лицензии, письма SP-01 | [03-data-sources.md](03-data-sources.md) |
| Сравнение технологий и отклонённые альтернативы | [04-technology-comparison.md](04-technology-comparison.md) |
| Схемы БД, ER-диаграмма, RIB-вид, lineage, объёмы | [06-database-design.md](06-database-design.md) |
| Эндпоинты, конверт ответа, ошибки, `reason_code`, SSE | [07-api-design.md](07-api-design.md) |
| `PathObservation`, S0–S4, L0–L5, геопроекция, confidence, сравнение | [08-network-routing-engine.md](08-network-routing-engine.md) |
| SPA, слои карты, визуальная грамматика, бюджеты клиента | [09-frontend-map-architecture.md](09-frontend-map-architecture.md) |
| Развёртывание, сеть, CI/CD, наблюдаемость, DR, deployment-диаграмма | [10-infrastructure-devops.md](10-infrastructure-devops.md) |
| Модель угроз, TargetPolicy, аутентификация, rate limiting, audit | [11-security.md](11-security.md) |
| Фазы, сроки, лестница сокращений | [12-mvp-roadmap.md](12-mvp-roadmap.md) |
| ADR D-01…D-31 | [14-architecture-decisions.md](14-architecture-decisions.md) |
| Риски, непроверенные факты (ADF 11.2) | [15-risks-and-limitations.md](15-risks-and-limitations.md) |
| Нагрузка, ёмкость, бюджеты производительности | [16-performance-and-capacity.md](16-performance-and-capacity.md) |

## 1. Архитектурные драйверы

Драйверы, которые сильнее всего повлияли на форму системы. Полный перечень NFR — в [16-performance-and-capacity.md](16-performance-and-capacity.md), лицензионный анализ — в [03-data-sources.md](03-data-sources.md).

| # | Драйвер | Что он требует от архитектуры | Где решено |
|---|---|---|---|
| D1 | **Лицензии** — главный драйвер. Ключевые слои зависят от писем; дисциплина источников коммерческая с первого дня, в том числе для производных значений | Реестр лицензий как механизм, а не флаги. Lineage до уровня значений (`source_set`). PMTiles по лицензионным классам. Fail-closed в сериализаторах. Отзыв: тайлы ≤ 4 ч, источник целиком ≤ 1 рабочий день | BC1, BC8; D-08, D-13, D-14, D-29 |
| D2 | **Три типа маршрута никогда не смешиваются**: логический, измеренный, физический | У каждого ответа есть `kind`. Сравнение разных `kind` — только через `projection`. Отдельные визуальные семьи. Контрактный тест «нет смешанного `kind` в сегменте» | BC3, BC4, BC5, BC6; D-10, D-30 |
| D3 | **Честность маршрута «A→B»**. Точки наблюдения в A чаще всего нет | Подстановка S0–S4 и L0–L5, `representativeness` как потолок итогового уровня. Уровень считает API, клиент его не пересчитывает | BC6; D-21, D-27 |
| D4 | **Внешние квоты и единственный провайдер измерений.** Globalping: 500 тестов/ч на аккаунт `[V]`, уровень B (лицензия), письмо — G0-2 | Изоляция ключей в одной роли, бюджет ≤ 70% лимита, ledger, admission control, kill-switch. Запасной продукт «BGP-атлас» без изменения архитектуры | BC4; D-11; §7.5 ADF |
| D5 | **Производительность при всплеске**: 1 000 сессий, 200 API RPS на origin, 3 000 тайлов/с без ручного масштабирования; hit тайлов ≥ 90% — единственный порог (G0-4, A22, условие №17), 95% в P2 — ожидание (S6-25); mobile — JS до первого кадра карты ≤ 700 КБ gz | CDN-first: статические PMTiles, кешируемые публичные GET, детерминированный `route_id`. Синхронный путь маршрута без внешних вызовов. Граф AS в памяти процесса | D-05, D-07, D-08, D-24 |
| D6 | **Бюджет** ≈ 350–470 USD/мес на инфраструктуру (ревизия 4, ч. 2, S6-38), потолок ≤ €1 500/мес | Два выделенных хоста (2 × AX42) и staging на DigitalOcean; без Kubernetes, брокеров, Valkey, графовой и колоночной БД в MVP | D-15, D-20 |
| D7 | **Команда:** Phase 0 — 4,5 FTE; 1a/1b — 5,75 FTE (ADF §7.7, D-20 R4.2: техлид 0,5 считается, devops 0,75 + безопасность 0,25, QA данных 0,25 с 1a) | Один язык backend, одна кодовая база, один образ, одна СУБД | D-01, D-03, D-06 |
| D8 | **Свежесть**: RIB-вид не реже раза в 8 ч, staleness ≤ 10 ч в 95% времени | Пакетный ingest MRT с атомарной публикацией версии. Стриминг не нужен до Phase 2 | D-12, D-26 |
| D9 | **Безопасность измерений**: платформа сама пакеты в чужие сети не шлёт | TargetPolicy в режиме enforce, отдельная сеть `internal`, исходящий трафик только через egress-proxy | D-11, D-17 |
| D10 | **Модифицируемость**: новые источники и провайдеры без изменения ядра | Адаптеры источников в BC1, порт `MeasurementProvider` (Atlas — только интерфейс в MVP), режимы `community` / `commercial` — конфигурация, а не форк | D-11, D-14 |

## 2. Архитектурный стиль

### 2.1. Решение

**Modular monolith с runtime-ролями** (D-01, D-02). Одна кодовая база на Python, один Docker-образ, несколько ролей запуска: `api`, `worker-ingest`, `worker-measure` и служебные контейнеры. Модули — bounded contexts BC1–BC11 в виде Python-пакетов. Каждый модуль владеет своей схемой PostgreSQL. Между ролями нет синхронных RPC: только очередь procrastinate на PostgreSQL и `LISTEN/NOTIFY`. Прямого выхода в интернет нет ни у одного контейнера (раздел 2.3 п. 4, S5-31). Окружения: Docker Compose (dev), Kamal 2 (staging, prod) (S5-70).

### 2.2. Почему этот стиль

Взвешенная оценка четырёх вариантов по восьми драйверам (`stage2/architect.md` §3.6.2, исправлена по проверке фактов) `[E]`:

| Вариант | Итог | Главный довод |
|---|---|---|
| **C. Гибрид: modular monolith + runtime-роли (выбран)** | **4,25** | Изоляция тяжёлого ingest и ключей провайдеров при цене монолита. Естественный путь выноса ролей |
| A. Монолит в одном процессе | 3,75 | Ingest делит CPU и память с API (риск для p95 при всплеске). Ключи провайдеров лежат рядом с публичным API |
| D. Serverless | 3,50 | Модель FaaS без состояния не держит граф AS в памяти между запросами и круглосуточный поток RIS Live (Phase 2). Пакетный разбор MRT в лимиты Lambda помещается `[V]`, поэтому довод — именно модель без состояния, а не таймаут |
| B. Микросервисы | 3,40 | Непосильная эксплуатация для команды из 4–5 инженеров; противоречит ТЗ §12 п. 2–4. Проигрывает при любых разумных весах, пока команда меньше 8 человек |

Чувствительность: если команда сократится до двух человек, A и C сближаются. Но C в минимальной форме — тот же монолит с несколькими точками входа, поэтому выбор C почти ничего не стоит. Сравнение технологий — в [04-technology-comparison.md](04-technology-comparison.md), ADR — D-01 и D-02 в [14-architecture-decisions.md](14-architecture-decisions.md).

### 2.3. Инварианты стиля

Эти правила проверяются fitness-функциями (раздел 10). Нарушение любого из них — изменение архитектуры, которое идёт только через ADR.

1. **Один образ, одна кодовая база.** Роль задаётся командой запуска. Rust присутствует только как зависимость (bgpkit-parser), а не как отдельный сервис (D-03).
2. **Модуль владеет своей схемой.** Чужие данные читаются только через публичный интерфейс модуля или опубликованную read-модель (D-01).
3. **Между ролями — только procrastinate и `NOTIFY`.** Синхронных вызовов между процессами нет. Outbox не нужен: задача ставится в той же транзакции, что и бизнес-запись (D-04).
4. **Правило egress** (ревизия 4, S5-31; ADF §2.1, §2.3, D-01):
   1. ни один контейнер не выходит в интернет напрямую: nftables отбрасывает всё, кроме п. 2–3;
   2. все HTTP(S)-вызовы наружу любой роли идут через egress-proxy **Squid** с allowlist доменов на роль (ACL по исходной docker-сети). К источникам данных ходит только `worker-ingest` (пакет `ingest`), к провайдерам измерений — только `worker-measure` (пакет `integrations`). Платформенные вызовы делает роль, которой они нужны: `api` — token endpoints провайдеров входа, Turnstile siteverify, один DoH-резолвер (FR-7), Sentry; `worker-*` — Sentry, Healthchecks, R2 и Hetzner Object Storage по S3 API; `alloy` — Grafana Cloud;
   3. поимённые не-HTTP исключения, закреплённые адресами: `cloudflared` — tcp/udp 7844 к диапазонам Cloudflare; `postgres`/pgBackRest — 443 к двум S3-endpoint'ам (если pgBackRest поддерживает proxy — тоже через proxy, 11.2 №36);
   4. хост (apt, GHCR) — вне контейнеров.

   Новое исключение — только через ADR; egress-test в CI (раздел 10). Матрица «роль → домены» — раздел 8.3.
5. **Ключи провайдеров измерений — только в `worker-measure`** (D-02, §8.3 ADF).
6. **Синхронный путь чтения не ходит наружу.** `GET /v1/routes`, карточки и поиск обслуживаются из PostgreSQL и памяти процесса (§2.4 ADF). Единственное исключение — резолв hostname, введённого как конечная точка: один DoH-резолвер через egress-proxy, с таймаутом, кешем и лимитами; отказ — через `reason_code` (FR-7, детали — в [07](07-api-design.md) и [11](11-security.md)).
7. **Одна СУБД.** PostgreSQL 18 + PostGIS хранит всё транзакционное, очередь, RIB-вид, счётчики лимитов, сессии и audit. Большие неизменяемые артефакты лежат в object storage (D-06).
8. **Тип маршрута неизменен на всём пути данных.** Его задаёт модуль-источник (`logical_observed` — BC3/BC6, `measured` — BC4), а BC6 только собирает и сравнивает через `projection` (D-10).

### 2.4. Что сознательно не используется в MVP

| Не используется | Почему | Когда вернуться |
|---|---|---|
| Kubernetes, PaaS, managed PG | Бюджет и размер команды; Kamal даёт zero-downtime с одним экземпляром `[V]` | Отклонены в D-15; возврат — только через ADR |
| Брокеры (Kafka, RabbitMQ, NATS), Celery | Нагрузка — сотни задач в минуту `[E]`; очередь на PG даёт транзакционный defer | Брокеров нет (D-04); Dagster и Temporal — по триггерам раздела 11.2; иное — только через ADR |
| Valkey / Redis | Общий счётчик GCRA — в PG UNLOGGED; fan-out SSE — через `NOTIFY` (C-06 = A′) | Триггеры C-06, условие №5 |
| Графовая БД | Граф AS в памяти каждого процесса `api` — rustworkx (≈ 20–80 МБ `[E]`) или компактный CSR на массивах (≈ 6–25 МБ `[E]`); выбор по RSS в SP-03 (PoC-3); бюджет — 300 МБ на процесс (S5-69) | Граф в отдельной роли — условие №22 |
| ClickHouse, TimescaleDB | Объёмы MVP помещаются в PG: ≈ 20–35 ГБ постоянных данных за 5 лет `[E]` | Условие №21 |
| Martin, `map/objects`, deck.gl, globe | Слои MVP статичны и малы; маршрутов ≤ 8 | Phase 2; deck.gl — условие №12 |
| Роль `stream` (RIS Live), updates | Свежесть 8 ч достаточна для MVP | Updates — Phase 1.5, RIS Live — Phase 2 при алертах < 15 мин |
| SSR (Next.js и аналоги) | Ядро продукта — клиентский WebGL | SEO-оболочка — Phase 1.5 |
| Микросервисы | Раздел 2.2 | Ориентиры — раздел 11.2 |

## 3. Компоненты и взаимодействия

### 3.1. Диаграмма компонентов

Основа — диаграмма ADF §2.5. Она приведена к итоговому состоянию ревизии 4:
- исходящий HTTP(S)-трафик всех ролей идёт через egress-proxy Squid, включая загрузку PMTiles, версий манифеста и `current.json` в R2, MRT-кеша в Object Storage, purge URL и выгрузку `alloy` в Grafana Cloud (S5-31). Не-HTTP исключения — только `cloudflared` (7844) и pgBackRest (443 к двум S3-endpoint'ам);
- `api` ходит наружу только через egress-proxy: к провайдерам входа (Google OIDC; GitHub OAuth 2.0 и `GET /user`, `GET /user/emails`), Turnstile siteverify, DoH-резолверу и Sentry (S5-31, S6-05);
- единый origin — Worker-маршрутизатор в той же зоне Cloudflare: на Tunnel идут ровно `/v1/*`, `/auth/*`, `/readyz`, `/health/data`, остальное — статика Pages; Tunnel-hostname принимает только запросы с секретным заголовком Worker (ADF §4.1 п. 10; S5-52, S6-24);
- канонический манифест слоёв — `current.json` в R2 (S5-32);
- хосты — два выделенных сервера Hetzner AX42 в одном парке, связь vSwitch или WireGuard (S6-01); эфемерной ingest-VM нет, вынос `worker-ingest` на отдельный хост — по условию №18 (ADR). Staging (24/7), restore-test и DR — DigitalOcean, на диаграмме не показаны;
- CI деплоит Kamal'ом через Cloudflare Access по service token (S5-70); роли `rpki-rp` нет, VRP — суточный архив RIPE NCC (S5-31);
- `alloy` есть на обоих хостах, как в §2.3 ADF;
- компоненты Phase 2 и «по триггеру» вынесены в отдельную группу пунктиром.

Развёртывание по хостам, сети и порты — в диаграмме deployment-architecture документа [10-infrastructure-devops.md](10-infrastructure-devops.md).

```mermaid
flowchart LR
  subgraph Client["Браузер: desktop и mobile"]
    SPA["SPA: React + MapLibre GL JS<br/>оболочка, поиск, панели, карта,<br/>Web Worker геометрии"]
  end

  subgraph CF["Cloudflare"]
    EDGE["DNS + WAF + CDN<br/>единый origin: /v1/*, /auth/*,<br/>/readyz, /health/data; остальное — Pages"]
    RTR["Worker-маршрутизатор, та же зона:<br/>/v1/*, /auth/*, /readyz, /health/data → Tunnel;<br/>остальное → Pages"]
    PAGES[("Pages: статика SPA")]
    WRK["Worker: basemap PMTiles<br/>pmtiles + Cache API"]
    R2[("R2: PMTiles по лицензионным классам<br/>base, open, open-osm, ixf, pdb, cables;<br/>канонический манифест current.json")]
    TUN["Tunnel<br/>hostname принимает только запросы<br/>с секретным заголовком Worker"]
    TS["Turnstile"]
  end

  subgraph AppVM["Hetzner AX42, app-хост: один образ, runtime-роли"]
    CFD["cloudflared<br/>исходящее 7844 к Cloudflare"]
    KP["kamal-proxy"]
    API["api: один контейнер, uvicorn x N<br/>REST /v1 + SSE,<br/>граф AS в памяти процесса"]
    ING["worker-ingest<br/>очереди ingest, tiles, compute, default<br/>регистрирует периодику"]
    MEAS["worker-measure<br/>очередь measure-globalping<br/>ключи провайдеров, ledger, сеть internal"]
    EGR["egress-proxy: Squid<br/>allowlist доменов на роль,<br/>ACL по сети роли"]
    ALY1["alloy"]
  end

  subgraph DataVM["Hetzner AX42, data-хост: тот же парк, vSwitch или WireGuard"]
    PG[("PostgreSQL 18 + PostGIS<br/>схема на модуль, очереди procrastinate,<br/>RIB-вид UNLOGGED, GCRA UNLOGGED,<br/>ledger, сессии, audit")]
    BR["pgBackRest<br/>в образе postgres"]
    ALY2["alloy"]
  end

  OS1[("Hetzner Object Storage<br/>MRT-кеш до 72 ч, repo1")]
  OS2[("Второй провайдер<br/>repo2, невосстановимые объекты,<br/>WORM-выгрузка audit")]

  subgraph Ext["Внешние источники данных: license_profile и grants"]
    BGP["RIS MRT, RouteViews MRT<br/>индекс BGPKIT Broker"]
    CAT["GeoNames, Natural Earth, DB-IP Lite,<br/>RIR stats, RDAP, iptoasn, IX-F allowlist,<br/>VRP: суточный архив RIPE NCC,<br/>TeleGeography по G0-6,<br/>PeeringDB: только qa_pdb до grant"]
  end

  GP["Globalping API v1<br/>после письма G0-2"]
  IDP["IdP: Google (OIDC), GitHub (OAuth 2.0)"]

  subgraph Obs["Наблюдаемость"]
    GC["Grafana Cloud Free"]
    SEN["Sentry, Healthchecks"]
    UP["Внешний uptime-пробник"]
  end

  subgraph CICD["CI/CD"]
    GHA["GitHub Actions"]
    GHCR[("GHCR")]
  end

  subgraph Later["Phase 2 и по триггерам"]
    EPH["worker-ingest на отдельном хосте<br/>условие №18, ADR"]
    VK[("Valkey<br/>по триггерам C-06")]
    STR["stream: RIS Live"]
    MTN["martin: динамические тайлы"]
    ATL["RIPE Atlas"]
  end

  SPA -->|"HTTPS"| EDGE
  SPA -.->|"виджет"| TS
  EDGE -->|"домен приложения"| RTR
  RTR -->|"статика"| PAGES
  EDGE -->|"basemap"| WRK
  WRK --> R2
  EDGE -->|"оверлеи до 512 МБ, current.json"| R2
  RTR -->|"/v1/*, /auth/*, /readyz, /health/data<br/>+ секретный заголовок"| TUN
  TUN --> CFD
  CFD --> KP
  KP --> API
  API -->|"SQL, LISTEN"| PG
  ING -->|"SQL, COPY, NOTIFY"| PG
  MEAS -->|"SQL, NOTIFY"| PG
  PG -->|"задачи procrastinate"| ING
  PG -->|"задачи procrastinate"| MEAS
  API -->|"OIDC/OAuth, siteverify, DoH, ошибки"| EGR
  ING -->|"загрузки, публикация"| EGR
  MEAS -->|"измерения"| EGR
  EGR --> BGP
  EGR --> CAT
  EGR --> GP
  EGR --> IDP
  EGR --> TS
  EGR -->|"PMTiles, версии манифеста,<br/>current.json, purge URL"| R2
  EGR -->|"MRT-кеш"| OS1
  EGR -->|"WORM-выгрузка audit"| OS2
  EGR -.->|"ошибки, heartbeat"| SEN
  BR -->|"WAL, бэкапы: исключение 443"| OS1
  BR -->|"исключение 443"| OS2
  ALY1 -.-> EGR
  ALY2 -.->|"по приватной сети"| EGR
  EGR -.->|"метрики, логи, трейсы"| GC
  UP -.->|"/readyz, /health/data"| EDGE
  GHA --> GHCR
  GHA -.->|"Kamal через Cloudflare Access<br/>service token"| KP
  ING -.->|"вынос по №18"| EPH
  EPH -.-> PG
  API -.-> VK
  STR -.-> PG
  MTN -.-> PG
  EGR -.-> ATL
```

Исходник: [diagrams/system-architecture.mmd](diagrams/system-architecture.mmd).

### 3.2. Компоненты

| Компонент | Ответственность | Технология | Фаза | Подробности |
|---|---|---|---|---|
| SPA | Оболочка, поиск, панели, карта, сравнение, измерения | React 19.3.x, TypeScript strict, Vite 8.4.x, MapLibre GL JS 6.22.x | 1a | Раздел 9; [09](09-frontend-map-architecture.md) |
| Cloudflare edge | DNS, WAF, CDN, единый origin через Worker-маршрутизатор в той же зоне (на Tunnel — ровно `/v1/*`, `/auth/*`, `/readyz`, `/health/data`; остальное — Pages; S5-52, S6-24), статика (Pages), basemap (Worker + Cache API), R2 (PMTiles и канонический манифест `current.json`), Tunnel, Access (SSH, S5-70), Turnstile | Cloudflare | 1a | [10](10-infrastructure-devops.md) |
| `api` | REST `/v1` + SSE, синхронный путь чтения, приём измерений, граф AS в памяти каждого процесса — rustworkx или компактный CSR, выбор по RSS в SP-03 (S5-69) | FastAPI 0.168.x, uvicorn 0.57.x, Pydantic 2.14.x, psycopg 3.3.x + psycopg_pool (async), rustworkx 0.18.1 | 1a | Разделы 5, 6; [07](07-api-design.md) |
| `worker-ingest` | Загрузка источников, RIB-вид, смежность, история, PMTiles, периодика, обслуживание | procrastinate 3.12.x, bgpkit-parser 0.25.1, Tippecanoe | 1a | Разделы 5, 7.5 |
| `worker-measure` | Оркестрация измерений у провайдера, опрос, нормализация, ledger | procrastinate, httpx | 1b | Разделы 5, 7.4 |
| `egress-proxy` | Forward-proxy с `CONNECT`-allowlist доменов на роль (ACL по исходной docker-сети) и журналом | Squid — ратифицирован (S6-06); tinyproxy отклонён: нет ACL по сети роли | 1a | Раздел 8.3; [10](10-infrastructure-devops.md), [11](11-security.md) |
| `cloudflared`, `kamal-proxy` | Туннель без входящих портов; zero-downtime деплой | Cloudflare Tunnel, Kamal 2.12.x | 1a | [10](10-infrastructure-devops.md) |
| PostgreSQL | Все транзакционные данные, очередь, RIB-вид, лимиты, сессии, audit | PostgreSQL 18 + PostGIS 3.7.x, `pg_trgm` | 1a | [06](06-database-design.md) |
| `pgbackrest` | PITR, repo1 и repo2 у разных провайдеров, хранение 14 дней `[E]`; в том же кастомном образе, что `postgres` (один контейнер), полные и дифф-бэкапы запускают таймеры хоста через `docker exec` (S5-70); еженедельный restore-test на DigitalOcean — он же репетиция DR (S6-03) | pgBackRest 2.60.x | 1a | [10](10-infrastructure-devops.md) |
| Object storage | R2 — публичные PMTiles; Hetzner Object Storage — MRT-кеш и repo1; второй провайдер — repo2, невосстановимые объекты, WORM-выгрузка audit | R2, Hetzner OS, B2 или R2 | 1a | [06](06-database-design.md), [10](10-infrastructure-devops.md) |
| Наблюдаемость | Метрики, логи, трейсы, ошибки, heartbeat'ы, внешний uptime | OTel SDK, Grafana Alloy, Grafana Cloud Free, Sentry, Healthchecks | 1a | Раздел 7.7 |
| CI/CD и IaC | Сборка, тесты, fitness-функции, образ, деплой, миграции; окружения — Docker Compose (dev), Kamal 2 (staging, prod) (S5-70) | GitHub Actions, GHCR, Kamal, Alembic; IaC — OpenTofu + cloud-init для DigitalOcean, Cloudflare и бакетов, выделенные хосты AX42 — версионируемый bootstrap-скрипт (ратифицировано, S6-06) | Phase 0 | [10](10-infrastructure-devops.md) |

### 3.3. Каналы взаимодействия

| Откуда → куда | Механизм | Синхронность | Что передаётся | Ограничения |
|---|---|---|---|---|
| SPA → Cloudflare → Pages, Worker, R2 | HTTPS, HTTP range-запросы PMTiles | синхронно | Статика, тайлы basemap и оверлеев | Origin в чтении тайлов не участвует. Оверлеи < 512 МБ — из R2 за CDN; basemap — через Worker, потому что файлы > 512 МБ CDN не кеширует `[V]` (ADF §0 п. 6) |
| SPA → Worker-маршрутизатор → Tunnel → `kamal-proxy` → `api` | HTTPS, REST, SSE | синхронно; SSE — поток | JSON `{data, meta, links}`, RFC 9457 | Единый origin, CORS не нужен. На origin — ровно `/v1/*`, `/auth/*`, `/readyz`, `/health/data` (S5-52). Worker-маршрутизатор в той же зоне (ADF §4.1 п. 10); Tunnel-hostname принимает только запросы с секретным заголовком Worker, IP клиента — `CF-Connecting-IP` (S6-24). Cache Rules для `/v1/*` и поведение при недоступном Tunnel — `[U]`, SP-04 (11.2 №34) |
| `api` ↔ PostgreSQL | psycopg 3 async, `AsyncConnectionPool` (ADF R5) | синхронно | SQL; `LISTEN` | Пул ≤ 20 соединений на процесс; listener — один на процесс, напрямую или через session-пул. Пик в окне деплоя и единая таблица бюджета соединений — раздел 5.3 и [10](10-infrastructure-devops.md) §3.3 |
| `api` → очередь | procrastinate defer в транзакции запроса | асинхронно | Задача `measure-globalping` | Только через psycopg (D-03, FR-8) |
| Очередь → `worker-*` | procrastinate | асинхронно | Задачи по очередям | Transaction-pooling для воркеров и слушателей запрещён (§8.1 ADF) |
| `worker-*` → `api` | `NOTIFY` | асинхронно | Только идентификаторы: версия данных, `measurement_id` | Payload < 8000 байт в конфигурации по умолчанию `[V]`; доставка только после commit `[V]` |
| `worker-*`, `api` → внешние системы | HTTPS через egress-proxy Squid | синхронно внутри задачи | Запросы к источникам, провайдерам, провайдерам входа | Allowlist доменов на роль (раздел 8.3); прямой выход отбрасывает nftables |
| `worker-ingest` → R2, Object Storage | S3 API через egress-proxy | асинхронно | PMTiles, версии манифеста и `current.json`, MRT-кеш | Публикация версий — раздел 7.5 |
| `pgbackrest` → repo1, repo2 | S3 API, 443 напрямую — поимённое не-HTTP исключение egress (S5-31) | асинхронно | WAL, полные и инкрементальные бэкапы | `archive_timeout=60s`; если pgBackRest поддерживает proxy — тоже через egress-proxy (11.2 №36) |
| `cloudflared` → Cloudflare | исходящее tcp/udp 7844 к диапазонам Cloudflare — поимённое исключение egress | постоянное соединение | Tunnel; SSH через Access | Входящих портов нет |
| `alloy` → Grafana Cloud | OTLP / remote write через egress-proxy (S5-31) | асинхронно | Метрики, логи, трейсы с маскированными IP | 10k серий, 14 дней `[V]` |
| GitHub Actions → app-хост | Kamal через Cloudflare Access: `ssh.proxy_command` с `cloudflared access ssh --hostname %h`, service token Access для CI (S5-70); ветка — Tailscale (условие №40) | — | Деплой образа из GHCR, one-off миграции | Окружения с required reviewers (D-25); деплой в окна ingest запрещён — pre-deploy hook проверяет advisory lock сборки (S5-70); тариф Zero Trust и связка с Kamal — `[U]`, SP-11 (11.2 №35) |

### 3.4. Внешние системы

| Система | Что даёт | Кто вызывает | Фаза | Условие |
|---|---|---|---|---|
| RIPE RIS, RouteViews (MRT), BGPKIT Broker | RIB-дампы для RIB-вида и `as_adjacency`, индекс файлов | `worker-ingest` | 1a | Уровень A (лицензия), атрибуция |
| GeoNames, Natural Earth, DB-IP Lite, iptoasn, RIR stats, RDAP | Города и страны, гео конечных точек, имена AS, группы организаций | `worker-ingest` | 1a | RIR stats и RDAP — «A после SP-01» (FR-14) |
| Архив VRP RIPE NCC (`ftp.ripe.net/rpki/<tal>.tal/YYYY/MM/DD/`, `roas.csv.xz` или `output.json.xz`) | Суточный снимок VRP всех 5 TAL → `routing.rpki_vrp`; ROV — «по снимку VRP на дату D» | `worker-ingest` через egress-proxy, проверка `.sha256` `[V]` (S5-31) | 1a | Роли `rpki-rp` нет. Условия архива и применимость ARIN RPA — SP-01 `[U]` (11.2 №33); ветка — Routinator (условие №36) |
| IX-F Member Export | LAN-префиксы и участники IXP, route server'ы | `worker-ingest` | 1a | Только IXP из allowlist |
| PeeringDB | IXP, площадки | `worker-ingest` → только `qa_pdb` | после G0-9 | C-07′: до `license_grant` — только `qa_only` и только при положительном заключении юриста или после письма |
| TeleGeography | Кабели | `worker-ingest` | 1a/1b при G0-6 | Иначе C-04 = C (без кабелей) |
| Protomaps basemap | Подложка z0–10 (+z11–12 для регионов) | сборка вне рантайма → R2 | 1a | Условия получения сборки — `[U]` (11.2 №8) |
| Globalping API v1 | MTR с 3 probes | `worker-measure` | 1b | G0-2 |
| RIPE Atlas | Измерения | `worker-measure` | Phase 2 | В MVP — только интерфейс `MeasurementProvider` и контрактные тесты |
| Google, GitHub (вход) | Google — OIDC + PKCE; GitHub — OAuth 2.0 + PKCE, личность — `GET /user` (ключ — числовой `id`), email — `GET /user/emails`, ID-токенов нет `[V]` (S6-05) | `api` через egress-proxy | 1b | — |
| Cloudflare | Edge, Worker-маршрутизатор, R2, Worker basemap, Tunnel, Access (SSH), Turnstile, API purge | SPA, `api`, `worker-ingest`, CI | 1a | Turnstile — тарифные ограничения `[U]` (11.2 №10); Zero Trust для SSH — `[U]` (11.2 №35) |
| DigitalOcean (EU) | Staging 24/7, еженедельный restore-test (он же репетиция DR), DR | IaC (OpenTofu), CI | Phase 0 | S6-01; классы в EU и тарификация — `[S]`/`[U]` (11.2 №43) |
| Grafana Cloud, Sentry, Healthchecks, внешний uptime | Наблюдаемость | `alloy`, все роли — через egress-proxy | 1a | Без PII (D-16); heartbeat'ы сгруппированы в ≤ 20 проверок (S5-70), сверх — платный план Healthchecks (S6-38) |

## 4. Модули BC1–BC11 и границы

### 4.1. Модули

Состав данных — по ADF §2.2 с учётом ревизий 3 и 4 (BC5; S5-33, S5-34, S5-37, S5-50, S5-62, S5-63, S6-40). Колонка «Публикует» — эскиз публичного интерфейса (уточнение Stage 5); имена портов окончательно фиксируются в коде walking skeleton. Ядро продукта — BC5 и BC6: здесь NetScope отличается от существующих инструментов (`stage2/architect.md` §3.8.1).

| BC | Пакеты | Ответственность | Владеет данными | Публикует | Роли | Фаза |
|---|---|---|---|---|---|---|
| BC1 Source Registry & Ingestion | `sources` (реестр), `ingest` (оркестрация загрузок) | Адаптеры источников, загрузки, валидация, версии наборов, выпуски данных, лицензии, эффективная политика и `policy_epoch`, lineage, атрибуция, license watch | `data_source`, `dataset_version` (версия одного источника), `ingest_run`, `license_profile`, `license_grant`, `artifact`, `artifact_lineage`; `data_release` — выпуск данных запроса (`meta.dataset_version`, S5-33); `license_policy_state` — `policy_epoch` (S5-50) | `EffectivePolicy` (с `policy_epoch`), `DatasetRegistry` (включая выпуски `data_release`), `Lineage`, `Attribution` | `api` (политика, атрибуция), `worker-ingest` | 1a |
| BC2 Infrastructure Catalog | `catalog` | Справочник объектов с геометрией; LAN IXP для разметки hop'ов | `ixp`, `ixp_lan_prefix`, `ixp_lan_member`, `facility`, `city`, `country`, `cable`, `landing_point`, `external_id`, `entity_claim` | `Catalog`: объект по id, IXP по LAN-адресу, город | все | 1a; слои — по G0-6, G0-9 |
| BC3 Routing Intelligence | `routing` | RIB-вид, prefix→origin, смежность AS, граф AS (rustworkx или компактный CSR), группы организаций, снимок VRP | `vantage_peer`, `rib_version` (реестр, logged) и UNLOGGED-указатель `current_rib_version` (S5-62), `rib_view_v{N}`, `as_path_v{N}`, `rib_prefix_v{N}`, `prefix_origin`, `as_adjacency` (таблицы с интервалами `valid` — только BC3, S5-34), `as_rel` (пусто до Phase 2), `org_group`, `rpki_vrp` (S5-31, S5-63); схемы `qa_caida`, `qa_pdb` — у QA-роли | `RibView` (LPM, пути к префиксу), «цель в RIB» и IP→AS — по logged `prefix_origin` (S5-62), `AsGraph` (соседи, `position_stats`, upstream-кандидаты, stub, transit degree), `OrgGroups` | `api`, `worker-ingest`, `worker-measure` (чтение) | 1a |
| BC4 Measurement | `measurements`, `integrations` | Приём, TargetPolicy, ledger, оркестрация провайдера, нормализация hop'ов, opt-out | `measurement`, `measurement_event`, `measurement_hop`, `provider_account`, `credit_ledger`, `target_policy`, `opt_out` | `MeasurementIntake`, `MeasurementQuery`, порт `MeasurementProvider` | `api` (приём, чтение, SSE), `worker-measure` | 1b |
| BC5 Geolocation & Path Inference | `geo`, `physical` | Гео конечных точек (DB-IP Lite); геопроекция hop'ов по профилю MVP; калиброванный профиль и кабельные кандидаты — Phase 1.5 | `ip_geo_dbip` (1a: гео конечных точек для карточек prefix/IP и концов логической дуги); `cloud_region_metro` (с `u_anchor_km`) и `hop_geo` (1b); `geo_reference`, `geo_method_calibration`, `calibration_pair` типа `geo`, `ixp_member_locality`, `probe_position_check` (Phase 1.5) (S5-37) | `EndpointGeo`, `HopGeoProjector` | `api`, `worker-measure` | 1a (`ip_geo_dbip`) / 1b / 1.5 |
| BC6 Route Analysis & Comparison | `routes` | Разрешение конечных точек (D-27), S0–S4, сборка `RouteSet`, confidence и representativeness, `compare` через `projection`, snapshot'ы | `route_snapshot`; `RouteSet` не хранится | `EndpointResolver`, `RouteAssembler`, `Comparator` | `api` | 1a |
| BC7 Temporal History | `history` | Логика диффа, watchlist; в 1a — журнал агрегированных префиксов B из запросов (без `user_id`); `path_epoch` — Phase 2 backfill из RIB-архивов RIS и RouteViews (S6-40); интерфейс — Phase 2 | `watchlist`, `prefix_b_log` (журнал, 1a), `path_epoch` (Phase 2); интервалы `as_adjacency` и `prefix_origin` — данные BC3, читаются через его интерфейс (S5-34) | `HistoryRecorder` | `worker-ingest`; `api` пишет журнал | журнал — 1a; `path_epoch` и интерфейс — Phase 2 |
| BC8 Map Delivery | `tiles` | Сборка PMTiles по лицензионным классам (включая `open-osm-*`, S6-02), публикация в R2, манифест | канонический манифест `current.json` и версии `manifest/<version>.json` в R2 (S5-32); записи артефактов — в BC1 | `TileBuilder`, `Manifest` | `worker-ingest` (сборка, публикация манифеста), `api` (`/v1/map/layers` — та же запись в конверте API) | 1a |
| BC9 Search | `search` | Омнипоиск: `pg_trgm`, GeoNames, LPM | триграммные индексы, GeoNames | `Search` | `api`, `worker-ingest` (индексы) | 1a |
| BC10 Identity & Workspace | `identity` | Вход: Google — OIDC + PKCE, GitHub — OAuth 2.0 + PKCE (личность — `GET /user`, ключ — числовой `id`; S6-05); сессии, согласие, квоты | `app_user`, `session`, `consent_record`, `quota`, `api_key` (механизм) | `Identity`, `Quota`, `Consent` | `api` | 1b |
| BC11 Platform Edge | `edge` | Rate limiting, идемпотентность, audit, продуктовые счётчики, кеш | `rate_limit_gcra` (UNLOGGED), `idempotency_key`, `audit_event`, продуктовые счётчики | порты `RateLimiter`, `Cache`; `Idempotency`, `Audit` | все | 1a |

**Сборка confidence** (ревизия 4, ч. 2, S6-41; ADF §5.7, D-21 R4.2): итоговые `confidence`, `representativeness` и `final_level` собирает BC6. В MVP confidence — **порядковая шкала по таблице правил** [08](08-network-routing-engine.md): база — класс доказательства; флаги MOAS/AS_SET и RIB старше 10 ч понижают уровень; элементные флаги понижают элемент, а не маршрут; итог ограничен потолком репрезентативности. API отдаёт уровни без `score`. Численный индекс и его факторы — Phase 2, по условию №41. Кто что поставляет: BC3 и BC4 — класс доказательства и свежесть (BC3 для логического пути, BC4 для измеренного); BC4 — флаг `UNCONFIRMED_HOP_AS`; BC5 — данные для confidence узла `geo_projection` (S5-03).

### 4.2. Правила границ

1. Модуль владеет своей схемой PostgreSQL. Писать в неё может только он.
2. Чужие данные читаются через публичный интерфейс модуля (`<module>.public`) или через опубликованную read-модель (VIEW с явными grant'ами). Импорт внутренних пакетов чужого модуля запрещён.
3. Наружу ходят только `ingest` (BC1) и `integrations` (BC4; с шага 2 — сигналы мониторинга Healthchecks, зависит только от `common`). Исключения для платформенных вызовов `api` — раздел 8.3.
4. Роли prod (`api`, `worker-*`) не имеют доступа к `qa_caida` и `qa_pdb`. Их читает только QA-роль; наружу из QA-схем выходят только агрегированные метрики качества. Агрегаты по PeeringDB до grant не публикуются (R2-3).
5. Публичные значения проходят эффективную политику дважды: при вычислении (каскады работают только на источниках с `pipeline` и публичным `display_scope`) и при сериализации (fail-closed: `null` + `SOURCE_NOT_DISPLAYABLE` + запись в audit) (D-29).
6. Модули не знают об HTTP: роутеры FastAPI и точки входа воркеров живут в слое приложения и вызывают публичные интерфейсы модулей.

### 4.3. Допустимые зависимости

Уточнение Stage 5. Таблица выведена из потоков раздела 7 и исключает циклы. Пакет `ingest` относится к BC1, но стоит на верхнем уровне: он оркестрирует загрузки и вызывает интерфейсы записи BC2, BC3, BC7, BC8 и BC9. Пакет `sources` (реестр и политика) — базовый, на него опираются все. Так решается цикл «BC1 ↔ BC3»: `routing` зависит от `sources`, а `ingest` — от `routing`.

| Модуль | Может зависеть от |
|---|---|
| `common` (общее ядро, не BC: конфигурация, логирование, OTel, фабрика сессий БД, идентификаторы, время) | — |
| `edge` (BC11) | `common` |
| `sources` (BC1) | `common`, `edge` |
| `catalog` (BC2) | `sources` |
| `identity` (BC10) | `common`, `edge` |
| `routing` (BC3) | `sources`, `catalog` |
| `geo`, `physical` (BC5) | `sources`, `catalog`, `routing` |
| `search` (BC9) | `sources`, `catalog`, `routing` |
| `history` (BC7) | `sources`, `routing` |
| `tiles` (BC8) | `sources`, `catalog`; `routing` — с Phase 2 (агрегаты) |
| `measurements`, `integrations` (BC4) | `sources`, `catalog`, `routing`, `geo`, `identity`, `edge` |
| `routes` (BC6) | `sources`, `catalog`, `routing`, `geo`, `measurements`, `search` |
| `ingest` (BC1, оркестрация) | `sources`, `catalog`, `routing`, `history`, `tiles`, `search`, `geo` |
| Слой приложения (`app.api`, `app.worker`) | публичные интерфейсы всех модулей |

### 4.4. Роли БД: механизм FR-15(а)

**Утверждено** (реестр 10.12, FR-15(а); ревизия 4, S5-35 — текст D-01, §2.2 и §8.3 ADF приведён к этой формулировке): роль БД — **на runtime-роль (login-роль)**, это граница безопасности. Внутри `api` модули разделяются отдельными пулами или `SET LOCAL ROLE` — это граница кода, а не безопасности.

**Уточнение Stage 5 — двухуровневая модель с `SET LOCAL ROLE` по умолчанию.** Имена и права ролей — нормативный перечень [06-database-design.md](06-database-design.md) §16.2; ниже — только механизм.

| Уровень | Роли (имена — 06 §16.2) | Назначение | Граница безопасности |
|---|---|---|---|
| Runtime-роль (LOGIN) | `ns_api`, `ns_ingest`, `ns_measure`, `ns_migrator` (владелец схем, только one-off миграций), `ns_qa` (только QA-контур); служебные роли — по 06 §16.2 | Подключение процесса; объединение прав всех модулей, которые роль исполняет | **Да.** Компрометация `api` ограничена правами `ns_api`: нет `qa_*`, нет записи в чужие схемы, кроме объявленных |
| Модульная роль (NOLOGIN) | `m_routes`, `m_catalog`, `m_identity`, `m_measurements`, `m_edge` | Транзакция переключается на роль модуля при входе в его интерфейс: `SET LOCAL ROLE m_<module>`. Членство runtime-роли — без наследования прав, с правом `SET` | **Нет.** `RESET ROLE` и `SET ROLE NONE` доступны любому пользователю `[V]` (https://www.postgresql.org/docs/18/sql-set-role.html). Это защита от случайного обращения к чужой схеме, а не от атакующего |

Почему `SET LOCAL ROLE`, а не пулы. `SET LOCAL` действует до конца текущей транзакции `[V]` (https://www.postgresql.org/docs/18/sql-set.html), поэтому соединение возвращается в общий пул без модульной роли. Отдельные пулы на модуль `[E]`: `api` обслуживает ≈ 10 модулей; даже по 1–2 соединения на пул × 3 процесса — это 30–60 соединений простоя при бюджете ≤ 20 на процесс.

Открыто до SP-03 `[U]`: транзакция приёма измерения пересекает BC4, BC10 и BC11 и ставит задачу procrastinate в той же транзакции. Нужно проверить, что переключение ролей внутри транзакции совместимо с defer на внешнем соединении (разделы 6.2 и 7.4). Запасной вариант: оставить только runtime-роли с grant'ами на нужные схемы, а модульные границы держать в коде (import-linter и тест прав, раздел 10). Он тоже соответствует FR-15(а).

### 4.5. Структура репозитория

Уточнение Stage 5, эскиз:

```text
backend/
  netscope/
    common/          # общее ядро без доменной логики
    sources/ ingest/ catalog/ routing/ measurements/ integrations/
    geo/ physical/ routes/ history/ tiles/ search/ identity/ edge/
      public.py      # публичный интерфейс модуля и DTO
      _internal/     # домен, репозитории, адаптеры — импорт извне запрещён
    app/
      api/           # HTTP: main (приложение, OpenAPI), deps, errors, envelope, caching, paging
        routers/     # эндпоинты /v1 — только разбор запроса, вызов сценария, кеш
        schemas/     # Pydantic-схемы ответов
        presenters/  # результат модуля → схема ответа (чистые функции)
      cli/           # CLI netscope: main (корень) и группы ingest, routing, routes, tiles
      worker/        # procrastinate: app (очереди), tasks (задачи и периодика 10 §6.2), runner (старт роли ingest)
  migrations/        # Alembic expand/contract
web/                 # SPA
```

**Слои внутри модуля и приложения** (уточнение шага 1.2, 2026-12-17):
- сценарий — функция в `<module>/public.py` (реализация — `_internal/service.py`): решения о данных, выбор варианта, пересчёт идентификаторов; ошибки сценария — доменные исключения;
- правила домена без ввода-вывода — в `_internal/` (например, формат `route_id` — `routes/_internal/route_id.py`, сравнение — `compare.py`);
- роутер — разбор запроса, вызов одного сценария, presenter, кеш-заголовки; бизнес-логики и SQL в роутерах нет;
- presenter — отображение результата сценария в схему ответа; в коды HTTP доменные исключения переводит `app/api/errors.py`.

Точки входа одного образа: `netscope api`, `netscope worker --role ingest`, `netscope worker --role measure`, `netscope migrate`. Каждая загрузка доступна и как CLI: `netscope ingest run <source> <partition_key>` (D-04).

## 5. Runtime-роли и размещение

### 5.1. Роли

| Роль | Что исполняет | Модули | Очереди | Сеть и исходящий трафик | Роль БД | Фаза |
|---|---|---|---|---|---|---|
| `api` | FastAPI, stateless. Один контейнер, N процессов uvicorn (стартово 2–3 `[E]`). В каждом процессе — граф AS текущей `graph_version` (rustworkx или компактный CSR, выбор по RSS в SP-03; S5-69) и один listener `NOTIFY`: смена выпуска, `policy_epoch` (сброс слоя кеша L1, S5-50), события измерений | все, кроме `ingest` | ставит в `measure-globalping` | Публичная сеть за Tunnel; наружу — только через egress-proxy: token endpoints провайдеров входа, `GET /user` и `GET /user/emails` GitHub, Turnstile siteverify, DoH-резолвер, Sentry (раздел 8.3) | `ns_api` | 1a |
| `worker-ingest` | Загрузки, RIB-вид, смежность, интервалы `valid` (таблицы BC3), суточный снимок VRP, PMTiles и манифест, обслуживание. Регистрирует периодические задачи procrastinate (роли `scheduler` нет). При старте и раз в 10 мин сверяет реестр `rib_version` (раздел 7.5, S5-62) | `ingest`, `sources`, `catalog`, `routing`, `history`, `tiles`, `search`, `geo` | `ingest`, `tiles` (`concurrency=1` для тяжёлых), `compute`, `default` | Наружу — через egress-proxy | `ns_ingest` | 1a |
| `worker-measure` | **Единственная** роль с ключами провайдеров: создание и опрос измерений, повтор ворот TargetPolicy 1–5 и kill-switch, нормализация, ledger, синхронизация бюджета провайдера | `measurements`, `integrations`, `geo`, чтение `routing` и `catalog` | `measure-globalping`; `measure-atlas` — Phase 2 | Отдельная docker-сеть `internal`, наружу — только через egress-proxy | `ns_measure` | 1b |
| `egress-proxy` | Forward-proxy **Squid** с allowlist доменов на роль (ACL по исходной docker-сети), журнал; прямой выход контейнеров отбрасывает nftables (S5-31) | — | — | Единственный путь наружу для HTTP(S) всех ролей | — | 1a |
| `cloudflared` | Tunnel до `kamal-proxy`; SSH через Cloudflare Access — ingress `ssh://` к app-хосту и по приватной сети к data-хосту (S5-70); входящих портов нет | — | — | Исходящее tcp/udp 7844 к диапазонам Cloudflare — поимённое исключение egress | — | 1a |
| `kamal-proxy` | Zero-downtime деплой: health check → переключение → дренирование `[V]` | — | — | — | — | 1a |
| `alloy` | Агент метрик, логов и трейсов с маскированием IP | — | — | → Grafana Cloud через egress-proxy (S5-31) | — | 1a, оба хоста |
| `postgres` (с pgBackRest) | PG 18 + PostGIS; pgBackRest — в том же кастомном образе, один контейнер; полные и дифф-бэкапы запускают таймеры хоста через `docker exec` (S5-70) | — | — | Только приватная сеть (vSwitch или WireGuard), TLS; исходящее 443 к двум S3-endpoint'ам — поимённое исключение egress (через proxy, если pgBackRest его поддерживает, 11.2 №36) | — | 1a, accessory на data-хосте |
| `stream`, `martin` | RIS Live; динамические тайлы | — | — | — | — | Phase 2 |
| `valkey` | GCRA и кеш | — | — | Приватная сеть, ACL | — | по триггерам C-06 |

Роли `rpki-rp` в MVP нет (ревизия 4, S5-31; исключение из уточнений Stage 5, S6-12): VRP — суточный снимок архива RIPE NCC, его берёт `worker-ingest` через egress-proxy. Ветка (условие №36) — Routinator только по RRDP (`--disable-rsync`) и через egress-proxy (`--rrdp-proxy` `[V]`) с ACL роли «CONNECT :443 к любому домену с журналом», +0,75 ГБ RAM `[E]`; прямого выхода нет и в ветке.

**Очереди `compute` и `default`** (ADF D-04 R4, S5-36) исполняет `worker-ingest`:
- `compute` — пересчёт эффективной политики и lineage (рост `policy_epoch`), эпохи watchlist (`path_epoch` — с Phase 2, S6-40), агрегаты продуктовых счётчиков, обнуление связи «пользователь — измерение» по сроку (≤ 12 мес. `[E]`, S5-74). Уточнение Stage 5: сюда же — пересборка поисковых индексов и рендер текстовой OG-карточки, если она не синхронна; в тех же cgroup-лимитах;
- `default` — housekeeping: очистка завершённых задач procrastinate, retention (сырой `jsonb` измерений — 90 дней, `route_snapshot` — 12 мес. без использования, MRT-кеш ≤ 72 ч), суточная WORM-выгрузка audit, license watch.

Синхронизация бюджета провайдера с `GET /v1/limits` `[V]` в `default` не входит: её ставит периодика в очередь `measure-globalping`, а исполняет `worker-measure`, потому что ключ есть только у неё (S5-36). Периодика синхронизации регистрируется **только при включённом измерительном контуре** — с 1b, когда роль `worker-measure` развёрнута; иначе в 1a задачи копились бы без потребителя (≈ 288 в сутки `[E]`). Задача ставится с queueing lock, поэтому в очереди не больше одной. Queueing lock против накопления задач при замедлении обработки рекомендует документация procrastinate, аргументы `App.periodic` совпадают с `Task.configure()` `[V]` (https://procrastinate.readthedocs.io/en/stable/howto/advanced/cron.html, WebFetch 2026-12-15; Context7 недоступен — исчерпана квота); поведение без потребителя — `[E]`, проверка в SP-03.

Периодику регистрирует `worker-ingest`. Исполняет её роль, которая слушает целевую очередь. Периодические задачи procrastinate дедуплицируются между воркерами `[V]` (D-02).

### 5.2. Размещение

| Хост | Роли | Класс | Примечание |
|---|---|---|---|
Ревизия 4, ч. 2 (S6-01): вся линейка Hetzner Cloud (CX, CAX, CPX, CCX) на 2026-12-15 «currently unavailable» `[V]`. Prod — два выделенных сервера; staging, restore-test и DR — DigitalOcean. App и data — всегда в одной площадке: разнос по провайдерам добавил бы 10–30 мс на запрос `[E]`.

| Хост | Роли | Класс | Примечание |
|---|---|---|---|
| app-хост | `api`, `worker-ingest`, `worker-measure`, `egress-proxy`, `cloudflared`, `kamal-proxy`, `alloy` | Hetzner AX42: 8 ядер, 64 ГБ ECC, 2 × 512 ГБ NVMe; €99/мес + €49 setup `[V]` | Один парк с data-хостом (HEL1 или FSN1); связь — vSwitch `[U]` (11.2 №38) или WireGuard. Периметр — nftables и firewall Robot; входящих портов нет |
| data-хост | `postgres` (с pgBackRest), `alloy` | Hetzner AX42 (как выше) | RIB-вид ≈ 7–8 ГБ на версию, при смене версии — до двух одновременно; 64 ГБ снимают риск памяти в окне сборки (S5-68), ветка data-VM 32 ГБ (№38) снята |
| staging | Все роли, 24/7 | DigitalOcean (EU), Basic 4 vCPU / 8 ГБ — $48 `[V]` | Kamal, как prod; отдельные аккаунты провайдеров prod и staging (D-11) |
| restore-test и DR | `postgres` из repo1/repo2; при DR — всё окружение | DigitalOcean, посекундная тарификация | Еженедельный restore-test — он же репетиция DR (S6-03); IaC — OpenTofu |
| Вынос `worker-ingest` | `worker-ingest` | отдельный хост в той же площадке | Только по условию №18 через ADR (раздел 11.2); эфемерной ingest-VM в базе нет (S6-01) |

Prod-хосты закупаются в неделю 2–3 Phase 0 и служат стендом G0-10 и G0-4. Ветка, если 2 × AX42 в одном парке не заказать в неделю 1–2, — всё на DigitalOcean (условие №16, ≈ 270–370 USD/мес). Риск одного парка Hetzner закрывает DR на DigitalOcean (раздел 12). Схема хостов, сетей и портов — в [10-infrastructure-devops.md](10-infrastructure-devops.md).

### 5.3. Изоляция ресурсов и проверка бюджетов

- На каждый контейнер — `mem_limit`, `cpus`, `oom_score_adj`; бюджет памяти — по одному списку контейнеров в [10](10-infrastructure-devops.md) §3.2 и [16](16-performance-and-capacity.md) §4.6 (S6-07). При нехватке памяти ядро убивает ingest раньше `api`. Тяжёлые очереди — `concurrency=1`, окна вне пика. Алерт на свободное место в рабочем каталоге ingest (D-02, §8.1 ADF).
- Контейнеры non-root и read-only. Разбор MRT и дампов идёт с лимитами размера, времени и памяти (cgroup) в memory-safe парсере на Rust (§8.3 ADF).
- **Память графа** `[E]`: граф AS в памяти каждого процесса `api` — rustworkx (≈ 20–80 МБ) или компактный CSR на массивах (≈ 6–25 МБ); выбор по RSS в SP-03 (PoC-3), бюджет — 300 МБ на процесс (S5-69). Худший случай бюджета — 3 процесса × 300 МБ × 2 (двойной RSS во время подмены) = 1,8 ГБ ≈ 3% от 64 ГБ app-хоста AX42. Основную память `api` займут интерпретатор и библиотеки — замер в SP-04. Триггер выноса ingest (№18) — RSS app-хоста > 75%, то есть ≈ 48 ГБ; в MVP он недостижим (S6-01, S6-07).
- **Rolling deploy** (S5-70): деплой Kamal в окна ingest запрещён — pre-deploy hook проверяет advisory lock сборки. Условие №18 меряется вне окон деплоя: удвоение `api` во время деплоя в измерение не входит.
- **Соединения с PG** `[E]`: пулы `api` 3 × 20 = 60, listener'ы `api` 3, воркеры и их listener'ы ≈ 4–8, one-off миграции 1, QA-роль ≤ 2. **Пик в окне деплоя:** при rolling deploy Kamal новый контейнер `api` поднимается, пока жив старый ([10](10-infrastructure-devops.md) §3.2), поэтому пик — 2 × (3 × 20 + 3) + 4–8 + 1 + ≤ 2 ≈ 133–137, больше `max_connections` = 100. Итог здесь не дублируется: единая таблица бюджета соединений — у владельца `max_connections`, [10](10-infrastructure-devops.md) §3.3 (сверка — [16](16-performance-and-capacity.md) §4.1). Как снять пик — открытый вопрос для 10 и 16 (раздел 14 №14): меньший пул на процесс (по оценке Little в 16 — ≈ 8 запросов в полёте на P2), `max_connections` ≥ 150 или запрет деплоя под нагрузкой P2. Значение в этом документе не выбирается; проверка — нагрузочный тест SP-04.

## 6. Контракты между модулями и ролями

### 6.1. Внутрипроцессные интерфейсы

Уточнение Stage 5: эскиз операций; сигнатуры фиксируются в walking skeleton. Каждый порт с несколькими реализациями покрыт контрактными тестами.

| Интерфейс | Владелец | Потребители | Ключевые операции | Инварианты |
|---|---|---|---|---|
| `EffectivePolicy` | BC1 `sources` | все сериализаторы, `tiles`, экспорт, snapshot'ы, каскады `geo` и IP→AS | `allowed(source_set, output_class, mode)`, `publishable_sources(output_class, mode)` | Эффективная политика = профиль ∩ grants ∩ режим ∩ статус оператора. Fail-closed. Каждый пересчёт (grant, отзыв, смена режима, license watch) увеличивает `policy_epoch` в `license_policy_state` (logged, S5-50). Решение кешируется в процессе; ключ слоя кеша L1 содержит `policy_epoch`, кеш сбрасывается по `NOTIFY ns_policy` |
| `DatasetRegistry`, `Lineage` | BC1 | `ingest`, `tiles`, `routes` | `begin_run`, `publish_version`, `publish_release(rib_version, graph_version, source_versions)` → `release_id`, `record_lineage(artifact, versions)`, `affected_by(source)` | Каждая версия несёт `license_regime_at_collection`. Выпуск `data_release` создаётся при публикации RIB-вида или графа; версии справочников закрепляются в ближайшем выпуске и отдельного выпуска не создают (S5-33) |
| `RibView` | BC3 | `routes`, `measurements`, `search`, TargetPolicy | `lpm(ip)`, `covering_prefixes(pfx)`, `paths_to(pfx, peers, rib_version)`; `in_rib(ip)` и IP→AS hop'ов — по logged `prefix_origin` (открытые интервалы последнего снимка) | Чтения RIB-вида — в закреплённом выпуске; нет указателя `current_rib_version` (UNLOGGED очищен) → `DATA_REBUILDING`. `in_rib` и IP→AS не зависят от UNLOGGED RIB-вида и работают при `DATA_REBUILDING`; `prefix_origin` старше 24 ч → fail-closed, 503 `DATA_REBUILDING` (S5-62) |
| `AsGraph` | BC3 | `routes`, `measurements` (подбор уровня L3/L4) | `neighbors(asn)`, `position_stats`, `upstream_candidates`, `is_stub`, `transit_degree` | Только смежность; наблюдаемые пути граф не собирает (D-07). Операция p95 ≤ 100 мс |
| `Catalog` | BC2 | `routes`, `geo`, `measurements`, `tiles`, `search` | `ixp_by_lan_address(ip)`, `object(id)`, `city(id)` | До grant PeeringDB — только IX-F allowlist |
| `EndpointGeo`, `HopGeoProjector` | BC5 | `routes`, `measurements` | `endpoint_geo(ip)`; `project(hops, probe_meta, version)` → `hop_geo[]` | Профиль MVP: диск — только `rtt_bound` от probe-якоря с `position_basis = cloud_region`; диск строится для любого hop'а, включая hop из LAN IXP, по общим правилам (центр — метро якоря, радиус 100 × RTT_min + U_anchor ≤ 300 км) плюс подпись IXP; позиции в городе IXP — никогда (S6-29) |
| `MeasurementProvider` | BC4 `integrations` | `measurements` | `create(spec)`, `poll(ref)`, `limits()` | Реализация Globalping — в 1b; Atlas — интерфейс и контрактные тесты |
| `MeasurementIntake` | BC4 | слой приложения | `submit(user, spec, consent, idempotency_key)` → 202 | Ворота TargetPolicy 0–10 по порядку раздела 7.4 (S6-20, S6-21); резерв квоты, запись и defer — одна транзакция |
| `RouteAssembler`, `Comparator`, `EndpointResolver` | BC6 | слой приложения | `route_set(spec, pin)`, `compare(ids или specs)`, `resolve(q)` | `route_id` обратим, хранилища спецификаций нет (S5-47; ADF §4.2, D-18 R4): логический элемент — `r1.<base64url(канонический spec + ключ элемента)>.<release_id>`, измеренный — `m.<measurement_id>.<result_index>`; если выпуск удалён — пересчёт на текущем и `meta.superseded_route_id`. Разные `kind` сравниваются только через `projection` |
| `RateLimiter`, `Cache` | BC11 | все | `check(key, rate, burst)`; `get`, `set`, `single_flight` | Реализация MVP — PG (UNLOGGED GCRA, `external_response_cache`); Valkey — по триггеру, тот же контракт |
| `Audit`, `Idempotency` | BC11 | все | `append(event)`; `begin(key, request_hash)` | Audit — append-only; суточная WORM-выгрузка |
| `Identity`, `Quota`, `Consent` | BC10 | `measurements`, слой приложения | `session(cookie)`, `reserve`, `record_consent` | Сессии и квоты — только в PG |
| `HistoryRecorder` | BC7 | `ingest`, слой приложения (журнал) | дифф снимков; запись журнала агрегированных префиксов B из запросов (1a; пишет `api`, роль `ns_api` — 06); `path_epoch` — Phase 2 backfill (S6-40) | Интервалы `valid` хранятся в таблицах BC3 и пишутся через его интерфейс (S5-34). Разрешение: `prefix_origin` — 8 ч, `as_adjacency` — 24 ч. Журнал — без `user_id` |
| `TileBuilder`, `Manifest` | BC8 | `ingest`, слой приложения | `build(class, versions)`, `publish_manifest(version)`, `current()` | Класс с недопустимым источником не собирается. Публикация пишет `manifest/<version>.json` и перезаписывает канонический `current.json` в R2; отзыв перезаписывает `current.json` и делает purge его URL (S5-32) |

### 6.2. Контракты между ролями

**Задачи procrastinate** (уточнение Stage 5; имена ратифицированы, S6-12):

| Задача | Очередь | Ставит | Исполняет | Идемпотентность и тайминги |
|---|---|---|---|---|
| `ingest.run(source, partition_key)` | `ingest` | периодика, CLI, оператор | `worker-ingest` | `ingest_run` + `pg_advisory_lock`; повтор безопасен |
| `routing.publish_rib(version)` | `ingest` | `ingest.run` для набора путей | `worker-ingest` | Публикация по D-26: индексы и `ANALYZE`, валидация, смена UNLOGGED-указателя и запись `data_release`; при провале валидации версия не публикуется |
| `tiles.build(class)` | `tiles` | `ingest`, отзыв | `worker-ingest` | Детерминированное имя файла по версиям входа |
| `measure.submit(measurement_id)` | `measure-globalping` | `api` в транзакции приёма | `worker-measure` | По `measurement_id`; TTL в очереди 90 с (S6-27), затем `expired` + refund |
| `measure.poll(measurement_id, attempt)` | `measure-globalping` | `measure.submit`, сама себя через `schedule_in` | `worker-measure` | Общий таймаут ≥ таймаута probe + 10 с |
| `license.revoke(source_id)` | `default` | оператор, license watch | `worker-ingest` | Тайлы ≤ 4 ч, источник целиком ≤ 1 рабочий день |
| `maintenance.*` | `default` | периодика | `worker-ingest` | Раздел 5.1 |

**Каналы `NOTIFY`** (уточнение Stage 5; имена ратифицированы, S6-12). Payload — только идентификаторы, < 8000 байт `[V]` (https://www.postgresql.org/docs/18/sql-notify.html). Уведомление доставляется только после commit `[V]`, поэтому источник истины — таблицы, а `NOTIFY` лишь будит получателя. После переподключения listener перечитывает указатели; страховочный таймер — 30 с (D-07).

| Канал | Кто шлёт | Кто слушает | Payload | Реакция |
|---|---|---|---|---|
| `ns_data_version` | `worker-ingest` | процессы `api` | `release_id` нового выпуска (`rib_version`, `graph_version`) | Обновить указатель выпуска; граф загружать в фоне и атомарно подменять ссылку **только при смене `graph_version`** (S5-33) |
| `ns_measurement_event` | `worker-measure` | процессы `api` | `measurement_id`, `event_id` | Разбудить SSE-потоки этого измерения; события читаются из `measurement_event` по `id > Last-Event-ID` |
| `ns_policy` | `worker-ingest`, админ-действие | процессы `api` | `policy_epoch`, `source_id` | Сбросить кеш эффективной политики и записи манифеста; новый `policy_epoch` меняет ETag и ключ слоя кеша L1 (S5-50) |
| `ns_manifest` | `worker-ingest` | процессы `api` | версия манифеста | Сбросить кеш записи манифеста для `GET /v1/map/layers` в процессе (слой кеша L1) |

**Read-модели.** Чтение чужих данных другой ролью — только через VIEW с явными grant'ами. Пример: `worker-measure` читает `prefix_origin` (IP→AS hop'ов и «цель в RIB», S5-62) и `as_adjacency` (правило `UNCONFIRMED_HOP_AS`, ворота 5) через read-модели BC3. Перечень read-моделей ведёт [06-database-design.md](06-database-design.md).

**Транзакционный defer (FR-8).** procrastinate ставит задачу на внешнем соединении только через `PsycopgConnector` (psycopg `AsyncConnection`), `SyncPsycopgConnector` или `SQLAlchemyPsycopg2Connector`; остальные коннекторы бросают `ConnectorException` `[V]` (https://github.com/procrastinate-org/procrastinate/blob/3.12.0/docs/howto/production/external_connection.md). С ревизии 5 (решение владельца 2026-12-16) приложение работает с psycopg напрямую, без SQLAlchemy, поэтому в `configure(connection=…)` передаётся соединение из пула `api` как есть. Остаётся `[U]` совместимость с `SET LOCAL ROLE` — проверка в SP-03 (ADF 11.2 №27). Эскиз:

```text
async with pool.connection() as conn, conn.transaction():   # psycopg 3 async, одна транзакция
    measurements.insert(conn, ...); quota.reserve(conn, ...); ledger.reserve(conn, ...)
    idempotency.store(conn, ...); audit.append(conn, consent_ref)
    await measure_submit.configure(connection=conn).defer_async(measurement_id=id)
# commit — при выходе из conn.transaction(); задача видна воркеру только после commit
```

Запасной вариант — outbox + relay (ADF §1).

### 6.3. Внешние контракты

| Контракт | Суть | Где описан |
|---|---|---|
| REST `/v1`, OpenAPI 3.1 | Контракт первым; конверт `{data, meta, links}`; `meta`: `dataset_version` (= `release_id` выпуска `data_release`, S5-33), `policy_epoch` (S5-50), `data_as_of` по источникам, `sources[]`, `attribution`; ошибки — RFC 9457, `code` = доменный `reason_code` ∪ транспортные коды 07 (S5-53); `/v1` меняется только аддитивно | [07](07-api-design.md) |
| `PathObservation` | Discriminated union по `kind`, `snake_case`; `projection` — представление в `compare`, не `kind` | [08](08-network-routing-engine.md), [07](07-api-design.md) |
| Манифест слоёв | Канонический манифест — `current.json` в R2; `/v1/map/layers` — та же запись в конверте API (S5-32); поля — 07 §11.6 и 09 §5.3 | [07](07-api-design.md), [09](09-frontend-map-architecture.md) |
| PMTiles-классы | `base-*`, `open-*`, `open-osm-*` (OSM, ODbL, «неполно», с 1a, S6-02), `ixf-*`, `pdb-*` (только при `bulk`), `cables-<src>-*`, `agg-*` (Phase 2); иммутабельные имена файлов | [09](09-frontend-map-architecture.md), [06](06-database-design.md) |
| Типы фронтенда | Генерируются из OpenAPI, включая enum `kind` | [09](09-frontend-map-architecture.md) |

**Группы эндпоинтов → модули и роли** (по ADF §4.2):

| Группа | BC | Роль | Класс кеша | Фаза |
|---|---|---|---|---|
| Search, Endpoints | BC9; BC6 + BC3 | `api` | публичный, короткий (CDN-TTL — `Cloudflare-CDN-Cache-Control`, раздел 8.1) | 1a |
| ASN, Prefix / IP | BC3; гео конечной точки — BC5 | `api` | публичный | 1a |
| Catalog | BC2 | `api` | карточки уровней B/C (`ixps`, `facilities`, `cables`) — `Cache-Control: private, max-age=60` + ETag, CDN не кеширует; потолок уникальных объектов и детектор перебора — на origin, слой лимитов L2 (S5-49) | 1a |
| Map (`current.json` в R2; `/v1/map/layers`) | BC8 | SPA читает `current.json` через CDN; `/v1/map/layers` в `api` — та же запись для API-клиентов и тестов | `current.json` — `public, max-age=60, stale-while-revalidate=60, stale-if-error=14400`; `/v1/map/layers` — как публичные GET (S5-32) | 1a |
| Routes, Compare, Snapshots | BC6 | `api` | Routes — публичный: CDN-TTL в `Cloudflare-CDN-Cache-Control`, браузеру `max-age=0` + ETag (`release_id`, `policy_epoch`, запрос); compare с `m.`-идентификаторами — только вошедшим, `private, no-store`. Snapshot — иммутабельно содержимое (закреплённый `release_id`), политика применяется при каждом чтении; CDN — `Cloudflare-CDN-Cache-Control: max-age=3600, stale-if-error=14400`; при отзыве — purge по `artifact_lineage` (S5-51) | 1a; compare по IXP и городу — 1b |
| Sources | BC1 | `api` | публичный | 1a |
| Measurements, Opt-out | BC4 | `api` → `worker-measure` | `private, no-store` | 1b |
| Me / Auth | BC10 | `api` | `no-store` | 1b |
| Health / Admin | BC11, BC3, BC4 | `api`, внутренние | не кешируется; наружу маршрутизируются только `/readyz` и `/health/data`, а `/healthz`, `/metrics` и admin — нет (S5-52) | 1a |

## 7. Потоки данных

### 7.1. Диаграмма потоков

Диаграмма охватывает обновление данных (BGP и каталоги → RIB-вид, граф, PMTiles), выдачу (API и CDN → клиент), измерения и отзыв источника. Наблюдаемость — в разделе 7.7. Детальные алгоритмы маршрутов и сравнения — в диаграммах network-routing-flow и route-comparison-flow документа [08-network-routing-engine.md](08-network-routing-engine.md).

```mermaid
flowchart LR
  subgraph Src["Внешние источники"]
    RIS["RIS, RouteViews<br/>MRT: bview 8 ч, RIB 2 ч"]
    CATS["Каталоги: GeoNames, Natural Earth,<br/>DB-IP Lite, RIR stats, RDAP, iptoasn,<br/>VRP: суточный архив RIPE NCC,<br/>IX-F allowlist, TeleGeography по G0-6"]
    PDBX["PeeringDB<br/>до grant только qa_pdb"]
    GPX["Globalping API"]
  end

  subgraph Ingest["Обновление данных: worker-ingest через egress-proxy"]
    FETCH["1. Загрузка: ingest_run,<br/>advisory lock, checksum"]
    POL["2. Эффективная политика D-29:<br/>none - стоп, qa_only - только QA-схема"]
    PARSE["3. bgpkit-parser и санитизация:<br/>AS_SET, prepending, спецASN,<br/>route server IXP из IX-F"]
    PUB["4. COPY, индексы, ANALYZE, валидация,<br/>смена UNLOGGED-указателя,<br/>выпуск data_release, NOTIFY"]
    TOPO["5. Топологический набор раз в сутки:<br/>as_adjacency, интервалы истории"]
    TILES["6. Tippecanoe: PMTiles по классам,<br/>сборщик проверяет политику"]
  end

  subgraph Store["Хранилища"]
    MRTC[("MRT-кеш в Object Storage<br/>до 72 ч")]
    RIB[("RIB-вид rib_view_vN, UNLOGGED<br/>набор путей 60 + 40 сессий")]
    CATDB[("PostGIS: каталог, prefix_origin,<br/>as_adjacency, rpki_vrp, data_release,<br/>реестр лицензий, lineage")]
    QA[("qa_caida, qa_pdb<br/>без доступа ролей prod")]
    R2S[("R2: PMTiles по классам")]
    MDB[("measurement, measurement_hop,<br/>hop_geo, measurement_event, ledger")]
  end

  subgraph Serve["Выдача"]
    APIR["api: /v1/routes, карточки, поиск<br/>выпуск data_release фиксируется на запрос,<br/>граф AS в памяти процесса"]
    MAN["R2: канонический манифест current.json<br/>max-age 60, SWR 60, stale-if-error 4 ч;<br/>/v1/map/layers в api — та же запись"]
    CDN["Cloudflare: CDN и Worker<br/>тайлы, current.json, публичные GET,<br/>без s-maxage"]
  end

  CL["Клиент: SPA"]

  subgraph Meas["Измерение"]
    INTAKE["api: POST /v1/measurements<br/>TargetPolicy: ворота 0-10, квота, согласие,<br/>одна транзакция: measurement, резерв, defer"]
    RUN["worker-measure: создание и опрос<br/>цепочка schedule_in, повтор ворот 1-5"]
    NORM["Нормализация: IP→AS по IX-F, prefix_origin, iptoasn,<br/>hop_geo rtt_bound, source_set"]
    EVT["measurement_event, NOTIFY,<br/>settle или refund"]
  end

  subgraph Rev["Отзыв источника"]
    TRIG["Отзыв или истечение license_grant,<br/>license watch"]
    LIN["Пересчёт политики, рост policy_epoch,<br/>поиск по artifact_lineage и source_set"]
    ACT["current.json без файла, purge его URL,<br/>удаление из R2, purge тайлов,<br/>новые ETag, скрытие полей API,<br/>пометка route_snapshot, audit"]
  end

  RIS --> FETCH
  CATS --> FETCH
  PDBX -.->|"при положительном заключении юриста"| QA
  FETCH --> MRTC
  FETCH --> POL
  MRTC --> PARSE
  POL --> PARSE
  POL -->|"справочники"| CATDB
  PARSE --> PUB
  PUB --> RIB
  PARSE --> TOPO
  TOPO --> CATDB
  CATDB --> TILES
  TILES --> R2S
  TILES -->|"новая версия классов"| MAN
  R2S --> CDN
  RIB -->|"LPM и пути к pfx B"| APIR
  CATDB -->|"as_adjacency в граф<br/>при смене graph_version"| APIR
  PUB -.->|"NOTIFY: новый выпуск"| APIR
  APIR --> CDN
  MAN --> CDN
  CDN --> CL
  CL -->|"запрос измерения"| INTAKE
  CATDB -.->|"prefix_origin: цель в RIB"| INTAKE
  INTAKE -->|"задача в очереди"| RUN
  RUN -->|"через egress-proxy"| GPX
  GPX -->|"результаты MTR"| NORM
  CATDB -->|"prefix_origin выпуска на момент завершения"| NORM
  NORM --> MDB
  NORM --> EVT
  EVT -->|"SSE или polling через api"| CL
  TRIG --> LIN
  LIN --> ACT
  ACT -.-> R2S
  ACT -.-> MAN
  ACT -.-> APIR
```

Исходник: [diagrams/data-flow.mmd](diagrams/data-flow.mmd).

### 7.2. Чтение карты

1. SPA загружается со статики Pages. Критический JS (оболочка и поиск, без карты) ≤ 180 КБ gz.
2. SPA читает канонический манифест `current.json` из R2 через CDN (`Cache-Control: public, max-age=60, stale-while-revalidate=60, stale-if-error=14400`) и подключает PMTiles-источники только для классов с `available`. `GET /v1/map/layers` SPA не вызывает, логики переключения на origin нет (S5-32):
   - basemap — через Worker с Cache API, отдельный домен тайлов;
   - оверлеи < 512 МБ — из R2 за CDN напрямую.
3. Тайлы иммутабельны, origin в чтении карты не участвует: при его недоступности карта работает. Бюджет: p95 с edge ≤ 100 мс, холодный ≤ 300 мс, hit ≥ 90% — единственный порог (G0-4, A22, условие №17); 95% в P2 — ожидание. Источник hit для basemap — счётчики Worker в Workers Analytics Engine (сэмплирование ≤ 1% `[E]`, цена `[U]`, 11.2 №39), для R2-оверлеев — `cf-cache-status`: Cache API не виден в Cache Analytics, не реплицируется и несовместим с tiered cache `[V]` (S6-25).
4. Атрибуция строится по видимым слоям из манифеста.

Отказ: план Б тайлов (региональные файлы < 512 МБ или Bunny) — по G0-4 и условию №17; стоимость Worker > $30/мес — сигнал плана Б (S5-69). В SP-04 кеш через Cache API сравнивается с вариантом без него (условие №42). Поведение при недоступном origin — раздел 12.2.

### 7.3. Логический маршрут

`GET /v1/routes?a=&b=&kinds=` → `api`. Бюджет p95 ≤ 500 мс; БД-часть RIB-вида ≤ 50 мс; операция графа ≤ 100 мс. Внешних вызовов нет, кроме резолва hostname в конечной точке (FR-7, инвариант 6 раздела 2.3).

| Шаг | Что происходит | Модуль |
|---|---|---|
| 1 | Слой лимитов: правила Cloudflare → in-process префильтр → GCRA в PG (p95 ≤ 5 мс); вес стоимости `routes` выше, чем у карточек | BC11 |
| 2 | Закрепление выпуска данных на время запроса: `release_id` выпуска `data_release`, UNLOGGED-указатель `current_rib_version` и ссылка на граф текущей `graph_version` из памяти процесса (S5-33) | BC1, BC3 |
| 3 | Разрешение конечных точек `{requested, effective, resolution_method, substitution}`; LPM по `rib_prefix_v{N}`. Город или объект карты как точка B автоматически не разрешается → `ENDPOINT_NEEDS_NETWORK_CHOICE` | BC6, BC3 |
| 4 | Выбор уровня S0–S4; для S2 и подбора upstream-кандидатов — граф | BC6, BC3 |
| 5 | Чтение строк `rib_view_v{N}` для pfx(B) по нужным peer'ам; join с `as_path_v{N}`; пометка prepending и AS_SET | BC3 |
| 6 | Сборка `logical_observed`: provenance, confidence (порядковая шкала по таблице правил, без `score`, S6-41), representativeness, `final_level` | BC6 |
| 7 | Сериализация с проверкой `source_set` (fail-closed); `meta.dataset_version` = `release_id`, `meta.policy_epoch`, атрибуция | BC1, слой приложения |
| 8 | Ответ — `RouteSet` с детерминированным обратимым `route_id` (`r1.…`, S5-47); ETag = хеш(`release_id`, `policy_epoch`, нормализованный запрос); CDN-TTL — только в `Cloudflare-CDN-Cache-Control`, `s-maxage` не используется (S5-30). Ответ одинаков для всех: `measured` — `ready` только для курируемых целей, иначе `unavailable(MEASUREMENT_NOT_REQUESTED)` + `links.measure` (S5-48) | — |

Пока текущей версии RIB-вида нет (UNLOGGED-указатель очищен вместе с таблицами после краха или restore), маршруты отвечают `DATA_REBUILDING`, остальные функции работают, включая TargetPolicy и IP→AS по `prefix_origin` (D-26, FR-13, S5-62). Элементы `RouteSet` с измерением имеют статус `pending(measurement_id)` до его завершения.

### 7.4. Измерение

`POST /v1/measurements` (IP-литерал, пресет, согласие, `Idempotency-Key`) → `api`. Бюджет приёма p95 ≤ 300 мс, без DoH и PTR (S6-20). **SLO сквозной** (S6-27): p95 от 202 до терминального статуса ≤ 2 мин при плановой нагрузке — очередь ≤ 60 с по `measurement_queue_wait_seconds`, тест провайдера ≤ 40 с, обработка ≤ 20 с. Выполнение SLO оценивается по первым 30 дням публичного периода; до запуска критерий выхода 1b — модель очереди SP-02 + admission + kill-switch (S6-39).

1. **Приём (`api`).** Ворота TargetPolicy в режиме enforce, от дешёвых к дорогим; любой отказ пишется в audit (ADF §5.5; S6-20, S6-21, S6-16):
   0. допуск: сессия (BC10), CSRF, Turnstile, `Idempotency-Key`, kill-switch выключен;
   1. канонизация (только IP-литерал);
   2. deny-list IANA, allowlist v6 `2000::/3`;
   3. «цель в RIB» — по logged `prefix_origin` (BC3); `prefix_origin` старше 24 ч → 503 `DATA_REBUILDING` (S5-62);
   4. opt-out;
   5. «похожий на абонентский» — только для непроверенных пользователей: origin AS — stub по `as_adjacency` **и** префикс вне инфраструктурных диапазонов (LAN IXP из IX-F, курируемые цели, E3 — если SP-01 разрешит) → 403 `POLICY_DENIED`. PTR не используется: DNS в синхронном приёме нет (S5-19); проверка — два индексных запроса;
   6. квоты пользователя и антисибил → 429 `QUOTA_EXHAUSTED`; попадание в кеш считается в уникальных целях (S5-57);
   7. sweep-детектор → 403 `POLICY_DENIED`: shadow продолжается после запуска; до запуска — синтетические сценарии; enforce — Phase 1.5 (S6-39);
   8. кеш: свежий результат → 200 без вызова провайдера, лимит цели не расходуется;
   9. лимиты на цель — считают только обращения к провайдеру: ≤ 6/ч на IP, ≤ 30/ч на /24, на ASN — ≤ 30% часовой ёмкости ≈ 35/ч `[E]` (S6-16) → 429 `TARGET_RATE_LIMITED` + `Retry-After`;
   10. бюджет провайдера и admission control → 503 `PROVIDER_BUDGET_EXHAUSTED` + `Retry-After` (п. 3).

   `worker-measure` перед вызовом провайдера повторяет ворота 1–5 и kill-switch. Детали — [11-security.md](11-security.md).
2. **Одна транзакция:** запись `measurement`, резерв квоты и ledger, `idempotency_key`, событие audit со ссылкой на согласие, defer задачи `measure.submit` (раздел 6.2, FR-8) → `202 Accepted` + `Location`.
3. **Admission control** (S6-27). Платформа держит ≤ 70% лимита провайдера: сглаживающий GCRA 350 тестов/ч, пачка ≤ 30 `[E]`; доля пользователя ≤ ~5% часового лимита. Оценка ожидания > 60 с → 503 `PROVIDER_BUDGET_EXHAUSTED` + `Retry-After`, иначе приём с позицией в очереди. TTL задачи в очереди — 90 с. 429 провайдера → немедленное снижение.
4. **`worker-measure`** через egress-proxy создаёт MTR у Globalping (3 probes) и опрашивает результат цепочкой задач `schedule_in`.
5. **Нормализация** по выпуску данных на момент завершения. IP→AS для hop'а: LAN IXP из IX-F allowlist (`ixf`) → `prefix_origin` выпуска (`rib`; logged, работает при `DATA_REBUILDING`, S5-62) → iptoasn (`iptoasn`); флаг `UNCONFIRMED_HOP_AS` по правилу R3-6. Геопроекция по профилю MVP (BC5): `hop_geo` с `radius_basis = rtt_bound` только от probe-якоря, для любого hop'а, включая hop из LAN IXP (подпись IXP; в городе IXP — никогда, S6-29). PTR — `hops[].resolvedHostname` из результата Globalping (S5-19). У каждого значения — `source_set`. Пишется `calibration_pair` типа `path`.
6. **События:** каждый переход статуса (`queued → running → partial → finished | failed | expired | rejected`) пишется в `measurement_event` + `NOTIFY` → SSE на desktop (heartbeat 15–20 с, поток ≤ 5 мин, ≤ 3 потока на пользователя) или polling на mobile.
7. **Ledger:** settle или refund, идемпотентно по `Idempotency-Key` и `measurement_id`.

Кеш результата — по точному IP + пресету + селектору probes, TTL 15–60 мин; для целей из opt-out не отдаётся. Kill-switch на провайдера выключает `measured`, логические маршруты продолжают работать.

### 7.5. Обновление данных

**Общий конвейер загрузки** (D-04, D-12, D-26; порядок шагов — уточнение Stage 5):

| Шаг | Действие | Правило |
|---|---|---|
| 1. План | Периодическая задача → `ingest.run(source, partition_key)` | Идемпотентно; `ingest_run` + `pg_advisory_lock` |
| 2. Загрузка | Через egress-proxy; MRT — по индексу BGPKIT Broker; сырьё — в MRT-кеш | MRT-кеш ≤ 72 ч; checksum |
| 3. Ворота политики | Эффективная политика источника | `internal_use_allowed` (по режиму; в DDL 06 — колонки `internal_use_community` и `internal_use_commercial`) = `none` → загрузка не идёт; `qa_only` → только в QA-схему |
| 4. Разбор и санитизация | bgpkit-parser с фильтрами на стороне Rust; AS_SET, prepending, специальные ASN по реестру IANA, ASN route server'ов из IX-F allowlist, порог видимости | До записи в БД |
| 5. Загрузка | `COPY` в таблицы новой версии | RIB-вид — UNLOGGED, без WAL |
| 6. Индексы и валидация | Индексы и `ANALYZE` — шаг публикации (S5-69); затем объём относительно предыдущей версии, число peer'ов, checksum, ссылочная целостность, 0 ASN ≥ 2³¹ после санитизации (S5-08) | Провал → версия не публикуется, алерт; работает предыдущая |
| 7. Публикация | В одной транзакции: смена UNLOGGED-указателя `current_rib_version`, статус `published` в реестре `rib_version`, запись выпуска `data_release` (S5-33, S5-62); затем `NOTIFY`; запись `dataset_version` источников и lineage | Предыдущая версия RIB-вида живёт ≥ 10 мин, затем `DROP` (статус `dropped`) |
| 8. Производные | Интервалы `valid` (таблицы BC3, дифф снимков); граф в `api` — только при смене `graph_version`; PMTiles изменившихся классов → `manifest/<version>.json` и перезапись `current.json` (S5-32); поисковые индексы | Версии манифеста и API публикуются связанно (D-07) |

**Частоты** (дайджест §5.5): RIS `bview` — 8 ч, RouteViews RIB — 2 ч `[V]`. Набор путей (60 IPv4 + 40 IPv6 full-feed сессий) даёт RIB-вид не реже раза в 8 ч. Топологический набор (все peer'ы) даёт `as_adjacency` раз в сутки. Справочники: GeoNames — ежедневно, DB-IP Lite — ежемесячно, iptoasn — ежечасно, RIR stats — ежедневно, CAIDA — ежемесячно (только QA). VRP — раз в сутки: снимок всех 5 TAL из архива RIPE NCC через egress-proxy, проверка `.sha256` `[V]`, запись в `routing.rpki_vrp`; ROV показывается «по снимку VRP на дату D» (S5-31). Версии справочников (IX-F, DB-IP, iptoasn, `org_group`, VRP) закрепляются в ближайшем выпуске `data_release` и отдельного выпуска не создают (S5-33). Частоты остальных источников — в [03-data-sources.md](03-data-sources.md).

**Указатель RIB-вида и сверка** (S5-62; UNLOGGED-указатель ратифицирован, S6-12). `current_rib_version` — UNLOGGED-singleton рядом с таблицами RIB-вида: после краха или restore он очищается вместе с ними, и API без дополнительных проверок отвечает `DATA_REBUILDING`. Реестр `rib_version` (logged) хранит историю и статусы `building` / `published` / `lost` / `dropped`. При старте `worker-ingest` и раз в 10 мин он сверяется: версия `published` без данных → `lost` + задача пересборки из MRT-кеша; незавершённая сборка (`building`) удаляется (S5-62, S5-70).

**Граф.** Процессы `api` получают `NOTIFY` о новом выпуске; граф перестраивается **только при смене `graph_version`** (суточный топологический набор), а не при каждой смене RIB-вида (S5-33). Процесс в фоне строит граф AS из `as_adjacency` (rustworkx или компактный CSR, S5-69) и атомарно подменяет ссылку. Запросы, начатые раньше, дорабатывают на старом графе. Если загрузка не удалась, процесс остаётся на прежнем графе и повторяет попытку по таймеру 30 с (уточнение Stage 5).

**Бюджет G0-10** (единый текст ADF §7.1, S6-09, S6-26): RIB-вид ≤ 10 ГБ на версию (предупреждение — 9 ГБ); «сборка» — от начала скачивания до смены указателя, порог 30 мин, цель 25 мин (скачивание ≤ 5, разбор и `COPY` конвейером ≤ 13, индексы ≤ 5, `ANALYZE` + валидация + указатель ≤ 2); p95 БД-части ≤ 50 мс в окне сборки; p95 `GET /v1/routes` ≤ 500 мс при S-burst + ingest (200 RPS на origin). Стенд — prod-хосты AX42, 60 + 40 сессий. При превышении — ступени отступления D-26 (условие №6): сократить набор до 40–60 сессий → (peer, origin AS) + исключения → горячий индекс в памяти. Нативный ingest-сервис — только после них (условие №30, раздел 11.2).

### 7.6. Отзыв источника

1. **Триггер:** истёк или отозван `license_grant`, license watch обнаружил изменение условий, решение юриста.
2. **Пересчёт** эффективной политики (BC1), рост `policy_epoch` и `NOTIFY ns_policy` (S5-50): сериализаторы `api` сразу начинают скрывать значения с этим источником в `source_set` (fail-closed, `SOURCE_NOT_DISPLAYABLE`, audit); меняются ETag и ключ слоя кеша L1, поэтому запрос с `If-None-Match` получает 200 без отозванного значения.
3. **Поиск затронутого:** `artifact_lineage` — PMTiles, MV, snapshot'ы; lineage значений — измерения и `hop_geo`.
4. **Тайлы (≤ 4 ч):** перезапись `current.json` без файла и purge его URL (S5-32) → пересборка класса без источника → удаление старого файла из R2 → purge тайлов по URL → проверка. Purge по URL используется **только** для снятия лицензионного контента (D-05). API-ответы purge не требуют: их `stale-if-error` ≤ 4 ч — не дольше SLA снятия тайлов (S5-30).
5. **Snapshot'ы:** иммутабельно содержимое, политика применяется при каждом чтении; purge snapshot'ов по `artifact_lineage` (S5-51). Бэкапы хранятся 14 дней `[E]`; после restore runbook повторяет удаление отозванных источников (S5-65).
6. **Источник целиком** отключается ≤ 1 рабочего дня. Всё фиксируется в audit.

Тест отзыва в CI (включая путь доставки) и учения через edge — раздел 10, FF-07 (IR15-3).

### 7.7. Наблюдаемость

- **Сигналы:** OTel SDK во всех ролях → `alloy` (маскирование IP: IPv4 до /24, IPv6 до /48 или HMAC) → Grafana Cloud Free; ошибки → Sentry без PII; heartbeat'ы периодических задач → Healthchecks (сгруппированы в ≤ 20 проверок, S5-70); весь исходящий трафик наблюдаемости — через egress-proxy (S5-31); внешний uptime-пробник из другой сети → `/readyz` и `/health/data`.
- **Ключевые метрики (D-16):** `data_age_seconds` по источнику и SLO свежести; глубина очередей и возраст самой старой задачи; по провайдеру — лимиты, состояние breaker, кредиты, ledger, `measurement_queue_wait_seconds` (S6-27); hit тайлов — счётчики Worker в Workers Analytics Engine, R2-оверлеи — `cf-cache-status` (S6-25); p95 API в окно ingest; p95 проверки лимита; RUM агрегатами (LCP, INP, CLS, FPS, потеря WebGL-контекста).
- **Кардинальность:** в лейблах нет `user_id`, IP, `asn` и `prefix`; лимит серий — в алерте; трейсы сэмплируются.
- `/readyz` проверяет доступность БД, а не RIB-вид (FR-13). `/health/data` показывает свежесть и наличие текущей версии.

Дашборды, алерты и on-call — в [10-infrastructure-devops.md](10-infrastructure-devops.md).

## 8. Сквозные механизмы

### 8.1. Кеширование (D-05, C-06 = A′)

| Слой кеша | Что | Правила |
|---|---|---|
| L0 — CDN/HTTP | Тайлы, статика, публичные GET, манифест `current.json`, snapshot'ы | Схема заголовков ревизии 4 (S5-30; ADF §4.1 п. 9). Тайлы иммутабельны. CDN-TTL задаётся **только** в `Cloudflare-CDN-Cache-Control`: публичные GET — `max-age=60–300, stale-while-revalidate=60, stale-if-error=14400`; браузеру — `Cache-Control: public, max-age=0` + сильный ETag = хеш(`release_id`, `policy_epoch`, нормализованный запрос). **`s-maxage` не используется нигде:** на Cloudflare он отключает `stale-while-revalidate` и `stale-if-error` `[V]`; Always Online выключен по той же причине `[V]`; для публичных `/v1/*` GET — Cache Rules «eligible for cache». Устаревание публичного ответа ≤ max-age + 60 с. Манифест `current.json` — `public, max-age=60, stale-while-revalidate=60, stale-if-error=14400` (S5-32). Карточки уровней B/C — `private, max-age=60` + ETag, без CDN (S5-49). Snapshot — `Cache-Control: public, max-age=300` + `Cloudflare-CDN-Cache-Control: max-age=3600, stale-if-error=14400` (S5-51). Персональные и измерительные ответы — `private, no-store`. Контрактный тест: ни один ответ не содержит `s-maxage` (раздел 10, FF-04) |
| L1 — in-process | Справочники, эффективная политика, запись манифеста, микрокеш ответов | LRU/TTL 1–60 с; ключ слоя содержит `policy_epoch` (S5-50); сброс по `NOTIFY` |
| L2 — PG | `rate_limit_gcra` (UNLOGGED, атомарный UPSERT), `external_response_cache` с single-flight через `pg_advisory_xact_lock` и stale-if-error | За портами `Cache` и `RateLimiter` |

Инвалидация — сменой `release_id` и `policy_epoch` (новый ETag, новый ключ слоя L1), а не purge. Purge — только для снятия лицензионного контента: тайлы, `current.json`, snapshot'ы по `artifact_lineage` (раздел 7.6). `stale-if-error` ≤ 4 ч не дольше SLA снятия тайлов, поэтому при простое origin отзыв не требует purge API-ответов (S5-30). Маршруты кешируются по детерминированному `route_id`. Valkey 9.2.x включается только по триггерам (раздел 11.2); сессии и логины при этом остаются в PG.

### 8.2. Лицензионный механизм как сквозной

Эффективная политика проверяется в пяти точках: ETL (ворота загрузки), сборщик PMTiles, сериализаторы API, экспорт (Phase 1.5) и рендер snapshot'ов (D-29). Вычисление и сериализация разнесены. Поэтому значение не публикуется, даже если каскад по ошибке использовал непубличный источник: его поймает `source_set` при сериализации, а в CI — тест невмешательства. Состав полей `license_profile` и `license_grant` — в [06-database-design.md](06-database-design.md), перечень источников — в [03-data-sources.md](03-data-sources.md).

### 8.3. Исходящий трафик по ролям

Правило egress ревизии 4 (S5-31; закрывает замечание №1) — раздел 2.3 п. 4: прямого выхода нет ни у одного контейнера (nftables), HTTP(S) — только через egress-proxy **Squid** с allowlist доменов на роль (ACL по исходной docker-сети), не-HTTP исключения перечислены поимённо и закреплены адресами, хост (apt, GHCR) — вне контейнеров. Новое исключение — только через ADR; egress-test в CI. Конкретные домены и конфигурация Squid — в [10-infrastructure-devops.md](10-infrastructure-devops.md) и [11-security.md](11-security.md).

| Роль | Разрешённые направления | Основание |
|---|---|---|
| `api` | Провайдеры входа: Google — token endpoint OIDC; GitHub — обмен кода OAuth 2.0, `GET /user` и `GET /user/emails` (S6-05); Turnstile siteverify; один DoH-резолвер (FR-7); Sentry | D-17, FR-7, D-16 |
| `worker-ingest` | Источники: RIS, RouteViews, BGPKIT Broker; каталоги (GeoNames, Natural Earth, DB-IP Lite, RIR stats, RDAP, iptoasn, IX-F allowlist, TeleGeography по лицензии, Nominatim ≤ 1 запрос/с); VRP — `ftp.ripe.net` (суточный снимок, проверка `.sha256`); PeeringDB — только для `qa_pdb` при выполненном условии. Платформенные: R2 и Hetzner Object Storage по S3 API (PMTiles, версии манифеста и `current.json`, MRT-кеш); Cloudflare API (purge); второй провайдер (WORM-выгрузка audit); Healthchecks, Sentry | D-12, D-13, D-23, D-29; S5-31 |
| `worker-measure` | Globalping API; Healthchecks, Sentry; RIPE Atlas — Phase 2 | D-11 |
| `alloy` (оба хоста) | Grafana Cloud | D-16; S5-31 |
| Не-HTTP исключения | `cloudflared` — tcp/udp 7844 к диапазонам Cloudflare; `postgres`/pgBackRest — 443 к двум S3-endpoint'ам (repo1, repo2); если pgBackRest поддерживает HTTP-proxy — тоже через egress-proxy (11.2 №36) | D-15; S5-31 |
| Хост (вне контейнеров) | apt, GHCR | S5-31 |

Роли `rpki-rp` нет; в ветке условия №36 Routinator тоже ходит только через egress-proxy (раздел 5.1).

### 8.4. Шлюз внешних интеграций

Все клиенты внешних API — собственные тонкие клиенты на httpx (D-03) в `integrations` (провайдеры измерений) и `ingest` (источники данных). Общие правила (`stage2/backend.md` §3.10; D-04, D-11, D-16):
- **Bulkhead:** у каждого провайдера своя очередь и свой лимит параллелизма; сбой одного не занимает воркеры другого.
- **Темп:** сглаживающий GCRA (350 тестов/ч, пачка ≤ 30 `[E]`) с синхронизацией по `GET /v1/limits` `[V]` (S6-27); 429 → немедленное снижение и учёт `Retry-After`.
- **Повторы:** только для идемпотентных вызовов и ответов 429, 5xx и таймаутов; экспоненциальный backoff с jitter, потолок попыток и общий дедлайн.
- **Circuit breaker** на провайдера; его состояние — метрика (D-16). При открытом breaker новые измерения получают `PROVIDER_UNAVAILABLE`.
- **Кеш ответов** источников — `external_response_cache` с single-flight и stale-if-error (слой кеша L2).
- **Деньги:** двухфазный ledger `reserve → settle/refund`, суточный и часовой бюджет кредитов с алертами, kill-switch на провайдера, отдельные аккаунты prod и staging (D-11).
- **Новый провайдер или источник** = новый адаптер за существующим портом и маппинг в каноническую модель; ядро (BC6) не меняется.

### 8.5. Версии данных и согласованность

- **Выпуск данных** закрепляется в начале запроса; все чтения запроса идут в нём (D-07). `meta.dataset_version` = `release_id` выпуска `data_release(release_id, rib_version, graph_version, source_versions jsonb, published_at)` (S5-33); в `meta` также `policy_epoch` и `data_as_of` по источникам. Выпуск создаётся при публикации RIB-вида или графа; версии справочников (IX-F, DB-IP, iptoasn, `org_group`, VRP) закрепляются в ближайшем выпуске и отдельного выпуска не создают. `dataset_version` в BC1 остаётся версией одного источника.
- **`route_id`** обратим, хранилища спецификаций нет (S5-47; ADF §4.2, D-18 R4): логический элемент — `r1.<base64url(канонический spec + ключ элемента)>.<release_id>`, измеренный — `m.<measurement_id>.<result_index>`. Если выпуск удалён — пересчёт на текущем и `meta.superseded_route_id`. `policy_epoch` в `route_id` не входит.
- **ETag** публичных GET = хеш(`release_id`, `policy_epoch`, нормализованный запрос) (S5-50). `policy_epoch` — целое в BC1 (`license_policy_state`, logged), растёт при каждом пересчёте эффективной политики; входит в ETag, `meta.policy_epoch` и ключ слоя кеша L1; смена рассылается через `NOTIFY`.
- Указатель выпуска обновляется по `NOTIFY` или таймеру 30 с; граф перезагружается только при смене `graph_version`. Версии манифеста PMTiles и API публикуются связанно.
- `route_snapshot` самодостаточен: хранит `RouteResult`, упрощённую геометрию, `provenance[]` и `license_profile` на момент создания, закреплённый `release_id`. Иммутабельно содержимое; политика применяется при каждом чтении (S5-51). От версий RIB-вида он не зависит.

## 9. Frontend: общая архитектура

Детали — в [09-frontend-map-architecture.md](09-frontend-map-architecture.md). Здесь — только архитектурный каркас (D-09, D-24, D-30).

| Часть | Ответственность | Ключевое решение |
|---|---|---|
| Оболочка | Роутинг, поиск, панели, страницы источников и snapshot'ов | SPA на React 19 + TypeScript strict + Vite 8; SSR нет. Критический JS ≤ 180 КБ gz |
| Карта | Подложка и слои инфраструктуры | MapLibre GL JS 6.22.x, нативные слои, только Mercator; ленивый чанк. JS до первого кадра карты ≤ 800 КБ gz (desktop) / ≤ 700 КБ gz (mobile), критические 180 КБ входят в них (S5-67). Слои подключаются по каноническому манифесту `current.json` из R2 (S5-32); `LayerAdapter` отделяет логику слоёв от движка |
| Движок визуализации маршрутов | Отрисовка до 8 маршрутов (desktop) / 5 (mobile), по умолчанию 3 | Один GeoJSON-source + фиксированный набор слоёв, `updateData`, `feature-state`. Три визуальные семьи + модификатор `inferred`. Densify great-circle ≈ 1° и разрез по антимеридиану — в Web Worker |
| Сравнение | Метрики, общие участки, выравнивание | Считает сервер (`compare`), клиент не пересчитывает уровни. Табличная альтернатива карте |
| Поиск, фильтры, панели | Омнипоиск; фильтры по `kind`, уровню confidence, слоям; карточки, provenance, confidence в две строки, атрибуция | Данные — только через `/v1` |
| Состояние | URL — источник состояния (`a`, `b`, `kinds`, `at`, `vantage` + выбор; `/m/{id}`) | TanStack Router + TanStack Query (серверное состояние) + Zustand vanilla (UI и карта) |
| Контракт с API | Типы и enum `kind` | Генерация из OpenAPI 3.1 |
| Измерения | Прогресс | SSE на desktop, polling на mobile |
| Деградация | Слабые устройства, сбои WebGL, недоступный origin | Уровни full / reduced / table-only; table-only и fallback без WebGL2 обязательны; авторежим экономии — по замерам SP-04 на устройствах G0-4, пороги — в [09](09-frontend-map-architecture.md) (S6-43, S5-69). При недоступном origin карта работает, SPA показывает баннер «сервис данных недоступен» (S5-30) |
| i18n и доступность | EN; строки извлекаются Lingui с первого дня; перевод RU — после заморозки 1a и только если G0-1b включает RU-интерфейс (S6-43) | Lingui; WCAG 2.2 AA для панелей |

## 10. Fitness functions

Вводятся в CI поэтапно (S6-43; D-25, ADF §2.6, §7.2): FF-01…FF-05, FF-10, FF-14, FF-16 — Phase 0; FF-06, FF-07, FF-11…FF-13 — к контрольной точке «середина 1a» (тесты лицензий, невмешательства и отзыва зелёные до выхода 1a); FF-08 — 1b; FF-09 — с калиброванным профилем Phase 1.5. FF-15 в перечне S6-43 не назван — срок ввода открыт (раздел 14 №15). «Когда» — триггер прогона; «Выход» — критерий выхода фазы.

| ID | Что проверяет | Механизм | Когда | Выход | Основание |
|---|---|---|---|---|---|
| FF-01 | Границы модулей: импорт только публичных интерфейсов, допустимые зависимости раздела 4.3, отсутствие циклов | import-linter: контракты `forbidden`, `independence`, `layers` `[V]` (https://github.com/import-linter/import-linter/blob/main/docs/contract_types/forbidden.md) — инструмент: уточнение Stage 5 | PR | — | D-01 |
| FF-02 | HTTP-клиенты импортируются только в `ingest`, `integrations` и платформенных адаптерах раздела 8.3. Egress: прямой выход контейнеров отбрасывается, домен вне allowlist роли отклоняется Squid | import-linter с внешними пакетами (`forbidden` на `httpx`); egress-test в CI (S5-31) | PR | — | D-01; уточнение Stage 5; S5-31 |
| FF-03 | Права ролей БД: prod-роли не имеют доступа к `qa_caida` и `qa_pdb`; у каждой runtime-роли — только объявленные права; множество ролей совпадает с нормативным перечнем 06 §16.2 | Снимок `has_schema_privilege` / `has_table_privilege` после миграций сравнивается с эталоном | PR | 1a | ADF §2.2, §2.6; FR-15(а) |
| FF-04 | Контракт маршрута: в каждом ответе есть `kind`, `provenance`, `confidence`, `representativeness`, `dataset_version`; нет смешанного `kind` в сегменте. Контракт заголовков кеша: ни один ответ не содержит `s-maxage`; CDN-TTL — только в `Cloudflare-CDN-Cache-Control`; `stale-if-error` ≤ 14400 с | Контрактные тесты по OpenAPI и эталонному набору запросов | PR | 1a: 100% маршрутов | ADF §2.6, D-10; S5-30, IR15-3 |
| FF-05 | Реестр лицензий на уровне значений: класс вывода входит в разрешённые классы каждого предка; источник `none` / `internal` не является предком публичного значения | Тест по `source_set` всех публичных выходов | PR | 1a | D-29, FR-1 |
| FF-06 | Невмешательство: публичные выходы с непубличными источниками в фикстуре и без них совпадают побайтно после нормализации `snap_id`, `measurement_id` и временных меток. Для `/v1/sources` и страницы атрибуции — отдельное правило. Фикстуры PeeringDB синтетические | Двойной прогон эталонного набора | PR / nightly | 1a | FR-1, R2-3, R2-6 |
| FF-07 | Отзыв: артефакты пересобраны без источника, `current.json` обновлён. Путь доставки (IR15-3): растёт `policy_epoch`, меняется ETag, запрос с `If-None-Match` получает 200 без отозванного значения, сменился ключ слоя кеша L1 | Имитация отзыва в CI; учения через edge на staging — перед выходом 1a и раз в квартал: отозванное значение не отдаётся через CDN дольше SLA (тайлы ≤ 4 ч, источник ≤ 1 рабочего дня) | nightly; учения — по графику | 1a | DATA-3, D-29; IR15-3 |
| FF-08 | Профиль геопроекции MVP — правильность, а не только верхняя граница (S6-31): (1) `position_basis = cloud_region`, `radius_basis = rtt_bound`; (2) центр = `cloud_region_metro[tag]`; (3) `radius_km` = 100 × RTT_min + `u_anchor_km` (± 1 км), RTT_min — из того же MTR; (4) `radius_km` ≤ 300, иначе диска нет и `GEO_RADIUS_TOO_LARGE`; (5) нет позиций по rDNS, DB-IP и заявленной позиции; hop LAN IXP не ставится в город IXP; (6) золотой набор записанных MTR (якорь, не-якорь, IXP-hop, граница RTT_min = 2 мс). CHECK на `hop_geo` для профиля MVP | Контрактный тест на записанных результатах MTR; CHECK в DDL [06](06-database-design.md) | PR | 1b | R3-1, R3-2; S6-29, S6-31 |
| FF-09 | Регрессия правильности геолокации на hold-out: радиус ≥ 90%, грубые ошибки ≥ 95% | Тест по замороженному эталону | PR | G1.5-geo | Phase 1.5 |
| FF-10 | Бюджеты JS: критический ≤ 180 КБ gz; до первого кадра карты ≤ 800 / 700 КБ gz | size-limit | PR | 1a | D-24 |
| FF-11 | LCP оболочки ≤ 2,5 с и бюджеты ресурсов в лабораторном прогоне; INP ≤ 200 мс и LCP p75 — по RUM агрегатами | Lighthouse CI; RUM (D-16) | PR / nightly; RUM — в проде | 1a | D-24 |
| FF-12 | p95 на эталонном наборе: карточка ≤ 200 мс, маршрут ≤ 500 мс, приём измерения ≤ 300 мс, поиск ≤ 100 мс | Регрессионный нагрузочный прогон | nightly / релиз | 1a, 1b | D-24 |
| FF-13 | Антимеридиан: Фиджи–Самоа, Токио–Лос-Анджелес, Окленд–Гонолулу, полярная пара; визуальная регрессия Mercator | Тестовый набор + снимки | PR | 1a | D-30 |
| FF-14 | Миграции expand/contract с `lock_timeout` и advisory lock; smoke-тест на восстановленной копии | one-off контейнер в CI | релиз | — | D-25 |
| FF-15 | Контракты портов `Cache`, `RateLimiter`, `MeasurementProvider` (Globalping и интерфейс Atlas) | Общий набор тестов на каждую реализацию | PR | — | D-05, D-11 |
| FF-16 | Цепочка поставок: секреты, уязвимости, SBOM, e2e-смоук Renovate (MapLibre 6.x) | gitleaks, OSV/Trivy, SBOM | PR | — | D-25 |

Тестовый набор TargetPolicy (100% отказ для special-purpose адресов IANA) ведёт [11-security.md](11-security.md).

## 11. Эволюция

### 11.1. По фазам

| Фаза | Изменения в архитектуре | Gate'ы и выход |
|---|---|---|
| **Phase 0** (8 недель) | Walking skeleton — только SP-03 и SP-04 по стандартам prod: ingest набора путей → RIB-вид → S0–S4 → `GET /v1/routes`; SPA с картой и Worker. Зачёт в 1a ≈ 2,5–2,75 ИМ (ADF §7.1, S6-34). SP-02 и SP-05 (профиль геопроекции) — первая половина 1a (S6-37). CI и миграции — с первой недели; fitness-функции вводятся поэтапно (S6-43): FF-01…05, 10, 14, 16 — Phase 0; FF-06, 07, 11…13 — середина 1a; FF-08 — 1b. Все роли MVP поднимаются на staging (DigitalOcean); prod-хосты AX42 закупаются в неделю 2–3 и служат стендом G0-10 и G0-4 (S6-01). DoD skeleton с перечнем эндпоинтов — [12](12-mvp-roadmap.md) §5.5. Остальные spike'и — одноразовый код | G0-1a — предусловие T0, «чек-лист дня 0» (S6-08); в Phase 0 — G0-1b, G0-4, G0-6…G0-10; G0-3 и G0-5 — середина 1a; G0-2 — до старта 1b |
| **1a** — закрытая бета, в конце 1a — публичный атлас (S6-37) | Роли `api`, `worker-ingest`, `egress-proxy`, `cloudflared`, `kamal-proxy`, `alloy`, `postgres` (с pgBackRest). Модули BC1, BC2, BC3, BC5 (`ip_geo_dbip` — гео конечных точек), BC6, BC7 (журнал агрегированных префиксов B; `path_epoch` — Phase 2, S6-40), BC8 (включая слой `open-osm-*`, S6-02), BC9, BC11. Закрытость внутри 1a — Cloudflare Access или инвайт-коды (FR-9). Публичный периметр к концу 1a: ToS и политика приватности для сервиса только на чтение, слой лимитов L0, класс лимитов B/C, детектор перебора, `abuse@`, `security.txt`. SP-02 и SP-05 — первая половина 1a | FF-01…05, 10, 14, 16 (с Phase 0) и FF-06, 07, 11…13 (с середины 1a) зелёные (S6-43); свежесть ≤ 10 ч в 95% времени; правильность ядра — сверка 3–5 сценариев SP-10 и ≈ 50 карточек AS с независимым видом (S6-42); учения RB-05…RB-07 (S6-03); G0-3 и G0-5 — середина 1a |
| **1b** — публичный `measured` (S6-37) | + `worker-measure` в сети `internal`; BC4, BC5 (`cloud_region_metro`, `hop_geo`, профиль MVP), BC10; SSE; Turnstile; периодика синхронизации бюджета провайдера (раздел 5.1). `measured` сначала по инвайтам после G0-2, публично — после G0-1b и юридических артефактов измерений | FF-08 (контрактный тест в редакции S6-31); K5 с K2/K4 в отчёте о покрытии; учение kill-switch (RB-08); юридические артефакты; DSAR-минимум; модель очереди SP-02 + admission + kill-switch, SLO — по первым 30 дням публичного периода; синтетические сценарии sweep и абьюза (S6-39) |
| **Phase 1.5** | Новых ролей нет. «Геокалибровка» (таблицы BC5, под-бакет системных тестов с профилем системной политики целей); shadow-инференс в `qa_caida`; пакетные MRT updates по watchlist (15–60 мин) в `worker-ingest`; экспорт через `export_allowed`; SEO-оболочка; `logical_inferred` за флагом; кабельные кандидаты (`physical`, только после G1.5-geo, S5-04); sweep-детектор — в enforce по данным shadow (S6-39) | G1.5-geo, FF-09; условие №11 |
| **Phase 2** | Роли `stream` (при алертах < 15 мин) и `martin`; очередь `measure-atlas` с адаптером Atlas; `agg-*`, `map/objects`; deck.gl и globe ленивыми чанками; интерфейс истории и `path_epoch` backfill'ом из RIB-архивов (S6-40; доступность архивов — SP-07); числовой индекс confidence по условию №41; OAuth per-user | Письма, QA инференса, PoC |
| **Phase 3** | Публичный API с ключами на том же контракте `/v1`; платные тарифы по лицензионному гейту; ClickHouse по порогам; собственные probes — только через ADR | Лицензионный гейт, юраудит |

### 11.2. Триггеры выноса и добавления компонентов

| Что | Триггер | Как меряется | Условие ADF | Владелец |
|---|---|---|---|---|
| Тяжёлый ingest → `worker-ingest` на отдельный хост в той же площадке, через ADR (с ревизии 4, ч. 2; было — эфемерная VM, S6-01) | Любое: p95 `api` в окно ingest > 1,5× нормы; RSS app-хоста > 75% (≈ 48 ГБ на AX42); топологический набор > 2 ч. Меряется вне окон деплоя: удвоение `api` при деплое не входит (S5-70) | SP-03, prod-метрики | №18 | devops |
| Valkey (GCRA и кеш) | Основные — p95 проверки лимита (GCRA) > 5 мс и насыщение пула (ожидание соединения p95 > 50 мс или ≥ 90% занятости 5 мин `[E]`, S5-69). Также: CPU PG > 60% — только вне окон ingest или по доле запросов `api` в `pg_stat_statements` (S6-28); origin > 500 RPS; больше одного app-хоста при p95 route/compare выше бюджета. Нагрузка PG в P2 + ingest ≈ 27–45% `[E]`, пересчёт для data-хоста AX42 — SP-04 | SP-04 одновременно с окном ingest; prod | №5 | backend, performance |
| Граф AS → отдельная роль | RSS графа × процессы > бюджета (300 МБ на процесс) или p95 операции > 100 мс | PoC, prod | №22 | performance |
| Отступление RIB-вида (ступени D-26) | > 10 ГБ на версию, сборка > 30 мин («сборка» — от начала скачивания до смены указателя, S6-26), p95 БД-части > 50 мс в окне сборки | SP-03 (G0-10) | №6 | data, routing |
| Роль `stream` (RIS Live) | Алерты с задержкой < 15 мин становятся требованием | Продуктовое решение | №13 | product, routing |
| deck.gl | < 40 FPS на mobile при 500 линиях; > 1 500 / 5 000 линий; анимированные дуги | SP-04, PoC Phase 2 | №12 | frontend, performance |
| ClickHouse | > 10⁹ строк/мес, > 300–500 ГБ или p95 аналитики > 2 с | Метрики PG | №21 | data |
| Нативный ingest-сервис (Rust/Go) | Порядок (S5-25): сначала №18 (вынос `worker-ingest`), затем ступени D-26 (№6), и только потом нативный сервис — если после них сборка RIB-вида > 30 мин или нужен поток RIS Live (№13). Триггеры backend §3.6 «> 15 мин» и «> 50% CPU `api`» отменены | SP-03, prod-метрики | №30 | routing, backend |
| Dagster / Temporal | Dagster — > 15 периодических пайплайнов с зависимостями между ними или нужен backfill по партициям истории (Phase 2). Temporal — появляются многошаговые процессы > 1 ч с компенсациями или ручными шагами (платежи, Phase 3) (S5-43) | Ревью архитектуры перед Phase 2 и Phase 3 | №32 | архитектор |
| Провайдер измерений: вариант B (OAuth per-user) | Отказ в custom limits или кредитах; устойчивый пик > 350 тестов/ч дороже бюджета; требование ответственности конечных пользователей; инциденты на общем аккаунте. Измеримый сигнал (S6-27): доля отказов admission control > 5% попыток за 7 суток при плановой нагрузке или p95 `measurement_queue_wait_seconds` > 60 с | SP-02, prod, письмо | №3 | routing, product |
| Пересмотр архитектуры по стоимости | Фактические расходы > 2× оценки или > €1 500/мес; предупреждение — > 700 USD/мес (S6-38) | Ежемесячно | №19 | архитектор |
| Второй app-узел | CPU `api` ≥ 70% на ядро устойчиво при p95 выше бюджета `[E]` (S5-69) | prod-метрики | D-24 R4 (S5-69) | performance |
| Martin (динамические тайлы) | Пересборка `agg-*` > 30 мин или агрегатный тайл > 200 КБ gz `[E]` (S5-69) | Phase 2, метрики сборки | D-24 R4 (S5-69) | performance |
| План Б тайлов | hit < 90% (счётчики Worker в Workers Analytics Engine) или p95 edge > 100 мс; стоимость Worker > $30/мес — сигнал (S5-69, S6-25). Способ кеширования в Worker: вариант без Cache API становится основным, если лучше по hit или p95 при той же цене | SP-04 (G0-4), prod | №17; №42 | devops, geospatial |
| Relying party RPKI (Routinator) | Условия архива VRP RIPE NCC или ARIN RPA не допускают использование, или суточной свежести мало. Только RRDP через egress-proxy, +0,75 ГБ RAM `[E]` (S5-31) | SP-01 | №36 | infra, devops |
| Tailscale для SSH и CI | SSH через Cloudflare Access (Kamal `ssh.proxy_command`, service token CI) неработоспособен или тариф Zero Trust не подходит (S5-70) | SP-11 | №40 | devops |
| Площадка: всё на DigitalOcean | 2 × AX42 в одном парке не заказать в неделю 1–2; vSwitch недоступен → WireGuard между хостами (S6-01) | SP-11 | №16 | devops |

**Ориентиры Stage 2, в ADF не утверждены** (`stage2/architect.md` §3.6.4): выделение модулей по bounded contexts при команде > 8 инженеров или двух командах с разным темпом релизов; вынос измерений в отдельный сервис со своей БД квот при платном API и требованиях изоляции арендаторов. Любой такой шаг — только через ADR.

## 12. Отказоустойчивость и деградация

### 12.1. Цели

| Параметр | Цель | Предел |
|---|---|---|
| RPO | ≤ 15 мин (WAL, `archive_timeout=60s`) | ≤ 24 ч |
| RTO | ≤ 4 ч — цель в рабочие часы (S6-04): runbook DR на DigitalOcean (RB-06), IaC OpenTofu пересоздаёт окружение < 1 ч | ≤ 8 ч |
| Свежесть BGP | staleness ≤ 10 ч в 95% времени | — |
| Отзыв источника | тайлы ≤ 4 ч; источник целиком ≤ 1 рабочий день | — |
| Restore-test | еженедельно на DigitalOcean — он же репетиция DR; полный RB-06 — до публичного атласа, затем ежеквартально (S6-03) | — |
| Доступность origin API | внутренний SLO 99,0% за 30 дней `[E]`, не публикуется; SLA в MVP нет (S5-38) | — |

На RIB-вид RPO не распространяется: таблицы UNLOGGED и пересобираются из MRT. **Доступность (ревизия 4, S5-38):** SLA в MVP нет и до Phase 3 не обещается; внутренний SLO origin API 99,0% за 30 дней `[E]` выведен из RTO (один DR-инцидент ≤ 4 ч ≈ 0,56% + ≈ 3 ч прочих ≈ 0,44%). Предложения Stage 2 (99,5% для API, 99,9% для тайлов) отклонены. SLI, multiwindow burn-rate алерты и дежурство (рабочие часы + best effort, S6-04) — в [10](10-infrastructure-devops.md). У карты (R2 и CDN) своей цели нет: это зависимость от Cloudflare. Устойчивость MVP строится на восстановлении (RPO, RTO, DR-runbook), а не на резервировании узлов: две реплики на одном хосте HA не дают (D-02).

### 12.2. Режимы отказа

| Отказ | Обнаружение | Поведение системы | Восстановление |
|---|---|---|---|
| app-хост или origin недоступен | Внешний uptime-пробник, статус Tunnel | Карта работает без origin (S5-32): статика SPA (Pages), basemap (Worker), оверлеи и манифест `current.json` (R2) отдаёт CDN. Закешированные публичные ответы отдаются до 4 ч (`stale-if-error=14400`, S5-30). Поиск, новые маршруты, измерения и вход недоступны; SPA показывает баннер «сервис данных недоступен». Поведение при недоступном Tunnel (52x/530) и сохранение ETag при сжатии — `[U]`, SP-04 (11.2 №34) | `kamal` redeploy; DR-runbook на DigitalOcean, RTO ≤ 4 ч |
| PostgreSQL недоступен | `/readyz` (проверяет БД) | `api` отвечает 503 (RFC 9457); воркеры останавливаются; поведение CDN — как в строке выше | PITR из repo1 или repo2, RPO ≤ 15 мин. UNLOGGED-таблицы в бэкап не входят `[V]`; UNLOGGED-указатель очищается вместе с RIB-видом, поэтому до пересборки маршруты отвечают `DATA_REBUILDING` без дополнительных проверок (S5-62). После restore удаление отозванных источников повторяется (S5-65) |
| Нет текущей версии RIB-вида (UNLOGGED очищается после сбоя) | `/health/data`, `data_age_seconds` | Маршруты — `DATA_REBUILDING`; карточки, поиск, карта и измерения работают: «цель в RIB» и IP→AS — по logged `prefix_origin`; если он старше 24 ч — fail-closed, 503 `DATA_REBUILDING` (S5-62); `/readyz` зелёный | Сверка реестра `rib_version` при старте `worker-ingest` и раз в 10 мин: `published` без данных → `lost` + пересборка из MRT-кеша (≤ 72 ч) или свежей загрузки; `building` → удаление. Бюджет сборки ≤ 30 мин |
| Повреждённый или неполный дамп | Валидация версии | Версия не публикуется; работает предыдущая; `data_as_of` показывает реальный возраст | Алерт, ручная проверка; повтор загрузки |
| Источник недоступен | `ingest_run`, `data_age_seconds` | Обслуживание на последней версии | Повторы с backoff; второй проект коллекторов (RIS или RouteViews) |
| Globalping недоступен или отвечает 429 | Breaker, 429, метрики провайдера | Немедленное снижение темпа; новые запросы — `PROVIDER_UNAVAILABLE` или позиция в очереди; по TTL 90 с — `expired` + refund (S6-27). Логические маршруты не затронуты | Half-open breaker |
| Бюджет провайдера исчерпан | Ledger, алерты бюджета, `measurement_queue_wait_seconds` | 503 `PROVIDER_BUDGET_EXHAUSTED` + `Retry-After`, admission control (S6-27) | Отдельная строка предоплаты кредитов сверх строки измерений ≈ 0–50 USD/мес (D-20) |
| Злоупотребление или инцидент измерений | Audit, sweep-детектор, жалобы на `abuse@` | Kill-switch выключает `measured`; продукт работает как «BGP-атлас» | Учение kill-switch (RB-08) — критерий выхода 1b, до публичного `measured` |
| egress-proxy недоступен | Healthcheck | Загрузки и измерения останавливаются; вход (OIDC/OAuth), Turnstile и DoH-резолв недоступны; телеметрия `alloy` и heartbeat'ы не доходят — внешний uptime-пробник независим; синхронный путь чтения не затронут | Перезапуск, алерт |
| Перегрузка app-хоста во время ingest | p95 `api` в окно ingest, RSS | `oom_score_adj` защищает `api`; ingest ограничен `concurrency=1`; деплой в окна ingest запрещён (S5-70) | Условие №18: вынос `worker-ingest` на отдельный хост (ADR) |
| Отказ загрузки графа в процессе `api` | Метрика и лог | Процесс работает на прежнем графе | Повтор по таймеру 30 с |
| Деградация тайлов (hit < 90% или p95 edge > 100 мс) | Счётчики Worker в Workers Analytics Engine; `cf-cache-status` для R2 (S6-25) | — | План Б: региональные файлы < 512 МБ или Bunny (G0-4, условие №17); способ кеширования — условие №42 |
| Обрыв SSE (через Tunnel простой ≈ 100 с — `[S]`/`[U]`, 11.2 №11) | — | Heartbeat 15–20 с; reconnect по `Last-Event-ID`; fallback на polling; на mobile polling по умолчанию | — |
| Нет WebGL2 или потерян контекст | Клиент | Уровень table-only | — |
| Отзыв лицензии | License watch, `license_grant` | Fail-closed: `null` + `SOURCE_NOT_DISPLAYABLE`; снятие тайлов ≤ 4 ч | Раздел 7.6 |
| Потеря площадки Hetzner (оба AX42 в одном парке) | Uptime | — | DR на DigitalOcean из образа и repo2: app и data поднимаются вместе в одной площадке; RTO ≤ 4 ч (предел 8 ч) (S6-01) |
| Grafana Cloud или Sentry недоступны | — | Влияния на продукт нет; теряется телеметрия; внешний uptime-пробник независим | — |

### 12.3. Уровни деградации продукта

1. **«BGP-атлас»** (§7.5 ADF): без G0-2 или при длительном выключении `measured` остаются `logical_observed` с S0–S4, сравнение на уровне AS, карточки, карта и сбор истории. `measured` и геопроекция выключены флагом. Архитектура не меняется.
2. **Read-only** (§8.2 ADF; ревизия 4, S5-36): флаг конфигурации. Изменяющие запросы (измерения, snapshot'ы, вход) получают 503 с `code = SERVICE_READ_ONLY` (транспортный код 07); GET работают; kill-switch измерений включается автоматически. Применяется при работах на data-хосте и инцидентах.
3. **`DATA_REBUILDING`**: недоступны только маршруты; TargetPolicy и IP→AS работают по `prefix_origin` (S5-62).
4. **Клиент:** full → reduced (DPR ≤ 2, упрощённые слои) → table-only.
5. **Геопроекция:** если на G0-5 (середина 1a) K5 < 20% `[E]` — UX вокруг списка hop'ов вместо объёма UX дисков (S6-13); режим «список»: hop'ы без дисков, на карте — probe, IXP и точка B.

## 13. Замечания к утверждённым решениям

Найдены при подготовке документа в Stage 5. Утверждённые решения здесь не меняются: предложения были адресованы владельцам документов и финальному аудиту. В Stage 6 все десять закрыты ревизией 4 ADF (реестр 10.15); итог — в последней колонке. Номера S5-xx — реестр ADF 10.15 (в `15-risks-and-limitations.md` §7 те же замечания ошибочно названы D-xx).

| # | Severity | Где | Суть | Предложение | Кому | Итог (Stage 6) |
|---|---|---|---|---|---|---|
| 1 | minor | D-01, ADF §2.1, §2.5 | Правило «наружу ходят только `integrations` и `ingest`» не учитывает исходящие вызовы `api`: обмен кода OIDC на токен (D-17), проверка Turnstile siteverify, DNS-резолв через DoH (FR-7), отправка ошибок в Sentry (D-16). Диаграмма §2.5 рисует загрузку PMTiles и MRT-кеша мимо egress-proxy, хотя прямой выход запрещён nftables (§2.3) | Переформулировать: «к источникам данных и провайдерам измерений — только `ingest` и `integrations`; платформенные вызовы всех ролей — только через egress-proxy по allowlist роли». Матрица — раздел 8.3 | 10, 11, 14 | Решено в ревизии 4: S5-31 — прямого выхода нет ни у одного контейнера; HTTP(S) — Squid с allowlist на роль; не-HTTP исключения — `cloudflared` и pgBackRest; роли `rpki-rp` нет, VRP — суточный архив RIPE NCC. Исправлено в документе: §2.3 п. 4, §3.1, §5.1, §8.3 |
| 2 | major | D-05 (слой кеша L0), ADF §4.1 п. 9, §8.2 «Деградация» | Публичные GET заданы как `s-maxage` 60–300 с + `stale-while-revalidate`. По документации Cloudflare `s-maxage` отключает `stale-while-revalidate` и `stale-if-error`: он включает семантику `proxy-revalidate` `[V]` (https://developers.cloudflare.com/cache/concepts/cache-control/). Always Online тоже отключает обе директивы `[V]`. Без этого режим «CDN отдаёт данные при падении origin» для публичных GET и манифеста не работает: манифест истекает через 30–60 с | TTL для CDN задавать заголовком `Cloudflare-CDN-Cache-Control` (`max-age`, `stale-while-revalidate`, `stale-if-error`), для браузера — `Cache-Control: max-age` без `s-maxage` `[V]` (https://developers.cloudflare.com/cache/concepts/cdn-cache-control/); Always Online не включать. `stale-if-error` работает только для объекта, который ещё в кеше; поведение при многочасовом простое — `[U]`, проверить в SP-04 | 07, 10, 16 | Решено в ревизии 4: S5-30 — CDN-TTL только в `Cloudflare-CDN-Cache-Control`, браузеру `public, max-age=0` + ETag, без `s-maxage` и Always Online, Cache Rules для `/v1/*`. Исправлено в документе: §6.3, §7.3, §8.1, §12.2. Поведение при недоступном Tunnel и ETag при сжатии — остаётся открытым → [15-risks-and-limitations.md](15-risks-and-limitations.md) (11.2 №34, SP-04) |
| 3 | minor | ADF §2.4 п. 1, §2.5, D-08 | Манифест описан двумя способами: `current.json` в R2 (диаграмма §2.5) и `GET /v1/map/layers` от origin (§2.4, D-08). Связь между ними и поведение при недоступном origin не заданы | Канонический — `/v1/map/layers`; `current.json` в R2 — копия, которую публикует тот же шаг сборки и которую SPA читает при ошибке origin. Обе копии входят в runbook отзыва (удаление и purge) | 09, 10 | Решено в ревизии 4: S5-32 (частично) — канонический `current.json` в R2, `/v1/map/layers` — та же запись в конверте API; клиентского переключения нет. Исправлено в документе: §3.1, §6.3, §7.2, §7.6 |
| 4 | minor | D-07, D-18, ADF §2.4 п. 4.6 | Не задан состав «версии данных запроса», хотя от него зависят `route_id = hash(spec, dataset_version)`, ETag и `meta.dataset_version`: в системе есть `rib_version` (раз в ≤ 8 ч), `graph_version` (`as_adjacency`, раз в сутки) и версии справочников. §2.4 п. 4.6 перезагружает граф после каждой смены RIB-вида, хотя граф строится из суточного топологического набора | Зафиксировать составную версию (`rib_version`, `graph_version`, версии справочников) и её сериализацию; граф перезагружать только при смене `graph_version` | 06, 07, 08 | Решено в ревизии 4: S5-33 — `meta.dataset_version` = `release_id` выпуска `data_release`; граф перезагружается только при смене `graph_version`. Исправлено в документе: §6.1, §7.5, §8.5 |
| 5 | nit | D-01, ADF §2.2, §8.3 | Текст «своя роль БД на модуль» отстаёт от реестра FR-15(а): граница безопасности — роль на runtime-роль | По правилу приоритета действует FR-15(а). Механизм — раздел 4.4 | 14 | Решено в ревизии 4: S5-35 — текст D-01, §2.2, §8.3 ADF приведён к FR-15(а). Исправлено в документе: §4.4 (имена ролей — 06 §16.2) |
| 6 | minor | ADF §2.2 | Интервалы `as_adjacency` и `prefix_origin` записаны во владение и BC3, и BC7. Это нарушает правило «модуль владеет своей схемой» | Таблицы с интервалами `valid` — владение BC3; BC7 владеет `watchlist`, `path_epoch` и логикой диффа, читает данные BC3 через интерфейс | 06 | Решено в ревизии 4: S5-34 — интервалы — BC3; BC7 — `watchlist`, `path_epoch`, дифф. Исправлено в документе: §4.1, §6.1 |
| 7 | nit | D-04 | Очереди `compute` и `default` названы, но их содержание и исполнитель не заданы | Раздел 5.1 (уточнение Stage 5) | 10 | Решено в ревизии 4: S5-36 — `compute` и `default` исполняет `worker-ingest`, синхронизацию бюджета провайдера — `worker-measure`. Исправлено в документе: §5.1 |
| 8 | minor | ADF §2.1 (ссылка на backend §3.6) и G0-10 | Триггер нативного ingest-сервиса «полный цикл RIB > 15 мин» (backend §3.6) строже бюджета G0-10 «сборка ≤ 30 мин»: при сборке 20 мин G0-10 пройден, а триггер нативного сервиса уже сработал | Привязать триггер к G0-10 и лестнице D-26: нативный сервис рассматривается, только если лестница отступления и эфемерная VM не удержали сборку ≤ 30 мин | 14, 16 | Решено в ревизии 4: S5-25 — порядок №18 → №6 → нативный сервис (условие №30); триггеры backend §3.6 отменены. Исправлено в документе: §7.5, §11.2 |
| 9 | nit | ADF §8.2 | Режим read-only упомянут, но не определён: что отключается и как включается | Раздел 12.3 п. 2 (уточнение Stage 5) | 10 | Решено в ревизии 4: S5-36 — read-only — флаг; изменяющие запросы → 503 `SERVICE_READ_ONLY`, kill-switch автоматически. Исправлено в документе: §12.3 п. 2 |
| 10 | nit | Дайджест §3 (строка BC5) | В перечне данных BC5 нет `ip_geo_dbip` (есть в ADF §2.2), а фаза BC5 указана как 1b / 1.5. Гео конечных точек по DB-IP Lite нужно уже в 1a (карточки prefix и IP, §6.1 ADF) | BC5 участвует в 1a через `ip_geo_dbip` (раздел 4.1) | 06 | Решено в ревизии 4: S5-37 — `ip_geo_dbip` — 1a, `cloud_region_metro` — 1b. Исправлено в документе: §4.1 |

Учтено без отдельного замечания (известно по дайджесту §0 п. 3): строка BC5 в §2.2 ADF и §2.4 п. 3.3 отстают от ревизии 3. В этом документе они описаны по R3. **Решено в ревизии 4: S5-40** — тело ADF синхронизировано с ревизией 3. Документ сверен в Stage 6: калибровка BC5 — Phase 1.5, а не Phase 0; шага IXP LAN в MVP нет (диск `rtt_bound` строится для любого hop'а, S6-29); критерия SP-05 «по 200 км» нет (метрика 200 км — калиброванного профиля); `calibration_pair` типа `geo` — с калиброванным профилем Phase 1.5; порогов «по первым 30 дням 1b» для калиброванного профиля нет. Исправлено в документе: других устаревших формулировок не найдено; «hop LAN IXP — без позиции» в §6.1 заменено по S6-29.

## 14. Открытые вопросы

Статусы обновлены по ревизии 4 (реестры ADF 10.15, 10.16). Закрытые вопросы не удаляются: в колонке «Статус» указано, чем закрыты, и что осталось проверить.

| # | Вопрос | Статус | Где закрывается |
|---|---|---|---|
| 1 | Транзакционный defer procrastinate на соединении psycopg 3 из пула (FR-8, ADF R5) и его совместимость с `SET LOCAL ROLE` | `[U]` | SP-03; [15](15-risks-and-limitations.md) (ADF 11.2 №27) |
| 2 | Механизм единого origin: Worker-маршрут или Pages Functions, вместе с cookie `__Host-` (FR-15(б)) | Решено S5-52 и S6-24: Worker-маршрутизатор в той же зоне; на origin — ровно `/v1/*`, `/auth/*`, `/readyz`, `/health/data`; Tunnel-hostname закрыт секретным заголовком Worker. Остаются проверки `[U]`: Cache Rules для `/v1/*` и поведение при недоступном Tunnel (11.2 №34), IP клиента и подмена заголовков, cookie `__Host-` | SP-04, SP-11; [10](10-infrastructure-devops.md), [15](15-risks-and-limitations.md) |
| 3 | SSE через Cloudflare Tunnel: обрыв при простое | `[S]`/`[U]` | SP-04; ADF 11.2 №11 |
| 4 | p95 psycopg на горячем пути маршрута | `[E]` | SP-03 |
| 5 | Целевая доступность в процентах не утверждена | Решено S5-38: SLA в MVP нет; внутренний SLO origin API 99,0% за 30 дней `[E]`; пересмотр по первым 90 дням 1b | [10](10-infrastructure-devops.md), [16](16-performance-and-capacity.md), [15](15-risks-and-limitations.md) |
| 6 | Заголовки кеширования на Cloudflare и поведение `stale-if-error` при долгом простое origin (замечание №2) | Схема заголовков решена S5-30. Остаётся `[U]`: `stale-if-error` при недоступном Tunnel (52x/530), сохранение сильного ETag при сжатии на edge (11.2 №34) | SP-04; [07](07-api-design.md), [10](10-infrastructure-devops.md), [15](15-risks-and-limitations.md) |
| 7 | Состав версии данных запроса (замечание №4) | Решено S5-33: `release_id` выпуска `data_release` | [06](06-database-design.md), [07](07-api-design.md) |
| 8 | Manylinux-wheels pybgpkit-parser, rustworkx, pytricia для Python 3.14 | Уточнено S5-24: pytricia собирается из sdist в builder-стадии образа; базовый образ — с glibc ≥ 2.38 (wheel pybgpkit-parser `manylinux_2_38`, 04 `[V]`); отсутствие wheel само по себе условием не является. Остаётся `[U]`: сборка и импорт под 3.14 | SP-11; условие №15 → Python 3.13, только если сборка или импорт падают |
| 9 | Образ PG 18 + PostGIS 3.7 с нужными расширениями; pgBackRest в том же образе (S5-70) | `[U]` | SP-11; ADF 11.2 №15, условие №14 |
| 10 | Object Lock у Hetzner Object Storage и R2 для WORM-выгрузки audit | `[U]`. Решение S5-70: ключ data-хоста к repo2 — запись, чтение и листинг, без delete; `expire` repo2 — ежемесячный job CI с отдельным ключом (GitHub Environment с required reviewers); Object Lock со сроком 14 дней — если провайдер его поддерживает | SP-11; ADF 11.2 №9 |
| 11 | Выбор egress-proxy (Squid или tinyproxy) и IaC (OpenTofu или Ansible) | Решено S6-06: Squid; OpenTofu + cloud-init, выделенные хосты — bootstrap-скрипт; Ansible не вводится | [10](10-infrastructure-devops.md), [11](11-security.md) |
| 12 | Решение о Valkey — по нагрузочному тесту одновременно с окном ingest | открыто; триггер «CPU PG > 60%» — только вне окон ingest или по `pg_stat_statements` (S6-28) | SP-04; условие №5 |
| 13 | Доступность Hetzner CPX в нужной локации | Решено S6-01: вся линейка Hetzner Cloud недоступна `[V]`; prod — 2 × AX42 + DigitalOcean. Остаётся `[U]`: заказ 2 × AX42 в одном парке и vSwitch (11.2 №38) | SP-11, неделя 1–2; условие №16 (ветка — всё на DO) |
| 14 | Пик соединений с PG в окне rolling deploy ≈ 133–137 `[E]` > `max_connections` = 100 (раздел 5.3) | открыто: пул на процесс меньше (≈ 8 запросов в полёте на P2 по оценке Little), `max_connections` ≥ 150 или запрет деплоя под нагрузкой P2 — выбирают владельцы | [10](10-infrastructure-devops.md) §3.3, [16](16-performance-and-capacity.md) §4.1; SP-04 |
| 15 | Срок ввода FF-15 (контракты портов `Cache`, `RateLimiter`, `MeasurementProvider`) — в перечне S6-43 не назван | открыто | [12](12-mvp-roadmap.md), архитектор |
| 16 | SSH через Cloudflare Access и Kamal `ssh.proxy_command` + `cloudflared access ssh`; тариф Zero Trust | `[U]` | SP-11; ADF 11.2 №35, ветка — условие №40 |
| 17 | Условия архива VRP RIPE NCC и применимость ARIN RPA | `[U]` | SP-01, юрист; ADF 11.2 №33, ветка — условие №36 |
| 18 | Поддержка HTTP-proxy в pgBackRest для S3-репозиториев (если есть — исключение снимается) | `[U]` | SP-11; ADF 11.2 №36 |
| 19 | Цена и сэмплирование Workers Analytics Engine для счётчиков hit | `[U]` | SP-04; ADF 11.2 №39 |
| 20 | Поведение периодики procrastinate без потребителя очереди и с queueing lock (раздел 5.1) | `[E]` | SP-03 |

Перечень рисков и непроверенных фактов целиком — в [15-risks-and-limitations.md](15-risks-and-limitations.md), ADR — в [14-architecture-decisions.md](14-architecture-decisions.md).

## 15. Источники

**Внутренние (доказательства решений):**
- `research/stage4/architecture-decisions-final.md` — §1 (стек), §2.1–2.6 (стиль, модули, роли, потоки, диаграмма, fitness functions), §3.1, §3.5 (классы данных, лицензии), §4.1–4.3 (API), §7.1–7.6 (фазы и gates), §8.1–8.4 (инфраструктура, надёжность, безопасность, NFR), D-01…D-31, 10.12–10.16, 11.1–11.3, «Ревизия 1/2/3/4» (включая часть 2).
- `research/stage4/handoff-digest.md` — глоссарий, ключевые числа, ловушки согласованности; раздел «Изменения ревизии 4» (части 1 и 2).
- `research/stage5/stage5-writer-issues.json` и `15-risks-and-limitations.md` §7 (замечания Stage 5, S5-xx); `research/stage6/audit-*.md` (замечания Stage 6, S6-xx и T-05-xx).
- `research/stage4/independent-review-final.md` (FR-8, FR-15), `…-r2.md`, `…-r3.md`.
- `research/stage2/architect.md` §3.5–3.8 (сценарии качества, варианты стиля и взвешенная оценка, триггеры эволюции, bounded contexts) и §8 (исправления по проверке фактов); `research/verification/architect.md`.
- `research/stage2/backend.md` §3.6–3.11 (гибрид и его триггеры, очереди, кеш, API, интеграции, структура модулей).
- `research/stage2/devops.md` §3.4 (классы VM Hetzner); `research/stage3/review-devops.md` DEVOPS-2 (Worker для basemap).
- `research/stage3/architecture-draft.md`, `research/stage3/independent-review-draft.md`, `research/stage3/discussion-log.md` (C-06, особое мнение backend).

**Внешние, перепроверены при подготовке документа (2026-12-15):**
- procrastinate 3.12, внешнее соединение и поддерживаемые коннекторы `[V]` (Context7 `/procrastinate-org/procrastinate`): https://github.com/procrastinate-org/procrastinate/blob/3.12.0/docs/howto/production/external_connection.md
- SQLAlchemy 2.1, `get_raw_connection()` и `driver_connection` `[V]` (Context7 `/sqlalchemy/sqlalchemy`): https://github.com/sqlalchemy/sqlalchemy/blob/rel_2_1_6/doc/build/faq/connections.rst
- PostgreSQL 18: `SET ROLE` `[V]` https://www.postgresql.org/docs/18/sql-set-role.html; `SET LOCAL` `[V]` https://www.postgresql.org/docs/18/sql-set.html; `NOTIFY` `[V]` https://www.postgresql.org/docs/18/sql-notify.html (Context7 `/websites/postgresql`)
- import-linter, типы контрактов `[V]` (Context7 `/import-linter/import-linter`): https://github.com/import-linter/import-linter/blob/main/docs/contract_types/forbidden.md
- Cloudflare, Cache-Control (`s-maxage`, `stale-while-revalidate`, `stale-if-error`, Always Online) `[V]` (WebFetch): https://developers.cloudflare.com/cache/concepts/cache-control/
- Cloudflare, `CDN-Cache-Control` и `Cloudflare-CDN-Cache-Control` `[V]` (WebFetch): https://developers.cloudflare.com/cache/concepts/cdn-cache-control/

**Внешние, перепроверены в Stage 6 (2026-12-15):**
- procrastinate: periodic-задачи и рекомендация queueing lock против накопления задач; аргументы `App.periodic` совпадают с `Task.configure()` `[V]` (WebFetch): https://procrastinate.readthedocs.io/en/stable/howto/advanced/cron.html
- Прочие факты ревизии 4 (Hetzner, DigitalOcean, GitHub OAuth, Cloudflare `CF-Connecting-IP`, Workers Cache API, архив VRP RIPE NCC, Routinator, Kamal `ssh.proxy_command`) — по ADF, «Метод», п. 9–10; в этом документе не перепроверялись.

**Внешние, перепроверены на Stage 2–4 (см. ADF «Метод»):** kamal-proxy, zero-downtime с одним экземпляром https://github.com/basecamp/kamal-proxy; Globalping OpenAPI https://api.globalping.io/v1/spec.yaml и лимиты https://globalping.io/credits; RIS https://ris.ripe.net/docs/mrt/; RouteViews https://archive.routeviews.org/; PostgreSQL 18 UNLOGGED и pgBackRest (ADF «Метод» п. 4).

Serena не применялась: документ — Markdown, кода нет. В Stage 5 Context7 и WebFetch были доступны и использованы для фактов выше. В Stage 6 Context7 недоступен (исчерпана месячная квота), факт о procrastinate проверен WebFetch. Диаграммы §3.1 и §7.1 побайтно совпадают с `diagrams/system-architecture.mmd` и `diagrams/data-flow.mmd` и проверены статически: зарезервированные id, кавычки в подписях, баланс `subgraph`/`end`, ссылки рёбер только на объявленные узлы. Рендер mermaid-cli не выполнялся: локально он не установлен. Финальному аудиту стоит отрендерить оба `.mmd`.
