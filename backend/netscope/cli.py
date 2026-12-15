"""CLI ``netscope`` — точки входа одного образа (05 §4.5).

Команды добавляются по мере шагов плана: загрузки данных и запрос маршрута
появятся на шаге 0, воркеры — вместе с задачами procrastinate.
"""

import asyncio
import resource
import time

import typer
import uvicorn
from pydantic import TypeAdapter

from netscope import __version__
from netscope.common.config import get_settings
from netscope.common.db import DatabaseInfo, create_engine, probe_database
from netscope.ingest.public import (
    PeerStats,
    collector_peer_stats,
    fetch_latest_ribs,
    prune_mrt_cache,
    select_path_sessions,
)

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


async def _probe() -> DatabaseInfo:
    """Открывает движок, проверяет БД и закрывает соединения."""
    engine = create_engine(get_settings())
    try:
        return await probe_database(engine)
    finally:
        await engine.dispose()


# ---------- netscope ingest: загрузка данных (BC1) ----------

ingest_app = typer.Typer(
    help="Загрузка данных: RIB-дампы RIS и RouteViews, статистика сессий, набор путей.",
    no_args_is_help=True,
)
app.add_typer(ingest_app, name="ingest")

# Прототип шага 0: один коллектор RIS (multihop) и один RouteViews — оба источника.
DEFAULT_COLLECTORS = ["rrc00", "route-views2"]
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
) -> None:
    """Скачивает дампы (если их нет в кеше), считает сессии и отбирает набор путей.

    Пишет ``<data>/peer_stats/<коллектор>.<время>.json`` и ``<data>/sessions.json``.
    """
    settings = get_settings()
    stats_dir = settings.data_dir / "peer_stats"
    stats_dir.mkdir(parents=True, exist_ok=True)
    all_stats: list[PeerStats] = []
    for rib in fetch_latest_ribs(collector, settings.mrt_cache_dir):
        started = time.monotonic()
        stats = collector_peer_stats(rib)
        elapsed = time.monotonic() - started
        out = stats_dir / f"{rib.collector}.{rib.slot:%Y%m%d.%H%M}.json"
        out.write_bytes(_PEER_STATS.dump_json(stats, indent=2))
        v4_n = sum(1 for s in stats if s.afi == 4)
        rows = sum(s.prefixes for s in stats)
        typer.echo(
            f"{rib.collector:18} сессий: IPv4 {v4_n}, IPv6 {len(stats) - v4_n}; "
            f"строк RIB {rows:,}; разбор {elapsed:.0f} с"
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


def _peak_rss_mb() -> float:
    """Пик резидентной памяти процесса, МБ (Linux: ru_maxrss в КБ)."""
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
