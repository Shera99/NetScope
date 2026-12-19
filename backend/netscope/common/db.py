"""Подключение к PostgreSQL: psycopg 3 — единственный драйвер и API доступа (D-03, ADF R5).

- Путь чтения ``api`` — пул ``AsyncConnectionPool`` (``create_pool``), соединения в режиме
  autocommit: транзакцию явно открывает тот, кому она нужна (``conn.transaction()``).
- Пакетная загрузка (CLI, worker-ingest) — синхронный psycopg того же драйвера (COPY).
- Модули в пути чтения соединений не открывают: соединение даёт вызывающий — пул ``api``
  через ``Depends`` или ``connect`` в CLI и инструментах.

SQLAlchemy в runtime не используется — только Alembic в миграциях.
"""

from dataclasses import dataclass
from typing import Any

from psycopg import AsyncConnection
from psycopg.abc import Params, QueryNoTemplate
from psycopg.rows import TupleRow
from psycopg_pool import AsyncConnectionPool

from netscope.common.config import Settings

type AsyncConn = AsyncConnection[Any]
type ConnectionPool = AsyncConnectionPool[AsyncConnection[TupleRow]]


def psycopg_conninfo(settings: Settings) -> str:
    """DSN для psycopg: без префикса драйвера SQLAlchemy, который нужен только Alembic."""
    return str(settings.database_url).replace("postgresql+psycopg://", "postgresql://", 1)


def create_pool(settings: Settings) -> ConnectionPool:
    """Пул соединений процесса ``api`` (ADF §1: не больше 20 на процесс).

    Пул создаётся закрытым и открывается в lifespan приложения. Соединение проверяется
    перед выдачей (``check_connection``): перезапуск PostgreSQL не превращается в ошибки
    запросов. Нет свободного соединения дольше ``db_pool_timeout_s`` — ``PoolTimeout``.
    Запрос дольше ``db_statement_timeout_ms`` отменяет сервер (``QueryCanceled`` → 503).
    """
    return AsyncConnectionPool(
        psycopg_conninfo(settings),
        kwargs={
            "autocommit": True,
            "connect_timeout": settings.db_connect_timeout_s,
            "options": f"-c statement_timeout={settings.db_statement_timeout_ms}",
        },
        min_size=settings.db_pool_min_size,
        max_size=settings.db_pool_max_size,
        timeout=settings.db_pool_timeout_s,
        check=AsyncConnectionPool.check_connection,
        name="api",
        open=False,
    )


async def connect(settings: Settings) -> AsyncConn:
    """Отдельное соединение вне пула (CLI, инструменты), autocommit; закрывает вызывающий."""
    return await AsyncConnection.connect(
        psycopg_conninfo(settings),
        autocommit=True,
        connect_timeout=settings.db_connect_timeout_s,
    )


async def fetch_all(
    conn: AsyncConn, query: QueryNoTemplate, params: Params | None = None
) -> list[Any]:
    """Все строки результата запроса."""
    cursor = await conn.execute(query, params)
    return await cursor.fetchall()


async def fetch_one(
    conn: AsyncConn, query: QueryNoTemplate, params: Params | None = None
) -> Any | None:
    """Первая строка результата или None."""
    cursor = await conn.execute(query, params)
    return await cursor.fetchone()


def required_row[T](row: T | None, what: str) -> T:
    """Возвращает строку результата или бросает ``RuntimeError``, если её нет.

    Для запросов, которые обязаны вернуть строку (``INSERT … RETURNING``, ``nextval``):
    в отличие от ``assert``, проверка не отключается флагом ``-O``.
    """
    if row is None:
        raise RuntimeError(f"Запрос не вернул строку: {what}")
    return row


@dataclass(frozen=True, slots=True)
class DatabaseInfo:
    """Версии сервера БД и PostGIS — для диагностики окружения."""

    server_version: str
    postgis_version: str | None


async def probe_database(conn: AsyncConn) -> DatabaseInfo:
    """Проверяет связь с БД и возвращает версии PostgreSQL и PostGIS.

    Исключения драйвера не перехватываются: решение о статусе принимает вызывающий.
    """
    server = await fetch_one(conn, "SHOW server_version")
    postgis = await fetch_one(conn, "SELECT extversion FROM pg_extension WHERE extname = 'postgis'")
    return DatabaseInfo(
        server_version=str(required_row(server, "SHOW server_version")[0]),
        postgis_version=None if postgis is None else str(postgis[0]),
    )
