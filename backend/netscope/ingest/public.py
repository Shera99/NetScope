"""Публичный интерфейс ``netscope.ingest``.

RIB-дампы RIS и RouteViews скачиваются в MRT-кеш, по ним считается статистика
сессий и отбирается набор путей (шаг 0.2); по набору путей собирается версия
RIB-вида — её таблицами владеет ``netscope.routing`` (шаг 0.3).
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import httpx

from netscope.ingest._internal import download as _download
from netscope.ingest._internal.download import DownloadError, RibFile
from netscope.ingest._internal.models import AfiSelection, PeerStats, SessionSelection
from netscope.ingest._internal.peer_stats import peer_stats_from_file
from netscope.ingest._internal.reference import ReferenceReport, load_reference
from netscope.ingest._internal.rib_build import build_from_selection, build_topology_from_cache
from netscope.ingest._internal.selection import select_path_sessions as _select
from netscope.routing.public import RibBuildReport, RibValidationError, TopologyReport
from netscope.sources.public import get_collector

__all__ = [
    "AfiSelection",
    "DownloadError",
    "PeerStats",
    "ReferenceReport",
    "RibBuildReport",
    "RibFile",
    "RibValidationError",
    "SessionSelection",
    "TopologyReport",
    "build_rib",
    "build_topology",
    "collector_peer_stats",
    "fetch_latest_ribs",
    "latest_ribs",
    "load_reference_data",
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


def latest_ribs(
    collectors: Sequence[str], cache_dir: Path, refresh: bool = False, now: datetime | None = None
) -> list[RibFile]:
    """Последние RIB-дампы коллекторов: из MRT-кеша, а при ``refresh`` или пустом кеше — из архива.

    Raises:
        ValueError: неизвестное имя коллектора.
        DownloadError: дамп не найден или скачан не полностью.
    """
    resolved = [get_collector(name) for name in collectors]
    moment = now or datetime.now(UTC)
    with _client() as client:
        result: list[RibFile] = []
        for c in resolved:
            cached = None if refresh else _download.latest_cached_rib(c, cache_dir)
            result.append(cached or _download.fetch_latest_rib(c, cache_dir, client, moment))
        return result


def build_topology(
    conninfo: str,
    collectors: Sequence[str],
    cache_dir: Path,
    refresh: bool = False,
    now: datetime | None = None,
) -> TopologyReport:
    """Собирает и публикует топологический набор по всем сессиям коллекторов (08 §5.5)."""
    with _client() as client:
        return build_topology_from_cache(
            conninfo, collectors, cache_dir, client, now or datetime.now(UTC), refresh
        )


def load_reference_data(
    conninfo: str, cache_dir: Path, refresh: bool = False, now: datetime | None = None
) -> list[ReferenceReport]:
    """Загружает справочники: реестр AS (iptoasn) и гео по IP (DB-IP Lite).

    Файлы берутся из ``cache_dir`` (``<data>/ref``); с ``refresh`` — свежие с сайтов.
    """
    with _client() as client:
        return load_reference(conninfo, cache_dir, client, now or datetime.now(UTC), refresh)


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


def build_rib(
    conninfo: str,
    sessions_file: Path,
    cache_dir: Path,
    now: datetime | None = None,
    refresh: bool = False,
) -> RibBuildReport:
    """Собирает и публикует версию RIB-вида по набору путей из ``sessions_file``.

    Дампы берутся из MRT-кеша; с ``refresh`` (или если дампа в кеше нет) скачивается
    последний опубликованный дамп коллектора.

    Raises:
        RibValidationError: версия не прошла валидацию (указатель остался прежним).
    """
    selection = SessionSelection.model_validate_json(sessions_file.read_text(encoding="utf-8"))
    with _client() as client:
        return build_from_selection(
            conninfo, selection, cache_dir, client, now or datetime.now(UTC), refresh
        )


def prune_mrt_cache(cache_dir: Path, max_age_hours: float = 72.0) -> list[tuple[Path, int]]:
    """Удаляет из MRT-кеша файлы старше ``max_age_hours`` (по умолчанию 72 ч).

    Returns:
        Удалённые файлы и их размеры в байтах.
    """
    return _download.prune_cache(cache_dir, max_age_hours, datetime.now(UTC).timestamp())
