"""Фабрика FastAPI-приложения NetScope: метаданные OpenAPI, ошибки, служебные пути, роутеры.

Схема и интерактивная документация публикуются под ``/v1`` (единый origin, 07 §13.1):
``/v1/openapi.json``, ``/v1/docs``, ``/v1/redoc``.

Служебные пути (07 §11.16) — вне публичной схемы:

- ``GET /healthz`` — liveness процесса, без зависимостей; наружу не маршрутизируется;
- ``GET /readyz`` — готовность: доступна ли БД (RIB-вид не проверяется).
"""

import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any, Literal

import psycopg
from fastapi import FastAPI, Request, Response
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from psycopg_pool import PoolTimeout
from pydantic import BaseModel, ConfigDict, Field

from netscope import __version__
from netscope.app.api.audit import record_policy_hits
from netscope.app.api.envelope import new_request_id
from netscope.app.api.errors import install_problem_handlers, route_template
from netscope.app.api.limits import route_limiter
from netscope.app.api.policy_hits import collect_withheld
from netscope.app.api.routers.cables import router as cables_router
from netscope.app.api.routers.cards import router as cards_router
from netscope.app.api.routers.compare import router as compare_router
from netscope.app.api.routers.map import router as map_router
from netscope.app.api.routers.routes import router as routes_router
from netscope.app.api.routers.search import router as search_router
from netscope.app.api.routers.sources import router as sources_router
from netscope.common.config import Settings, get_settings
from netscope.common.db import ConnectionPool, create_pool, probe_database
from netscope.common.logging import configure_logging
from netscope.edge.public import AuditDeduper

_ACCESS = logging.getLogger("netscope.access")

# Сколько /readyz ждёт соединение пула, секунды: проба не должна висеть дольше пробника.
READY_TIMEOUT_S = 2.0

API_DESCRIPTION = """
API NetScope показывает, как трафик идёт из A в B, почему именно так и насколько этому
можно доверять.

**Три типа маршрута не смешиваются:** `logical_observed` (наблюдаемый BGP-путь),
`measured` (traceroute, фаза 1b), `physical_inferred` (резерв). Каждый маршрут несёт
`kind`, `provenance`, `confidence`, `representativeness` и `dataset_version`.

### Конверт ответа
Успешный ответ — `{data, meta, links}`. В `meta`:
- `request_id` (дублируется в заголовке `X-Request-ID`);
- `dataset_version` — выпуск данных, сравнивается только на равенство;
- `policy_epoch`, `data_as_of` по источникам;
- `sources[]` и `attribution[]` — только источники значений этого ответа;
  атрибуцию клиент обязан показать. Полный список источников с лицензиями —
  `GET /v1/sources`;
- `page` — у списков: `{limit, has_more}`; следующая страница — `links.next` (курсор).

### Ошибки
Ошибки — **RFC 9457**, `application/problem+json`: `type`, `title`, `status`, `detail`,
`instance` и расширения `code`, `request_id`, `retry_after`, `errors[]`, `candidates[]`.
`code` — из объединения доменного каталога `ReasonCode` (22 кода) и транспортных
кодов `TransportCode`. Ошибки не кешируются (`Cache-Control: no-store`).

### Авторизация
В фазе 1a все эндпоинты доступны анонимно. С фазы 1b — серверная сессия
(`cookieAuth`, вход через Google OIDC или GitHub OAuth 2.0) и CSRF-токен на
небезопасных методах. Ключи API (`bearerAuth`) — фаза 3; схемы описаны заранее.

### Кеширование
Публичные GET: CDN-срок — только в `Cloudflare-CDN-Cache-Control`, браузеру —
`Cache-Control: public, max-age=0` и сильный `ETag` (`If-None-Match` → `304`).
"""

