"""Подключение к PostgreSQL: SQLAlchemy 2 (async) поверх psycopg 3.

Один драйвер на всё приложение (D-03): procrastinate ставит задачи в той же
транзакции только через psycopg-соединения.
"""

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from netscope.common.config import Settings

_POSTGIS_VERSION_SQL = text("SELECT extversion FROM pg_extension WHERE extname = 'postgis'")


def create_engine(settings: Settings) -> AsyncEngine:
    """Создаёт async-движок SQLAlchemy по настройкам процесса.

    Соединения проверяются перед выдачей из пула (``pool_pre_ping``), чтобы
    перезапуск PostgreSQL не превращался в ошибки запросов.
    """
    return create_async_engine(
        str(settings.database_url),
        pool_pre_ping=True,
        connect_args={"connect_timeout": settings.db_connect_timeout_s},
    )


@dataclass(frozen=True, slots=True)
class DatabaseInfo:
    """Версии сервера БД и PostGIS — для диагностики окружения."""

    server_version: str
    postgis_version: str | None


async def probe_database(engine: AsyncEngine) -> DatabaseInfo:
    """Проверяет связь с БД и возвращает версии PostgreSQL и PostGIS.

    Исключения драйвера не перехватываются: решение о статусе принимает вызывающий.
    """
    async with engine.connect() as conn:
        server = (await conn.execute(text("SHOW server_version"))).scalar_one()
        postgis = (await conn.execute(_POSTGIS_VERSION_SQL)).scalar_one_or_none()
    return DatabaseInfo(
        server_version=str(server),
        postgis_version=None if postgis is None else str(postgis),
    )
