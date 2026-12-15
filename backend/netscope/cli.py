"""CLI ``netscope`` — точки входа одного образа (05 §4.5).

Команды добавляются по мере шагов плана: загрузки данных и запрос маршрута
появятся на шаге 0, воркеры — вместе с задачами procrastinate.
"""

import asyncio

import typer
import uvicorn

from netscope import __version__
from netscope.common.config import get_settings
from netscope.common.db import DatabaseInfo, create_engine, probe_database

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
