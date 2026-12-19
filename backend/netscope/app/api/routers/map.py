"""Слои карты (07 §11.6): ``GET /v1/map/layers``.

Отдаёт ту же запись манифеста, что файл ``current.json`` рядом с тайлами. SPA этот
эндпоинт не вызывает — читает файл (09 §5.3); он для API-клиентов и тестов. Запись
меняется только при публикации тайлов, поэтому ETag — по её содержимому.
"""

from typing import Any

from fastapi import APIRouter, Request, Response

from netscope.app.api.caching import content_etag, public_get
from netscope.app.api.deps import DbConn, Withheld
from netscope.app.api.envelope import Envelope, Links, build_meta
from netscope.app.api.policy import policy_token
from netscope.app.api.presenters.map import layer_sources, map_layers
from netscope.app.api.schemas.map import MapLayers
from netscope.tiles.public import current_manifest

router = APIRouter(prefix="/v1")

MAP_LAYERS_CDN_MAX_AGE = 60  # как у current.json (07 §6.1)
_EXTRA = {"x-netscope-phase": "1a", "x-netscope-cost": 1, "x-netscope-cache": "public-get"}


@router.get(
    "/map/layers",
    tags=["map"],
    operation_id="map_layers",
    summary="Слои карты",
    response_model=Envelope[MapLayers],
    response_description="Манифест слоёв: файлы PMTiles по лицензионным классам и атрибуция.",
    responses={304: {"description": "Не изменилось."}},
    openapi_extra=_EXTRA,
)
async def get_map_layers(
    request: Request, response: Response, conn: DbConn, withheld: Withheld
) -> Any:
    """Манифест слоёв карты (D-08): для каждого лицензионного класса PMTiles — URL файла,
    версия, диапазон zoom, момент данных и атрибуция; недоступный слой — с ``reason_code``
    (``SOURCE_NOT_DISPLAYABLE`` по условиям лицензии, ``DATA_REBUILDING`` — файл ещё не
    собран). Каноническая запись — ``current.json`` рядом с тайлами; ответ совпадает с ним,
    кроме слоёв источника, отозванного после публикации: они недоступны сразу.
    Манифест ещё не публиковался — ``layers`` пуст. Фаза 1a.
    """
    data = map_layers(await current_manifest(conn), withheld)
    etag = content_etag(data.model_dump_json(by_alias=True), policy_token(withheld), request)
    if (hit := public_get(request, response, etag, MAP_LAYERS_CDN_MAX_AGE)) is not None:
        return hit
    return Envelope[MapLayers](
        data=data,
        meta=build_meta(request, release=None, used=layer_sources(data), withheld=withheld),
        links=Links(self_=request.url.path),
    )
