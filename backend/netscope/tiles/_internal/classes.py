"""Классы PMTiles (D-08) и раскладка файлов тайлов.

Класс — один файл PMTiles на лицензионный класс: в файл попадают только наборы с
одинаковыми условиями. Сборщик собирает класс, только если каждый его источник есть в
реестре и показывается публично (fail-closed, D-08); иначе слой в манифесте —
``available: false``.

Раскладка ``<data>/tiles``:

- ``sources/<источник>/`` — входы классов, их кладёт ``ingest`` (не раздаются);
- ``public/`` — раздаётся как есть (локально nginx, на шаге 2 — R2 за CDN):
  ``<класс>-<версия>.pmtiles``, ``manifest/<N>.json`` и указатель ``current.json``.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from netscope.sources.public import SourceId


@dataclass(frozen=True, slots=True)
class TileClass:
    """Лицензионный класс PMTiles и слой манифеста, который из него получается."""

    layer_id: str  # id слоя в манифесте (07 §11.6)
    class_name: str  # класс D-08: base, imagery, open, open-osm, ixf, …
    source: SourceId  # набор, из которого собран класс (его атрибуция — в слое)
    # extract — готовый файл от ingest (выборка Protomaps, тайлы снимка); vector — сборка
    # Tippecanoe из БД.
    kind: Literal["extract", "vector"] = "extract"
    # Ревизия содержимого файла: меняются слои или свойства — новая ревизия, новый файл.
    revision: str = ""
    incomplete: bool = False  # пометка «неполные данные» (IX-F, OSM telecom)
    # Прочие наборы, без которых класс не показывается (fail-closed, D-08): их значения в файле.
    requires: tuple[SourceId, ...] = ()


BASE = TileClass(layer_id="base", class_name="base", source=SourceId.PROTOMAPS_BASEMAP)
"""Подложка: выборка сборки Protomaps (суша, вода, границы; ODbL Produced Work)."""

IMAGERY = TileClass(layer_id="imagery", class_name="imagery", source=SourceId.NASA_BLUE_MARBLE)
"""Снимок Земли NASA Blue Marble: растр WebP под границами и слоями (решение 2026-12-22)."""

OPEN = TileClass(
    layer_id="open",
    class_name="open",
    source=SourceId.GEONAMES,
    kind="vector",
    revision="c2",  # c2: без частей городов (PPLX) и исторических поселений
)
"""Открытые справочные слои (D-08 open-*): города GeoNames ``c5000`` — source-layer ``cities``."""

IXF = TileClass(
    layer_id="ixp",
    class_name="ixf",
    source=SourceId.IXF,
    kind="vector",
    revision="i1",
    incomplete=True,
)
"""IXP из экспортов IX-F allowlist (D-08 ixf-*): source-layer ``ixp``, «неполные данные»."""

OPEN_OSM = TileClass(
    layer_id="osm",
    class_name="open-osm",
    source=SourceId.OSM_TELECOM,
    kind="vector",
    revision="o1",
    incomplete=True,
)
"""ЦОД и станции высадки из OSM (D-08 open-osm-*, ODbL): source-layer ``telecom``."""

CABLES = TileClass(
    layer_id="cables",
    class_name="cables",
    source=SourceId.NETSCOPE_CABLES,
    kind="vector",
    revision="k3",
    incomplete=True,
    requires=(SourceId.GEONAMES,),  # координаты точек высадки
)
"""Подводные кабели каталога NetScope: source-layer ``cables`` и ``landings``."""

CLASSES: tuple[TileClass, ...] = (BASE, IMAGERY, OPEN, IXF, OPEN_OSM, CABLES)

MANIFEST_FILE = "current.json"
RETAINED_DAYS = 7  # прежние версии файлов и манифеста живут ≥ 7 суток (D-08)


def public_dir(tiles_dir: Path) -> Path:
    """Каталог, который раздаётся как статические файлы."""
    return tiles_dir / "public"


def basemap_source_path(tiles_dir: Path, version_label: str) -> Path:
    """Выборка сборки Protomaps версии ``version_label`` (её кладёт ``ingest``)."""
    return tiles_dir / "sources" / "protomaps" / f"protomaps-{version_label}.pmtiles"


def imagery_source_path(tiles_dir: Path, version_label: str) -> Path:
    """Тайлы снимка Земли версии ``version_label`` (их собирает ``ingest``)."""
    return tiles_dir / "sources" / "blue_marble" / f"blue-marble-{version_label}.pmtiles"


def layer_version(tile_class: TileClass, dataset_label: str) -> str:
    """Версия слоя: метка версии набора (только ``a–z0–9-``) и ревизия содержимого класса."""
    slug = re.sub(r"[^a-z0-9-]+", "-", dataset_label.lower()).strip("-")
    return f"{slug}-{tile_class.revision}" if tile_class.revision else slug


def class_file_name(tile_class: TileClass, version: str) -> str:
    """Имя файла класса: версия в имени, поэтому файлы неизменны и кешируются надолго."""
    return f"{tile_class.class_name}-{version}.pmtiles"
