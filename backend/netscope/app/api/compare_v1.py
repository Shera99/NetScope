"""Сравнение маршрутов: ``GET /v1/routes/compare?ids=`` и ``POST /v1/routes/compare`` (07 §11.9).

Идентификаторы ``r1.…`` декодируются и пересчитываются (07 §11.8), спецификации строятся
как в ``GET /v1/routes``; все маршруты считаются на одной закреплённой версии RIB-вида.
Сравнение на уровне AS — чистая функция ``routes.compare_routes``; здесь только разбор
запроса, сборка входа и отображение в схемы ответа. Роутер подключается раньше
``/v1/routes/{route_id}``: иначе путь ``compare`` совпал бы с ``route_id``.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request, Response

from netscope.app.api.caching import public_get, strong_etag
from netscope.app.api.deps import DbConn
from netscope.app.api.envelope import POLICY_EPOCH, Envelope, Links, build_meta
from netscope.app.api.problems import (
    ApiError,
    ProblemError,
    ReasonCode,
    TransportCode,
    problem_examples,
)
from netscope.app.api.routes_v1 import (
    compute_routes,
    element_key,
    make_route_id,
    parse_route_id,
    route_not_found,
    variant_observed_at,
)
from netscope.app.api.schemas_compare import (
    AlignmentOut,
    CompareData,
    CompareMetricsOut,
    CompareRequest,
    CompareRouteOut,
    CompareWarningOut,
    ObservedWindowOut,
    PairOut,
    ProjectionOut,
    RouteIdIn,
    RttOut,
    SharedOut,
    SharedPartialOut,
    SimilarityOut,
)
from netscope.common.db import AsyncConn
from netscope.routes.public import (
    MAX_ROUTES,
    MIN_ROUTES,
    CompareInput,
    CompareResult,
    PairComparison,
    PathVariant,
    RouteResult,
    compare_routes,
)
from netscope.sources.public import SourceId, get_collector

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
)


@dataclass(frozen=True, slots=True)
class _Wanted:
    """Маршрут из запроса: пара A→B и, для идентификатора, ключ элемента."""

    a: str
    b: str
    pointer: str  # где он в запросе — для ошибок
    element: str | None = None
    requested_id: str | None = None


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
    wanted = [_from_route_id(r, f"ids[{i}]") for i, r in enumerate(raw)]
    data, used, release, as_of = await _compare(conn, wanted, "ids")
    etag = strong_etag(release, POLICY_EPOCH, request)
    if (hit := public_get(request, response, etag, COMPARE_CDN_MAX_AGE)) is not None:
        return hit
    return Envelope[CompareData](
        data=data,
        meta=build_meta(request, release=release, used=used, data_as_of=as_of),
        links=Links(self_=f"{request.url.path}?{request.url.query}"),
    )


@router.post(
    "/routes/compare",
    operation_id="routes_compare_by_specs",
    summary="Сравнение маршрутов по спецификациям",
    response_model=Envelope[CompareData],
    response_description="То же, что GET; ответ не кешируется.",
    responses=problem_examples(*_ERRORS, (403, TransportCode.CSRF_FAILED, "Forbidden origin")),
    openapi_extra={**_EXTRA, "x-netscope-cache": "no-store"},
)
async def post_compare(
    request: Request, response: Response, conn: DbConn, body: CompareRequest
) -> Any:
    """Сравнивает 2–8 маршрутов, заданных спецификацией ``{a, b}`` (берётся первый по rank
    путь, как в ``GET /v1/routes``) или идентификатором ``{route_id}``. Для длинных списков,
    которые не помещаются в URL ``GET``. Анонимный ``POST``: ``Origin`` — только origin
    приложения, ``Sec-Fetch-Site: cross-site`` отклоняется (07 §5.3). Ответ ``no-store``.
    """
    _check_origin(request)
    wanted = [
        _from_route_id(item.route_id, f"routes[{i}].route_id")
        if isinstance(item, RouteIdIn)
        else _Wanted(a=item.a, b=item.b, pointer=f"routes[{i}]")
        for i, item in enumerate(body.routes)
    ]
    data, used, release, as_of = await _compare(conn, wanted, "routes")
    response.headers["Cache-Control"] = "no-store"
    return Envelope[CompareData](
        data=data,
        meta=build_meta(request, release=release, used=used, data_as_of=as_of),
        links=Links(self_=request.url.path),
    )


def _check_count(count: int, pointer: str) -> None:
    if not MIN_ROUTES <= count <= MAX_ROUTES:
        raise _invalid(pointer, f"Compare needs {MIN_ROUTES} to {MAX_ROUTES} routes, got {count}")


def _check_origin(request: Request) -> None:
    """Анонимный POST (07 §5.3): чужой Origin или кросс-сайтовый запрос — 403 CSRF_FAILED.

    Без заголовка Origin запрос пришёл не из браузера: подделать его чужой страницей нельзя.
    """
    origin = request.headers.get("origin")
    allowed = request.app.state.settings.app_origin_set
    cross_site = request.headers.get("sec-fetch-site") == "cross-site"
    if cross_site or (origin is not None and origin.rstrip("/") not in allowed):
        raise ApiError(
            403,
            TransportCode.CSRF_FAILED,
            "Forbidden origin",
            "Cross-site requests to this endpoint are not allowed.",
        )


def _from_route_id(raw: str, pointer: str) -> _Wanted:
    """Маршрут по идентификатору: ``m.`` — фаза 1b, без сессии ``401``; ``r1.`` — декодируется."""
    if raw.startswith("m."):
        raise ApiError(
            401,
            TransportCode.AUTH_REQUIRED,
            "Authentication required",
            "Measured routes are available to signed-in users.",
        )
    spec, _release = parse_route_id(raw)
    return _Wanted(a=spec["a"], b=spec["b"], pointer=pointer, element=spec["e"], requested_id=raw)


async def _compare(
    conn: AsyncConn, wanted: list[_Wanted], pointer: str
) -> tuple[CompareData, set[SourceId], int | None, dict[str, datetime]]:
    """Пересчёт маршрутов на одной версии и сравнение; источники и момент данных для meta."""
    pairs = list(dict.fromkeys((w.a, w.b) for w in wanted))
    results = dict(zip(pairs, await compute_routes(conn, pairs), strict=True))
    inputs: list[CompareInput] = []
    superseded: dict[str, str] = {}
    used: set[SourceId] = set()
    as_of: dict[str, datetime] = {}
    release: int | None = None
    for w in wanted:
        result = results[(w.a, w.b)]
        variant, level_element = _pick(result, w)
        route_id = make_route_id(w.a, w.b, level_element, result.release_id)
        if w.requested_id is not None and w.requested_id != route_id:
            superseded[route_id] = w.requested_id
        release = result.release_id
        inputs.append(
            CompareInput(
                route_id=route_id,
                kind="logical_observed",
                as_chain=variant.as_chain,
                observed_at=variant_observed_at(result, variant),
                source_position=result.source_position,
                destination_position=result.destination_position,
            )
        )
        for collector, _peer in variant.peers:
            source = get_collector(collector).source
            used.add(source)
            moment = result.dump_times.get(collector)
            if moment is not None:
                as_of[source.value] = min(as_of.get(source.value, moment), moment)
        if result.source_position and result.destination_position:
            used.add(SourceId.DBIP_LITE)
    try:
        compared = compare_routes(inputs)
    except ValueError as exc:
        raise _invalid(pointer, "The same route is listed twice") from exc
    return _data(compared, superseded), used, release, as_of


def _pick(result: RouteResult, w: _Wanted) -> tuple[PathVariant, str]:
    """Путь маршрута: по ключу элемента из идентификатора или первый по rank для спецификации."""
    if result.status != "ready" or not result.variants or result.representativeness is None:
        if w.requested_id is not None:
            raise route_not_found()
        reason = result.reason_code or "NO_ROUTE"
        raise _invalid(w.pointer, f"No route between A and B: {reason}", code=reason)
    level = result.representativeness.level
    if w.element is None:
        variant = result.variants[0]
        return variant, element_key(level, variant)
    for variant in result.variants:
        if element_key(level, variant) == w.element:
            return variant, w.element
    raise route_not_found()


def _invalid(pointer: str, message: str, *, code: str = "value_error") -> ApiError:
    return ApiError(
        422,
        TransportCode.VALIDATION_ERROR,
        "Invalid request",
        errors=[ProblemError(pointer=pointer, message=message, code=code)],
    )


def _data(result: CompareResult, superseded: dict[str, str]) -> CompareData:
    """Результат домена → схема ответа 07 §9.6 (поля фазы 1b — null с причиной)."""
    first = _pair_out(result.pairs[0])
    return CompareData(
        routes=[
            CompareRouteOut(
                route_id=r.route_id,
                kind="logical_observed",
                observed_at=r.observed_at,
                label_index=i,
                superseded_route_id=superseded.get(r.route_id),
            )
            for i, r in enumerate(result.routes, start=1)
        ],
        granularity="as",
        projections=[
            ProjectionOut(
                source_kind="logical_observed",
                source_id=r.route_id,
                method="as_chain_dedup",
                lossy=True,
                sequence=list(seq),
            )
            for r, seq in zip(result.routes, result.sequences, strict=True)
        ],
        metrics=[
            CompareMetricsOut(
                route_id=m.route_id,
                as_count=m.as_count,
                hop_count=None,
                hop_count_reason_code="KIND_NOT_APPLICABLE",
                rtt_ms=RttOut(min=None, p50=None, reason_code="KIND_NOT_APPLICABLE"),
                rtt_lb_ms=m.rtt_lb_ms,
                rtt_lb_reason_code="ENDPOINT_NOT_POSITIONED" if m.rtt_lb_reason else None,
                reached_share=None,
                reached_share_reason_code="KIND_NOT_APPLICABLE",
            )
            for m in result.metrics
        ],
        shared=SharedOut(
            as_=list(result.shared_all),
            as_partial=[
                SharedPartialOut(asn=asn, route_ids=list(ids)) for asn, ids in result.shared_partial
            ],
            ixp=None,
            city=None,
            ixp_city_reason_code="KIND_NOT_APPLICABLE",
        ),
        similarity=first.similarity,
        alignment=first.alignment,
        pairs=[_pair_out(p) for p in result.pairs],
        observed_window=ObservedWindowOut(from_=result.window_from, to=result.window_to),
        warnings=[
            CompareWarningOut(reason_code="TIME_WINDOW_MISMATCH", span_hours=w.span_hours)
            for w in result.warnings
            if w.code == "TIME_WINDOW_MISMATCH"
        ],
    )


def _pair_out(pair: PairComparison) -> PairOut:
    return PairOut(
        a=pair.a,
        b=pair.b,
        similarity=SimilarityOut(jaccard=round(pair.jaccard, 3), lcs=round(pair.lcs, 3)),
        alignment=AlignmentOut(
            a=pair.a,
            b=pair.b,
            method="lcs",
            length=pair.lcs_length,
            ops=list(pair.ops),
            divergence_point=pair.divergence_point,
            convergence_point=pair.convergence_point,
        ),
    )
