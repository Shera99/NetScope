"""Карточки AS, префикса и IP (07 §11.3–11.4).

Источники: реестр AS (iptoasn), топологический набор (``as_adjacency``, ``as_position``),
интервалы ``prefix_origin`` и DB-IP для места IP. Все они постоянные, поэтому карточки
работают и при пересборке RIB-вида; только знаменатель видимости (``peers_total``) берётся
из текущей версии и при её отсутствии равен null с ``DATA_REBUILDING``.
"""

import base64
import ipaddress
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Path, Query, Request, Response

from netscope.app.api.caching import apply_public_get, is_not_modified, strong_etag
from netscope.app.api.envelope import AttributionRef, Envelope, Links, Meta, SourceRef
from netscope.app.api.problems import (
    ApiError,
    ProblemError,
    ReasonCode,
    TransportCode,
    problem_examples,
)
from netscope.app.api.schemas_cards import (
    AddressCard,
    AsCard,
    AsCounts,
    EdgePositionStats,
    GeoOut,
    NameRef,
    NeighborOut,
    NeighborsPage,
    ObservedRole,
    OriginOut,
    OriginPrefixOut,
    PrefixesPage,
    Visibility,
)
from netscope.common.db import psycopg_conninfo
from netscope.geo.public import GeoReader
from netscope.routing.public import (
    as_neighbor_count,
    as_neighbors,
    as_position,
    as_prefix_stats,
    as_prefixes,
    current_release,
    lookup_as,
    lpm,
    path_set_size,
)
from netscope.sources.public import SOURCES, SourceId

router = APIRouter(prefix="/v1")

POLICY_EPOCH = 0
AS_CDN_MAX_AGE = 300
ADDRESS_CDN_MAX_AGE = 60
MAX_ASN = 4_294_967_295
_ROUTING_SOURCES = (SourceId.RIPE_RIS, SourceId.ROUTEVIEWS)
_ERRORS_AS = problem_examples(
    (404, TransportCode.NOT_FOUND, "AS not observed"),
    (422, TransportCode.VALIDATION_ERROR, "Invalid request"),
)
_ERRORS_ADDRESS = problem_examples((422, TransportCode.VALIDATION_ERROR, "Invalid request"))
_EXTRA_AS = {"x-netscope-phase": "1a", "x-netscope-cost": 1, "x-netscope-cache": "public-get"}

AsnPath = Annotated[int, Path(ge=1, le=MAX_ASN, description="Номер AS.", examples=[174])]
LimitQuery = Annotated[int, Query(ge=1, le=100, description="Размер страницы.", examples=[50])]
CursorQuery = Annotated[
    str | None, Query(description="Курсор из next_cursor предыдущей страницы.", examples=[None])
]


@contextmanager
def _connect(request: Request) -> Iterator[psycopg.Connection[Any]]:
    with psycopg.connect(psycopg_conninfo(request.app.state.settings), autocommit=True) as conn:
        yield conn


def _meta(request: Request, release: int | None, used: Iterable[SourceId]) -> Meta:
    ordered = sorted(set(used))
    return Meta(
        request_id=str(getattr(request.state, "request_id", "")),
        dataset_version=release,
        policy_epoch=POLICY_EPOCH,
        data_as_of={},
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


def _cached(request: Request, response: Response, release: int | None, max_age: int) -> bool:
    """Ставит кеш-заголовки; True — клиенту можно ответить 304."""
    etag = strong_etag(release, POLICY_EPOCH, request)
    apply_public_get(response, etag, max_age)
    return is_not_modified(request, etag)


def _not_modified(response: Response) -> Response:
    out = Response(status_code=304)
    for key in ("ETag", "Cache-Control", "Cloudflare-CDN-Cache-Control", "Vary"):
        if key in response.headers:
            out.headers[key] = response.headers[key]
    return out


def _cursor_offset(cursor: str | None) -> int:
    """Курсор ``c1.<base64url(offset)>``; испорченный — 422."""
    if not cursor:
        return 0
    try:
        prefix, token = cursor.split(".", 1)
        offset = int(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)).decode())
        if prefix != "c1" or offset < 0:
            raise ValueError(cursor)
    except ValueError as exc:
        raise ApiError(
            422,
            TransportCode.VALIDATION_ERROR,
            "Invalid request",
            errors=[ProblemError(pointer="cursor", message="Invalid cursor", code="value_error")],
        ) from exc
    return offset


def _next_cursor(offset: int, limit: int, got: int) -> str | None:
    if got < limit:
        return None
    token = base64.urlsafe_b64encode(str(offset + limit).encode()).rstrip(b"=").decode()
    return f"c1.{token}"


