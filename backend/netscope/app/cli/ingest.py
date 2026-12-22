"""``netscope ingest`` — загрузка данных (BC1): RIB-дампы, набор путей, RIB-вид, справочники.

Каждая загрузка доступна как CLI-команда (05 §4.5); воркер по расписанию
(``netscope.app.worker``) вызывает те же функции ``ingest.public``.
"""

import resource
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import typer
from pydantic import TypeAdapter

from netscope.catalog.public import load_cables
from netscope.common.config import get_settings
from netscope.common.db import psycopg_conninfo
from netscope.ingest.public import (
    DEFAULT_COLLECTORS,
    BuildInProgressError,
    PeerStats,
    build_rib,
    build_topology,
    collector_peer_stats,
    fetch_basemap,
    fetch_imagery,
    fetch_latest_ribs,
    latest_ribs,
    load_geonames_data,
    load_ixf,
    load_osm,
    load_reference_data,
    prune_mrt_cache,
    select_path_sessions,
)
from netscope.routing.public import OriginReport, refresh_current_prefix_origin

ingest_app = typer.Typer(
    help="Загрузка данных: RIB-дампы RIS и RouteViews, статистика сессий, набор путей.",
    no_args_is_help=True,
)

_COLLECTOR_OPTION = typer.Option(
    list(DEFAULT_COLLECTORS), "--collector", "-c", help="Коллектор: rrcNN (RIS) или route-views* ."
)
_PEER_STATS = TypeAdapter(list[PeerStats])


@contextmanager
def _one_build_at_a_time() -> Iterator[None]:
    """Сборку уже ведёт другой процесс (воркер или CLI) — сообщение и код 1 без трассировки."""
    try:
        yield
    except BuildInProgressError as exc:
        typer.echo(f"{exc}; повторите после её окончания.", err=True)
        raise typer.Exit(1) from exc


@ingest_app.command("fetch-rib")
def fetch_rib(collector: list[str] = _COLLECTOR_OPTION) -> None:
    """Скачивает последние RIB-дампы коллекторов в MRT-кеш."""
    for rib in fetch_latest_ribs(collector, get_settings().mrt_cache_dir):
        state = "из кеша" if rib.reused else f"скачан за {rib.seconds:.0f} с"
        typer.echo(
            f"{rib.collector:18} {rib.slot:%Y-%m-%d %H:%M} UTC "
            f"{rib.size_bytes / 1e6:8.1f} МБ  {state}  {rib.path}"
        )


@ingest_app.command("select-sessions")
def select_sessions(
    collector: list[str] = _COLLECTOR_OPTION,
    v4: int = typer.Option(20, help="Сколько сессий IPv4 отобрать."),
    v6: int = typer.Option(10, help="Сколько сессий IPv6 отобрать."),
    ratio: float = typer.Option(0.9, help="Порог full-feed: доля от наибольшей таблицы."),
    refresh: bool = typer.Option(
        False, help="Скачать свежие дампы и пересчитать статистику вместо кеша."
    ),
) -> None:
    """Считает сессии по последним дампам и отбирает набор путей.

    Дампы и статистика берутся из кеша (``--refresh`` — заново). Пишет
    ``<data>/peer_stats/<коллектор>.<время>.json`` и ``<data>/sessions.json``.
    """
    settings = get_settings()
    stats_dir = settings.data_dir / "peer_stats"
    stats_dir.mkdir(parents=True, exist_ok=True)
    all_stats: list[PeerStats] = []
    for rib in latest_ribs(collector, settings.mrt_cache_dir, refresh=refresh):
        out = stats_dir / f"{rib.collector}.{rib.slot:%Y%m%d.%H%M}.json"
        started = time.monotonic()
        if out.exists() and not refresh:
            stats = _PEER_STATS.validate_json(out.read_bytes())
            source = "из кеша"
        else:
            stats = collector_peer_stats(rib)
            out.write_bytes(_PEER_STATS.dump_json(stats, indent=2))
            source = f"разбор {time.monotonic() - started:.0f} с"
        v4_n = sum(1 for s in stats if s.afi == 4)
        rows = sum(s.prefixes for s in stats)
        typer.echo(
            f"{rib.collector:18} {rib.slot:%Y-%m-%d %H:%M} сессий: IPv4 {v4_n}, "
            f"IPv6 {len(stats) - v4_n}; строк RIB {rows:,}; {source}"
        )
        all_stats.extend(stats)

    selection = select_path_sessions(all_stats, v4, v6, ratio)
    sessions_file = settings.data_dir / "sessions.json"
    sessions_file.write_text(selection.model_dump_json(indent=2), encoding="utf-8")
    for r in selection.afi:
        typer.echo(
            f"IPv{r.afi}: сессий {r.sessions_total}, наибольшая таблица {r.max_prefixes:,}, "
            f"порог full-feed {r.full_feed_threshold:,} → full-feed {r.full_feed}, "
            f"разных AS {r.distinct_asns}, отобрано {r.selected} из {r.requested}"
        )
    for s in selection.sessions:
        typer.echo(
            f"  IPv{s.afi} {s.collector:14} AS{s.peer_asn:<10} {s.peer_ip:40} {s.prefixes:>10,}"
        )
    typer.echo(f"Набор путей: {sessions_file}; пик памяти процесса {_peak_rss_mb():.0f} МБ")


