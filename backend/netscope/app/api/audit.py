"""Аудит срабатываний лицензионной политики в API (07 §8.1–8.2, 11 §9.1 «Лицензии»).

Политика (``app/api/policy.py``) отмечает в сборщике запроса, что скрыла и из-за каких
наборов. После ответа middleware передаёт отметки сюда: каждая превращается в событие
``license.source_not_displayable`` и пишется в ``edge.audit_event``.

- **Дедупликация** (решение владельца 2026-12-17): одна запись на (действие, наборы,
  эндпоинт) в час на процесс — журнал хранит факт отказа, а не каждый запрос.
- **Без персональных данных:** ``resource_type`` — шаблон пути (``/v1/ips/{ip}``), объект
  не пишется — в пути и запросе бывает IP самого пользователя (CLAUDE.md, 17 §4).
- **Ошибка записи не ломает ответ.** Ответ уже собран и политика уже применена (значение
  скрыто); сбой журнала только логируется. Fail-closed по журналу нужен запуску измерений
  (11 §9.3) — это шаг 3.
"""

import logging

import psycopg
from psycopg_pool import PoolTimeout

from netscope.app.api.policy import PolicyHit
from netscope.common.db import ConnectionPool
from netscope.edge.public import AuditDeduper, AuditEvent, record_events

logger = logging.getLogger("netscope.api.audit")

ACTION = "license.source_not_displayable"
RULE_ID = "source_withheld"
# Запись журнала не должна задерживать освобождение воркера дольше этого.
AUDIT_TIMEOUT_S = 2.0


def policy_events(hits: set[PolicyHit], route: str, deduper: AuditDeduper) -> list[AuditEvent]:
    """События журнала по отметкам запроса, кроме уже записанных в этом окне."""
    events = []
    for effect, sources in sorted(hits):
        if not deduper.admit((effect, sources, route)):
            continue
        events.append(
            AuditEvent(
                action=ACTION,
                decision="deny",
                rule_id=RULE_ID,
                resource_type=route,
                payload={"effect": effect, "source_set": list(sources)},
            )
        )
    return events


async def record_policy_hits(
    pool: ConnectionPool, hits: set[PolicyHit], route: str, deduper: AuditDeduper
) -> None:
    """Пишет отметки политики в журнал; сбой только логируется (ответ уже отдан)."""
    events = policy_events(hits, route, deduper)
    if not events:
        return
    try:
        async with pool.connection(timeout=AUDIT_TIMEOUT_S) as conn:
            await record_events(conn, events)
    except (psycopg.Error, PoolTimeout, OSError) as exc:
        logger.error(
            "audit_event не записан",
            extra={"action": "audit_write_failed", "route": route, "error": type(exc).__name__},
        )
