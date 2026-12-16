"""Префиксы и origin с интервалами (06 §8.2) и чтение для карточек (07 §11.3–11.4).

После каждой сборки RIB-вида множество (префикс, origin) новой версии сравнивается с
открытыми интервалами ``routing.prefix_origin``: новые пары открываются, исчезнувшие
закрываются, у сохранившихся обновляются счётчики сессий. Таблица постоянная, поэтому
LPM, IP→AS и карточки работают и при пересборке RIB-вида.

Origin — последняя AS пути после санитизации; MOAS — несколько строк на префикс.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

import psycopg
from psycopg import Connection, sql

from netscope.common.db import AsyncConn, fetch_all, fetch_one
from netscope.routing._internal.build_lock import RIB_BUILD_LOCK, acquire_build_lock
from netscope.sources.public import SourceId, source_db_id


@dataclass(frozen=True, slots=True)
class OriginReport:
    """Итог диффа: сколько пар (префикс, origin) открыто, закрыто и сохранилось."""

    pairs: int
    opened: int
    closed: int
    kept: int


@dataclass(frozen=True, slots=True)
class PrefixOrigin:
    """Origin префикса и сколько сессий набора путей его видят."""

    asn: int
    n_peers: int
    n_collectors: int
    name: str | None = None  # имя AS из реестра (iptoasn), если есть


@dataclass(frozen=True, slots=True)
class PrefixMatch:
    """Самый специфичный покрывающий префикс с текущими origin (LPM)."""

    prefix: str
    origins: tuple[PrefixOrigin, ...]


_GONE = sql.SQL(
    "NOT EXISTS (SELECT 1 FROM po_ids n "
    "WHERE n.prefix_id = o.prefix_id AND n.origin = o.origin_asn)"
)


def refresh_prefix_origin(
    conn: Connection[Any], suffix: int, dataset_version_id: int, as_of: datetime
) -> OriginReport:
    """Дифф ``prefix_origin`` по версии RIB-вида ``suffix`` на момент данных ``as_of``."""
    rib_view = sql.Identifier("routing", f"rib_view_v{suffix}")
    as_path = sql.Identifier("routing", f"as_path_v{suffix}")
    params: dict[str, Any] = {"t": as_of, "dv": dataset_version_id}
    with conn.transaction():
        params["src"] = source_db_id(conn, SourceId.NETSCOPE_RIB.value)
        conn.execute(
            "CREATE TEMP TABLE po_now (prefix cidr NOT NULL, origin bigint NOT NULL, "
            "n_peers int NOT NULL, n_collectors smallint NOT NULL) ON COMMIT DROP"
        )
        conn.execute(
            sql.SQL(
                "INSERT INTO po_now SELECT v.prefix, p.asns[cardinality(p.asns)], "
                "count(DISTINCT v.peer_id), count(DISTINCT vp.collector) "
                "FROM {} v JOIN {} p USING (path_id) JOIN routing.vantage_peer vp USING (peer_id) "
                "WHERE cardinality(p.asns) > 0 GROUP BY 1, 2"
            ).format(rib_view, as_path)
        )
        conn.execute(
            "INSERT INTO routing.ip_prefix (prefix) SELECT DISTINCT prefix FROM po_now "
            "ON CONFLICT (prefix) DO NOTHING"
        )
        conn.execute(
            "CREATE TEMP TABLE po_ids ON COMMIT DROP AS SELECT i.prefix_id, n.origin, n.n_peers, "
            "n.n_collectors FROM po_now n JOIN routing.ip_prefix i USING (prefix)"
        )
        conn.execute("CREATE INDEX ON po_ids (prefix_id, origin)")
        conn.execute("ANALYZE po_ids")
        pairs = _count(conn, "SELECT count(*) FROM po_ids")
        # Пересборка на тот же момент данных: открытые с этого момента и исчезнувшие — удалить.
        conn.execute(
            sql.SQL(
                "DELETE FROM routing.prefix_origin o WHERE upper_inf(o.valid) "
                "AND lower(o.valid) >= %(t)s AND {}"
            ).format(_GONE),
            params,
        )
        closed = conn.execute(
            sql.SQL(
                "UPDATE routing.prefix_origin o SET valid = tstzrange(lower(o.valid), %(t)s), "
                "close_version = %(dv)s WHERE upper_inf(o.valid) AND lower(o.valid) < %(t)s AND {}"
            ).format(_GONE),
            params,
        ).rowcount
        kept = conn.execute(
            "UPDATE routing.prefix_origin o SET n_peers = n.n_peers, n_collectors = n.n_collectors "
            "FROM po_ids n WHERE n.prefix_id = o.prefix_id AND n.origin = o.origin_asn "
            "AND upper_inf(o.valid)"
        ).rowcount
        opened = conn.execute(
            "INSERT INTO routing.prefix_origin (prefix_id, origin_asn, valid, n_collectors, "
            "n_peers, source_id, open_version) SELECT n.prefix_id, n.origin, "
            "tstzrange(%(t)s, NULL), n.n_collectors, n.n_peers, %(src)s, %(dv)s FROM po_ids n "
            "WHERE NOT EXISTS (SELECT 1 FROM routing.prefix_origin o "
            "WHERE o.prefix_id = n.prefix_id "
            "AND o.origin_asn = n.origin AND upper_inf(o.valid))",
            params,
        ).rowcount
    conn.execute("ANALYZE routing.prefix_origin")
    return OriginReport(pairs=pairs, opened=opened, closed=closed, kept=kept)


def refresh_current_prefix_origin(conninfo: str) -> OriginReport:
    """Дифф по текущей опубликованной версии RIB-вида (догрузка после миграции 0006).

    Момент данных — самый поздний дамп коллекторов версии.

    Raises:
        BuildInProgressError: идёт сборка RIB-вида — она сама обновит интервалы.
    """
    with psycopg.connect(conninfo, autocommit=True) as conn:
        acquire_build_lock(conn, RIB_BUILD_LOCK, "интервалы origin")
        row = conn.execute(
            "SELECT c.dataset_version_id, c.table_suffix, v.collector_dump_times "
            "FROM routing.current_rib_version c JOIN routing.rib_version v USING (table_suffix)"
        ).fetchone()
        if row is None:
            raise RuntimeError("Нет опубликованной версии RIB-вида")
        dv_id, suffix, dumps = row
        as_of = max(datetime.fromisoformat(str(t)) for t in (dumps or {}).values())
        return refresh_prefix_origin(conn, int(suffix), int(dv_id), as_of)


async def lpm(conn: AsyncConn, target: str) -> PrefixMatch | None:
    """Самый специфичный префикс с текущими origin, покрывающий IP или префикс ``target``.

    Имя origin AS — из реестра AS (iptoasn) того же модуля.
    """
    rows = await fetch_all(
        conn,
        "SELECT p.prefix, masklen(p.prefix), o.origin_asn, o.n_peers, o.n_collectors, a.as_name "
        "FROM routing.ip_prefix p JOIN routing.prefix_origin o "
        "ON o.prefix_id = p.prefix_id AND upper_inf(o.valid) "
        "LEFT JOIN routing.autonomous_system a ON a.asn = o.origin_asn "
        "WHERE p.prefix >>= %s::inet ORDER BY masklen(p.prefix) DESC, o.n_peers DESC, o.origin_asn",
        (target,),
    )
    if not rows:
        return None
    top = rows[0][1]
    origins = tuple(
        PrefixOrigin(int(a), int(n), int(c), name) for _p, m, a, n, c, name in rows if m == top
    )
    return PrefixMatch(prefix=str(rows[0][0]), origins=origins)


async def as_prefixes(
    conn: AsyncConn, asn: int, limit: int, offset: int
) -> list[tuple[str, int, int]]:
    """Префиксы, которые AS сейчас анонсирует: (префикс, сессий видят, коллекторов)."""
    rows = await fetch_all(
        conn,
        "SELECT p.prefix, o.n_peers, o.n_collectors FROM routing.prefix_origin o "
        "JOIN routing.ip_prefix p USING (prefix_id) WHERE o.origin_asn = %s AND upper_inf(o.valid) "
        "ORDER BY family(p.prefix), p.prefix LIMIT %s OFFSET %s",
        (asn, limit, offset),
    )
    return [(str(p), int(n), int(c)) for p, n, c in rows]


async def as_prefix_stats(conn: AsyncConn, asn: int) -> tuple[int, int, int | None]:
    """Число префиксов AS по семействам и наибольшее число сессий, видящих её префикс."""
    row = await fetch_one(
        conn,
        "SELECT count(*) FILTER (WHERE family(p.prefix) = 4), "
        "count(*) FILTER (WHERE family(p.prefix) = 6), max(o.n_peers) "
        "FROM routing.prefix_origin o JOIN routing.ip_prefix p USING (prefix_id) "
        "WHERE o.origin_asn = %s AND upper_inf(o.valid)",
        (asn,),
    )
    if row is None:
        return 0, 0, None
    return int(row[0]), int(row[1]), int(row[2]) if row[2] is not None else None


def _count(conn: Connection[Any], query: str) -> int:
    row = conn.execute(query).fetchone()
    return int(row[0]) if row else 0
