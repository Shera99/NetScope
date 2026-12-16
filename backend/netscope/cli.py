"""CLI ``netscope`` — точки входа одного образа (05 §4.5).

Команды добавляются по мере шагов плана: загрузки данных и запрос маршрута
появятся на шаге 0, воркеры — вместе с задачами procrastinate.
"""

import asyncio
import resource
import time
from pathlib import Path

import typer
import uvicorn
from alembic import command as alembic_command
from alembic.config import Config as AlembicConfig
from pydantic import TypeAdapter

from netscope import __version__
from netscope.common.config import get_settings
from netscope.common.db import DatabaseInfo, connect, probe_database, psycopg_conninfo
from netscope.ingest.public import (
    PeerStats,
    build_rib,
    build_topology,
    collector_peer_stats,
    fetch_latest_ribs,
    latest_ribs,
    load_reference_data,
    prune_mrt_cache,
    select_path_sessions,
)
from netscope.routes.public import RouteResult, find_logical_route
from netscope.routing.public import (
    OriginReport,
    PathFlag,
    PathLookup,
    lookup_paths,
    refresh_current_prefix_origin,
)

# backend/alembic.ini — рядом с пакетом netscope.
_ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"

app = typer.Typer(
    help="NetScope — Interactive Internet Infrastructure & Network Route Analysis Platform.",
    no_args_is_help=True,
)


@app.command()
def version() -> None:
    """Печатает версию NetScope."""
    typer.echo(__version__)


@app.command()
def api(
    host: str = typer.Option("127.0.0.1", help="Адрес, на котором слушает API."),
    port: int = typer.Option(8000, help="Порт API."),
    reload: bool = typer.Option(False, help="Перезапуск при изменении кода (только dev)."),
) -> None:
    """Запускает HTTP API (runtime-роль ``api``)."""
    uvicorn.run(
        "netscope.app.api.main:create_app",
        factory=True,
        host=host,
        port=port,
        reload=reload,
    )


@app.command("db-check")
def db_check() -> None:
    """Проверяет связь с PostgreSQL и печатает версии сервера и PostGIS."""
    info = asyncio.run(_probe())
    postgis = info.postgis_version or "не установлен"
    typer.echo(f"PostgreSQL {info.server_version}; PostGIS {postgis}")


@app.command()
def migrate() -> None:
    """Применяет миграции схемы БД (``alembic upgrade head``)."""
    alembic_command.upgrade(AlembicConfig(str(_ALEMBIC_INI)), "head")
    typer.echo("Миграции применены")


async def _probe() -> DatabaseInfo:
    """Открывает соединение, проверяет БД и закрывает его."""
    async with await connect(get_settings()) as conn:
        return await probe_database(conn)


# ---------- netscope ingest: загрузка данных (BC1) ----------

ingest_app = typer.Typer(
    help="Загрузка данных: RIB-дампы RIS и RouteViews, статистика сессий, набор путей.",
    no_args_is_help=True,
)
app.add_typer(ingest_app, name="ingest")

# Коллекторы по умолчанию: RIS multihop (rrc00) и RouteViews для IPv4 и IPv6, плюс
# региональные коллекторы RIS — разнообразие точек наблюдения поднимает охват S0–S3
# (research/step0-measurements §7): Токио, Нью-Йорк, Пало-Альто, Сан-Паулу,
# Йоханнесбург, Сингапур, Монтевидео, Дубай.
DEFAULT_COLLECTORS = [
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
]
_COLLECTOR_OPTION = typer.Option(
    DEFAULT_COLLECTORS, "--collector", "-c", help="Коллектор: rrcNN (RIS) или route-views* ."
)
_PEER_STATS = TypeAdapter(list[PeerStats])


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


# ---------- netscope routing: запросы к RIB-виду (BC3) ----------

routing_app = typer.Typer(
    help="Запросы к RIB-виду: наблюдаемые пути к адресу.", no_args_is_help=True
)
app.add_typer(routing_app, name="routing")


