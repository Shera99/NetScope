"""Сравнение маршрутов: ``GET /v1/routes/compare?ids=`` и ``POST /v1/routes/compare`` (07 §11.9).

Роутер тонкий: разбор запроса → сценарий ``routes.compare`` (пересчёт id, выбор вариантов,
сравнение на одной версии RIB-вида) → presenter → кеш-заголовки. Ошибки сценария (``m.``-id,
неизвестный id, нет маршрута, повтор) переводит ``errors``. Подключается раньше
``/v1/routes/{route_id}``: иначе путь ``compare`` совпал бы с ``route_id``.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response

from netscope.app.api.caching import content_etag, public_get
from netscope.app.api.deps import DbConn, Withheld, require_app_origin
from netscope.app.api.envelope import Envelope, Links, build_meta
from netscope.app.api.errors import (
    ApiError,
    ReasonCode,
    TransportCode,
    invalid,
    problem_examples,
)
from netscope.app.api.limits import route_slots
from netscope.app.api.policy import policy_token
from netscope.app.api.presenters.compare import compare_data
from netscope.app.api.presenters.routes import ROUTE_REFERENCES
from netscope.app.api.schemas.compare import CompareData, CompareRequest, RouteIdIn
from netscope.routes.public import (
    MAX_ROUTES,
    MIN_ROUTES,
    CompareOutcome,
    RouteById,
    RouteBySpec,
    RouteRef,
    compare,
)
from netscope.sources.public import SourceId, data_version

router = APIRouter(prefix="/v1", tags=["routes"])

COMPARE_CDN_MAX_AGE = 60
# Потолок длины URL (07 §8.5) [E]: дальше клиент использует POST по спецификациям.
MAX_URL_LENGTH = 2048
_EXTRA = {"x-netscope-phase": "1a", "x-netscope-cost": "3 + 2n"}
_ERRORS = (
    (401, TransportCode.AUTH_REQUIRED, "Authentication required"),
    (404, TransportCode.NOT_FOUND, "Route not found"),
    (422, TransportCode.VALIDATION_ERROR, "Invalid request"),
    (422, ReasonCode.ENDPOINT_AMBIGUOUS, "Endpoint is ambiguous"),
    (503, ReasonCode.DATA_REBUILDING, "Routing data is being rebuilt"),
    (503, TransportCode.SERVICE_UNAVAILABLE, "Service is busy"),
)


@router.get(
    "/routes/compare",
    operation_id="routes_compare_by_ids",
    summary="Сравнение маршрутов по route_id",
    response_model=Envelope[CompareData],
    response_description="Метрики, общие AS, попарные выравнивания и окно observed_at.",
    responses={
        304: {"description": "Не изменилось (If-None-Match совпал с ETag)."},
        **problem_examples(*_ERRORS, (414, TransportCode.URI_TOO_LONG, "URI too long")),
    },
    openapi_extra={**_EXTRA, "x-netscope-cache": "public-get"},
)
async def get_compare(
    request: Request,
    response: Response,
    conn: DbConn,
    withheld: Withheld,
    ids: Annotated[
        str,
        Query(
            min_length=3,
            description="2–8 идентификаторов маршрутов из RouteSet через запятую.",
            examples=["r1.eyJhIjoiQVMxMDAifQ.13,r1.eyJhIjoiQVMyMDAifQ.13"],
        ),
    ],
) -> Any:
    """Сравнивает 2–8 маршрутов по ``route_id`` на уровне AS (фаза 1a): число AS, нижняя
    граница RTT по расстоянию, общие AS, Jaccard и LCS-выравнивание каждой пары, окно
    ``observed_at`` и ``TIME_WINDOW_MISMATCH``. Идентификаторы пересчитываются на текущем
    выпуске (``superseded_route_id`` у маршрута). URL длиннее 2 КБ — ``414``, клиент
    переходит на ``POST`` по спецификациям; ``m.``-идентификаторы — ``401`` (фаза 1b).
    """
    if len(request.url.path) + 1 + len(request.url.query) > MAX_URL_LENGTH:
        raise ApiError(
            414,
            TransportCode.URI_TOO_LONG,
            "URI too long",
            "Use POST /v1/routes/compare with route specifications.",
        )
    raw = [x.strip() for x in ids.split(",") if x.strip()]
    _check_count(len(raw), "ids")
    etag = content_etag(await data_version(conn, ROUTE_REFERENCES), policy_token(withheld), request)
    if (hit := public_get(request, response, etag, COMPARE_CDN_MAX_AGE)) is not None:
        return hit
    async with route_slots(request, len(raw)):
        refs = [RouteById(r, f"ids[{i}]") for i, r in enumerate(raw)]
        outcome = await compare(conn, refs, withheld)
    return _envelope(request, outcome, f"{request.url.path}?{request.url.query}", withheld)


@router.post(
    "/routes/compare",
    operation_id="routes_compare_by_specs",
    summary="Сравнение маршрутов по спецификациям",
    response_model=Envelope[CompareData],
    response_description="То же, что GET; ответ не кешируется.",
    responses=problem_examples(*_ERRORS, (403, TransportCode.CSRF_FAILED, "Forbidden origin")),
    openapi_extra={**_EXTRA, "x-netscope-cache": "no-store"},
    dependencies=[Depends(require_app_origin)],
)
async def post_compare(
    request: Request,
    response: Response,
    conn: DbConn,
    withheld: Withheld,
    body: CompareRequest,
) -> Any:
    """Сравнивает 2–8 маршрутов, заданных спецификацией ``{a, b}`` (берётся первый по rank
    путь, как в ``GET /v1/routes``) или идентификатором ``{route_id}``. Для длинных списков,
    которые не помещаются в URL ``GET``. Анонимный ``POST``: ``Origin`` — только origin
    приложения, ``Sec-Fetch-Site: cross-site`` отклоняется (07 §5.3). Ответ ``no-store``.
    """
    refs: list[RouteRef] = [
        RouteById(item.route_id, f"routes[{i}].route_id")
        if isinstance(item, RouteIdIn)
        else RouteBySpec(item.a, item.b, f"routes[{i}]")
        for i, item in enumerate(body.routes)
    ]
    async with route_slots(request, len(refs)):
        outcome = await compare(conn, refs, withheld)
    response.headers["Cache-Control"] = "no-store"
    return _envelope(request, outcome, request.url.path, withheld)


def _check_count(count: int, pointer: str) -> None:
    if not MIN_ROUTES <= count <= MAX_ROUTES:
        raise invalid(pointer, f"Compare needs {MIN_ROUTES} to {MAX_ROUTES} routes, got {count}")


def _envelope(
    request: Request, outcome: CompareOutcome, self_link: str, withheld: frozenset[SourceId]
) -> Envelope[CompareData]:
    return Envelope[CompareData](
        data=compare_data(outcome, withheld),
        meta=build_meta(
            request,
            release=outcome.release_id,
            used=outcome.sources,
            data_as_of=outcome.data_as_of,
            withheld=withheld,
        ),
        links=Links(self_=self_link),
    )
