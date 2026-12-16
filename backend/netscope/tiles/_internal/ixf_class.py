"""Класс ``ixf`` (D-08 ixf-*): IXP из экспортов IX-F allowlist — source-layer ``ixp``.

Объект — IXP: мультиточка городов его площадок (точность ``metro``). Свойства — минимум
для подписи и ранга (D-08): ``name`` и ``members`` (число участников). ``id`` — ``ixf_id``.
``minzoom`` — по числу участников: крупные IXP видны с малых zoom.

Версия слоя — отпечаток содержимого каталога, а не последняя загрузка: исключение IXP из
allowlist тоже даёт новую версию (снятие, D-08). Атрибуция — каждой IXP, чьи данные в слое.
"""

from pathlib import Path
from typing import Any

from psycopg import Connection

from netscope.catalog.public import iter_ixp_points, loaded_exports
from netscope.sources.public import IXF_ALLOWLIST
from netscope.tiles._internal.tippecanoe import VectorLayer, build_vector_tiles, feature

IXP_LAYER = VectorLayer(name="ixp", min_zoom=0, max_zoom=10)
_MINZOOM_BY_MEMBERS: tuple[tuple[int, int], ...] = ((400, 1), (100, 3), (30, 4), (0, 5))
_TIPPECANOE_ARGS = ("-r1", "--no-feature-limit", "--no-tile-size-limit")


def ixp_minzoom(members: int) -> int:
    """С какого zoom IXP попадает в тайлы."""
    return next(zoom for limit, zoom in _MINZOOM_BY_MEMBERS if members >= limit)


def build_ixf_class(conn: Connection[Any], out: Path) -> Path:
    """Собирает файл класса ``ixf`` из каталога (соединение — вызывающего)."""
    features = (
        feature(
            {
                "type": "MultiPoint",
                "coordinates": [[round(lon, 5), round(lat, 5)] for lon, lat in p.points],
            },
            {"name": p.name, "members": p.member_count},
            p.ixf_id,
            minzoom=ixp_minzoom(p.member_count),
        )
        for p in iter_ixp_points(conn)
    )
    return build_vector_tiles(features, out, IXP_LAYER, _TIPPECANOE_ARGS)


def ixf_attribution(conn: Connection[Any]) -> list[dict[str, str]]:
    """Атрибуция слоя: по одной на экспорт allowlist, чьи IXP есть в слое."""
    loaded = set(loaded_exports(conn))
    return [
        {"source_id": "ixf", "text": e.attribution_text, "url": e.home_url}
        for e in IXF_ALLOWLIST
        if e.key in loaded
    ]
