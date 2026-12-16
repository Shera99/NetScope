"""Топологический набор: соседство AS и позиции AS по всем сессиям коллекторов (08 §5.5).

``update_adjacency``:

- каждый путь каждой сессии учитывается один раз: маска сессий по хешу сырой
  строки пути (сессии одной AS дают одинаковые строки — маска их различает);
- путь санитизируется (08 §5.3); пути с подозрением на poisoning в соседство не идут;
- ребро (a, b) хранится канонически (a < b), ``position_stats`` — сколько раз a и
  сколько раз b стояли ближе к peer'у;
- порог видимости — ребро видят не меньше ``MIN_EDGE_PEERS`` сессий. Вторая часть
  правила 08 §5.3 («или держится ≥ N суток») — после калибровки N в SP-03;
- позиции AS: наблюдения на транзитной позиции (между peer'ом и origin), как origin,
  transit degree — число разных соседей там, где AS транзит (AS-Rank).

Публикация пишет интервалы ``routing.as_adjacency`` (разрешение — сутки): новые
рёбра открываются, исчезнувшие закрываются, сохранившиеся обновляются; затем
текущие позиции AS и выпуск ``data_release`` с новым ``graph_version`` (06 §5.4).
"""

import time
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from itertools import pairwise
from typing import Any

import psycopg
from psycopg import Connection, sql

from netscope.routing._internal.build_lock import TOPOLOGY_BUILD_LOCK, acquire_build_lock
from netscope.routing._internal.rib_store import RibInput
from netscope.routing._internal.sanitize import PathFlag, sanitize_path
from netscope.sources.public import (
    SourceId,
    archive_version_label,
    insert_data_release,
    link_inputs,
    set_dataset_status,
    sync_registry,
    upsert_dataset_version,
)

# Порог видимости ребра: столько разных сессий должны его видеть (08 §5.3).
MIN_EDGE_PEERS = 2

# (peer_ip, as_path) — проекция строки MRT для топологического набора.
RawPeerPath = tuple[str, str | None]


@dataclass(slots=True)
class _Edge:
    peers: int = 0  # битовая маска сессий
    a_left: int = 0  # наблюдений, где asn_a ближе к peer'у
    b_left: int = 0


@dataclass(slots=True)
class _Position:
    n_transit: int = 0
    n_origin: int = 0
    neighbors: set[int] = field(default_factory=set)


@dataclass(frozen=True, slots=True)
class TopologyReport:
    """Итог сборки и публикации топологического набора."""

    dataset_version_id: int
    release_id: int | None
    sessions: int
    rows: int
    paths: int
    discarded: int
    edges_seen: int
    edges_kept: int
    as_count: int
    seconds_parse: float
    seconds_publish: float