@routing_app.command("lookup")
def lookup(target: str = typer.Argument(..., help="IP-адрес или префикс B.")) -> None:
    """Показывает наблюдаемые пути всех сессий набора путей к адресу B (08 §5.4)."""
    result = asyncio.run(_lookup(target))
    typer.echo(
        f"B = {result.target}; версия v{result.table_suffix}; "
        f"покрывающие префиксы: {', '.join(result.covering_prefixes) or 'нет'}; "
        f"путей {len(result.paths)}; БД {result.seconds_db * 1000:.1f} мс"
    )
    for p in sorted(result.paths, key=lambda x: (x.afi, x.collector, x.peer_asn)):
        marks = ",".join(f.name.lower() for f in PathFlag if f in p.flags and f.name)
        path = " ".join(map(str, p.asns)) + (
            f" {{{','.join(map(str, p.as_set))}}}" if p.as_set else ""
        )
        typer.echo(
            f"  {p.collector:13} AS{p.peer_asn:<8} {p.prefix:20} {path}"
            + (f"  [{marks}]" if marks else "")
        )


# ---------- netscope routes: маршруты A→B (BC6) ----------

routes_app = typer.Typer(
    help="Маршруты A→B: логический путь с подстановкой S0–S4.", no_args_is_help=True
)
app.add_typer(routes_app, name="routes")


@routes_app.command("path")
def route_path(
    source: str = typer.Argument(..., help="Точка A: IP, префикс или ASN (AS15169)."),
    destination: str = typer.Argument(..., help="Точка B: IP или префикс."),
) -> None:
    """Логический путь A→B (logical_observed): подстановка S0–S4 и достоверность."""
    result = asyncio.run(_route(source, destination))
    typer.echo(_format_route(result, source, destination))


async def _lookup(target: str) -> PathLookup:
    """Пути к B на отдельном соединении (вне пула API)."""
    async with await connect(get_settings()) as conn:
        return await lookup_paths(conn, target)


async def _route(source: str, destination: str) -> RouteResult:
    """Маршрут A→B на отдельном соединении (вне пула API)."""
    async with await connect(get_settings()) as conn:
        return await find_logical_route(conn, source, destination)


def _format_route(r: RouteResult, source: str, destination: str) -> str:
    """Текстовое представление маршрута для консоли (ввод — если точка не разрешена)."""
    age = (
        f"данные на {r.data_as_of:%Y-%m-%d %H:%M} UTC"
        if r.data_as_of
        else "возраст данных неизвестен"
    )
    src = f"{r.source.requested} → {r.source.effective}" if r.source else source
    dst = f"{r.destination.requested} → {r.destination.effective}" if r.destination else destination
    lines = [f"A: {src}   B: {dst}   ({r.kind}; {age}; БД {r.seconds_db * 1000:.1f} мс)"]
    if r.status == "unavailable":
        lines.append(f"Недоступно: {r.reason_code} — {r.message}")
        return "\n".join(lines)
    if r.substitution:
        s = r.substitution
        via = ", ".join(f"AS{a}" for a in s.via_asns) or "—"
        lines.append(f"Подстановка: {s.level} {s.method}; наблюдение через {via}")
        if s.banner:
            lines.append(f"  ⚠ {s.banner}")
    if r.confidence and r.representativeness:
        c, rep = r.confidence, r.representativeness
        cap = rep.cap.label if rep.cap is not None else "нет"
        basis = ", ".join(f"{b.code}({b.effect})" for b in c.basis) or "—"
        lines.append(
            f"Достоверность: {c.level.label} (наблюдение {c.observation_level.label}, "
            f"потолок репрезентативности {cap}); основания: {basis}"
        )
    for i, v in enumerate(r.variants, 1):
        chain = " → ".join(_as_label(a, r.as_names) for a in v.as_chain)
        if v.attachment:
            chain = f"{_as_label(v.attachment[0], r.as_names)} ⇢ {chain}"
        if v.vantages:
            seen = f"видели {v.support}: {', '.join(v.vantages[:3])}"
        elif v.support:
            seen = f"общий хвост у {v.support} peer'ов"
        else:
            seen = "A и B в одной AS: межсетевого пути нет"
        lines.append(f"  {i}. {chain}   [{v.prefix}; {seen}]")
    if r.message:
        lines.append(f"  ({r.message})")
    return "\n".join(lines)


def _as_label(asn: int, names: dict[int, str]) -> str:
    """``AS15169 (GOOGLE)`` — короткий идентификатор: первое слово описания iptoasn."""
    name = (names.get(asn) or "").split()
    return f"AS{asn} ({name[0][:24]})" if name else f"AS{asn}"


def _peak_rss_mb() -> float:
    """Пик резидентной памяти процесса, МБ (Linux: ru_maxrss в КБ)."""
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
