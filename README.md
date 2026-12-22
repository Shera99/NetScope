# NetScope

**Interactive Internet Infrastructure & Network Route Analysis Platform**

NetScope — веб-сервис для desktop и mobile. Он показывает на карте, как трафик идёт из точки A в точку B, почему именно так и насколько этому можно доверять. Наблюдаемые BGP-пути, измерения traceroute и инфраструктура интернета (IXP, ЦОД, страны и города) собраны на одной карте. У каждого маршрута указано, откуда взяты данные и насколько он достоверен.

> **Статус:** идёт шаг 1 плана — атлас локально. Шаг 0 (прототип BGP-таблицы) завершён. Готовы данные (RIB-вид по 60 сессиям 11 коллекторов, топология AS, справочники iptoasn и DB-IP Lite), API `/v1` (маршрут A→B, поиск, карточки AS, префикса и IP, источники) и frontend: карта-глобус с маршрутом, карточки и страница «Источники и атрибуция» (`/sources`).

## Возможности (план)

- **Атлас интернета** — карта с IXP и ЦОД; поиск по AS, IP, префиксу, городу и IXP; карточки объектов.
- **Маршрут A→B** — наблюдаемый BGP-путь по данным RIPE RIS и RouteViews. Если прямого наблюдения нет, путь строится честной подстановкой с пометкой (уровни S0–S4).
- **Сравнение маршрутов** — до 8 маршрутов на карте: общие AS, IXP, задержки.
- **Измерения** — трассировка MTR через Globalping; hop'ы на карте и в списке.
- **Происхождение и достоверность** — в каждом ответе указаны тип маршрута, источники данных и уровень доверия.

## Принципы

- **Три типа маршрута не смешиваются:**
  - логический — наблюдаемый в BGP;
  - измеренный — traceroute;
  - физический — предполагаемая прокладка. В MVP его нет.
- **Неопределённость показывается, а не скрывается.** Подстановка и грубая геолокация всегда подписаны.
- **Используются только источники, чья лицензия разрешает такое использование.** У каждого есть атрибуция.

## Стек (планируемый)

| Слой | Технологии |
|---|---|
| Backend | Python, FastAPI, procrastinate (очередь на PostgreSQL), bgpkit-parser, rustworkx |
| Данные | PostgreSQL 18 + PostGIS |
| Frontend | React, TypeScript, Vite, MapLibre GL JS |
| Карта | Tippecanoe → PMTiles, базовая карта Protomaps |
| Инфраструктура | Docker Compose, Cloudflare (CDN, Tunnel, R2), Hetzner |

## Документация

| Документ | Что внутри |
|---|---|
| [docs/architecture/README.md](docs/architecture/README.md) | Оглавление архитектурной документации и правила чтения |
| [00-executive-summary.md](docs/architecture/00-executive-summary.md) | Концепция, ключевые решения, ограничения |
| [17-solo-plan.md](docs/architecture/17-solo-plan.md) | Действующий план реализации: шаги, бюджет, риски |
| [14-architecture-decisions.md](docs/architecture/14-architecture-decisions.md) | ADR: решения, альтернативы, условия пересмотра |
| [diagrams/](docs/architecture/diagrams/) | Mermaid-диаграммы: архитектура, потоки данных, маршрутизация, ER, развёртывание |

## Требования

- Docker с Docker Compose (Docker Desktop на macOS). Всё остальное — Python, uv, PostgreSQL, линтеры — работает в контейнерах.
- `make` (на macOS входит в Command Line Tools).

## Запуск

**Через Docker (основной способ):**

```bash
make build      # образы backend и PostgreSQL 18 + PostGIS
make sync       # зависимости Python в Docker-том
make api        # API на http://127.0.0.1:8000
```

**Продакшен-образ** (шаг 2, 10 §5.1): `make image` собирает `netscope/app:local` — цель `prod` того же `docker/backend/Dockerfile`: venv и код внутри образа, без компилятора и uv, пользователь UID 10001, точка входа `netscope` (`api`, `worker --role ingest`, `migrate`). Только `linux/amd64` (у pybgpkit-parser есть лишь x86_64-wheel), на Mac сборка идёт через эмуляцию. `make image-smoke` проверяет образ на dev-БД: импорт доменных пакетов, `migrate`, `/healthz` и `/readyz`.

**Продакшен-окружение** — `compose.prod.yaml` (один сервер, 17 §4): `db`, разовый `migrate`, `api`, `worker`, `web` (nginx: SPA и прокси `/v1` на `api`, один origin) и `cloudflared` (профиль `tunnel`). Входящих портов нет: снаружи — только Cloudflare Tunnel → `web:8080`. Тайлы раздаёт R2 за CDN на поддомене `TILES_ORIGIN`, выгружает их сервис `tiles-sync` ([docs/runbooks/tiles.md](docs/runbooks/tiles.md), проверка без аккаунтов — `make tiles-sync-test`). Переменные — [.env.prod.example](.env.prod.example) (на сервере — `.env.prod`, не коммитится):

