"""Слой лимитов L1 в API (11 §8.1, 07 §7.1, 16 §7): потолок одновременных расчётов.

Класс ``route`` — расчёт маршрутов и сравнения (P0 по 16 §7): маршрут занимает одну
единицу, сравнение из ``n`` маршрутов — ``n``. Свободных нет — ``503
SERVICE_UNAVAILABLE`` и ``Retry-After`` (07 §7.1: при насыщении L1 отвечает 503).
Единицы занимаются после проверки ``304``: подтверждение кеша расчёта не требует.

Слой L0 — правило Cloudflare (``docs/runbooks/cloudflare.md``); L2 нет (17 §4).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Request

from netscope.app.api.errors import ApiError, TransportCode
from netscope.edge.public import ConcurrencyLimiter, LimitExceededError

ROUTE_CLASS = "route"


def route_limiter(capacity: int) -> ConcurrencyLimiter:
    """Лимитер класса ``route`` процесса ``api``."""
    return ConcurrencyLimiter(ROUTE_CLASS, capacity)


@asynccontextmanager
async def route_slots(request: Request, units: int = 1) -> AsyncIterator[None]:
    """Единицы класса ``route`` на время расчёта; нет свободных — ``ApiError`` 503.

    Raises:
        ApiError: ``503 SERVICE_UNAVAILABLE`` с ``Retry-After``.
    """
    limiter: ConcurrencyLimiter = request.app.state.route_limiter
    try:
        taken = limiter.try_acquire(units)
    except LimitExceededError as exc:
        raise ApiError(
            503,
            TransportCode.SERVICE_UNAVAILABLE,
            "Service is busy",
            "Too many route computations in progress; retry shortly.",
            retry_after=exc.retry_after_s,
        ) from exc
    try:
        yield
    finally:
        limiter.release(taken)
