"""Публичный интерфейс ``netscope.routes`` (BC6).

Сценарии (их вызывает слой приложения — HTTP и CLI), все на соединении вызывающего:

- ``route_set`` — RouteSet пары A→B: лестница подстановки S0–S4 (08 §7), достоверность
  по таблице правил MVP (08 §10);
- ``route_by_id`` — один вариант пути по ``route_id`` с пересчётом на текущем выпуске
  (07 §11.8);
- ``compare`` — сравнение 2–8 маршрутов на уровне AS (08 §11, 07 §11.9);
- ``find_logical_route``/``find_logical_routes`` — расчёт без проверки точек (CLI, замеры).

Правила движка без ввода-вывода: формат ``route_id`` (``make_route_id``,
``parse_route_id``, ``element_key``), чистое сравнение ``compare_routes``, ``logical_route``.
Ошибки сценариев — доменные исключения; коды HTTP им назначает слой приложения.
"""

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
from netscope.routes._internal.route_id import (
    RouteIdError,
    RouteSpec,
    canonical_endpoint,
    element_key,
    make_route_id,
    parse_route_id,
    variant_observed_at,
)
from netscope.routes._internal.service import (
    ENDPOINT_ERRORS,
    CompareOutcome,
    DuplicateRouteError,
    EndpointUnresolvedError,
    MeasuredRouteError,
    NoRouteError,
    RouteById,
    RouteBySpec,
    RouteHit,
    RouteNotFoundError,
    RouteRef,
    compare,
    find_logical_route,
    find_logical_routes,
    route_by_id,
    route_set,
    source_data_as_of,
    variant_sources,
)

__all__ = [
    "ENDPOINT_ERRORS",
    "MAX_ROUTES",
    "MIN_ROUTES",
    "BasisItem",
    "CompareInput",
    "CompareOutcome",
    "CompareResult",
    "CompareWarning",
    "Confidence",
    "DuplicateRouteError",
    "Endpoint",
    "EndpointError",
    "EndpointUnresolvedError",
    "GeoPoint",
    "GeoView",
    "Level",
    "MeasuredRouteError",
    "NoRouteError",
    "PairComparison",
    "PathVariant",
    "Representativeness",
    "RibView",
    "RouteById",
    "RouteBySpec",
    "RouteHit",
    "RouteIdError",
    "RouteMetrics",
    "RouteNotFoundError",
    "RouteRef",
    "RouteResult",
    "RouteSpec",
    "Substitution",
    "SubstitutionLevel",
    "canonical_endpoint",
    "classify",
    "common_tail",
    "compare",
    "compare_routes",
    "element_key",
    "find_logical_route",
    "find_logical_routes",
    "logical_route",
    "make_route_id",
    "parse_route_id",
    "route_by_id",
    "route_set",
    "source_data_as_of",
    "variant_observed_at",
    "variant_sources",
]
