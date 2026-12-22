# Команды разработки NetScope. Всё выполняется в Docker (compose.yaml).
COMPOSE := docker compose
RUN := $(COMPOSE) run --rm --no-deps backend
RUN_DB := $(COMPOSE) run --rm backend
WEB := $(COMPOSE) run --rm --no-deps web

.DEFAULT_GOAL := help
.PHONY: help build up down logs api lock sync migrate fmt lint typecheck imports test test-unit check db-check psql diagrams web worker jobs tiles web-install web-types web-i18n web-check web-budget web-preview web-e2e web-e2e-update image image-smoke prod-smoke prod-down backup-test tiles-sync-test server-test secrets ci ci-fast hooks

help: ## Список команд
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-12s %s\n", $$1, $$2}'

build: ## Собрать образы (backend dev, PostgreSQL + PostGIS)
	$(COMPOSE) build

up: ## Поднять PostgreSQL в фоне
	$(COMPOSE) up -d db

image: ## Продакшен-образ backend netscope/app:local (linux/amd64, цель prod; шаг 2)
	docker build --platform linux/amd64 --target prod -f docker/backend/Dockerfile -t netscope/app:local .

image-smoke: ## Проверить продакшен-образ: импорт доменных пакетов, migrate и /readyz на dev-БД
	scripts/image-smoke.sh netscope/app:local

prod-smoke: ## Поднять продакшен-стек локально (без Tunnel) на :8088 и проверить SPA и /v1
	scripts/prod-smoke.sh

prod-down: ## Остановить локальный продакшен-стек (тома netscope-prod сохраняются)
	POSTGRES_PASSWORD=unused APP_ORIGIN=unused docker compose -f compose.prod.yaml down

backup-test: ## Бэкап dev-БД и восстановление в чистый PostgreSQL со сверкой (restore-test, ~10 мин)
	scripts/backup-test.sh

tiles-sync-test: ## Выгрузка тайлов в S3-хранилище (Versity вместо R2): порядок, заголовки, отзыв, CORS
	scripts/tiles-sync-test.sh

server-test: ## Настройка сервера и выкладка (scripts/server-setup.sh, deploy.sh) в контейнере Debian с systemd
	scripts/server-test.sh

down: ## Остановить окружение (данные БД сохраняются в томе)
	$(COMPOSE) down

logs: ## Логи окружения
	$(COMPOSE) logs -f

api: ## Запустить API на http://127.0.0.1:8000 (Swagger — /v1/docs)
	$(COMPOSE) up backend

web: ## Запустить API и frontend: http://127.0.0.1:5173 (/v1 проксируется на API)
	$(COMPOSE) up backend web

worker: ## Запустить воркер загрузок по расписанию (в фоне: docker compose up -d worker)
	$(COMPOSE) up worker

jobs: ## Очередь воркера: задачи за сутки и ждущие, по статусам
	$(COMPOSE) exec db psql -U $${POSTGRES_USER:-netscope} $${POSTGRES_DB:-netscope} -c "SELECT j.task_name, j.status, count(*), max(e.at)::timestamp(0) AS last_event_utc FROM procrastinate.procrastinate_jobs j LEFT JOIN LATERAL (SELECT max(at) AS at FROM procrastinate.procrastinate_events WHERE job_id = j.id) e ON true WHERE e.at > now() - interval '1 day' OR j.status IN ('todo', 'doing') GROUP BY 1, 2 ORDER BY 1, 2"

tiles: ## Тайлы карты: подложка Protomaps (z7, качает ≈ 191 МБ) и манифест; города — после ingest geonames
	$(RUN_DB) uv run --frozen netscope ingest basemap
	$(RUN_DB) uv run --frozen netscope tiles publish

web-install: ## Установить зависимости frontend в том node_modules (после изменения package.json)
	$(WEB) pnpm install --frozen-lockfile

web-types: ## Типы API для frontend из /v1/openapi.json (нужен запущенный API)
	$(COMPOSE) run --rm web pnpm gen:api

web-i18n: ## Обновить каталоги строк интерфейса (Lingui extract: en, ru)
	$(WEB) pnpm i18n:extract

web-check: ## Проверки frontend: ESLint, tsc --noEmit, Vitest, бюджеты JS
	$(WEB) pnpm lint
	$(WEB) pnpm typecheck
	$(WEB) pnpm test
	$(WEB) pnpm budget

web-budget: ## Бюджеты JS по продакшен-сборке (FF-10): критический ≤ 180, до первого кадра ≤ 700 КБ gz
	$(WEB) pnpm budget

web-preview: ## Продакшен-сборка для замера G0-4 на http://127.0.0.1:4173/?perf=1 (телефон: PREVIEW_BIND=0.0.0.0)
	$(COMPOSE) --profile perf up web-preview

web-e2e: ## Визуальная регрессия карты (Playwright): антимеридиан на глобусе и в Mercator
	$(COMPOSE) --profile e2e run --rm web-e2e

web-e2e-update: ## Пересоздать эталонные снимки e2e (затем просмотреть web/e2e/__screenshots__)
	$(COMPOSE) --profile e2e run --rm web-e2e sh -c "npm install -g pnpm@12.29.0 >/dev/null && pnpm install --frozen-lockfile && pnpm e2e --update-snapshots"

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

GITLEAKS_IMAGE := zricethezav/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f

secrets: ## Поиск секретов в истории git (gitleaks в Docker, правила — .gitleaks.toml)
	docker run --rm -v "$(CURDIR):/repo:ro" $(GITLEAKS_IMAGE) git /repo --no-banner --redact --config /repo/.gitleaks.toml

ci: check web-check diagrams secrets ## Локальный CI (вместо облачного, 17 §4): все проверки backend, frontend, диаграммы, секреты

ci-fast: lint typecheck imports test-unit secrets ## Быстрая часть CI для хука pre-push: линтер, типы, границы, unit, секреты
	$(WEB) pnpm lint
	$(WEB) pnpm typecheck

hooks: ## Подключить хук pre-push репозитория (make ci-fast перед git push; обход — git push --no-verify)
	git config core.hooksPath scripts/git-hooks
	@echo "pre-push подключён: перед git push запускается make ci-fast"
