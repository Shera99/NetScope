"""Карточки AS, префикса и IP (07 §11.3–11.4).

Источники: реестр AS (iptoasn), топологический набор (``as_adjacency``, ``as_position``),
интервалы ``prefix_origin`` и DB-IP для места IP. Все они постоянные, поэтому карточки
работают и при пересборке RIB-вида; только знаменатель видимости (``peers_total``) берётся
из текущей версии и при её отсутствии равен null с ``DATA_REBUILDING``.

Роутеры тонкие: сценарий — функция ``routing.public`` (``as_profile``, ``as_neighbors``,
``lpm``), здесь только разбор запроса, кеш-заголовки и отображение в схемы ответа.
"""

import ipaddress
from typing import Annotated, Any

from fastapi import APIRouter, Path, Query, Request, Response

from netscope.app.api.caching import public_get, strong_etag
from netscope.app.api.deps import DbConn
from netscope.app.api.envelope import POLICY_EPOCH, Envelope, Links, PageInfo, build_meta
from netscope.app.api.paging import cursor_offset, page_links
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
    ObservedRole,
    OriginOut,
    OriginPrefixOut,
    Visibility,
)
from netscope.common.db import AsyncConn
from netscope.geo.public import GeoReader
from netscope.routing.public import (
    as_neighbors,
    as_prefixes,
    as_profile,
    current_release,
    lpm,
    path_set_size,
)
from netscope.sources.public import SourceId

router = APIRouter(prefix="/v1")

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
    str | None, Query(description="Курсор из links.next предыдущей страницы.", examples=[None])
]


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
async def get_as_card(request: Request, response: Response, conn: DbConn, asn: AsnPath) -> Any:
    """Карточка AS: имя и страна регистрации (iptoasn), роль в путях топологического
    набора (транзит, stub, transit degree), видимость её префиксов, число соседей и
    префиксов. Отношения AS и cone — Phase 2 (``rel_type`` всегда null). ``404`` — AS нет ни в
    реестре, ни в наблюдениях. Фаза 1a.
    """
    profile = await as_profile(conn, asn)
    if profile is None:
        raise ApiError(404, TransportCode.NOT_FOUND, "AS not observed", f"AS{asn} is not observed.")
    release = await current_release(conn)
    etag = strong_etag(release, POLICY_EPOCH, request)
    if (hit := public_get(request, response, etag, AS_CDN_MAX_AGE)) is not None:
        return hit
    info, position, total = profile.registry, profile.position, profile.peers_total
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
            peers_seen=profile.max_peers_seen,
            peers_total=total,
            reason_code=None if total is not None else ReasonCode.DATA_REBUILDING,
        ),
        counts=AsCounts(
            neighbors=profile.neighbors,
            prefixes_v4=profile.prefixes_v4,
            prefixes_v6=profile.prefixes_v6,
        ),
        rel_type=None,
    )
    return Envelope[AsCard](
        data=card,
        meta=build_meta(request, release=release, used=(SourceId.IPTOASN, *_ROUTING_SOURCES)),
        links=Links(self_=request.url.path),
    )


