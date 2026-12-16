"""Публичный интерфейс ``netscope.routes`` (BC6).

``find_logical_route`` — логический путь A→B (``logical_observed``) по закреплённой
версии RIB-вида: разрешение конечных точек (08 §6), лестница подстановки
S0–S4 (08 §7), достоверность по таблице правил MVP (08 §10).
"""

from datetime import UTC, datetime

from netscope.common.db import AsyncConn
from netscope.geo.public import GeoReader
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
    "BasisItem",
    "Confidence",
    "Endpoint",
    "EndpointError",
    "GeoPoint",
    "GeoView",
    "Level",
    "PathVariant",
    "Representativeness",
    "RibView",
    "RouteResult",
    "Substitution",
    "SubstitutionLevel",
    "classify",
    "common_tail",
    "find_logical_route",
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
