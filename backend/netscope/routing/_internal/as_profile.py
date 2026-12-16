"""Карточка AS (07 §11.3): позиция в путях, соседи по топологическому набору, охват.

Отношения AS (``rel_type``, cone) в MVP не публикуются — только наблюдаемая смежность и
``position_stats`` (08 §3.5, C-03). Сосед — кандидат в upstream, если он хоть раз стоял
ближе к точке наблюдения (левее в пути), чем сама AS.
"""

from dataclasses import dataclass
from typing import Any

from psycopg import Connection


@dataclass(frozen=True, slots=True)
class AsPositionInfo:
    """Позиция AS в путях топологического набора."""

    n_transit: int
    n_origin: int
    transit_degree: int


@dataclass(frozen=True, slots=True)
class Neighbor:
    """Сосед AS по ``as_adjacency`` (открытый интервал)."""

    asn: int
    n_peers: int
    n_collectors: int
    neighbor_left: int  # сколько раз сосед стоял ближе к peer'у
    self_left: int  # сколько раз ближе стояла сама AS


def as_position(conn: Connection[Any], asn: int) -> AsPositionInfo | None:
    """Транзит, origin и transit degree AS, если она есть в топологическом наборе."""
    row = conn.execute(
        "SELECT n_transit, n_origin, transit_degree FROM routing.as_position WHERE asn = %s",
        (asn,),
    ).fetchone()
    return AsPositionInfo(int(row[0]), int(row[1]), int(row[2])) if row else None


def as_neighbors(conn: Connection[Any], asn: int, limit: int, offset: int) -> list[Neighbor]:
    """Соседи AS по числу сессий, которые видят ребро (убывание)."""
    rows = conn.execute(
        "SELECT CASE WHEN asn_a = %(x)s THEN asn_b ELSE asn_a END, n_peers, n_collectors, "
        "CASE WHEN asn_a = %(x)s THEN (position_stats->>'b_left_of_a')::int "
        "ELSE (position_stats->>'a_left_of_b')::int END, "
        "CASE WHEN asn_a = %(x)s THEN (position_stats->>'a_left_of_b')::int "
        "ELSE (position_stats->>'b_left_of_a')::int END "
        "FROM routing.as_adjacency WHERE upper_inf(valid) AND (asn_a = %(x)s OR asn_b = %(x)s) "
        "ORDER BY n_peers DESC, 1 LIMIT %(limit)s OFFSET %(offset)s",
        {"x": asn, "limit": limit, "offset": offset},
    ).fetchall()
    return [
        Neighbor(int(a), int(p), int(c), int(nl or 0), int(sl or 0)) for a, p, c, nl, sl in rows
    ]


def as_neighbor_count(conn: Connection[Any], asn: int) -> int:
    """Число соседей AS (открытые рёбра ``as_adjacency``)."""
    row = conn.execute(
        "SELECT (SELECT count(*) FROM routing.as_adjacency "
        "WHERE upper_inf(valid) AND asn_a = %(x)s) + (SELECT count(*) FROM routing.as_adjacency "
        "WHERE upper_inf(valid) AND asn_b = %(x)s)",
        {"x": asn},
    ).fetchone()
    return int(row[0]) if row else 0


def path_set_size(conn: Connection[Any]) -> int | None:
    """Сколько сессий в наборе путей текущей версии RIB-вида (знаменатель видимости)."""
    row = conn.execute(
        "SELECT r.afi_stats FROM routing.rib_version r "
        "JOIN routing.current_rib_version c USING (table_suffix) WHERE r.status = 'published'"
    ).fetchone()
    if row is None or not row[0]:
        return None
    return sum(int(v.get("sessions", 0)) for v in row[0].values())


def current_release(conn: Connection[Any]) -> int | None:
    """Выпуск данных текущей версии RIB-вида (``meta.dataset_version``), если она есть."""
    row = conn.execute(
        "SELECT max(r.release_id) FROM sources.data_release r "
        "JOIN routing.current_rib_version c ON r.rib_version = c.dataset_version_id"
    ).fetchone()
    return int(row[0]) if row and row[0] is not None else None
