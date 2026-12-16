"""Класс ``open`` (D-08 open-*): города GeoNames ``c5000`` — source-layer ``cities``.

Точка — город; свойства — минимум для подсказки при наведении (D-08): ``name`` и ``cc``
(страна). ``id`` объекта — geonameid: по нему клиент подсвечивает город (feature-state).
``minzoom`` города — по населению: крупные видны с малых zoom, мелкие — при приближении.
"""

from pathlib import Path
from typing import Any

from psycopg import Connection

from netscope.catalog.public import iter_city_points
from netscope.tiles._internal.tippecanoe import VectorLayer, build_vector_tiles, feature

CITIES = VectorLayer(name="cities", min_zoom=0, max_zoom=9)
# Население → с какого zoom город в тайлах (порог, zoom), по убыванию порога.
_MINZOOM_BY_POPULATION: tuple[tuple[int, int], ...] = (
    (5_000_000, 1),
    (1_000_000, 3),
    (300_000, 4),
    (100_000, 5),
    (30_000, 6),
    (0, 7),
)
# -r1: не прореживать по плотности — какие города на каком zoom, задаёт minzoom.
_TIPPECANOE_ARGS = ("-r1", "--no-feature-limit", "--no-tile-size-limit")


def city_minzoom(population: int) -> int:
    """С какого zoom город попадает в тайлы."""
    return next(zoom for limit, zoom in _MINZOOM_BY_POPULATION if population >= limit)


def build_open_class(conn: Connection[Any], out: Path) -> Path:
    """Собирает файл класса ``open`` из каталога (соединение — вызывающего)."""
    features = (
        feature(
            {"type": "Point", "coordinates": [round(c.lon, 5), round(c.lat, 5)]},
            {"name": c.name, "cc": c.country_code},
            c.geonameid,
            minzoom=city_minzoom(c.population),
        )
        for c in iter_city_points(conn)
    )
    return build_vector_tiles(features, out, CITIES, _TIPPECANOE_ARGS)
