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

from netscope.app.api.policy_hits import PolicyHit
from netscope.common.db import ConnectionPool
from netscope.edge.public import AuditDeduper, AuditEvent, record_events

logger = logging.getLogger("netscope.api.audit")

ACTION = "license.source_not_displayable"
RULE_ID = "source_withheld"
# Запись журнала не должна задерживать освобождение воркера дольше этого.
AUDIT_TIMEOUT_S = 2.0


async def record_policy_hits(
    pool: ConnectionPool, hits: set[PolicyHit], route: str, deduper: AuditDeduper
) -> None:
    """Пишет отметки политики, кроме уже записанных в этом окне, в журнал.

    Сбой только логируется (ответ уже собран), но окно дедупликации не занимает: то же
    срабатывание запишет следующий запрос.
    """
    fresh = [hit for hit in sorted(hits) if deduper.admit((*hit, route))]
    if not fresh:
        return
    try:
        async with pool.connection(timeout=AUDIT_TIMEOUT_S) as conn:
            await record_events(conn, [_event(hit, route) for hit in fresh])
    except BaseException as exc:
        for hit in fresh:
            deduper.forget((*hit, route))
        if not isinstance(exc, (psycopg.Error, PoolTimeout, OSError)):
            raise
        logger.error(
            "audit_event не записан",
            extra={"action": "audit_write_failed", "route": route, "error": type(exc).__name__},
        )


def _event(hit: PolicyHit, route: str) -> AuditEvent:
    effect, sources = hit
    return AuditEvent(
        action=ACTION,
        decision="deny",
        rule_id=RULE_ID,
        resource_type=route,
        payload={"effect": effect, "source_set": list(sources)},
    )