@router.get(
    "/asns/{asn}",
    tags=["asn"],
    operation_id="asn_get_card",
    summary="Карточка AS",
    response_model=Envelope[AsCard],
    response_description="Имя и страна регистрации, роль в путях, видимость, соседи и префиксы.",
    responses={304: {"description": "Не изменилось (If-None-Match совпал с ETag)."}, **_ERRORS_AS},
    openapi_extra={**_EXTRA_AS, "x-netscope-cost": 2},
)
def get_as_card(request: Request, response: Response, asn: AsnPath) -> Any:
    """Карточка AS: имя и страна регистрации (iptoasn), роль в путях топологического
    набора (транзит, stub, transit degree), видимость её префиксов, число соседей и
    префиксов. Отношения AS и cone — Phase 2 (``rel_type`` всегда null). ``404`` — AS нет ни в
    реестре, ни в наблюдениях. Фаза 1a.
    """
    with _connect(request) as conn:
        registry = {m.asn: m for m in lookup_as(conn, [asn])}
        position = as_position(conn, asn)
        v4, v6, max_peers = as_prefix_stats(conn, asn)
        neighbors = as_neighbor_count(conn, asn)
        if asn not in registry and position is None and v4 + v6 == 0 and neighbors == 0:
            raise ApiError(
                404, TransportCode.NOT_FOUND, "AS not observed", f"AS{asn} is not observed."
            )
        total = path_set_size(conn)
        release = current_release(conn)
    if _cached(request, response, release, AS_CDN_MAX_AGE):
        return _not_modified(response)
    info = registry.get(asn)
    card = AsCard(
        asn=asn,
        name=NameRef(value=info.name, source_id="iptoasn") if info and info.name else None,
        country=info.registration_cc if info else None,
        org_group=None,
        observed_role=ObservedRole(
            is_stub=(position.n_transit == 0) if position else None,
            transit_degree=position.transit_degree if position else None,
            n_transit=position.n_transit if position else None,
            n_origin=position.n_origin if position else None,
        ),
        visibility=Visibility(
            peers_seen=max_peers,
            peers_total=total,
            reason_code=None if total is not None else ReasonCode.DATA_REBUILDING,
        ),
        counts=AsCounts(neighbors=neighbors, prefixes_v4=v4, prefixes_v6=v6),
        rel_type=None,
    )
    links = Links(self_=request.url.path)
    return Envelope[AsCard](
        data=card, meta=_meta(request, release, (SourceId.IPTOASN, *_ROUTING_SOURCES)), links=links
    )


@router.get(
    "/asns/{asn}/neighbors",
    tags=["asn"],
    operation_id="asn_list_neighbors",
    summary="Соседи AS",
    response_model=Envelope[NeighborsPage],
    response_description="Соседи с position_stats, по числу сессий убыв.",
    responses={304: {"description": "Не изменилось."}, **_ERRORS_ADDRESS},
    openapi_extra=_EXTRA_AS,
)
def get_as_neighbors(
    request: Request,
    response: Response,
    asn: AsnPath,
    limit: LimitQuery = 50,
    cursor: CursorQuery = None,
) -> Any:
    """Соседи AS по топологическому набору: ``position_stats`` ребра и признак кандидата в
    upstream (сосед хоть раз стоял ближе к точке наблюдения). Типов отношений нет (C-03).
    Фаза 1a.
    """
    offset = _cursor_offset(cursor)
    with _connect(request) as conn:
        rows = as_neighbors(conn, asn, limit, offset)
        names = {m.asn: m for m in lookup_as(conn, [r.asn for r in rows])}
        release = current_release(conn)
    if _cached(request, response, release, AS_CDN_MAX_AGE):
        return _not_modified(response)
    items = [
        NeighborOut(
            asn=r.asn,
            name=names[r.asn].name if r.asn in names else None,
            registration_cc=names[r.asn].registration_cc if r.asn in names else None,
            position_stats=EdgePositionStats(
                a_left_of_b=r.self_left,
                b_left_of_a=r.neighbor_left,
                n_peers=r.n_peers,
                n_collectors=r.n_collectors,
            ),
            upstream_candidate=r.neighbor_left > 0,
            seen_at_peers=r.n_peers,
        )
        for r in rows
    ]
    page = NeighborsPage(asn=asn, items=items, next_cursor=_next_cursor(offset, limit, len(rows)))
    return Envelope[NeighborsPage](
        data=page,
        meta=_meta(request, release, (SourceId.IPTOASN, *_ROUTING_SOURCES)),
        links=Links(self_=f"{request.url.path}?{request.url.query}"),
    )


@router.get(
    "/asns/{asn}/prefixes",
    tags=["asn"],
    operation_id="asn_list_prefixes",
    summary="Префиксы AS",
    response_model=Envelope[PrefixesPage],
    response_description="Префиксы, которые AS сейчас анонсирует.",
    responses={304: {"description": "Не изменилось."}, **_ERRORS_ADDRESS},
    openapi_extra=_EXTRA_AS,
)
def get_as_prefixes(
    request: Request,
    response: Response,
    asn: AsnPath,
    limit: LimitQuery = 50,
    cursor: CursorQuery = None,
) -> Any:
    """Префиксы, у которых AS — текущий origin (``prefix_origin``), с числом сессий и
    коллекторов, которые их видят. Сначала IPv4, затем IPv6. Фаза 1a.
    """
    offset = _cursor_offset(cursor)
    with _connect(request) as conn:
        rows = as_prefixes(conn, asn, limit, offset)
        release = current_release(conn)
    if _cached(request, response, release, AS_CDN_MAX_AGE):
        return _not_modified(response)
    page = PrefixesPage(
        asn=asn,
        items=[OriginPrefixOut(prefix=p, peers_seen=n, collectors_seen=c) for p, n, c in rows],
        next_cursor=_next_cursor(offset, limit, len(rows)),
    )
    return Envelope[PrefixesPage](
        data=page,
        meta=_meta(request, release, _ROUTING_SOURCES),
        links=Links(self_=f"{request.url.path}?{request.url.query}"),
    )