@router.get(
    "/asns/{asn}/neighbors",
    tags=["asn"],
    operation_id="asn_list_neighbors",
    summary="Соседи AS",
    response_model=Envelope[list[NeighborOut]],
    response_description="Соседи с position_stats, по числу сессий убыв.",
    responses={304: {"description": "Не изменилось."}, **_ERRORS_ADDRESS},
    openapi_extra=_EXTRA_AS,
)
async def get_as_neighbors(
    request: Request,
    response: Response,
    conn: DbConn,
    asn: AsnPath,
    limit: LimitQuery = 50,
    cursor: CursorQuery = None,
) -> Any:
    """Соседи AS по топологическому набору: ``position_stats`` ребра и признак кандидата в
    upstream (сосед хоть раз стоял ближе к точке наблюдения). Типов отношений нет (C-03).
    Пагинация курсорная (07 §3.3): ``data`` — массив, ``links.next`` — следующая страница.
    Фаза 1a.
    """
    offset = cursor_offset(cursor)
    rows = await as_neighbors(conn, asn, limit + 1, offset)
    has_more, rows = len(rows) > limit, rows[:limit]
    release = await current_release(conn)
    etag = strong_etag(release, POLICY_EPOCH, request)
    if (hit := public_get(request, response, etag, AS_CDN_MAX_AGE)) is not None:
        return hit
    items = [
        NeighborOut(
            asn=r.asn,
            name=r.name,
            registration_cc=r.registration_cc,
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
    return Envelope[list[NeighborOut]](
        data=items,
        meta=build_meta(
            request,
            release=release,
            used=(SourceId.IPTOASN, *_ROUTING_SOURCES),
            page=PageInfo(limit=limit, has_more=has_more),
        ),
        links=page_links(request, offset, limit, has_more),
    )


@router.get(
    "/asns/{asn}/prefixes",
    tags=["asn"],
    operation_id="asn_list_prefixes",
    summary="Префиксы AS",
    response_model=Envelope[list[OriginPrefixOut]],
    response_description="Префиксы, которые AS сейчас анонсирует.",
    responses={304: {"description": "Не изменилось."}, **_ERRORS_ADDRESS},
    openapi_extra=_EXTRA_AS,
)
async def get_as_prefixes(
    request: Request,
    response: Response,
    conn: DbConn,
    asn: AsnPath,
    limit: LimitQuery = 50,
    cursor: CursorQuery = None,
) -> Any:
    """Префиксы, у которых AS — текущий origin (``prefix_origin``), с числом сессий и
    коллекторов, которые их видят. Сначала IPv4, затем IPv6. Пагинация курсорная
    (07 §3.3): ``data`` — массив, ``links.next`` — следующая страница. Фаза 1a.
    """
    offset = cursor_offset(cursor)
    rows = await as_prefixes(conn, asn, limit + 1, offset)
    has_more, rows = len(rows) > limit, rows[:limit]
    release = await current_release(conn)
    etag = strong_etag(release, POLICY_EPOCH, request)
    if (hit := public_get(request, response, etag, AS_CDN_MAX_AGE)) is not None:
        return hit
    return Envelope[list[OriginPrefixOut]](
        data=[OriginPrefixOut(prefix=p, peers_seen=n, collectors_seen=c) for p, n, c in rows],
        meta=build_meta(
            request,
            release=release,
            used=_ROUTING_SOURCES,
            page=PageInfo(limit=limit, has_more=has_more),
        ),
        links=page_links(request, offset, limit, has_more),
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
async def get_prefix_card(
    request: Request,
    response: Response,
    conn: DbConn,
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
    return await _address_card(request, response, conn, query, is_ip=False)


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
async def get_ip_card(
    request: Request,
    response: Response,
    conn: DbConn,
    ip: Annotated[str, Path(description="IPv4 или IPv6 адрес.", examples=["8.8.8.8"])],
) -> Any:
    """IP: покрывающий префикс и origin по RIB-виду (IP→AS по ``prefix_origin``) и место по
    DB-IP Lite (город, не проверено). Hostname не принимается. Фаза 1a.
    """
    try:
        query = str(ipaddress.ip_address(ip))
    except ValueError as exc:
        raise _invalid("ip", "Not an IP address") from exc
    return await _address_card(request, response, conn, query, is_ip=True)


def _invalid(pointer: str, message: str) -> ApiError:
    return ApiError(
        422,
        TransportCode.VALIDATION_ERROR,
        "Invalid request",
        errors=[ProblemError(pointer=pointer, message=message, code="value_error")],
    )


async def _address_card(
    request: Request, response: Response, conn: AsyncConn, query: str, *, is_ip: bool
) -> Any:
    """Карточка префикса или IP: LPM и origin (``routing``) и место по geo-IP (``geo``)."""
    match = await lpm(conn, query)
    total = await path_set_size(conn)
    release = await current_release(conn)
    etag = strong_etag(release, POLICY_EPOCH, request)
    if (hit := public_get(request, response, etag, ADDRESS_CDN_MAX_AGE)) is not None:
        return hit
    place = await GeoReader(conn).locate(query) if is_ip else None
    origins = match.origins if match else ()
    used: set[SourceId] = set(_ROUTING_SOURCES) if match else set()
    if any(o.name for o in origins):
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
    card = AddressCard(
        query=query,
        matched_prefix=match.prefix if match else None,
        match_type=None if match is None else ("exact" if match.prefix == query else "covering"),
        origin_asns=[OriginOut(asn=o.asn, name=o.name, peers_seen=o.n_peers) for o in origins],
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
        meta=build_meta(request, release=release, used=used),
        links=Links(self_=request.url.path),
    )
