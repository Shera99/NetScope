"""Карточки AS, префикса и IP (07 §11.3–11.4).

Источники: реестр AS (iptoasn), топологический набор (``as_adjacency``, ``as_position``),
интервалы ``prefix_origin`` и DB-IP для места IP. Все они постоянные, поэтому карточки
работают и при пересборке RIB-вида; только знаменатель видимости (``peers_total``) берётся
из текущей версии и при её отсутствии равен null с ``DATA_REBUILDING``.

Роутеры тонкие: сценарий — функция ``routing.public`` (``as_profile``, ``as_neighbors``,
``lpm``), отображение в схемы — ``presenters.cards``, здесь — разбор запроса и кеш.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Path, Query, Request, Response

from netscope.app.api.caching import content_etag, public_get
from netscope.app.api.deps import DbConn, Withheld
from netscope.app.api.envelope import Envelope, Links, PageInfo, build_meta
from netscope.app.api.errors import ApiError, TransportCode, invalid, problem_examples
from netscope.app.api.paging import cursor_offset, page_links
from netscope.app.api.policy import policy_token, sources_of
from netscope.app.api.policy_hits import ROUTING_SOURCES
from netscope.app.api.presenters import cards as present
from netscope.app.api.schemas.cards import AddressCard, AsCard, NeighborOut, OriginPrefixOut
from netscope.common.db import AsyncConn
from netscope.common.net import parse_ip, parse_network
from netscope.routes.public import address_info
from netscope.routing.public import (
    as_neighbors,
    as_prefixes,
    as_profile,
    current_release,
)
from netscope.sources.public import SourceId, data_version

# Справочники карточек AS кроме выпуска RIB-вида: имена и страны AS (ETag).
_AS_REFERENCES = (SourceId.IPTOASN,)

router = APIRouter(prefix="/v1")

AS_CDN_MAX_AGE = 300
ADDRESS_CDN_MAX_AGE = 60
MAX_ASN = 4_294_967_295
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
async def get_as_card(
    request: Request, response: Response, conn: DbConn, withheld: Withheld, asn: AsnPath
) -> Any:
    """Карточка AS: имя и страна регистрации (iptoasn), роль в путях топологического
    набора (транзит, stub, transit degree), видимость её префиксов, число соседей и
    префиксов. Отношения AS и cone — Phase 2 (``rel_type`` всегда null). ``404`` — AS нет ни в
    реестре, ни в наблюдениях. Фаза 1a.
    """
    # 304 — до расчёта: отпечаток выпуска и реестра AS (iptoasn подменяется на месте).
    etag = content_etag(await data_version(conn, _AS_REFERENCES), policy_token(withheld), request)
    if (hit := public_get(request, response, etag, AS_CDN_MAX_AGE)) is not None:
        return hit
    profile = await as_profile(conn, asn)
    if profile is None:
        raise ApiError(404, TransportCode.NOT_FOUND, "AS not observed", f"AS{asn} is not observed.")
    release = await current_release(conn)
    card = present.as_card(profile, withheld)
    return Envelope[AsCard](
        data=card,
        meta=build_meta(
            request,
            release=release,
            used=sources_of(card.source_set),
            withheld=withheld,
        ),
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
    withheld: Withheld,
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
    etag = content_etag(await data_version(conn, _AS_REFERENCES), policy_token(withheld), request)
    if (hit := public_get(request, response, etag, AS_CDN_MAX_AGE)) is not None:
        return hit
    rows = await as_neighbors(conn, asn, limit + 1, offset)
    has_more, rows = len(rows) > limit, rows[:limit]
    release = await current_release(conn)
    data = [present.neighbor_out(n, withheld) for n in present.routing_rows(rows, withheld)]
    return Envelope[list[NeighborOut]](
        data=data,
        meta=build_meta(
            request,
            release=release,
            used=ROUTING_SOURCES | sources_of(*(n.source_set for n in data)),
            page=PageInfo(limit=limit, has_more=has_more),
            withheld=withheld,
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
    withheld: Withheld,
    asn: AsnPath,
    limit: LimitQuery = 50,
    cursor: CursorQuery = None,
) -> Any:
    """Префиксы, у которых AS — текущий origin (``prefix_origin``), с числом сессий и
    коллекторов, которые их видят. Сначала IPv4, затем IPv6. Пагинация курсорная
    (07 §3.3): ``data`` — массив, ``links.next`` — следующая страница. Фаза 1a.
    """
    offset = cursor_offset(cursor)
    etag = content_etag(await data_version(conn, _AS_REFERENCES), policy_token(withheld), request)
    if (hit := public_get(request, response, etag, AS_CDN_MAX_AGE)) is not None:
        return hit
    rows = await as_prefixes(conn, asn, limit + 1, offset)
    has_more, rows = len(rows) > limit, rows[:limit]
    release = await current_release(conn)
    return Envelope[list[OriginPrefixOut]](
        data=[present.prefix_out(r) for r in present.routing_rows(rows, withheld)],
        meta=build_meta(
            request,
            release=release,
            used=ROUTING_SOURCES,
            page=PageInfo(limit=limit, has_more=has_more),
            withheld=withheld,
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
    withheld: Withheld,
    network: Annotated[str, Path(description="Адрес сети.", examples=["8.8.8.0"])],
    length: Annotated[int, Path(ge=0, le=128, description="Длина префикса.", examples=[24])],
) -> Any:
    """Префикс двумя сегментами пути (S5-59): ``/v1/prefixes/8.8.8.0/24``,
    ``/v1/prefixes/2001:db8::/32``. LPM по ``prefix_origin``: совпадение или самый
    специфичный покрывающий префикс, его origin (MOAS — несколько) и видимость. Адрес вне
    RIB — ``200`` с ``matched_prefix: null``. Фаза 1a.
    """
    try:
        query = str(parse_network(f"{network}/{length}"))
    except ValueError as exc:
        raise invalid("network", "Not an IP prefix") from exc
    return await _address_card(request, response, conn, withheld, query, is_ip=False)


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
    withheld: Withheld,
    ip: Annotated[str, Path(description="IPv4 или IPv6 адрес.", examples=["8.8.8.8"])],
) -> Any:
    """IP: покрывающий префикс и origin по RIB-виду (IP→AS по ``prefix_origin``) и место по
    DB-IP Lite (город, не проверено). Hostname не принимается. Фаза 1a.
    """
    try:
        query = str(parse_ip(ip))
    except ValueError as exc:
        raise invalid("ip", "Not an IP address") from exc
    return await _address_card(request, response, conn, withheld, query, is_ip=True)


async def _address_card(
    request: Request,
    response: Response,
    conn: AsyncConn,
    withheld: frozenset[SourceId],
    query: str,
    *,
    is_ip: bool,
) -> Any:
    """Карточка префикса или IP: сценарий ``routes.address_info``, presenter и кеш.

    ETag — по отпечатку данных карточки: выпуск, версии iptoasn, DB-IP и IX-F (их подменяют
    на месте без нового выпуска) и IXP адреса.
    """
    info = await address_info(conn, query, is_ip=is_ip)
    etag = content_etag(info.version, policy_token(withheld), request)
    if (hit := public_get(request, response, etag, ADDRESS_CDN_MAX_AGE)) is not None:
        return hit
    card, used = present.address_card(
        query, info.match, info.peers_total, info.place, info.ixp, withheld
    )
    return Envelope[AddressCard](
        data=card,
        meta=build_meta(request, release=info.release_id, used=used, withheld=withheld),
        links=Links(self_=request.url.path),
    )
