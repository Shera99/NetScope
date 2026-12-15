"""Публичный интерфейс ``netscope.ingest``.

Шаг 0.2 плана: RIB-дампы RIS и RouteViews скачиваются в MRT-кеш, по ним
считается статистика сессий и отбирается набор путей. Запись в PostgreSQL —
шаг 0.3.
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import httpx

from netscope.ingest._internal import download as _download
from netscope.ingest._internal.download import DownloadError, RibFile
from netscope.ingest._internal.models import AfiSelection, PeerStats, SessionSelection
from netscope.ingest._internal.peer_stats import peer_stats_from_file
from netscope.ingest._internal.selection import select_path_sessions as _select
from netscope.sources.public import get_collector

__all__ = [
    "AfiSelection",
    "DownloadError",
    "PeerStats",
    "RibFile",
    "SessionSelection",
    "collector_peer_stats",
    "fetch_latest_ribs",
    "prune_mrt_cache",
    "select_path_sessions",
]

# Нейтральный User-Agent: без личных данных владельца (имени, аккаунтов, адресов).
_USER_AGENT = "NetScope/0.1 (BGP research prototype)"
_TIMEOUT = httpx.Timeout(30.0, read=120.0)


def _client() -> httpx.Client:
    return httpx.Client(
        timeout=_TIMEOUT, follow_redirects=True, headers={"User-Agent": _USER_AGENT}
    )


def fetch_latest_ribs(
    collectors: Sequence[str], cache_dir: Path, now: datetime | None = None
) -> list[RibFile]:
    """Скачивает последние RIB-дампы коллекторов в кеш (уже скачанные не повторяются).

    Raises:
        ValueError: неизвестное имя коллектора.
        DownloadError: дамп не найден или скачан не полностью.
    """
    resolved = [get_collector(name) for name in collectors]
    moment = now or datetime.now(UTC)
    with _client() as client:
        return [_download.fetch_latest_rib(c, cache_dir, client, moment) for c in resolved]


def collector_peer_stats(rib: RibFile) -> list[PeerStats]:
    """Статистика сессий одного RIB-дампа: префиксы по (peer, семейство адресов)."""
    collector = get_collector(rib.collector)
    return peer_stats_from_file(rib.path, collector.name, collector.source)


def select_path_sessions(
    stats: Sequence[PeerStats],
    n_v4: int,
    n_v6: int,
    full_feed_ratio: float = 0.9,
    now: datetime | None = None,
) -> SessionSelection:
    """Отбирает набор путей — full-feed сессии IPv4 и IPv6 (08 §5.2)."""
    return _select(stats, n_v4, n_v6, now or datetime.now(UTC), full_feed_ratio)


def prune_mrt_cache(cache_dir: Path, max_age_hours: float = 72.0) -> list[tuple[Path, int]]:
    """Удаляет из MRT-кеша файлы старше ``max_age_hours`` (по умолчанию 72 ч).

    Returns:
        Удалённые файлы и их размеры в байтах.
    """
    return _download.prune_cache(cache_dir, max_age_hours, datetime.now(UTC).timestamp())
