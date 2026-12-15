"""Фабрика FastAPI-приложения NetScope: метаданные OpenAPI и служебные эндпоинты.

Служебные пути по 07-api-design.md:

- ``GET /healthz`` — liveness процесса, без зависимостей; наружу не маршрутизируется;
- ``GET /readyz`` — готовность: доступна ли БД (RIB-вид не проверяется).

Оба пути не входят в публичную схему OpenAPI (``include_in_schema=False``) и
отдают минимальный JSON без внутренних деталей.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from netscope import __version__
from netscope.common.config import Settings, get_settings
from netscope.common.db import create_engine, probe_database

API_DESCRIPTION = """
**NetScope** показывает, как трафик идёт из A в B, почему именно так и насколько
этому можно доверять.

### Принципы ответа
- Три типа маршрута никогда не смешиваются: `logical_observed` (наблюдаемый BGP-путь),
  `measured` (traceroute), `physical_inferred` (в MVP нет).
- Каждый ответ с маршрутом содержит `kind`, `provenance`, `confidence`,
  `representativeness` и `dataset_version`.

### Ошибки
Ошибки отдаются в формате **RFC 9457** (`application/problem+json`) с машинным
полем `reason_code` из каталога `07-api-design.md`.

### Статус
Каркас шага 0: публичные эндпоинты `/v1` появятся на шаге 1.
"""

# Группы эндпоинтов появляются вместе с роутерами /v1 (шаг 1).
OPENAPI_TAGS: list[dict[str, str]] = []


class ServiceStatus(BaseModel):
    """Ответ служебной проверки: минимальный JSON без внутренних деталей."""

    model_config = ConfigDict(json_schema_extra={"examples": [{"status": "ok"}]})

    status: Literal["ok", "unavailable"] = Field(
        description="`ok` — проверка пройдена; `unavailable` — зависимость недоступна.",
        examples=["ok"],
    )


def _engine(request: Request) -> AsyncEngine:
    """Возвращает движок БД, созданный при старте приложения."""
    engine: AsyncEngine = request.app.state.engine
    return engine


def create_app(settings: Settings | None = None) -> FastAPI:
    """Создаёт приложение FastAPI.

    Args:
        settings: настройки процесса; по умолчанию читаются из окружения.

    Движок БД создаётся при старте (lifespan) и закрывается при остановке.
    """
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.engine = create_engine(cfg)
        try:
            yield
        finally:
            await app.state.engine.dispose()

    app = FastAPI(
        title="NetScope API",
        summary="Interactive Internet Infrastructure & Network Route Analysis Platform",
        description=API_DESCRIPTION,
        version=__version__,
        openapi_tags=OPENAPI_TAGS,
        contact={"name": "NetScope", "url": "https://github.com/Shera99/NetScope"},
        lifespan=lifespan,
    )

    @app.get("/healthz", include_in_schema=False)
    async def healthz() -> ServiceStatus:
        """Liveness: процесс отвечает. Зависимости не проверяются."""
        return ServiceStatus(status="ok")

    @app.get("/readyz", include_in_schema=False, response_model=ServiceStatus)
    async def readyz(request: Request) -> ServiceStatus | JSONResponse:
        """Готовность: доступна ли БД. ``200`` — да, ``503`` — нет."""
        try:
            await probe_database(_engine(request))
        except (SQLAlchemyError, OSError):
            return JSONResponse(
                status_code=503,
                content=ServiceStatus(status="unavailable").model_dump(),
            )
        return ServiceStatus(status="ok")

    return app
