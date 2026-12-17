"""Публичный интерфейс модуля ``edge`` (BC11, 05 §4.5): аудит и лимиты.

Шаг 2 (17 §5, решение владельца 2026-12-17):

- журнал ``edge.audit_event`` — append-only, секции по месяцу (06 §12, 11 §9);
  запись — ``record_events``, секции — ``ensure_partitions`` (суточная задача воркера),
  повторяющиеся события — через ``AuditDeduper``;
- слой лимитов L1 — ``ConcurrencyLimiter`` (11 §8.1, 16 §7). Слой L0 — правило Cloudflare
  (runbook ``docs/runbooks/cloudflare.md``); L2 (GCRA в PG) — позже, с аккаунтами.

Модуль не знает об HTTP: отказ лимита — ``LimitExceededError``, перевод в ``503`` —
дело ``app/api``.
"""

from netscope.edge._internal.audit import (
    PARTITIONS_AHEAD,
    ActorType,
    AuditDeduper,
    AuditEvent,
    Decision,
    ensure_partitions,
    record_events,
)
from netscope.edge._internal.limiter import ConcurrencyLimiter, LimitExceededError

__all__ = [
    "PARTITIONS_AHEAD",
    "ActorType",
    "AuditDeduper",
    "AuditEvent",
    "ConcurrencyLimiter",
    "Decision",
    "LimitExceededError",
    "ensure_partitions",
    "record_events",
]