OPENAPI_TAGS: list[dict[str, Any]] = [
    {
        "name": "search",
        "description": "Омнипоиск: AS по номеру и имени, IP и префикс с origin, кабели, города",
        "externalDocs": {
            "description": "Контракт API, раздел 11.1",
            "url": "https://github.com/Shera99/NetScope/blob/main/docs/architecture/07-api-design.md",
        },
    },
    {
        "name": "asn",
        "description": "Карточка AS: роль в путях, видимость, соседи с position_stats, префиксы",
        "externalDocs": {
            "description": "Контракт API, раздел 11.3",
            "url": "https://github.com/Shera99/NetScope/blob/main/docs/architecture/07-api-design.md",
        },
    },
    {
        "name": "prefixes-ips",
        "description": "Карточки префикса и IP: LPM, origin AS (MOAS), видимость, место по geo-IP",
        "externalDocs": {
            "description": "Контракт API, раздел 11.4",
            "url": "https://github.com/Shera99/NetScope/blob/main/docs/architecture/07-api-design.md",
        },
    },
    {
        "name": "routes",
        "description": "Маршруты A→B (`RouteSet`), `route_id`, сравнение 2–8 маршрутов по AS",
        "externalDocs": {
            "description": "Контракт API, разделы 9 и 11.7",
            "url": "https://github.com/Shera99/NetScope/blob/main/docs/architecture/07-api-design.md",
        },
    },
    {
        "name": "sources",
        "description": (
            "Источники и атрибуция: лицензии, обязательная атрибуция, версии в работе, "
            "свежесть и статус каждого набора данных"
        ),
        "externalDocs": {
            "description": "Контракт API, раздел 11.14",
            "url": "https://github.com/Shera99/NetScope/blob/main/docs/architecture/07-api-design.md",
        },
    },
    {
        "name": "cables",
        "description": (
            "Подводные кабели собственного каталога NetScope: главные системы, линии на карте "
            "условны"
        ),
        "externalDocs": {
            "description": "Контракт API, раздел 11.5",
            "url": "https://github.com/Shera99/NetScope/blob/main/docs/architecture/07-api-design.md",
        },
    },
    {
        "name": "map",
        "description": (
            "Слои карты: манифест файлов PMTiles по лицензионным классам (подложка и "
            "справочные слои), их версии, диапазон zoom и атрибуция. SPA читает тот же "
            "манифест файлом current.json рядом с тайлами"
        ),
        "externalDocs": {
            "description": "Контракт API, раздел 11.6",
            "url": "https://github.com/Shera99/NetScope/blob/main/docs/architecture/07-api-design.md",
        },
    },
]

# Схемы безопасности (07 §13.5): описаны заранее, в фазе 1a не используются.
SECURITY_SCHEMES: dict[str, Any] = {
    "cookieAuth": {
        "type": "apiKey",
        "in": "cookie",
        "name": "__Host-ns_session",
        "description": "Серверная сессия (вход через Google OIDC или GitHub OAuth 2.0), фаза 1b. "
        "Для POST с сессией нужны X-CSRF-Token и Origin.",
    },
    "bearerAuth": {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "API key",
        "description": "Ключ API (фаза 3). В MVP не выдаётся; схема описана заранее.",
    },
    "csrfToken": {
        "type": "apiKey",
        "in": "header",
        "name": "X-CSRF-Token",
        "description": "Токен из GET /v1/me; только для запросов с сессионной cookie (фаза 1b).",
    },
}


class ServiceStatus(BaseModel):
    """Ответ служебной проверки: минимальный JSON без внутренних деталей."""

    model_config = ConfigDict(json_schema_extra={"examples": [{"status": "ok"}]})

    status: Literal["ok", "unavailable"] = Field(
        description="`ok` — проверка пройдена; `unavailable` — зависимость недоступна.",
        examples=["ok"],
    )


def _pool(request: Request) -> ConnectionPool:
    """Пул соединений, созданный при старте приложения."""
    pool: ConnectionPool = request.app.state.pool
    return pool


