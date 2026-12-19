"""Сборщик срабатываний лицензионной политики за запрос (07 §8.1–8.2).

Отдельный модуль без зависимостей от ошибок и политики: отметку ставят и правила
``policy``, и перевод доменных ошибок (``errors``), а они импортируют друг друга.
Сборщик — ``ContextVar``: функции политики вызываются из презентеров, и протаскивать его
через все сигнатуры не нужно. После ответа отметки пишет ``audit.py``.
"""

from contextvars import ContextVar
from typing import Literal

from netscope.sources.public import SourceId

# RIB-вид собран из обоих проектов вместе: отдельного значения «только RIS» у него нет.
ROUTING_SOURCES = frozenset({SourceId.RIPE_RIS, SourceId.ROUTEVIEWS})

PolicyEffect = Literal["field_hidden", "not_found", "result_hidden", "variant_hidden"]
PolicyHit = tuple[PolicyEffect, tuple[str, ...]]
_HITS: ContextVar[set[PolicyHit] | None] = ContextVar("policy_hits", default=None)


def collect_withheld() -> set[PolicyHit]:
    """Начинает сбор срабатываний политики для текущего запроса и возвращает сборщик.

    Сборщик — изменяемое множество: дочерние задачи (``call_next`` middleware, потоки
    синхронных зависимостей) получают копию контекста с тем же объектом.
    """
    hits: set[PolicyHit] = set()
    _HITS.set(hits)
    return hits


def note_withheld(effect: PolicyEffect, sources: set[SourceId] | frozenset[SourceId]) -> None:
    """Отмечает срабатывание политики; вне запроса (CLI, тесты презентеров) — ничего."""
    hits = _HITS.get()
    if hits is not None and sources:
        hits.add((effect, tuple(sorted(s.value for s in sources))))
