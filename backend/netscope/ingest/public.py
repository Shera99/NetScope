"""Публичный интерфейс ``netscope.ingest``.

RIB-дампы RIS и RouteViews скачиваются в MRT-кеш, по ним считается статистика
сессий и отбирается набор путей (шаг 0.2); по набору путей собирается версия
RIB-вида — её таблицами владеет ``netscope.routing`` (шаг 0.3).

Каждая загрузка доступна и CLI ``netscope ingest …``, и воркеру по расписанию
(``netscope.app.worker``, 10 §6.2); повторный запуск безопасен.
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import httpx

from netscope.ingest._internal import download as _download
from netscope.ingest._internal.basemap import BasemapReport, extract_basemap
from netscope.ingest._internal.download import DownloadError, RibFile
from netscope.ingest._internal.geonames import GeonamesReport, load_geonames
from netscope.ingest._internal.imagery import ImageryReport, load_imagery
from netscope.ingest._internal.ixf import IxfReport, load_allowlist
from netscope.ingest._internal.models import AfiSelection, PeerStats, SessionSelection
from netscope.ingest._internal.osm_telecom import OsmTelecomReport, load_osm_telecom
from netscope.ingest._internal.peer_stats import peer_stats_from_file
from netscope.ingest._internal.reference import ReferenceReport, load_reference, refresh_if_new
from netscope.ingest._internal.rib_build import build_from_selection, build_topology_from_cache
from netscope.ingest._internal.selection import select_path_sessions as _select
from netscope.routing.public import (
    BuildInProgressError,
    RibBuildReport,
    RibValidationError,
    TopologyReport,
)
from netscope.sources.public import SourceId, get_collector

__all__ = [
    "DEFAULT_COLLECTORS",
    "TRANSIENT_ERRORS",
    "AfiSelection",
    "BasemapReport",
    "BuildInProgressError",
    "DownloadError",
    "GeonamesReport",
    "ImageryReport",
    "IxfReport",
    "OsmTelecomReport",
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
    "fetch_basemap",
    "fetch_imagery",
    "fetch_latest_ribs",
    "latest_ribs",
    "load_geonames_data",
    "load_ixf",
    "load_osm",
    "load_reference_data",
    "prune_mrt_cache",
    "refresh_geonames_if_new",
    "refresh_reference_if_new",
    "select_path_sessions",
]

# Коллекторы по умолчанию (CLI и воркер): RIS multihop (rrc00) и RouteViews для IPv4 и
# IPv6, плюс региональные коллекторы RIS — разнообразие точек наблюдения поднимает охват
# S0–S3 (research/step0-measurements §7): Токио, Нью-Йорк, Пало-Альто, Сан-Паулу,
# Йоханнесбург, Сингапур, Монтевидео, Дубай.
DEFAULT_COLLECTORS: tuple[str, ...] = (
    "rrc00",
    "rrc06",
    "rrc11",
    "rrc14",
    "rrc15",
    "rrc19",
    "rrc23",
    "rrc24",
    "rrc26",
    "route-views2",
    "route-views6",
)

# Сбои загрузки, после которых повтор имеет смысл: сеть, архив недоступен, дамп не докачан.
# Воркер повторяет такие задачи (10 §6.2), остальные ошибки — нет.
TRANSIENT_ERRORS: tuple[type[Exception], ...] = (DownloadError, httpx.HTTPError)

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


def refresh_reference_if_new(
    conninfo: str, cache_dir: Path, source: SourceId, now: datetime | None = None
) -> ReferenceReport | None:
    """Загружает справочник (iptoasn или DB-IP Lite), только если у источника новая версия.

    Returns:
        Итог загрузки или ``None``: версия у источника та же, что в работе.

    Raises:
        ValueError: ``source`` — не справочник.
        DownloadError: источник недоступен или файл скачан не полностью.
    """
    with _client() as client:
        return refresh_if_new(conninfo, cache_dir, client, now or datetime.now(UTC), source)


def fetch_basemap(conninfo: str, tiles_dir: Path, max_zoom: int) -> BasemapReport:
    """Выборка последней сборки подложки Protomaps до ``max_zoom`` (D-08); повтор безопасен.

    Публикует подложку на карте ``tiles.public.publish_manifest``.

    Raises:
        DownloadError: сборка недоступна или выборка не удалась.
    """
    with _client() as client:
        return extract_basemap(conninfo, tiles_dir, client, max_zoom)


def fetch_imagery(conninfo: str, cache_dir: Path, tiles_dir: Path) -> ImageryReport:
    """Снимок Земли NASA Blue Marble: скачать (один раз) и собрать тайлы; повтор безопасен.

    Публикует снимок на карте ``tiles.public.publish_manifest``.

    Raises:
        DownloadError: файл не скачан или не совпал с закреплённой контрольной суммой.
        TileBuildError: тайлы не собрались.
    """
    with _client() as client:
        return load_imagery(conninfo, cache_dir, tiles_dir, client)


def load_geonames_data(conninfo: str, cache_dir: Path, refresh: bool = False) -> GeonamesReport:
    """Загружает страны и города GeoNames в каталог (из кеша ``<data>/ref``; ``refresh`` — с сайта).

    Raises:
        DownloadError: файл выгрузки не скачан.
    """
    with _client() as client:
        report = load_geonames(conninfo, cache_dir, client, refresh)
    if report is None:  # без if_new отчёт есть всегда
        raise RuntimeError("GeoNames: загрузка не вернула отчёт")
    return report


def refresh_geonames_if_new(conninfo: str, cache_dir: Path) -> GeonamesReport | None:
    """Загружает GeoNames, только если выгрузка у источника новее версии в работе (HEAD).

    Returns:
        Итог загрузки или ``None``: версия та же.
    """
    with _client() as client:
        return load_geonames(conninfo, cache_dir, client, refresh=False, if_new=True)


def load_ixf(conninfo: str) -> IxfReport:
    """Загружает экспорты IX-F из allowlist в каталог; исключённые из списка IXP удаляет.

    Недоступный экспорт не прерывает загрузку остальных: у его IXP остаётся прежний снимок.
    """
    with _client() as client:
        return load_allowlist(conninfo, client)


def load_osm(conninfo: str) -> OsmTelecomReport:
    """Выборка OSM: ЦОД и станции высадки (один запрос Overpass, повторы при перегрузке).

    Запускает владелец: публичный Overpass рассчитан на запуск человеком.

    Raises:
        DownloadError: Overpass так и не ответил.
    """
    with _client() as client:
        return load_osm_telecom(conninfo, client)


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
