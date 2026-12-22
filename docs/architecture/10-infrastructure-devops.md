# 10. Инфраструктура и DevOps — Docker, развёртывание, воркеры, наблюдаемость, CI/CD

| Документ | Владелец (агент) | Модель | Дата | Статус | Основание |
|---|---|---|---|---|---|
| `10-infrastructure-devops.md`: топология, контейнеры, сеть, деплой, воркеры, окружения, CI/CD, секреты, бэкапы, DR, наблюдаемость, алерты и SLO, runbook'и, стоимость | netscope-devops-engineer | Sonnet 5.5 (`claude-sonnet-5-5`) | 2026-12-15 | Stage 6 — финальная редакция (2026-12-15) | D-02, D-04, D-05, D-15, D-16, D-17, D-25, D-26; ADF §2.3, §2.5, §8.1, §8.2, §8.3; реестр 10.6 (DEVOPS-1…13), 10.12 (FR-9, FR-11, FR-13, FR-15), 10.13, 10.14; ревизия 4 (10.15, 10.16); условия пересмотра №5, №14–19, №29, №36–38, №40, №42; SP-11; ТЗ §4 «Infrastructure» и п. 10 раздела 11 |

**ADF** — `research/stage4/architecture-decisions-final.md`, утверждённый источник истины (ревизия 4). **Дайджест** — `research/stage4/handoff-digest.md`: термины, числа и глоссарий берутся оттуда без изменений.

## 0. Как читать этот документ

**Аудитория.** Команда, которая начинает Phase 0. После чтения у неё должны быть ответы на вопросы: что и где запускается, как попадает на хост, как выглядит релиз и откат, что бэкапится и как проверяется, как команда узнает о сбое, сколько это стоит и что делать в первую неделю SP-11.

**Правила.**
1. **Приоритет источников.** Реестры ADF 10.12–10.16 и разделы «Ревизия 1/2/3/4» важнее текста разделов 1–9; из ревизий действует более поздняя (R4 > R3 > R2 > R1). Уточнение Stage 5 действует, если не противоречит ADF (тексту, реестрам 10.12–10.16, разделам «Ревизия N»); ратифицированные и исключения перечислены в реестре 10.16 (S6-12). Отчёты Stage 2 и 3 — доказательства.
2. **Маркировка.** `[V]` — первоисточник, `[S]` — вторичный источник, `[U]` — не подтверждено, проверить до реализации, `[E]` — инженерная оценка с расчётом. Числа NFR и бюджетов — из дайджеста §5; числа, которых там нет, помечены `[E]` и показаны с расчётом. Все `[E]` калибруются в Phase 0 (SP-03, SP-04, SP-11) и не являются гарантиями.
3. **«Уточнение Stage 5»** — детализация в зоне devops, согласованная с утверждёнными решениями; ратифицированные Stage 6 помечены «ратифицировано S6-06 (10.16)». Не действуют (S6-12): роль `rpki-rp`, staging, эфемерная ingest-VM и restore-test на классах CPX, Tailscale как основной путь SSH. Новых архитектурных решений документ не принимает. Противоречия и пробелы собраны в разделе 19; замечания Stage 5 (S5-01…S5-73 — прежние D-01…D-73 из 15 §7) закрыты ревизией 4 или перенесены в 15.
4. **Совпадающие обозначения.** «Слой кеша L1» — кеширование (D-05); «слой лимитов L2» — rate limiting (§8.3 ADF); «уровень L3 (подстановка)» — подстановка измерения. «Точка B» — конечная точка; «уровень B (лицензия)» — лицензионный уровень.
5. **Проверка фактов Stage 5.** Context7: Kamal (`/websites/kamal-deploy`), kamal-proxy (`/basecamp/kamal-proxy`), pgBackRest (`/pgbackrest/pgbackrest`), Grafana Alloy (`/grafana/alloy`), Squid (`/websites/squid-cache_doc`), tinyproxy (`/tinyproxy/tinyproxy`), провайдер Hetzner для OpenTofu (`/hetznercloud/terraform-provider-hcloud`). Веб-поиск и WebFetch при подготовке этой редакции не запускались. Недоступность всей линейки Hetzner Cloud и цена AX42 подтверждены в Stage 6 (S6-01, `[V, WebFetch]`, 2026-12-15); цены DigitalOcean и прочие вендорские числа — из `stage2/devops.md`, `verification/devops.md` и реестров ADF; факты о Backblaze B2 и PyPI — из подтверждённых замечаний аудита (ссылки в тексте). Всё перепроверяется в SP-11 перед закупкой.
6. **Курс** 1 EUR ≈ 1,12 USD (`stage2/devops.md`). Все цены Hetzner — без НДС; ставка НДС зависит от оператора (G0-1a, чек-лист дня 0).

**Связанные документы.**

| Тема | Документ |
|---|---|
| Роли, потоки данных, контракты, деградация продукта | [05-system-architecture.md](05-system-architecture.md) |
| Схемы БД, RIB-вид, объёмы, retention | [06-database-design.md](06-database-design.md) |
| `/healthz`, `/readyz`, `/health/data`, SSE, `reason_code` | [07-api-design.md](07-api-design.md) |
| Тайлы, манифест, бюджеты клиента | [09-frontend-map-architecture.md](09-frontend-map-architecture.md) |
| Модель угроз, TargetPolicy, audit, реестр субпроцессоров | [11-security.md](11-security.md) |
| Сроки, ИМ, лестница сокращений | [12-mvp-roadmap.md](12-mvp-roadmap.md) |
| Условия пересмотра, ADR | [14-architecture-decisions.md](14-architecture-decisions.md) |
| Риски и ограничения | [15-risks-and-limitations.md](15-risks-and-limitations.md) |
| Ёмкость и бюджеты производительности | [16-performance-and-capacity.md](16-performance-and-capacity.md) |
| Источники данных, лицензии, домены загрузки | [03-data-sources.md](03-data-sources.md) |
| Сравнение технологий, отклонённые альтернативы | [04-technology-comparison.md](04-technology-comparison.md) |

## 1. Сводка

### 1.1. Что утверждено и что уточняет этот документ

| Тема | Утверждено (ADF) | Уточнение Stage 5 (этот документ) | Раздел |
|---|---|---|---|
| Топология | Prod — 2 × Hetzner AX42 (64 ГБ) в одном парке; staging 24/7, restore-test (он же репетиция DR) и DR — DigitalOcean EU; эфемерной ingest-VM нет; Cloudflare перед origin (D-15, D-20, R4.2, S6-01) | Размещение ролей, лимиты `mem_limit`, `cpus`, `oom_score_adj`; бюджет памяти на хосте 64 ГБ с учётом наложения контейнеров при rolling deploy | 2, 3 |
| Сеть | Cloudflare Tunnel, приватная сеть (vSwitch или WireGuard), egress-proxy с allowlist | Squid (окончательный выбор, S5-31); allowlist по роли; SSH через Cloudflare Access по уже существующему Tunnel (S5-70), CI — service token; исключения только `cloudflared` и pgBackRest; запрет SSRF; заголовки кеширования Cloudflare (S5-30) | 4 |
| Образы | Один образ, несколько ролей; кастомный образ PG с пином по digest (D-25) | Базовый образ с glibc ≥ 2.38, `pytricia` из sdist в builder-стадии; `btree_gist` в образе PG; образ PG приватный (S5-27); ограничения контейнеров | 5 |
| Воркеры | procrastinate на PG, очереди, периодика у `worker-ingest` (D-04) | Расписание периодики, процессы `heavy` и `light`, очереди `compute` и `default` у `worker-ingest` (S5-36), heartbeat'ы ≤ 20 проверок, окна | 6 |
| Деплой | GitHub Actions → GHCR → Kamal; expand/contract (D-25) | Эскиз `deploy.yml` (SSH через `cloudflared access ssh`), окна выкатки, hook по advisory lock сборки, гейты, откат, порядок миграций | 7, 9 |
| Окружения | dev, staging, prod, Environments с required reviewers (D-25) | Staging 24/7 на DigitalOcean, закрытая бета 1a (FR-9), публичный атлас в конце 1a и публичный `measured` в конце 1b (S6-37), раздельные секреты | 8 |
| IaC | OpenTofu или Ansible — выбор в Stage 5 (D-15) | **OpenTofu** (DigitalOcean, Cloudflare, бакеты) + `cloud-init`; выделенные хосты — bootstrap (`installimage` и `host-baseline.sh`); ратифицировано S6-06 | 2.4 |
| Секреты | SOPS + age (D-17, D-25) | Раскладка по ролям и окружениям, ротация | 10 |
| Бэкапы | pgBackRest repo1 и repo2 у разных провайдеров, restore-test еженедельно (D-15) | Конфигурация, срок хранения 14 дней (S5-65), расписание, учёт UNLOGGED, класс невосстановимых объектов, repo2 = B2, `expire` отдельным ключом | 11 |
| DR | RPO ≤ 15 мин, RTO ≤ 4 ч (пределы 24 ч и 8 ч); цели — в рабочие часы (S6-04) | Расчёт RTO по шагам, DR на DigitalOcean, учения (S6-03) | 12 |
| Наблюдаемость | OTel + Alloy → Grafana Cloud Free, Sentry, Healthchecks, внешний uptime (D-16) | Бюджет серий, маскирование, heartbeat'ы ≤ 20, пробник на VPS второго провайдера, hit ratio по счётчикам Worker (WAE, S6-25) | 13 |
| Алерты и SLO | **SLA в MVP нет; внутренний SLO origin API 99,0% за 30 дней** (S5-38, IR15-4); метрики и свежесть | Таблица алертов: multiwindow burn rate при `SLO_AVAIL_TARGET = 0,99`; статические пороги — страховка | 14 |
| Egress-прокси | Squid или tinyproxy (делегировано) | **Squid** — окончательный выбор (ратифицировано S6-06): раздельные allowlist'ы по роли в одном экземпляре | 4.5 |

### 1.2. Покрытие ТЗ §4 «Infrastructure» и п. 10 раздела 11

| Пункт ТЗ | Решение | Обоснование (числа — `[E]`, расчёт в тексте) | Где |
|---|---|---|---|
| Docker | Контейнеры для всех ролей, один образ приложения, кастомный образ PG | D-02, D-25 | 3, 5 |
| Kubernetes — «если действительно необходим» | **Не нужен в MVP.** Compose (dev), Kamal 2 (staging, prod) на двух хостах. k8s и ArgoCD отклонены (D-15) | Сервисов 5–7 при пороге Stage 2 «> 6–8»; узлов 2 при пороге «> 8–10»; одна команда ≈ 5,75 FTE инженеров (S6-03). Критерии перехода — раздел 17 (ориентиры Stage 2, в ADF 11.1 не утверждены) | 17 |
| RabbitMQ, Kafka, NATS, Celery, другие механизмы фоновой обработки | **Не нужны в MVP.** procrastinate на PG (D-04) | Нагрузка очереди: измерения ≤ 350 тестов/ч ≈ 0,1 задачи/с (раздел 5.4 дайджеста) плюс ≈ 15 периодических задач; PG-очередь справляется с запасом на порядки `[E]`. Сравнение — [04-technology-comparison.md](04-technology-comparison.md) | 6 |
| «Не переусложняй MVP» | Один образ, 2 хоста, без брокера, без Valkey (по триггерам), без k8s, без реплики PG | Сложность вынесена в восстановление (RPO, RTO, DR), а не в резервирование | 1.3, 12 |
| Deployment | Kamal 2 (staging, prod), kamal-proxy, zero-downtime с одним экземпляром `api` | `[V]` Kamal и kamal-proxy | 7 |
| Workers | `worker-ingest`, `worker-measure`, очереди, периодика | D-02, D-04 | 6 |
| Monitoring | OTel, Alloy, Grafana Cloud Free, Sentry, Healthchecks, uptime; алерты, SLO | D-16 | 13, 14 |
| CI/CD | GitHub Actions → GHCR → Kamal | D-25 | 9 |
| Deployment-диаграмма | `diagrams/deployment-architecture.mmd` | — | 2.1 |

### 1.3. Принципы, на которых построен документ

1. **Надёжность через восстановление, а не через резервирование.** Две реплики `api` на одной VM HA не дают (D-02). Устойчивость MVP: CDN переживает падение origin, бэкапы проверяются еженедельно, DR-площадка поднимается из кода.
2. **Всё, что можно собрать из публичных данных, считается производным и пересобираемым** (RIB-вид, PMTiles, MRT-кеш). Всё, что нельзя, — отдельный класс с защитой (раздел 11.5).
3. **Секреты провайдеров — только в `worker-measure`.** Остальные роли не получают их ни через env, ни через сеть (D-02, D-17).
4. **Каждое исходящее HTTP(S)-соединение любой роли — через egress-proxy с allowlist по роли.** Исключения не-HTTP перечислены поимённо — `cloudflared` и pgBackRest (раздел 4.6); новое исключение — только через ADR.
5. **Каждый порог — в алерте, каждый алерт — в runbook'е** (разделы 14, 15).

## 2. Топология и размещение

### 2.1. Диаграмма

```mermaid
flowchart TB
  subgraph Users["Пользователи и команда"]
    BRW["Браузер: desktop и mobile"]
    ADM["Команда: админы и on-call"]
  end

  subgraph CF["Cloudflare: DNS, WAF, CDN, Tunnel, Access"]
    EDGE["Единый origin app.domain<br/>WAF, CDN, rate limiting L0<br/>Cache Rules для публичных GET,<br/>Always Online выключен"]
    ACC["Access: закрытая бета 1a<br/>и staging, FR-9"]
    SSHA["Access: SSH к хостам,<br/>service token CI"]
    PAGES[("Pages: статика SPA")]
    RTR["Worker-маршрутизатор<br/>ровно /v1, /auth, /readyz, /health/data<br/>секретный заголовок на origin"]
    TWK["Worker: PMTiles basemap<br/>Cache API, домен тайлов"]
    R2[("R2: PMTiles по классам,<br/>current.json и manifest")]
    TUN["Tunnel: исходящий канал,<br/>входящих портов нет"]
    TRN["Turnstile"]
  end

  subgraph HZ["Hetzner, один парк HEL1 или FSN1: 2 выделенных хоста AX42, vSwitch или WireGuard, nftables, входящих портов нет"]
    subgraph APP["app-хост: AX42, 8 ядер, 64 ГБ"]
      CFD["cloudflared<br/>Tunnel и ssh-ingress"]
      KPX["kamal-proxy<br/>health check, дренирование"]
      API["api: 1 контейнер,<br/>2-3 процесса uvicorn,<br/>граф AS в памяти процесса"]
      WING["worker-ingest<br/>heavy: ingest, tiles<br/>light: compute, default<br/>суточный снимок VRP"]
      WMEA["worker-measure<br/>единственная роль с ключами<br/>провайдеров, сеть internal"]
      EGR["egress-proxy: Squid<br/>allowlist по роли, SSRF-запрет"]
      ALA["alloy: маскирование IP"]
    end
    subgraph DATAVM["data-хост: AX42, 8 ядер, 64 ГБ"]
      PG[("PostgreSQL 18 + PostGIS 3.7<br/>procrastinate, RIB-вид UNLOGGED,<br/>GCRA UNLOGGED, pgBackRest в образе")]
      ALD["alloy и exporters"]
    end
  end

  subgraph DOC["DigitalOcean EU"]
    STG["staging 24/7:<br/>все роли, свои аккаунты провайдеров"]
    RST["restore-test еженедельно<br/>он же репетиция DR"]
    DRS["DR-площадка:<br/>холодная, поднимается по runbook"]
  end

  subgraph OBJ["Объектные хранилища"]
    OS1[("Hetzner Object Storage<br/>MRT-кеш до 72 ч, repo1")]
    OS2[("Второй провайдер B2 или R2<br/>repo2 14 дней, отдельный бакет<br/>WORM audit и невосстановимые объекты")]
  end

  subgraph EXT["Внешние источники и провайдеры"]
    SRC["RIS, RouteViews, каталоги,<br/>IX-F allowlist, RIR, iptoasn,<br/>архив RIPE NCC со снимками VRP"]
    GP["Globalping API<br/>после письма G0-2"]
  end

  subgraph OBS["Наблюдаемость"]
    GC["Grafana Cloud Free"]
    SEN["Sentry без PII"]
    HC["Healthchecks:<br/>heartbeat и dead man's switch"]
    UPT["Внешний uptime-пробник<br/>в сети второго провайдера"]
  end

  subgraph CICD["CI/CD"]
    GHA["GitHub Actions"]
    GHCR[("GHCR: образы по digest")]
  end

  BRW --> EDGE
  TRN -.-> EDGE
  ACC -.-> EDGE
  EDGE --> PAGES
  EDGE --> RTR
  EDGE --> TWK
  TWK --> R2
  EDGE --> R2
  RTR --> TUN
  TUN --> CFD
  CFD --> KPX
  KPX --> API
  API --> PG
  WING --> PG
  WMEA --> PG
  API -->|"OIDC, Turnstile, DoH, Sentry"| EGR
  WING --> EGR
  WMEA --> EGR
  EGR --> SRC
  EGR --> GP
  EGR --> OS1
  EGR -->|"новые PMTiles, манифест, purge"| R2
  PG -->|"WAL и бэкапы"| OS1
  PG -->|"WAL и бэкапы"| OS2
  EGR -->|"снимки, WORM audit"| OS2
  ALA -.-> GC
  ALD -.-> GC
  API -.-> SEN
  WING -.->|"heartbeat"| HC
  UPT -.->|"readyz, health/data"| EDGE
  GHA --> GHCR
  GHA -->|"Kamal по SSH,<br/>cloudflared access ssh"| SSHA
  ADM --> SSHA
  SSHA --> CFD
  GHCR -->|"pull образа"| APP
  GHCR --> STG
  RST -.-> OS2
  RST -.-> OS1
  OS2 -.->|"восстановление"| DRS
  GHCR -.-> DRS
  TUN -.->|"тот же токен туннеля"| DRS
```

Исходник: [diagrams/deployment-architecture.mmd](diagrams/deployment-architecture.mmd). Конвейер релиза — раздел 9.1.

### 2.2. Площадки и хосты

| Узел | Назначение | Размер и расположение | Время жизни | Примечание |
|---|---|---|---|---|
| **app-хост** | `api`, `worker-ingest`, `worker-measure`, `egress-proxy`, `cloudflared`, `kamal-proxy`, `alloy` | Hetzner AX42: 8 ядер Zen 4, 64 ГБ ECC, 2 × 512 ГБ NVMe, парк HEL1 или FSN1 `[V]` (S6-01) | постоянно | Выделенный сервер; Hetzner Cloud Backups и Cloud Firewall не применяются. Состояние хоста воспроизводится из git (bootstrap, `host-baseline.sh`), GHCR и PG |
| **data-хост** | PostgreSQL 18 + PostGIS 3.7, pgBackRest (в образе PG), `alloy` и exporters | Hetzner AX42, тот же парк, что и app-хост | постоянно | Диск локальный. Основной механизм сохранности — pgBackRest (раздел 11) |
| **staging** | Все роли, 24/7 | DigitalOcean EU, Basic 4 vCPU / 8 ГиБ, 48 USD/мес `[V]` | постоянно | Отдельные аккаунты Globalping и набор секретов; раздел 8.2 |
| **restore-test** | Еженедельный restore-test = репетиция DR (одна процедура, раздел 11.4) | DigitalOcean EU, почасовая VM нужного размера | 1–2 ч в неделю | Заодно проверяет доступность размеров у DR-провайдера (DEVOPS-8) |
| **Эфемерная VM сборки basemap** | Ветка условия №37 (Protomaps не подтверждает условия): квартальная сборка PMTiles basemap | DigitalOcean EU, почасовая | только на время сборки, раз в квартал | ≈ 5–20 USD за сборку `[E]`; в MVP не создаётся, пока ветка не включена |
| **Uptime-пробник** | Внешний пробник `/readyz` и `/health/data` | Минимальный VPS у второго провайдера (DigitalOcean или OVH) `[E]` | постоянно | В другой сети, не на Hetzner (DEVOPS-10) |
| **DR-площадка** | Поднимается по runbook RB-06 | DigitalOcean EU | **не существует до аварии** | Образ — GHCR, данные — repo2, окружение — OpenTofu, туннель — тот же токен |

Эфемерной ingest-VM нет: условие №18 при срабатывании выносит `worker-ingest` на отдельный хост через ADR (S6-01); ветка data-VM 32 ГБ (условие №38) снята — на data-хосте 64 ГБ.

**Расположение.** App-хост и data-хост — всегда в одной площадке (одном парке HEL1 или FSN1; выбор — при заказе). repo1 лежит в другом парке дата-центров, чем data-хост, если Hetzner Object Storage это позволяет `[E]`.

**Закупка и доступность (S6-01).** На 2026-12-15 вся линейка Hetzner Cloud (CX, CAX, CPX, CCX) помечена «currently unavailable» `[V, WebFetch]`; это и есть причина выбора выделенных серверов. AX42: 99 EUR/мес + 49 EUR setup за сервер `[V]`. Порядок:
1. **До T0 (чек-лист дня 0, S6-08):** аккаунты и биллинг на юрлицо оператора — Hetzner Robot, DigitalOcean, Cloudflare, GitHub, Globalping prod (staging — по пункту (е) письма G0-2). Без G0-1a T0 сдвигается; путь «оператор будет подтверждён» отменён.
2. Нед. 1–2 Phase 0: SP-11 заказывает 2 × AX42 в одном парке, проверяет vSwitch `[U]` и поднимает аккаунт DigitalOcean; закупка и ввод prod-хостов — нед. 2–3 (12 §5.3). Prod-хосты служат стендом G0-10 и G0-4.
3. Если AX42 недоступен или площадка не выдаёт vSwitch — ветка условия №16: всё на DigitalOcean ≈ 270–370 USD/мес (раздел 16.2). Архитектура от выбора не зависит: Compose, Kamal, pgBackRest и OpenTofu работают на любой VM или bare metal.

**Запасные варианты — порядок цен** (EUR/мес без НДС): AX42 — 99 `[V]`; DO Basic 4 vCPU / 8 ГиБ — 48 USD `[V]`; OVH VPS-2 — «от 8,50 USD», условия и SLA не проверены `[U]`.

### 2.3. Что на каком хосте не живёт

