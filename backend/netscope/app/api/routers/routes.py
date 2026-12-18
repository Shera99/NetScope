"""``GET /v1/routes`` и ``GET /v1/routes/{route_id}`` — маршрут A→B (07 §11.7–11.8).

Фаза 1a: только ``logical_observed``. Роутер тонкий: разбор запроса → сценарий модуля
``routes`` (``route_set``, ``route_by_id``) → presenter → кеш-заголовки. Ошибки сценариев
(пересборка данных, неразрешимая точка, неизвестный ``route_id``) переводит ``errors``.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Path, Query, Request, Response

from netscope.app.api.caching import content_etag, public_get
from netscope.app.api.deps import DbConn, Withheld
from netscope.app.api.envelope import Envelope, Links
from netscope.app.api.errors import (
    ApiError,
    ProblemError,
    ReasonCode,
    TransportCode,
    problem_examples,
)
from netscope.app.api.limits import route_slots
from netscope.app.api.policy import policy_token
from netscope.app.api.presenters import routes as present
from netscope.app.api.schemas.routes import LogicalObserved, RouteSet
from netscope.routes.public import route_by_id, route_set
from netscope.sources.public import data_version

router = APIRouter(prefix="/v1", tags=["routes"])

ROUTES_CDN_MAX_AGE = 60
_EXTRA = {"x-netscope-phase": "1a", "x-netscope-cost": 5, "x-netscope-cache": "public-get"}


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
            (503, TransportCode.SERVICE_UNAVAILABLE, "Service is busy"),
        ),
    },
    openapi_extra=_EXTRA,
)
async def get_route_set(
    request: Request,
    response: Response,
    conn: DbConn,
    withheld: Withheld,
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
    # 304 — до расчёта пути: отпечаток выпуска и справочников (имена AS, места концов).
    version = await data_version(conn, present.ROUTE_REFERENCES)
    etag = content_etag(version, policy_token(withheld), request)
    if (hit := public_get(request, response, etag, ROUTES_CDN_MAX_AGE)) is not None:
        return hit
    async with route_slots(request):
        result = await route_set(conn, a, b, withheld)
    data, used = present.route_set(result, a, b, withheld)
    return Envelope[RouteSet](
        data=data,
        meta=present.route_meta(request, result, used),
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
            (503, TransportCode.SERVICE_UNAVAILABLE, "Service is busy"),
        ),
    },
    openapi_extra=_EXTRA,
)
async def get_route(
    request: Request,
    response: Response,
    conn: DbConn,
    withheld: Withheld,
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
    version = await data_version(conn, present.ROUTE_REFERENCES)
    etag = content_etag(version, policy_token(withheld), request)
    if (hit := public_get(request, response, etag, ROUTES_CDN_MAX_AGE)) is not None:
        return hit
    async with route_slots(request):
        found = await route_by_id(conn, route_id, withheld)
    route, used = present.single_route(found.result, found.variant, found.a, found.b, withheld)
    meta = present.route_meta(
        request, found.result, used, superseded_route_id=found.superseded_route_id
    )
    return Envelope[LogicalObserved](data=route, meta=meta, links=Links(self_=request.url.path))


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