class TopologyAccumulator:
    """Накопитель рёбер и позиций AS по строкам MRT всех сессий."""

    def __init__(self, rs_asns: frozenset[int] = frozenset()) -> None:
        # ASN route server'ов IXP (IX-F allowlist): удаляются из путей при санитизации (D-12).
        self.rs_asns = rs_asns
        self._peer_bits: dict[tuple[str, str], int] = {}
        self._collector_masks: defaultdict[str, int] = defaultdict(int)
        self._seen: dict[int, int] = {}
        self._current_collector: str | None = None
        self.edges: dict[tuple[int, int], _Edge] = {}
        self.positions: defaultdict[int, _Position] = defaultdict(_Position)
        self.rows = 0
        self.paths = 0
        self.discarded = 0
        self.seconds = 0.0

    @property
    def sessions(self) -> int:
        """Число разных сессий (коллектор, peer_ip)."""
        return len(self._peer_bits)

    def add_rows(self, collector: str, batches: Iterable[Sequence[RawPeerPath]]) -> None:
        """Учитывает строки одного коллектора."""
        started = time.monotonic()
        if collector != self._current_collector:
            # Сессия принадлежит одному коллектору, поэтому учёт «путь у сессии уже был»
            # можно сбросить: память ограничена самым большим коллектором, а не суммой.
            self._seen.clear()
            self._current_collector = collector
        for batch in batches:
            for peer_ip, raw in batch:
                self.rows += 1
                if not raw:
                    continue
                bit = self._bit(collector, peer_ip)
                key = hash(raw)
                mask = self._seen.get(key, 0)
                if mask & bit:  # этот путь у этой сессии уже учтён (другой префикс)
                    continue
                self._seen[key] = mask | bit
                self._observe(raw, bit)
        self.seconds += time.monotonic() - started

    def kept_edges(self) -> Iterable[tuple[int, int, int, int, int, int]]:
        """Рёбра выше порога видимости: (a, b, n_peers, n_collectors, a_left, b_left)."""
        masks = list(self._collector_masks.values())
        for (a, b), e in self.edges.items():
            n_peers = e.peers.bit_count()
            if n_peers < MIN_EDGE_PEERS:
                continue
            n_collectors = sum(1 for m in masks if e.peers & m)
            yield a, b, n_peers, n_collectors, e.a_left, e.b_left

    def position_rows(self) -> Iterable[tuple[int, int, int, int]]:
        """Позиции AS: (asn, n_transit, n_origin, transit_degree)."""
        for asn, p in self.positions.items():
            yield asn, p.n_transit, p.n_origin, len(p.neighbors)

    def _bit(self, collector: str, peer_ip: str) -> int:
        key = (collector, peer_ip)
        bit = self._peer_bits.get(key)
        if bit is None:
            bit = 1 << len(self._peer_bits)
            self._peer_bits[key] = bit
            self._collector_masks[collector] |= bit
        return bit

    def _observe(self, raw: str, bit: int) -> None:
        sp = sanitize_path(raw, self.rs_asns)
        if sp is None or sp.flags & PathFlag.POISONING_SUSPECT:
            self.discarded += 1
            return
        self.paths += 1
        chain = sp.dedup
        for x, y in pairwise(chain):
            key = (x, y) if x < y else (y, x)
            edge = self.edges.get(key)
            if edge is None:
                edge = self.edges[key] = _Edge()
            edge.peers |= bit
            if x < y:
                edge.a_left += 1
            else:
                edge.b_left += 1
        for i in range(1, len(chain) - 1):
            pos = self.positions[chain[i]]
            pos.n_transit += 1
            pos.neighbors.add(chain[i - 1])
            pos.neighbors.add(chain[i + 1])
        self.positions[chain[-1]].n_origin += 1


def publish_topology(
    conninfo: str,
    acc: TopologyAccumulator,
    day: date,
    now: datetime,
    inputs: Sequence[RibInput],
) -> TopologyReport:
    """Публикует топологический набор за сутки ``day``: интервалы рёбер, позиции, выпуск.

    Raises:
        BuildInProgressError: другой процесс уже публикует топологический набор.
    """
    started = time.monotonic()
    kept = list(acc.kept_edges())
    with psycopg.connect(conninfo, autocommit=True) as conn:
        acquire_build_lock(conn, TOPOLOGY_BUILD_LOCK, "топологический набор")
        with conn.transaction():
            dv_id, release_id = _publish(conn, acc, kept, day, now, inputs)
    return TopologyReport(
        dataset_version_id=dv_id,
        release_id=release_id,
        sessions=acc.sessions,
        rows=acc.rows,
        paths=acc.paths,
        discarded=acc.discarded,
        edges_seen=len(acc.edges),
        edges_kept=len(kept),
        as_count=len(acc.positions),
        seconds_parse=acc.seconds,
        seconds_publish=time.monotonic() - started,
    )


def _publish(
    conn: Connection[Any],
    acc: TopologyAccumulator,
    kept: Sequence[tuple[int, int, int, int, int, int]],
    day: date,
    now: datetime,
    inputs: Sequence[RibInput],
) -> tuple[int, int | None]:
    """Запись набора (вызывается в транзакции): версия, входы, рёбра, позиции, выпуск.

    Returns:
        ``dataset_version_id`` набора и номер выпуска данных (если он создан).
    """
    sync_registry(conn)
    dv_id = upsert_dataset_version(
        conn, SourceId.NETSCOPE_TOPOLOGY.value, f"{day:%Y-%m-%d}", now, "building"
    )
    input_ids = [
        upsert_dataset_version(
            conn,
            i.source.value,
            archive_version_label(i.collector, i.file_name),
            i.dump_time,
            "published",
        )
        for i in inputs
    ]
    link_inputs(conn, dv_id, input_ids)
    _write_edges(conn, kept, day, dv_id)
    _write_positions(conn, acc, dv_id)
    release_id = _release(conn, dv_id, inputs)
    set_dataset_status(
        conn,
        [dv_id],
        "published",
        {"edges": len(kept), "as": len(acc.positions), "paths": acc.paths},
    )
    return dv_id, release_id


