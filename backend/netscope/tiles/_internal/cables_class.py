"""Класс ``cables``: подводные кабели каталога NetScope (17 §4, D-13/D-14).

Два source-layer в одном файле: ``cables`` — условные линии (свойства ``id``, ``name``,
``status``) и ``landings`` — точки высадки: ``name`` (через « / », если в точке несколько
посёлков), ``cc``, ``n`` — сколько кабелей каталога здесь выходит на берег, ``cables`` — их
названия. Остальное — карточка ``GET /v1/cables/{cable_id}``.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from psycopg import Connection

from netscope.catalog.public import LandingPoint, iter_cable_lines, iter_landing_points
from netscope.sources.public import SOURCES, SourceId
from netscope.tiles._internal.tippecanoe import VectorLayer, build_vector_tiles, feature

CABLES_LAYER = VectorLayer(name="cables", min_zoom=0, max_zoom=6)
LANDINGS_LAYER = "landings"
_NAMES_IN_TIP = 6
# Объектов мало: ничего не отбрасывать и не сливать. Линии на малых zoom упрощаются (это
# первая загрузка карты), на max_zoom — нет: там их точность и так условна.
_TIPPECANOE_ARGS = (
    "-r1",
    "--no-feature-limit",
    "--no-tile-size-limit",
    "--simplify-only-low-zooms",
)


def _names(point: LandingPoint) -> str:
    """Названия кабелей для подсказки: первые шесть, дальше — сколько ещё."""
    rest = len(point.cables) - _NAMES_IN_TIP
    return ", ".join(point.cables[:_NAMES_IN_TIP]) + (f" +{rest}" if rest > 0 else "")


def _features(conn: Connection[Any]) -> Iterator[dict[str, Any]]:
    for c in iter_cable_lines(conn):
        yield feature(
            c.geometry, {"id": c.cable_id, "name": c.name, "status": c.status}, c.feature_id
        )
    for p in iter_landing_points(conn):
        yield feature(
            {"type": "Point", "coordinates": [round(p.lon, 5), round(p.lat, 5)]},
            {"name": p.name, "cc": p.country_code, "n": len(p.cables), "cables": _names(p)},
            p.feature_id,
            layer=LANDINGS_LAYER,
        )


def build_cables_class(conn: Connection[Any], out: Path) -> Path:
    """Собирает файл класса ``cables`` из каталога (соединение — вызывающего)."""
    return build_vector_tiles(_features(conn), out, CABLES_LAYER, _TIPPECANOE_ARGS)


def cables_attribution(_conn: Connection[Any]) -> list[dict[str, str]]:
    """Атрибуция: каталог NetScope и GeoNames (координаты точек высадки, CC BY)."""
    cables, geonames = SOURCES[SourceId.NETSCOPE_CABLES], SOURCES[SourceId.GEONAMES]
    return [
        {"source_id": cables.id.value, "text": cables.attribution_text, "url": cables.home_url},
        # Тот же набор, но в этом слое из GeoNames — точки высадки, а не города.
        {
            "source_id": geonames.id.value,
            "text": "Landing points: GeoNames",
            "url": geonames.home_url,
        },
    ]
