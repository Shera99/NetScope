"""Маршрут → схема ответа: ``RouteSet`` и ``LogicalObserved`` (07 §9.3, §9.5).

Только отображение готового результата модуля ``routes``: узлы и сегменты пути, конечные
точки с местом по geo-IP, provenance, confidence, репрезентативность, ``meta``. Решения о
данных (какой вариант, его ``route_id`` и время наблюдения) принимает модуль ``routes``.

Лицензионная политика (``app/api/policy.py``): вариант с отозванным источником пути не
выдаётся, а без вариантов — и подстановка с AS и префиксами концов из RIB-вида; имена AS
(iptoasn) и места (DB-IP) отозванного набора — ``null`` с ``*_reason_code``.
"""

from fastapi import Request

from netscope.app.api.envelope import Meta, build_meta
from netscope.app.api.errors import ReasonCode
from netscope.app.api.policy import (
    NO_WITHHELD,
    reason,
    require_displayable,
    source_set,
)
from netscope.app.api.policy_hits import ROUTING_SOURCES, note_withheld
from netscope.app.api.schemas.routes import (
    AsnRef,
    BasisOut,
    ConfidenceOut,
    EffectiveEndpoint,
    EndpointOut,
    EndpointPlace,
    FlagsOut,
    LogicalObserved,
    PathNode,
    PathOut,
    PathSegment,
    Position,
    Provenance,
    RepresentativenessOut,
    RouteSet,
    RouteSetItem,
    SubstitutionOut,
    VantagePoint,
)
from netscope.routes.public import (
    Endpoint,
    GeoPoint,
    PathVariant,
    RouteResult,
    SubstitutionLevel,
    classify,
    element_key,
    make_route_id,
    source_data_as_of,
    source_versions,
    variant_observed_at,
    variant_sources,
)
from netscope.sources.public import SOURCES, SourceId

# Справочники маршрута кроме выпуска RIB-вида: имена и страны AS, места концов (ETag).
ROUTE_REFERENCES = (SourceId.IPTOASN, SourceId.DBIP_LITE)

_BANNER = {
    SubstitutionLevel.S2: "path_from_vantage_not_from_a",
    SubstitutionLevel.S3: "path_from_vantage_not_from_a",
    SubstitutionLevel.S4: "common_tail_only",
}


def route_set(
    result: RouteResult, a: str, b: str, withheld: frozenset[SourceId] = NO_WITHHELD
) -> tuple[RouteSet, set[SourceId]]:
    """RouteSet по результату модуля ``routes`` и источники его значений.

    Варианты, среди источников которых есть отозванный набор, не выдаются; не осталось ни
    одного — элемент ``unavailable`` с ``SOURCE_NOT_DISPLAYABLE``.
    """
    src = (
        endpoint_out(result.source, result, is_source=True, withheld=withheld)
        if result.source
        else None
    )
    dst = (
        endpoint_out(result.destination, result, is_source=False, withheld=withheld)
        if result.destination
        else None
    )
    shown = _shown(result, withheld)
    if len(shown) < len(result.variants):
        hidden = {s for v in result.variants for s in variant_sources(v)} & withheld
        note_withheld("variant_hidden", hidden)
    result_reason: ReasonCode | None
    if result.status != "unavailable" and not shown:
        result_reason = ReasonCode.SOURCE_NOT_DISPLAYABLE
    else:
        result_reason = ReasonCode(result.reason_code) if result.reason_code else None
    if result.status == "unavailable" or not shown:
        item = RouteSetItem(
            route_id=None,
            kind="logical_observed",
            status="unavailable",
            rank=None,
            reason_code=result_reason,
            route=None,
        )
        placed = (src is not None and src.place) or (dst is not None and dst.place)
        return RouteSet(
            source_endpoint=src,
            destination_endpoint=dst,
            dataset_version=result.release_id,
            items=[item],
            n_alt_paths=0,
        ), ({SourceId.DBIP_LITE} if placed else set())

    if src is None or dst is None or result.confidence is None:
        raise RuntimeError("Готовый маршрут без конечных точек или достоверности")
    used: set[SourceId] = set()
    items = []
    for rank, variant in enumerate(shown, start=1):
        route, sources = logical(result, variant, a, b, src, dst, withheld)
        used |= sources
        items.append(
            RouteSetItem(
                route_id=route.route_id,
                kind="logical_observed",
                status="ready",
                rank=rank,
                reason_code=None,
                route=route,
            )
        )
    return RouteSet(
        source_endpoint=src,
        destination_endpoint=dst,
        dataset_version=result.release_id,
        items=items,
        n_alt_paths=0,
    ), used