# Фрагменты SQL — константы модуля (не ввод), собираются через psycopg.sql.
_STATS = sql.SQL(
    "jsonb_build_object('a_left_of_b', t.a_left, 'b_left_of_a', t.b_left, "
    "'n_peers', t.n_peers, 'n_collectors', t.n_collectors)"
)
_MATCH = sql.SQL("a.asn_a = t.asn_a AND a.asn_b = t.asn_b")
_GONE = sql.SQL(
    "NOT EXISTS (SELECT 1 FROM edge_today t WHERE a.asn_a = t.asn_a AND a.asn_b = t.asn_b)"
)


def _write_edges(
    conn: Connection[Any], kept: Sequence[tuple[int, ...]], day: date, dv_id: int
) -> None:
    """Интервалы рёбер за сутки: закрыть исчезнувшие, обновить сохранившиеся, открыть новые."""
    conn.execute(
        "CREATE TEMP TABLE edge_today (asn_a bigint, asn_b bigint, n_peers int, "
        "n_collectors smallint, a_left int, b_left int) ON COMMIT DROP"
    )
    with conn.cursor().copy("COPY edge_today FROM STDIN") as copy:
        for row in kept:
            copy.write_row(row)
    conn.execute("CREATE INDEX ON edge_today (asn_a, asn_b)")
    conn.execute("ANALYZE edge_today")
    params = {"day": day, "dv": dv_id}
    parts = {"stats": _STATS, "match": _MATCH, "gone": _GONE}
    # Пересборка в тот же день: открытые сегодня и исчезнувшие рёбра удаляются (пустой интервал).
    conn.execute(
        sql.SQL(
            "DELETE FROM routing.as_adjacency a "
            "WHERE upper_inf(a.valid) AND lower(a.valid) >= %(day)s AND {gone}"
        ).format(**parts),
        params,
    )
    conn.execute(
        sql.SQL(
            "UPDATE routing.as_adjacency a SET valid = daterange(lower(a.valid), %(day)s), "
            "close_version = %(dv)s "
            "WHERE upper_inf(a.valid) AND lower(a.valid) < %(day)s AND {gone}"
        ).format(**parts),
        params,
    )
    conn.execute(
        sql.SQL(
            "UPDATE routing.as_adjacency a SET n_peers = t.n_peers, "
            "n_collectors = t.n_collectors, last_seen = %(day)s, position_stats = {stats} "
            "FROM edge_today t WHERE {match} AND upper_inf(a.valid)"
        ).format(**parts),
        params,
    )
    conn.execute(
        sql.SQL(
            "INSERT INTO routing.as_adjacency (asn_a, asn_b, valid, n_collectors, n_peers, "
            "first_seen, last_seen, position_stats, open_version) "
            "SELECT t.asn_a, t.asn_b, daterange(%(day)s, NULL), t.n_collectors, t.n_peers, "
            "%(day)s, %(day)s, {stats}, %(dv)s FROM edge_today t WHERE NOT EXISTS ("
            "SELECT 1 FROM routing.as_adjacency a WHERE {match} AND upper_inf(a.valid))"
        ).format(**parts),
        params,
    )


def _write_positions(conn: Connection[Any], acc: TopologyAccumulator, dv_id: int) -> None:
    """Текущие позиции AS заменяются целиком."""
    conn.execute("TRUNCATE routing.as_position")
    with conn.cursor().copy(
        "COPY routing.as_position (asn, n_transit, n_origin, transit_degree, dataset_version_id) "
        "FROM STDIN"
    ) as copy:
        for asn, n_transit, n_origin, degree in acc.position_rows():
            copy.write_row((asn, n_transit, n_origin, degree, dv_id))


def _release(conn: Connection[Any], dv_id: int, inputs: Sequence[RibInput]) -> int | None:
    """Выпуск с новым graph_version; RIB-вид берётся из текущего указателя (06 §5.4, п. 1)."""
    pointer = conn.execute("SELECT dataset_version_id FROM routing.current_rib_version").fetchone()
    if pointer is None:  # RIB-вида ещё нет — выпуск появится при его публикации
        return None
    inputs_info = {i.collector: i.dump_time.isoformat() for i in inputs}
    return insert_data_release(
        conn,
        rib_version=int(pointer[0]),
        graph_version=dv_id,
        source_versions={"topology_inputs": inputs_info},
    )
