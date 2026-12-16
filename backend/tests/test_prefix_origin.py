"""Интервалы prefix → origin (06 §8.2) и LPM для карточек (07 §11.4)."""

from collections.abc import Iterable, Sequence
from datetime import timedelta

import psycopg
import pytest
from test_api_routes import INPUTS, ROWS, SESSIONS, T0

from netscope.routing.public import (
    RawRibRow,
    RibInput,
    as_prefix_stats,
    as_prefixes,
    build_rib_version,
    lpm,
)

T1 = T0 + timedelta(hours=8)
# Вторая версия: у 9.9.9.0/24 остался один origin, появился 1.1.1.0/24.
ROWS_T1: dict[str, list[RawRibRow]] = {
    "rrc00": [
        ("10.0.0.1", "8.8.8.0/24", "100 3356 15169", T1.timestamp()),
        ("10.0.0.1", "9.9.9.0/24", "100 3356 19281", T1.timestamp()),
        ("10.0.0.1", "1.1.1.0/24", "100 13335", T1.timestamp()),
    ],
    "route-views2": [("10.0.0.2", "8.0.0.0/9", "200 3356", T1.timestamp())],
}


def _rows_t0(inp: RibInput) -> Iterable[Sequence[RawRibRow]]:
    return [ROWS[inp.collector]]


def _rows_t1(inp: RibInput) -> Iterable[Sequence[RawRibRow]]:
    return [ROWS_T1[inp.collector]]


def _inputs(when: object) -> list[RibInput]:
    return [RibInput(i.collector, i.source, i.file_name, when) for i in INPUTS]  # type: ignore[arg-type]


@pytest.mark.integration
def test_build_writes_origins_and_lpm(migrated_db: str) -> None:
    """Сборка версии пишет интервалы origin; LPM берёт самый специфичный префикс, MOAS — все."""
    report = build_rib_version(migrated_db, SESSIONS, INPUTS, _rows_t0, T0)
    assert report.origins is not None
    assert (report.origins.pairs, report.origins.opened) == (4, 4)
    with psycopg.connect(migrated_db) as conn:
        google = lpm(conn, "8.8.8.8")
        assert google is not None and google.prefix == "8.8.8.0/24"
        assert [o.asn for o in google.origins] == [15169]
        covering = lpm(conn, "8.1.2.3")
        assert covering is not None and covering.prefix == "8.0.0.0/9"
        moas = lpm(conn, "9.9.9.9")
        assert moas is not None and sorted(o.asn for o in moas.origins) == [19281, 19282]
        assert lpm(conn, "203.0.113.1") is None
        assert as_prefix_stats(conn, 3356) == (1, 0, 1)
        assert as_prefixes(conn, 3356, 10, 0) == [("8.0.0.0/9", 1, 1)]


@pytest.mark.integration
def test_next_version_closes_and_opens_intervals(migrated_db: str) -> None:
    """Новая версия: исчезнувший origin закрывается, новый открывается, остальные сохраняются."""
    build_rib_version(migrated_db, SESSIONS, INPUTS, _rows_t0, T0)
    report = build_rib_version(migrated_db, SESSIONS, _inputs(T1), _rows_t1, T1)
    assert report.origins is not None
    assert (report.origins.opened, report.origins.closed, report.origins.kept) == (1, 1, 3)
    with psycopg.connect(migrated_db) as conn:
        moas = lpm(conn, "9.9.9.9")
        assert moas is not None and [o.asn for o in moas.origins] == [19281]
        closed = conn.execute(
            "SELECT upper(valid) FROM routing.prefix_origin WHERE origin_asn = 19282"
        ).fetchone()
        assert closed is not None and closed[0] == T1


@pytest.mark.integration
def test_rebuild_at_same_moment_is_idempotent(migrated_db: str) -> None:
    """Пересборка на тот же момент данных не создаёт пустых интервалов."""
    build_rib_version(migrated_db, SESSIONS, INPUTS, _rows_t0, T0)
    report = build_rib_version(migrated_db, SESSIONS, INPUTS, _rows_t0, T0 + timedelta(minutes=5))
    assert report.origins is not None
    assert (report.origins.opened, report.origins.closed, report.origins.kept) == (0, 0, 4)
