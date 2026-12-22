"""Сборка растрового класса PMTiles из снимка Земли в географической проекции (D-08).

Вход — изображение всей планеты с равным шагом по широте и долготе (EPSG:4326, 2:1).
Тайлы — Web Mercator, WebP 512 px. По долготе проекции совпадают с точностью до масштаба,
по широте шаг меняется, поэтому нижний уровень пирамиды собирается полосами по
``_STRIP`` строк: внутри такой полосы широта практически линейна. Уровни выше получаются
сжатием четырёх тайлов в один — без повторного чтения снимка.

Тайлы складываются в MBTiles (SQLite) рядом с итоговым файлом, в PMTiles их переводит
``pmtiles convert``. Итоговый файл появляется переименованием: недописанного никто не видит.
"""

import io
import math
import sqlite3
import subprocess
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from PIL import Image

from netscope.tiles._internal.tippecanoe import TileBuildError

PMTILES = "pmtiles"
TILE_SIZE = 512
_STRIP = 8  # строк тайла в полосе с линейной широтой
_QUALITY = 68  # на глаз не отличить от 78, а тайлы первого экрана легче на четверть
_CONVERT_TIMEOUT_S = 10 * 60

type _Tiles = dict[tuple[int, int], Image.Image]


def mercator_latitude(fraction: float) -> float:
    """Широта (градусы) на доле ``fraction`` высоты мира Web Mercator (0 — север, 1 — юг)."""
    return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * fraction))))


def build_raster_tiles(source: Path, out: Path, max_zoom: int, max_pixels: int) -> Path:
    """Собирает PMTiles z0–``max_zoom`` из снимка планеты ``source``.

    ``max_pixels`` — предел размера снимка: защита Pillow от «бомбы» по умолчанию ниже, чем
    размер наших снимков, поэтому вызывающий называет размер, который он ждёт.

    Raises:
        TileBuildError: снимок не читается, не 2:1 или больше предела, либо сбой ``pmtiles``.
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    mbtiles = out.with_name(f".{out.stem}.building.mbtiles")
    tmp = out.with_name(f".{out.stem}.building.pmtiles")
    for leftover in (mbtiles, tmp):
        leftover.unlink(missing_ok=True)
    try:
        planet = _open_planet(source, max_pixels)
        _write_mbtiles(planet, mbtiles, max_zoom)
        _convert(mbtiles, tmp)
        tmp.replace(out)
    finally:
        mbtiles.unlink(missing_ok=True)
        tmp.unlink(missing_ok=True)
    return out


def _open_planet(source: Path, max_pixels: int) -> Image.Image:
    """Снимок в RGB; размер проверяется по заголовку, до распаковки."""
    limit = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = max_pixels
    try:
        with Image.open(source) as image:
            width, height = image.size
            if width * height > max_pixels:
                raise TileBuildError(f"{source.name}: {width}×{height} больше предела")
            if width != 2 * height:
                raise TileBuildError(f"{source.name}: {width}×{height}, нужна вся планета 2:1")
            return image.convert("RGB")
    except (OSError, Image.DecompressionBombError) as exc:
        raise TileBuildError(f"{source.name}: снимок не читается: {exc}") from exc
    finally:
        Image.MAX_IMAGE_PIXELS = limit


def _write_mbtiles(planet: Image.Image, path: Path, max_zoom: int) -> None:
    """Пирамида тайлов в MBTiles: строки ``tile_row`` — по TMS (снизу вверх)."""
    with closing(sqlite3.connect(path)) as db, ThreadPoolExecutor() as pool:
        db.execute("CREATE TABLE metadata (name TEXT, value TEXT)")
        db.execute(
            "CREATE TABLE tiles "
            "(zoom_level INTEGER, tile_column INTEGER, tile_row INTEGER, tile_data BLOB)"
        )
        db.execute("CREATE UNIQUE INDEX tile_index ON tiles (zoom_level, tile_column, tile_row)")
        db.executemany(
            "INSERT INTO metadata VALUES (?, ?)",
            [
                ("name", "imagery"),
                ("format", "webp"),
                ("type", "baselayer"),
                ("minzoom", "0"),
                ("maxzoom", str(max_zoom)),
                ("bounds", "-180,-85.05113,180,85.05113"),
            ],
        )

        def save(zoom: int, tiles: Iterable[tuple[tuple[int, int], Image.Image]]) -> _Tiles:
            """Пишет тайлы уровня и возвращает их половинки для уровня выше."""
            ready = list(tiles)
            for ((x, y), _), data in zip(ready, pool.map(_encode, ready), strict=True):
                db.execute(
                    "INSERT INTO tiles VALUES (?, ?, ?, ?)", (zoom, x, 2**zoom - 1 - y, data)
                )
            return {key: tile.reduce(2) for key, tile in ready}

        halves: _Tiles = {}
        for y in range(2**max_zoom):
            halves |= save(max_zoom, _row(planet, max_zoom, y))
        for zoom in range(max_zoom - 1, -1, -1):
            halves = save(zoom, _parents(halves, zoom))
        db.commit()


def _row(planet: Image.Image, zoom: int, y: int) -> list[tuple[tuple[int, int], Image.Image]]:
    """Ряд тайлов нижнего уровня: полосы снимка с пересчётом широты."""
    world = TILE_SIZE * 2**zoom
    height = planet.height
    row = Image.new("RGB", (world, TILE_SIZE))
    for offset in range(0, TILE_SIZE, _STRIP):
        top, bottom = (
            (90 - mercator_latitude((y * TILE_SIZE + edge) / world)) / 180 * height
            for edge in (offset, offset + _STRIP)
        )
        strip = planet.resize(
            (world, _STRIP), Image.Resampling.BICUBIC, box=(0, top, planet.width, bottom)
        )
        row.paste(strip, (0, offset))
    return [
        ((x, y), row.crop((x * TILE_SIZE, 0, (x + 1) * TILE_SIZE, TILE_SIZE)))
        for x in range(2**zoom)
    ]


def _parents(halves: _Tiles, zoom: int) -> Iterable[tuple[tuple[int, int], Image.Image]]:
    """Тайлы уровня из половинок уровня ниже: четыре по 256 px дают один 512 px."""
    half = TILE_SIZE // 2
    for y in range(2**zoom):
        for x in range(2**zoom):
            tile = Image.new("RGB", (TILE_SIZE, TILE_SIZE))
            for dy in (0, 1):
                for dx in (0, 1):
                    tile.paste(halves[2 * x + dx, 2 * y + dy], (dx * half, dy * half))
            yield (x, y), tile


def _encode(item: tuple[tuple[int, int], Image.Image]) -> bytes:
    """WebP тайла; Pillow отпускает GIL, поэтому кодирование идёт в потоках."""
    buffer = io.BytesIO()
    item[1].save(buffer, "WEBP", quality=_QUALITY, method=5)
    return buffer.getvalue()


def _convert(mbtiles: Path, out: Path) -> None:
    """``pmtiles convert``: MBTiles → PMTiles v3."""
    try:
        subprocess.run(  # noqa: S603 — фиксированная команда, без shell
            [PMTILES, "convert", str(mbtiles), str(out)],
            check=True,
            capture_output=True,
            text=True,
            timeout=_CONVERT_TIMEOUT_S,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        detail = getattr(exc, "stderr", "") or ""
        raise TileBuildError(f"pmtiles convert: {str(detail).strip()[-500:]}") from exc
