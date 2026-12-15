# Команды разработки NetScope. Всё выполняется в Docker (compose.yaml).
COMPOSE := docker compose
RUN := $(COMPOSE) run --rm --no-deps backend
RUN_DB := $(COMPOSE) run --rm backend
WEB := $(COMPOSE) run --rm --no-deps web

.DEFAULT_GOAL := help
.PHONY: help build up down logs api lock sync migrate fmt lint typecheck imports test test-unit check db-check psql diagrams web web-install web-basemap web-types web-i18n web-check

help: ## Список команд
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-12s %s\n", $$1, $$2}'

build: ## Собрать образы (backend dev, PostgreSQL + PostGIS)
	$(COMPOSE) build

up: ## Поднять PostgreSQL в фоне
	$(COMPOSE) up -d db

down: ## Остановить окружение (данные БД сохраняются в томе)
	$(COMPOSE) down

logs: ## Логи окружения
	$(COMPOSE) logs -f

api: ## Запустить API на http://127.0.0.1:8000 (Swagger — /v1/docs)
	$(COMPOSE) up backend

web: ## Запустить API и frontend: http://127.0.0.1:5173 (/v1 проксируется на API)
	$(COMPOSE) up backend web

web-install: ## Установить зависимости frontend в том node_modules (после изменения package.json)
	$(WEB) pnpm install --frozen-lockfile

web-basemap: ## Подложка карты: границы стран Natural Earth 1:50m (общественное достояние)
	$(WEB) sh -c 'mkdir -p public/basemap && wget -q -U "NetScope/0.1 (BGP research prototype)" -O /tmp/ne.geojson https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson && node scripts/slim-basemap.mjs /tmp/ne.geojson public/basemap/countries.geojson'

web-types: ## Типы API для frontend из /v1/openapi.json (нужен запущенный API)
	$(COMPOSE) run --rm web pnpm gen:api

web-i18n: ## Обновить каталоги строк интерфейса (Lingui extract: en, ru)
	$(WEB) pnpm i18n:extract

web-check: ## Проверки frontend: ESLint, tsc --noEmit, Vitest
	$(WEB) pnpm lint
	$(WEB) pnpm typecheck
	$(WEB) pnpm test

lock: ## Обновить uv.lock по pyproject.toml
	$(RUN) uv lock

sync: ## Установить зависимости в том /opt/venv
	$(RUN) uv sync --frozen

migrate: ## Применить миграции схемы БД (alembic upgrade head)
	$(RUN_DB) uv run --frozen netscope migrate

fmt: ## Отформатировать код (ruff format + исправимые замечания)
	$(RUN) uv run --frozen ruff format .
	$(RUN) uv run --frozen ruff check --fix .

lint: ## Линтер и проверка форматирования
	$(RUN) uv run --frozen ruff check .
	$(RUN) uv run --frozen ruff format --check .

typecheck: ## mypy --strict
	$(RUN) uv run --frozen mypy netscope tests tools

imports: ## Границы модулей (import-linter, FF-01)
	$(RUN) uv run --frozen lint-imports

test-unit: ## Тесты без БД
	$(RUN) uv run --frozen pytest -m "not integration"

test: ## Все тесты, включая интеграционные с PostgreSQL
	$(RUN_DB) uv run --frozen pytest

check: lint typecheck imports test ## Все проверки критерия «готово»

db-check: ## Проверить связь с БД и версии PostgreSQL/PostGIS
	$(RUN_DB) uv run --frozen netscope db-check

psql: ## Консоль psql к dev-БД
	$(COMPOSE) exec db psql -U $${POSTGRES_USER:-netscope} $${POSTGRES_DB:-netscope}

diagrams: ## Рендер и сверка Mermaid-диаграмм
	scripts/check-mermaid.sh
