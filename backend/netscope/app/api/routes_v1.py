"""``GET /v1/routes`` — канонический расчёт RouteSet для пары A→B (07 §11.7).

Фаза 1a: только ``logical_observed``. Синхронный обработчик: FastAPI выполняет его в
пуле потоков, а запрос к БД (psycopg) не блокирует цикл событий.
"""

import base64
import binascii
import json
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Path, Query, Request, Response

from netscope.app.api.caching import apply_public_get, is_not_modified, strong_etag
from netscope.app.api.envelope import AttributionRef, Envelope, Links, Meta, SourceRef
from netscope.app.api.problems import (
    ApiError,
    Candidate,
    ProblemError,
    ReasonCode,
    TransportCode,
    problem_examples,
)
from netscope.app.api.schemas_routes import (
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
from netscope.common.db import psycopg_conninfo
from netscope.routes.public import (
    Endpoint,
    GeoPoint,
    PathVariant,
    RouteResult,
    SubstitutionLevel,
    classify,
    find_logical_route,
)
from netscope.routing.public import DataRebuildingError
from netscope.sources.public import SOURCES, SourceId, get_collector

router = APIRouter(prefix="/v1", tags=["routes"])

# Эпоха лицензионной политики: механизм пересчёта (06 §5.4) ещё не включён.
POLICY_EPOCH = 0
ROUTES_CDN_MAX_AGE = 60
DATA_REBUILDING_RETRY_S = 30
# Ошибки ввода конечных точек — 422 (07 §11.7), остальные причины — элемент unavailable.
_ENDPOINT_ERRORS = {"ENDPOINT_AMBIGUOUS", "ENDPOINT_NEEDS_NETWORK_CHOICE", "VALIDATION_ERROR"}
_BANNER = {
    SubstitutionLevel.S2: "path_from_vantage_not_from_a",
    SubstitutionLevel.S3: "path_from_vantage_not_from_a",
    SubstitutionLevel.S4: "common_tail_only",
}


@router.get(
    "/routes",
    operation_id="routes_get_route_set",
    summary="Маршрут A→B (RouteSet)",
    response_model=Envelope[RouteSet],
    response_description="Набор путей A→B в порядке rank; ответ одинаков для всех и кешируется.",
    responses={
        304: {"description": "Не изменилось (If-None-Match совпал с ETag)."},
        **problem_examples(
            (422, TransportCode.VALIDATION_ERROR, "Invalid request"),
            (422, ReasonCode.ENDPOINT_AMBIGUOUS, "Endpoint is ambiguous"),
            (422, ReasonCode.ENDPOINT_NEEDS_NETWORK_CHOICE, "Endpoint needs a network choice"),
            (503, ReasonCode.DATA_REBUILDING, "Routing data is being rebuilt"),
        ),
    },
    openapi_extra={
        "x-netscope-phase": "1a",
        "x-netscope-cost": 5,
        "x-netscope-cache": "public-get",
    },
)
def get_route_set(
    request: Request,
    response: Response,
    a: Annotated[
        str,
        Query(
            description="Точка A: IP, CIDR или ASN с префиксом AS.",
            examples=["AS17117", "77.88.8.1", "193.0.0.0/21"],
        ),
    ],
    b: Annotated[
        str,
        Query(description="Точка B: IP или CIDR (ASN и hostname — позже).", examples=["8.8.8.8"]),
    ],
    kinds: Annotated[
        str,
        Query(
            description="Типы маршрута через запятую; в фазе 1a — только logical_observed.",
            examples=["logical_observed"],
        ),
    ] = "logical_observed",
    at: Annotated[
        str, Query(description="Момент данных; в MVP только latest (07 §3.5).", examples=["latest"])
    ] = "latest",
    vantage: Annotated[
        str,
        Query(description="Точка наблюдения: auto — лестница S0–S4 (08 §3.5).", examples=["auto"]),
    ] = "auto",
) -> Any:
    """Строит логический путь A→B по закреплённой версии RIB-вида.

    Лестница подстановки S0–S4 (08 §7), достоверность по таблице правил MVP (08 §10).
    Источник — RIB-вид ``rib_view_vN`` и соседство AS; внешних вызовов нет.
    Неразрешимая точка (MOAS у A, город) — ``422``; цель вне RIB и отсутствие пути —
    элемент ``unavailable`` при статусе ``200``. Фаза 1a.
    """
    _validate_params(kinds, at, vantage)
    result = _compute(request, a, b)

    etag = strong_etag(result.release_id, POLICY_EPOCH, request)
    if is_not_modified(request, etag):
        not_modified = Response(status_code=304)
        apply_public_get(not_modified, etag, ROUTES_CDN_MAX_AGE)
        return not_modified
    apply_public_get(response, etag, ROUTES_CDN_MAX_AGE)

    route_set, used = build_route_set(result, a, b)
    return Envelope[RouteSet](
        data=route_set,
        meta=_meta(request, result, used),
        links=Links(self_=f"{request.url.path}?{request.url.query}"),
    )


@router.get(
    "/routes/{route_id}",
    operation_id="routes_get_route",
    summary="Один маршрут по route_id",
    response_model=Envelope[LogicalObserved],
    response_description="Маршрут logical_observed; при смене выпуска — пересчитанный.",
    responses={
        304: {"description": "Не изменилось (If-None-Match совпал с ETag)."},
        **problem_examples(
            (404, TransportCode.NOT_FOUND, "Route not found"),
            (422, ReasonCode.ENDPOINT_AMBIGUOUS, "Endpoint is ambiguous"),
            (503, ReasonCode.DATA_REBUILDING, "Routing data is being rebuilt"),
        ),
    },
    openapi_extra={
        "x-netscope-phase": "1a",
        "x-netscope-cost": 5,
        "x-netscope-cache": "public-get",
    },
)
def get_route(
    request: Request,
    response: Response,
    route_id: Annotated[
        str,
        Path(
            description="Идентификатор из RouteSet: r1.<base64url(запрос и элемент)>.<release_id>.",
            examples=["r1.eyJhIjoiQVMxNzExNyJ9.13"],
        ),
    ],
) -> Any:
    """Один маршрут по ``route_id`` (07 §11.8).

    Идентификатор обратим: из него восстанавливаются A, B и ключ элемента, маршрут
    пересчитывается. Если выпуск данных из идентификатора уже заменён, расчёт идёт на
    текущем выпуске: ответ ``200`` с новым ``route_id`` и ``meta.superseded_route_id``.
    Неизвестный или испорченный идентификатор и маршрут, которого больше нет в данных, —
    ``404 NOT_FOUND``. Фаза 1a.
    """
    spec, release = parse_route_id(route_id)
    a, b = spec["a"], spec["b"]
    result = _compute(request, a, b)
    if result.status == "unavailable" or result.source is None or result.destination is None:
        raise _route_not_found()

    etag = strong_etag(result.release_id, POLICY_EPOCH, request)
    if is_not_modified(request, etag):
        not_modified = Response(status_code=304)
        apply_public_get(not_modified, etag, ROUTES_CDN_MAX_AGE)
        return not_modified

    src = _endpoint_out(result.source, result, is_source=True)
    dst = _endpoint_out(result.destination, result, is_source=False)
    expected = make_route_id(a, b, spec["e"], result.release_id)
    for variant in result.variants:
        route, sources = _logical(result, variant, a, b, src, dst)
        if route.route_id == expected:
            break
    else:
        raise _route_not_found()
    apply_public_get(response, etag, ROUTES_CDN_MAX_AGE)
    meta = _meta(request, result, sources)
    if release != result.release_id:
        meta = meta.model_copy(update={"superseded_route_id": route_id})
    return Envelope[LogicalObserved](data=route, meta=meta, links=Links(self_=request.url.path))


def parse_route_id(raw: str) -> tuple[dict[str, str], int | None]:
    """Spec и выпуск из ``r1.<base64url(spec)>.<release_id>``; ошибка формата — 404 (07 §3.2)."""
    parts = raw.split(".")
    if len(parts) != 3 or parts[0] != "r1":
        raise _route_not_found()
    try:
        token = parts[1] + "=" * (-len(parts[1]) % 4)
        spec = json.loads(base64.urlsafe_b64decode(token))
        release = None if parts[2] == "None" else int(parts[2])
    except (ValueError, binascii.Error) as exc:
        raise _route_not_found() from exc
    if (
        not isinstance(spec, dict)
        or spec.get("k") != "lo"
        or not all(isinstance(spec.get(key), str) and spec.get(key) for key in ("a", "b", "e"))
    ):
        raise _route_not_found()
    return {key: str(spec[key]) for key in ("a", "b", "e")}, release


def _route_not_found() -> ApiError:
    return ApiError(
        404,
        TransportCode.NOT_FOUND,
        "Route not found",
        "Unknown route id, or the route is no longer observed in the current data.",
    )


def _compute(request: Request, a: str, b: str) -> RouteResult:
    """Расчёт A→B: 503 при пересборке данных, 422 при неразрешимой точке."""
    try:
        result = find_logical_route(psycopg_conninfo(request.app.state.settings), a, b)
    except DataRebuildingError as exc:
        raise ApiError(
            503,
            ReasonCode.DATA_REBUILDING,
            "Routing data is being rebuilt",
            "No published RIB view version; retry shortly.",
            retry_after=DATA_REBUILDING_RETRY_S,
        ) from exc
    if result.status == "unavailable" and result.reason_code in _ENDPOINT_ERRORS:
        raise _endpoint_error(result)
    return result


def build_route_set(result: RouteResult, a: str, b: str) -> tuple[RouteSet, set[SourceId]]:
    """RouteSet по результату модуля routes и множество источников его значений."""
    src = _endpoint_out(result.source, result, is_source=True) if result.source else None
    dst = _endpoint_out(result.destination, result, is_source=False) if result.destination else None
    if result.status == "unavailable":
        item = RouteSetItem(
            route_id=None,
            kind="logical_observed",
            status="unavailable",
            rank=None,
            reason_code=ReasonCode(result.reason_code) if result.reason_code else None,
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
    for rank, variant in enumerate(result.variants, start=1):
        route, sources = _logical(result, variant, a, b, src, dst)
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


def make_route_id(a: str, b: str, element: str, release_id: int | None) -> str:
    """``r1.<base64url(канонический spec + ключ элемента)>.<release_id>`` (07 §3.2, S5-47)."""
    spec = {
        "a": _canonical(a),
        "b": _canonical(b),
        "k": "lo",
        "at": "latest",
        "v": "auto",
        "e": element,
    }
    token = base64.urlsafe_b64encode(
        json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()
    ).rstrip(b"=")
    return f"r1.{token.decode()}.{release_id}"


def _validate_params(kinds: str, at: str, vantage: str) -> None:
    errors = []
    requested = {k.strip() for k in kinds.split(",") if k.strip()}
    if requested != {"logical_observed"}:
        errors.append(("kinds", "Only 'logical_observed' is available in phase 1a"))
    if at != "latest":
        errors.append(("at", "Only 'latest' is supported (history is phase 2)"))
    if vantage != "auto":
        errors.append(("vantage", "Only 'auto' is supported yet"))
    if errors:
        raise ApiError(
            422,
            TransportCode.VALIDATION_ERROR,
            "Invalid request",
            errors=[ProblemError(pointer=p, message=m, code="value_error") for p, m in errors],
        )


def _endpoint_error(result: RouteResult) -> ApiError:
    code = result.reason_code or "VALIDATION_ERROR"
    titles = {
        "ENDPOINT_AMBIGUOUS": "Endpoint is ambiguous",
        "ENDPOINT_NEEDS_NETWORK_CHOICE": "Endpoint needs a network choice",
        "VALIDATION_ERROR": "Invalid request",
    }
    # detail — по-английски (07 §4.1); сообщение модуля routes — для CLI, на русском.
    details = {
        "ENDPOINT_AMBIGUOUS": "The endpoint prefix has several origin ASes (MOAS); "
        "repeat the request with one of the candidates.",
        "ENDPOINT_NEEDS_NETWORK_CHOICE": "A place is not a network; choose an AS or a prefix.",
        "VALIDATION_ERROR": "Endpoint is not an IP address, a prefix or an AS number.",
    }
    candidates = [Candidate(type="asn", asn=asn) for asn in result.candidates] or None
    enum_code: ReasonCode | TransportCode = (
        TransportCode.VALIDATION_ERROR if code == "VALIDATION_ERROR" else ReasonCode(code)
    )
    return ApiError(422, enum_code, titles[code], details[code], candidates=candidates)


def _canonical(raw: str) -> str:
    c = classify(raw)
    return f"AS{c.value}" if c.kind == "asn" else c.value


def _endpoint_out(endpoint: Endpoint, result: RouteResult, *, is_source: bool) -> EndpointOut:
    c = classify(endpoint.requested)
    if is_source:
        effective = EffectiveEndpoint(
            type=c.kind if c.kind in ("asn", "ip", "prefix") else "asn",
            asn=endpoint.asn,
            prefix=c.value if c.kind == "prefix" else None,
            ip=c.value if c.kind == "ip" else None,
        )
    else:
        effective = EffectiveEndpoint(
            type="ip" if c.kind == "ip" else "prefix",
            asn=result.destination_origin,
            prefix=endpoint.effective,
            ip=c.value if c.kind == "ip" else None,
        )
    method = "asn" if endpoint.resolution_method == "asn" else "lpm"
    substitution = None
    if is_source and result.substitution is not None:
        s = result.substitution
        vantage = None
        if s.level is SubstitutionLevel.S0:
            vantage = AsnRef(type="asn", asn=s.from_asn)
        elif s.via_asns:
            vantage = AsnRef(type="asn", asn=s.via_asns[0])
        substitution = SubstitutionOut(
            level=s.level.value,
            method=s.method,
            vantage=vantage,
            banner=_BANNER.get(s.level),
        )
    point = result.source_position if is_source else result.destination_position
    place = None
    if point is not None:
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
    )


def _logical(
    result: RouteResult,
    v: PathVariant,
    a: str,
    b: str,
    src: EndpointOut,
    dst: EndpointOut,
) -> tuple[LogicalObserved, set[SourceId]]:
    """Один путь RouteSet: узлы, provenance, confidence, репрезентативность."""
    if result.confidence is None or result.representativeness is None:
        raise RuntimeError("Готовый маршрут без достоверности")
    level = result.representativeness.level
    sources: set[SourceId] = {get_collector(c).source for c, _ in v.peers}
    element = _element_key(level, v)
    nodes, segments = _path(result, v, level)
    if any(n.name or n.registration_cc for n in nodes):
        sources.add(SourceId.IPTOASN)
    if any(n.pos for n in nodes) or src.place or dst.place:
        sources.add(SourceId.DBIP_LITE)
    # У общего хвоста S4 одной точки наблюдения нет: collector и peer_asn — null.
    first = v.peers[0] if v.peers and level is not SubstitutionLevel.S4 else None
    observed = _observed_at(result, v)
    method = result.substitution.method if result.substitution else "BGP_SELF"
    route = LogicalObserved(
        kind="logical_observed",
        route_id=make_route_id(a, b, element, result.release_id),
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
        path=PathOut(nodes=nodes, segments=segments),
        provenance=[
            Provenance(
                source_id=s.value,
                dataset_version=str(result.release_id),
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


def _element_key(level: SubstitutionLevel, v: PathVariant) -> str:
    """Ключ элемента в route_id: peer, U (S2) или общий хвост (S4)."""
    peer = f"p:{v.peers[0][0]}:{v.peers[0][1]}" if v.peers else ""
    if v.attachment is not None:
        return f"u:{v.attachment[1]}:{peer}"
    if level is SubstitutionLevel.S4:
        return "t"
    return peer or "s"


def _path(
    result: RouteResult, v: PathVariant, level: SubstitutionLevel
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
        nodes.append(
            _node(i, asn, role, pos, result.as_names.get(asn), result.as_countries.get(asn))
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
    index: int, asn: int, role: str, pos: GeoPoint | None, name: str | None, cc: str | None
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
    )


def _observed_at(result: RouteResult, v: PathVariant) -> datetime | None:
    times = [result.dump_times[c] for c, _ in v.peers if c in result.dump_times]
    return min(times) if times else result.data_as_of


def _meta(request: Request, result: RouteResult, used: set[SourceId]) -> Meta:
    as_of: dict[str, datetime] = {}
    for collector, moment in result.dump_times.items():
        source = get_collector(collector).source
        if source in used:
            key = source.value
            as_of[key] = min(as_of.get(key, moment), moment)
    ordered = sorted(used)
    return Meta(
        request_id=str(getattr(request.state, "request_id", "")),
        dataset_version=result.release_id,
        policy_epoch=POLICY_EPOCH,
        data_as_of=as_of,
        sources=[
            SourceRef(
                id=s.value,
                name=SOURCES[s].public_name,
                license_code=SOURCES[s].license_code,
                url=SOURCES[s].home_url,
            )
            for s in ordered
        ],
        attribution=[
            AttributionRef(
                source_id=s.value, text=SOURCES[s].attribution_text, url=SOURCES[s].home_url
            )
            for s in ordered
        ],
    )