```bash
docker compose -f compose.prod.yaml --env-file .env.prod --profile tunnel up -d
```

**Сервер и выкладка.** `scripts/server-setup.sh` настраивает чистый сервер (Docker, вход только по ключам, ufw, обновления), `scripts/deploy.sh [<коммит>]` на сервере собирает образы, применяет миграции, заменяет контейнеры и проверяет сайт; откат — та же команда с прежним коммитом. Первый запуск по шагам — [docs/runbooks/server.md](docs/runbooks/server.md), проверка обоих скриптов в контейнере — `make server-test`.

**Бэкап БД** — сервис `backup` (образ `docker/backup`, команда `netscope-db`): `pg_dump` раз в сутки в `BACKUP_AT` (UTC) без данных UNLOGGED (RIB-вид пересобирается воркером), шифрование age, выгрузка rclone в бакет R2, хранение `BACKUP_RETENTION_DAYS` (14) суток. Восстановление — [docs/runbooks/restore.md](docs/runbooks/restore.md); `make backup-test` проверяет бэкап и восстановление на dev-БД (сверка ревизии Alembic и числа строк, пустые UNLOGGED, `503 DATA_REBUILDING` до пересборки).

**Мониторинг** — сервис `monitor` (`netscope monitor`): раз в 5 минут проверяет `api`, воркер, диск, свежесть данных и загрузки и шлёт сигналы в Healthchecks; сайт снаружи проверяет UptimeRobot по `/readyz`. Настройка и порядок действий при тревоге — [docs/runbooks/monitoring.md](docs/runbooks/monitoring.md). Разовая проверка: `netscope monitor --once` (код выхода 1 — есть проблемы).

Локально без Tunnel и данных: `make prod-smoke` поднимает стек на `http://127.0.0.1:8088` и проверяет SPA, маршруты SPA, `/v1`, конфигурацию nginx и заголовки безопасности; `make prod-down` останавливает (тома `netscope-prod` сохраняются).

**Защита (модуль `edge`, шаг 2):**
- **Лимиты.** L0 — одно правило Cloudflare по IP на `/v1/*`, настраивается в панели ([docs/runbooks/cloudflare.md](docs/runbooks/cloudflare.md)). L1 — потолок одновременных расчётов маршрутов на процесс `api` (`NETSCOPE_L1_ROUTE_SLOTS`, по умолчанию 7; сравнение из n маршрутов занимает n), сверх — `503 SERVICE_UNAVAILABLE` с `Retry-After`.
- **Журнал аудита** `edge.audit_event`: только дописывается (триггер), секции по месяцу создаёт воркер. Когда лицензионная политика скрывает значение, отвечает `404` или убирает вариант пути, пишется `license.source_not_displayable` — раз в час на набор и эндпоинт, без IP и запросов пользователя.
- **Приватность:** политика — `/privacy`. Оператор и адрес для вопросов задаются при сборке (`OPERATOR_NAME`, `PRIVACY_EMAIL` в `.env.prod`), без них образ `web` не собирается. Логи `api` и nginx не содержат IP, запроса и User-Agent.
- **Заголовки** (nginx): CSP (у SPA — скрипты только свои; у `/v1/docs` и `/v1/redoc` — ещё cdn.jsdelivr.net), HSTS, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `nosniff`.

**Frontend** (React + Vite, тоже в Docker; зависимости — в Docker-томе `node_modules`):

```bash
make web-install   # зависимости frontend (pnpm) в Docker-том
make tiles         # подложка карты: выборка Protomaps до z7 (качает ~191 МБ, хранит 38) и манифест слоёв
make web           # API и frontend: http://127.0.0.1:5173, запросы /v1 проксируются на API
```

