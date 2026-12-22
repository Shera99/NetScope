"""Снимок Земли NASA Blue Marble для карты: скачивание и сборка тайлов (решение 2026-12-22).

Blue Marble: Next Generation, композит за июль 2004 года с рельефом суши и дна океана,
21600×10800 (≈ 1,9 км на пиксель у экватора). Набор не обновляется, поэтому адрес и
SHA-256 файла закреплены, а в воркере задачи нет: команду ``netscope ingest imagery``
достаточно выполнить один раз. Условия — правила использования материалов NASA: авторским
правом в США обычно не защищены, источник указывается, одобрение NASA не подразумевается
(nasa.gov/nasa-brand-center/images-and-media, проверено 2026-12-22).

Тайлы кладутся в ``<tiles>/sources/blue_marble/``; класс ``imagery`` из них публикует
модуль ``tiles``.
"""

import hashlib
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx
import psycopg

from netscope.ingest._internal.download import DownloadError, _with_retries, download
from netscope.sources.public import SourceId, sync_registry, upsert_dataset_version
from netscope.tiles.public import build_raster_tiles, imagery_source_path

IMAGE_URL = (
    "https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/"
    "bmng-topography-bathymetry/july/world.topo.bathy.200407.3x21600x10800.jpg"
)
IMAGE_SHA256 = "d225f1f35a6448a4d1d8f6de6e48f3433e470085b70a35800e64f384f269a7b0"
IMAGE_PIXELS = 21600 * 10800
MAX_ZOOM = 5  # 512 px: 45 точек на градус при 60 у снимка — выше деталей уже нет
# Ревизия обработки: меняются качество, размер или фильтр тайлов — новая метка и файл.
_REVISION = "r2"
DATA_AS_OF = datetime(2004, 7, 31, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class ImageryReport:
    """Итог сборки тайлов снимка."""

    version_label: str
    path: Path
    size_bytes: int
    seconds: float
    reused: bool  # тайлы этой версии уже были


def load_imagery(
    conninfo: str, cache_dir: Path, tiles_dir: Path, client: httpx.Client
) -> ImageryReport:
    """Скачивает снимок (один раз), собирает тайлы и регистрирует версию набора.

    Raises:
        DownloadError: файл не скачан или его SHA-256 не совпал с закреплённым.
        TileBuildError: тайлы не собрались.
    """
    started = time.monotonic()
    label = f"2004-07-z{MAX_ZOOM}-{_REVISION}"
    out = imagery_source_path(tiles_dir, label)
    reused = out.exists()
    if not reused:
        image = cache_dir / "blue_marble" / IMAGE_URL.rsplit("/", 1)[-1]
        _with_retries(lambda: download(IMAGE_URL, image, client), IMAGE_URL)
        _verify(image)
        build_raster_tiles(image, out, MAX_ZOOM, IMAGE_PIXELS)
    with psycopg.connect(conninfo, autocommit=True) as conn, conn.transaction():
        sync_registry(conn)
        upsert_dataset_version(
            conn, SourceId.NASA_BLUE_MARBLE.value, label, DATA_AS_OF, "published"
        )
    for old in out.parent.glob("blue-marble-*.pmtiles"):
        if old != out:
            old.unlink()
    return ImageryReport(label, out, out.stat().st_size, time.monotonic() - started, reused)


def _verify(image: Path) -> None:
    """Сверяет SHA-256; чужой или битый файл удаляется, чтобы повтор скачал его заново."""
    with image.open("rb") as fh:
        digest = hashlib.file_digest(fh, "sha256").hexdigest()
    if digest != IMAGE_SHA256:
        image.unlink()
        raise DownloadError(f"{image.name}: SHA-256 {digest} не совпал с закреплённым")
