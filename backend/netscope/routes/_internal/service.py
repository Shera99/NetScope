"""Сценарии модуля ``routes``: то, что вызывает слой приложения (HTTP, CLI).

Один сценарий — одна функция: маршрут по паре A→B, маршрут по ``route_id``, сравнение
маршрутов. Решения о данных (какой вариант пути взять, пересчитан ли идентификатор на
новом выпуске, из каких источников значения) принимаются здесь, а не в роутерах.
Ошибки сценариев — доменные исключения; в коды HTTP их переводит слой приложения.

Все маршруты одного вызова считаются на одной закреплённой версии RIB-вида
(``find_logical_routes``). ``DataRebuildingError`` (версии нет) приходит из ``routing``.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime

from netscope.common.db import AsyncConn
from netscope.geo.public import GeoReader
from netscope.routes._internal.compare import CompareInput, CompareResult, compare_routes
from netscope.routes._internal.logical import logical_route
from netscope.routes._internal.models import PathVariant, RouteResult
from netscope.routes._internal.route_id import (
    RouteIdError,
    RouteSpec,
    element_key,
    make_route_id,
    parse_route_id,
    variant_observed_at,
)
from netscope.routing.public import pin_rib
from netscope.sources.public import (
    SourceId,
    archive_version_label,
    get_collector,
    published_labels,
)

# Справочники маршрута: имена и страны AS, места концов (версия — последняя опубликованная).
REFERENCE_SOURCES = (SourceId.IPTOASN, SourceId.DBIP_LITE)

# Неразрешимая точка — ошибка запроса (07 §11.7); прочие причины — элемент unavailable.
ENDPOINT_ERRORS = frozenset(
    {"ENDPOINT_AMBIGUOUS", "ENDPOINT_NEEDS_NETWORK_CHOICE", "VALIDATION_ERROR"}
)


class EndpointUnresolvedError(ValueError):
    """Точка A или B не разрешается (MOAS, место вместо сети, неверный ввод)."""

    def __init__(self, result: RouteResult) -> None:
        super().__init__(result.message or result.reason_code or "endpoint")
        self.result = result


class RouteNotFoundError(LookupError):
    """``route_id`` испорчен или его вариант пути больше не наблюдается."""


class MeasuredRouteError(PermissionError):
    """Измеренный маршрут (``m.``-идентификатор): нужен вход, измерения — шаг 3."""


class NoRouteError(ValueError):
    """У пары A→B из спецификации нет готового маршрута (B вне RIB и т. п.)."""

    def __init__(self, pointer: str, reason_code: str) -> None:
        super().__init__(f"{pointer}: {reason_code}")
        self.pointer = pointer
        self.reason_code = reason_code


class DuplicateRouteError(ValueError):
    """Один и тот же маршрут указан в сравнении дважды."""

    def __init__(self, pointer: str) -> None:
        super().__init__(pointer)
        self.pointer = pointer


@dataclass(frozen=True, slots=True)
class RouteById:
    """Маршрут для сравнения по идентификатору; ``pointer`` — где он в запросе."""

    route_id: str
    pointer: str = ""


@dataclass(frozen=True, slots=True)
class RouteBySpec:
    """Маршрут для сравнения по паре A→B: первый по rank вариант, как в RouteSet."""

    a: str
    b: str
    pointer: str = ""


type RouteRef = RouteById | RouteBySpec


@dataclass(frozen=True, slots=True)
class RouteHit:
    """Найденный вариант пути: расчёт пары, сам вариант и его текущий ``route_id``."""

    result: RouteResult
    variant: PathVariant
    a: str
    b: str
    route_id: str
    superseded_route_id: str | None  # запрошенный id, если пересчитан на новом выпуске


@dataclass(frozen=True, slots=True)
class CompareOutcome:
    """Сравнение и всё, что нужно ответу: пересчитанные id, источники, моменты данных."""

    compared: CompareResult
    superseded: dict[str, str]  # текущий route_id → запрошенный
    sources: frozenset[SourceId]
    route_sources: dict[str, frozenset[SourceId]]  # route_id → предки его метрик
    data_as_of: dict[str, datetime]
    release_id: int | None


async def find_logical_route(
    conn: AsyncConn, source: str, destination: str, now: datetime | None = None
) -> RouteResult:
    """Логический путь A→B по текущей версии RIB-вида (CLI, замеры): без проверки точек.

    Raises:
        DataRebuildingError: опубликованной версии RIB-вида нет.
    """
    return (await find_logical_routes(conn, [(source, destination)], now))[0]


async def find_logical_routes(
    conn: AsyncConn,
    pairs: Sequence[tuple[str, str]],
    now: datetime | None = None,
    withheld: frozenset[SourceId] = frozenset(),
) -> list[RouteResult]:
    """Логические пути для нескольких пар A→B на одной закреплённой версии RIB-вида.

    ``withheld`` — отозванные наборы: в выборе пути (S3) они не участвуют.

    Raises:
        DataRebuildingError: опубликованной версии RIB-вида нет.
    """
    rib = await pin_rib(conn)
    geo = GeoReader(conn)
    moment = now or datetime.now(UTC)
    results = [await logical_route(rib, geo, a, b, moment, withheld) for a, b in pairs]
    labels = await published_labels(conn, REFERENCE_SOURCES)
    return [replace(r, reference_versions=labels) for r in results]


async def route_set(
    conn: AsyncConn, a: str, b: str, withheld: frozenset[SourceId] = frozenset()
) -> RouteResult:
    """RouteSet пары A→B (07 §11.7): все варианты пути или причина недоступности.

    Raises:
        EndpointUnresolvedError: точка не разрешается — это ошибка запроса, а не элемент.
        DataRebuildingError: опубликованной версии RIB-вида нет.
    """
    return _checked(await find_logical_routes(conn, [(a, b)], withheld=withheld))[0]


async def route_by_id(
    conn: AsyncConn, route_id: str, withheld: frozenset[SourceId] = frozenset()
) -> RouteHit:
    """Один маршрут по ``route_id`` (07 §11.8): пересчёт на текущем выпуске.

    Raises:
        RouteNotFoundError: id испорчен или вариант больше не наблюдается.
        EndpointUnresolvedError, DataRebuildingError: как у ``route_set``.
    """
    spec = _parse(route_id)
    result = await route_set(conn, spec.a, spec.b, withheld)
    return _pick(result, spec.a, spec.b, spec.element, route_id)


async def compare(
    conn: AsyncConn, refs: Sequence[RouteRef], withheld: frozenset[SourceId] = frozenset()
) -> CompareOutcome:
    """Сравнение 2–8 маршрутов на уровне AS (07 §11.9) на одной версии RIB-вида.

    Raises:
        MeasuredRouteError: среди идентификаторов есть ``m.`` (фаза 1b).
        RouteNotFoundError: id испорчен или вариант больше не наблюдается.
        NoRouteError: у пары из спецификации нет маршрута.
        DuplicateRouteError: один маршрут указан дважды.
        ValueError: маршрутов меньше двух или больше восьми.
        EndpointUnresolvedError, DataRebuildingError: как у ``route_set``.
    """
    wanted = [_wanted(ref) for ref in refs]
    pairs = list(dict.fromkeys((a, b) for a, b, _e, _id, _p in wanted))
    found = _checked(await find_logical_routes(conn, pairs, withheld=withheld))
    results = dict(zip(pairs, found, strict=True))
    hits: list[RouteHit] = []
    for a, b, element, requested, pointer in wanted:
        result = results[(a, b)]
        if element is None and (result.status != "ready" or not result.variants):
            raise NoRouteError(pointer, result.reason_code or "NO_ROUTE")
        hit = _pick(result, a, b, element, requested)
        if any(h.route_id == hit.route_id for h in hits):
            raise DuplicateRouteError(pointer)
        hits.append(hit)
    route_sources: dict[str, frozenset[SourceId]] = {}
    as_of: dict[str, datetime] = {}
    for hit in hits:
        used = variant_sources(hit.variant)
        for source, moment in source_data_as_of(hit.result, used).items():
            as_of[source] = min(as_of.get(source, moment), moment)
        if hit.result.source_position and hit.result.destination_position:
            used.add(SourceId.DBIP_LITE)  # нижняя граница RTT — по местам концов
        route_sources[hit.route_id] = frozenset(used)
    compared = compare_routes(
        [
            CompareInput(
                route_id=h.route_id,
                kind="logical_observed",
                as_chain=h.variant.as_chain,
                observed_at=variant_observed_at(h.result, h.variant),
                source_position=h.result.source_position,
                destination_position=h.result.destination_position,
            )
            for h in hits
        ]
    )
    return CompareOutcome(
        compared=compared,
        superseded={h.route_id: h.superseded_route_id for h in hits if h.superseded_route_id},
        sources=frozenset().union(*route_sources.values()),
        route_sources=route_sources,
        data_as_of=as_of,
        release_id=hits[-1].result.release_id if hits else None,
    )


def variant_sources(variant: PathVariant) -> set[SourceId]:
    """Внешние предки варианта: архивы его сессий (RIS, RouteViews) и справочники выбора (S3)."""
    archives = {get_collector(collector).source for collector, _peer in variant.peers}
    return archives | variant.selected_by


def source_data_as_of(result: RouteResult, sources: set[SourceId]) -> dict[str, datetime]:
    """Момент данных по источникам: самый старый дамп каждого из ``sources``."""
    as_of: dict[str, datetime] = {}
    for collector, moment in result.dump_times.items():
        source = get_collector(collector).source
        if source in sources:
            as_of[source.value] = min(as_of.get(source.value, moment), moment)
    return as_of


def _checked(results: list[RouteResult]) -> list[RouteResult]:
    for result in results:
        if result.status == "unavailable" and result.reason_code in ENDPOINT_ERRORS:
            raise EndpointUnresolvedError(result)
    return results


def _parse(route_id: str) -> RouteSpec:
    if route_id.startswith("m."):
        raise MeasuredRouteError(route_id)
    try:
        return parse_route_id(route_id)
    except RouteIdError as exc:
        raise RouteNotFoundError(route_id) from exc


def _wanted(ref: RouteRef) -> tuple[str, str, str | None, str | None, str]:
    if isinstance(ref, RouteBySpec):
        return ref.a, ref.b, None, None, ref.pointer
    spec = _parse(ref.route_id)
    return spec.a, spec.b, spec.element, ref.route_id, ref.pointer


def _pick(
    result: RouteResult, a: str, b: str, element: str | None, requested: str | None
) -> RouteHit:
    """Вариант пути: по ключу элемента из id или первый по rank для спецификации."""
    if result.status != "ready" or not result.variants or result.representativeness is None:
        raise RouteNotFoundError(requested or f"{a}→{b}")
    level = result.representativeness.level
    for variant in result.variants:
        key = element_key(level, variant)
        if element is None or key == element:
            route_id = make_route_id(a, b, key, result.release_id)
            superseded = requested if requested is not None and requested != route_id else None
            return RouteHit(result, variant, a, b, route_id, superseded)
    raise RouteNotFoundError(requested or f"{a}→{b}")


def source_versions(result: RouteResult, sources: set[SourceId]) -> dict[SourceId, str]:
    """Версия каждого источника значений (07 §9.3 ``provenance[].dataset_version``).

    RIS и RouteViews — самый старый дамп источника в закреплённой версии RIB-вида, в виде
    метки ``<коллектор>/<файл>`` (как в ``/v1/sources``); справочники — версия в работе.
    """
    out: dict[SourceId, str] = {}
    oldest: dict[SourceId, tuple[datetime, str]] = {}
    for collector, moment in result.dump_times.items():
        info = get_collector(collector)
        if info.source in sources and (
            info.source not in oldest or moment < oldest[info.source][0]
        ):
            file_name = info.rib_url(moment).rsplit("/", 1)[1]
            oldest[info.source] = (moment, archive_version_label(collector, file_name))
    for source in sources:
        if source in oldest:
            out[source] = oldest[source][1]
        elif source in result.reference_versions:
            out[source] = result.reference_versions[source]
    return out
