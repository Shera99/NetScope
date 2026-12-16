"""``GET /v1/search`` — омнипоиск по AS, IP и префиксам (07 §11.1)."""

from typing import Annotated, Any, Literal, get_args

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel, Field

from netscope.app.api.caching import public_get, strong_etag
from netscope.app.api.deps import DbConn
from netscope.app.api.envelope import POLICY_EPOCH, Envelope, Links, build_meta
from netscope.app.api.problems import ApiError, ProblemError, TransportCode, problem_examples
from netscope.search.public import SearchType, search
from netscope.sources.public import SourceId

router = APIRouter(prefix="/v1", tags=["search"])

SEARCH_CDN_MAX_AGE = 60
ALL_TYPES: tuple[str, ...] = get_args(SearchType)


class SearchResultOut(BaseModel):
    """Найденный объект."""

    type: Literal["asn", "ip", "prefix", "city", "country", "ixp", "org", "facility", "cable"] = (
        Field(description="Тип объекта.", examples=["asn"])
    )
    id: str = Field(description="Идентификатор объекта своего типа.", examples=["6939"])
    label: str = Field(description="Основная подпись.", examples=["AS6939"])
    sublabel: str | None = Field(
        description="Уточнение: имя AS и страна регистрации, origin префикса.",
        examples=["HURRICANE - Hurricane Electric LLC · US"],
    )
    score: float = Field(description="Близость к запросу, 0–1.", examples=[0.98])
    links: dict[str, str] = Field(
        description="Ссылки на карточку объекта — появятся вместе с карточками (07 §11.3–11.4).",
        examples=[{}],
    )


class SearchResults(BaseModel):
    """Результаты поиска по типам, в порядке близости."""

    results: list[SearchResultOut] = Field(description="Найденные объекты.")


@router.get(
    "/search",
    operation_id="search_search",
    summary="Омнипоиск: AS, IP, префикс",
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
    q: Annotated[
        str,
        Query(
            min_length=2,
            max_length=128,
            description="Запрос: номер AS (AS6939, 6939), IP, префикс или часть имени AS.",
            examples=["hurricane"],
        ),
    ],
    types: Annotated[
        str | None,
        Query(
            description=(
                "Типы через запятую: asn, ip, prefix, city, country, ixp, org, facility, cable. "
                "По умолчанию — все; данные сейчас есть для asn, ip и prefix."
            ),
            examples=["asn,ip,prefix"],
        ),
    ] = None,
    limit: Annotated[
        int, Query(ge=1, le=10, description="Не больше результатов на тип.", examples=[5])
    ] = 5,
) -> Any:
    """Ищет AS по номеру и имени (реестр iptoasn), IP-адрес и префикс — с покрывающим
    префиксом RIB-вида и его origin. Hostname не резолвится. Фаза 1a.
    """
    wanted = _parse_types(types)
    result = await search(conn, q, wanted, limit)
    etag = strong_etag(result.release_id, POLICY_EPOCH, request)
    if (hit := public_get(request, response, etag, SEARCH_CDN_MAX_AGE)) is not None:
        return hit

    used: set[SourceId] = set()
    if any(h.type == "asn" for h in result.hits):
        used.add(SourceId.IPTOASN)
    if any(h.type in ("ip", "prefix") for h in result.hits):
        used.update({SourceId.RIPE_RIS, SourceId.ROUTEVIEWS})
    meta = build_meta(request, release=result.release_id, used=used)
    data = SearchResults(
        results=[
            SearchResultOut(
                type=h.type, id=h.id, label=h.label, sublabel=h.sublabel, score=h.score, links={}
            )
            for h in result.hits
        ]
    )
    return Envelope[SearchResults](
        data=data, meta=meta, links=Links(self_=f"{request.url.path}?{request.url.query}")
    )


def _parse_types(raw: str | None) -> frozenset[SearchType]:
    if not raw:
        return frozenset(ALL_TYPES)  # type: ignore[arg-type]
    values = {t.strip() for t in raw.split(",") if t.strip()}
    unknown = sorted(values - set(ALL_TYPES))
    if unknown:
        raise ApiError(
            422,
            TransportCode.VALIDATION_ERROR,
            "Invalid request",
            errors=[
                ProblemError(
                    pointer="types",
                    message=f"Unknown type: {', '.join(unknown)}",
                    code="value_error",
                )
            ],
        )
    return frozenset(values)  # type: ignore[arg-type]
