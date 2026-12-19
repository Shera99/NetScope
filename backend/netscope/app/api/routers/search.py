"""``GET /v1/search`` — омнипоиск по AS, IP, префиксам, кабелям и городам (07 §11.1)."""

from typing import Annotated, Any, get_args

from fastapi import APIRouter, Query, Request, Response

from netscope.app.api.caching import content_etag, public_get
from netscope.app.api.deps import DbConn, Withheld
from netscope.app.api.envelope import Envelope, Links, build_meta
from netscope.app.api.errors import TransportCode, invalid, problem_examples
from netscope.app.api.policy import policy_token
from netscope.app.api.presenters.search import search_results
from netscope.app.api.schemas.search import SearchResults
from netscope.search.public import SearchType, search
from netscope.sources.public import SourceId, data_version

# Справочники поиска кроме выпуска RIB-вида: имена AS, города и кабели (ETag).
_REFERENCES = (SourceId.IPTOASN, SourceId.GEONAMES, SourceId.NETSCOPE_CABLES)

router = APIRouter(prefix="/v1", tags=["search"])

SEARCH_CDN_MAX_AGE = 60
ALL_TYPES: tuple[str, ...] = get_args(SearchType)


@router.get(
    "/search",
    operation_id="search_search",
    summary="Омнипоиск: AS, IP, префикс, кабель, город",
    response_model=Envelope[SearchResults],
    response_description="Объекты по запросу, не больше limit на тип.",
    responses={
        304: {"description": "Не изменилось (If-None-Match совпал с ETag)."},
        **problem_examples((422, TransportCode.VALIDATION_ERROR, "Invalid request")),
    },
    openapi_extra={
        "x-netscope-phase": "1a",
        "x-netscope-cost": 1,
        "x-netscope-cache": "public-get",
    },
)
async def get_search(
    request: Request,
    response: Response,
    conn: DbConn,
    withheld: Withheld,
    q: Annotated[
        str,
        Query(
            min_length=2,
            max_length=128,
            description=(
                "Запрос: номер AS (AS6939, 6939), IP, префикс, часть имени AS, название "
                "подводного кабеля или города."
            ),
            examples=["hurricane"],
        ),
    ],
    types: Annotated[
        str | None,
        Query(
            description=(
                "Типы через запятую: asn, ip, prefix, city, country, ixp, org, facility, cable. "
                "По умолчанию — все; данные сейчас есть для asn, ip, prefix, cable и city."
            ),
            examples=["asn,ip,prefix"],
        ),
    ] = None,
    limit: Annotated[
        int, Query(ge=1, le=10, description="Не больше результатов на тип.", examples=[5])
    ] = 5,
) -> Any:
    """Ищет AS по номеру и имени (реестр iptoasn), IP-адрес и префикс — с покрывающим
    префиксом RIB-вида и его origin, подводный кабель по названию (пробелы, дефисы и регистр
    не важны, опечатка допустима) и город. Hostname не резолвится. Фаза 1a.
    """
    if "\x00" in q:  # PostgreSQL не хранит NUL в тексте
        raise invalid("q", "NUL characters are not allowed")
    wanted = _parse_types(types)
    etag = content_etag(await data_version(conn, _REFERENCES), policy_token(withheld), request)
    if (hit := public_get(request, response, etag, SEARCH_CDN_MAX_AGE)) is not None:
        return hit
    result = await search(conn, q, wanted, limit)

    data, used = search_results(result, withheld)
    return Envelope[SearchResults](
        data=data,
        meta=build_meta(request, release=result.release_id, used=used, withheld=withheld),
        links=Links(self_=f"{request.url.path}?{request.url.query}"),
    )


def _parse_types(raw: str | None) -> frozenset[SearchType]:
    if not raw:
        return frozenset(ALL_TYPES)  # type: ignore[arg-type]
    values = {t.strip() for t in raw.split(",") if t.strip()}
    unknown = sorted(values - set(ALL_TYPES))
    if unknown:
        raise invalid("types", f"Unknown type: {', '.join(unknown)}")
    return frozenset(values)  # type: ignore[arg-type]
