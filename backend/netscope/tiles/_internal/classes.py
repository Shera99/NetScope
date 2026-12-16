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

from dataclasses import dataclass
from pathlib import Path

from netscope.sources.public import SourceId


@dataclass(frozen=True, slots=True)
class TileClass:
    """Лицензионный класс PMTiles и слой манифеста, который из него получается."""

    layer_id: str  # id слоя в манифесте (07 §11.6)
    class_name: str  # класс D-08: base, open, open-osm, ixf, …
    source: SourceId  # набор, из которого собран класс (его атрибуция — в слое)
    incomplete: bool = False  # пометка «неполные данные» (IX-F, OSM telecom)


BASE = TileClass(layer_id="base", class_name="base", source=SourceId.PROTOMAPS_BASEMAP)
"""Подложка: выборка сборки Protomaps (суша, вода, границы; ODbL Produced Work)."""

CLASSES: tuple[TileClass, ...] = (BASE,)

MANIFEST_FILE = "current.json"
RETAINED_DAYS = 7  # прежние версии файлов и манифеста живут ≥ 7 суток (D-08)


def public_dir(tiles_dir: Path) -> Path:
    """Каталог, который раздаётся как статические файлы."""
    return tiles_dir / "public"


def basemap_source_path(tiles_dir: Path, version_label: str) -> Path:
    """Выборка сборки Protomaps версии ``version_label`` (её кладёт ``ingest``)."""
    return tiles_dir / "sources" / "protomaps" / f"protomaps-{version_label}.pmtiles"


def class_file_name(tile_class: TileClass, version_label: str) -> str:
    """Имя файла класса: версия в имени, поэтому файлы неизменны и кешируются надолго."""
    return f"{tile_class.class_name}-{version_label}.pmtiles"
