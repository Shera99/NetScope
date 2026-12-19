"""Зависимости FastAPI слоя приложения.

- ``DbConn`` — соединение из пула процесса (``app.state.pool``) на время запроса; модули
  получают его от роутера и сами соединений не открывают (ADF R5);
- ``Withheld`` — наборы с приостановленным или отозванным разрешением на этот запрос
  (fail-closed, ``app/api/policy.py``);
- ``require_app_origin`` — защита анонимного POST от запросов с чужих страниц (07 §5.3).
"""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request

from netscope.app.api.errors import ApiError, TransportCode
from netscope.common.db import AsyncConn, ConnectionPool
from netscope.sources.public import SourceId, withheld_sources


async def db_connection(request: Request) -> AsyncIterator[AsyncConn]:
    """Соединение из пула процесса (autocommit); нет свободного — ``PoolTimeout`` → 503."""
    pool: ConnectionPool = request.app.state.pool
    async with pool.connection() as conn:
        yield conn


DbConn = Annotated[AsyncConn, Depends(db_connection)]


async def withheld(request: Request, conn: DbConn) -> frozenset[SourceId]:
    """Отозванные наборы — на каждом запросе: политика применяется при чтении (07 §14).

    Остаются и в ``request.state``: их читает перевод доменных ошибок (``errors.py``).
    """
    found = await withheld_sources(conn)
    request.state.withheld = found
    return found


Withheld = Annotated[frozenset[SourceId], Depends(withheld)]


def require_app_origin(request: Request) -> None:
    """Анонимный POST (07 §5.3): чужой ``Origin`` или кросс-сайтовый запрос — 403 CSRF_FAILED.

    Без заголовка ``Origin`` запрос пришёл не из браузера: подделать его чужой страницей
    нельзя, поэтому он принимается (API-клиенты, curl).
    """
    origin = request.headers.get("origin")
    allowed = request.app.state.settings.app_origin_set
    cross_site = request.headers.get("sec-fetch-site") == "cross-site"
    if cross_site or (origin is not None and origin.rstrip("/") not in allowed):
        raise ApiError(
            403,
            TransportCode.CSRF_FAILED,
            "Forbidden origin",
            "Cross-site requests to this endpoint are not allowed.",
        )
