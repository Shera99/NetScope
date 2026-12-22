"""Схемы манифеста слоёв карты (07 §11.6, D-08).

Та же запись, что файл ``current.json`` рядом с тайлами: SPA читает файл (09 §5.3), API
отдаёт её в конверте для API-клиентов и тестов. Доступный слой несёт URL файла PMTiles,
версию, диапазон zoom и атрибуцию; недоступный — только ``id``, ``class`` и
``reason_code``: его источники и слои клиент убирает с карты.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.config import JsonDict

LayerReason = Literal["SOURCE_NOT_DISPLAYABLE", "DATA_REBUILDING"]


class LayerAttribution(BaseModel):
    """Атрибуция слоя: текст со ссылкой, не HTML (07 §8.3); показывается, пока слой виден."""

    source_id: str = Field(
        description="Источник из `GET /v1/sources`.", examples=["protomaps_basemap"]
    )
    text: str = Field(
        description="Текст атрибуции (английский).", examples=["Protomaps © OpenStreetMap"]
    )
    url: str = Field(
        description="Ссылка атрибуции.", examples=["https://www.openstreetmap.org/copyright"]
    )


class MapLayer(BaseModel):
    """Слой карты: файл PMTiles лицензионного класса (D-08) или причина, почему его нет."""

    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(description="Идентификатор слоя.", examples=["base"])
    class_: str = Field(
        alias="class",
        description=(
            "Лицензионный класс PMTiles (D-08): `base`, `imagery` (растровый снимок Земли), "
            "`open`, `open-osm`, `ixf`, `cables`."
        ),
        examples=["base"],
    )
    available: bool = Field(
        description="Слой можно показывать. `false` — клиент убирает его source и слои.",
        examples=[True],
    )
    reason_code: LayerReason | None = Field(
        default=None,
        description=(
            "Почему слоя нет: `SOURCE_NOT_DISPLAYABLE` — источник нельзя показывать по "
            "условиям лицензии; `DATA_REBUILDING` — файл ещё не собран."
        ),
        examples=[None],
    )
    kind: Literal["pmtiles"] | None = Field(
        default=None,
        description="Формат: `pmtiles` — один файл, клиент читает его Range-запросами.",
        examples=["pmtiles"],
    )
    url: str | None = Field(
        default=None,
        description="URL файла. Версия — в имени: файл не меняется и кешируется надолго.",
        examples=["/tiles/base-20261216-z8.pmtiles"],
    )
    version: str | None = Field(
        default=None,
        description="Версия слоя; новая версия — новый source на клиенте (09 §5.3).",
        examples=["20261216-z8"],
    )
    incomplete: bool | None = Field(
        default=None,
        description="Пометка «неполные данные» (IX-F, OSM telecom).",
        examples=[False],
    )
    data_as_of: datetime | None = Field(
        default=None, description="Момент данных слоя (UTC).", examples=["2026-12-16T09:03:12Z"]
    )
    tile_distribution: Literal["static"] | None = Field(
        default=None,
        description="Как раздаётся: `static` — файл за CDN (локально — статический сервер).",
        examples=["static"],
    )
    min_zoom: int | None = Field(
        default=None, ge=0, le=22, description="Нижний zoom.", examples=[0]
    )
    max_zoom: int | None = Field(
        default=None,
        ge=0,
        le=22,
        description="Верхний zoom файла; выше клиент показывает тайлы с овер-зумом.",
        examples=[8],
    )
    attribution: list[LayerAttribution] = Field(
        default_factory=list,
        description="Атрибуция слоя: клиент показывает её, пока слой на карте (09 §14).",
    )


_EXAMPLE: JsonDict = {
    "manifest_version": 3,
    "published_at": "2026-12-17T08:00:00Z",
    "layers": [
        {
            "id": "base",
            "class": "base",
            "kind": "pmtiles",
            "url": "/tiles/base-20261216-z8.pmtiles",
            "version": "20261216-z8",
            "available": True,
            "incomplete": False,
            "data_as_of": "2026-12-16T09:03:12Z",
            "tile_distribution": "static",
            "min_zoom": 0,
            "max_zoom": 8,
            "attribution": [
                {
                    "source_id": "protomaps_basemap",
                    "text": "Protomaps © OpenStreetMap",
                    "url": "https://www.openstreetmap.org/copyright",
                }
            ],
        }
    ],
    "retained_versions_days": 7,
}


class MapLayers(BaseModel):
    """Манифест слоёв карты — запись ``current.json`` (07 §11.6)."""

    model_config = ConfigDict(json_schema_extra={"example": _EXAMPLE})

    manifest_version: int | None = Field(
        description="Версия манифеста; `null` — манифест ещё не публиковался.", examples=[3]
    )
    published_at: datetime | None = Field(
        description="Когда опубликована эта версия (UTC).", examples=["2026-12-17T08:00:00Z"]
    )
    layers: list[MapLayer] = Field(description="Слои по лицензионным классам PMTiles.")
    retained_versions_days: int = Field(
        description=(
            "Сколько суток живут файлы прежних версий (D-08): открытые сессии дочитывают тайлы."
        ),
        examples=[7],
    )