Экран маршрута — по утверждённому дизайну (тёмная тема):
- **Карта:** глобус по умолчанию, 2D (Mercator) переключателем. Подложка — суша, вода и границы стран из выборки Protomaps (PMTiles, класс `base`); спорные границы — пунктиром. Слои и их файлы SPA берёт из манифеста `/tiles/current.json`, атрибуция «Protomaps © OpenStreetMap» видна всегда, пока подложка на карте.
- **Логический путь:** светящаяся точечная дуга от A к B. Все сети пути пронумерованы, у транзитных их место на линии схематично.
- **Фокус:** если вариантов пути несколько, на карте только выбранный, «Show all» показывает все.
- **Панель:** уровень подстановки S0–S4, достоверность и репрезентативность, сети по порядку со страной регистрации, основания уровня, источники и атрибуция.
- **Состояния:** выбор сети при MOAS, цель вне таблицы маршрутов, пересборка данных, скрытая гипотеза S4.
- **Подсказки поиска** в полях A и B: AS по имени и номеру, IP и префикс с origin, подводные кабели по названию (пометка «Cable», выбор открывает карточку; пробелы и дефисы не важны, опечатка допустима), затем города (GeoNames, латиницей и по-русски, с пометкой «City»). Город — не сеть: его выбор перемещает карту к городу, подсвечивает его и подсказывает, что указать как A или B. При наведении на карту видно название города под курсором. Управление с клавиатуры: стрелки, Enter, Escape.
- **IXP:** точки IXP из экспортов IX-F allowlist с подписями (свои глифы Noto Sans, OFL — `web/public/fonts`), размер — по числу участников, при наведении — имя и число сетей; в карточке IP адреса из LAN IXP — IXP, LAN-префикс и сеть участника по IX-F.
- **ЦОД и станции высадки (OSM):** необязательный слой, по умолчанию выключен — флажок в легенде (`?l=dc`). Точки `telecom=data_center` (~4,9 тыс.) и кольца `telecom=cable_landing_station` (62), при наведении — имя и оператор; подпись «OSM, неполно», атрибуция «© OpenStreetMap contributors» — пока слой включён.
- **Глобус:** снимок Земли NASA Blue Marble с рельефом суши и дна, атмосфера и условное звёздное небо; вблизи (zoom 6–7) снимок сменяется векторной картой.
- **Подводные кабели:** слой включён сразу, выключатель — в обозначениях (`?l=nocables`). Линии и точки высадки — из собственного каталога главных систем, линии условные. Клик по кабелю открывает карточку `/cable/<id>`: год, длина, владельцы, точки высадки, ссылки на источники. Пока на карте маршрут, слой скрыт.
- **Карточки (Inspector):** `/as/174`, `/ip/8.8.8.8`, `/prefix/8.8.8.0/24` открывают карточку в панели, маршрут остаётся на карте. Номера AS в пути — ссылки на карточки. Из карточки: «Use as A», «Route to here (B)».
- **Ссылка на маршрут:** «Copy link» даёт `?r=<route_id>`, она открывает ровно этот вариант пути.
- **Язык:** строки — через Lingui, каталоги `web/src/locales/{en,ru}`. Переключение — кнопками EN/RU в шапке или ссылкой `?lang=ru`; выбор хранится в браузере. Новые строки: `make web-i18n`, затем перевод в `ru/messages.po`.
- **Mobile:** карта сверху, панель снизу.

Пример: http://127.0.0.1:5173/?a=80.81.192.1&b=133.242.0.1 — A, B и проекция хранятся в URL, ссылкой можно поделиться. API и frontend идут вертикальными срезами: каждый новый эндпоинт сразу подключается в интерфейсе.

**Нативно** (если на машине есть uv, Python 3.14 и PostgreSQL 18 с PostGIS):

```bash
cd backend
uv sync
NETSCOPE_DATABASE_URL=postgresql+psycopg://netscope:netscope@127.0.0.1:55432/netscope uv run netscope api
```

## Переменные окружения

