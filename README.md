# NetScope

**Interactive Internet Infrastructure & Network Route Analysis Platform**

NetScope — веб-сервис для desktop и mobile. Он показывает на карте, как трафик идёт из точки A в точку B, почему именно так и насколько этому можно доверять. Наблюдаемые BGP-пути, измерения traceroute и инфраструктура интернета (IXP, ЦОД, страны и города) собраны на одной карте. У каждого маршрута указано, откуда взяты данные и насколько он достоверен.

> **Статус:** идёт шаг 0 плана — прототип BGP-таблицы. Готов каркас backend: FastAPI, PostgreSQL 18 + PostGIS, CLI, проверки. Публичных эндпоинтов пока нет.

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
| `NETSCOPE_DATA_DIR` | backend | `data` (в compose — `/app/data`) | Каталог данных: MRT-кеш, статистика сессий, набор путей |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | compose | `netscope` | Учётная запись и база dev-PostgreSQL |
| `DB_PORT` | compose | `55432` | Порт PostgreSQL на localhost |
| `API_PORT` | compose | `8000` | Порт API на localhost |

Пример — [.env.example](.env.example). Файл `.env` не коммитится.

## API

- Swagger UI — http://127.0.0.1:8000/docs, ReDoc — `/redoc`, схема — `/openapi.json` (OpenAPI 3.1).
- Служебные эндпоинты (не входят в публичную схему):

| Метод и путь | Назначение | Ответ |
|---|---|---|
| `GET /healthz` | Процесс жив; зависимости не проверяются | `200 {"status": "ok"}` |
| `GET /readyz` | Готовность: доступна ли БД | `200 {"status": "ok"}` или `503 {"status": "unavailable"}` |

- Публичные эндпоинты `/v1` — с шага 1. Контракт описан в [07-api-design.md](docs/architecture/07-api-design.md):
  - в каждом ответе с маршрутом — `kind`, `provenance`, `confidence`, `representativeness`, `dataset_version`;
  - ошибки — RFC 9457 (`application/problem+json`) с `reason_code`.

## Загрузка данных

BGP-данные — RIB-дампы RIPE RIS и RouteViews. Они скачиваются в `data/mrt/` (папка не коммитится; сырые дампы хранятся не дольше 72 ч):

```bash
docker compose run --rm backend uv run --frozen netscope ingest fetch-rib -c rrc00 -c route-views2
docker compose run --rm backend uv run --frozen netscope ingest select-sessions --v4 20 --v6 10
```

Справочники — реестр AS (iptoasn) и гео по IP (DB-IP Lite):

```bash
docker compose run --rm backend uv run --frozen netscope ingest reference
```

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

## Тесты и проверки

```bash
make check       # ruff, формат, mypy --strict, import-linter, pytest (с PostgreSQL)
make test-unit   # только тесты без БД
make help        # все команды
```

## Структура репозитория

```text
backend/             Python-пакет netscope: common, app/api, CLI; тесты; pyproject.toml и uv.lock
docker/              Dockerfile dev-образа backend и образа PostgreSQL 18 + PostGIS
compose.yaml         dev-окружение
Makefile             команды разработки
docs/architecture/   документы 00–17, диаграммы, исследования и утверждённая архитектура
docs/letters/        письма поставщикам данных (Globalping, PeeringDB) и их статус
scripts/             вспомогательные скрипты (проверка диаграмм)
.claude/agents/      агенты Claude Code для разработки и исследований
CLAUDE.md            правила проекта для Claude Code
```

## Проверка диаграмм

Все Mermaid-диаграммы рендерятся в Docker. На хост ничего устанавливать не нужно:

```bash
scripts/check-mermaid.sh
```

## Источники данных

RIPE RIS, RouteViews, IX-F, iptoasn, DB-IP Lite, GeoNames, OpenStreetMap; измерения — Globalping. Гео по IP — [IP Geolocation by DB-IP](https://db-ip.com) (CC BY 4.0). Условия и атрибуция каждого источника — в [03-data-sources.md](docs/architecture/03-data-sources.md).