def single_route(
    result: RouteResult,
    variant: PathVariant,
    a: str,
    b: str,
    withheld: frozenset[SourceId] = NO_WITHHELD,
) -> tuple[LogicalObserved, set[SourceId]]:
    """Один вариант пути с конечными точками — ответ ``GET /v1/routes/{route_id}``.

    Raises:
        ApiError: путь получен из отозванного набора (``404``, 07 §8.2).
    """
    if result.source is None or result.destination is None:
        raise RuntimeError("Готовый маршрут без конечных точек")
    require_displayable(withheld, variant_sources(variant))
    src = endpoint_out(result.source, result, is_source=True, withheld=withheld)
    dst = endpoint_out(result.destination, result, is_source=False, withheld=withheld)
    return logical(result, variant, a, b, src, dst, withheld)


def route_meta(
    request: Request,
    result: RouteResult,
    used: set[SourceId],
    *,
    superseded_route_id: str | None = None,
) -> Meta:
    """``meta`` маршрута: ``data_as_of`` — самый старый дамп каждого источника значений."""
    return build_meta(
        request,
        release=result.release_id,
        used=used,
        data_as_of=source_data_as_of(result, used),
        superseded_route_id=superseded_route_id,
    )


def _shown(result: RouteResult, withheld: frozenset[SourceId]) -> list[PathVariant]:
    """Варианты пути без отозванных наборов среди источников."""
    return [v for v in result.variants if not variant_sources(v) & withheld]


def endpoint_out(
    endpoint: Endpoint,
    result: RouteResult,
    *,
    is_source: bool,
    withheld: frozenset[SourceId] = NO_WITHHELD,
) -> EndpointOut:
    """Конечная точка: запрошенное, во что разрешено, подстановка (для A), место по geo-IP.

    Ни одного варианта показать нельзя — подстановки нет, а AS и префикс, найденные по LPM в
    отозванном RIB-виде, — ``null`` (как карточка префикса, которая в этом случае — ``404``).
    Введённое пользователем остаётся.
    """
    c = classify(endpoint.requested)
    shown = _shown(result, withheld)
    hidden = withheld & ROUTING_SOURCES if not shown else frozenset()
    if hidden:
        note_withheld("field_hidden", hidden)
    if is_source:
        effective = EffectiveEndpoint(
            type=c.kind if c.kind in ("asn", "ip", "prefix") else "asn",
            asn=None if hidden and c.kind != "asn" else endpoint.asn,
            prefix=c.value if c.kind == "prefix" else None,
            ip=c.value if c.kind == "ip" else None,
        )
    else:
        effective = EffectiveEndpoint(
            type="ip" if c.kind == "ip" else "prefix",
            asn=None if hidden else result.destination_origin,
            prefix=endpoint.effective if not hidden else (c.value if c.kind == "prefix" else None),
            ip=c.value if c.kind == "ip" else None,
        )
    method = "asn" if endpoint.resolution_method == "asn" else "lpm"
    substitution = None
    if is_source and result.substitution is not None and shown:
        s = result.substitution
        vantage = None
        if s.level is SubstitutionLevel.S0:
            vantage = AsnRef(type="asn", asn=s.from_asn)
        elif via := _via_shown(result, shown):
            vantage = AsnRef(type="asn", asn=via[0])
        substitution = SubstitutionOut(
            level=s.level.value,
            method=s.method,
            vantage=vantage,
            banner=_BANNER.get(s.level),
            # Подстановка выбрана по показанным вариантам (скрытые в ответ не входят).
            source_set=source_set(source for v in shown for source in variant_sources(v)),
        )
    point = result.source_position if is_source else result.destination_position
    place_reason = reason(withheld, SourceId.DBIP_LITE) if point is not None else None
    place = None
    if point is not None and place_reason is None:
        place = EndpointPlace(
            lon=point.lon,
            lat=point.lat,
            city=point.city,
            country_code=point.country_code,
            geo_source="dbip_lite",
            note="geo_ip_not_verified",
        )
    return EndpointOut(
        requested=endpoint.requested,
        effective=effective,
        resolution_method=method,
        substitution=substitution,
        place=place,
        place_reason_code=place_reason,
    )


def _via_shown(result: RouteResult, shown: list[PathVariant]) -> tuple[int, ...]:
    """AS, откуда показан путь; если часть вариантов скрыта — только AS показанных."""
    if result.substitution is None:
        return ()
    via = result.substitution.via_asns
    if len(shown) == len(result.variants):
        return via
    seen = {asn for v in shown for _, asn in v.peers}
    seen |= {v.attachment[1] for v in shown if v.attachment is not None}
    return tuple(asn for asn in via if asn in seen)