def create_app(settings: Settings | None = None) -> FastAPI:
    """Создаёт приложение FastAPI.

    Args:
        settings: настройки процесса; по умолчанию читаются из окружения.
    """
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Пул открывается без ожидания: при недоступной БД процесс стартует, а /readyz
        # и запросы отвечают 503, пока пул не восстановит соединения.
        app.state.pool = create_pool(cfg)
        await app.state.pool.open(wait=False)
        try:
            yield
        finally:
            await app.state.pool.close()

    app = FastAPI(
        title="NetScope API",
        summary="Наблюдаемые пути, измерения и сравнение маршрутов между сетями",
        description=API_DESCRIPTION,
        version=__version__,
        openapi_tags=OPENAPI_TAGS,
        contact={"name": "NetScope", "url": "https://github.com/Shera99/NetScope"},
        # Лицензия кода (файл LICENSE); условия данных — у каждого источника в /v1/sources.
        license_info={"name": "GNU AGPL v3.0", "identifier": "AGPL-3.0-only"},
        openapi_url="/v1/openapi.json",
        docs_url="/v1/docs",
        redoc_url="/v1/redoc",
        lifespan=lifespan,
    )
    app.state.settings = cfg
    # Слой L1 и дедупликация аудита — в памяти процесса (edge.public).
    app.state.route_limiter = route_limiter(cfg.l1_route_slots)
    app.state.audit_deduper = AuditDeduper()
    # Процесс сервера uvicorn с --reload — дочерний: логирование CLI туда не доходит. Если
    # обработчиков нет, логи — JSON; в тестах корневой логгер уже настроен pytest.
    if not logging.getLogger().handlers:
        configure_logging()
    install_problem_handlers(app)

    @app.middleware("http")
    async def request_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Идентификатор запроса, строка access-лога и аудит политики.

        Идентификатор — в ``request.state`` и ``X-Request-ID``. Срабатывания лицензионной
        политики за запрос пишутся в ``edge.audit_event`` (``app/api/audit.py``).

        В лог идут метод, шаблон пути (``/v1/ips/{ip}``, а не сам адрес), статус и время —
        без IP клиента и строки запроса: в ``?a=``/``?b=`` бывает адрес самого пользователя
        (CLAUDE.md: IP пользователей в логи не пишутся).
        """
        request.state.request_id = new_request_id()
        started = time.perf_counter()
        hits = collect_withheld()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        route = route_template(request)
        if hits:
            await record_policy_hits(_pool(request), hits, route, app.state.audit_deduper)
        _ACCESS.info(
            "request",
            extra={
                "method": request.method,
                "route": route,
                "status": response.status_code,
                "ms": round((time.perf_counter() - started) * 1000, 1),
                "request_id": request.state.request_id,
            },
        )
        return response

    app.include_router(search_router)
    app.include_router(cards_router)
    # compare — раньше routes: иначе /v1/routes/compare совпал бы с /v1/routes/{route_id}.
    app.include_router(compare_router)
    app.include_router(routes_router)
    app.include_router(sources_router)
    app.include_router(map_router)
    app.include_router(cables_router)

    @app.get("/healthz", include_in_schema=False)
    async def healthz() -> ServiceStatus:
        """Liveness: процесс отвечает. Зависимости не проверяются."""
        return ServiceStatus(status="ok")

    @app.get("/readyz", include_in_schema=False, response_model=ServiceStatus)
    async def readyz(request: Request) -> ServiceStatus | JSONResponse:
        """Готовность: доступна ли БД. ``200`` — да, ``503`` — нет."""
        try:
            async with _pool(request).connection(timeout=READY_TIMEOUT_S) as conn:
                await probe_database(conn)
        except (psycopg.Error, PoolTimeout, OSError):
            return JSONResponse(
                status_code=503,
                content=ServiceStatus(status="unavailable").model_dump(),
            )
        return ServiceStatus(status="ok")

    def custom_openapi() -> dict[str, Any]:
        """Схема с компонентами безопасности (07 §13.5); публичные операции — security: []."""
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title,
            version=app.version,
            summary=app.summary,
            description=app.description,
            routes=app.routes,
            tags=app.openapi_tags,
            contact=app.contact,
            license_info=app.license_info,
        )
        schema.setdefault("components", {})["securitySchemes"] = SECURITY_SCHEMES
        schema["security"] = []
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]
    return app
