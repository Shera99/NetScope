"""Публичный интерфейс ``netscope.routes`` (BC6).

``find_logical_route`` — логический путь A→B (``logical_observed``) по закреплённой
версии RIB-вида: разрешение конечных точек (08 §6), лестница подстановки
S0–S4 (08 §7), достоверность по таблице правил MVP (08 §10).

``compare_routes`` — сравнение 2–8 маршрутов на уровне AS (08 §11): метрики, общие AS,
попарные LCS-выравнивания, окно ``observed_at``. Чистая функция над готовыми маршрутами.
"""

from collections.abc import Sequence
from datetime import UTC, datetime

from netscope.common.db import AsyncConn
from netscope.geo.public import GeoReader
from netscope.routes._internal.compare import (
    MAX_ROUTES,
    MIN_ROUTES,
    CompareInput,
    CompareResult,
    CompareWarning,
    PairComparison,
    RouteMetrics,
    compare_routes,
)
from netscope.routes._internal.endpoints import EndpointError, classify
from netscope.routes._internal.logical import GeoView, RibView, common_tail, logical_route
from netscope.routes._internal.models import (
    BasisItem,
    Confidence,
    Endpoint,
    GeoPoint,
    Level,
    PathVariant,
    Representativeness,
    RouteResult,
    Substitution,
    SubstitutionLevel,
)
from netscope.routing.public import pin_rib

__all__ = [
    "MAX_ROUTES",
    "MIN_ROUTES",
    "BasisItem",
    "CompareInput",
    "CompareResult",
    "CompareWarning",
    "Confidence",
    "Endpoint",
    "EndpointError",
    "GeoPoint",
    "GeoView",
    "Level",
    "PairComparison",
    "PathVariant",
    "Representativeness",
    "RibView",
    "RouteMetrics",
    "RouteResult",
    "Substitution",
    "SubstitutionLevel",
    "classify",
    "common_tail",
    "compare_routes",
    "find_logical_route",
    "find_logical_routes",
    "logical_route",
]


async def find_logical_route(
    conn: AsyncConn, source: str, destination: str, now: datetime | None = None
) -> RouteResult:
    """Логический путь A→B по текущей версии RIB-вида.

    Версия RIB-вида закрепляется на запрос; RIB-вид, реестр AS и гео по IP читаются
    в одном соединении — его даёт вызывающий (ADF R5).

    Raises:
        DataRebuildingError: опубликованной версии RIB-вида нет.
    """
    rib = await pin_rib(conn)
    return await logical_route(rib, GeoReader(conn), source, destination, now or datetime.now(UTC))


async def find_logical_routes(
    conn: AsyncConn, pairs: Sequence[tuple[str, str]], now: datetime | None = None
) -> list[RouteResult]:
    """Логические пути для нескольких пар A→B на одной закреплённой версии RIB-вида.

    Для сравнения: все маршруты считаются на одном выпуске данных, даже если версия
    сменится посреди запроса.

    Raises:
        DataRebuildingError: опубликованной версии RIB-вида нет.
    """
    rib = await pin_rib(conn)
    geo = GeoReader(conn)
    moment = now or datetime.now(UTC)
    return [await logical_route(rib, geo, a, b, moment) for a, b in pairs]