@ingest_app.command("prune-cache")
def prune_cache(
    max_age_hours: float = typer.Option(72.0, help="Удалять файлы старше, часов."),
) -> None:
    """Удаляет из MRT-кеша старые дампы (по умолчанию старше 72 ч)."""
    removed = prune_mrt_cache(get_settings().mrt_cache_dir, max_age_hours)
    freed = sum(size for _, size in removed)
    typer.echo(f"Удалено файлов: {len(removed)} ({freed / 1e6:.1f} МБ)")


@ingest_app.command("build-rib")
def build_rib_cmd(
    sessions: Path | None = typer.Option(
        None, help="Файл набора путей (по умолчанию <data>/sessions.json)."
    ),
    refresh: bool = typer.Option(
        False, help="Скачать свежие дампы из архивов вместо последних в кеше."
    ),
) -> None:
    """Собирает и публикует версию RIB-вида по набору путей (шаг 0.3)."""
    settings = get_settings()
    sessions_file = sessions or settings.data_dir / "sessions.json"
    with _one_build_at_a_time():
        report = build_rib(
            psycopg_conninfo(settings), sessions_file, settings.mrt_cache_dir, refresh=refresh
        )
    typer.echo(
        f"Версия v{report.table_suffix} опубликована (dataset_version {report.dataset_version_id}, "
        f"release {report.release_id})\n"
        f"  строк {report.row_count:,}, отброшено {report.discarded_rows:,}, "
        f"путей {report.path_count:,}, префиксов {report.prefix_count:,}, "
        f"сессий {report.peer_count}\n"
        f"  загрузка {report.seconds_load:.0f} с, индексы и ANALYZE {report.seconds_index:.0f} с, "
        f"всего {report.seconds_total:.0f} с\n"
        f"  размер версии {report.bytes_total / 2**30:.2f} ГБ; "
        f"пик памяти процесса {_peak_rss_mb():.0f} МБ"
    )
    if report.origins:
        _echo_origins(report.origins)


@ingest_app.command("build-origins")
def build_origins_cmd() -> None:
    """Интервалы prefix → origin по текущей версии RIB-вида (догрузка, 06 §8.2)."""
    with _one_build_at_a_time():
        report = refresh_current_prefix_origin(psycopg_conninfo(get_settings()))
    _echo_origins(report)


def _echo_origins(report: OriginReport) -> None:
    typer.echo(
        f"  prefix_origin: пар {report.pairs:,}; открыто {report.opened:,}, "
        f"закрыто {report.closed:,}, без изменений {report.kept:,}"
    )


@ingest_app.command("build-topology")
def build_topology_cmd(
    collector: list[str] = _COLLECTOR_OPTION,
    refresh: bool = typer.Option(False, help="Скачать свежие дампы вместо последних в кеше."),
) -> None:
    """Собирает топологический набор: соседство AS по всем сессиям коллекторов (08 §5.5)."""
    settings = get_settings()
    with _one_build_at_a_time():
        r = build_topology(
            psycopg_conninfo(settings), collector, settings.mrt_cache_dir, refresh=refresh
        )
    typer.echo(
        f"Топология опубликована (dataset_version {r.dataset_version_id}, release {r.release_id})\n"
        f"  сессий {r.sessions}, строк {r.rows:,}, уникальных путей {r.paths:,}, "
        f"отброшено {r.discarded:,}\n"
        f"  рёбер {r.edges_seen:,}, выше порога видимости {r.edges_kept:,}; AS {r.as_count:,}\n"
        f"  разбор {r.seconds_parse:.0f} с, публикация {r.seconds_publish:.0f} с; "
        f"пик памяти процесса {_peak_rss_mb():.0f} МБ"
    )


@ingest_app.command("reference")
def reference_cmd(
    refresh: bool = typer.Option(False, help="Скачать свежие файлы вместо последних в кеше."),
) -> None:
    """Загружает справочники: реестр AS (iptoasn) и гео по IP (DB-IP Lite)."""
    settings = get_settings()
    for r in load_reference_data(
        psycopg_conninfo(settings), settings.data_dir / "ref", refresh=refresh
    ):
        typer.echo(
            f"{r.source:10} {r.version:28} строк {r.rows:>10,}  {r.seconds:5.0f} с  {r.path}"
        )


