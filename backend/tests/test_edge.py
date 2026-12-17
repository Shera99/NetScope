"""Модуль edge: слой лимитов L1, дедупликация аудита и журнал ``edge.audit_event``.

Unit — лимитер и дедупликация без БД; интеграционные — схема журнала (06 §12): секции по
месяцу, append-only, запись событий.
"""

import asyncio

import psycopg
import pytest

from netscope.edge.public import (
    AuditDeduper,
    AuditEvent,
    ConcurrencyLimiter,
    LimitExceededError,
    ensure_partitions,
    record_events,
)

# ---------- L1 ----------


def test_limiter_rejects_when_full_and_frees_on_release() -> None:
    """Единицы занимаются до потолка; дальше — отказ с Retry-After; release освобождает."""
    lim = ConcurrencyLimiter("route", capacity=3)
    taken = lim.try_acquire(2)
    assert (taken, lim.in_use) == (2, 2)
    with pytest.raises(LimitExceededError) as exc:
        lim.try_acquire(2)
    assert (exc.value.limit_class, exc.value.retry_after_s) == ("route", 1)
    assert lim.in_use == 2  # неудачная попытка ничего не заняла
    lim.release(taken)
    assert lim.in_use == 0


def test_limiter_caps_units_at_capacity() -> None:
    """Сравнение 8 маршрутов при потолке 7 занимает 7, а не отклоняется навсегда."""
    lim = ConcurrencyLimiter("route", capacity=7)
    assert lim.try_acquire(8) == 7
    with pytest.raises(LimitExceededError):
        lim.try_acquire(1)


def test_limiter_zero_units_take_one() -> None:
    """Запрос без маршрутов всё равно занимает одну единицу."""
    lim = ConcurrencyLimiter("route", capacity=2)
    assert lim.try_acquire(0) == 1


def test_limiter_slots_release_on_error() -> None:
    """Блок ``slots`` возвращает единицы и при исключении внутри."""
    lim = ConcurrencyLimiter("route", capacity=1)

    async def run() -> None:
        with pytest.raises(RuntimeError):
            async with lim.slots():
                assert lim.in_use == 1
                raise RuntimeError("boom")

    asyncio.run(run())
    assert lim.in_use == 0


def test_limiter_needs_positive_capacity() -> None:
    with pytest.raises(ValueError):
        ConcurrencyLimiter("route", capacity=0)


# ---------- Дедупликация аудита ----------


def test_deduper_admits_once_per_window() -> None:
    """Один ключ — одна запись за окно; другой ключ — своя запись; окно истекло — снова."""
    d = AuditDeduper(window_s=3600)
    assert d.admit("k", now=0.0)
    assert not d.admit("k", now=10.0)
    assert d.admit("other", now=10.0)
    assert d.admit("k", now=3600.0)


def test_deduper_memory_is_bounded() -> None:
    """Потолок ключей: истёкшие вытесняются, иначе память очищается целиком."""
    d = AuditDeduper(window_s=100, max_keys=2)
    assert d.admit("a", now=0.0)
    assert d.admit("b", now=1.0)
    assert d.admit("c", now=200.0)  # a и b истекли и вытеснены
    assert not d.admit("c", now=201.0)
    assert d.admit("d", now=201.0)
    assert d.admit("e", now=202.0)  # c и d живы: сброс всего, e записан
    assert d.admit("c", now=203.0)


# ---------- Журнал в PostgreSQL ----------


def _partitions(conn: psycopg.Connection) -> list[str]:
    rows = conn.execute(
        """
        SELECT c.relname FROM pg_inherits i
        JOIN pg_class c ON c.oid = i.inhrelid
        WHERE i.inhparent = 'edge.audit_event'::regclass ORDER BY 1
        """
    ).fetchall()
    return [r[0] for r in rows]


@pytest.mark.integration
def test_audit_table_is_partitioned_and_logged(migrated_db: str) -> None:
    """Миграция: секции на текущий и два следующих месяца; таблица логируемая (в бэкапе)."""
    with psycopg.connect(migrated_db, autocommit=True) as conn:
        parts = _partitions(conn)
        assert len(parts) == 3
        assert all(p.startswith("audit_event_y") for p in parts)
        persistence = conn.execute(
            "SELECT relpersistence, relkind FROM pg_class WHERE oid = 'edge.audit_event'::regclass"
        ).fetchone()
        assert persistence == ("p", "p")


@pytest.mark.integration
async def test_record_events_and_partitions(migrated_db: str) -> None:
    """Запись событий; повторное создание секций ничего не меняет, запас растёт по запросу."""
    async with await psycopg.AsyncConnection.connect(migrated_db, autocommit=True) as conn:
        assert await ensure_partitions(conn) == 0
        assert await ensure_partitions(conn, months_ahead=4) == 2
        written = await record_events(
            conn,
            [
                AuditEvent(
                    action="license.source_not_displayable",
                    decision="deny",
                    rule_id="source_withheld",
                    resource_type="/v1/asns/{asn}",
                    payload={"effect": "field_hidden", "source_set": ["iptoasn"]},
                ),
                AuditEvent(action="system.check", actor_type="system"),
            ],
        )
        assert written == 2
        assert await record_events(conn, []) == 0
        cur = await conn.execute(
            "SELECT actor_type, action, decision, payload, ip_hmac "
            "FROM edge.audit_event ORDER BY id"
        )
        rows = await cur.fetchall()
    assert rows == [
        (
            "anonymous",
            "license.source_not_displayable",
            "deny",
            {"effect": "field_hidden", "source_set": ["iptoasn"]},
            None,
        ),
        ("system", "system.check", None, {}, None),
    ]


@pytest.mark.integration
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE edge.audit_event SET action = 'x'",
        "DELETE FROM edge.audit_event",
        "TRUNCATE edge.audit_event",
        "UPDATE edge.{part} SET action = 'x'",
        "DELETE FROM edge.{part}",
        "TRUNCATE edge.{part}",
    ],
)
def test_audit_is_append_only(migrated_db: str, statement: str) -> None:
    """Изменение, удаление и TRUNCATE отклоняются — и через родителя, и в секции напрямую."""
    with psycopg.connect(migrated_db, autocommit=True) as conn:
        conn.execute("INSERT INTO edge.audit_event (actor_type, action) VALUES ('system', 'probe')")
        part = _partitions(conn)[0]
        with pytest.raises(psycopg.errors.InsufficientPrivilege, match="append-only"):
            conn.execute(statement.format(part=part))
        count = conn.execute("SELECT count(*) FROM edge.audit_event").fetchone()
        assert count == (1,)


@pytest.mark.integration
def test_audit_rejects_unknown_actor(migrated_db: str) -> None:
    """``actor_type`` и ``decision`` — из закрытых списков (06 §12)."""
    with psycopg.connect(migrated_db, autocommit=True) as conn:
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute("INSERT INTO edge.audit_event (action, actor_type) VALUES ('x', 'bot')")
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(
                "INSERT INTO edge.audit_event (actor_type, action, decision) "
                "VALUES ('system', 'x', 'maybe')"
            )
