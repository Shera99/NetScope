"""Поиск и скачивание RIB-дампов в локальный MRT-кеш.

Файл качается во временный ``*.part`` с докачкой (HTTP Range) и переименовывается
только после проверки размера, поэтому готовый файл в кеше всегда целый.
"""

import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import httpx

from netscope.sources.public import BgpCollector

_CHUNK = 1 << 20


class DownloadError(RuntimeError):
    """Файл не удалось скачать целиком."""


@dataclass(frozen=True, slots=True)
class RibFile:
    """RIB-дамп коллектора в локальном кеше."""

    collector: str
    slot: datetime
    url: str
    path: Path
    size_bytes: int
    reused: bool
    seconds: float


def find_latest_rib(
    collector: BgpCollector, client: httpx.Client, now: datetime, max_back: int = 6
) -> tuple[str, datetime]:
    """Ищет последний опубликованный RIB-дамп: идёт назад по плановым моментам.

    Свежий дамп появляется в архиве с задержкой, поэтому текущий слот может
    ещё отсутствовать.

    Raises:
        DownloadError: за ``max_back`` интервалов дамп не найден.
    """
    slot = collector.rib_slot(now)
    for _ in range(max_back):
        url = collector.rib_url(slot)
        if client.head(url).status_code == httpx.codes.OK:
            return url, slot
        slot = collector.previous_slot(slot)
    raise DownloadError(f"{collector.name}: RIB-дамп не найден за {max_back} интервалов")


def cache_path(cache_dir: Path, collector: BgpCollector, url: str) -> Path:
    """Путь файла в кеше: ``<кеш>/<источник>/<коллектор>/<имя файла>``."""
    return cache_dir / collector.source.value / collector.name / url.rsplit("/", 1)[-1]


def download(url: str, dest: Path, client: httpx.Client) -> tuple[int, bool]:
    """Скачивает ``url`` в ``dest`` с докачкой.

    Returns:
        Размер файла и признак, что он уже был в кеше.

    Raises:
        DownloadError: сервер отдал меньше байт, чем обещал.
    """
    if dest.exists():
        return dest.stat().st_size, True
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    start = part.stat().st_size if part.exists() else 0
    headers = {"Range": f"bytes={start}-"} if start else {}
    with client.stream("GET", url, headers=headers) as response:
        response.raise_for_status()
        if response.status_code == httpx.codes.PARTIAL_CONTENT:
            mode, written = "ab", start
        else:  # сервер не поддержал Range — качаем заново
            mode, written = "wb", 0
        expected = _expected_total(response, written)
        with part.open(mode) as fh:
            for chunk in response.iter_bytes(_CHUNK):
                fh.write(chunk)
                written += len(chunk)
    if expected is not None and written != expected:
        raise DownloadError(f"{url}: получено {written} байт из {expected}")
    part.rename(dest)
    return written, False


def _expected_total(response: httpx.Response, offset: int) -> int | None:
    """Полный размер файла по заголовкам ответа или ``None``, если сервер его не сообщил."""
    content_range = response.headers.get("content-range")
    if content_range and "/" in content_range:
        total = content_range.rsplit("/", 1)[-1]
        return int(total) if total.isdigit() else None
    length = response.headers.get("content-length")
    return offset + int(length) if length and length.isdigit() else None


def fetch_latest_rib(
    collector: BgpCollector, cache_dir: Path, client: httpx.Client, now: datetime
) -> RibFile:
    """Находит последний RIB-дамп коллектора и кладёт его в кеш (если его там ещё нет)."""
    started = time.monotonic()
    url, slot = find_latest_rib(collector, client, now)
    dest = cache_path(cache_dir, collector, url)
    size, reused = download(url, dest, client)
    return RibFile(
        collector=collector.name,
        slot=slot,
        url=url,
        path=dest,
        size_bytes=size,
        reused=reused,
        seconds=time.monotonic() - started,
    )


def prune_cache(cache_dir: Path, max_age_hours: float, now_ts: float) -> list[tuple[Path, int]]:
    """Удаляет из кеша файлы старше ``max_age_hours`` (MRT-кеш ≤ 72 ч, 08 §5.1).

    Returns:
        Удалённые файлы и их размеры в байтах.
    """
    removed: list[tuple[Path, int]] = []
    if not cache_dir.exists():
        return removed
    for path in cache_dir.rglob("*"):
        if not path.is_file():
            continue
        stat = path.stat()
        if now_ts - stat.st_mtime > max_age_hours * 3600:
            path.unlink()
            removed.append((path, stat.st_size))
    return removed
