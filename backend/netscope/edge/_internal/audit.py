"""Журнал аудита ``edge.audit_event`` (06 §12, 11 §9): запись, дедупликация, секции.

Журнал только дописывается (триггер миграции 0012). Модуль пишет события и создаёт секции
по месяцу; чтения журнала в приложении нет — его смотрит владелец (``psql``) и берёт
суточный ``pg_dump``.
"""

import time
from collections.abc import Hashable, Iterable
from dataclasses import dataclass, field
from typing import Any, Literal

from psycopg.types.json import Jsonb

from netscope.common.db import AsyncConn, fetch_one

ActorType = Literal["anonymous", "user", "api_key", "admin", "system"]
Decision = Literal["allow", "deny"]

# Секции на сколько месяцев вперёд держит суточная задача: запас на сбой воркера.
PARTITIONS_AHEAD = 2


@dataclass(frozen=True, slots=True)
class AuditEvent:
    """Событие журнала: поля ``edge.audit_event`` без ``id`` и ``ts`` (их ставит БД).

    ``ip_hmac``/``ip_prefix`` на шаге 2 не заполняются: атлас не хранит персональных
    данных (17 §4), а в ``payload`` не кладутся IP и запросы пользователей.
    """

    action: str
    actor_type: ActorType = "anonymous"
    decision: Decision | None = None
    rule_id: str | None = None
    resource_type: str | None = None
    resource_id: str | None = None
    actor_id: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)


async def record_events(conn: AsyncConn, events: Iterable[AuditEvent]) -> int:
    """Дописывает события в журнал одним оператором; возвращает число записанных строк.

    Секции нет (воркер не создавал их больше двух месяцев) — ``psycopg.Error`` уходит
    вызывающему: он решает, отказывать ли в действии (fail-closed) или только логировать.
    """
    rows = [
        (
            e.actor_type,
            e.actor_id,
            e.action,
            e.decision,
            e.rule_id,
            e.resource_type,
            e.resource_id,
            Jsonb(e.payload),
        )
        for e in events
    ]
    if not rows:
        return 0
    async with conn.cursor() as cur:
        await cur.executemany(
            """
            INSERT INTO edge.audit_event
              (actor_type, actor_id, action, decision, rule_id, resource_type, resource_id,
               payload)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            rows,
        )
    return len(rows)


async def ensure_partitions(conn: AsyncConn, months_ahead: int = PARTITIONS_AHEAD) -> int:
    """Создаёт недостающие секции журнала на текущий и ``months_ahead`` следующих месяцев.

    Returns:
        Число созданных секций (0 — все уже были).
    """
    row = await fetch_one(conn, "SELECT edge.ensure_audit_partitions(%s)", (months_ahead,))
    return int(row[0]) if row else 0


class AuditDeduper:
    """Пропускает одно событие с одним ключом за окно (решение владельца 2026-12-17).

    Пока набор данных отозван, fail-closed срабатывает на каждом запросе; журнал хранит
    сам факт отказа, а не каждый запрос: одна запись на ключ (набор, эндпоинт, действие)
    в час на процесс. Состояние — в памяти процесса: после перезапуска первая запись
    повторится, это допустимо.
    """

    def __init__(self, window_s: float = 3600.0, max_keys: int = 10_000) -> None:
        self._window_s = window_s
        self._max_keys = max_keys
        self._seen: dict[Hashable, float] = {}

    def admit(self, key: Hashable, now: float | None = None) -> bool:
        """``True`` — событие с этим ключом пора записать (и окно начинается заново)."""
        t = time.monotonic() if now is None else now
        last = self._seen.get(key)
        if last is not None and t - last < self._window_s:
            return False
        if len(self._seen) >= self._max_keys:
            self._evict(t)
        self._seen[key] = t
        return True

    def forget(self, key: Hashable) -> None:
        """Событие записать не удалось: следующее с этим ключом снова пройдёт."""
        self._seen.pop(key, None)

    def _evict(self, now: float) -> None:
        """Убирает ключи с истёкшим окном; не помогло — забывает всё (потолок памяти)."""
        self._seen = {k: v for k, v in self._seen.items() if now - v < self._window_s}
        if len(self._seen) >= self._max_keys:
            self._seen.clear()
