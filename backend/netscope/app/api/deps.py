"""Зависимости FastAPI слоя приложения.

Соединение с БД берётся из пула процесса (``app.state.pool``) на время запроса и
возвращается в него после ответа. Модули получают соединение от роутера и сами его не
открывают (ADF R5).
"""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request

from netscope.common.db import AsyncConn, ConnectionPool


async def db_connection(request: Request) -> AsyncIterator[AsyncConn]:
    """Соединение из пула процесса (autocommit); нет свободного — ``PoolTimeout`` → 503."""
    pool: ConnectionPool = request.app.state.pool
    async with pool.connection() as conn:
        yield conn


DbConn = Annotated[AsyncConn, Depends(db_connection)]
