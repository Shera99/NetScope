"""Публичный интерфейс ``netscope.routes`` (BC6).

``find_logical_route`` — логический путь A→B (``logical_observed``) по закреплённой
версии RIB-вида: разрешение конечных точек (08 §6), лестница подстановки
S0–S4 (08 §7), достоверность по таблице правил MVP (08 §10).
"""

from datetime import UTC, datetime

from netscope.routes._internal.endpoints import EndpointError, classify
from netscope.routes._internal.logical import RibView, common_tail, logical_route
from netscope.routes._internal.models import (
    BasisItem,
    Confidence,
    Endpoint,
    Level,
    PathVariant,
    Representativeness,
    RouteResult,
    Substitution,
    SubstitutionLevel,
)
from netscope.routing.public import open_rib

__all__ = [
    "BasisItem",
    "Confidence",
    "Endpoint",
    "EndpointError",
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


def find_logical_route(
    conninfo: str, source: str, destination: str, now: datetime | None = None
) -> RouteResult:
    """Логический путь A→B по текущей версии RIB-вида (версия закрепляется на запрос).

    Raises:
        DataRebuildingError: опубликованной версии RIB-вида нет.
    """
    with open_rib(conninfo) as rib:
        return logical_route(rib, source, destination, now or datetime.now(UTC))