| Не размещается | Где вместо этого | Почему |
|---|---|---|
| PostgreSQL на app-хосте | data-хост | Раздельные отказы и память; RIB-вид 7–8 ГБ на версию не должен конкурировать с `api` |
| `rpki-rp` (relying party), сеть `rpki`, эфемерная ingest-VM | нет | S5-31, S6-01: VRP — суточная задача `worker-ingest`; №18 — отдельный хост через ADR |
| Valkey | не развёрнут | Только по триггерам D-05 (раздел 17.2) |
| PMTiles, `current.json` и статика SPA | R2, Pages, Worker | CDN переживает падение origin (D-15, §8.2, S5-32) |
| Брокер сообщений | нет | procrastinate на PG (D-04) |
| RIS Live (`stream`), Martin | Phase 2 | D-12, D-08 |
| Реплика PG | нет в MVP | Первая ступень HA — раздел 17.3 |

### 2.4. IaC: OpenTofu (уточнение Stage 5, выбор делегирован D-15; ратифицировано S6-06 (10.16))

**Выбор: OpenTofu** для ресурсов DigitalOcean, Cloudflare и бакетов, `cloud-init` с версионируемым идемпотентным скриптом `host-baseline.sh` для настройки хоста. Выделенные хосты Hetzner — **bootstrap** (`installimage` из rescue-системы Robot + `host-baseline.sh`), не OpenTofu `[E]` (S6-01). Ansible не вводится.

| Критерий | OpenTofu + cloud-init + bootstrap | Ansible |
|---|---|---|
| Ресурсы DO, Cloudflare, S3-совместимые бакеты в одном плане | Да: провайдеры DigitalOcean, Cloudflare, Backblaze — `[S]`, состав ресурсов проверить в SP-11 | Модули есть, но состояние ресурсов не хранится |
| Пересоздание окружения < 1 ч (RTO, DEVOPS-8) | `tofu apply` по модулю `dr-site` (DO); `cloud-init` ставит базовый слой | Нужны инвентарь и вызов провайдеров |
| Выделенные хосты | `bootstrap/`: `installimage`, `host-baseline.sh`; состояние хоста воспроизводимо, ручной шаг — установка ОС | Основной инструмент |
| Дрейф конфигурации хоста | Скрипт `host-baseline.sh` идемпотентен; CI применяет его по SSH через Cloudflare Access (раз в релиз при необходимости) | Основной инструмент |
| Число инструментов команды | Один (плюс shell в репозитории) | Один, но слабее на ресурсах |
| Состояние | Backend состояния — бакет у второго провайдера с блокировкой; шифрование — SOPS или шифрование бакета `[E]` | Нет |

Структура репозитория `infra/` `[E]`: `modules/{do-host,dr-site,cloudflare-edge,r2-buckets}`, `bootstrap/`, `envs/{staging,prod,dr}`, `host-baseline/`, `kamal/`, `secrets/`. **Условие смены:** если дрейф хостов обнаружится дважды за квартал — ADR на добавление Ansible (раздел 20, вопрос 9).

## 3. Контейнеры и runtime-роли

### 3.1. Реестр контейнеров

| Контейнер (роль) | Хост | Образ | Сеть Docker | Фаза | Что исполняет |
|---|---|---|---|---|---|
| `api` | app-хост | образ приложения | `kamal` | 1a | `netscope api`: FastAPI, 2–3 процесса uvicorn `[E]`, граф AS в памяти каждого процесса (rustworkx ≈ 20–80 МБ `[E]` или компактный CSR; выбор по RSS в SP-03, PoC-3; бюджет — 300 МБ), один listener `NOTIFY` на процесс |
| `worker-ingest` | app-хост | образ приложения | `kamal` | 1a | `netscope worker --role ingest`: процессы `heavy` (очереди `ingest`, `tiles`, `concurrency=1`) и `light` (`compute`, `default`); суточный снимок VRP (S5-31); очереди `compute` и `default` исполняет эта роль (S5-36) |
| `worker-measure` | app-хост | образ приложения | `internal` (см. оговорку) | 1b (на staging — с SP-02 в 1a) | `netscope worker --role measure`: очередь `measure-globalping`, опрос, ledger, синхронизация бюджета провайдера. **Единственная роль с ключами провайдеров** |
| `egress-proxy` | app-хост | Squid, образ из репозитория | доступ из всех сетей приложения | 1a | Forward-proxy, `CONNECT`-allowlist по роли (окончательный выбор, S5-31), журнал |
| `cloudflared` | app-хост | официальный образ, пин по digest | `kamal` | 1a | Tunnel до `kamal-proxy`; ingress `ssh://` к app-хосту и по приватной сети к data-хосту (S5-70) |
| `kamal-proxy` | app-хост | образ Kamal | `kamal` | 1a | Health check → переключение → дренирование `[V]` |
| `alloy` | оба хоста | Grafana Alloy, пин по digest | `kamal` / сеть data-хоста | 1a | OTLP-приёмник, логи, метрики; маскирование IP |
| `postgres` (+ pgBackRest) | data-хост | кастомный образ PG (приватный, GHCR) | сеть хоста, привязка к приватному IP | 1a | Один контейнер: PG 18, PostGIS 3.7, `pg_trgm`, `btree_gist` (contrib), pgBackRest в том же образе; бэкапы запускают таймеры хоста через `docker exec` (S5-70) |
| `valkey`, `stream`, `martin`, `rpki-rp` | — | — | — | по триггеру / Phase 2; `rpki-rp` — нет в MVP (S5-31) | Не разворачиваются |

