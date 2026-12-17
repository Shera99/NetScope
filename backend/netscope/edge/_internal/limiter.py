"""Слой лимитов L1 (11 §8.1, 07 §7.1, 16 §7): одновременные расчёты на процесс.

Расчёт маршрута занимает процессор (≈ 30 мс), и сотня одновременных запросов на
``/v1/routes`` выбирает ядра целиком (16 §5). Поэтому у класса route-вычислений есть
потолок одновременных единиц на процесс: маршрут — одна единица, сравнение из ``n``
маршрутов — ``n`` единиц (как вес GCRA ``3 + 2 × n`` в 07 §7.2), но не больше потолка.
Свободных единиц нет — запрос сразу получает отказ (``503`` + ``Retry-After``), а не
встаёт в очередь: ожидание только растянуло бы перегрузку.

Счётчик — в памяти процесса без БД: при сбое PostgreSQL он продолжает работать
(fail-open публичного чтения, 11 §8.3).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager


class LimitExceededError(Exception):
    """Свободных единиц класса нет: запрос отклоняется (слой L1)."""

    def __init__(self, limit_class: str, retry_after_s: int) -> None:
        super().__init__(f"L1 limit exceeded: {limit_class}")
        self.limit_class = limit_class
        self.retry_after_s = retry_after_s


class ConcurrencyLimiter:
    """Потолок одновременных единиц одного класса на процесс.

    Работает в одном цикле событий (процесс ``api`` — один цикл asyncio), поэтому
    блокировки не нужны: проверка и захват идут без ``await`` между ними.
    """

    def __init__(self, limit_class: str, capacity: int, retry_after_s: int = 1) -> None:
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        self.limit_class = limit_class
        self.capacity = capacity
        self.retry_after_s = retry_after_s
        self._in_use = 0

    @property
    def in_use(self) -> int:
        """Сколько единиц занято сейчас."""
        return self._in_use

    def _units(self, units: int) -> int:
        # Сравнение 8 маршрутов при потолке 7 иначе не прошло бы никогда.
        return max(1, min(units, self.capacity))

    def try_acquire(self, units: int = 1) -> int:
        """Занимает единицы; возвращает, сколько занято (для ``release``).

        Raises:
            LimitExceededError: свободных единиц не хватает.
        """
        need = self._units(units)
        if self._in_use + need > self.capacity:
            raise LimitExceededError(self.limit_class, self.retry_after_s)
        self._in_use += need
        return need

    def release(self, taken: int) -> None:
        """Возвращает единицы, занятые ``try_acquire``."""
        self._in_use = max(0, self._in_use - taken)

    @asynccontextmanager
    async def slots(self, units: int = 1) -> AsyncIterator[None]:
        """Единицы на время блока: ``async with limiter.slots(n): ...``."""
        taken = self.try_acquire(units)
        try:
            yield
        finally:
            self.release(taken)
