"""Публичный интерфейс ``netscope.tiles`` (BC8, D-08).

- ``publish_manifest`` — собрать классы PMTiles из входов и опубликовать манифест слоёв
  (``current.json`` и ``tiles.tile_manifest``); повтор безопасен;
- ``current_manifest`` — опубликованная запись манифеста для ``GET /v1/map/layers``
  (путь чтения API, ``AsyncConnection`` от вызывающего);
- ``basemap_source_path`` — куда ``ingest`` кладёт выборку подложки Protomaps;
- ``build_vector_tiles`` — сборка векторного класса через Tippecanoe (города, ЦОД, IXP);
  класс ``open`` (города GeoNames) собирается им при публикации.
"""

from netscope.tiles._internal.classes import (
    BASE,
    CABLES,
    CLASSES,
    IXF,
    MANIFEST_FILE,
    OPEN,
    OPEN_OSM,
    RETAINED_DAYS,
    TileClass,
    basemap_source_path,
    public_dir,
)
from netscope.tiles._internal.manifest import (
    PublishReport,
    TilePublishError,
    current_manifest,
    publish_manifest,
)
from netscope.tiles._internal.pmtiles import PmtilesFormatError, PmtilesHeader, read_header
from netscope.tiles._internal.tippecanoe import (
    TileBuildError,
    VectorLayer,
    build_vector_tiles,
    feature,
)

__all__ = [
    "BASE",
    "CABLES",
    "CLASSES",
    "IXF",
    "MANIFEST_FILE",
    "OPEN",
    "OPEN_OSM",
    "RETAINED_DAYS",
    "PmtilesFormatError",
    "PmtilesHeader",
    "PublishReport",
    "TileBuildError",
    "TileClass",
    "TilePublishError",
    "VectorLayer",
    "basemap_source_path",
    "build_vector_tiles",
    "current_manifest",
    "feature",
    "public_dir",
    "publish_manifest",
    "read_header",
]