**Оговорка по сети `internal`.** ADF требует отдельную docker-сеть для `worker-measure` (D-02). Kamal 2.12 допускает `network:` для accessories `[V]` (https://kamal-deploy.org/docs/configuration/accessories/), для ролей сервиса такой настройки в найденной документации нет `[U]`. Порядок: SP-11 проверяет, можно ли присоединить роль к своей сети. Если нет — `worker-measure` разворачивается как accessory с `network: internal` и командой из того же образа; CI после `kamal deploy` выполняет `kamal accessory reboot measure` с тем же тегом. Изоляция секретов (ключи только в env роли) от этого не зависит.

### 3.2. Бюджет ресурсов app-хоста (64 ГБ) `[E]`

Лимиты — уточнение Stage 5 (D-02 требует `mem_limit`, `cpus`, `oom_score_adj` на каждый контейнер, значения не даны). Состав таблицы — единый список контейнеров раздела 3.1 (без `rpki-rp`; S6-07, 16 §4.6). Калибруются в SP-03 (ingest) и SP-04 (`api`).

| Контейнер | `mem_limit` | `cpus` (потолок) | `oom_score_adj` | Основание |
|---|---|---|---|---|
| `api` | 2,0 ГБ | 2,0 | −500 | Модель 16 §4.3: 3 × (база + L1 ≤ 230 МБ) + 3 × G + G, где G — граф процесса, а +G — второй граф у одного процесса во время подмены со сдвигом. При G = 300 МБ (потолок D-07, условие №22): 3 × 230 + 4 × 300 ≈ 1,9 ГБ → `mem_limit` ≈ 2 ГБ `[E]`. Граф — rustworkx ≈ 20–80 МБ `[E]` или компактный CSR; выбор по RSS в SP-03 (PoC-3) |
| `worker-ingest` | 2,5 ГБ | 2,0 | +500 | Парсер bgpkit-parser; пик RAM парсинга `[U]`, замер SP-03. Убивается первым |
| `worker-measure` | 0,5 ГБ | 0,5 | 0 | I/O-нагрузка, ≈ 0,1 задачи/с |
| `egress-proxy` | 0,25 ГБ | 0,25 | 0 | Squid без кеша |
| `cloudflared` | 0,15 ГБ | 0,25 | 0 | — |
| `kamal-proxy` | 0,15 ГБ | — | 0 | Запуск вне `options` ролей, предел через настройку прокси `[U]` |
| `alloy` | 0,5 ГБ | 0,5 | 0 | — |
| ОС, Docker, кеш страниц | ≈ 0,6 ГБ | — | — | — |

Расчёт:
- **Стационарно, все контейнеры на своих лимитах:** 2,0 + 2,5 + 0,5 + 0,25 + 0,15 + 0,15 + 0,5 + 0,6 = **6,65 ГБ ≈ 10%** от 64 ГБ. Это худший случай; фактический RSS ниже, потому что `worker-ingest` большую часть суток простаивает. Остальная память — кеш страниц ОС и запас роста; лимиты остаются защитой от утечек и калибруются в SP-03 и SP-04.
- **Триггер выноса ingest (условие №18):** RSS app-хоста > 75% = 48 ГБ — в MVP недостижим; на практике срабатывают остальные ветви условия (p95 `api` в окно ingest > 1,5× нормы; топологический набор > 2 ч). Измеряется как устойчивое значение (> 15 мин) вне окна деплоя `[E]`. Срабатывание — вынос `worker-ingest` на отдельный хост через ADR.
- **Во время rolling deploy `api`:** kamal-proxy поднимает новый контейнер, пока старый жив `[V]`. Память `api` удваивается: 2 × 2,0 = 4,0 ГБ. Худший случай: 6,65 + 2,0 = 8,65 ГБ ≈ 14% от 64 ГБ. Удвоение `api` при деплое не входит в измерение №18 (замечание 19.5; 16). **Выкатка не допускается в окна ingest** (раздел 7.4) — по причине потери прогресса сборки, а не памяти.
- **Сумма `cpus`** (2,0 + 2,0 + 0,5 + 0,25 + 0,25 + 0,5 = 5,5) ниже 8 ядер (16 потоков) AX42: передоподписки нет. Приоритет — `--cpu-shares`: `api` 1024, остальные 256–512 `[E]`.
- **Диск** `[E]`: 2 × 512 ГБ NVMe; для данных приложения — RAID 1 ≈ 512 ГБ полезных (решение при bootstrap `[U]`). ОС и образы ≈ 15 ГБ; рабочий каталог ingest ≈ до 40 ГБ (скачанные MRT за цикл; MRT-кеш 20–90 ГБ живёт в Hetzner Object Storage, на диске только текущий цикл); сборка PMTiles ≈ 10–20 ГБ; логи Docker ≈ 5 ГБ. Алерт на свободное место в рабочем каталоге ingest: ticket < 25%, page < 15% (D-02, §8.1).

### 3.3. Ресурсы data-хоста (64 ГБ, 2 × 512 ГБ NVMe) `[E]`

| Параметр PG | Значение | Основание |
|---|---|---|
| `shared_buffers` | 16 ГБ | 25% RAM; настройка — первая ветвь при невыполнении критерия G0-10 в окне сборки (раздел 3.3, «Ёмкость и риск») |
| `effective_cache_size` | 44 ГБ | Остаток под кеш страниц за вычетом `shared_buffers`, ОС и сборки |
| `work_mem` | 16 МБ | Пул `api` ≤ 10 соединений на процесс (16 §4.1); повышается локально для сборки |
| `maintenance_work_mem` | 1 ГБ; на сборку индексов RIB-вида — до 2 ГБ локально | `CREATE INDEX` по `rib_prefix_v{N}` (GiST `inet_ops`) |
| `max_connections` | 100 или 150 | Значение — из таблицы бюджета соединений 16 §4.1 (FOP-26), где учтён пик rolling deploy; пул `api` ≤ 10 на процесс. Пулера нет: `LISTEN/NOTIFY` и воркеры procrastinate подключаются напрямую (D-04, BACKEND-12); transaction-pooling запрещён |
| `wal_level`, `archive_mode` | `replica`, `on` | pgBackRest |
| `archive_timeout` | 60 с | RPO ≤ 15 мин (D-15) |
| `wal_compression` | `zstd` `[E]` | Меньше трафик в repo |
| `max_wal_size` | 8 ГБ | RIB-вид UNLOGGED не пишет WAL (D-26) |
| `idle_in_transaction_session_timeout` | 60 с | Защита от зависших транзакций |
| `lock_timeout`, `statement_timeout` | задаются на роль: `ns_migrator` — `lock_timeout = 5s`; `ns_api` — `statement_timeout = 5s` `[E]` (имена ролей — по 06 §16) | D-25, p95 ≤ 500 мс |
| `jit` | off `[E]` | Короткие запросы |
| `shared_preload_libraries` | `pg_stat_statements`, `auto_explain` | Медленные PostGIS-запросы (`stage2/devops.md` §3.6) |
| Расширения PG | PostGIS, `pg_trgm`, `btree_gist` | `btree_gist` — только для `bigint`/`int` и диапазонов (EXCLUDE по `prefix_id`, 06 §8.2); по `inet`/`cidr` запрещён (блокер `pg_upgrade`, S5-26) |
| Контрольные суммы страниц | включены; PG 18 включает их по умолчанию в `initdb` `[S]` | Нужны для `checksum-page` pgBackRest |
| Прослушивание | только приватный IP data-хоста; `hostssl` + `scram-sha-256`; `pg_hba` по роли и CIDR | D-15 |
| `oom_score_adj` контейнера PG | −900 | Защищает единственное хранилище |

**Ёмкость и риск.** Постоянные данные за 5 лет — ≈ 20–35 ГБ; RIB-вид — ≈ 7–8 ГБ на версию и до двух версий одновременно (≈ 16 ГБ); сборка требует временного места ≈ 1× версия `[E]`. Диска достаточно с большим запасом; алерт на диск — 75% ticket, 85% page (Stage 2). **RAM 64 ГБ вмещает обе версии RIB-вида (≈ 16 ГБ) вместе с `shared_buffers` 16 ГБ и кешем страниц**; вторая версия нужна ≥ 10 мин для закреплённых запросов (D-26). Критерий G0-10 «p95 БД-части логического маршрута ≤ 50 мс в окне сборки новой RIB-версии — при двух версиях одновременно и нагрузке по профилю SP-04» меряет SP-03 на prod-хостах AX42; единый текст — ADF §7.1 и 12 §5.4. RAM data-хоста подтверждается в SP-11. Если критерий не выполнен, по порядку: настройка `shared_buffers` и окна сборки вне пика → ступени D-26 (сократить набор → (peer, origin AS) → горячий индекс в памяти). Ветка «data-VM следующего класса с 32 ГБ» (условие №38) снята (S6-01): на AX42 уже 64 ГБ.

## 4. Сеть, периметр и egress

### 4.1. Путь запроса пользователя

1. Браузер → Cloudflare (DNS, WAF, CDN). WAF и правила L0 — слой лимитов L0 (§8.3 ADF).
2. Статика SPA — Cloudflare Pages. Тайлы — Worker и R2 на **отдельном домене тайлов** `tiles.<domain>`: purge по URL не должен затрагивать остальную зону (DEVOPS-2). Манифест `current.json` SPA читает из R2 через CDN (раздел 4.7).
3. На единый origin `app.<domain>` Cloudflare маршрутизирует **ровно** `/v1/*`, `/auth/*`, `/readyz`, `/health/data` (S5-52); остальное идёт на Pages. `/healthz`, `/metrics` и admin-пути наружу не маршрутизируются. `/readyz` и `/health/data` отдают минимальный JSON без внутренних деталей и ограничены слоем лимитов L0. Маршрутизация (FR-15(б)) — раздел 4.2.
4. Cloudflare Tunnel (исходящее соединение `cloudflared` → Cloudflare) → `kamal-proxy` → `api`. **Входящих портов на хостах нет** (D-15): nftables и Robot Firewall `[U]`.
5. Запасной вариант: Authenticated Origin Pulls + allowlist адресов Cloudflare с автообновлением (cron + nftables) и публикация 443. Включается по RB-12 при недоступности Tunnel.

### 4.2. Единый origin и маршрутизация (FR-15(б)) — уточнение Stage 5; закрытие origin выбрано (S6-24)

**Требования.**
- Один origin `app.<domain>` для SPA и API (D-18): cookie `__Host-` с `SameSite=Lax` не требует CORS и действует только на одном хосте.
- Правило покрывает ровно четыре пути: `/v1/*`, `/auth/*`, `/readyz`, `/health/data` (S5-52; замечание 6 документа 07). Всё остальное идёт на Pages; `/healthz`, `/metrics` и admin наружу не маршрутизируются.
- Origin-hostname Tunnel не должен быть доступен напрямую: запрос в обход Worker и Access не допускается.

**Варианты маршрутизации (выбор SP-04, SP-11 `[U]`).**

| Вариант | Как работает | Плюсы | Минусы и неизвестное |
|---|---|---|---|
| **A. Worker-маршрутизатор на `app.<domain>/*`** (предпочтительный) | Worker проксирует четыре перечисленных пути на Tunnel-hostname, остальное отдаёт из Pages | Один механизм для всего; Worker уже есть в составе (PMTiles, $5); путь `/readyz` проходит ту же цепочку, что и пользователи | Цена по запросам: ≈ 4–6 млн запросов/мес `[E]`. Включённые 10 млн запросов и 30 млн CPU-мс общие на аккаунт для всех Worker'ов `[V]` (https://developers.cloudflare.com/workers/platform/pricing/). Worker basemap уже даёт ≈ 13,5 млн/мес (16 §4.4), сверх включённого ≈ 7 млн × $0,30 ≈ $2–3/мес; дополнительная задержка ≈ единицы мс `[E]` |
| **B. Pages Functions** (`_worker.js`) | То же внутри Pages | Нет отдельного Worker | Привязка к проекту Pages; поведение с `Set-Cookie` и SSE — проверка `[U]` |

**Закрытие origin-hostname и IP клиента (S6-24, механизм выбран, `[U]` снят).** Tunnel-hostname находится **в той же зоне**, что `app.<domain>`: в same-zone подзапросах Worker `CF-Connecting-IP` равен IP клиента `[V]`; cross-zone запрещён (там виден адрес Worker `[V]`). Worker не меняет `x-real-ip` и `CF-Connecting-IP`; `X-Forwarded-For` клиента игнорируется. Tunnel-hostname закрыт **секретным заголовком Worker**: правило WAF плюс middleware `api`; значение — в секретах Worker и в SOPS, ротация раз в квартал (раздел 10.3). Cloudflare Access с service token для Worker — не выбран.

**Проверка в SP-04 и SP-11:** IP в `api` равен реальному IP клиента, подмена заголовков (`X-Forwarded-For`, `CF-Connecting-IP`) не работает, запрос к origin-hostname без секрета получает отказ; `Set-Cookie: __Host-…` проходит маршрутизатор без потерь атрибутов; SSE идёт без буферизации; `Cache-Control: private, no-store` не перезаписывается.

### 4.3. Закрытая бета 1a (FR-9) — уточнение Stage 5

| Механизм | Как | Когда выбирать |
|---|---|---|
| **Cloudflare Access с allowlist e-mail** (по умолчанию) | Политика на `app.<domain>`; бесплатный план ≈ до 50 пользователей `[S]` | Тестеров ≤ 50 |
| Инвайт-коды | Реализуются в `api` (BC10) | Тестеров > 50 или пользователям нужен вход без Access |

Исключения для внешнего пробника: пути `/readyz` и `/health/data` получают политику Bypass (в ответах нет деталей, 07 §«Health») `[E]`. Закрытая бета действует до публичного атласа в конце 1a (S6-37); при выходе в публичный атлас Access снимается с публичных путей (раздел 8.4). Запись в реестр субпроцессоров: Cloudflare Access (замечание 19.6).

### 4.4. Приватная сеть и периметр хостов

| Элемент | Решение |
|---|---|
| Приватная сеть | Приватная сеть между двумя AX42 одного парка: vSwitch Hetzner `[U]` или WireGuard (S6-01); адресация `10.20.0.0/24` `[E]`: app-хост `10.20.0.10`, data-хост `10.20.0.20`. PG слушает только приватный IP |
| TLS к PG | Включён; приватный CA, сертификат сервера и клиентские проверки `sslmode=verify-full`; ротация раз в год `[E]` |
| Периметр хоста | nftables на каждом хосте (входящих правил нет, кроме ICMP при необходимости и приватной сети); исходящие — по разделу 4.6; Hetzner Robot Firewall — дополнительный слой `[U]`. Cloud Firewall (Hetzner Cloud) не применяется |
| SSH (S5-70, частично) | Через **Cloudflare Access по уже существующему Tunnel**: ingress `ssh://` к app-хосту и по приватной сети к data-хосту. Входящих портов и нового субподрядчика нет. `sshd` слушает только loopback и приватный интерфейс; парольный вход выключен; ключи пользователей — только ed25519; `deploy` — отдельный пользователь. Kamal использует `ssh.proxy_command` с `cloudflared access ssh --hostname %h` `[V]` (опция Kamal), CI — service token Access (раздел 9.4). Тариф Zero Trust `[U]` проверяется в SP-11 |
| Overlay-сеть | **Нет** (S6-12: Tailscale как основной путь не действует). Запасная ветка — Tailscale (условие №40): эфемерные узлы CI по OAuth-клиенту и тегам, ACL «`tag:ci` → tcp/22 на app-хост»; **Tailscale Personal запрещён условиями — только платный тариф**; запасной вариант второго порядка — WireGuard-хаб на app-хосте (входящий UDP 51820) |
| Доверие к `CF-Connecting-IP` (S6-24) | Единственный путь на origin — Tunnel; Tunnel-hostname в той же зоне, что `app.<domain>`, поэтому в подзапросах Worker заголовок равен IP клиента `[V]`; Worker его не меняет; `X-Forwarded-For` клиента игнорируется; запрос без секретного заголовка Worker отклоняется (раздел 4.2). В запасном режиме AOP — только от адресов Cloudflare |
| Обновления ОС | `unattended-upgrades` для security-обновлений; перезагрузка — по окну `[E]` |
| Docker | `log-driver json-file` (`max-size 10m`, `max-file 5`), `live-restore`, без монтирования `docker.sock` в приложения; Alloy получает данные Docker API через read-only proxy сокета `[U]` |
| Контейнеры | non-root, `read_only`, `cap_drop: ALL`, `no-new-privileges`, `tmpfs` для `/tmp` (§8.3 ADF) |

*Реализация шага 2 (2026-12-19, один сервер — 17 §4):* хост настраивает `scripts/server-setup.sh`: ufw (входящие — только SSH), вход только по ключам, `unattended-upgrades` без автоматической перезагрузки. `live-restore` не включается: при перезагрузке хоста с ним контейнеры останавливает не Docker, и PostgreSQL может не закрыться чисто — тогда UNLOGGED RIB-вид теряется (D-26); вместо него `shutdown-timeout` 150 с. SSH через Cloudflare Access не настроен — решение за владельцем. Порядок — [runbook](../runbooks/server.md).

### 4.5. Egress-proxy: Squid (выбор делегирован D-15; окончательный, ратифицировано S6-06 (10.16))

**Правило egress (S5-31).**
1. Ни один контейнер не выходит в интернет напрямую; nftables отбрасывает всё, кроме п. 2–3.
2. Все HTTP(S)-вызовы наружу любой роли идут через egress-proxy Squid с allowlist доменов на роль (ACL по исходной docker-сети). К источникам данных ходит только `worker-ingest`, к провайдерам измерений — только `worker-measure`. Платформенные вызовы делает та роль, которой они нужны: `api` — OIDC token endpoints, Turnstile siteverify, один DoH-резолвер (FR-7), Sentry; `worker-*` — Sentry, Healthchecks, R2 и Hetzner Object Storage по S3 API; `alloy` — Grafana Cloud. Загрузка PMTiles и MRT-кеша — тоже через egress-proxy.
3. Поимённые не-HTTP исключения, закреплённые адресами: `cloudflared` — tcp/udp 7844 к диапазонам Cloudflare; `postgres`/pgBackRest — 443 к двум S3-endpoint'ам (если pgBackRest поддерживает proxy — тоже через proxy, 11.2 №36).
4. Хост (apt, GHCR) — вне контейнеров.

Новое исключение — только через ADR; `egress-test` в CI (раздел 4.6).

**Выбор: Squid.** tinyproxy фильтрует по списку доменов и режиму `FilterDefaultDeny`, но список один на процесс (`Filter` — один файл) `[V]` (https://github.com/tinyproxy/tinyproxy, `etc/tinyproxy.conf.in`). Раздельные allowlist'ы по роли потребовали бы по экземпляру на роль. Squid позволяет `acl`-правила (`src`, `proxy_auth`, `dstdomain`) и `http_access allow|deny` в одном экземпляре; правило `http_access deny CONNECT !SSL_ports` входит в рекомендованный минимум `[V]` (http://www.squid-cache.org/Doc/config/http_access/). Squid используется без кеширования и без SSL-bump.

**Принципы.**
1. Роль приложения идентифицируется **исходной docker-сетью** (ACL `src` по подсети сети роли, S5-31). Если Kamal не позволит разнести роли по сетям (раздел 3.1, оговорка `[U]`), роль идентифицируется **учётными данными прокси**: `HTTPS_PROXY=http://<роль>:<секрет>@egress-proxy:3128`, секрет — свой у каждой роли, в SOPS (замечание 19.12).
2. Разрешён только `CONNECT` на порт 443 к доменам из файла роли. Простой HTTP и другие порты запрещены. **Источники только по HTTPS**: FTP через Squid не поддерживается; RIR stats берутся с HTTPS-зеркал `[U]` (раздел 20, вопрос 5).
3. Перед правилами `allow` стоят `deny` на **полный IPv4 deny-список и IPv6 allowlist из 11 §4.4**: защита от SSRF и DNS rebinding (проверка идёт по разрешённому адресу). IPv4: в частности 0.0.0.0/8, 10.0.0.0/8, 100.64.0.0/10, 127.0.0.0/8, 169.254.0.0/16 (метаданные облака), 172.16.0.0/12, 192.0.0.0/24, 192.168.0.0/16, 198.18.0.0/15, документационные и multicast-диапазоны и приватная сеть `10.20.0.0/24`. IPv6: разрешено только внутри 2000::/3; всё вне него (::1, ::, ::ffff:0:0/96, 64:ff9b::/96, fc00::/7, fe80::/10, ff00::/8) отбрасывается, а также вычитаются 2001::/23, 2001:db8::/32, 3fff::/20, 2002::/16. Файл ACL **генерируется из того же реестра** (`target_policy_range`), что и TargetPolicy; синтаксис IPv6 ACL проверяется на версии Squid в SP-11 `[U]`.
4. Журнал: роль, домен, байты, результат; уходит в Loki через Alloy. Алерт на всплеск отказов.
5. Образ Squid собирается в CI из Dockerfile репозитория, версия закреплена по digest.

**Эскиз `squid.conf`** (`[V]` синтаксис ACL по документации Squid; домены и IPv6-ACL — `[U]` до SP-01, SP-03 и SP-11):

```text
http_port 3128
cache deny all
via off
forwarded_for delete

acl SSL_ports port 443
# Полный IPv4 deny-список; файл генерируется из реестра target_policy_range (11 §4.4)
acl to_private_v4 dst 0.0.0.0/8 10.0.0.0/8 100.64.0.0/10 127.0.0.0/8 169.254.0.0/16 172.16.0.0/12
acl to_private_v4 dst 192.0.0.0/24 192.0.2.0/24 192.168.0.0/16 198.18.0.0/15 198.51.100.0/24 203.0.113.0/24
acl to_private_v4 dst 224.0.0.0/4 240.0.0.0/4
# IPv6: только 2000::/3 минус специальные блоки; синтаксис выбора семейства [U], SP-11
acl to_v6 dst ipv6
acl v6_global dst 2000::/3
acl v6_special dst 2001::/23 2001:db8::/32 3fff::/20 2002::/16

# Роль — по исходной docker-сети (при невозможности — proxy_auth по роли)
acl n_api     src 172.30.1.0/24
acl n_ingest  src 172.30.2.0/24
acl n_measure src 172.30.3.0/24
acl n_alloy   src 172.30.4.0/24
acl d_api     dstdomain "/etc/squid/allow/api.txt"
acl d_ingest  dstdomain "/etc/squid/allow/ingest.txt"
acl d_measure dstdomain "/etc/squid/allow/measure.txt"
acl d_alloy   dstdomain "/etc/squid/allow/alloy.txt"

http_access deny !SSL_ports
http_access deny to_private_v4
http_access deny to_v6 !v6_global
http_access deny v6_special
http_access allow CONNECT n_api     d_api
http_access allow CONNECT n_ingest  d_ingest
http_access allow CONNECT n_measure d_measure
http_access allow CONNECT n_alloy   d_alloy
http_access deny all
```

**Allowlist по ролям** (источник — матрица §8.3 документа 05; точные имена хостов — `[U]`, сверяются в SP-01 и SP-03 и хранятся в `infra/kamal/squid/allow/*.txt` под ревью владельца безопасности):

| Роль | Направления | Примеры доменов `[U]` |
|---|---|---|
| `api` | OIDC token endpoints (GitHub, Google), Turnstile siteverify, один DoH-резолвер (FR-7), Sentry | `github.com`, `api.github.com`, `accounts.google.com`, `oauth2.googleapis.com`, `challenges.cloudflare.com`, `*.ingest.sentry.io` |
| `ingest` | RIS и RouteViews MRT, BGPKIT Broker, каталоги, RIR stats и RDAP, iptoasn, IX-F, **архив RIPE NCC со снимками VRP** (`ftp.ripe.net`), R2 и Hetzner Object Storage (S3 API), второй провайдер (S3), Cloudflare API (purge), Healthchecks, Sentry; PeeringDB — только для `qa_pdb` при выполненном условии C-07′ | `data.ris.ripe.net`, `archive.routeviews.org`, `api.bgpkit.com`, `iptoasn.com`, `api.ixpdb.net`, `ftp.ripe.net`, `rdap.org`, `<acct>.r2.cloudflarestorage.com`, `<loc>.your-objectstorage.com`, `s3.<region>.backblazeb2.com`, `api.cloudflare.com`, `hc-ping.com` |
| `measure` | Globalping API; Healthchecks, Sentry | `api.globalping.io` `[V]`, `hc-ping.com` |
| `alloy` | Grafana Cloud (метрики, логи, трейсы) | `*.grafana.net` `[S]` |

**VRP (S5-31, S5-63).** Роли `rpki-rp` в MVP нет. `worker-ingest` раз в сутки скачивает через egress-proxy снимок VRP всех 5 TAL из архива RIPE NCC (`ftp.ripe.net/rpki/<tal>.tal/YYYY/MM/DD/roas.csv.xz` или `output.json.xz`, проверка `.sha256` `[V]`) в `routing.rpki_vrp`. ROV показывается «по снимку VRP на дату D». Условия архива и ARIN RPA проверяются в SP-01 `[U]` (03 §5.10).

**Ветка условия №36** (архив RIPE NCC не подходит): Routinator **только по RRDP** (`--disable-rsync`) и через egress-proxy (`--rrdp-proxy` `[V]`) с ACL роли «`CONNECT :443` к любому домену с журналом»; +0,75 ГБ RAM; прямого выхода нет и в ветке.

### 4.6. Политика исключений и принудительное исполнение

Правило egress — раздел 4.5 (п. 1–4). Исключения (не-HTTP, закреплённые адресами) перечислены поимённо; роль `rpki-rp` и сеть `rpki` в MVP не создаются (S5-31):

| Агент | Почему не через Squid | Как ограничен |
|---|---|---|
| `cloudflared` | Протокол Tunnel не HTTP-прокси (порт 7844 `[S]`) | Исходящий tcp/udp 7844 только на опубликованные диапазоны Cloudflare (https://www.cloudflare.com/ips/), набор адресов обновляется по расписанию |
| `postgres` на data-хосте (pgBackRest) | Нужен прямой S3 к repo1 и repo2; поддержка HTTP-прокси в pgBackRest `[U]` (11.2 №36) | Исходящий tcp/443 только на адреса двух endpoint'ов (множества `nft` обновляются раз в 15 мин по DNS-именам); если pgBackRest поддерживает proxy — идёт через proxy |
| Хост (apt, `kamal`-pull образов из GHCR) | Обслуживание ОС, вне контейнеров | Исходящий 443 к зеркалам ОС, `ghcr.io`, `*.githubusercontent.com` `[S]`; окно — по расписанию обслуживания |

**Принудительное исполнение** (`[E]`, детали — SP-11): правило на хосте (nftables, цепочка `DOCKER-USER` или `forward`) отбрасывает трафик docker-сетей наружу, кроме tcp/3128 к `egress-proxy`, tcp/5432 к data-хосту и перечисленных исключений; Squid выходит наружу как отдельный источник. **Автоматическая проверка (`egress-test`):** из контейнера каждой роли пробуются — запрещённый домен, прямой IP, `169.254.169.254`, `100.64.0.1`, `198.18.0.1`, `[::1]`, `[fc00::1]`, `[::ffff:169.254.169.254]`, приватный адрес data-хоста. Любой успех — отказ релиза. Тест запускается в CI на staging и еженедельно на prod (RB-16). Новое исключение — только через ADR.

### 4.7. Заголовки кеширования и конфигурация Cloudflare (S5-30, FOP-10)

**Схема для API** (классы и значения — 07 §6.1; здесь не дублируются). CDN-TTL задаётся **только** в `Cloudflare-CDN-Cache-Control`: публичные GET — `max-age=60–300, stale-while-revalidate=60, stale-if-error=14400`; браузеру — `Cache-Control: public, max-age=0` и сильный ETag. **`s-maxage` не используется нигде**: на Cloudflare он отключает SWR и `stale-if-error` `[V]`. Контрактный тест: ни один ответ не содержит `s-maxage` (раздел 9.2).

**Конфигурация Cloudflare:**
1. **Always Online выключен** — по той же причине `[V]`.
2. **Cache Rules «eligible for cache»** для публичных `/v1/*` GET (без правила Cloudflare не кеширует ответы без расширения статического файла).
3. **Browser Cache TTL — respect origin**.
4. `stale-if-error` ≤ 4 ч — не дольше SLA снятия тайлов, поэтому при простое origin отзыв не требует purge API-ответов.
5. Поведение при падении Tunnel и сохранение ETag при сжатии проверяет SP-04 (11.2 №34); результат — в реестр U-фактов.

**Заголовки не-API (FOP-10):**

| Ресурс | `Cache-Control` | Основание |
|---|---|---|
| `current.json` (R2, через CDN) | `public, max-age=60, stale-while-revalidate=60, stale-if-error=14400` | ADF §2.4 п. 1 (S5-32); карта работает без origin |
| Объекты PMTiles в R2 с версией в имени (`id@version`, D-08; 09 §5.3) | `public, max-age=31536000, immutable` в метаданных объекта `[E]` | Имя меняется при смене содержимого |
| Ответы Worker basemap (путь с версией) | Тот же заголовок, выставленный Worker **явно до `cache.put`** | Без `Cache-Control` Cache API применяет Edge TTL по умолчанию `[V]` (https://developers.cloudflare.com/workers/runtime-apis/cache/), и hit ratio G0-4 будет занижен |
| Статика SPA на Pages (`_headers`) | Ассеты с хешем — `public, max-age=31536000, immutable`; `index.html` — `no-cache` `[E]` | Атомарное обновление SPA |
| API | По 07 §6 и S5-30 | Не дублируется |

*Реализация шага 2 (2026-12-19):* без Worker — подложка z7 (38 МБ с 2026-12-22, раньше 191) меньше предела кеша 512 МБ, файлы отдаёт R2 через поддомен с правилом кеша; заголовки из таблицы ставит `docker/tiles-sync` при выгрузке. Настройка и отзыв — [runbook](../runbooks/tiles.md).

**Отзыв и `immutable`.** Отзыв тайлов (D-29, RB-07) опирается на исключение класса из `current.json`, удаление объекта из R2 и purge по URL, а не на истечение TTL; поэтому `immutable` допустим **только при версии в имени**. Проверка заголовков — SP-04 (G0-4).

## 5. Образы и сборка (Docker)

### 5.1. Состав образов

| Образ | Что внутри | Где собирается | Пин |
|---|---|---|---|
| `netscope-app` | Python 3.14 (запасной — 3.13), зависимости, entrypoint `netscope api / worker / migrate`. Builder-стадия: компилятор C для `pytricia`; runtime-образ — дистрибутив с glibc ≥ 2.38 | GitHub Actions, multi-stage, `linux/amd64` | digest в GHCR |
| `netscope-postgres` | PG 18, PostGIS 3.7.x (запасной — 3.6.x), `pg_trgm`, `btree_gist` (contrib), pgBackRest 2.60.x | GitHub Actions | digest в GHCR (D-25); **приватный** |
| `netscope-squid` | Squid + конфигурация | GitHub Actions | digest |
| Сторонние | `cloudflared`, `alloy`, `kamal-proxy` | Берутся из официальных реестров | digest (Renovate обновляет) |

**Базовый образ приложения (S5-24).** pybgpkit-parser 0.25.0 публикует wheel `manylinux_2_38` и требует glibc ≥ 2.38 `[V]` (04 §11 п. 1; замечание 11.1 документа 04). Debian 12 (glibc 2.36) **не подходит**; берётся Debian 13 (glibc 2.41 `[E]`, проверить на образе) или другой дистрибутив с glibc ≥ 2.38 — в runtime-образе. `pytricia` 1.3.0 собирается **из sdist в builder-стадии** (нужны компилятор C и заголовки); в финальный образ копируется результат. **Условие пересмотра №15:** на Python 3.13 переходим, только если сборка или импорт под 3.14 падают в SP-11; само отсутствие wheel условием не является. Проверка glibc, импорта `pybgpkit-parser`, `rustworkx` (если выбран) и `pytricia` — SP-11 №3.

**Кастомный образ PG.** Официальные образы PostGIS могут отставать от 3.7 `[U]` (D-25). Сборка: `postgres:18` (Debian 13) + пакет PostGIS из PGDG + `pgbackrest`; версии пакетов фиксируются; сборка проходит тест `CREATE EXTENSION postgis`, `postgis_full_version()`, проверку `pg_trgm` и `btree_gist`, а также запрета неподходящих индексов: **`btree_gist` разрешён только для `bigint`/`int` и диапазонов, никогда по `inet` и `cidr`** (блокер `pg_upgrade` в PG 19 `[V]`, замечание 11.3 документа 04). Интервальные таблицы ключуются суррогатным `prefix_id bigint`, а не `cidr`; ограничения `EXCLUDE (prefix_id =, origin_asn =, valid &&)` для `prefix_origin` и `(asn_a =, asn_b =, valid &&)` для `as_adjacency` — 06 §8.2 (S5-26). Совместимость PG 18 + PostGIS 3.7 + образа — `[U]`, SP-11 (11.2 №15; при провале — PostGIS 3.6.x, условие №14). pgBackRest входит в образ PG, потому что `archive_command` исполняется процессом PG: отдельного контейнера «pgbackrest» не существует (замечание 19.10).

**Лицензии и публикация образа (S5-27).** В реестр лицензий зависимостей и SBOM внесены PostGIS (GPL-2.0-or-later `[V]`, 04 замечание 11.4), GEOS (LGPL-2.1) и PROJ (MIT). Кастомный образ PG (вместе с pgBackRest) хранится в GHCR как **приватный**. Публикация образа или поставка on-prem (Phase 3) — только через ADR с выполнением условий GPL (вопрос 20.7; 14, D-03 и D-25).

### 5.2. Ограничения контейнеров

| Мера | Значение |
|---|---|
| Пользователь | non-root (UID 10001 `[E]`) |
| Файловая система | `read_only: true`, записываемые `tmpfs` для `/tmp`; рабочий каталог ingest — именованный том |
| Capabilities | `cap_drop: ALL` |
| `no-new-privileges` | включён |
| Healthcheck | `api`: `/healthz` внутренний; `kamal-proxy` проверяет `/readyz` |
| Лимиты | `mem_limit`, `cpus`, `oom_score_adj` — раздел 3.2 |
| Разбор MRT и дампов | лимиты размера, времени и памяти (cgroup); memory-safe парсер на Rust (§8.3 ADF) |
| Корень обновлений | образ меняется только новым тегом по digest; `latest` не используется |

### 5.3. Dev-окружение

Dev-окружение — `docker compose` (Compose — только dev; staging и prod — Kamal 2). В репозитории: `postgres` (тот же кастомный образ), `api`, `worker-ingest`, `worker-measure`, S3-совместимая заглушка (например `rclone serve s3` `[U]`), Squid с «разрешить всё» (профиль `dev`). Данные — синтетические фикстуры; **реальные записи PeeringDB в репозиторий и в dev не попадают** (R2-3). Globalping — отдельный dev-ключ или заглушка контрактных тестов.

**Apple Silicon (FOP-18).** У pybgpkit-parser 0.25.0 Linux-wheel есть только `manylinux_2_38_x86_64` (ещё macOS x86_64/arm64, win_amd64 и sdist); aarch64 и musllinux нет `[V]` (PyPI, 2026-12-15). Поэтому на Apple Silicon `docker compose` запускает образ приложения с `platform: linux/amd64` — тот же образ, что в CI (раздел 9.1). Запасной путь — сборка из sdist с Rust-toolchain в builder-стадии arm64. Нативный venv на macOS берёт macOS-wheel. Базовый образ — раздел 5.1 (Debian 13, glibc ≥ 2.38).

## 6. Воркеры procrastinate и периодика

### 6.1. Роли и процессы

| Роль | Процессы внутри контейнера | Очереди | Параллелизм | Подключение к PG |
|---|---|---|---|---|
| `worker-ingest` | `heavy` | `ingest`, `tiles` | `concurrency = 1` (D-02) | напрямую, роль `ns_ingest` |
| `worker-ingest` | `light` | `compute`, `default` | 2 `[E]` | напрямую |
| `worker-measure` | один | `measure-globalping` | 8 `[E]` (I/O) | напрямую, роль `ns_measure` |

- Процессы `heavy` и `light` запускает entrypoint роли (tini и простой супервизор); сбой дочернего процесса не убивает контейнер. Предел памяти — общий на контейнер (раздел 3.2). Поэтому OOM-kill по cgroup затрагивает самый крупный процесс — как правило `heavy`.
- **Прямое подключение обязательно.** Слушатели `LISTEN/NOTIFY` и воркеры не работают через transaction-pooling (D-04, BACKEND-12). Пулер в архитектуре отсутствует.
- **Периодику регистрирует `worker-ingest`** (роли `scheduler` нет); задачи дедуплицируются между воркерами `[V]` (D-02). **Очереди `compute` и `default` исполняет `worker-ingest`** (S5-36): `compute` — пересчёт эффективной политики и lineage, эпохи watchlist, агрегаты счётчиков, обнуление связи «пользователь — измерение» по сроку; `default` — housekeeping. Синхронизацию бюджета провайдера (очередь `measure-globalping`, `GET /v1/limits`) регистрирует тот же регистратор, а исполняет `worker-measure`, потому что ключ есть только у неё (документ 05, §5.1).
- **Периодика измерительного контура** (в том числе `GET /v1/limits`) регистрируется **только при включённом флаге конфигурации окружения**; флаг включается вместе с развёртыванием `worker-measure`: на staging — с SP-02 в 1a, в prod — в 1b (S6-37). Без флага очередь `measure-globalping` копила бы ≈ 288 задач в сутки без потребителя, и после включения они исполнялись бы устаревшими. Новая задача не ставится, пока предыдущая в очереди (`queueing_lock` procrastinate `[U]`, синтаксис — SP-11). Исполнитель — `worker-measure` (ADF D-04, R4).
- **При старте `worker-ingest` и раз в 10 мин** выполняется сверка реестра `rib_version` с данными (раздел 11.6): версия `published` без данных → `lost` и задача пересборки из MRT-кеша; незавершённая сборка (`building`) удаляется (S5-62, S5-70 п. 5).
- Задачи идемпотентны: `run(source, partition_key)`, состояние — `ingest_run` + `pg_advisory_lock`, доступны и как CLI `netscope ingest run <source> <partition_key>` (D-04).
- **Остановка воркера** (деплой, перезапуск): `stop_timeout` 60 с `[E]` для graceful-завершения. Тяжёлая задача, не успевшая завершиться, возвращается в очередь и перезапускается с начала; сборка RIB-вида ≤ 30 мин (G0-10) поэтому защищена **окнами выкатки** и hook'ом по advisory lock сборки (раздел 7.4), а не контрольными точками.
- **Очистка:** завершённые задачи удаляются периодической задачей `default` (в procrastinate есть встроенная задача `remove_old_jobs` `[S]`); метрика `queue_oldest_job_age_seconds{queue}` — по каждой очереди (D-04).

### 6.2. Расписание периодики

Частоты источников — раздел 5.5 дайджеста. Время запуска — `[E]` и подбирается в SP-03.

| Задача | Очередь | Расписание (UTC) | Частота | Heartbeat: период, grace |
|---|---|---|---|---|
| Сборка RIB-вида (набор путей, 60 + 40 сессий; публикация: `COPY` → индексы → `ANALYZE` → валидация → смена указателя) | `ingest` | 00:20, 08:20, 16:20 `[E]` | не реже раза в 8 ч (D-12); RIS `bview` — 8 ч `[V]` | 8 ч, grace 1 ч: сбой виден через 9 ч, до границы staleness 10 ч |
| Топологический набор (`as_adjacency`) | `ingest` | 03:00 `[E]` | раз в сутки | 24 ч, grace 2 ч |
| Имена AS (iptoasn) | `ingest` | каждый час, :10 `[E]` | ежечасно у источника | 1 ч, grace 2 ч |
| GeoNames | `ingest` | 02:30 | ежедневно | 24 ч, grace 6 ч |
| DB-IP Lite | `ingest` | ежедневная проверка 04:00, загрузка при новом файле | ежемесячно | 24 ч (проверка), загрузка — метрика возраста |
| RIR stats | `ingest` | 05:00 | ежедневно | 24 ч, grace 6 ч |
| IX-F allowlist | `ingest` | 05:30 `[E]` | ежедневно `[E]` (документ 03, §4) | 24 ч, grace 6 ч |
| Снимок VRP (все 5 TAL, архив RIPE NCC, через egress-proxy → `routing.rpki_vrp`) | `ingest` | 03:30 `[E]` | раз в сутки (S5-31) | 24 ч, grace 6 ч |
| Сверка реестра `rib_version` (published без данных → `lost`, `building` → удаление) | `ingest` | при старте `worker-ingest` и каждые 10 мин | — | 10 мин, grace 30 мин |
| Сборка PMTiles и публикация манифеста (один шаг BC8: `manifest/<version>.json`, затем перезапись `current.json`) | `tiles` | по смене `dataset_version` (defer в той же транзакции) | по событию | возраст манифеста — метрика |
| Бюджет Globalping: `GET /v1/limits` (только при включённом измерительном контуре) | `measure-globalping` | каждые 5 мин `[E]` и на каждый 429 | — | 5 мин, grace 15 мин |
| Очистка завершённых задач, `external_response_cache` (проверка `housekeeping`) | `default` | ежедневно 06:00 / ежечасно | — | 24 ч |
| Retention: сырой `jsonb` измерений 90 дней, `route_snapshot` без использования 12 мес., MRT-кеш ≤ 72 ч | `default` | ежедневно 06:30 / ежечасно | — | 24 ч |
| Старые версии PMTiles (≥ 7 суток после смены манифеста), старая версия RIB-вида (≥ 10 мин) | `default` | ежедневно / по событию | — | 24 ч |
| Суточная WORM-выгрузка audit | `default` | 07:00 | ежесуточно | 24 ч, grace 12 ч |
| License watch | `default` | 07:30 `[E]` | ежедневно | 24 ч, grace 12 ч |
| Dual-write невосстановимых объектов (11.5), проверка расхождений | `default` | 08:00 | ежесуточно | 24 ч |
| Отчёт о затратах (раздел 16.4) | `default` | 1-е число, 09:00 | ежемесячно | 31 день |

**Сборка (определение S6-26).** «Сборка» (G0-10, условие №6, RTO) — от начала скачивания набора путей до смены UNLOGGED-указателя; порог 30 мин, цель и предупреждение — 25 мин. Бюджет `[E]`: скачивание ≤ 5, разбор + `COPY` конвейером ≤ 13, индексы ≤ 5 (`max_parallel_maintenance_workers` ≤ 2), `ANALYZE` + валидация + указатель ≤ 2 мин.

**Heartbeat'ы (S5-70 п. 6).** Heartbeat'ы сгруппированы в ≤ 20 проверок (бесплатный план Healthchecks): 14 проверок периодики (RIB-вид, топология, iptoasn, GeoNames, DB-IP, RIR, IX-F, VRP, бюджет Globalping, `housekeeping` — очистка, retention и старые версии одной проверкой, WORM audit, license watch, dual-write, отчёт о затратах) + сверка `rib_version` + бэкапы (полный и дифференциальный — одна проверка) + restore-test + watchdog = 18. На staging heartbeat'ы не заводятся `[E]`. При росте выше 20 — платный план Business (≈ 20 USD, раздел 16.1).

В Phase 1.5 добавляются пакетные MRT updates по watchlist (15–60 мин) и shadow-инференс; в Phase 2 — `stream` (RIS Live). В MVP их нет (D-12).

**Поведение при сбое цикла RIB-вида.** Повтор через 15 мин, до 3 попыток `[E]`; затем — запасной источник набора путей (второй проект коллекторов, D-12). Сбой цикла стоит ≈ 8 ч свежести: бюджет «staleness ≤ 10 ч в 95% времени» ≈ 36 ч/мес `[E]` (5% от 720 ч), то есть допускает не более ≈ 4 пропущенных циклов в месяц при быстром восстановлении.

### 6.2а. Реализация на шаге 1 (локально, 2026-12-17)

Воркер шага 1 — `netscope worker --role ingest` (`backend/netscope/app/worker/`), сервис `worker` в Docker Compose (`make worker`). Отличия от 6.1–6.2 — упрощения локального шага, принятые владельцем 2026-12-17 (17 §4, ADF ревизия 5); на шаге 2 они пересматриваются вместе с развёртыванием:

- **Один процесс вместо `heavy` и `light`.** Очереди `ingest` и `default`, `concurrency = 2` (`NETSCOPE_WORKER_CONCURRENCY`). Тяжёлые задачи по одной идут за счёт общей блокировки procrastinate `ingest-heavy`, а не отдельного процесса с `concurrency = 1`. Обслуживание выполняется параллельно с ними. Очередей `tiles` и `compute` нет: задач для них ещё нет.
- **Догонялка при старте.** Периодика procrastinate ставит задачу, только если её время прошло не больше 10 мин назад, и пропущенные запуски не догоняет (Mac спал, воркер был остановлен). При старте ставятся загрузки, чьи данные старше периода: RIB-вид — старше 8 ч, топология — старше 24 ч (момент данных — самый старый входной дамп). Справочники проверяются при каждом старте.
- **Справочники — только при новой версии.** iptoasn проверяется ежечасно в :10, DB-IP Lite — в 04:00, оба — запросом HEAD. Файл качается и грузится, только если версия у источника отличается от версии в работе.
- **Сверка `rib_version`** — при старте и каждые 10 мин (`reconcile_rib`): сборка `building` → `dropped`, таблицы удаляются. Версия `published` без данных (UNLOGGED после аварийного рестарта PostgreSQL) → `lost`, указатель снимается (API отвечает `503 DATA_REBUILDING`), пересборка ставится сразу.
- **Зависшие задачи** (`doing` без heartbeat воркера дольше 30 с) возвращаются в очередь при старте и каждые 10 мин (`requeue_stalled`). Убитая тяжёлая задача начинается заново, как и задумано в 6.1. `stop_grace_period` — 60 с.
- **Журнала `ingest_run` нет.** Состояние — `dataset_version`/`rib_version` и `pg_try_advisory_lock`. Вторая сборка RIB-вида или топологии не ждёт первую, а сразу получает `BuildInProgressError`: воркер её пропускает, CLI выходит с кодом 1.
- **Повторы:** сетевые сбои (`DownloadError`, ошибки httpx) — до 3 повторов через 15 мин. Запасной источник набора путей (D-12) не подключён.
- **Очистка:** `purge_finished_jobs` в 06:00. Успешные задачи хранятся 72 ч, остальные — 14 сут. Встроенная `remove_old_jobs` не подходит: она не принимает `timestamp` периодики. MRT-кеш чистится ежечасно в :40, срок — `NETSCOPE_MRT_CACHE_MAX_AGE_HOURS` (72 ч).
- **Журнал аудита (шаг 2, 2026-12-17):** `ensure_audit_partitions` в 00:15 — секции `edge.audit_event` на текущий и два следующих месяца (06 §12); лёгкая задача очереди `default`.
- **Подложка:** `refresh_basemap` (очередь `ingest`, 1-е число месяца 05:00) — выборка последней сборки Protomaps и публикация манифеста; при старте — если подложки нет или она старше 35 суток. Сборка PMTiles по смене `dataset_version` (очередь `tiles`) появится с классами, зависящими от данных (IXP). Раздача тайлов — сервис `tiles` (nginx, Range).
- **Города:** `refresh_geonames` (очередь `ingest`, 2-е число месяца 05:00) — GeoNames, если выгрузка новее версии в работе (HEAD `cities500.zip`); затем пересборка класса `open` и манифест. В 03 частота источника — ежедневно; качать ~250 МБ (`alternateNamesV2`) каждый день ради редких изменений городов незачем.
- **IXP:** `refresh_ixf` (очередь `ingest`, ежедневно 05:30, как в 6.2) — экспорты IX-F allowlist, затем слой `ixf` и манифест; недоступный экспорт оставляет прежний снимок своих IXP, IXP вне allowlist удаляются.
- **ЦОД из OSM** — не по расписанию (решение владельца 2026-12-17): `netscope ingest osm-telecom` запускает владелец раз в месяц или реже, затем `netscope tiles publish`. Выборка — один глобальный запрос к публичному Overpass API; он рассчитан на ручные запросы и при перегрузке отвечает 429/502/504, поэтому команда повторяет его с паузами 30–240 с. Автоматическая выборка (свой экстракт Planet или свой Overpass) — шаг 2 и позже, если понадобится.
- **Наблюдаемость:** логи — JSON в stderr (`common/logging.py`), очередь — `make jobs`. Heartbeat'ы Healthchecks и метрика `queue_oldest_job_age_seconds` — шаг 2.

### 6.3. Нагрузка на PG от очереди `[E]`

Измерения — ≈ 0,1 задачи/с (≤ 350/ч); цепочка опроса `schedule_in` умножает число задач на пробы ≈ 5–10 на измерение `[E]` → ≈ 1 задача/с. Периодика — ≈ 15 задач на сутки. Всё это на порядки ниже ёмкости PG-очереди. Метрики PG-очереди выводятся в панель (раздел 13).

## 7. Деплой zero-downtime и миграции

### 7.1. Механика

- **Kamal 2.12.x**: SSH к хосту через Cloudflare Access (`ssh.proxy_command: cloudflared access ssh --hostname %h` `[V]`), `docker pull`, запуск нового контейнера, проверка `kamal-proxy`, переключение, дренирование старого `[V]` (https://kamal-deploy.org/). Работает с контейнером любого языка `[V]`.
- **Zero-downtime с одним экземпляром `api`:** новый target проходит health check, затем трафик переключается, старый дренируется (`drain-timeout` по умолчанию 30 с, `deploy-timeout` 30 с) `[V]` (https://github.com/basecamp/kamal-proxy). Две реплики на одной VM для этого не нужны и HA не дают (D-02, DEVOPS-3).
- **SSE при дренировании.** Открытые потоки обрываются; клиент переподключается по `Last-Event-ID` (DEVOPS-3, DEVOPS-4). Максимальная жизнь потока — 5 мин; heartbeat 15–20 с; заголовки `Cache-Control: no-store`, `X-Accel-Buffering: no`. `kamal-proxy` по умолчанию не буферизует ответы (`--buffer-responses = false`) и ограничивает 30 с только ожидание заголовков (`--target-timeout`) `[V]`.
- **Роли без прокси** (`worker-ingest`, `worker-measure`): остановка старого и запуск нового контейнера без переключения трафика; потери задач нет — очередь в PG, воркер продолжит с `todo`.

### 7.2. Эскиз `config/deploy.yml` (уточнение Stage 5; синтаксис проверяется на Kamal 2.12 в SP-11)

```yaml
service: netscope
image: <org>/netscope-app
registry:
  server: ghcr.io
  username: <machine-user>
  password: [KAMAL_REGISTRY_PASSWORD]

ssh:
  user: deploy            # доступ только через Cloudflare Access (service token CI)
  proxy_command: "cloudflared access ssh --hostname %h"   # [V] опция Kamal

deploy_timeout: 60        # старт api включает загрузку графа AS [E]
drain_timeout: 30
readiness_delay: 15

servers:
  web:                    # роль api
    hosts: [ssh-app.<domain>]     # имя ingress ssh:// к app-хосту
    cmd: netscope api
    options: { memory: 2048m, cpus: 2, oom-score-adj: -500, read-only: true }
  ingest:                 # worker-ingest, без прокси
    hosts: [ssh-app.<domain>]
    cmd: netscope worker --role ingest
    stop_timeout: 60
    options: { memory: 2560m, cpus: 2, oom-score-adj: 500, read-only: true }
  measure:                # worker-measure (1b); при невозможности другой сети — accessory
    hosts: [ssh-app.<domain>]
    cmd: netscope worker --role measure
    options: { memory: 512m, cpus: 0.5, read-only: true }

proxy:
  ssl: false              # TLS завершается на Cloudflare, до kamal-proxy идёт Tunnel
  host: origin.<domain>
  app_port: 8000
  healthcheck: { path: /readyz, interval: 2, timeout: 5 }

env:
  clear: { OTEL_EXPORTER_OTLP_ENDPOINT: http://alloy:4318 }
  secret: [DATABASE_URL_API, HTTPS_PROXY_API]       # у роли measure — свой список, с ключами провайдеров

accessories:
  egress-proxy: { image: <org>/netscope-squid, host: ssh-app.<domain> }
  cloudflared:  { image: cloudflare/cloudflared, host: ssh-app.<domain>, cmd: tunnel run, env: { secret: [TUNNEL_TOKEN] } }
  alloy:        { image: grafana/alloy, host: ssh-app.<domain> }
  postgres:     { image: <org>/netscope-postgres, host: ssh-data.<domain>, port: "10.20.0.20:5432:5432" }
  # rpki-rp и сеть rpki в MVP нет (S5-31): VRP — суточная задача worker-ingest через egress-proxy
```

Пояснения:
- `kamal-proxy` по умолчанию публикует порты 80 и 443 хоста `[S]`; их закрывает nftables (входящих правил нет). Возможность не публиковать порты — `[U]`, проверка SP-11.
- Секреты в env у разных ролей **разные**: ключи провайдеров — только у `measure` (раздел 10.2).
- `postgres` и `pgbackrest` — accessories вне цикла `kamal deploy` с явной процедурой апгрейда (D-25, RB-14).
- Хосты Kamal — имена ingress `ssh://` Cloudflare Access (раздел 4.4); data-хост доступен по приватной сети через тот же `cloudflared`. Pre-deploy hook проверяет advisory lock сборки (раздел 7.4).
- Healthcheck `/readyz` проверяет БД (FR-13). **Требование к `api` (уточнение Stage 5, для 05 и 07):** процесс загружает граф AS на старте и не начинает принимать трафик, пока граф не загружен; иначе новая версия пройдёт health check без графа. Отказ загрузки графа **после** старта оставляет прежний граф (документ 05, §12.2).

### 7.3. Миграции: expand → deploy → contract (D-25)

| Шаг | Что | Правила |
|---|---|---|
| 1. CI | `alembic upgrade` на пустой БД и на восстановленной копии (из restore-test, раздел 11.4) | Smoke на копии измеряет время и блокировки |
| 2. Prod, до выкатки | One-off контейнер: `netscope migrate --phase expand` (роль БД `ns_migrator`, владелец схем) | `lock_timeout = 5s` `[E]`, `statement_timeout` по задаче, `pg_advisory_lock` против параллельного запуска; `CREATE INDEX CONCURRENTLY` — вне транзакции Alembic (autocommit-блок) |
| 3. Выкатка | `kamal deploy` | Новая версия кода работает на схеме после expand |
| 4. Через ≥ 1 релиз и ≥ 24 ч `[E]` | `--phase contract` | Деструктивные операции **не в том же релизе** |
| Откат | `kamal rollback <версия>` | Откат кода без отката схемы. Предыдущая версия кода обязана работать на схеме после expand: тест совместимости N−1 в CI `[E]` |

Для RIB-вида миграции схемы не используются: таблицы на версию создаёт и удаляет код ingest (D-26).

### 7.4. Правила окон и гейты выкатки (уточнение Stage 5)

1. **Окно ingest.** **Деплой Kamal в окна ingest запрещён** (S5-70 п. 2): хук `pre-deploy` проверяет advisory lock сборки, `ingest_run` (запущенные задачи сборки RIB-вида и топологического набора) и расписание: окна 00:20–01:20, 08:20–09:20, 16:20–17:20 UTC и 03:00–04:00 UTC (топологический набор) `[E]` закрыты для выкатки. Принудительный обход — `--force` с записью в audit и согласием on-call.
2. **Причина:** прерванная сборка RIB-вида теряет до 30 мин работы; rolling deploy удваивает память `api` (раздел 3.2: ≈ 2 ГБ → 4 ГБ, на хосте 64 ГБ не критично). Условие №18 меряется вне окон деплоя; удвоение `api` в измерение не входит (16).
3. **Гейт после выкатки (10 мин):** `/readyz` зелёный на всех пробах; доля 5xx не выше порога раздела 14; p95 ключевых эндпоинтов в пределах NFR; очередь без роста возраста. Провал — `kamal rollback`.
4. **Порядок для изменений контракта:** backend (совместимый вперёд) → Pages (SPA) → contract-миграция. `index.html` не кешируется, ассеты — иммутабельные по хешу (раздел 4.7).
5. **Релиз Worker'ов Cloudflare** — `wrangler deploy` из CI; откат — предыдущая версия Worker `[S]`.

### 7.5. Апгрейды PG и PostGIS

PG и pgBackRest — accessories, вне цикла Kamal (D-25). Минорный апгрейд PG: образ на staging → restore-test на нём → read-only режим на prod → пересоздание контейнера → проверка `archive-push` и `pgbackrest check` (RB-14). Мажорный апгрейд — отдельный ADR; PG 19 вышел 2026-11-19 `[S]` (`stage2/devops.md`), в ADF — PG 18. `btree_gist` по `inet` и `cidr` запрещён из-за блокера `pg_upgrade` в PG 19 (04, 11.3); по `bigint`/`int` и диапазонам разрешён (S5-26). **Режим read-only** (документ 05, §12.3; S5-36) — флаг конфигурации: изменяющие запросы получают 503 с `code = SERVICE_READ_ONLY` (транспортный код, 07 §4.4), GET работают, kill-switch измерений включается автоматически.

## 8. Окружения

### 8.1. Сводка

| Параметр | dev | staging | prod |
|---|---|---|---|
| Где | локальный `docker compose` | DigitalOcean 4 vCPU / 8 ГиБ, 24/7 | app-хост + data-хост (2 × AX42) |
| Данные | синтетика, срез публичных данных | публичные данные + синтетика; **без реальных пользовательских данных** | боевые |
| Набор путей RIB-вида | минимальный (≈ 2 сессии) `[E]` | сокращённый (≈ 10 сессий) `[E]` | 60 IPv4 + 40 IPv6 |
| Globalping | заглушка или dev-ключ | отдельный серверный аккаунт staging (D-11) | отдельный серверный аккаунт prod |
| Cloudflare | — | отдельные hostname и Access, отдельный Tunnel | `app.<domain>`, `tiles.<domain>` |
| Секреты | `.env.dev` в репозитории только с синтетикой | `secrets/staging.enc.*`, ключ age CI-staging | `secrets/prod.enc.*`, ключ age хранится в GitHub Environment `production` |
| Деплой | вручную (Compose) | автоматически после merge (Kamal 2) | по approve required reviewers (Kamal 2) |
| Бэкапы | нет | нет | pgBackRest repo1 + repo2 (14 дней) |
| Наблюдаемость | консоль | Grafana Cloud, отдельный `env`-лейбл | Grafana Cloud Free |

### 8.2. Staging — уточнение Stage 5, пересмотрено S6-01

Staging работает **24/7 на DigitalOcean EU** (Basic 4 vCPU / 8 ГиБ, 48 USD/мес `[V]`; Hetzner Cloud недоступен). RIB-вид даже на сокращённом наборе плюс PG, `api` и воркеры на 8 ГБ — на грани (полный RIB-вид ≈ 7–8 ГБ на версию), поэтому сокращённый набор путей (≈ 10 сессий) обязателен. Полноразмерная сборка RIB-вида и время `COPY` проверяются в restore-test на DO и на prod-хостах AX42 (стенд G0-10), а не на staging. Все роли в одной VM; PG — один контейнер без pgBackRest. Измерительный контур на staging включается с SP-02 в 1a (отдельный аккаунт Globalping, D-11). Стоимость — раздел 16.

### 8.3. Данные staging

Источник — публичные данные и синтетика; восстановленная копия prod-БД на staging **не разворачивается** (в БД prod — пользовательские данные, согласия, audit). Smoke миграции на копии prod идёт на restore-test VM (DigitalOcean, раздел 11.4), которая уничтожается после проверки.

### 8.4. Закрытая бета, публичный атлас и публичный `measured` (S6-37)

«Атлас сначала» подтверждает заказчик в чек-листе дня 0; при отказе — прежняя последовательность, но в ветках «нет G0-2», «нет G0-1b», «буфер исчерпан» атлас — в конце 1a. Архитектура не меняется.

| Этап | Периметр |
|---|---|
| 1a — до публичного атласа (закрытая бета) | Cloudflare Access (или инвайт-коды) по FR-9; регистрация закрыта до G0-1a; обезличенная аналитика; без Turnstile и измерений; на staging — измерительный контур с SP-02 |
| Конец 1a — **публичный атлас** (S0–S4, сравнение AS, карточки, карта со слоем OSM, snapshot'ы) | Access снимается с публичных путей; публичный периметр: L0, класс B/C, детектор перебора, `abuse@`, `security.txt`; ToS и приватность для чтения; учения RB-05, RB-06, RB-07 проведены |
| Конец 1b — **публичный `measured`** | Сначала по инвайтам после G0-2, публично — после G0-1b и юридических артефактов; Turnstile, квоты Free, OIDC; kill-switch отрепетирован (RB-08); список «не снимается никогда» тот же |

## 9. CI/CD

### 9.1. Конвейер

```mermaid
flowchart LR
  PR["Pull request"] --> CI["CI: lint, unit, integration,<br/>архитектурные и контрактные тесты,<br/>fitness-функции, gitleaks,<br/>OSV и Trivy, SBOM"]
  CI --> MRG["merge в main"]
  MRG --> BLD["Сборка образа linux/amd64,<br/>push в GHCR, пин по digest"]
  BLD --> STG["Деплой в staging:<br/>migrate expand, Kamal, smoke"]
  STG --> APR{"Approve:<br/>GitHub Environment production"}
  APR --> WIN{"Окно ingest<br/>свободно?"}
  WIN -->|"нет"| WAIT["Ожидание или force<br/>с записью в audit"]
  WAIT --> WIN
  WIN -->|"да"| MIG["One-off контейнер:<br/>migrate expand,<br/>lock_timeout, advisory lock"]
  MIG --> DEP["kamal deploy:<br/>health check, переключение,<br/>дренирование"]
  DEP --> VER{"Гейт 10 мин:<br/>readyz, ошибки, p95"}
  VER -->|"сбой"| RBK["kamal rollback:<br/>код назад, схема остаётся"]
  VER -->|"успех"| DONE["Релиз завершён:<br/>contract в следующем релизе"]
```

Исходник: [diagrams/cicd-pipeline.mmd](diagrams/cicd-pipeline.mmd).

### 9.2. Workflows (GitHub Actions)

| Workflow | Триггер | Что делает | Окружение |
|---|---|---|---|
| `ci.yml` | pull request | Lint и типы; unit; интеграционные тесты в service-контейнере кастомного PG; **архитектурные тесты** (зависимости модулей; роли prod не читают `qa_caida` и `qa_pdb`; роли БД в миграциях и секретах входят в нормативный список 06 §16: `ns_api`, `ns_ingest`, `ns_measure`, `ns_migrator`); **контрактные тесты** (`kind`, `provenance`, `confidence`, `representativeness`, `dataset_version` в каждом ответе маршрута; нет смешанных `kind` в сегменте; **ни один ответ не содержит `s-maxage`**); **fitness-функции** раздела 2.6 ADF: тест реестра лицензий на уровне значений, тест невмешательства (с синтетическими записями `data_source = peeringdb`), **тест отзыва, расширенный на путь доставки (IR15-3):** после имитации отзыва растёт `policy_epoch`, меняется ETag, запрос с `If-None-Match` получает 200 без отозванного значения, сменился ключ слоя L1; набор антимеридиана; `size-limit` для двух метрик JS; Lighthouse CI; регрессия p95 на эталонном наборе запросов; контрактный тест профиля геопроекции MVP (с 1b); `gitleaks`; OSV и Trivy по образам и зависимостям; SBOM (CycloneDX) как артефакт | — |
| `build.yml` | merge в `main` | Сборка образов `linux/amd64` с кешем, push в GHCR (тег по SHA, фиксация digest); аттестация происхождения сборки `[S]` | — |
| `deploy-staging.yml` | после `build.yml` | Подключение через Cloudflare Access (service token) и `cloudflared access ssh`; `migrate --phase expand`; `kamal deploy`; smoke и `egress-test`; контрактный smoke API | `staging` |
| `deploy-prod.yml` | вручную или тег | Required reviewers; гейт окна ingest (hook по advisory lock сборки); `migrate --phase expand`; `kamal deploy`; гейт 10 мин; откат при провале | `production` |
| `restore-test.yml` | расписание, раз в неделю | Раздел 11.4 (restore-test = репетиция DR, DigitalOcean) | `ops` |
| `repo2-expire.yml` | расписание, раз в месяц | `pgbackrest expire` для repo2 отдельным ключом с правом удаления только в бакете repo2 (раздел 11.3) | `production` (required reviewers) |
| `docs.yml` | pull request с изменениями `docs/**` | Разбирает каждый `docs/architecture/diagrams/*.mmd` и каждый блок кода с языком `mermaid` в `docs/architecture/*.md` через `@mermaid-js/mermaid-cli` (`mmdc`) или `@mermaid-js/parser` с закреплённой версией и проверяет, что встроенный блок байт-в-байт совпадает с файлом `diagrams/`. Готовая реализация — `scripts/check-mermaid.sh` (Docker-образ `minlag/mermaid-cli:12.0.1`, без установки на хост). Ошибка — отказ PR; ≈ 1–2 мин на PR `[E]` | — |
| `web.yml` | merge в `main` (каталог `web/`) | Сборка SPA, `wrangler pages deploy`; релиз Worker'ов | `staging`, `production` |
| `renovate` | расписание | Обновления зависимостей и образов; для MapLibre 6.x — обязательный e2e-smoke (D-25); автослияние только патчей с зелёным CI | — |

**Бюджет минут GitHub Actions** `[E]`: Stage 2 оценивал pipeline 8–12 мин × 60 PR + деплои ≈ 700–800 мин/мес. Fitness-функции, e2e и Lighthouse добавляют ≈ 50–100%, `docs.yml` — ≈ 1–2 мин на PR с изменениями документации `[E]`: ≈ 1 200–1 800 мин/мес при 2 000 мин на Free (12 USD вычислений, 0,006 USD/мин Linux 2-core `[V]`, https://docs.github.com/en/billing/concepts/product-billing/github-actions). Превышение на 1 000 мин стоит ≈ 6 USD — внутри запаса. Self-hosted раннеры не используются: отложенная плата GitHub `[S]` — риск.

### 9.3. Реестр образов (GHCR)

- Образы приватные (в том числе кастомный образ PG с PostGIS — раздел 5.1); push — `GITHUB_TOKEN` workflow; pull на хостах — машинный пользователь с PAT `read:packages`. GHCR принимает classic PAT; fine-grained PAT для пакетов не поддерживаются `[S]` (проверка SP-11). Ротация — раз в квартал (RB-13).
- Квота хранения GHCR для private-образов — `[U]` (Stage 2). Очистка старых версий: храним последние 20 тегов `[E]` и все, на которые ссылается prod или staging.
- Запасной вариант: `registry:2` на VM второго провайдера (Stage 2) — если квоты или условия GHCR не подойдут.

### 9.4. Доступ CI к хостам

CI подключается к хостам через **Cloudflare Access**: Kamal использует `ssh.proxy_command` с `cloudflared access ssh --hostname %h` `[V]`, аутентификация — service token Access (S5-70 п. 7); входящих портов и нового субподрядчика нет. Политика Access ограничивает токен одним действием: SSH на app-хост под пользователем `deploy`. Пользователь `deploy` состоит в группе `docker`, то есть фактически имеет права root на app-хосте; компенсирующие меры — политика Access, required reviewers на Environment `production`, audit запусков Kamal. К data-хосту CI не подключается: миграции выполняет one-off контейнер на app-хосте по приватной сети. Администраторы заходят на data-хост через Access по приватной сети под личными ключами. Тариф Zero Trust `[U]` проверяется в SP-11; ветка — Tailscale (условие №40, раздел 4.4).

### 9.5. Цепочка поставок

`gitleaks` в CI и pre-commit; OSV и Trivy на каждом PR и по расписанию; SBOM на каждый образ (реестр лицензий зависимостей включает PostGIS — GPL-2.0-or-later, GEOS — LGPL-2.1, PROJ — MIT; образ PG приватный); Renovate с группировкой; пины образов по digest; образы строятся из Dockerfile в репозитории. Подпись образов и SLSA-уровни в ADF не утверждены и не вводятся (вопрос 20.10).

## 10. Секреты (SOPS + age)

### 10.1. Хранение

Секреты — в репозитории в зашифрованном виде (SOPS, получатели age): `secrets/staging.enc.yaml`, `secrets/prod.enc.yaml`, отдельно `secrets/infra.enc.yaml` для OpenTofu. Ревью — через pull request, аудит — история git. Расшифровка: на машине администратора и в job'е CI своего окружения.

| Получатель age | Что расшифровывает |
|---|---|
| Администраторы (2 ключа, офлайн-копии) | всё |
| CI `staging` | `staging.enc.*` |
| CI `production` | `prod.enc.*`; ключ — secret Environment `production` (читается только job'ом после approve) |
| Копия вне инфраструктуры | пароли шифрования pgBackRest (repo1 и repo2) и ключ age администратора — второй администратор, офлайн (Stage 2, §3.7) |

### 10.2. Раскладка по ролям (имена, не значения)

| Секрет | `api` | `worker-ingest` | `worker-measure` | `postgres` | Прочее |
|---|---|---|---|---|---|
| Ключи и токены провайдеров измерений | **нет** | нет | **да** (единственная роль) | нет | — |
| Пароль роли БД | `ns_api` | `ns_ingest` | `ns_measure` | суперпользователь — только на data-хосте | `ns_migrator` — one-off контейнер |
| Пароль прокси (по роли) | `api` | `ingest` | `measure` | — | `alloy` у Alloy |
| OIDC client secret, ключ подписи cookie | да | нет | нет | — | — |
| S3-ключи R2, Hetzner OS, второй провайдер | нет | да (запись и чтение нужных бакетов) | нет | repo1, repo2 — **запись, чтение и листинг, без delete** | CI Environment `production` — ключ repo2 с удалением, только бакет repo2, только job `expire` |
| Токен Cloudflare API (purge, зона тайлов) | нет | да, область «Cache Purge» только для зоны тайлов | нет | — | CI: деплой Pages и Worker — отдельный токен |
| Токен Tunnel | — | — | — | — | `cloudflared` |
| Service token Cloudflare Access (SSH), секретный заголовок Worker→origin | middleware проверяет заголовок | нет | нет | — | Service token — секрет CI; заголовок — в Worker и SOPS |
| Токен Grafana Cloud, ключ Sentry DSN, URL Healthchecks | OTel (через Alloy), DSN | DSN, URL | DSN, URL | — | `alloy` |

Доставка в контейнер — через `env: secret:` Kamal (файл окружения на хосте с правами 0600) `[S]`; Docker secrets в монтируемых файлах возможны для PG (пароль), если env нежелателен `[E]`. Эскиз `.kamal/secrets`: расшифровка SOPS в переменную окружения в память job'а и извлечение нужных ключей; синтаксис адаптера `kamal secrets extract` — `[U]`, SP-11.

### 10.3. Ротация и права `[E]`

| Секрет | Период | Примечание |
|---|---|---|
| Ключи S3 pgBackRest | 6 мес. | У data-хоста — запись, чтение и листинг; **удаление** — только у выделенного job'а `expire` (раздел 11.3) |
| Ключ CI для `pgbackrest expire` repo2 (право удаления, один бакет) | 6 мес. и после инцидента CI | Остаточный риск — компрометация этого ключа (15) |
| Service token Cloudflare Access (CI) | 6 мес. `[E]` и после инцидента CI | RB-13 |
| PAT для GHCR (pull) | 3 мес. | Machine user |
| Секрет Worker→origin (раздел 4.2) | 3 мес. | В Worker и в SOPS одновременно |
| Пароли прокси по ролям | 6 мес. | Перезапуск `egress-proxy` и ролей |
| Ключ age CI | при смене состава или при подозрении | Перешифровка файлов |
| Пароль шифрования pgBackRest | **не ротируется без полной пересъёмки репозитория** | Потеря ключа = потеря бэкапов; копия вне инфраструктуры |
| Ключи измерений провайдеров | по условиям провайдера и после инцидента | RB-08, RB-13 |

## 11. Бэкапы, PITR, restore-test, учёт UNLOGGED

### 11.1. Классы данных

| Класс | Содержимое | Защита | RPO | Восстановление |
|---|---|---|---|---|
| **PG: постоянные данные** | Справочники, `dataset_version`, `ingest_run`, `prefix_origin`, `rpki_vrp`, измерения, `measurement_hop`, ledger, квоты, сессии, `route_snapshot`, audit, логические таблицы `procrastinate`, реестр `rib_version` (logged; история и статусы `building`/`published`/`lost`/`dropped`) | pgBackRest repo1 + repo2, PITR | ≤ 15 мин (цель), ≤ 24 ч (предел) | RB-05, RB-06 |
| **PG: UNLOGGED** | `rib_view_v{N}`, `as_path_v{N}`, `rib_prefix_v{N}`; указатель `current_rib_version` (UNLOGGED-singleton рядом с таблицами RIB-вида, S5-62); `rate_limit_gcra`; кеш ответов `external_response_cache` `[U]`, определяет 06 | **Не в WAL, не реплицируются, не попадают в бэкап pgBackRest, очищаются после сбоя `[V]`** (D-26) | не применяется | Пересборка из MRT-кеша (≤ 72 ч) или свежей загрузки; RB-03 |
| **PMTiles и манифест** | Файлы в R2, `current.json` (указатель) и `manifest/<version>.json` | Воспроизводимы из конвейера | 0 | Пересборка и загрузка; RB-07 |
| **MRT-кеш** | ≈ 20–90 ГБ, ≤ 72 ч | Не бэкапится | — | Повторная загрузка с RIS и RouteViews `[V]` |
| **Невосстановимые объекты** | См. 11.5 | Dual-write во второй провайдер, restore-test проверяет контрольные суммы | 0 | RB-06 |
| **Конфигурация** | `infra/`, Compose, зашифрованные секреты | git | 0 | `tofu apply` (DR на DO), bootstrap и `kamal setup`; цель < 1 ч |

### 11.2. Конфигурация pgBackRest (эскиз, значения `[E]`)

```ini
[global]
repo1-type=s3
repo1-s3-endpoint=<loc>.your-objectstorage.com    # Hetzner Object Storage, формат endpoint [U]
repo1-s3-bucket=ns-pgbackrest-r1
repo1-s3-region=<loc>
repo1-path=/netscope
repo1-retention-full=2
repo1-retention-diff=7
repo1-cipher-type=aes-256-cbc
repo2-type=s3
repo2-s3-endpoint=s3.<region>.backblazeb2.com     # второй провайдер, [U] выбор B2 или R2
repo2-s3-bucket=ns-pgbackrest-r2
repo2-path=/netscope
repo2-retention-full=2
repo2-cipher-type=aes-256-cbc
archive-async=y
archive-push-queue-max=16GiB
compress-type=zst
process-max=2
start-fast=y
checksum-page=y

[netscope]
pg1-path=/var/lib/postgresql/data
```

Параметры `repoN-*`, `archive-async`, `repo-retention-*`, `repo-cipher-type`, `restore --type=time --target=…` и `--delta` существуют в справочнике опций pgBackRest `[V]` (https://github.com/pgbackrest/pgbackrest). Выбор провайдеров и значение `repo-s3-uri-style` для Hetzner — `[U]`, проверка SP-11.

| Элемент | Значение |
|---|---|
| WAL | `archive_mode=on`, `archive_command = pgbackrest --stanza=netscope archive-push %p`, `archive_timeout=60s`; асинхронная отправка со спулом |
| Полный бэкап | воскресенье 01:30 UTC |
| Дифференциальный | понедельник–суббота 01:30 UTC |
| Хранение (S5-65) | PITR-бэкапы (repo1, repo2) хранятся **14 дней** `[E]`: полный еженедельно + дифференциальный ежедневно + WAL; 2 полных + 7 дифференциальных; WAL — на глубину двух полных → окно PITR ≈ 14 суток. Данные отозванного источника удаляются из живой БД не позже чем за 1 рабочий день и остаются в бэкапах не дольше 14 дней (раздел 11.5) |
| Запуск | Systemd-таймеры на data-хосте вызывают `docker exec` в единственный контейнер `postgres` (PG + pgBackRest в одном образе) + `pgbackrest backup`; после успеха — ping Healthchecks |
| Шифрование | Клиентское, свой пароль на каждый repo; копия паролей вне инфраструктуры (раздел 10.1) |
| `repo2` | Другой провайдер, отдельные учётные данные; `expire` — отдельным job'ом CI (раздел 11.3) |

**Оценка объёма** `[E]`: ≈ 20–35 ГБ постоянных данных за 5 лет; сжатый полный бэкап ≈ 40–50% → ≈ 10–17 ГБ; два полных + дифференциальные + WAL ≈ 40–80 ГБ в каждом repo — в пределах квоты 1 ТБ Hetzner Object Storage (вместе с MRT-кешем 20–90 ГБ) и ≈ 80 ГБ у второго провайдера.

**Срок хранения в repo2 и `expire`.** Фактический срок хранения в repo2 = 14 дней + интервал между запусками `expire` (ежемесячный job CI, S5-70); соответствие правилу «≤ 14 дней» для отозванных источников — замечание 19.13.

**Риск `archive-push` в два репозитория.** Если один из repo недоступен, отправка WAL по этому repo задерживается, спул растёт `[S]`; при превышении `archive-push-queue-max` WAL отбрасывается и архив рвётся — потребуется новый полный бэкап. Меры: алерт «WAL archive lag > 10 мин» (page), лимит спула 16 ГиБ `[E]` при ≈ 1–5 ГБ WAL в сутки `[E]` (≈ 3–16 суток запаса), RB-10. Поведение pgBackRest при недоступности одного из нескольких repo — `[U]`, проверка SP-11 отключением repo2 на staging.

### 11.3. repo2 и защита от удаления (уточнение Stage 5, замечание 19.3; S5-70 п. 1)

`pgbackrest expire` удаляет объекты в repo, поэтому ключ data-хоста для repo2 **не может быть «без права delete»**, если expire выполняется с data-хоста. Схема `[E]`:
1. Ключ data-хоста для repo2 — **запись, чтение и листинг, без delete** (B2: capabilities `listFiles`, `readFiles`, `writeFiles`, без `deleteFiles` `[V]`, https://www.backblaze.com/docs/cloud-storage-application-keys). Для repo1 — то же там, где провайдер это позволяет.
2. `expire` для repo2 запускает **ежемесячный job CI** (`repo2-expire.yml`, GitHub Environment `production` с required reviewers) с отдельным ключом: ключ B2 с `bucketIds` только бакета repo2 и capabilities `listFiles`, `readFiles`, `deleteFiles` `[V]`. К бакетам WORM-выгрузки audit и невосстановимых объектов у него доступа нет. Ключ ротируется раз в 6 мес. и после инцидента CI (раздел 10.3).
3. **Object Lock** — если провайдер его поддерживает, со сроком **14 дней** для repo2: у Backblaze B2 Object Lock — `[V]` (S3-совместимый и нативный API, режимы governance и compliance, включается и на существующем бакете, выключить нельзя; https://www.backblaze.com/docs/cloud-storage-object-lock, 2026-12-15); для Hetzner Object Storage и R2 — `[U]`. Проверка на выбранном бакете, в том числе совместимости блокировки с операциями pgBackRest, остаётся в SP-11.
4. Компрометация data-хоста тогда не стирает repo2.

Если Object Lock и урезанные ключи недоступны, остаточный риск (злоумышленник с root на data-хосте удаляет repo1 и repo2) принимается и записывается в [15-risks-and-limitations.md](15-risks-and-limitations.md). Остаточный риск и при рабочей схеме — компрометация ключа CI для `expire`.

### 11.4. Restore-test = репетиция DR (еженедельно, D-15; S6-01, S6-03)

Workflow `restore-test.yml`, окружение `ops`. Restore-test на DigitalOcean — **одна процедура с репетицией DR**: те же шаги, что RB-06 в малом.

| Шаг | Действие | Критерий |
|---|---|---|
| 1 | `tofu apply`: эфемерная VM нужного размера у DigitalOcean EU; источник — repo2 (раз в 4 недели — repo1 `[E]`) | Создана; **размер доступен** (DEVOPS-8) |
| 2 | Pull `netscope-postgres` по digest из GHCR | Образ тот же, что в prod |
| 3 | `pgbackrest restore --stanza=netscope --type=time --target=<now − 1 h>` | PG стартует; время записывается как `restore_test_duration_seconds` |
| 4 | `pgbackrest verify`; `SELECT` по эталонным счётчикам (число AS, IXP, версия `dataset_version`) | Совпадение с допуском `[E]` |
| 5 | Проверка PostGIS-индексов и `amcheck` по выборке | Без ошибок |
| 6 | **Проверка UNLOGGED:** таблицы RIB-вида и указатель `current_rib_version` пусты, `/health/data` показывает `rebuilding`, `DATA_REBUILDING`; сверка `rib_version` помечает версию `lost` | Подтверждает свойства D-26 и S5-62 |
| 7 | Раз в месяц: пересборка RIB-вида из MRT и замер времени — «сборка» по определению S6-26 (от начала скачивания набора путей до смены указателя) | ≤ 30 мин (цель 25; G0-10) |
| 8 | **Smoke миграции:** применение ожидающих миграций `main` к восстановленной копии | Время и блокировки в пределах `lock_timeout` (D-25) |
| 9 | Проверка наличия и контрольных сумм **невосстановимых объектов** (11.5) у обоих провайдеров | Совпадают |
| 10 | Уничтожение VM; ping Healthchecks `/ok` или `/fail` | Метрики отчёта и длительность — в Grafana |

Провал restore-test — **ticket высокого приоритета** в тот же день; два провала подряд — page (RB-18). Длительность шагов 1–5 — фактическая оценка RTO (раздел 12.2). Полный RB-06 в изолированном окружении — один раз до публичного атласа, затем ежеквартально (раздел 12.5).

### 11.5. Класс невосстановимых объектов (DEVOPS-7, уточнение Stage 5)

| Объект | Почему невосстановим | Защита |
|---|---|---|
| Сырые снимки справочников, у источника которых нет архива (например файлы DB-IP и iptoasn за прошлые даты) `[E]` | Задним числом не получить | Dual-write: после записи в Hetzner Object Storage — копия у второго провайдера в **отдельном бакете (не в бакете repo2)**; ключ без удаления |
| Суточная WORM-выгрузка audit | Единственная копия вне PG | **Отдельный бакет** второго провайдера (не бакет repo2) с Object Lock в режиме **compliance** на срок класса данных; ключ с `deleteFiles` к этому бакету не выдаётся никому; режим compliance не снимается никем до срока `[V]` (B2: https://www.backblaze.com/docs/cloud-storage-object-lock). Для Hetzner Object Storage и R2 Object Lock — `[U]`, проверка SP-11 |
| Снимки PeeringDB | **Только `qa_pdb` и только при выполненном условии C-07′** (положительное заключение юриста или письмо) | До grant не наполняются; если решение положительное — тот же класс |
| Ключи age и пароли pgBackRest | Потеря = потеря бэкапов | Копия вне инфраструктуры (раздел 10.1) |

Хранение снимков PeeringDB у стороннего провайдера — тоже «хранение» и допустимо только в рамках того же условия (DEVOPS-7). **Лицензионный отзыв и бэкапы (S5-65):** данные отозванного источника удаляются из живой БД не позже чем за 1 рабочий день и остаются в бэкапах не дольше 14 дней `[E]`. **После любого restore runbook до открытия трафика повторяет удаление по реестру отозванных источников.** Допустимость хранения в бэкапах проверяет юрист в SP-01 (вопрос — в 11). Если юрист требует «без хранения в бэкапах», `qa_pdb` в prod-кластере не создаётся — только в локальном dev (06 §18 п. 5–6, §21 №9). Срок Object Lock равен сроку класса данных; запасной вариант (11): write-only ключи и хеши выгрузок.

### 11.6. Учёт UNLOGGED при восстановлении

После `pgbackrest restore` и после любого аварийного перезапуска PG таблицы UNLOGGED пусты `[V]`. Следствия и требования:

| Что | Поведение | Требование |
|---|---|---|
| `rib_view_v{N}` и указатель `current_rib_version` | Очищаются **вместе**: указатель — UNLOGGED-singleton рядом с таблицами RIB-вида (S5-62) | API без дополнительных проверок отвечает `DATA_REBUILDING`; `/readyz` остаётся 200, `/health/data` — `rebuilding` (замечание 19.4) |
| Реестр `rib_version` (logged) | Хранит историю и статусы | При старте `worker-ingest` и раз в 10 мин сверка: версия `published` без данных → `lost` + задача пересборки из MRT-кеша; незавершённая сборка (`building`) удаляется |
| «Цель в RIB» (TargetPolicy), IP→AS hop'ов | Берутся из logged `prefix_origin` (открытые интервалы последнего снимка), а не из UNLOGGED RIB-вида | Измерения работают при `DATA_REBUILDING`; если `prefix_origin` старше 24 ч — fail-closed, 503 `DATA_REBUILDING` |
| `rate_limit_gcra` | Счётчики слоя лимитов L2 сброшены | Короткое окно без L2-лимитов; квоты слоёв L3 и L4 — в логических таблицах, не затронуты |
| `external_response_cache` | `[U]` — решает 06 | Пересоздаётся запросами |
| Пересборка | MRT-кеш на Hetzner OS (≤ 72 ч) или свежая загрузка; публикация: `COPY` → индексы → `ANALYZE` → валидация → смена указателя | Бюджет сборки ≤ 30 мин (G0-10, определение S6-26) |
| DR на другом провайдере | MRT-кеш на Hetzner может быть недоступен | Свежая загрузка с RIS и RouteViews; время входит в RTO (раздел 12.2) |

## 12. DR: RPO и RTO

### 12.1. Цели (утверждены, D-15; цели — в рабочие часы, S6-04)

| Параметр | Цель | Предел | Чем обеспечено |
|---|---|---|---|
| RPO | ≤ 15 мин | ≤ 24 ч | WAL, `archive_timeout=60s`, алерт на лаг архива; предел — время последнего дифференциального бэкапа |
| RTO | ≤ 4 ч | ≤ 8 ч | Runbook DR на DigitalOcean; IaC пересоздаёт окружение < 1 ч. Цель действует в рабочие часы (дежурство — раздел 14.3) |
| Свежесть данных | staleness BGP ≤ 10 ч в 95% времени | — | Раздел 6.2 |
| RIB-вид | RPO не применяется | — | UNLOGGED, пересобирается |

### 12.2. Расчёт RTO по шагам `[E]`

Базовые допущения: постоянные данные ≤ 35 ГБ (потолок за 5 лет), сжатый repo ≈ 15–20 ГБ; пропускная способность скачивания ≈ 300 Mbit/s ≈ 37 МБ/с (Stage 2: 300–600 Mbit/s).

| Шаг | Оценка | Комментарий |
|---|---|---|
| Решение о DR и запуск | 15 мин | Подтверждение on-call |
| `tofu apply` (DigitalOcean): сеть, VM, firewall, `cloud-init` | ≤ 60 мин (цель ADF «< 1 ч») | Параллельно: подтягивание образа из GHCR; app и data — в одной площадке DR |
| `pgbackrest restore` из repo2 | 15 мин на загрузку + 20–30 мин на replay WAL | ≈ 20 ГБ / 37 МБ/с ≈ 9 мин + запас |
| Запуск `kamal setup`, контейнеры, миграции не нужны | 15 мин | Образ уже в GHCR |
| Tunnel: тот же токен, `cloudflared` на новой площадке | 5 мин | DNS не меняется |
| Пересборка RIB-вида | ≤ 30 мин «сборки» (определение S6-26: от начала скачивания набора путей до смены указателя) + до 30 мин свежей загрузки, если MRT-кеш на Hetzner OS недоступен `[E]` | Идёт параллельно развёртыванию `api`; маршруты недоступны до готовности |
| Смоук и открытие трафика | 15 мин | — |
| **Критический путь** (развёртывание `kamal setup` идёт параллельно пересборке RIB-вида) | 15 + 60 + 45 + 60 + 15 ≈ **195 мин ≈ 3,3 ч** | Цель ≤ 4 ч — выполняется с запасом ≈ 0,7 ч; предел 8 ч |

Остальные функции (карточки, поиск, карта, статика) доступны раньше маршрутов, как только PG восстановлен. Stage 2 оценивал восстановление 200 ГБ в 1,5–2 ч; объём NetScope меньше, но добавляется пересборка RIB-вида. Фактическое значение измеряет еженедельный restore-test на DigitalOcean — он же репетиция DR (раздел 11.4). Отказ одного выделенного хоста AX42 без потери площадки: замена через Robot — часы и более `[U]`, при превышении RTO — DR по RB-06.

### 12.3. Сценарии

| Сценарий | Что теряется | Действие |
|---|---|---|
| Падение app-хоста | `api`, воркеры | Статика, тайлы, карта (`current.json` из R2) и закешированные публичные ответы (≤ 4 ч) живут на CDN; замена хоста (bootstrap) + `kamal setup`; PG цел |
| Потеря data-хоста | PG | PITR на новом хосте из repo1 (RB-05); при недоступности repo1 — repo2; RIB-вид пересобирается |
| Порча данных логического уровня (ошибочная миграция, удаление) | Строки | PITR на момент до события в отдельную VM (DO); перенос нужных данных; повторное удаление по реестру отозванных источников до открытия трафика (RB-05) |
| Потеря площадки Hetzner | Всё серверное | RB-06: DR на DigitalOcean из GHCR, repo2, OpenTofu, туннель |
| Недоступность AX42 при заказе или замене | Хост | Ветка условия №16: всё на DO (RB-15) |
| Отказ Cloudflare-аккаунта | Edge, Pages, R2, Tunnel | **Вне DR MVP**: единый вендор края; решение — RB-12 и вопрос 20.4 |
| Компрометация | Любое | RB-16 с [11-security.md](11-security.md) |

### 12.4. Деградация без восстановления (D-15, §8.2; S5-30, S5-32)

При падении origin (в том числе Tunnel down) **карта и тайлы работают**: SPA читает `current.json` из R2 через CDN без обращения к origin (S5-32), тайлы отдают Worker и R2; закешированные публичные ответы отдаются до 4 ч (`stale-if-error=14400`, схема — раздел 4.7). Поиск, новые маршруты, измерения и вход недоступны; пользователь видит баннер «сервис данных недоступен» (09). `measured` выключается kill-switch'ем; режим read-only — флаг конфигурации (документ 05, §12.3). `stale-if-error` ≤ 4 ч — не дольше SLA снятия тайлов, поэтому при простое origin отзыв не требует purge API-ответов. `s-maxage` не используется: на Cloudflare он отключает `stale-while-revalidate` и `stale-if-error`, а Always Online выключен по той же причине `[V]`. Поведение при Tunnel down и сохранение ETag при сжатии проверяет SP-04 (11.2 №34).

### 12.5. Учения (S6-03, S6-04, S6-37; IR15-3)

| Что | Периодичность |
|---|---|
| Restore-test = репетиция DR на DigitalOcean (раздел 11.4) | еженедельно |
| Полный RB-06 в изолированном окружении | один раз до публичного атласа, затем ежеквартально |
| Учения RB-05, RB-06, RB-07 | до публичного атласа (конец 1a) |
| Учение kill-switch (RB-08) | до публичного `measured` (конец 1b) и раз в полгода |
| Учения отзыва через edge на staging (IR15-3): отозванное значение не отдаётся через CDN дольше SLA — тайлы ≤ 4 ч, источник ≤ 1 рабочего дня | перед выходом 1a и раз в квартал |
| `egress-test` | еженедельно |
| Прочие runbook'и | настольный разбор |

## 13. Наблюдаемость

*Реализация шага 2 (2026-12-19, решение владельца; 17 §4):* вместо контура ниже — сервис `monitor` (сигналы Healthchecks) и UptimeRobot на `/readyz`. Из раздела 14.2 покрыты A1, A4, A7, A10, A11, A13, A14 (тревога по молчанию), A15 и частично A12, A16. Метрик, трейсов и Sentry нет. Порядок действий — [runbook](../runbooks/monitoring.md).

### 13.1. Контур

```text
Приложение (OTel SDK, JSON-логи) ──► alloy (OTLP :4317/:4318, docker-логи) ──► Grafana Cloud Free
                                      │  маскирование IP, relabel, сэмплирование
node, postgres, контейнеры ───────────┘
Sentry (без PII) · Healthchecks (heartbeat, dead man's switch) · внешний uptime-пробник
```

Alloy: приёмник OTLP, чтение логов Docker, экспорт метрик `prometheus.remote_write`, логов — Loki, трейсов — OTLP/HTTP в Grafana Cloud `[V]` (https://github.com/grafana/alloy, `docs/sources/collect/opentelemetry-to-lgtm-stack.md`); метрики хоста `prometheus.exporter.unix`, метрики PG `prometheus.exporter.postgres` `[V]`.

| Сигнал | Правила (D-16, §8.3 ADF) |
|---|---|
| Метрики | Hit ratio тайлов — **счётчики Worker в Workers Analytics Engine** (сэмплирование ≤ 1% `[E]`, цена `[U]`); R2-оверлеи — `cf-cache-status` (S6-25: Cache API не виден в Cache Analytics, не реплицируется и несовместим с tiered cache `[V]`; в SP-04 сравнение с кешем без Cache API — условие №42). Лейблов `user_id`, IP, `asn`, `prefix` нет. Метки процесса (`service.instance.id`) удаляются relabel'ом в Alloy, чтобы три процесса `api` не утраивали серии |
| Логи | IP маскируется **до** отправки: IPv4 до /24, IPv6 до /48 или HMAC (`loki.process`). Реальный IP клиента приходит в `CF-Connecting-IP`; в журналах `kamal-proxy` он маскируется так же |
| Трейсы | Head-sampling 10% + 100% ошибок и медленных (tail-sampling в Alloy, `[E]`) |
| Sentry | `send_default_pii=False`; query string и заголовки вычищаются в `before_send`; в конфигурации браузерного SDK — то же |
| RUM | Агрегаты LCP, INP, CLS, FPS, потеря WebGL-контекста; без cookie и идентификаторов; метки — класс устройства |
| Healthchecks | Heartbeat у периодических задач и у бэкапов, сгруппированные в ≤ 20 проверок (раздел 6.2); dead man's switch: «всегда сработавший» алерт Grafana шлёт ping — если алертинг Grafana умер, молчание вызывает page |
| Uptime | Пробник на минимальном VPS второго провайдера (Uptime Kuma) `[E]`: `/readyz` (БД) и `/health/data` (свежесть) через `app.<domain>`; интервал 60 с; page после 3 подряд неудач из 2 мест `[E]`. Бесплатные SaaS-пробники — как дополнительный; условия free-плана для коммерческого использования — `[U]` |

### 13.2. Бюджет серий Grafana Cloud Free (10 000 серий, 14 дней `[V]`)

| Источник | Серий `[E]` | Расчёт |
|---|---|---|
| Метрики хоста (`prometheus.exporter.unix`, урезанный набор) × 2 VM | ≈ 800 | 2 × ≈ 400; Stage 2: ≈ 500–1 000 на хост |
| PostgreSQL exporter | ≈ 450 | Stage 2: 300–600 |
| Docker-контейнеры (CPU, память, сеть) | ≈ 400 | ≈ 9 контейнеров × ≈ 40 (без `rpki-rp`) |
| HTTP RED приложения | ≈ 900 | ≈ 25 шаблонов маршрутов × 3 класса статусов × ≈ 12 серий гистограммы; **агрегация по процессам** |
| Очереди procrastinate | ≈ 30 | 6 очередей × 5 |
| Свежесть источников `data_age_seconds` | ≈ 50 | ≈ 12 источников × 4 |
| Провайдер измерений (лимиты, breaker, кредиты, ledger) | ≈ 40 | — |
| Счётчики Worker (WAE: hit ratio тайлов, p95 edge) и `cf-cache-status` для R2-оверлеев | ≈ 150 `[U]` | S6-25; детализацию и цену WAE уточняет SP-04 |
| RUM агрегатами | ≈ 200 | ≈ 3 метрики × 2 класса устройства × ≈ 10 бакетов + прочие |
| Alloy и `kamal-proxy` | ≈ 300 | — |
| **Итого** | **≈ 3 300** | 33% лимита; запас на рост лейблов |

Алерт: активные серии > 8 000 — ticket (`[S]` метрика использования Grafana Cloud). **Логи:** оценка ≈ 3–10 ГБ/мес при пределе 50 ГБ `[V]` — проверяется в первый месяц (средний ≈ 3 RPS × 300 Б ≈ 2,3 ГБ/мес для access-логов + приложение). **Трейсы:** 50 ГБ `[V]`; при 10% sampling вне риска `[E]`.

### 13.3. Метрики, обязательные в D-16

`data_age_seconds` по источникам и SLO свежести; глубина очередей и возраст самой старой задачи; по провайдеру — лимиты, breaker, кредиты, ledger; CDN hit ratio (счётчики Worker, WAE); p95 `api` в окно ingest; p95 проверки лимита (PG GCRA, порог 5 мс); RUM агрегатами; `restore_test_duration_seconds`; объём WAL-спула; лаг архива; доля отказов Squid.

### 13.4. Панели

1. **Продукт и SLO:** p95 по эндпоинтам относительно NFR, 5xx, два SLI доступности origin и burn rate (раздел 14.1), SLI ожидания измерения.
2. **Данные:** `data_age_seconds`, `/health/data`, RIB-версия, размер версий, длительность циклов (сборка — по определению S6-26).
3. **Очереди и воркеры:** глубина, возраст, длительность задач, повторы.
4. **Провайдер измерений:** бюджет часа и суток, 429, breaker, ledger.
5. **Хосты:** CPU, RSS app-хоста (с отметкой окон деплоя), диски, сеть.
6. **PG:** соединения, транзакции, блокировки, медленные запросы, WAL, лаг архива.
7. **Бэкапы и DR:** последний полный и дифференциальный, WAL, restore-test.
8. **Edge:** hit ratio тайлов, p95 edge, Worker, Tunnel.
9. **Стоимость:** разбор по статьям (раздел 16.4).

## 14. Алерты и SLO

### 14.1. SLO — что утверждено

**SLA в MVP нет, и до Phase 3 он не обещается** (S5-38, IR15-4). Платный SLA возможен только после ADR о HA (второй app-узел, реплика PG). Цели RTO ≤ 4 ч и SLO 99,0% действуют в рабочие часы; вне их — best effort и автоматика (раздел 14.3, S6-04).

| SLO | Цель | Источник | Окно |
|---|---|---|---|
| **Доступность origin API** | **99,0%** `[E]` | S5-38 | 30 дней |
| Свежесть BGP | staleness ≤ 10 ч в 95% времени | ADF §8.2, D-12 | 30 дней |
| p95 карточки / логического маршрута / приёма измерения / поиска | ≤ 200 / ≤ 500 / ≤ 300 / ≤ 100 мс | ADF §8.4 (D-24) `[E]` | 30 дней |
| p95 ожидания результата измерения | ≤ 2 мин при плановой нагрузке (G0-3) | D-24 | 7 дней |
| Тайлы | hit ratio ≥ 90% (единственный порог; 95% в P2 — ожидание); p95 с edge ≤ 100 мс, холодный ≤ 300 мс | D-24, G0-4, S6-25 | 30 дней |
| p95 проверки лимита (PG GCRA) | ≤ 5 мс; превышение — триггер Valkey | D-05, D-24 | 7 дней |
| RPO / RTO | ≤ 15 мин / ≤ 4 ч | D-15 | постоянно |
| Отзыв источника | тайлы ≤ 4 ч; источник целиком ≤ 1 рабочий день | D-29 | по событию |
| Restore-test | еженедельный, зелёный | D-15 | 7 дней |

**Вывод 99,0% из RTO.** Один DR-инцидент ≤ 4 ч за 30 дней ≈ 0,56% + ≈ 3 ч прочих простоев ≈ 0,44% → бюджет ошибок ≈ 1,0%. Цели Stage 2 — 99,5% и 99,9% — отклонены как несовместимые с RTO 4 ч при ежемесячном DR-инциденте (IR15-4). Своей цели доступности у карты (R2, CDN) нет: это зависимость от Cloudflare.

**SLI (два).** (1) Доля ответов `/v1/*` origin без 5xx; ответы 503 `DATA_REBUILDING` и 503 `SERVICE_READ_ONLY` считаются ошибками. (2) Доля успешных проверок внешнего пробника `/readyz`.

**Алерты.** Multiwindow burn rate при `SLO_AVAIL_TARGET = 0,99`: page — 14,4× за 1 ч и 5 мин; ticket — 6× за 6 ч и 30 мин `[S]`. Статические пороги (раздел 14.2: 5xx > 5% за 5 мин — page; > 1% за 30 мин — ticket) остаются страховкой. Свежесть — ticket при `data_age` > 10 ч, page > 16 ч. RPO — алерт при отставании архива WAL > 15 мин.

### 14.2. Алерты

Серьёзность: **P** — page (on-call в рабочие часы; вне часов — best effort и автоматика, раздел 14.3; круглосуточно только канал безопасности `measured`), **T** — ticket (рабочие часы). Пороги `[E]` калибруются в SP-04 и в первый месяц эксплуатации.

| № | Алерт | Условие | Сер. | RB |
|---|---|---|---|---|
| A1 | Origin недоступен | Внешний пробник: `/readyz` не отвечает 3 раза подряд из ≥ 2 мест | P | RB-12 |
| A2 | Ошибки API | 5xx > 5% за 5 мин (статический порог — страховка к burn rate A29) | P | RB-01 |
| A3 | Ошибки API, медленный | 5xx > 1% за 30 мин (страховка к A30) | T | RB-01 |
| A4 | PG недоступен | `pg_up = 0` 2 мин | P | RB-05 |
| A5 | WAL-архив | Лаг > 10 мин или ошибки `archive-push` > 10 мин; отставание > 15 мин — нарушение RPO-цели | P | RB-10 |
| A6 | WAL-архив, предупреждение | Лаг > 5 мин | T | RB-10 |
| A7 | Бэкап | Нет успешного полного бэкапа > 8 суток или дифференциального > 36 ч | T | RB-18 |
| A8 | Restore-test | Провал (раз) / провал два раза подряд | T / P | RB-18 |
| A9 | Диск data-хоста | > 75% / > 85% или заполнение < 24 ч | T / P | RB-10 |
| A10 | Диск app-хоста, рабочий каталог ingest | Свободно < 25% / < 15% | T / P | RB-10 |
| A11 | Свежесть данных | `data_age` RIB-вида > 10 ч / > 16 ч (два пропущенных цикла) | T / P | RB-04 |
| A12 | Свежесть прочих источников | `data_age` > 2× интервала / > 4× | T / P | RB-04 |
| A13 | Heartbeat пропущен | Периодическая задача не пинговала за период + grace | T (P — RIB-вид, WORM audit, бэкапы) | RB-04 |
| A14 | Dead man's switch | Нет ping «watchdog» | P | RB-18 |
| A15 | Нет текущей RIB-версии | `/health/data` = `rebuilding` > 45 мин | P | RB-03 |
| A16 | Очередь | Возраст самой старой задачи по очереди > 2× ожидаемого | T | RB-04 |
| A17 | SLO ожидания измерения | p95 > 2 мин за 30 мин | T | RB-09 |
| A18 | Бюджет провайдера | Часовой > 70% (порог платформы) / суточный > 90%; 429 | T / P | RB-09 |
| A19 | Egress-proxy | Недоступен, либо отказы Squid > порога | P (1b) / T | RB-16 |
| A20 | Перегрузка app-хоста | RSS > 75% (≈ 48 ГБ) устойчиво > 15 мин вне окна деплоя; либо p95 `api` в окно ingest > 1,5× нормы (триггер №18) | T | RB-11 |
| A21 | PG, триггеры Valkey (№5) | CPU PG > 60% (вне окон ingest); p95 проверки лимита > 5 мс; насыщение пула (ожидание соединения p95 > 50 мс или ≥ 90% занятости 5 мин `[E]`); origin > 500 RPS | T | раздел 17.2 |
| A22 | CDN | hit ratio тайлов < 90% (счётчики Worker, WAE) или p95 edge > 100 мс (G0-4); стоимость Worker > $30/мес — сигнал условия №17 | T | RB-19 |
| A23 | NFR | p95 карточки > 200 мс или логического маршрута > 500 мс за 15 мин | T | RB-01 |
| A24 | Серии метрик | Активные серии > 8 000 | T | раздел 13.2 |
| A25 | Затраты | Месячные расходы > 700 USD (предупреждение); > 2× оценки или > €1 500 — пересмотр | T | раздел 16.4 |
| A26 | Сертификат PG, токены | Срок < 30 суток | T | RB-13 |
| A27 | Лицензии | License watch нашёл изменение условий; WORM-выгрузка audit не прошла > 36 ч | T | RB-07, RB-10 |
| A28 | Kill-switch | Включён или выключен (информирование) | info | RB-08 |
| A29 | Burn rate SLO доступности, page | 14,4× при `SLO_AVAIL_TARGET = 0,99` за 1 ч и 5 мин | P | RB-01 |
| A30 | Burn rate SLO доступности, ticket | 6× за 6 ч и 30 мин | T | RB-01 |

### 14.3. On-call `[E]`

**SLA нет (S5-38), поэтому дежурство — в рабочие часы (пн–пт).** Недельная ротация devops → backend → архитектор (архитектор — 1,0 FTE). Вне рабочих часов — best effort и автоматика: kill-switch по алертам, CDN `stale-if-error` ≤ 4 ч, карта из R2, read-only. **Круглосуточно — только канал безопасности `measured`**: оповещение, цель реакции ≤ 12 ч `[E]`, первое действие — kill-switch. RTO 4 ч и SLO 99,0% — цели в рабочие часы; 24/7 — только с платным SLA (Phase 3). Эскалация: основной → резервный через 15 мин → архитектор через 30 мин. Канал — Telegram или push Grafana IRM (3 пользователя бесплатно `[V]`, Stage 2). Подтверждение P в рабочие часы — в пределах 15 мин. Постмортемы — для каждого P, без поиска виноватых. Владелец безопасности (D-17; devops 1,0 FTE: 0,75 эксплуатация + 0,25 безопасность, S6-03) — в цепочке эскалации по RB-16. Риск инцидента вне часов и пересмотр по 90 дням — в [15-risks-and-limitations.md](15-risks-and-limitations.md).

## 15. Runbook'и

Формат `docs/runbooks/RB-XX.md` в репозитории: триггер, диагностика, шаги, откат, проверка, контакты, ссылка на алерт. Ниже — перечень и ключевые шаги. Учения — раздел 12.5: RB-05, RB-06, RB-07 проходят учение до публичного атласа, RB-08 — до публичного `measured`; прочие runbook'и — настольный разбор (S6-03).

### 15.1. Перечень

| ID | Название | Триггер (алерт) | Владелец |
|---|---|---|---|
| RB-01 | Деплой, гейт и откат | A2, A3, A23, релиз | devops |
| RB-02 | Миграция схемы: сбой `lock_timeout`, откат | Ошибка шага expand | backend + devops |
| RB-03 | Нет текущей RIB-версии, пересборка, сверка `rib_version` | A15, restore | data + devops |
| RB-04 | Сбой или устаревание ingest | A11–A13, A16 | data |
| RB-05 | PITR: восстановление PG на момент времени | A4, ошибка данных | devops |
| RB-06 | DR на втором провайдере | Потеря площадки | devops + архитектор |
| RB-07 | Отзыв источника и снятие тайлов ≤ 4 ч | A27, решение юриста | security + devops |
| RB-08 | Kill-switch провайдера и измерений; учение | A28, инцидент | security |
| RB-09 | Бюджет Globalping исчерпан, 429 | A17, A18 | routing |
| RB-10 | Диск, WAL-архив, спул | A5, A6, A9, A10, A27 | devops |
| RB-11 | Перегрузка app-хоста, вынос ingest на отдельный хост (ADR) | A20 | devops |
| RB-12 | Падение Tunnel или origin; переход на AOP | A1 | devops |
| RB-13 | Ротация секретов и ключей | График, A26, инцидент | security + devops |
| RB-14 | Апгрейд PG, PostGIS, pgBackRest | График, security-патч | devops |
| RB-15 | Недоступность AX42 (заказ, замена) или площадки Hetzner; ветка «всё на DO» | SP-11, заказ | devops |
| RB-16 | Инцидент безопасности, `abuse@`, `egress-test` | Жалоба, A19 | security |
| RB-17 | Режим read-only | Работы на data-хосте, инцидент | devops |
| RB-18 | Провал restore-test и бэкапов, dead man's switch | A7, A8, A14 | devops |
| RB-19 | Деградация тайлов: региональные файлы или Bunny | A22 | devops + geospatial |

### 15.2. Ключевые шаги

**RB-01. Деплой и откат.**
1. Проверить окно: advisory lock сборки свободен, нет `ingest_run` в статусе `running` для сборки RIB-вида и топологии; время вне окон раздела 7.4 (hook `pre-deploy` делает это автоматически).
2. `netscope migrate --phase expand` (one-off), `kamal deploy`.
3. Гейт 10 мин: `/readyz`, 5xx, p95, возраст очереди.
4. Провал → `kamal rollback <предыдущая версия>`; схему не откатывать; создать задачу на причину.
5. SSE-клиенты переподключаются сами; убедиться по метрике активных потоков.

**RB-03. Нет текущей RIB-версии (`DATA_REBUILDING`).**
1. Подтвердить `/health/data = rebuilding`; `/readyz` должен быть 200.
2. Проверить MRT-кеш (≤ 72 ч) в Hetzner Object Storage; при отсутствии — свежая загрузка.
3. Запустить `netscope ingest run rib_view <partition>`; следить за `ingest_run`.
4. Проверить сверку `rib_version`: версия `published` без данных переведена в `lost`, `building` удалена (S5-62). После публикации (`COPY` → индексы → `ANALYZE` → валидация → смена указателя → `NOTIFY`) проверить p95 БД-части ≤ 50 мс.
5. Если сборка > 30 мин — применить лестницу D-26 (40–60 сессий → (peer, origin AS)); записать в 15.

**RB-05. PITR.**
1. Определить цель: момент времени `T` до события; остановить запись (RB-17), чтобы не потерять новые данные.
2. На отдельной VM (DO, не на prod): `pgbackrest restore --stanza=netscope --type=time --target='<T>' --delta`.
3. Проверить PG, выборочные счётчики; сохранить нужные строки (`pg_dump` таблиц).
4. Если нужна замена prod: остановить `postgres`, восстановить в каталог данных data-хоста, запустить, выполнить `pgbackrest check`, запустить новый полный бэкап.
5. UNLOGGED пусты — RB-03.
6. **До открытия трафика — повторная очистка (S5-65, FOP-20):** повторить удаление по реестру отозванных источников; повторно применить удаления аккаунтов и их snapshot'ов (S5-74, S6-22) и записи opt-out, сделанные после точки восстановления. Источник — `audit_event` заменяемой БД, если она доступна, и WORM-выгрузка audit. Механизм повторного применения задают 06 §18 п. 5 и 11 §12.2.

**RB-06. DR на втором провайдере (DigitalOcean).**
1. Решение: недоступна площадка Hetzner или data-хост невосстановим; объявить DR.
2. `tofu apply envs/dr` (VM, сеть, firewall, `cloud-init`); доступ — через Cloudflare Access.
3. На data-хосте DR: `pgbackrest restore` из **repo2**; цель — последний момент (RPO) или до события.
4. `kamal setup` с `servers` DR; образы из GHCR по digest; секреты — расшифровка SOPS ключом age из офлайн-копии.
5. `cloudflared` с **тем же токеном Tunnel** на DR-хосте: трафик пойдёт без смены DNS; на старом хосте Tunnel остановлен.
6. Пересборка RIB-вида — по RB-03 (свежая загрузка).
7. **До открытия трафика — повторная очистка** по реестру отозванных источников и повторное применение удалений аккаунтов, snapshot'ов и записей opt-out после точки восстановления (как в RB-05, п. 6).
8. Смоук (раздел 12.2), открыть трафик, записать фактическое RTO.
9. После возврата — перенос данных назад по плану, вывод DR из эксплуатации (`tofu destroy`).

**RB-07. Отзыв источника и тайлы ≤ 4 ч.**
1. `license_grant` отозван или решение юриста → пересчёт эффективной политики; сериализаторы сразу скрывают значения (fail-closed, `SOURCE_NOT_DISPLAYABLE`); растёт `policy_epoch`, меняется ETag (IR15-3; 07 §12).
2. `artifact_lineage` → список затронутых PMTiles, snapshot'ов, значений.
3. Исключить класс из манифеста: **перезаписать `current.json`** в R2 (манифест `manifest/<version>.json` остаётся историей) и сделать **purge его URL**; `GET /v1/map/layers` отдаёт ту же запись.
4. Пересобрать класс без источника; **удалить старые файлы из R2**.
5. Purge тайлов по URL (токен ограничен зоной тайлов); если Worker поддерживает проверку манифеста, класс вне манифеста не отдаётся даже из кеша `[U]`. Закешированные публичные ответы API (`stale-if-error` ≤ 4 ч) purge не требуют.
6. Проверка: запросы к старому URL возвращают 404 и из R2, и с edge. Фиксация в audit. Источник целиком — ≤ 1 рабочего дня.

**RB-08. Kill-switch.**
1. Админ-эндпоинт (внутренний, Cloudflare Access или сеть `internal`) выключает провайдера или `measured` целиком; событие в `audit_event`.
2. Новые измерения получают `PROVIDER_UNAVAILABLE`; ожидающие `expired` с refund; логические маршруты не затронуты («BGP-атлас»).
3. При необходимости заблокировать ключ у провайдера и ротировать его (RB-13).
4. Учение: включение и выключение на staging и prod до выхода 1b.

**RB-10. Диск, WAL, спул.**
1. Диагностика: `pgbackrest info`, размер спула, `archive_command` в логе PG, доступность repo1 и repo2.
2. Если repo недоступен: восстановить доступ; спул разгребётся сам. Если упёрлись в лимит очереди — немедленно полный бэкап после восстановления.
3. Если диск data-хоста > 85%: удалить версии RIB-вида, кроме текущей и предыдущей; временно увеличить диск или ротацию WAL.
4. Диск app-хоста: очистка рабочего каталога ingest и старых образов (`docker image prune` по списку).

**RB-11. Перегрузка app-хоста.**
1. Проверить RSS, p95 `api` в окно ingest (вне окна деплоя).
2. Если срабатывает триггер №18 (p95 > 1,5×; RSS > 75% ≈ 48 ГБ устойчиво; топологический набор > 2 ч) — вынос `worker-ingest` на **отдельный хост** через ADR (эфемерной ingest-VM нет, S6-01): развернуть `worker-ingest` (heavy) на новом хосте с подключением к PG по приватной сети; на app-хосте оставить `light`.
3. Запись в стоимость (раздел 16.3).

**RB-12. Tunnel или origin.**
1. Проверить статус Tunnel в панели и `cloudflared` на хосте; перезапуск.
2. Если Tunnel недоступен длительно: включить запасной вариант AOP — публикация 443, правила nftables по диапазонам Cloudflare с автообновлением, mTLS; `CF-Connecting-IP` доверять только от Cloudflare.
3. Пока origin недоступен — CDN отдаёт статику, тайлы и карту (`current.json`), закешированные публичные ответы — до 4 ч; баннер «сервис данных недоступен» в SPA (раздел 12.4).

**RB-13. Ротация.** По таблице 10.3 (включая ключ CI для `expire` repo2 и service token Access): сгенерировать новое значение, обновить SOPS, перешифровать, `kamal deploy` ролей, проверить, отозвать старое; запись в audit.

**RB-16. Инцидент безопасности.** Kill-switch (RB-08), изоляция хоста (отзыв доступа Cloudflare Access и отключение от приватной сети), сохранение логов, смена секретов (RB-13), уведомления по политике [11-security.md](11-security.md). `egress-test` вручную.

**RB-17. Read-only.** Флаг конфигурации в `api`; изменяющие запросы получают 503 `SERVICE_READ_ONLY`, GET работают; kill-switch измерений включается автоматически; SPA показывает баннер; подтвердить, что вход, snapshot'ы и измерения возвращают отказ, чтение работает. Снимать после завершения работ.

**RB-18. Бэкапы.** Проверить `pgbackrest check` и `info`; повторить бэкап; при повторном провале restore-test — расследовать причину до следующего запуска, не откладывать.

**RB-15. Недоступность AX42 или площадки.** Заказ или замена выделенного хоста через Robot — SP-11 (нед. 1–2); при отказе площадки или невозможности заказа — ветка условия №16: всё на DigitalOcean (раздел 16.2); app и data всегда в одной площадке. Хост разворачивается bootstrap'ом (`installimage`, `host-baseline.sh`), далее `kamal setup`; данные — RB-05.

**RB-19. Деградация тайлов.** Проверить Worker (hit ratio по счётчикам WAE, p95); план Б (G0-4): региональные файлы < 512 МБ (кешируются без Worker) или Bunny (0,01 USD/ГБ EU/NA, 0,03 Asia, 0,06 MEA, мин. 1 USD/мес `[V]`).

## 16. Стоимость

### 16.1. Строки бюджета

Основа — §8.1 ADF (D-20, R4.2, S6-38). Курс 1,12; цены без НДС. Точечная оценка — типичный месяц без повышения цен; она лежит внутри диапазона ADF. Часовые цены DigitalOcean — месячная цена / 730 ч `[E]`.

| Статья | Расчёт | Точечная оценка, USD/мес | Диапазон, USD/мес |
|---|---|---|---|
| 2 × Hetzner AX42 (app-хост, data-хост) | 2 × 99 EUR `[V]` ≈ 222 USD; setup 2 × 49 EUR — разово | 222 | ≈ 222 |
| staging, DigitalOcean 24/7 | Basic 4 vCPU / 8 ГиБ, 48 USD `[V]` | 48 | ≈ 48 |
| restore-test (он же репетиция DR), DO почасово | ≈ 8–20 ч/мес × почасовая цена VM нужного размера `[E]` | ≈ 3 | ≈ 2–5 |
| Hetzner Object Storage | 6,49 EUR/мес включает 1 ТБ хранения и 1 ТБ egress `[V]`; MRT-кеш 20–90 ГБ + repo1 + снимки — внутри квоты | ≈ 7 | ≈ 7 |
| repo2 (второй провайдер) | Backblaze B2 ≈ 6,95 USD/ТБ `[V]` × ≈ 0,2 ТБ ≈ 1,4 USD; при R2 ≈ 3,7 USD; + операции. Если repo2 окажется на R2, его объём — здесь | ≈ 3 | ≈ 3 |
| Cloudflare | Worker (Workers Paid) $5 `[V]`; включённые 10 млн запросов общие на аккаунт `[V]`: basemap ≈ 13,5 млн (16 §4.4) + маршрутизатор ≈ 4–6 млн `[E]`, сверх включённого ≈ 7 млн × $0,30 ≈ $2–3; R2 хранение ≈ 10–15 ГБ `[E]` (оверлеи 12–30 версий ≈ 3–9 ГБ + basemap `[U]`, 16 §4.4) — < $1; Class B сверх 10 млн — 0,36 USD/млн `[V]`; Tunnel, Pages, Turnstile `[U]`, Access ≈ ≤ 50 пользователей `[S]`. MVP ≈ $7–8 за Worker и R2 (16 §4.4) | ≈ 8 | ≈ 6–31 |
| Наблюдаемость | Grafana Cloud Free 0; Sentry Team $26–29, Developer — 1 пользователь `[V]`; Healthchecks Business $20 при > 20 проверок `[V]` (у нас ≤ 20 — раздел 6.2); VPS пробника ≈ 4–6 USD `[E]` | ≈ 40 | ≈ 30–55 |
| Домены, зона тайлов | `[E]` | ≈ 2 | ≈ 2 |
| Инструменты разработки и SaaS (новая строка) | GitHub Team, минуты Actions, почта `abuse@`/`security@`/`privacy@` `[E]` | ≈ 44 | ≈ 30–58 |
| Overlay-сеть | Tailscale Personal запрещён условиями; Access — в строке Cloudflare | 0 | 0 |
| **Сумма строк** | 222 + 48 + 3 + 7 + 3 + 8 + 40 + 2 + 44 | **≈ 377** | **≈ 350–430** |
| **Итого инфраструктура (ADF, D-20)** | | | **≈ 350–470** |

Разово ≈ 110 USD (setup 2 × AX42). Предупреждение — расходы > ≈ 700 USD/мес; пересмотр архитектуры — > 2× оценки или > €1 500/мес. **Потолок на MAU** (≤ €0,075 на MAU) достигается при MAU ≥ ≈ 6 тыс. Ориентир юриста ≈ 12–50 тыс. USD разово — вход C3 и в строки инфраструктуры не входит.

**Явный запас (FR-11).** Сумма строк — ≈ 350–430, утверждённый итог — ≈ 350–470. Разница — запас на рост цен и неучтённые мелкие статьи, а не ошибка.

### 16.2. Чувствительность, условие №16 и ревизии

- **Рост цен Hetzner.** Hetzner дважды поднимал цены в 2026 году (01.04 и 15.06) `[V]`. +30% к строке AX42 ≈ +67 USD — внутри итога и ниже порога предупреждения (≈ 700).
- **Условие №16 (S6-01, IR15-5).** Вся линейка Hetzner Cloud недоступна `[V, WebFetch]`: prod — 2 × AX42; staging, restore-test и DR — DigitalOcean. Если недоступны и выделенные хосты (или площадка не даёт связь между хостами), ветка — **всё на DigitalOcean ≈ 270–370 USD/мес** `[E]`; строки пересчитываются в SP-11. App и data остаются в одной площадке.
- **Ревизия 3.** Парк ориентиров геолокации — **0 в MVP**; ≈ 50–100 USD/мес и итог — только в Phase 1.5 по условию №29. Под-бакет Phase 1.5 ≈ $1–3 входит в строку измерений Globalping, не в инфраструктуру.
- **Что не входит:** команда (раздел 7.7 ADF), лицензии и юрист (лимит заказчика, G0-6, G0-7), измерения Globalping (≈ 0–50 USD + предоплата), НДС, Tailscale в ветке условия №40 (только платный тариф `[U]`), отдельный хост ingest по условию №18 (определит ADR).
- **Рост 50–100k MAU:** ≈ 650–1 000 USD/мес (ADF). Потолок ≤ €1 500/мес и ≤ €0,075 на MAU.

### 16.3. Что может вызвать превышение

| Фактор | Эффект | Реакция |
|---|---|---|
| Hit ratio тайлов < 90% | Операции Class B сверх 10 млн, задержки | RB-19, Bunny |
| Стоимость Worker > $30/мес | Сигнал плана Б для тайлов (условие №17) | RB-19 |
| Объём логов > 50 ГБ/мес | Переход на платный план Grafana | Снизить уровни, сэмплирование |
| Серии > 10 000 | То же | Раздел 13.2 |
| Heartbeat'ов > 20 | Healthchecks Business ≈ 20 USD | Группировка (раздел 6.2) |
| Вынос ingest на отдельный хост (условие №18) | Определит ADR | Пересмотр размера (условие №18) |
| Квартальная сборка basemap (ветка условия №37: Protomaps не подтверждает условия) | ≈ $5–20 за сборку `[E]` на почасовой VM DO; z0–10 (+ z11–12 по регионам) из OSM (ODbL) открытым профилем Protomaps basemap; формат PMTiles и стиль не меняются (09) | Письмо Protomaps не блокирует G0-4; OpenFreeMap — только dev |
| Restore-test на DO | ≈ 2–5 USD | — |

### 16.4. Контроль затрат (условие пересмотра №19)

Периодическая задача `default` 1-го числа (раздел 6.2) собирает расходы по API Hetzner (Robot `[U]`), DigitalOcean, Cloudflare и использованию Grafana Cloud, публикует отчёт и метрику «расходы / оценка». Порог пересмотра архитектуры — расходы > 2× оценки или > €1 500/мес; предупреждение — > ≈ 700 USD `[E]`.

## 17. Масштабирование и критерии пересмотра

### 17.1. Что утверждено в ADF

| Условие | Решение | Раздел |
|---|---|---|
| №5 — любой триггер SP-04 | Valkey 9.2.x за портами `Cache` и `RateLimiter` | 17.2 |
| №14 — образ PostGIS 3.7.x не проходит тесты | PostGIS 3.6.x | 5.1 |
| №15 — сборка или импорт зависимостей под Python 3.14 падают в SP-11 | Python 3.13 (отсутствие wheel условием не является) | 5.1 |
| №16 — Hetzner Cloud недоступен (S6-01); AX42 или площадка недоступны | Prod — 2 × AX42, staging/DR — DO; ветка «всё на DO» | 2.2, 16.2 |
| №17 — hit < 90% или p95 edge > 100 мс; стоимость Worker > $30/мес | Региональные файлы или Bunny | RB-19 |
| №18 — p95 `api` в окно ingest > 1,5×, RSS > 75% (≈ 48 ГБ) или топологический набор > 2 ч | Вынос `worker-ingest` на отдельный хост (ADR) | RB-11 |
| №19 — расходы > 2× оценки или > €1 500/мес | Пересмотр архитектуры | 16.4 |
| №21 — > 10⁹ строк/мес, > 300–500 ГБ, p95 аналитики > 2 с | ClickHouse | — |
| №36 — архив RIPE NCC не подходит для VRP | Routinator только по RRDP через egress-proxy | 4.5 |
| №37 — Protomaps не подтверждает условия | Собственная квартальная сборка basemap | 16.3 |
| №40 — Cloudflare Access не подходит для SSH | Tailscale (платный тариф) | 4.4 |
| №42 — кеш без Cache API лучше по hit ratio | Отказ от Cache API для basemap | SP-04 |

### 17.2. Valkey (условие №5): что включить

Триггеры SP-04: p95 проверки лимита > 5 мс; CPU PG > 60% (вне окон ingest); насыщение пула (ожидание соединения p95 > 50 мс или ≥ 90% занятости 5 мин `[E]`); origin > 500 RPS; больше одного app-хоста при p95 route/compare выше бюджета. Второй app-узел — CPU `api` ≥ 70% на ядро устойчиво при p95 выше бюджета `[E]`. При включении: контейнер `valkey` на app-VM, ACL, пароль, только приватная сеть, без персистентности; счётчики — `noeviction`, кеш — отдельный инстанс или политика вытеснения; Valkey не источник истины; сессии и логины остаются в PG; Lua GCRA (D-05). При падении Valkey кеш — fail-open, лимиты измерений — fail-closed через PG-квоты (DEVOPS-условия по C-06). Отсутствие Valkey не роняет `/readyz`.

### 17.3. Ориентиры Stage 2 (не утверждены в ADF 11.1)

| Ступень | Триггер | Что добавляется |
|---|---|---|
| 1 | > 10k MAU или требование SLA (платный SLA — только после ADR о HA, S5-38) | 2-я app-нода + балансировка (Tunnel с двумя коннекторами или балансировщик `[U]`); Valkey на одной ноде |
| 2 | Первые платные клиенты, PG — SPOF неприемлем | Асинхронная реплика PG в другом парке дата-центров; ручной promote по runbook (RTO ≈ 15–30 мин `[E]`) |
| 3 | SLA ≥ 99,9% с автофейловером | Patroni и etcd или pg_auto_failover; PgBouncer — **только** session-mode для слушателей |
| 4 | p95 > 300 мс вне EU | Read-реплики или второй регион |
| 5 | ≥ 3 триггеров k8s из 6 | Managed k8s или k3s (триггеры: > 6–8 сервисов; > 8–10 узлов; пик/среднее > 5× при отсутствии эффекта CDN; ≥ 3 команд; многорегиональность с автофейловером при SLA ≥ 99,95%; эфемерные окружения на PR) `[E]` |

Эти триггеры — ориентиры из `stage2/devops.md` §3.3 и §3.8; в ADF 11.1 их нет. Любой шаг — только через ADR [14-architecture-decisions.md](14-architecture-decisions.md).

## 18. Phase 0: что делает devops и когда стенд готов

### 18.1. SP-11 «Инфраструктура» — чек-лист (≈ 0,5 ИМ, ADF §7.7 `[E]`)

| № | Проверка | Критерий | При провале |
|---|---|---|---|
| 1 | Заказ 2 × AX42 в одном парке (нед. 1–2), аккаунты Hetzner Robot и DigitalOcean на юрлицо оператора (чек-лист дня 0); vSwitch между хостами | Хосты выданы, связь есть | WireGuard; ветка №16 — всё на DO |
| 2 | Образ PG 18 + PostGIS 3.7 + `btree_gist` + pgBackRest | `postgis_full_version()`, `CREATE EXTENSION`, запись и чтение WAL в repo; `btree_gist` по `bigint` проходит, по `inet`/`cidr` отклонён | PostGIS 3.6.x (№14) |
| 3 | glibc ≥ 2.38 в runtime-образе; `pytricia` собирается из sdist в builder-стадии; импорт pybgpkit-parser, rustworkx (если выбран), pytricia под Python 3.14 | Сборка и импорт проходят | Python 3.13 (№15) |
| 4 | Object Lock и versioning: Backblaze B2 — `[V]`, проверка на выбранном бакете (срок 14 дней для repo2; совместимость с pgBackRest); Hetzner Object Storage, R2 — `[U]` | Включение и проверка удаления | Схема раздела 11.3 без Lock |
| 5 | Cloudflare Tunnel и `kamal-proxy`; SSE через Tunnel (вместе с SP-04) | Heartbeat 15–20 с держит поток > 5 мин | AOP + allowlist |
| 6 | Механизм единого origin (раздел 4.2): Worker-маршрутизатор или Pages Functions; четыре пути; cookie `__Host-`; SSE; Set-Cookie; **S6-24:** IP в `api` равен реальному, подмена `X-Forwarded-For`/`CF-Connecting-IP` не работает, запрос без секретного заголовка — отказ | Все проверки зелёные | Вариант B |
| 7 | SSH через Cloudflare Access: ingress `ssh://`, `cloudflared access ssh --hostname %h`, service token CI, `ssh.proxy_command` Kamal; тариф Zero Trust `[U]` | Kamal по Access без входящих портов | Tailscale, платный тариф (№40) |
| 8 | Egress-proxy: Squid, allowlist по роли, ACL по docker-сети, IPv6-ACL, `egress-test` (в т. ч. `100.64.0.1`, `198.18.0.1`, `[::1]`, `[fc00::1]`, `[::ffff:169.254.169.254]`); загрузка снимка VRP через proxy | Все запрещённые направления закрыты | — |
| 9 | Kamal 2.12: сеть роли, `options`, `network` accessory, публикация портов `kamal-proxy` | Раздел 3.1 | Accessory для `worker-measure`; идентификация роли в Squid по учётным данным |
| 10 | Turnstile и Access: тарифные ограничения | Известны | — |
| 11 | Hetzner Object Storage: цены, endpoint, `uri-style` | Известны | — |
| 12 | Два-repo `archive-push` при недоступности одного repo; поддержка proxy в pgBackRest (11.2 №36); ключи repo2 (без delete у data-хоста, `expire` отдельным ключом) | Поведение известно, спул работает | Один repo + job копирования |
| 13 | Ограничения Healthchecks free (≤ 20 проверок), uptime-пробник | Число проверок ≤ лимита | Платный план (Business) |
| 14 | Письменный запрос Hetzner: допустимость активных измерений с их IP | Ответ получен | Измерения идут через Globalping (серверы Hetzner зондами не являются) |
| 15 | RAM data-хоста 64 ГБ при двух версиях RIB-вида; `shared_buffers`; `queueing_lock` procrastinate `[U]` | Критерий G0-10 в окне сборки (меряет SP-03); синтаксис `queueing_lock` проверен | Настройка → окна сборки → ступени D-26 |
| 16 | Заголовки кеширования (раздел 4.7): Tunnel down, ETag при сжатии, Cache Rules, Always Online off (вместе с SP-04, 11.2 №34) | Публичные GET отдаются из кеша до 4 ч при простое origin | Пересмотр схемы заголовков (05, 07) |

### 18.2. Walking skeleton: вклад devops

CI и деплой (SP-03/04/05 — по стандартам prod): окружение staging, миграции Alembic по D-25, fitness-функции раздела 2.6, Worker PMTiles с бенчмарком (G0-4), стенд нагрузочного теста всплеска 200 RPS на origin одновременно с окном ingest (SP-04) — на prod-хостах AX42, 60 + 40 сессий (S6-09). Это первая итерация CI/CD 1a.

### 18.3. Критерии выхода по инфраструктуре

| Этап | Критерий |
|---|---|
| Конец Phase 0 | SP-11 закрыт; G0-4 (нед. 8) и G0-10 (нед. 7) подтверждены на стенде — prod-хосты AX42; единственный текст критериев — ADF §7.1 и 12 §5.4, здесь не дублируется |
| 1a (публичный атлас) | Релиз по конвейеру; restore-test (= репетиция DR) зелёный 4 недели подряд; `egress-test` зелёный; панели и алерты A1–A16 работают; runbook'и RB-01, RB-03, RB-05, RB-10, RB-12 отработаны; учения RB-05, RB-06, RB-07 проведены; учение отзыва через edge на staging; данные свежее 10 ч в 95% времени; публичный периметр (L0, класс B/C) |
| 1b (публичный `measured`) | Учение kill-switch (RB-08); алерты A17–A19 отработаны; Turnstile и квоты; **подпись владельца безопасности** (D-17; devops 1,0 FTE); канал безопасности `measured` — круглосуточное оповещение (раздел 14.3) |

## 19. Замечания к утверждённым решениям

Утверждённые решения здесь не меняются. Предложения адресованы владельцам документов и финальному аудиту. Зеркало — в `issues` отчёта.

| № | Severity | Где | Суть | Предложение | Кому | Итог (Stage 6) |
|---|---|---|---|---|---|---|
| 1 | major | ADF §8.2, D-16; дайджест §5.6 | Числовая цель доступности (%) не утверждена. Без неё нельзя настроить burn-rate алерты и SLA обязательств; Stage 2 предлагал 99,5% (API) и 99,9% (тайлы) | До решения — статические пороги раздела 14.2. Решение архитектора или Stage 6: цель, окно, исключения. Числа Stage 2 не подавать как утверждённые | 14, 16, 15 | Решено в ревизии 4: S5-38 / IR15-4 — SLA в MVP нет; внутренний SLO origin API 99,0% за 30 дней (вывод из RTO), burn-rate алерты при `SLO_AVAIL_TARGET = 0,99`; 99,5% и 99,9% отклонены (раздел 14.1) |
| 2 | major | D-01, D-15, ADF §2.1, §8.1 («egress — через forward-proxy») | Правило «наружу только через egress-proxy с allowlist по домену» неприменимо к relying party RPKI: репозитории RRDP принадлежат сотням центров сертификации, а для `cloudflared` и pgBackRest — не HTTP-прокси. Размещение `rpki-rp` не определено ни в ADF, ни в 05 | Ввести роль `rpki-rp` в сети `rpki` без доступа к секретам, PG и приватной сети (исключение раздела 4.6); внести в таблицу runtime-ролей и в 05 §5.1; бюджет памяти +0,75 ГБ учтён в разделе 3.2. Решение: Routinator или rpki-client — SP-01/SP-11 | 05, 11, 14 | Решено в ревизии 4: S5-31 — роли `rpki-rp` и сети `rpki` в MVP нет; VRP — суточная задача `worker-ingest` через egress-proxy (архив RIPE NCC); исключения только `cloudflared` и pgBackRest; ветка условия №36 (разделы 4.5–4.6) |
| 3 | minor | D-15, DEVOPS-7 | «Второй провайдер без права delete» совместимо с `pgbackrest expire` только при отдельном job'е с ключом удаления. Компрометация data-VM без этого стирает оба repo | Схема раздела 11.3; остаточный риск при отсутствии Object Lock — в 15 | 11, 15 | Решено в ревизии 4: S5-70 п. 1 — ключ data-хоста к repo2 без delete; `expire` — ежемесячный job CI с отдельным ключом; Object Lock; остаточный риск (компрометация ключа CI для `expire`) → 15-risks-and-limitations.md (раздел 11.3) |
| 4 | minor | D-26, ADF §3.1 | После восстановления или аварийной перезагрузки UNLOGGED-таблицы пусты, а указатель `current_rib_version` (логическая таблица) указывает на них. Способ обнаружения не описан | Версия считается отсутствующей, если таблица пуста; либо в указателе хранится метка запуска PG (`pg_postmaster_start_time()`), которую сверяет приложение | 06, 05 | Решено в ревизии 4: S5-62 — указатель `current_rib_version` — UNLOGGED-singleton, очищается вместе с таблицами RIB-вида; реестр `rib_version` (logged) и сверка при старте и раз в 10 мин (разделы 6.1, 11.6) |
| 5 | minor | ADF §2.3 (триггер RSS > 75%); 05 §5.3 | Бюджет памяти графа в 05 учитывает удвоение только графа во время подмены. Rolling deploy Kamal удваивает весь контейнер `api` (≈ 1,25 ГБ) и может сам вызвать условие №18 | Измерять №18 вне окон деплоя; выкатку запретить в окна ingest (раздел 7.4); добавить в 05 | 05, 16 | Решено в ревизии 4: S5-70 п. 2 — деплой в окна ingest запрещён, hook по advisory lock; S6-07 — на app-хосте 64 ГБ, порог №18 ≈ 48 ГБ; удвоение `api` в измерение №18 не входит. Исправлено в документе (разделы 3.2, 7.4) |
| 6 | minor | ADF §8.3 «реестр субпроцессоров»; D-31 | Реестр: Cloudflare, Grafana Labs, Sentry, Hetzner, провайдеры измерений. Не перечислены: GitHub (CI, GHCR, Actions), провайдер overlay-сети (Tailscale при выборе), Healthchecks, провайдер uptime-пробника и VPS, второй провайдер бэкапов (B2 или R2), Cloudflare Access (1a) | Дополнить реестр в 11 и в политике приватности (критерий выхода 1b) | 11, 12 | Решено в ревизии 4: S5-70 п. 3 — реестр дополнен (GitHub, Healthchecks, провайдер пробника, второй провайдер бэкапов, DoH-резолвер, OIDC, Globalping); S6-01 — DigitalOcean; Tailscale и Cloudflare Access (SSH) — по выбору пути. Ведёт 11 §12.4 |
| 7 | nit | D-15 «входящих портов нет»; «SSH через WireGuard» | При самостоятельном WireGuard-хабе нужен входящий UDP 51820; при Tailscale входящих портов нет | Рекомендация раздела 4.4; выбор — SP-11 | 14 | Решено в ревизии 4: S5-70 п. 7 — SSH через Cloudflare Access по существующему Tunnel; входящих портов нет; Tailscale — запасная ветка (условие №40) (раздел 4.4) |
| 8 | minor | D-25; ADF §2.3 | «`postgres` + `pgbackrest` — accessory на data-VM» читается как два контейнера, но `archive_command` исполняет процесс PG, поэтому pgBackRest обязан быть в образе PG | Раздел 5.1: один контейнер, один образ | 05 | Решено в ревизии 4: S5-70 п. 4 — один контейнер `postgres` с pgBackRest в кастомном образе, бэкапы запускают таймеры хоста через `docker exec`. Исправлено в документе (раздел 5.1) |
| 9 | minor | D-04, D-26, 05 §7 | Прерванная задача `heavy` (сборка RIB-вида ≤ 30 мин) при деплое теряет прогресс; только окна выкатки защищают от этого | Раздел 7.4; при необходимости — контрольные точки сборки (backend) | 05, 06 | Решено в ревизии 4: S5-70 п. 5 — прерванная сборка (`building`) удаляется при старте `worker-ingest`; контрольные точки не вводятся, защита — окна выкатки (разделы 6.1, 7.4) |
| 10 | nit | D-15 («Compose + Kamal»); ADF §1 | Docker Compose фигурирует как инструмент dev; в prod развёртывание — Kamal (роли и accessories). Формулировка «Compose + Kamal» в prod может быть прочитана как два механизма | Использовать «Compose (dev) и Kamal 2 (staging, prod)» | 14 | Исправлено в документе: формулировка «Compose (dev), Kamal 2 (staging, prod)» (S5-70 п. 8; разделы 1.2, 5.3, 8.1) |
| 11 | minor | ADF §8.1 «Healthchecks» в 0–40 USD; D-16 | Число heartbeat'ов (раздел 6.2 — ≈ 18–22) достигает или превышает бесплатный лимит Healthchecks `[S]` | Платный план `[U]` — в запас строки наблюдаемости; либо группировка heartbeat'ов | 16 | Решено в ревизии 4: S5-70 п. 6 — heartbeat'ы сгруппированы в ≤ 20 проверок; при превышении — Healthchecks Business ≈ 20 USD (S6-38) (раздел 6.2) |
| 12 | minor | S5-31; раздел 4.5 | Правило egress требует ACL Squid «по исходной docker-сети», но Kamal 2.12 не гарантирует отдельных сетей для ролей `api`, `worker-ingest` (раздел 3.1, оговорка `[U]`); без них `src`-ACL не различает роли | Если роли не разносятся по сетям — идентификация по учётным данным прокси (принцип 1 раздела 4.5); проверка — SP-11 №9 | 05, 11 | Остаётся открытым → SP-11; при провале — учётные данные прокси |
| 13 | minor | S5-65, S5-70 п. 1; раздел 11.2 | `expire` для repo2 запускается ежемесячно, а срок хранения PITR-бэкапов — 14 дней: фактический срок в repo2 = 14 дней + интервал между запусками, что длиннее допустимого для отозванных источников | Либо еженедельный `expire` repo2 (то же ключ и Environment), либо принять срок и записать в 15; решает 11 с юристом в SP-01 | 11, 15 | Остаётся открытым → 15-risks-and-limitations.md |
| 14 | nit | S5-70 п. 1, FOP-22; раздел 11.5 | Object Lock в режиме compliance на срок класса данных несовместим с удалением данных отозванного источника из dual-write копий до срока | Исключить копии снимков отозванных источников из бакета с Lock либо ограничить срок блокировки 14 днями; решает 11 | 11 | Остаётся открытым → 15-risks-and-limitations.md |

## 20. Открытые вопросы

| № | Вопрос | Статус | Где закрывается |
|---|---|---|---|
| 1 | Заказ 2 × AX42 в одном парке, vSwitch (S6-01: линейка Hetzner Cloud недоступна `[V]`); выбор парка HEL1 или FSN1 | `[U]` | SP-11 (нед. 1–2); условие №16; [15](15-risks-and-limitations.md) |
| 2 | Цель доступности в % (замечание 19.1) | **закрыт** S5-38 / IR15-4: SLA нет, SLO 99,0% | [14](14-architecture-decisions.md) D-16, [16](16-performance-and-capacity.md) |
| 3 | Механизм единого origin: Worker-маршрутизатор или Pages Functions; `Set-Cookie`, SSE (FR-15(б)). Закрытие origin-hostname — секретный заголовок Worker, same-zone (S6-24) — **решено** | `[U]` для маршрутизатора | SP-04, SP-11; [15](15-risks-and-limitations.md) |
| 4 | Единый вендор края (Cloudflare: DNS, WAF, CDN, Pages, R2, Worker, Tunnel, Access): потеря аккаунта выходит за DR MVP | принимается как риск | [15](15-risks-and-limitations.md) |
| 5 | HTTPS-зеркала для RIR stats, RDAP и других источников, которые публикуют FTP | `[U]` | SP-01, SP-03; [03](03-data-sources.md) |
| 6 | Поведение pgBackRest при недоступности одного из двух repo; поддержка HTTP-прокси S3; Object Lock у Hetzner OS и R2 (у B2 — `[V]`, проверка на выбранном бакете) | `[U]` | SP-11 (11.2 №9, №36) |
| 7 | Условия GPL при публикации кастомного образа PG (Phase 3 или on-prem) | решено S5-27: образ приватный; публикация — только через ADR с условиями GPL | [14](14-architecture-decisions.md) D-03, D-25; юрист; 04 №12.11 |
| 8 | SSH через Cloudflare Access: тариф Zero Trust; ветка — Tailscale (платный тариф, условие №40) | решено S5-70 п. 7; тариф `[U]` | SP-11; [11](11-security.md) |
| 9 | Добавление Ansible при повторном дрейфе конфигурации хостов | условие | ADR |
| 10 | Подпись образов, SLSA: в ADF не утверждены | вне объёма | Stage 6 или [14](14-architecture-decisions.md) |
| 11 | Шифрование диска data-хоста (NVMe выделенного сервера) на уровне тома при bootstrap `[U]` | `[U]` | [11](11-security.md) |
| 12 | Условия архива RIPE NCC и ARIN RPA для снимков VRP; ветка условия №36 — Routinator только по RRDP (+0,75 ГБ RAM) | `[U]` | SP-01; [03](03-data-sources.md) §5.10 |
| 13 | Совместимость Kamal 2.12 с несколькими docker-сетями на роль; публикация портов `kamal-proxy`; синтаксис `kamal secrets extract`; `ssh.proxy_command` с `cloudflared access ssh` | `[U]` | SP-11 |
| 14 | Хранение образов приватных пакетов в GHCR: квота; PAT для pull | `[U]` | SP-11; [15](15-risks-and-limitations.md) |
| 15 | Запись в Hetzner Cloud: формулировки «scanning of foreign networks» и измерения — письменный запрос в support (`stage2/devops.md` §1.11) | `[U]` | SP-11, [11](11-security.md), [15](15-risks-and-limitations.md) |
| 16 | Объём WAL в сутки и размер спула | `[E]` | SP-03, первые недели 1a |
| 17 | RAM data-хоста (64 ГБ AX42, S6-01) при двух версиях RIB-вида (≈ 16 ГБ данных); ветка 32 ГБ снята | `[E]` | G0-10, SP-11, [16](16-performance-and-capacity.md) |
| 18 | НДС и юрисдикция оператора (влияет на стоимость и размещение) | G0-1a — чек-лист дня 0 (S6-08) | Заказчик |

## 21. Источники

**Утверждённые решения и выжимка**
- `research/stage4/architecture-decisions-final.md`: §2.3, §2.5, §8.1–8.4; D-02, D-04, D-05, D-15, D-16, D-17, D-25, D-26; реестры 10.6, 10.12–10.16; 11.1, 11.2; «Ревизия 3», «Ревизия 4» (части 1 и 2).
- `research/stage4/handoff-digest.md`: §3, §5.2, §5.5, §5.6, §7, §9, §10.
- `research/stage2/devops.md` и `research/verification/devops.md`; `research/stage3/review-devops.md`; `research/00-master-prompt.md` (раздел «Infrastructure»).
- Документы Stage 5: [03](03-data-sources.md), [04](04-technology-comparison.md), [05](05-system-architecture.md), [07](07-api-design.md).
- Реестры Stage 6: решения S5-18, S5-24, S5-26, S5-27, S5-30, S5-31, S5-32, S5-36, S5-38, S5-52, S5-62, S5-65, S5-68, S5-69, S5-70, IR15-3…IR15-5, S6-01, S6-03, S6-04, S6-07…S6-09, S6-12, S6-24…S6-26, S6-37, S6-38 (ADF 10.15, 10.16).

**Первоисточники `[V]`**
- Backblaze B2: https://www.backblaze.com/docs/cloud-storage-object-lock ; https://www.backblaze.com/docs/cloud-storage-application-keys
- Cloudflare Workers (цены и Cache API): https://developers.cloudflare.com/workers/platform/pricing/ ; https://developers.cloudflare.com/workers/runtime-apis/cache/
- PyPI `pybgpkit-parser` 0.25.0 (wheel `manylinux_2_38_x86_64`): https://pypi.org/project/pybgpkit-parser/
- Kamal и kamal-proxy: https://kamal-deploy.org/ ; https://kamal-deploy.org/docs/configuration/roles/ ; https://kamal-deploy.org/docs/configuration/accessories/ ; https://github.com/basecamp/kamal-proxy
- pgBackRest: https://pgbackrest.org/ ; https://pgbackrest.org/news.html ; https://github.com/pgbackrest/pgbackrest
- Grafana Alloy и Grafana Cloud: https://github.com/grafana/alloy ; https://grafana.com/pricing/
- Squid: http://www.squid-cache.org/Doc/config/http_access/ ; http://www.squid-cache.org/Doc/config/acl/
- tinyproxy: https://github.com/tinyproxy/tinyproxy
- Hetzner: https://www.hetzner.com/cloud/regular-performance/ ; https://www.hetzner.com/storage/object-storage/ ; https://www.hetzner.com/legal/cloud-server/ ; https://www.hetzner.com/dedicated-rootserver/matrix-ax/
- Провайдер Hetzner для OpenTofu: https://github.com/hetznercloud/terraform-provider-hcloud
- Cloudflare R2: https://developers.cloudflare.com/r2/pricing/ ; Cloudflare Tunnel и IP: https://www.cloudflare.com/ips/
- GitHub Actions: https://docs.github.com/en/billing/concepts/product-billing/github-actions
- PostgreSQL: https://www.postgresql.org/support/versioning/
- Protomaps: https://docs.protomaps.com/basemaps/downloads

**Вторичные `[S]`**
- Величины повышения цен Hetzner: https://www.tomshardware.com/tech-industry/hetzner-to-raise-prices-by-up-to-37-percent-from-april-1 ; https://theregister.com/on-prem/2026/02/24/hetzner-50-price-hike-no-fooling-from-april-1st/4547119
- Отложенная плата за self-hosted раннеры GitHub: https://dev.to/sengi_runners/github-actions-self-hosted-runner-pricing-2026-the-postponed-platform-charge-and-what-a-runner-dbf

**Не проверялось в этой сессии:** веб-страницы вендоров целиком (WebSearch и WebFetch при подготовке редакции Stage 6 не запускались; факты `[V]` о B2, Cloudflare и PyPI приняты из подтверждённых замечаний аудита со ссылками выше); все остальные такие утверждения помечены `[S]`, `[U]` или `[E]`.