| Переменная | Где | По умолчанию | Назначение |
|---|---|---|---|
| `NETSCOPE_DATABASE_URL` | backend | задаётся в `compose.yaml` | DSN PostgreSQL, драйвер psycopg 3 (`postgresql+psycopg://…`), обязательна |
| `NETSCOPE_ENV` | backend | `dev` | Окружение: `dev`, `test`, `prod` |
| `NETSCOPE_DB_CONNECT_TIMEOUT_S` | backend | `3` | Таймаут соединения с БД, секунды |
| `NETSCOPE_DB_POOL_MIN_SIZE` | backend | `2` | Пул соединений API: сколько держать открытыми |
| `NETSCOPE_DB_POOL_MAX_SIZE` | backend | `20` | Пул соединений API: потолок на процесс (ADF §1 — не больше 20) |
| `NETSCOPE_DB_POOL_TIMEOUT_S` | backend | `5` | Сколько ждать свободное соединение пула, секунды; дольше — `503 SERVICE_UNAVAILABLE` |
| `NETSCOPE_DB_STATEMENT_TIMEOUT_MS` | backend | `5000` | Потолок одного запроса к БД в процессе API, мс; дольше — `503`. Загрузок и миграций не касается |
| `NETSCOPE_L1_ROUTE_SLOTS` | backend | `7` | Слой лимитов L1: одновременных расчётов маршрутов на процесс API (сравнение из n маршрутов занимает n); больше — `503 SERVICE_UNAVAILABLE` + `Retry-After` |
| `NETSCOPE_APP_ORIGINS` | backend | `http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:4173,http://localhost:4173` | Origin приложения через запятую: анонимный `POST /v1/routes/compare` с другим `Origin` — `403 CSRF_FAILED` |
| `NETSCOPE_DATA_DIR` | backend | `data` (в compose — `/app/data`) | Каталог данных: MRT-кеш, статистика сессий, набор путей |
| `NETSCOPE_MRT_CACHE_MAX_AGE_HOURS` | backend, worker | `72` | Воркер удаляет из MRT-кеша дампы старше этого срока, часы (08 §5.1: ≤ 72 ч). Набор дампов 11 коллекторов — около 1,6 ГБ каждые 8 ч, за 72 ч — до ~15 ГБ |
| `NETSCOPE_BASEMAP_MAX_ZOOM` | backend, worker | `7` | Верхний zoom выборки подложки Protomaps: скачивается z6 — 45 МБ, z7 — 191 МБ, z8 — 566 МБ, z10 — 3,8 ГБ (сборка 2026-12-16), хранится примерно впятеро меньше; выше — овер-зум |
| `NETSCOPE_TILES_URL_PREFIX` | backend, worker | `/tiles` | Префикс URL файлов тайлов в манифесте (на шаге 2 — домен тайлов) |
| `NETSCOPE_WORKER_CONCURRENCY` | worker | `2` | Сколько задач воркер выполняет одновременно; тяжёлые загрузки всё равно идут по одной |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | compose | `netscope` | Учётная запись и база dev-PostgreSQL |
| `DB_PORT` | compose | `55432` | Порт PostgreSQL на localhost |
| `API_PORT` | compose | `8000` | Порт API на localhost |
| `MRT_CACHE_MAX_AGE_HOURS` | compose | `72` | Передаётся воркеру как `NETSCOPE_MRT_CACHE_MAX_AGE_HOURS` |
| `WEB_PORT` | compose | `5173` | Порт dev-сервера frontend на localhost |
| `PREVIEW_BIND` | compose | `127.0.0.1` | Адрес продакшен-сборки `make web-preview`; `0.0.0.0` — доступ с телефона в локальной сети (только на время замера) |
| `PREVIEW_PORT` | compose | `4173` | Порт продакшен-сборки `make web-preview` |
| `NETSCOPE_HEALTHCHECK_SERVER_URL`, `NETSCOPE_HEALTHCHECK_DATA_URL` | monitor | — | Адреса проверок Healthchecks (секреты; в `.env.prod` — без префикса `NETSCOPE_`). Пусто — итог только в логе |
| `NETSCOPE_MONITOR_API_URL` | monitor | `http://127.0.0.1:8000` (в compose.prod — `http://api:8000`) | Где мониторинг проверяет `api` |
| `NETSCOPE_MONITOR_INTERVAL_S` | monitor | `300` | Как часто выполнять проверки, секунды |
| `NETSCOPE_MONITOR_MIN_FREE_PCT` | monitor | `15` | Свободного места на диске меньше, % — проблема |
| `TILES_BUCKET`, `R2_TILES_ACCESS_KEY_ID`, `R2_TILES_SECRET_ACCESS_KEY` | tiles-sync | — | Бакет R2 тайлов и токен только на него; без бакета тайлы не выгружаются |
| `CF_ZONE_ID`, `CF_PURGE_TOKEN` | tiles-sync | — | Очистка CDN после удаления файлов (право «Cache Purge») |
| `PG_SHARED_BUFFERS`, `PG_EFFECTIVE_CACHE_SIZE`, `PG_MAINTENANCE_WORK_MEM`, `PG_WORK_MEM`, `PG_MAX_WAL_SIZE`, `PG_SHM_SIZE` | compose.prod | `256MB`, `1GB`, `128MB`, `8MB`, `1GB`, `1g` | Память PostgreSQL; значения под сервер — `.env.prod.example` и docs/runbooks/server.md |
| `OPERATOR_NAME`, `PRIVACY_EMAIL` | compose.prod | — | Кто отвечает за сайт и адрес для вопросов о данных: видны всем в `/privacy`, обязательны для сборки образа `web` |
| `API_PROXY_TARGET` | web | `http://backend:8000` (в compose) | Куда Vite проксирует `/v1` |
| `TILES_PROXY_TARGET` | web | `http://tiles:80` (в compose) | Куда Vite проксирует `/tiles` (сервис `tiles` — nginx, раздаёт `data/tiles/public` с Range) |

Пример — [.env.example](.env.example). Файл `.env` не коммитится.

## API

- Swagger UI — http://127.0.0.1:8000/v1/docs, ReDoc — `/v1/redoc`, схема — `/v1/openapi.json` (OpenAPI 3.1). Контракт — [07-api-design.md](docs/architecture/07-api-design.md).
- Запуск: `make api` (контейнер `backend`, порт 8000). Нужна опубликованная версия RIB-вида (`netscope ingest build-rib`), иначе `/v1/routes` отвечает `503 DATA_REBUILDING`.

### Эндпоинты

