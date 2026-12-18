"""Корень CLI ``netscope`` (05 §4.5): версия, API, воркер, миграции, проверка БД и группы.

Группы — в соседних файлах: ``ingest`` (загрузка данных), ``routing`` (RIB-вид),
``routes`` (маршрут A→B), ``tiles`` (тайлы карты). Точки входа одного образа: ``netscope api``,
``netscope worker --role ingest``, ``netscope monitor``, ``netscope migrate``.
"""

import asyncio
from enum import StrEnum
from pathlib import Path

import typer
import uvicorn
from alembic import command as alembic_command
from alembic.config import Config as AlembicConfig

from netscope import __version__
from netscope.app.cli.ingest import ingest_app
from netscope.app.cli.routes import routes_app
from netscope.app.cli.routing import routing_app
from netscope.app.cli.tiles import tiles_app
from netscope.common.config import get_settings
from netscope.common.db import DatabaseInfo, connect, probe_database
from netscope.common.logging import configure_logging

# backend/alembic.ini — рядом с пакетом netscope (netscope/app/cli/main.py → backend/).
_ALEMBIC_INI = Path(__file__).resolve().parents[3] / "alembic.ini"

app = typer.Typer(
    help="NetScope — Interactive Internet Infrastructure & Network Route Analysis Platform.",
    no_args_is_help=True,
)
app.add_typer(ingest_app, name="ingest")
app.add_typer(routing_app, name="routing")
app.add_typer(routes_app, name="routes")
app.add_typer(tiles_app, name="tiles")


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
    """Запускает HTTP API (runtime-роль ``api``).

    Логи — JSON (``common/logging.py``); access-лог uvicorn выключен: он пишет IP клиента и
    строку запроса. Свою строку на запрос пишет middleware приложения (без IP и query).
    """
    configure_logging()
    uvicorn.run(
        "netscope.app.api.main:create_app",
        factory=True,
        host=host,
        port=port,
        reload=reload,
        access_log=False,
        log_config=None,
    )


class WorkerRole(StrEnum):
    """Роль воркера (10 §6.1). ``measure`` (Globalping) появится на шаге 3."""

    INGEST = "ingest"


@app.command()
def worker(
    role: WorkerRole = typer.Option(WorkerRole.INGEST, help="Роль воркера."),
) -> None:
    """Запускает воркер procrastinate (runtime-роль ``worker-ingest``, 10 §6.1).

    Загрузки по расписанию (10 §6.2), при старте — догонялка пропущенных. Остановка —
    SIGTERM или Ctrl+C: текущие задачи дорабатывают.
    """
    from netscope.app.worker.runner import run_ingest

    if role is WorkerRole.INGEST:
        asyncio.run(run_ingest(get_settings()))


@app.command()
def monitor(
    once: bool = typer.Option(
        False, "--once", help="Проверить один раз без сигналов; код выхода 1 — есть проблемы."
    ),
) -> None:
    """Запускает мониторинг: проверки сервера и данных, сигналы Healthchecks (17 §4).

    Адреса проверок — ``NETSCOPE_HEALTHCHECK_SERVER_URL`` и ``NETSCOPE_HEALTHCHECK_DATA_URL``;
    без них итог идёт только в лог.
    """
    from netscope.app.monitor.runner import check_all, run_monitor

    if not once:
        asyncio.run(run_monitor(get_settings()))
        return
    reports = asyncio.run(check_all(get_settings()))
    for report in reports:
        typer.echo(f"[{report.name}] {report.text}")
    if any(report.problems for report in reports):
        raise typer.Exit(1)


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
