"""Топологический набор: накопитель рёбер и позиций, интервалы соседства (08 §5.5)."""

from collections.abc import Sequence
from datetime import UTC, date, datetime

import psycopg
import pytest

from netscope.routing.public import (
    RawPeerPath,
    RibInput,
    RibReader,
    TopologyAccumulator,
    publish_topology,
)
from netscope.sources.public import SourceId

NOW = datetime(2026, 12, 16, 1, 0, tzinfo=UTC)
INPUTS = [RibInput("rrc00", SourceId.RIPE_RIS, "bview.20261215.1600.gz", NOW)]


def _acc(rows_by_collector: dict[str, Sequence[RawPeerPath]]) -> TopologyAccumulator:
    acc = TopologyAccumulator()
    for collector, rows in rows_by_collector.items():
        acc.add_rows(collector, [rows])
    return acc


def test_each_session_path_counted_once_and_threshold_applied() -> None:
    """Путь сессии учитывается один раз; ребро ниже порога видимости (1 сессия) отбрасывается."""
    acc = _acc(
        {
            "rrc00": [
                ("10.0.0.1", "100 3356 15169"),
                ("10.0.0.1", "100 3356 15169"),  # тот же путь у той же сессии (другой префикс)
                ("10.0.0.2", "200 3356 15169"),
                ("10.0.0.3", "300 3356 1299 3356 15169"),  # петля — не в соседство
                ("10.0.0.3", "300 64512 15169"),  # private ASN — отброшен
            ],
            "route-views2": [("10.0.0.9", "100 3356 15169")],  # та же строка, другая сессия
        }
    )
    assert (acc.paths, acc.discarded, acc.sessions) == (3, 2, 4)
    kept = {(a, b): rest for a, b, *rest in acc.kept_edges()}
    # (n_peers, n_collectors, a_left, b_left)
    assert kept[(100, 3356)] == [2, 2, 2, 0]
    assert kept[(3356, 15169)] == [3, 2, 3, 0]
    assert (200, 3356) not in kept  # одна сессия — ниже порога


def test_edge_orientation_and_positions() -> None:
    """Ориентация ребра по позиции к peer'у; транзит, origin и transit degree."""
    acc = _acc(
        {
            "rrc00": [
                ("10.0.0.1", "3356 100"),  # большая ASN слева: b_left_of_a
                ("10.0.0.2", "3356 100"),
                ("10.0.0.1", "174 3356 15169"),
                ("10.0.0.2", "6939 3356 15169"),
            ]
        }
    )
    kept = {(a, b): rest for a, b, *rest in acc.kept_edges()}
    assert kept[(100, 3356)] == [2, 1, 0, 2]
    positions = {asn: rest for asn, *rest in acc.position_rows()}
    # транзит дважды (соседи 174, 6939, 15169); в «3356 100» AS3356 — peer, не origin
    assert positions[3356] == [2, 0, 3]
    assert positions[100][:2] == [0, 2]
    assert positions[15169][:2] == [0, 2]


def _two_sessions(*paths: str) -> TopologyAccumulator:
    rows = [(ip, p) for p in paths for ip in ("10.0.0.1", "10.0.0.2")]
    return _acc({"rrc00": rows})


def _open_edges(conninfo: str) -> dict[tuple[int, int], tuple[str, int]]:
    with psycopg.connect(conninfo) as conn:
        rows = conn.execute(
            "SELECT asn_a, asn_b, valid::text, n_peers FROM routing.as_adjacency"
        ).fetchall()
    return {(a, b): (v, n) for a, b, v, n in rows}


@pytest.mark.integration
def test_intervals_open_close_update(migrated_db: str) -> None:
    """Новые рёбра открываются, исчезнувшие закрываются, сохранившиеся обновляются."""
    d1, d2 = date(2026, 12, 15), date(2026, 12, 16)
    publish_topology(migrated_db, _two_sessions("100 3356 15169", "1299 15169"), d1, NOW, INPUTS)
    day2 = _acc(
        {
            "rrc00": [
                ("10.0.0.1", "100 3356 15169"),
                ("10.0.0.2", "100 3356 15169"),
                ("10.0.0.3", "100 3356 15169"),
                ("10.0.0.1", "2914 15169"),
                ("10.0.0.2", "2914 15169"),
            ]
        }
    )
    report = publish_topology(migrated_db, day2, d2, NOW, INPUTS)
    assert report.edges_kept == 3
    edges = _open_edges(migrated_db)
    assert edges[(1299, 15169)] == ("[2026-12-15,2026-12-16)", 2)  # исчезло — закрыто
    assert edges[(2914, 15169)] == ("[2026-12-16,)", 2)  # новое — открыто
    assert edges[(100, 3356)] == ("[2026-12-15,)", 3)  # сохранилось — обновлено


@pytest.mark.integration
def test_same_day_rebuild_drops_vanished_edges(migrated_db: str) -> None:
    """Пересборка в тот же день не оставляет пустых интервалов."""
    day = date(2026, 12, 16)
    publish_topology(migrated_db, _two_sessions("100 3356", "2914 15169"), day, NOW, INPUTS)
    publish_topology(migrated_db, _two_sessions("100 3356"), day, NOW, INPUTS)
    assert set(_open_edges(migrated_db)) == {(100, 3356)}


@pytest.mark.integration
async def test_reader_uses_topology_for_upstreams_and_stubs(migrated_db: str) -> None:
    """S2 берёт upstream-кандидатов и признак stub из топологического набора."""
    # 64500 — ASN для документации и отбрасывается санитизацией; берём обычный.
    acc = _two_sessions("174 3356 200000", "6939 200000", "3356 200000")
    publish_topology(migrated_db, acc, date(2026, 12, 16), NOW, INPUTS)
    async with await psycopg.AsyncConnection.connect(migrated_db, autocommit=True) as conn:
        # Версии RIB-вида нет, поэтому читатель создаётся напрямую, без pin_rib:
        # проверяется чтение топологического набора, а не закрепление версии.
        rib = RibReader(conn, 0, 0, None, peers={}, has_topology=True)
        assert await rib.upstream_candidates(200000) == {3356: 4, 6939: 2}
        assert await rib.is_observed_transit(3356)
        assert not await rib.is_observed_transit(200000)
        assert not await rib.is_observed_transit(999)  # нет в наборе