def logical(
    result: RouteResult,
    v: PathVariant,
    a: str,
    b: str,
    src: EndpointOut,
    dst: EndpointOut,
    withheld: frozenset[SourceId] = NO_WITHHELD,
) -> tuple[LogicalObserved, set[SourceId]]:
    """Один путь RouteSet: узлы, provenance, confidence, репрезентативность."""
    if result.confidence is None or result.representativeness is None:
        raise RuntimeError("Готовый маршрут без достоверности")
    level = result.representativeness.level
    sources = variant_sources(v)
    nodes, segments = _path(result, v, level, withheld)
    if any(n.name or n.registration_cc for n in nodes):
        sources.add(SourceId.IPTOASN)
    if any(n.pos for n in nodes) or src.place or dst.place:
        sources.add(SourceId.DBIP_LITE)
    # У общего хвоста S4 одной точки наблюдения нет: collector и peer_asn — null.
    # Нет её и у «A и B в одной AS» (support = 0): сессии видели префикс, а не путь.
    first = v.peers[0] if v.support and level is not SubstitutionLevel.S4 else None
    versions = source_versions(result, sources)
    observed = variant_observed_at(result, v)
    method = result.substitution.method if result.substitution else "BGP_SELF"
    route = LogicalObserved(
        kind="logical_observed",
        route_id=make_route_id(a, b, element_key(level, v), result.release_id),
        granularity="as",
        source_endpoint=src,
        destination_endpoint=dst,
        vantage_point=VantagePoint(
            provider="bgp",
            collector=first[0] if first else None,
            peer_asn=first[1] if first else None,
            observed_by=v.support,
            level=level.value,
            method=method,
        ),
        observed_at=observed,
        valid_as_of=observed,
        direction="a_to_b",
        dst_prefix_matched=v.prefix,
        path=PathOut(nodes=nodes, segments=segments, source_set=source_set(variant_sources(v))),
        provenance=[
            Provenance(
                source_id=s.value,
                # Версия одного источника (07 §9.3): дамп коллектора или версия справочника.
                dataset_version=versions.get(s, str(result.release_id)),
                license_code=SOURCES[s].license_code,
            )
            for s in sorted(sources)
        ],
        confidence=ConfidenceOut(
            level=result.confidence.level.label,
            observation_level=result.confidence.observation_level.label,
            weakest=None,
            coverage=result.confidence.coverage,
            basis=[BasisOut(code=x.code, effect=x.effect) for x in result.confidence.basis],
        ),
        representativeness=RepresentativenessOut(
            level=level.value,
            substituted_from=(
                AsnRef(type="asn", asn=result.representativeness.substituted_from)
                if result.representativeness.substituted_from is not None
                else None
            ),
            cap=result.representativeness.cap.label if result.representativeness.cap else None,
        ),
        final_level=result.confidence.level.label,
        evidence_class="observed_at_peer",
        flags=FlagsOut(
            flow_stable=None,
            prepending_removed=v.prepending_removed,
            as_set_present=v.as_set_present,
        ),
    )
    return route, sources


def _path(
    result: RouteResult, v: PathVariant, level: SubstitutionLevel, withheld: frozenset[SourceId]
) -> tuple[list[PathNode], list[PathSegment]]:
    """Узлы и сегменты: S2 начинается с A и присоединения A→U, S3/S4 — с точки наблюдения."""
    chain = list(v.as_chain)
    attachment = v.attachment is not None
    if attachment and v.attachment is not None:
        chain = [v.attachment[0], *chain]
    starts_at_a = level in (SubstitutionLevel.S0, SubstitutionLevel.S1, SubstitutionLevel.S2)
    nodes = []
    for i, asn in enumerate(chain):
        last = i == len(chain) - 1
        if last:
            role, pos = "origin", result.destination_position
        elif i == 0:
            role = "source" if starts_at_a else "vantage"
            pos = result.source_position if starts_at_a else None
        else:
            role, pos = "transit", None
        name, cc = result.as_names.get(asn), result.as_countries.get(asn)
        name_reason = reason(withheld, SourceId.IPTOASN) if name or cc else None
        geo_reason = reason(withheld, SourceId.DBIP_LITE) if pos else None
        if name_reason:
            name, cc = None, None
        if geo_reason:
            pos = None
        sources = variant_sources(v)
        if name or cc:
            sources.add(SourceId.IPTOASN)
        if pos:
            sources.add(SourceId.DBIP_LITE)
        node = _node(i, asn, role, pos, name, cc, sources)
        nodes.append(
            node.model_copy(update={"name_reason_code": name_reason, "geo_reason_code": geo_reason})
        )
    segments = [
        PathSegment(
            from_=i,
            to=i + 1,
            geometry_kind="attachment" if attachment and i == 0 else "schematic",
        )
        for i in range(len(chain) - 1)
    ]
    return nodes, segments


def _node(
    index: int,
    asn: int,
    role: str,
    pos: GeoPoint | None,
    name: str | None,
    cc: str | None,
    sources: set[SourceId],
) -> PathNode:
    return PathNode(
        index=index,
        asn=asn,
        name=name,
        registration_cc=cc,
        role=role,
        pos=Position(lon=pos.lon, lat=pos.lat) if pos else None,
        geo_precision="city" if pos else "none",
        geo_source="dbip_lite" if pos else None,
        anchor_kind="endpoint_geoip" if pos else None,
        note="geo_ip_not_verified" if pos else None,
        source_set=source_set(sources),
    )
