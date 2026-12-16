"""Класс ``open-osm`` (D-08 open-osm-*, 06 §7.1): ЦОД и станции высадки из OSM.

Отдельный класс ODbL без смешения с другими источниками. Свойства — минимум для подсказки:
``name``, ``operator``, ``kind``; ``id`` — osm_id·10 + тип объекта. Станции высадки видны с
малых zoom (их ≈ 60), ЦОД — с zoom 3.
"""

from pathlib import Path
from typing import Any

from psycopg import Connection

from netscope.catalog.public import iter_osm_telecom
from netscope.tiles._internal.tippecanoe import VectorLayer, build_vector_tiles, feature

OSM_LAYER = VectorLayer(name="telecom", min_zoom=0, max_zoom=10)
_MINZOOM = {"cable_landing_station": 1, "data_center": 3}
_TIPPECANOE_ARGS = ("-r1", "--no-feature-limit", "--no-tile-size-limit")


def build_osm_class(conn: Connection[Any], out: Path) -> Path:
    """Собирает файл класса ``open-osm`` из каталога (соединение — вызывающего)."""
    features = (
        feature(
            {"type": "Point", "coordinates": [round(o.lon, 6), round(o.lat, 6)]},
            {
                k: v
                for k, v in {"kind": o.kind, "name": o.name, "operator": o.operator}.items()
                if v
            },
            o.feature_id,
            minzoom=_MINZOOM[o.kind],
        )
        for o in iter_osm_telecom(conn)
    )
    return build_vector_tiles(features, out, OSM_LAYER, _TIPPECANOE_ARGS)
