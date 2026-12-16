"""«Источники и атрибуция» (07 §11.14): ``GET /v1/sources`` и ``GET /v1/sources/{source_id}``.

Список строится из реестра в коде и версий в схеме ``sources`` (модуль ``sources``):
лицензия, атрибуция, версия в работе, свежесть и статус. Ответ меняется не только с
выпуском данных (справочники подменяются на месте, статус свежести зависит от времени),
поэтому ETag считается по содержимому.
"""

from datetime import UTC, datetime
from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Path, Query, Request, Response

from netscope.app.api.caching import (
    apply_public_get,
    content_etag,
    is_not_modified,
    not_modified_response,
)
from netscope.app.api.envelope import Envelope, Links, Meta, PageInfo
from netscope.app.api.paging import cursor_offset, page_links
from netscope.app.api.problems import ApiError, TransportCode, problem_examples
from netscope.app.api.schemas_sources import LicenseOut, SourceAttributionOut, SourceInfo
from netscope.common.db import psycopg_conninfo
from netscope.routing.public import current_release
from netscope.sources.public import SourceState, source_catalog

router = APIRouter(prefix="/v1")

POLICY_EPOCH = 0
SOURCES_CDN_MAX_AGE = 300
_EXTRA = {"x-netscope-phase": "1a", "x-netscope-cost": 1, "x-netscope-cache": "public-get"}
_ERRORS_LIST = problem_examples((422, TransportCode.VALIDATION_ERROR, "Invalid request"))
_ERRORS_ONE = problem_examples(
    (404, TransportCode.NOT_FOUND, "Source not found"),
    (422, TransportCode.VALIDATION_ERROR, "Invalid request"),
)

SourceIdPath = Annotated[
    str,
    Path(
        pattern=r"^[a-z0-9_]{1,40}$",
        description="Идентификатор источника из `GET /v1/sources`.",
        examples=["ripe_ris"],
    ),
]
LimitQuery = Annotated[int, Query(ge=1, le=100, description="Размер страницы.", examples=[50])]
CursorQuery = Annotated[
    str | None, Query(description="Курсор из links.next предыдущей страницы.", examples=[None])
]


def _catalog(request: Request) -> tuple[int | None, list[SourceState]]:
    """Текущий выпуск данных и состояние всех источников — в одном соединении."""
    conninfo = psycopg_conninfo(request.app.state.settings)
    with psycopg.connect(conninfo, autocommit=True) as conn:
        release = current_release(conn)
        return release, source_catalog(conn, release, datetime.now(UTC))


def _info(state: SourceState) -> SourceInfo:
    """Источник для API; у ``not_displayed`` — только id и статус (R2-6)."""
    src = state.source
    if state.status == "not_displayed":
        return SourceInfo(
            id=src.id.value,
            status=state.status,
            name=None,
            kind=None,
            used_for=None,
            dataset_version=None,
            data_as_of=None,
            update_cadence=None,
            collectors=[],
            derived_from=[],
            license=None,
            attribution=None,
        )
    return SourceInfo(
        id=src.id.value,
        status=state.status,
        name=src.public_name,
        kind=src.kind,
        used_for=src.used_for,
        dataset_version=state.dataset_version,
        data_as_of=state.data_as_of,
        update_cadence=src.update_cadence,
        collectors=list(state.collectors),
        derived_from=[d.value for d in src.derived_from],
        license=LicenseOut(
            code=src.license_code,
            name=src.license_name,
            url=src.terms_url,
            share_alike=src.share_alike,
            cite_required=src.cite_required,
        ),
        attribution=SourceAttributionOut(text=src.attribution_text, url=src.home_url),
    )


def _meta(
    request: Request, release: int | None, items: list[SourceInfo], page: PageInfo | None
) -> Meta:
    """Метаданные: ``data_as_of`` по показанным источникам; значений других источников нет."""
    return Meta(
        request_id=str(getattr(request.state, "request_id", "")),
        dataset_version=release,
        policy_epoch=POLICY_EPOCH,
        data_as_of={i.id: i.data_as_of for i in items if i.data_as_of is not None},
        sources=[],
        attribution=[],
        page=page,
    )


def _cached(
    request: Request, response: Response, release: int | None, items: list[SourceInfo]
) -> bool:
    """Кеш-заголовки по отпечатку содержимого; True — клиенту можно ответить 304."""
    fingerprint = f"{release}|" + "|".join(i.model_dump_json() for i in items)
    etag = content_etag(fingerprint, POLICY_EPOCH, request)
    apply_public_get(response, etag, SOURCES_CDN_MAX_AGE)
    return is_not_modified(request, etag)


@router.get(
    "/sources",
    tags=["sources"],
    operation_id="sources_list",
    summary="Источники и атрибуция",
    response_model=Envelope[list[SourceInfo]],
    response_description="Источники данных: лицензия, атрибуция, версия в работе и свежесть.",
    responses={304: {"description": "Не изменилось."}, **_ERRORS_LIST},
    openapi_extra=_EXTRA,
)
def list_sources(
    request: Request,
    response: Response,
    limit: LimitQuery = 50,
    cursor: CursorQuery = None,
) -> Any:
    """Все источники из таблицы лицензий (17 §4, D-29) в порядке реестра: лицензия и
    атрибуция, для чего используется набор, версия в работе, момент данных и частота
    обновления. ``status``: ``active``, ``degraded`` (данные старше порога свежести:
    BGP — 10 ч), ``revoked``, ``not_displayed`` (без деталей, R2-6). Пагинация курсорная
    (07 §3.3): ``data`` — массив, ``links.next`` — следующая страница. Фаза 1a.
    """
    offset = cursor_offset(cursor)
    release, states = _catalog(request)
    items = [_info(s) for s in states[offset : offset + limit]]
    has_more = offset + limit < len(states)
    if _cached(request, response, release, items):
        return not_modified_response(response)
    return Envelope[list[SourceInfo]](
        data=items,
        meta=_meta(request, release, items, PageInfo(limit=limit, has_more=has_more)),
        links=page_links(request, offset, limit, has_more),
    )


@router.get(
    "/sources/{source_id}",
    tags=["sources"],
    operation_id="sources_get",
    summary="Источник данных",
    response_model=Envelope[SourceInfo],
    response_description="Лицензия, атрибуция, версия в работе и свежесть источника.",
    responses={304: {"description": "Не изменилось."}, **_ERRORS_ONE},
    openapi_extra=_EXTRA,
)
def get_source(request: Request, response: Response, source_id: SourceIdPath) -> Any:
    """Один источник по идентификатору из ``GET /v1/sources``; неизвестный — ``404``.
    Фаза 1a.
    """
    release, states = _catalog(request)
    state = next((s for s in states if s.source.id.value == source_id), None)
    if state is None:
        raise ApiError(
            404, TransportCode.NOT_FOUND, "Source not found", f"Source {source_id!r} is unknown."
        )
    item = _info(state)
    if _cached(request, response, release, [item]):
        return not_modified_response(response)
    return Envelope[SourceInfo](
        data=item, meta=_meta(request, release, [item], None), links=Links(self_=request.url.path)
    )