| Метод и путь | Назначение | Фаза |
|---|---|---|
| `GET /v1/routes?a=…&b=…` | Логический путь A→B (`RouteSet`): подстановка S0–S4, достоверность, происхождение | 1a |
| `GET /v1/routes/{route_id}` | Один маршрут по `route_id`; если выпуск данных сменился — пересчёт и `meta.superseded_route_id` | 1a |
| `GET /v1/search?q=…` | Омнипоиск: AS по номеру и имени, IP и префикс с origin (`types`, `limit` ≤ 10) | 1a |
| `GET /v1/asns/{asn}` | Карточка AS: имя и страна регистрации, роль в путях, видимость, число соседей и префиксов | 1a |
| `GET /v1/asns/{asn}/neighbors`, `/prefixes` | Соседи с `position_stats` и префиксы AS (курсор, `limit` ≤ 100) | 1a |
| `GET /v1/prefixes/{network}/{length}`, `GET /v1/ips/{ip}` | Карточки префикса и IP: LPM, origin (MOAS), видимость, место по geo-IP | 1a |
| `GET /v1/cables/{cable_id}` | Подводный кабель из каталога NetScope: год, длина, владельцы, точки высадки, источники фактов | 1a |
| `GET /v1/sources` | Источники и атрибуция: лицензия, атрибуция, версия в работе, момент данных, частота обновления, статус свежести (курсор, `limit` ≤ 100) | 1a |
| `GET /v1/sources/{source_id}` | Один источник из списка; неизвестный — `404` | 1a |
| `GET /v1/map/layers` | Манифест слоёв карты — та же запись, что `/tiles/current.json`: файлы PMTiles по лицензионным классам, версии, zoom, атрибуция; недоступный слой — с `reason_code` | 1a |
| `GET /v1/routes/compare?ids=…` | Сравнение 2–8 маршрутов по `route_id` на уровне AS: число AS, нижняя граница RTT, общие AS, Jaccard и LCS-выравнивание пар, окно `observed_at` | 1a |
| `POST /v1/routes/compare` | То же по спецификациям `{a, b}` или `{route_id}` (когда URL длиннее 2 КБ); `no-store` | 1a |
| `GET /healthz` | Процесс жив; зависимости не проверяются. Вне публичной схемы | — |
| `GET /readyz` | Готовность: доступна ли БД (`200` или `503`). Вне публичной схемы | — |

Параметры `GET /v1/routes`:

| Параметр | Значение |
|---|---|
| `a` | Точка A: IP, префикс или ASN (`AS17117`) |
| `b` | Точка B: IP или префикс (ASN и hostname — позже) |
| `kinds` | Только `logical_observed` (traceroute — шаг 3) |
| `at` | Только `latest` |
| `vantage` | Только `auto` — лестница S0–S4 |

Пример:

```bash
curl -s 'http://127.0.0.1:8000/v1/routes?a=AS17117&b=8.8.8.8'
```

### Формат ответа

Успешный ответ — конверт `{data, meta, links}`:

- `data` — `RouteSet`: точки A и B, `dataset_version`, `items[]`. Элемент — `{route_id, kind, status, rank, reason_code, route}`. Цель вне RIB и отсутствие пути — элемент `status: "unavailable"` с `reason_code` при статусе `200`.
- `route` — путь `logical_observed`:
  - `path.nodes[]` и `path.segments[]` — сегменты схематичные, позиция есть только у концов, заданных IP (по DB-IP, «не проверено»);
  - `vantage_point`, `provenance[]`, `confidence` (уровень по таблице правил, клиент его не пересчитывает);
  - `representativeness` (уровень S0–S4 и потолок);
  - `route_id` — `r1.<base64url(запрос)>.<release_id>`.
- `meta` — `request_id` (и заголовок `X-Request-ID`), `dataset_version`, `policy_epoch`, `data_as_of` по источникам, `sources[]` и `attribution[]`. Атрибуцию нужно показывать рядом с данными.
- `source_set` — у объектов со значениями из нескольких наборов (путь и его узлы, подстановка, карточки, метрики сравнения, результат поиска): из каких наборов данных они получены; идентификаторы — как в `/v1/sources`.
- Списки (`/v1/sources`, `/v1/asns/{asn}/neighbors`, `/prefixes`) — по 07 §3.3: `data` — массив, `meta.page = {limit, has_more}`, следующая страница — `links.next` с курсором.

Ошибки — RFC 9457, `application/problem+json`:

```json
{"type": "https://netscope.example/problems/endpoint-ambiguous", "title": "Endpoint is ambiguous",
 "status": 422, "code": "ENDPOINT_AMBIGUOUS", "request_id": "req_…",
 "candidates": [{"type": "asn", "asn": 13238}, {"type": "asn", "asn": 208398}]}
```