@ingest_app.command("geonames")
def geonames_cmd(
    refresh: bool = typer.Option(False, help="Скачать свежую выгрузку вместо последней в кеше."),
) -> None:
    """Загружает страны и города GeoNames в каталог (~250 МБ файлов, русские имена)."""
    settings = get_settings()
    r = load_geonames_data(psycopg_conninfo(settings), settings.data_dir / "ref", refresh)
    tiers = ", ".join(f"{tier} {n:,}" for tier, n in r.catalog.cities.items())
    typer.echo(
        f"{r.version}: стран {r.catalog.countries}, городов {tiers}; "
        f"русских имён {r.names_ru:,}; {r.seconds:.0f} с  {r.folder}"
    )


@ingest_app.command("ixf")
def ixf_cmd() -> None:
    """Загружает экспорты IX-F из allowlist (03 §6.2): IXP, LAN-префиксы, участники."""
    r = load_ixf(psycopg_conninfo(get_settings()))
    if not r.loaded and not r.failed:
        typer.echo("Allowlist IX-F пуст: IXP не загружаются, пока владелец не утвердит список.")
    for x in r.loaded:
        typer.echo(
            f"{x.export_key:12} IXP {x.ixps} (с позицией {x.positioned}), префиксов {x.prefixes}, "
            f"адресов {x.members}, route server'ов {x.route_servers}"
        )
        for ixf_id, cities in x.unmatched.items():
            typer.echo(f"  ixf_{ixf_id}: города без пары в GeoNames: {', '.join(cities)}")
    for key, reason in r.failed:
        typer.echo(f"{key:12} не загружен: {reason}", err=True)
    if r.removed:
        typer.echo(f"Удалено IXP вне allowlist: {r.removed}")


@ingest_app.command("cables")
def cables_cmd() -> None:
    """Каталог подводных кабелей NetScope из файлов пакета (без сети); затем tiles publish."""
    r = load_cables(psycopg_conninfo(get_settings()))
    typer.echo(f"{r.version}: кабелей {r.cables}, точек высадки {r.landings}")


@ingest_app.command("osm-telecom")
def osm_telecom_cmd() -> None:
    """Выборка OSM: ЦОД и станции высадки кабелей (Overpass, ~2 мин; раз в месяц или реже).

    Публичный Overpass рассчитан на запуск человеком: команду запускаете вы, воркер — нет.
    После выборки — ``netscope tiles publish``.
    """
    r = load_osm(psycopg_conninfo(get_settings()))
    typer.echo(
        f"{r.version}: ЦОД {r.counts['data_center']:,}, станций высадки "
        f"{r.counts['cable_landing_station']}; попыток {r.attempts}, {r.seconds:.0f} с"
    )


@ingest_app.command("basemap")
def basemap_cmd(
    max_zoom: int | None = typer.Option(
        None,
        "--max-zoom",
        min=0,
        max=12,
        help="Верхний zoom выборки (по умолчанию NETSCOPE_BASEMAP_MAX_ZOOM, 7: качает ≈ 191 МБ).",
    ),
) -> None:
    """Выборка последней сборки подложки Protomaps до zoom (D-08); публикация — tiles publish."""
    settings = get_settings()
    report = fetch_basemap(
        psycopg_conninfo(settings), settings.tiles_dir, max_zoom or settings.basemap_max_zoom
    )
    state = "уже была" if report.reused else f"скачана за {report.seconds:.0f} с"
    typer.echo(
        f"Protomaps {report.version_label} (схема {report.build.schema_version}): "
        f"{report.size_bytes / 1e6:.0f} МБ, {state}  {report.path}"
    )


@ingest_app.command("imagery")
def imagery_cmd() -> None:
    """Снимок Земли NASA Blue Marble (26 МБ) в тайлы карты; один раз, затем tiles publish."""
    settings = get_settings()
    report = fetch_imagery(
        psycopg_conninfo(settings), settings.data_dir / "ref", settings.tiles_dir
    )
    state = "уже были" if report.reused else f"собраны за {report.seconds:.0f} с"
    typer.echo(
        f"Blue Marble {report.version_label}: {report.size_bytes / 1e6:.0f} МБ, {state}; "
        f"пик памяти {_peak_rss_mb():.0f} МБ  {report.path}"
    )


def _peak_rss_mb() -> float:
    """Пик резидентной памяти процесса, МБ (Linux: ru_maxrss в КБ)."""
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