@router.get(
    "/prefixes/{network}/{length}",
    tags=["prefixes-ips"],
    operation_id="prefixes_get_card",
    summary="Карточка префикса",
    response_model=Envelope[AddressCard],
    response_description="Покрывающий префикс (LPM), origin AS и видимость.",
    responses={304: {"description": "Не изменилось."}, **_ERRORS_ADDRESS},
    openapi_extra={**_EXTRA_AS, "x-netscope-cost": 1},
)
def get_prefix_card(
    request: Request,
    response: Response,
    network: Annotated[str, Path(description="Адрес сети.", examples=["8.8.8.0"])],
    length: Annotated[int, Path(ge=0, le=128, description="Длина префикса.", examples=[24])],
) -> Any:
    """Префикс двумя сегментами пути (S5-59): ``/v1/prefixes/8.8.8.0/24``,
    ``/v1/prefixes/2001:db8::/32``. LPM по ``prefix_origin``: совпадение или самый
    специфичный покрывающий префикс, его origin (MOAS — несколько) и видимость. Адрес вне
    RIB — ``200`` с ``matched_prefix: null``. Фаза 1a.
    """
    try:
        query = str(ipaddress.ip_network(f"{network}/{length}", strict=False))
    except ValueError as exc:
        raise _invalid("network", "Not an IP prefix") from exc
    return _address_card(request, response, query, is_ip=False)


@router.get(
    "/ips/{ip}",
    tags=["prefixes-ips"],
    operation_id="ips_get_card",
    summary="Карточка IP",
    response_model=Envelope[AddressCard],
    response_description="Покрывающий префикс, origin AS, видимость и место по geo-IP.",
    responses={304: {"description": "Не изменилось."}, **_ERRORS_ADDRESS},
    openapi_extra={**_EXTRA_AS, "x-netscope-cost": 1},
)
def get_ip_card(
    request: Request,
    response: Response,
    ip: Annotated[str, Path(description="IPv4 или IPv6 адрес.", examples=["8.8.8.8"])],
) -> Any:
    """IP: покрывающий префикс и origin по RIB-виду (IP→AS по ``prefix_origin``) и место по
    DB-IP Lite (город, не проверено). Hostname не принимается. Фаза 1a.
    """
    try:
        query = str(ipaddress.ip_address(ip))
    except ValueError as exc:
        raise _invalid("ip", "Not an IP address") from exc
    return _address_card(request, response, query, is_ip=True)


def _invalid(pointer: str, message: str) -> ApiError:
    return ApiError(
        422,
        TransportCode.VALIDATION_ERROR,
        "Invalid request",
        errors=[ProblemError(pointer=pointer, message=message, code="value_error")],
    )


def _address_card(request: Request, response: Response, query: str, *, is_ip: bool) -> Any:
    with _connect(request) as conn:
        match = lpm(conn, query)
        names = {m.asn: m for m in lookup_as(conn, [o.asn for o in match.origins])} if match else {}
        total = path_set_size(conn)
        release = current_release(conn)
        place = GeoReader(conn).locate(query) if is_ip else None
    if _cached(request, response, release, ADDRESS_CDN_MAX_AGE):
        return _not_modified(response)
    used: set[SourceId] = set(_ROUTING_SOURCES) if match else set()
    if names:
        used.add(SourceId.IPTOASN)
    geo = None
    if place is not None:
        _lat, _lon, city, country = place
        geo = GeoOut(
            country=country,
            city=city,
            geo_precision="city" if city else "country",
            source_id="dbip_lite",
            note="geo_ip_not_verified",
        )
        used.add(SourceId.DBIP_LITE)
    origins = match.origins if match else ()
    card = AddressCard(
        query=query,
        matched_prefix=match.prefix if match else None,
        match_type=None if match is None else ("exact" if match.prefix == query else "covering"),
        origin_asns=[
            OriginOut(
                asn=o.asn, name=names[o.asn].name if o.asn in names else None, peers_seen=o.n_peers
            )
            for o in origins
        ],
        visibility=Visibility(
            peers_seen=max((o.n_peers for o in origins), default=None),
            peers_total=total,
            reason_code=None if total is not None else ReasonCode.DATA_REBUILDING,
        ),
        rov=None,
        ip_asn_source="rib" if match else None,
        geo=geo,
        ixp=None,
    )
    return Envelope[AddressCard](
        data=card,
        meta=_meta(request, release, used),
        links=Links(self_=request.url.path),
    )
