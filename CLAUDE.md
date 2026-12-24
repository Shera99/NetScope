# NetScope — правила проекта для Claude Code

**NetScope — Interactive Internet Infrastructure & Network Route Analysis Platform.** Веб-сервис показывает на карте, как трафик идёт из A в B (BGP-путь, traceroute, инфраструктура), почему именно так и насколько этому можно доверять.

Проект делают двое: **владелец** и **Claude**. Проект некоммерческий, пока владелец не решит иначе. Этот файл подгружается в каждую сессию и в каждого агента: общие правила здесь, а в определениях агентов — только специфика роли.

## Статус и план

- **Действующий план:** [docs/architecture/17-solo-plan.md](docs/architecture/17-solo-plan.md) (ADF, ревизия 5). Шаги:
  0. прототип BGP-таблицы;
  1. атлас локально;
  2. публичный атлас;
  3. измерения.
- **Текущий шаг:** подготовка к шагу 2 (шаги 0 и 1 закрыты). Шаг 0 — прототип BGP-таблицы — **завершён** (0.1–0.5). Замеры и выводы — [research/step0-measurements.md](docs/architecture/research/step0-measurements.md). Ждёт решения владельца: число сессий и сервер (после шага 1.1).
- **Шаг 1 (атлас локально) — идёт, начат с данных (1.1).** Готово: справочники iptoasn (реестр AS) и DB-IP Lite (гео по IP), ступень S3, имена AS в маршруте; топологический набор (соседство AS по всем сессиям с интервалами, позиции AS); 8 региональных коллекторов RIS; охват на 60 сессиях — S0–S3 52,8 %, S0–S2 15,2 % (research/step0-measurements.md §6–8). API `/v1` (1.2) начат: конверт `{data, meta, links}`, ошибки RFC 9457, кеш и ETag, OpenAPI под `/v1`, `GET /v1/routes` (`logical_observed`; p95 ≈ 26 мс на dev-данных). **С 2026-12-16 API и frontend идут вертикальными срезами** (решение владельца, 17 §5 шаг 1): каждый эндпоинт сразу подключается во frontend. Дизайн **утверждён владельцем 2026-12-16** (09 §7, прототип https://claude.ai/artifact/9sS4LMbZVSegciQDNFrnuM): тёмная тема, глобус по умолчанию и 2D, фокус маршрута, нумерованные AS на дуге, подписи только у городов с точками. Экран маршрута сделан (срез `/v1/routes` + frontend): MapLibre с глобусом и 2D, дуга с нумерованными AS, фокус, панель, состояния, mobile; в API добавлены `place` у концов и `registration_cc` у узлов. Срез 2 сделан: Lingui (строки через макросы, каталоги EN/RU; RU переведён 2026-12-20, переключатель EN/RU в шапке), `GET /v1/routes/{route_id}` (правило superseded) и `GET /v1/search` (модуль `search`: AS по номеру и имени, IP, префикс) с подсказками в полях A/B и ссылкой `?r=`. Срез 3 сделан: карточки AS, префикса и IP (07 §11.3–11.4) по постоянным интервалам `routing.ip_prefix`/`prefix_origin` (06 §8.2, дифф после сборки RIB-вида), Inspector во frontend, TanStack Router (`/as/$asn`, `/ip/$ip`, `/prefix/$ip/$len`) и Zustand. Срез 4 сделан: «Источники и атрибуция» — `GET /v1/sources` и `/v1/sources/{id}` (каталог, свежесть и статус считает модуль `sources`; пагинация по 07 §3.3, ETag по содержимому), Natural Earth внесён в реестр, панель `/sources` с ссылкой из блока «©»; списки соседей и префиксов AS выровнены по 07 §3.3 (`data` — массив, `meta.page`, `links.next`). Доступ к БД переведён на psycopg 3 async с пулом (ADF R5): p95 логического маршрута 6,4 мс (БД 5,7 мс) на 1200 парах, `GET /v1/routes` по HTTP — 11,6 мс. Срез 5 сделан: сравнение `GET`/`POST /v1/routes/compare` (домен — `routes/_internal/compare.py`: LCS, Jaccard, общие AS, окно, RTT_lb; все маршруты на одной версии RIB-вида), во frontend — набор сравнения `?c=` с кнопкой «Add to comparison», панель `/compare` (метрики, различия, общее), маршруты набора на карте в цветах слотов; подгонка карты на глобусе — по сферическому центру (`map/camera.ts`). Обновление данных по расписанию сделано (2026-12-17): воркер `netscope worker --role ingest` (procrastinate, схема `procrastinate` — миграция 0007), расписание 10 §6.2, догонялка пропущенных запусков при старте, сверка `rib_version`, справочники — только при новой версии у источника, сборки RIB-вида и топологии не идут параллельно (`BuildInProgressError`); упрощения локального шага (один процесс, без `ingest_run` и запасного источника) приняты владельцем 2026-12-17 — 17 §4, ADF ревизия 5, 10 §6.2а. Конвейер тайлов и подложка сделаны (2026-12-17): модуль `tiles` (BC8), выборка Protomaps (z7 локально), манифест `current.json` и `GET /v1/map/layers`, раздача nginx, во frontend — `pmtiles://` вместо GeoJSON Natural Earth. Города сделаны (2026-12-17): модуль `catalog` (BC2), GeoNames (страны, города c5000/c1000/c500, `name_ru`), поиск городов (латиница, транслит, русский; сначала сети, затем города), класс тайлов `open` на Tippecanoe, во frontend — наведение на город и выбор города в поиске (перелёт и подсказка «город — не сеть»). Слой IXP сделан (2026-12-17) до данных: `catalog.ixp` (миграция 0010), загрузчик IX-F, позиции по городам, ASN route server'ов в санитизации, класс `ixf`, IXP в карточке IP, слой с подписями (свои глифы). Allowlist IX-F (`IXF_ALLOWLIST`) пуст до решения владельца по research/ixf-allowlist.md (письма IXP — docs/letters/ixf.md). Слой ЦОД из OSM сделан (2026-12-17): `catalog.osm_telecom_object` (миграция 0011), выборка вручную `netscope ingest osm-telecom` (Overpass, не воркер — решение владельца), класс `open-osm`, во frontend — необязательный слой с флажком в легенде (`l=dc`). G0-4 шага 1 закрыт (2026-12-17, решение владельца): бюджеты JS проверяет `make web-budget` (в `web-check`), замер — `?perf=1` на `make web-preview`; Mac/Chrome 60/60 FPS, iPhone/Safari 58,8/58,8, карта за 1,5–2,0 с, трафик ≈ 0,85 МБ (research/step1-g0-4.md). На шаг 2: тайлы через CDN (hit, p95 edge), память телефона, повтор на iPhone SE и Android. Ревью шага 1 сделано (2026-12-17, research/step1-review.md): fail-closed по набору в API, атрибуция в карточках, набор антимеридиана и снимки Playwright на обеих проекциях, мелкие исправления; остальное — в шаг 2 (17 §5). **Шаг 1 закрыт 2026-12-17** (решение владельца, 17 §5) с оговоркой: данные IXP — по ответам IXP на письма (`IXF_ALLOWLIST`, затем `netscope ingest ixf`). Подготовка к шагу 2 (2026-12-17): остатки ревью сделаны (атрибуция RIS/RouteViews — логотип RIPE NCC ждёт письма `docs/letters/ripe-ncc.md`; версии источников в provenance; `routes.address_info`; ETag по `sources.data_version`; оговорки confidence; FF-04 на S0–S4; e2e сценария; контракт слоёв import-linter). Журнал аудита (`edge.audit_event`) при fail-closed — на шаге 2 вместе с модулем `edge` (решение владельца 2026-12-17). S3 по субрегиону UN M49 — по решению владельца. Шаг 2 (2026-12-17): продакшен-образ backend (`make image`, `make image-smoke`) и продакшен-compose (`compose.prod.yaml`: nginx отдаёт SPA и проксирует `/v1`, тайлы — R2 на поддомене, Tunnel — профиль `tunnel`; `make prod-smoke`) сделаны; бэкап БД — `pg_dump` раз в сутки → age → R2, хранение 14 сут (решение владельца 2026-12-17; сервис `backup`, runbook `docs/runbooks/restore.md`, `make backup-test`); CI — локальный (решение владельца 2026-12-17: облачного нет): `make ci`, хук `pre-push` (`make hooks` → `make ci-fast`), секреты — `make secrets`; модуль `edge` (2026-12-17, решение владельца — 17 §4): слой L1 (потолок одновременных расчётов маршрутов, `NETSCOPE_L1_ROUTE_SLOTS`, 503), журнал `edge.audit_event` (миграция 0012, append-only, секции по месяцу) с записью fail-closed и дедупликацией, заголовки безопасности и CSP в nginx; L0 — runbook `docs/runbooks/cloudflare.md`; L2 не делается; `source_set` на значениях (2026-12-18, 07 §8.1). политика приватности `/privacy` (2026-12-19); мониторинг (2026-12-19, решение владельца — 17 §4): сервис `monitor` → Healthchecks, UptimeRobot на `/readyz`, без Sentry и Grafana; выгрузка тайлов в R2 (2026-12-19): сервис `tiles-sync`, `make tiles-sync-test`, runbook `docs/runbooks/tiles.md`; настройка сервера и выкладка (2026-12-19): `scripts/server-setup.sh`, `scripts/deploy.sh`, `make server-test`, runbook `docs/runbooks/server.md`. Ревью локальной части шага 2 сделано, блокер и major исправлены (2026-12-19, research/step2-review.md). Подводные кабели — свой каталог, слой и карточка (2026-12-20, решение владельца — 17 §4). Реалистичный глобус — снимок NASA, звёзды, атмосфера (2026-12-22, решение владельца — 17 §4). Локальная часть шага 2 сделана; дальше — сервер, домен и аккаунты владельца. *Обновлять эту строку при смене шага.*
- **Объём.** Всё, чего нет в шагах 0–3, делается только по решению владельца. Документация описывает гораздо больше плана, и это не список задач.
- **Историческое ТЗ.** `docs/architecture/research/00-master-prompt.md` и `00-team-protocol.md` — ТЗ и протокол этапа проектирования. Запрет на реализацию оттуда снят решением владельца 2026-12-15. Как текущие указания их не исполнять.

## Источники истины (по убыванию приоритета)

1. **[17-solo-plan.md](docs/architecture/17-solo-plan.md)** — объём, порядок, сроки, бюджет, инфраструктура, упрощения решений.
2. **ADF** — [research/stage4/architecture-decisions-final.md](docs/architecture/research/stage4/architecture-decisions-final.md): устройство компонентов, решения D-01…D-31, реестры 10.12–10.16, разделы «Ревизия 1–5». Документ большой, поэтому место ищется по заголовку.
3. **Профильные документы:**
   - [05](docs/architecture/05-system-architecture.md) — модули и структура;
   - [06](docs/architecture/06-database-design.md) — схема БД;
   - [07](docs/architecture/07-api-design.md) — API;
   - [08](docs/architecture/08-network-routing-engine.md) — маршруты;
   - [09](docs/architecture/09-frontend-map-architecture.md) — frontend;
   - [16](docs/architecture/16-performance-and-capacity.md) — бюджеты;
   - [03](docs/architecture/03-data-sources.md) — источники и лицензии;
   - [11](docs/architecture/11-security.md) — безопасность.

**Отступать от решения молча нельзя.** Если код требует отступить от решения: остановиться, предложить владельцу варианты с рекомендацией. После согласия обновить ADF или 17 (и 14, если меняется ADR) в том же изменении, что и код.

## Неизменные принципы продукта

- **Три типа маршрута не смешиваются:** `logical_observed`, `measured`, `physical_inferred`. `physical_inferred` не реализуется.
- **В каждом ответе с маршрутом есть** `kind`, `provenance`, `confidence`, `representativeness`, `dataset_version`. В одном наборе нет смешанного `kind`. Проверяется контрактным тестом (FF-04).
- **Подстановка S0–S4 всегда подписана.** Confidence считает только API по таблице правил (D-21); клиент его не пересчитывает.
- **Только наборы данных из таблицы лицензий** (17 §4, D-29 упрощённо). У каждого набора есть атрибуция; при отсутствии права значение не отдаётся (fail-closed по набору).
- **Платформа не шлёт пакеты к целям и не делает своих DNS-запросов для PTR.** Измерения идут только через провайдера (Globalping) после TargetPolicy (шаг 3).

## Стек

Версии — из ADF §1. Зафиксированы в `backend/uv.lock` и проверены на каркасе 2026-12-15: Python 3.14.11 (запасной 3.13 не понадобился), FastAPI 0.168.1, Pydantic 2.14.4, SQLAlchemy 2.1.10, psycopg 3.3.10, procrastinate 3.12.0, Alembic 1.20.1, pybgpkit-parser 0.25.0, pytricia 1.3.0, rustworkx 0.18.1, PostgreSQL 18.7, PostGIS 3.7.0.

| Слой | Технологии |
|---|---|
| Backend | Python 3.14 (запасной — 3.13, если pytricia или pybgpkit-parser не соберутся), FastAPI, Pydantic v2, uvicorn |
| БД и доступ | PostgreSQL 18 + PostGIS 3.7, `pg_trgm`; psycopg 3 async + `psycopg_pool` — единственный драйвер и API доступа (решение владельца 2026-12-16, ADF R5); SQLAlchemy — только для Alembic; Alembic |
| Задачи | procrastinate на PostgreSQL. Задача ставится в той же транзакции, что и запись (D-04) |
| Домен | bgpkit-parser (MRT), rustworkx (граф AS), pytricia (LPM в батчах), GiST `inet_ops` в PG |
| Frontend | React 19, TypeScript strict, Vite, TanStack Query и Router, Zustand, Lingui, MapLibre GL JS (нативные слои; глобус по умолчанию и Mercator переключателем — решение владельца 2026-12-16, 17 §4), `@turf/*` в Web Worker |
| Карта и тайлы | Tippecanoe → PMTiles (файл на лицензионный класс), базовая карта Protomaps |
| Инфраструктура | Docker Compose (dev и prod), Cloudflare (CDN, Tunnel, R2), один сервер Hetzner (шаг 2) |

**Инструменты разработки** (зафиксированы в каркасе):
- backend: `uv`, `ruff` (линтер и форматтер), `mypy --strict`, `pytest` + `pytest-asyncio`, `import-linter`;
- frontend: `pnpm`, ESLint, `tsc --noEmit`, Vitest, Playwright.

**Frontend — версии на 2026-12-16:** Node 26.15 (LTS), pnpm 12.29, React 19.3.1, Vite 8.4.4, TypeScript 6.0.3 (не 7.x: typescript-eslint 8.76 поддерживает < 6.1), TanStack Query 5.108.7 и Router 1.171.0, Zustand 5.1.0, Lingui 6.13.0, MapLibre GL JS 6.22.0, openapi-fetch 0.17.0 и openapi-typescript 7.13.0, ESLint 10 (`strictTypeChecked`), Vitest 5.1.2. Router разбирает search-параметры без JSON (`parseSearchWith`/`stringifySearchWith` с тождественным разбором): ссылки вида `?a=80.81.192.1`.

**Всё запускается в Docker.** На Mac владельца инструменты не устанавливаются, хост не засоряется.

**Особенности окружения:**
- Образ `postgis/postgis` выпускается только под amd64. Поэтому PostgreSQL + PostGIS собирается своим образом поверх `postgres:18-trixie` (`docker/postgres/Dockerfile`), PostGIS ставится пакетом PGDG.
- Зависимости Python живут в Docker-томе `/opt/venv` (dev-образ `docker/backend/Dockerfile`), а не в `.venv` на хосте.
- Lingui 6.13: макросы компилирует `@lingui/vite-plugin` (`macroTransform: true`), Babel не нужен; каталоги `web/src/locales/{locale}/messages.po`, извлечение `make web-i18n`. Строки интерфейса — только через `<Trans>`/`t`/`msg`. Новая строка — сразу с переводом в `ru/messages.po` (полноту, подстановки и формы числа проверяет `src/i18n/catalog.test.ts`). Запросы при 503 с коротким `Retry-After` повторяет клиент (`api/retry.ts`). Язык: `?lang=`, затем localStorage, иначе EN.
- Frontend: сервис `web` (`docker/web/Dockerfile`), `node_modules` и хранилище pnpm — в Docker-томе `web-node-modules`, на хосте папка пустая. Vite опрашивает файлы (`watch.usePolling`): события ФС из bind mount macOS доходят ненадёжно. Воркер MapLibre задаётся явно (`setWorkerUrl` + `?url`): иначе после предсборки Vite он ищется не там. Vite проксирует `/v1` на `backend:8000`, `/tiles` — на сервис `tiles` (nginx раздаёт `data/tiles/public` с Range, как R2 за CDN на шаге 2). Подложка — PMTiles класса `base` через протокол `pmtiles://` (`addProtocol`, `metadata: false`); слои и атрибуцию SPA берёт из `/tiles/current.json` (`map/manifest.ts`), шаблон слоёв — `map/basemap.ts` (схема Protomaps v4: `earth`, `water`, `boundaries`). Типы API (`web/src/api/schema.d.ts`) генерируются `make web-types` и коммитятся; после изменения схемы API их нужно перегенерировать. Ручных DTO на клиенте нет.
- Модуль pybgpkit-parser импортируется как `pybgpkit_parser`. Основные классы: `Parser(url, filters, cache_dir)`, `RouteParser`, `Filter`. Для больших файлов — `iter_tuple_batches(fields, batch_size)`: проекция полей без объектов `Elem`; AS-путь приходит строкой.
- **Схема БД.** Миграции — `backend/migrations/` (Alembic). Таблицы версии RIB-вида (`routing.rib_view_vN`, `as_path_vN`, `rib_prefix_vN`) создаёт код `routing`, а не миграции (06 §8.4). Соединения для сборки — psycopg с `autocommit=True`: иначе `conn.transaction()` внутри неявной транзакции становится точкой сохранения.
- **Отличие от 06 §8.3:** `vantage_peer` уникален по (collector, peer_ip, afi). Одна сессия коллектора несёт оба семейства, а набор путей отбирается по семействам раздельно.
- **Санитизация путей (шаг 0)** упрощена: bogon-ASN — по границе распределённых диапазонов, а не по реестру IANA; route server'ы IX-F и разметка утечек — после загрузки IX-F и топологического набора (подробно — `routing/_internal/sanitize.py`).
- **Путь A→B** — модуль `routes`, лестница S0 → S1 → S2 → S3 → S4. S3: страна A — гео её IP по DB-IP, для ASN — страна регистрации из iptoasn (справочно); страна сессии — гео её IP (FR-6); до 3 путей. Субрегион UN M49 как вторая ступень S3 — позже. S2 берёт upstream-кандидатов и признак stub из топологического набора (`routing.as_adjacency`, `routing.as_position`; порог видимости ребра — ≥ 2 сессии), а пока его нет — из рёбер версии `as_edge_vN`. Точка B — IP или префикс; ASN и hostname — шаг 1. Запрос закрепляет версию (`pin_rib`) и читает её в одном соединении.
- **Доступ к БД (ADF R5, решение владельца 2026-12-16)** — только psycopg 3, без SQLAlchemy в runtime (он остался для Alembic). Путь чтения API — `AsyncConnection` из пула `AsyncConnectionPool` (`common/db.py`: `create_pool`, `fetch_all`/`fetch_one`); роутер получает соединение через `DbConn` (`app/api/deps.py`) и передаёт его в модуль. Модули в пути чтения соединений не открывают; CLI и инструменты берут своё соединение (`connect`). Пакетная загрузка (сборка RIB-вида, топология, справочники) — синхронный psycopg (COPY). Нет соединения или БД недоступна — `503 SERVICE_UNAVAILABLE`.
- **Воркер (procrastinate)** — `app/worker/`: `app.py` (приложение, очереди `ingest` и `default`, блокировка тяжёлых задач `ingest-heavy`), `tasks.py` (задачи и периодика 10 §6.2), `runner.py` (при старте: зависшие задачи, сверка `rib_version`, догонялка). Таблицы очереди — в схеме `procrastinate` (миграция 0007 из закреплённой копии `schema.sql` 3.12.0, `migrations/sql/`); `search_path` закреплён на функциях схемы и задан у соединений воркера. Обновление procrastinate — новая миграция с повтором `PIN_SEARCH_PATH`. Задачи вызывают только `<модуль>.public`; httpx воркер напрямую не импортирует (FF-02). Сборки RIB-вида, origin и топологии берут `pg_try_advisory_lock` (`routing/_internal/build_lock.py`): вторая сразу получает `BuildInProgressError`. Логи — JSON (`common/logging.py`).
- **Каталог (BC2)** — модуль `catalog`, схема `catalog` (миграция 0009): `country` (без геометрии — границы даёт подложка) и `city` по 06 §7 (`tier` по файлу выгрузки, `name_ru` из `alternateNamesV2`, `dataset_version_id` вместо `geo_source`). Загрузка — `netscope ingest geonames` (кеш `data/ref/geonames/<YYYYMMDD>/`, подмена каталога одной транзакцией). Поиск `search_cities`: сначала «начинается с» (частичные индексы `text_pattern_ops`), затем триграммы (`%` и `<%`); части городов (`PPLX`) и исторические поселения исключены из поиска и слоя. Класс тайлов `open` собирается при публикации манифеста из `catalog` (ревизия класса в имени файла: меняется содержимое — новая ревизия).
- **IXP (IX-F, 03 §6.2)** — только экспорты из `IXF_ALLOWLIST` (`sources/_internal/registry.py`, `IxfExport`: адрес с сайта самой IXP, условия, атрибуция, дата проверки); PeeringDB и IXPDB как источник адресов не используются. Загрузка `netscope ingest ixf` / `refresh_ixf` подменяет снимок IXP экспорта (без истории членства) и удаляет IXP вне allowlist. Route server — адрес с `services[].type = ixrouteserver` (флаг `routeserver` у участника — лишь пиринг с RS). Позиция — города площадок → GeoNames (точно, затем «имя + слово»), `city_id` без FK. Класс `ixf` версионируется по отпечатку содержимого каталога (снятие IXP меняет слой), атрибуция — по IXP. В карточке IP адрес участника даёт `ip_asn_source = ixf`.
- **ЦОД из OSM (06 §7.1, ODbL)** — `catalog.osm_telecom_object`: отдельная таблица и класс `open-osm`, с другими источниками не сливаются (Collective Database). Выборка — один запрос `OVERPASS_QUERY` к публичному overpass-api.de (`ingest/_internal/osm_telecom.py`; текст запроса — в `used_for` источника, это «способ получения выборки»), повторы при 429/502/503/504 через 30/60/120/240 с. Запускает владелец, в воркере задачи нет. Версия — `osm@<timestamp_osm_base>`. Во frontend слой выключен по умолчанию; атрибуция OSM — пока он включён.
- **Подводные кабели (решение владельца 2026-12-20)** — свой каталог: `catalog/data/cables.json` (факты вручную, ссылки на открытые источники; TeleGeography, Infrapedia, submarinenetworks.com, map.kmcd.dev и Wikipedia как источник запрещены тестом; Wikipedia и список map.kmcd.dev — только указатели, что проверить в первоисточнике, данные из них не копируются) и `cables_geo.json` (строит `tools/build_cables.py` по Natural Earth и GeoNames: после правки фактов перестроить, иначе `CableDataError`). `netscope ingest cables` или старт воркера (`refresh_cables`); класс тайлов `cables` (source-layer `cables`, `landings`), `GET /v1/cables/{id}`, `/cable/$cableId`, поиск по названию — `search_cables` (тип `cable` в `/v1/search`). Линии условные, с маршрутами не связываются.
- **Тайлы (BC8, D-08)** — модуль `tiles`: классы PMTiles (`_internal/classes.py`; сейчас `base` — выборка Protomaps), сборщик Tippecanoe (`build_vector_tiles`, GeoJSONSeq через stdin), публикация `publish_manifest`: файл класса — жёсткая ссылка на вход в `data/tiles/public`, артефакт и lineage — `sources.artifact`, версия — `tiles.tile_manifest` (`body` = `current.json`), затем `manifest/<N>.json` и атомарная замена `current.json`; без изменений новая версия не создаётся, файлы прежних версий живут 7 суток. Классы собираются независимо: сбой одного оставляет его прежний слой и заканчивается `TilePublishError` после публикации остальных. Класс не собирается, если источник не публичен или приостановлен (`SOURCE_NOT_DISPLAYABLE`). Выборку подложки делает `ingest` (`pmtiles extract` сборки `build.protomaps.com`, только схема v4; момент данных — срез OSM из метаданных). Tippecanoe 2.79.0 и pmtiles 1.31.2 — в образе backend (версии и SHA-256 закреплены в `docker/backend/Dockerfile`). `GET /v1/map/layers` отдаёт ту же запись (отсутствующие поля — `null`). Файлы отозванного класса удаляются при публикации сразу, `--drop-old` — все прежние версии. В прод каталог `public/` повторяет в R2 сервис `tiles-sync` (bash + rclone, `docker/tiles-sync`): заголовки кеша ставит он, Python в R2 не ходит.
- **Вид карты (решение владельца 2026-12-22)** — снимок NASA Blue Marble: класс `imagery` (растр WebP 512 px z0–5; `tiles/_internal/raster.py` на Pillow, загрузка `ingest/_internal/imagery.py`, SHA-256 файла закреплён; меняется обработка — новая `_REVISION`). Во frontend `map/imagery.ts`; порядок слоёв — закладки `FILL_END`, `IMAGERY_END`, `BORDERS_END` в `style.ts`; звёзды — `map/starfield.ts` (canvas под картой, вне шара холст MapLibre прозрачен). В `base` остаются только слои и свойства, которые рисует `basemap.ts` (`KEPT_LAYERS`, `KEPT_PROPERTIES` в `ingest/_internal/basemap.py`): новое в стиле — добавить туда и поднять ревизию. Первая загрузка на Retina — 1,36 МБ из 1,5: новый слой, видимый при входе, — с замером.
- **Лицензионная политика в API (D-29, 07 §8.1)** — `app/api/policy.py`: наборы со статусом `suspended`/`withdrawn` (`sources.withheld_sources`, зависимость `Withheld`) читаются на каждом запросе; объект на них — 404, вариант пути убирается, поле — `null` + `*_reason_code = SOURCE_NOT_DISPLAYABLE`; набор входит в ETag (`policy_token`). Новое поле из источника — сразу с правилом в presenter и тестом в `tests/test_api_withheld.py`. Объект со значениями из нескольких наборов несёт `source_set` (`schemas/lineage.py`, `policy.source_set`), инварианты — `tests/test_api_source_set.py`. Предки варианта пути — `routes.variant_sources`: архивы его сессий и справочники выбора S3 (`PathVariant.selected_by`); отозванные наборы в выборе не участвуют — сценарии `routes` получают `withheld`.
- **Playwright** — только в контейнере `web-e2e` (образ `mcr.microsoft.com/playwright:v<версия>-noble` = версия `@playwright/test`; свой том `node_modules`: glibc, а у `web` — musl). Стенд без тайлов — `web/e2e/harness.html`; эталоны — `web/e2e/__screenshots__` (коммитятся). Vitest берёт только `src/**/*.test.ts`.
- **Edge (BC11)** — модуль `edge`: `public.py` — `ConcurrencyLimiter` (L1), `AuditEvent`/`record_events`/`ensure_partitions`, `AuditDeduper`. В API: `app/api/limits.py` (`route_slots(request, n)` вокруг расчёта маршрутов и сравнения, после проверки `304`), `app/api/audit.py` (отметки политики → `edge.audit_event` после ответа; сбой записи только логируется). Политика отмечает срабатывания через `ContextVar` (`policy_hits.note_withheld`), новое правило fail-closed — с `note_withheld`. Заголовки безопасности — `docker/web/security-headers.conf` и `csp-*.conf` (подключаются в каждый `location`); воркер MapLibre — `.mjs`, тип задан в `nginx.prod.conf`.
- **Мониторинг** — `netscope monitor [--once]` (`app/monitor`: `checks.py` — правила, `runner.py` — цикл и сигналы), вызовы наружу — `integrations.public`. Проблема — сигнал успеха не шлётся, только `/log`. Обязательные наборы — `checks.WATCHED` (iptoasn и IX-F устаревают законно). Новая фоновая служба или набор с расписанием — добавить проверку и строку в `docs/runbooks/monitoring.md`. Адреса проверок — секреты, в лог не пишутся.
- **Сервер и выкладка** — образы собираются на сервере, рабочий тег `local`, копия с тегом коммита — для отката (3 последних). PostgreSQL в проде останавливать только чисто (`stop_grace_period`, без `live-restore`): после SIGKILL UNLOGGED RIB-вид пуст. `data/sessions.json` создаётся вручную (`select-sessions`), в бэкап не входит. Новый сервис в `compose.prod.yaml` — добавить в `services` (и свой образ — в `IMAGES`) `scripts/deploy.sh`.
- **Приватность** — политика `/privacy` (`web/src/panels/PrivacyPanel.tsx`) описывает фактическую обработку: новый лог, провайдер, мониторинг, cookie или запись в браузер — правка текста и `POLICY_UPDATED` в том же изменении. Оператор и адрес — `OPERATOR_NAME`, `PRIVACY_EMAIL` в `.env.prod` (в git их нет). Логи nginx — без IP и запроса, проверяет `make prod-smoke`.
- **Логи API** — JSON; access-лог uvicorn выключен, строку на запрос пишет middleware: метод, шаблон пути, статус, время — без IP и query.
- **Границы модулей в SQL** — `tests/test_module_boundaries.py`: код модуля обращается только к таблицам своей схемы, чужие данные — через `<модуль>.public` (import-linter SQL не видит).
- **IP и префиксы из ввода** разбирает только `common/net.py` (`parse_ip`, `parse_network`): `ipaddress` принимает зону IPv6, PostgreSQL — нет. ETag: `If-None-Match` сравнивается слабо (nginx при сжатии ставит `W/`), в тег входит отпечаток кода (`common/build.py`).
- **Bash-скрипты** с `set -e`/`pipefail`: не писать `… | grep -q` в условии (SIGPIPE превращает «нашёл» в «нет») и не вызывать функцию как `f || …`, если она полагается на `set -e` (он внутри отключается) — только отдельным процессом.
- **API `/v1`** — `app/api`: `routers/` (тонкие: сценарий — функция `public.py` модуля, например `routes.route_by_id`, `routes.compare`, `routing.as_profile`), `schemas/`, `presenters/`, `errors.py` (ReasonCode 07 §4.3, TransportCode §4.4, обработчики, перевод доменных исключений: `DataRebuildingError` → 503, `RouteNotFoundError` → 404, `EndpointUnresolvedError`/`NoRouteError`/`DuplicateRouteError` → 422, `MeasuredRouteError` → 401), `deps.py` (`DbConn`, `require_app_origin`), `envelope.py` (конверт, `req_`+ULID, `build_meta`, `POLICY_EPOCH`), `caching.py` (ETag по отпечатку данных `sources.data_version` — выпуск и версии справочников, проверка `304` до расчёта; `public_get`, `Cloudflare-CDN-Cache-Control`, без `s-maxage`), курсор списков — `paging.py` (`c1.<base64url(offset)>`). Формат `route_id` — `routes/_internal/route_id.py`. `dataset_version` в ответе — `release_id` выпуска; `policy_epoch` = 0, пока нет пересчёта политики. Подробности `detail` в Problem — по-английски, сообщения модуля `routes` (русские) идут только в CLI. Контрактные тесты — `tests/test_api_routes.py`, включая проверку описаний и примеров всех полей схемы.
- **Справочники:** iptoasn (PDDL) — реестр AS `routing.autonomous_system`; DB-IP City Lite (CC BY 4.0, атрибуция — ссылка на db-ip.com на страницах с результатами) — `geo.ip_geo_dbip`, подмена версии через загрузку в `_load` и переименование. iptoasn обновлялся 2026-11-01, а не ежечасно, как в 03 §7. Реестр IANA AS Numbers и делегирования RIR не подключены: их условия в 03 не подтверждены.
- **Префиксы и origin** — постоянные `routing.ip_prefix` и `routing.prefix_origin` (интервалы `tstzrange`, 06 §8.2): дифф в `build_rib_version` до публикации выпуска (≈ 3 мин на 60 сессиях; иначе карточки закрепили бы прежние origin под новым ETag), LPM и IP→AS для карточек идут отсюда, а не из UNLOGGED RIB-вида. Вместо `open_run_id` — `open_version` (журнала `ingest_run` нет).
- **Маршруты по умолчанию** (`0.0.0.0/0`, `::/0`) в RIB-вид не попадают: иначе сессия без префикса B «находила» бы путь через default.
- **Сеть ненадёжна:** архивы обрывают соединения, поэтому HEAD и скачивание повторяются (3 попытки, докачка с места обрыва), а `build-rib` по умолчанию работает по MRT-кешу.
- **Тесты со схемой** пишут в отдельную базу `netscope_test`; фикстура `migrated_db` пересоздаёт её под каждый тест.
- RIB-дампы ищутся по шаблонам адресов архивов RIS (`bview`, раз в 8 ч) и RouteViews (`rib`, раз в 2 ч), без BGPKIT Broker (17 §4, D-12). Данные лежат в `data/` (не коммитится), в контейнере — `/app/data`.

## Структура репозитория

Эскиз — [05 §4.5](docs/architecture/05-system-architecture.md). Модули создаются по мере надобности шага, а не все сразу.

```text
backend/
  netscope/
    common/                 # общее ядро: конфигурация, логирование, фабрика сессий БД, идентификаторы, время
    sources/ ingest/        # BC1: реестр источников и оркестрация загрузок
    catalog/                # BC2: справочник объектов (страны, города, IXP, ЦОД)
    routing/                # BC3: RIB-вид, prefix→origin, смежность AS, граф AS
    routes/                 # BC6: конечные точки, S0–S4, RouteSet, confidence, compare
    search/ tiles/ geo/     # BC9, BC8, BC5
    edge/                   # BC11: rate limiting, кеш, идемпотентность
    integrations/           # исходящие вызовы к сервисам: Healthchecks; провайдеры измерений — шаг 3
    measurements/ identity/ # BC4, BC10 — шаг 3
      <модуль>/public.py    # публичный интерфейс и DTO модуля
      <модуль>/_internal/   # домен, репозитории, адаптеры — импорт извне запрещён
    app/
      api/                  # HTTP: main, deps, errors, envelope, caching, paging
        routers/            # эндпоинты /v1: разбор запроса → сценарий модуля → presenter → кеш
        schemas/            # Pydantic-схемы ответов
        presenters/         # результат модуля → схема ответа
      cli/                  # CLI netscope: main и группы ingest, routing, routes, tiles
      worker/               # точки входа воркеров, регистрация задач
      monitor/              # проверки сервера и данных, сигналы мониторинга
  migrations/               # Alembic, expand/contract
  tests/
web/                        # SPA
docs/architecture/          # документация, диаграммы
scripts/                    # вспомогательные скрипты
```

**Точки входа одного образа:** `netscope api`, `netscope worker --role ingest`, `netscope worker --role measure` (шаг 3), `netscope monitor`, `netscope migrate`. Каждая загрузка доступна и как CLI-команда.

**Где что лежит** (05 §4.5): сценарий — функция `<модуль>/public.py` (реализация `_internal/service.py`), правила домена — `_internal/`; роутер — только разбор запроса, вызов одного сценария, presenter и кеш; presenter — отображение в схему ответа; доменные исключения в коды HTTP переводит `app/api/errors.py`. Логики данных и SQL в роутерах нет.

## Правила модулей (05 §4.2–4.3, проверяются import-linter — FF-01)

- **Схема и данные.** Модуль владеет своей схемой PostgreSQL, писать в неё может только он. Чужие данные читаются через `<модуль>.public` или опубликованный VIEW. Импорт `_internal` чужого модуля запрещён.
- **HTTP.** Модули не знают об HTTP: роутеры и точки входа воркеров живут в `app/`. Наружу ходят только `ingest` и `integrations` (FF-02).
- **Зависимости.** Без циклов, только по таблице 05 §4.3:
  - `common` — ни от чего;
  - `edge` и `integrations` → `common`;
  - `sources` → `common`, `edge`;
  - `catalog` → `sources`;
  - `routing` → `sources`, `catalog`;
  - `geo` и `search` → `sources`, `catalog`, `routing`;
  - `tiles` → `sources`, `catalog`;
  - `routes` → `sources`, `catalog`, `routing`, `geo`, `measurements`, `search`;
  - `ingest` — оркестратор поверх остальных.

## Соглашения по коду

**Python**
- Типы везде, `mypy --strict` без `Any` без причины. DTO и настройки — Pydantic v2 (`pydantic-settings`).
- Комментарии и docstring модулей, классов и функций — на русском.
- **OpenAPI уровня senior** (глобальное правило владельца для FastAPI):
  - метаданные приложения и `openapi_tags`;
  - у каждого эндпоинта — `summary`, docstring, `response_model`, `response_description`, `responses` с примерами ошибок;
  - у полей схем — `Field(description=..., examples=...)`;
  - пример модели;
  - описаны конверт ответа и формат ошибок.
- Ошибки API — RFC 9457 (`application/problem+json`) с `reason_code` из каталога 07.
- Конфигурация только из env. В репозитории лежит `.env.example`; секретов в коде и в git нет.
- Миграции Alembic по схеме expand/contract. Применённые миграции не редактируются.
- Логи структурированные. Персональные данные (IP пользователей, токены) в логи не пишутся.

**Frontend**
- TypeScript strict, без `any`. Серверное состояние — TanStack Query, клиентское — Zustand.
- Геометрия (densify, антимеридиан) — в Web Worker. Строки интерфейса — через Lingui.
- Бюджеты JS: критический ≤ 180 КБ gz; до первого кадра карты ≤ 800 КБ gz на desktop и ≤ 700 КБ gz на mobile (FF-10).

## Критерий «готово»

1. Новая логика покрыта тестами:
   - unit — домен;
   - интеграционные — против PostgreSQL в Docker Compose;
   - контрактные — API, включая поля FF-04.
2. Зелёные backend-проверки: `ruff`, `mypy`, `pytest`, `import-linter`. Для frontend — линтер, `tsc`, Vitest. Всё сразу, с диаграммами и поиском секретов — `make ci`.
3. Если менялись диаграммы — `scripts/check-mermaid.sh`.
4. Код маршрутов и RIB-вида сверяется с бюджетами:
   - p95 логического маршрута ≤ 500 мс;
   - БД-часть ≤ 50 мс;
   - поиск ≤ 100 мс;
   - карточка ≤ 200 мс.
5. В отчёте — какие команды запускались и что они вывели. «Готово» без запуска проверок не говорится.

## Команды

Из корня репозитория; всё выполняется в Docker. Полный список — `make help`.

```bash
make build       # собрать образы: backend dev, PostgreSQL 18 + PostGIS
make migrate     # применить миграции схемы БД (alembic upgrade head)
make sync        # поставить зависимости в том /opt/venv (после изменения uv.lock)
make lock        # обновить uv.lock после правки pyproject.toml
make check       # критерий «готово»: ruff, формат, mypy, import-linter, pytest (с БД)
make ci          # локальный CI: check, web-check, diagrams, secrets (облачного CI нет)
make hooks       # хук pre-push: make ci-fast перед git push
make test-unit   # тесты без БД
make api         # API на http://127.0.0.1:8000, Swagger — /v1/docs
make db-check    # версии PostgreSQL и PostGIS
make server-test # настройка сервера и выкладка в контейнере Debian с systemd
make psql        # консоль БД
make diagrams    # рендер и сверка Mermaid-диаграмм
make web         # API и frontend: http://127.0.0.1:5173
make web-install # зависимости frontend в Docker-том
make web-types   # типы API frontend из /v1/openapi.json
make web-i18n    # каталоги строк интерфейса (Lingui extract)
make web-check   # ESLint, tsc --noEmit, Vitest, бюджеты JS (make web-budget)
make web-preview # продакшен-сборка :4173 для замера карты ?perf=1 (G0-4; телефон — PREVIEW_BIND=0.0.0.0)
make web-e2e     # Playwright (сервис web-e2e): снимки антимеридиана и сценарий «найти → построить → сравнить» (нужны backend и данные)
make tiles       # подложка Protomaps (z7: качает ~191 МБ, хранит 38) и манифест слоёв карты
make worker      # воркер загрузок по расписанию (в фоне: docker compose up -d worker)
make jobs        # очередь воркера: задачи за сутки и ждущие
```

Загрузка данных (через `docker compose run --rm backend uv run --frozen netscope …`):

```bash
netscope ingest fetch-rib -c rrc00 -c route-views2   # последние RIB-дампы в MRT-кеш data/mrt/
netscope ingest select-sessions --v4 20 --v6 10      # статистика сессий и набор путей → data/sessions.json
netscope ingest build-rib [--refresh]               # собрать и опубликовать версию RIB-вида (по кешу; --refresh — свежие дампы)
netscope ingest reference [--refresh]               # справочники: реестр AS (iptoasn) и гео по IP (DB-IP Lite)
netscope ingest build-topology [--refresh]          # топологический набор: соседство AS по всем сессиям (раз в сутки)
netscope ingest build-origins                       # интервалы prefix → origin по текущей версии RIB-вида (догрузка)
netscope ingest geonames [--refresh]               # страны и города GeoNames в каталог
netscope ingest ixf                                 # экспорты IX-F allowlist: IXP, LAN, участники
netscope ingest osm-telecom                         # ЦОД и станции высадки из OSM (Overpass, вручную, ~2 мин)
netscope ingest cables                              # каталог подводных кабелей (файлы пакета, без сети)
netscope ingest imagery                             # снимок Земли NASA в тайлы (один раз, ~30 с, ~2 ГБ памяти)
netscope tiles publish                              # классы PMTiles и манифест слоёв карты
netscope routing lookup 8.8.8.8                      # наблюдаемые пути сессий к адресу B
netscope routes path AS6939 8.8.8.8                  # логический путь A→B: подстановка S0–S4 и достоверность
netscope ingest prune-cache --max-age-hours 72       # удалить старые дампы
```

Замер скорости и охвата маршрутов (в контейнере backend): `uv run --frozen python tools/bench_routes.py --pairs 300 --out /app/data/bench.json`.

Разовая команда в контейнере: `docker compose run --rm backend uv run --frozen <команда>`.

## Окружение

- **Mac владельца:** 16 ГБ RAM, Docker Desktop с лимитом 8 ГБ. Прототип рассчитан на 10–30 BGP-сессий. Обработанные MRT-дампы удаляются, бюджет диска задаётся на шаге 0.
- **Внешние API.** Ключи и токены Globalping, Cloudflare и Hetzner — только у владельца, через `.env`, который не коммитится.

## Инструменты Claude

- **Serena** — основной способ читать и править код (глобальное правило). При первой задаче с кодом активировать проект.
- **Context7** — документация библиотек. Если квота исчерпана — сказать об этом вслух и взять официальную документацию.
- **Агенты** `.claude/agents/netscope-*`. Основной код пишется в главной сессии. Агенты нужны для параллельных независимых задач и независимого ревью. Перед закрытием шага — ревью `netscope-independent-reviewer`.

| Агент | Модель | Для чего |
|---|---|---|
| `netscope-principal-architect` | Opus | Интерфейсы модулей (`public.py`) до реализации, вопросы проектирования, изменения ADR и плана |
| `netscope-routing-engineer` | Opus | `routing`, `routes`: RIB-вид (логика), подстановка S0–S4, confidence, сравнение |
| `netscope-data-engineer` | Sonnet | `sources`, `ingest`, `catalog`: загрузчики, схема, миграции, сборка RIB-вида |
| `netscope-backend-architect` | Sonnet | `app/api`, `app/cli`, `app/worker`, `common`, `edge`, `search`; позже `integrations`, `identity` |
| `netscope-frontend-architect` | Sonnet | `web/`: SPA, карта, сравнение, панели |
| `netscope-geospatial-engineer` | Sonnet | `tiles`, `geo`, геометрия каталога, базовая карта |
| `netscope-devops-engineer` | Sonnet | Docker, CI, сервер, Tunnel, бэкапы, мониторинг |
| `netscope-performance-engineer` | Sonnet | Замеры и бенчмарки: облегчённый G0-10, бюджеты frontend |
| `netscope-security-engineer` | Sonnet | Безопасность: заголовки, лимиты, валидация, TargetPolicy (шаг 3) |
| `netscope-independent-reviewer` | Opus | Ревью кода и шагов на соответствие плану, ADF и этому файлу; код не правит |
| `netscope-infra-researcher`, `netscope-product-analyst`, `netscope-fact-checker` | Opus / Sonnet | Только исследования: письма, лицензии, проверка фактов; код не пишут |

## Git

- **Коммиты и push** — только по команде владельца. Ветка `main`, remote `origin` → `github.com:Shera99/NetScope`.
- **Сообщения коммитов** — на русском, без подписи об авторстве ИИ.
- **Не коммитятся:** дампы MRT, сгенерированные тайлы, `.env`, локальные настройки Claude.
- **Репозиторий публичный, код — под AGPL-3.0-only** (`LICENSE`, решение владельца 2026-12-24). Новая зависимость — с совместимой лицензией; чужой файл в репозитории — вместе с текстом его лицензии и строкой в README.

## Документация

- **Решение изменилось** → 17 или ADF (и 14) обновляются в том же изменении, что и код.
- **Диаграммы:** при правке `docs/architecture/diagrams/*.mmd` встроенный блок в документе меняется так же; проверка — `scripts/check-mermaid.sh`.
- **README.** `README.md` в корне — главная страница публичного репозитория: на английском и короткая (решение владельца 2026-12-24, вместо глобального правила о README на русском). Обновляется, когда меняются запуск, эндпоинты, источники данных или возможности; подробности — в `docs/`, а не в README.