| Код | Статус | Когда |
|---|---|---|
| `VALIDATION_ERROR` | 422 | Неверный параметр; `errors[]` указывает, какой |
| `ENDPOINT_AMBIGUOUS` | 422 | У префикса точки A несколько origin AS; `candidates[]` |
| `ENDPOINT_NEEDS_NETWORK_CHOICE` | 422 | Вместо сети указано место |
| `DATA_REBUILDING` | 503 | Нет опубликованной версии RIB-вида; `Retry-After: 30` |
| `SERVICE_UNAVAILABLE` | 503 | БД недоступна или пул соединений исчерпан; `Retry-After: 5` |

Кеширование:

- `Cache-Control: public, max-age=0` и сильный `ETag`; `If-None-Match` → `304`;
- срок для CDN — в `Cloudflare-CDN-Cache-Control: max-age=60, stale-while-revalidate=60, stale-if-error=14400`;
- ошибки не кешируются (`no-store`).

## Загрузка данных

BGP-данные — RIB-дампы RIPE RIS и RouteViews. Они скачиваются в `data/mrt/` (папка не коммитится; сырые дампы хранятся не дольше 72 ч):

```bash
docker compose run --rm backend uv run --frozen netscope ingest fetch-rib -c rrc00 -c route-views2
docker compose run --rm backend uv run --frozen netscope ingest select-sessions --v4 20 --v6 10
```

Справочники — реестр AS (iptoasn) и гео по IP (DB-IP Lite), города и страны (GeoNames, ~250 МБ файлов, из них 205 МБ — русские имена):

```bash
docker compose run --rm backend uv run --frozen netscope ingest reference
docker compose run --rm backend uv run --frozen netscope ingest geonames
docker compose run --rm backend uv run --frozen netscope ingest ixf
docker compose run --rm backend uv run --frozen netscope ingest osm-telecom
docker compose run --rm backend uv run --frozen netscope ingest cables
```

`ingest cables` — каталог подводных кабелей из файлов пакета, без сети (воркер делает это сам при старте). Факты правятся в `backend/netscope/catalog/data/cables.json`, затем линии пересобираются: `docker compose run --rm backend uv run --frozen python tools/build_cables.py --land <countries.geojson Natural Earth>`.

`ingest ixf` грузит экспорты IX-F Member Export только у IXP из allowlist (`IXF_ALLOWLIST` в реестре источников): у каждой IXP свои условия, список утверждает владелец по [research/ixf-allowlist.md](docs/architecture/research/ixf-allowlist.md). IXP получает позицию по городам площадок (GeoNames), LAN-префиксы и адреса участников; ASN route server'ов идут в санитизацию путей при сборке RIB-вида и топологии.

`ingest osm-telecom` — выборка ЦОД и станций высадки кабелей из OpenStreetMap (ODbL): один запрос к публичному Overpass API (`overpass-api.de`, ~2 мин), текст запроса указан у источника на странице «Источники» — это «способ получения выборки» по ODbL. Публичный Overpass рассчитан на запуск человеком и при перегрузке отвечает 429/502/504: команда повторяет запрос с паузами 30, 60, 120 и 240 с. Воркер её не запускает — раз в месяц или реже вручную, затем `netscope tiles publish`. Объекты OSM лежат в отдельной таблице `catalog.osm_telecom_object` и отдельном классе тайлов, с другими источниками не сливаются.

`select-sessions` считает, сколько префиксов видит каждая сессия коллектора, и отбирает full-feed сессии для BGP-таблицы. Результат — `data/sessions.json`.

Сборка BGP-таблицы (RIB-вида) и запрос наблюдаемых путей к адресу:

```bash
make migrate
docker compose run --rm backend uv run --frozen netscope ingest build-rib
docker compose run --rm backend uv run --frozen netscope routing lookup 8.8.8.8
docker compose run --rm backend uv run --frozen netscope routes path AS6939 8.8.8.8
```

`build-rib` загружает строки отобранных сессий в новую версию таблицы, строит индексы, проверяет её и только потом переключает на неё указатель; предыдущая версия остаётся. По умолчанию сборка идёт по дампам из кеша, `--refresh` скачивает свежие.

`routes path A B` строит логический путь: если AS(A) — сессия коллектора, показывается её собственный путь (S0); если AS(A) встречается транзитом — суффикс от неё (S1); если AS(A) — тупиковая сеть, пути её upstream-кандидатов (S2); иначе — только общий хвост путей к B (S4). Рядом — уровень достоверности и его основания.

### Тайлы и подложка карты

