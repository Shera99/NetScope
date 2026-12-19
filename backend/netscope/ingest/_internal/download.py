"""Поиск и скачивание RIB-дампов в локальный MRT-кеш.

Файл качается во временный ``*.part`` с докачкой (HTTP Range) и переименовывается
только после проверки размера, поэтому готовый файл в кеше всегда целый. Два процесса
(воркер и CLI) могут просить один файл сразу: пишет тот, кто взял блокировку ``*.part``,
второй ждёт и получает готовый.
"""

import fcntl
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

import httpx

from netscope.sources.public import BgpCollector

_CHUNK = 1 << 20
_ATTEMPTS = 3
_BACKOFF_S = 2.0
# Пауза между повторами; тесты подменяют её, чтобы не ждать.
_SLEEP: Callable[[float], None] = time.sleep
_DUMP_TIME = re.compile(r"\.(\d{8})\.(\d{4})\.")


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
    ещё отсутствовать. Сетевые сбои повторяются (``_with_retries``).

    Raises:
        DownloadError: за ``max_back`` интервалов дамп не найден или сеть недоступна.
    """
    slot = collector.rib_slot(now)
    for _ in range(max_back):
        url = collector.rib_url(slot)
        status = _with_retries(partial(_head_status, client, url), url)
        if status == httpx.codes.OK:
            return url, slot
        slot = collector.previous_slot(slot)
    raise DownloadError(f"{collector.name}: RIB-дамп не найден за {max_back} интервалов")


def _head_status(client: httpx.Client, url: str) -> int:
    """HTTP-статус ответа на HEAD."""
    return client.head(url).status_code


def _with_retries[T](action: Callable[[], T], what: str) -> T:
    """Выполняет сетевое действие с повторами при сбоях транспорта.

    Архивы RIS и RouteViews иногда обрывают соединение (``RemoteProtocolError``,
    замечено 2026-12-15). Скачивание после повтора продолжается с места обрыва.

    Raises:
        DownloadError: сбой повторился ``_ATTEMPTS`` раз.
    """
    for attempt in range(1, _ATTEMPTS + 1):
        try:
            return action()
        except httpx.TransportError as exc:
            if attempt == _ATTEMPTS:
                raise DownloadError(f"{what}: сбой сети после {_ATTEMPTS} попыток: {exc}") from exc
            _SLEEP(_BACKOFF_S * attempt)
    raise DownloadError(what)  # недостижимо: цикл либо вернул значение, либо бросил ошибку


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
    with part.open("ab") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)  # снимается с закрытием файла, в том числе при сбое
        if dest.exists():  # пока ждали, файл скачал другой процесс
            part.unlink(missing_ok=True)
            return dest.stat().st_size, True
        start = fh.seek(0, 2)
        headers = {"Range": f"bytes={start}-"} if start else {}
        with client.stream("GET", url, headers=headers) as response:
            response.raise_for_status()
            written = start
            if response.status_code != httpx.codes.PARTIAL_CONTENT:
                fh.truncate(0)  # сервер не поддержал Range — качаем заново
                written = 0
            expected = _expected_total(response, written)
            for chunk in response.iter_bytes(_CHUNK):
                fh.write(chunk)
                written += len(chunk)
        fh.flush()
        size = part.stat().st_size
        if expected is not None and size != expected:
            raise DownloadError(f"{url}: получено {size} байт из {expected}")
        part.rename(dest)
    return size, False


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
    size, reused = _with_retries(lambda: download(url, dest, client), url)
    return RibFile(
        collector=collector.name,
        slot=slot,
        url=url,
        path=dest,
        size_bytes=size,
        reused=reused,
        seconds=time.monotonic() - started,
    )


def latest_cached_rib(collector: BgpCollector, cache_dir: Path) -> RibFile | None:
    """Последний полностью скачанный RIB-дамп коллектора в кеше или ``None``.

    Сборка по кешу не зависит от сети и воспроизводима: тот же набор файлов —
    та же версия. Время дампа берётся из имени файла (``bview|rib.YYYYMMDD.HHMM.*``).
    """
    folder = cache_dir / collector.source.value / collector.name
    if not folder.is_dir():
        return None
    candidates: list[tuple[datetime, Path]] = []
    for path in folder.iterdir():
        match = _DUMP_TIME.search(path.name)
        if path.is_file() and not path.name.endswith(".part") and match:
            slot = datetime.strptime(match.group(1) + match.group(2), "%Y%m%d%H%M").replace(
                tzinfo=UTC
            )
            candidates.append((slot, path))
    if not candidates:
        return None
    slot, path = max(candidates)
    return RibFile(
        collector=collector.name,
        slot=slot,
        url=collector.rib_url(slot),
        path=path,
        size_bytes=path.stat().st_size,
        reused=True,
        seconds=0.0,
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
