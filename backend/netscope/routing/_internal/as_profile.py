"""Карточка AS (07 §11.3): позиция в путях, соседи по топологическому набору, охват.

Отношения AS (``rel_type``, cone) в MVP не публикуются — только наблюдаемая смежность и
``position_stats`` (08 §3.5, C-03). Сосед — кандидат в upstream, если он хоть раз стоял
ближе к точке наблюдения (левее в пути), чем сама AS.

Чтение в пути API: функции принимают ``AsyncConnection`` от вызывающего.
"""

from dataclasses import dataclass

from netscope.common.db import AsyncConn, fetch_all, fetch_one
from netscope.routing._internal.as_registry import AsMatch, lookup_as
from netscope.routing._internal.prefix_origin import as_prefix_stats
from netscope.sources.public import latest_release


@dataclass(frozen=True, slots=True)
class AsPositionInfo:
    """Позиция AS в путях топологического набора."""

    n_transit: int
    n_origin: int
    transit_degree: int


@dataclass(frozen=True, slots=True)
class Neighbor:
    """Сосед AS по ``as_adjacency`` (открытый интервал) с именем из реестра AS."""

    asn: int
    n_peers: int
    n_collectors: int
    neighbor_left: int  # сколько раз сосед стоял ближе к peer'у
    self_left: int  # сколько раз ближе стояла сама AS
    name: str | None = None
    registration_cc: str | None = None


@dataclass(frozen=True, slots=True)
class AsProfile:
    """Всё для карточки AS (07 §11.3) из одного модуля."""

    asn: int
    registry: AsMatch | None  # имя и страна регистрации (iptoasn)
    position: AsPositionInfo | None  # роль в путях топологического набора
    prefixes_v4: int
    prefixes_v6: int
    max_peers_seen: int | None  # наибольшее число сессий, видящих её префикс
    neighbors: int
    peers_total: int | None  # сессий в наборе путей текущей версии; None — RIB-вид пересобирается


async def as_profile(conn: AsyncConn, asn: int) -> AsProfile | None:
    """Карточка AS; ``None`` — AS не наблюдается: её нет ни в реестре, ни в путях, ни в
    префиксах, ни в соседстве (07 §11.3 → ``404``)."""
    registry = await lookup_as(conn, [asn])
    position = await as_position(conn, asn)
    v4, v6, max_peers = await as_prefix_stats(conn, asn)
    neighbors = await as_neighbor_count(conn, asn)
    if not registry and position is None and v4 + v6 == 0 and neighbors == 0:
        return None
    return AsProfile(
        asn=asn,
        registry=registry[0] if registry else None,
        position=position,
        prefixes_v4=v4,
        prefixes_v6=v6,
        max_peers_seen=max_peers,
        neighbors=neighbors,
        peers_total=await path_set_size(conn),
    )


async def as_position(conn: AsyncConn, asn: int) -> AsPositionInfo | None:
    """Транзит, origin и transit degree AS, если она есть в топологическом наборе."""
    row = await fetch_one(
        conn,
        "SELECT n_transit, n_origin, transit_degree FROM routing.as_position WHERE asn = %s",
        (asn,),
    )
    return AsPositionInfo(int(row[0]), int(row[1]), int(row[2])) if row else None


async def as_neighbors(conn: AsyncConn, asn: int, limit: int, offset: int) -> list[Neighbor]:
    """Соседи AS по числу сессий, которые видят ребро (убывание), с именами из реестра."""
    rows = await fetch_all(
        conn,
        "SELECT n.asn, n.n_peers, n.n_collectors, n.neighbor_left, n.self_left, "
        "a.as_name, a.registration_cc FROM ("
        "SELECT CASE WHEN asn_a = %(x)s THEN asn_b ELSE asn_a END AS asn, n_peers, n_collectors, "
        "CASE WHEN asn_a = %(x)s THEN (position_stats->>'b_left_of_a')::int "
        "ELSE (position_stats->>'a_left_of_b')::int END AS neighbor_left, "
        "CASE WHEN asn_a = %(x)s THEN (position_stats->>'a_left_of_b')::int "
        "ELSE (position_stats->>'b_left_of_a')::int END AS self_left "
        "FROM routing.as_adjacency WHERE upper_inf(valid) AND (asn_a = %(x)s OR asn_b = %(x)s) "
        "ORDER BY n_peers DESC, 1 LIMIT %(limit)s OFFSET %(offset)s) n "
        "LEFT JOIN routing.autonomous_system a ON a.asn = n.asn "
        "ORDER BY n.n_peers DESC, n.asn",
        {"x": asn, "limit": limit, "offset": offset},
    )
    return [
        Neighbor(int(a), int(p), int(c), int(nl or 0), int(sl or 0), name, cc)
        for a, p, c, nl, sl, name, cc in rows
    ]


async def as_neighbor_count(conn: AsyncConn, asn: int) -> int:
    """Число соседей AS (открытые рёбра ``as_adjacency``)."""
    row = await fetch_one(
        conn,
        "SELECT (SELECT count(*) FROM routing.as_adjacency "
        "WHERE upper_inf(valid) AND asn_a = %(x)s) + (SELECT count(*) FROM routing.as_adjacency "
        "WHERE upper_inf(valid) AND asn_b = %(x)s)",
        {"x": asn},
    )
    return int(row[0]) if row else 0


async def path_set_size(conn: AsyncConn) -> int | None:
    """Сколько сессий в наборе путей текущей версии RIB-вида (знаменатель видимости)."""
    row = await fetch_one(
        conn,
        "SELECT r.afi_stats FROM routing.rib_version r "
        "JOIN routing.current_rib_version c USING (table_suffix) WHERE r.status = 'published'",
    )
    if row is None or not row[0]:
        return None
    return sum(int(v.get("sessions", 0)) for v in row[0].values())


async def current_release(conn: AsyncConn) -> int | None:
    """Выпуск данных текущей версии RIB-вида (``meta.dataset_version``), если она есть.

    Указатель версии — своя схема ``routing``; выпуск — через ``sources.public`` (05 §4.2).
    """
    row = await fetch_one(conn, "SELECT dataset_version_id FROM routing.current_rib_version")
    return await latest_release(conn, int(row[0])) if row else None