Подложка — выборка ежедневной сборки [Protomaps](https://docs.protomaps.com/basemaps/downloads) (ODbL Produced Work данных OpenStreetMap): `pmtiles extract` берёт из сборки планеты только zoom 0–7, `tile-join` оставляет сушу, воду и границы (38 МБ вместо 191); хотлинка нет — копия лежит у нас. Тайлы раздаёт сервис `tiles` (nginx, Range-запросы), Vite проксирует на него `/tiles`:

```bash
make tiles    # = netscope ingest basemap [--max-zoom N] + netscope tiles publish
```

Снимок Земли под границами — [NASA Blue Marble](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/) (июль 2004, 26 МБ). Набор не обновляется, команда нужна один раз; пик памяти — около 2 ГБ:

```bash
docker compose run --rm backend uv run --frozen netscope ingest imagery
docker compose run --rm backend uv run --frozen netscope tiles publish
```

Классы: `base` — подложка, `imagery` — снимок Земли (WebP, ~10 МБ; нет его — видна векторная подложка), `ixf` — IXP из IX-F allowlist (точки с подписями, «неполные данные»), `open` — города GeoNames (cities5000 без частей городов, Tippecanoe, ~7 МБ; появляется после `netscope ingest geonames`), `open-osm` — ЦОД и станции высадки OSM (~1,5 МБ; после `netscope ingest osm-telecom`). `data/tiles/sources/` — входы классов, `data/tiles/public/` — то, что раздаётся: `base-<версия>.pmtiles`, `manifest/<N>.json` и указатель `current.json`. Публикация регистрирует файлы в `sources.artifact` с lineage, версии манифеста — в `tiles.tile_manifest`; файлы прежних версий удаляются через 7 суток. Векторные классы (города, IXP, ЦОД) собирает Tippecanoe.

### Обновление по расписанию (воркер)

Воркер `netscope worker --role ingest` (procrastinate на PostgreSQL) пересобирает данные сам. Это те же функции, что у CLI выше:

```bash
make worker                    # воркер в терминале (Ctrl+C — остановка)
docker compose up -d worker    # или в фоне; логи — docker compose logs -f worker
make jobs                      # очередь: задачи за сутки и ждущие, по статусам
```

| Задача | Расписание, UTC | Что делает |
|---|---|---|
| `refresh_rib` | 00:20, 08:20, 16:20 | свежие дампы коллекторов набора путей → новая версия RIB-вида |
| `refresh_topology` | 03:00 | топологический набор по всем сессиям 11 коллекторов |
| `refresh_as_registry` | каждый час, :10 | iptoasn — только если у источника новая версия (проверка — HEAD) |
| `refresh_ip_geo` | 04:00 | DB-IP Lite — только если вышел новый ежемесячный выпуск |
| `refresh_basemap` | 1-е число, 05:00 | подложка Protomaps (последняя сборка) и манифест слоёв |
| `refresh_geonames` | 2-е число, 05:00 | GeoNames — если выгрузка новее; затем слой городов и манифест |
| `refresh_ixf` | 05:30 | экспорты IX-F allowlist; затем слой IXP и манифест |
| `reconcile_rib` | каждые 10 мин | сверка версий RIB-вида: брошенные сборки удаляются, потерянные после аварии PostgreSQL данные — пересборка |
| `requeue_stalled` | каждые 10 мин | задачи упавшего воркера — снова в очередь |
| `prune_mrt_cache` | каждый час, :40 | дампы старше `NETSCOPE_MRT_CACHE_MAX_AGE_HOURS` |
| `purge_finished_jobs` | 06:00 | успешные задачи старше 72 ч, неудачные — 14 сут |

Загрузки (`refresh_*`) идут по одной, обслуживание — параллельно с ними. Сбой сети повторяется до 3 раз через 15 мин. Пропущенные запуски воркер догоняет при старте: если воркер был остановлен или Mac спал, а RIB-вид старше 8 ч (топология — старше суток), сборка ставится сразу. Справочники проверяются при каждом старте. Сборку, которую уже ведёт CLI, воркер пропускает. CLI во время сборки воркера сообщает, что сборка уже идёт, и выходит с кодом 1.

Набор путей (`data/sessions.json`) воркер не пересчитывает: его отбор — решение, а не расписание.

## Тесты и проверки

```bash
make ci          # всё сразу: check, web-check, diagrams, secrets (~2,5 мин)
make check       # ruff, формат, mypy --strict, import-linter, pytest (с PostgreSQL)
make test-unit   # только тесты без БД
make web-check   # frontend: ESLint, tsc --noEmit, Vitest, бюджеты JS
make web-budget  # бюджеты JS по продакшен-сборке: критический ≤ 180, до первого кадра карты ≤ 700 КБ gz
make web-preview # продакшен-сборка на http://127.0.0.1:4173 для замера карты (?perf=1)
make web-e2e     # Playwright: снимки антимеридиана (глобус и Mercator) и сценарий «найти → построить → сравнить» (нужны API и данные)
make web-e2e-update # пересоздать эталонные снимки web/e2e/__screenshots__ (затем просмотреть)
make web-types   # обновить типы API frontend из /v1/openapi.json (нужен запущенный API)
make secrets     # поиск секретов в истории git (gitleaks в Docker, .gitleaks.toml)
make hooks       # подключить хук pre-push: make ci-fast перед каждым git push
make help        # все команды
```

Облачного CI нет: проверки идут локально в Docker. `make ci` — полная проверка перед коммитом шага. Хук `pre-push` (подключается один раз командой `make hooks`) перед каждым `git push` запускает быструю часть — `make ci-fast`: ruff, mypy, import-linter, unit-тесты, ESLint, tsc и gitleaks (≈ 40 с); при ошибке push отменяется. Обход в крайнем случае — `git push --no-verify`.

### Замер производительности карты (G0-4)

`make web-preview` поднимает продакшен-сборку на `http://127.0.0.1:4173`. Параметр `?perf=1` добавляет панель замера: кнопка запускает одинаковый на всех устройствах сценарий камеры (~30 с: глобус, перелёт к городу, панорама в 2D, отдаление) и показывает FPS (медиана и p5, норм. на 60 Гц) против бюджетов D-24, время до интерактивной карты, объём первой загрузки и кучу JS. Вкладка должна быть на переднем плане: прогон с задушенными кадрами помечается недействительным. Пример: `http://127.0.0.1:4173/?a=80.81.192.1&b=133.242.0.1&l=dc&perf=1`.

С телефона в той же сети — `PREVIEW_BIND=0.0.0.0 make web-preview` и адрес Mac в сети вместо `127.0.0.1`; после замера остановить (`docker compose --profile perf stop web-preview`). Журнал замеров — [research/step1-g0-4.md](docs/architecture/research/step1-g0-4.md).

## Структура репозитория

```text
backend/             Python-пакет netscope; миграции Alembic (SQL схемы очереди — migrations/sql), тесты, tools; pyproject.toml, uv.lock
  netscope/
    common/          ядро: настройки, пул БД (psycopg 3 async), JSON-логи
    sources/ routing/ geo/ search/ routes/ ingest/
                     модули по предметным областям: public.py — интерфейс, _internal/ — реализация;
                     сценарии модуля (маршрут, сравнение) — _internal/service.py
    app/api/         HTTP: main, deps, errors, envelope, caching, paging, policy, limits, audit
      routers/       эндпоинты /v1: разбор запроса → сценарий модуля → presenter → кеш
      schemas/       Pydantic-схемы ответов
      presenters/    результат модуля → схема ответа
    app/cli/         CLI netscope: корень и группы ingest, routing, routes
    app/monitor/     мониторинг: проверки сервера и данных, сигналы Healthchecks
    app/worker/      воркер procrastinate: задачи и расписание, запуск роли ingest
    tiles/           BC8: классы PMTiles, сборщик Tippecanoe, манифест слоёв карты
    catalog/         BC2: страны и города GeoNames, поиск городов
    integrations/    исходящие вызовы к сервисам (Healthchecks)
    edge/            BC11: слой лимитов L1, журнал аудита edge.audit_event
web/                 SPA: React 19, TypeScript strict, Vite; типы API генерируются из OpenAPI
docker/              Dockerfile backend (цели dev и prod) (с Tippecanoe и pmtiles) и frontend, образа PostgreSQL 18 + PostGIS; nginx раздачи тайлов; nginx prod с заголовками безопасности и CSP (docker/web)
compose.yaml         dev-окружение
compose.prod.yaml    продакшен-окружение (шаг 2)
Makefile             команды разработки
docs/architecture/   документы 00–17, диаграммы, исследования и утверждённая архитектура
docs/runbooks/       runbook: сервер и выкладка, восстановление из бэкапа, лимиты L0 в Cloudflare, мониторинг, тайлы в R2
docs/letters/        письма поставщикам данных (Globalping, PeeringDB) и их статус
scripts/             настройка сервера, выкладка, проверки (образы, бэкап, тайлы, диаграммы)
.claude/agents/      агенты Claude Code для разработки и исследований
CLAUDE.md            правила проекта для Claude Code
```

## Проверка диаграмм

Все Mermaid-диаграммы рендерятся в Docker. На хост ничего устанавливать не нужно:

```bash
scripts/check-mermaid.sh
```

## Источники данных

RIPE RIS, RouteViews, IX-F, iptoasn, DB-IP Lite, GeoNames, OpenStreetMap; измерения — Globalping. Подложка карты — Protomaps Basemap: данные OpenStreetMap (ODbL, «© OpenStreetMap» на карте всегда) и Natural Earth на малых zoom (общественное достояние). Используемые сейчас наборы с лицензиями, версиями и свежестью — на странице «Источники и атрибуция» (`/sources`) и в `GET /v1/sources`. Гео по IP — [IP Geolocation by DB-IP](https://db-ip.com) (CC BY 4.0). Условия и атрибуция каждого источника — в [03-data-sources.md](docs/architecture/03-data-sources.md).
