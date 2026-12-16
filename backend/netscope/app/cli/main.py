"""Корень CLI ``netscope`` (05 §4.5): версия, API, миграции, проверка БД и группы команд.

Группы — в соседних файлах: ``ingest`` (загрузка данных), ``routing`` (RIB-вид),
``routes`` (маршрут A→B). Воркеры появятся вместе с задачами procrastinate.
"""

import asyncio
from pathlib import Path

import typer
import uvicorn
from alembic import command as alembic_command
from alembic.config import Config as AlembicConfig

from netscope import __version__
from netscope.app.cli.ingest import ingest_app
from netscope.app.cli.routes import routes_app
from netscope.app.cli.routing import routing_app
from netscope.common.config import get_settings
from netscope.common.db import DatabaseInfo, connect, probe_database

# backend/alembic.ini — рядом с пакетом netscope (netscope/app/cli/main.py → backend/).
_ALEMBIC_INI = Path(__file__).resolve().parents[3] / "alembic.ini"

app = typer.Typer(
    help="NetScope — Interactive Internet Infrastructure & Network Route Analysis Platform.",
    no_args_is_help=True,
)
app.add_typer(ingest_app, name="ingest")
app.add_typer(routing_app, name="routing")
app.add_typer(routes_app, name="routes")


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
