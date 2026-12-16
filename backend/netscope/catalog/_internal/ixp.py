"""IXP из экспортов IX-F allowlist в схеме ``catalog`` (06 §7, §7.2; 03 §6.2).

Запись — синхронный psycopg: загрузка экспорта подменяет его IXP целиком (снимок; история
членства — позже). Позиция IXP — мультиточка городов площадок: ``switch[].city`` и страна
сопоставляются с городами GeoNames (точное имя, затем «имя начинается со слова», крупнее —
выше), точность ``metro``; город без совпадения не позиционируется и попадает в отчёт.

Чтение для API (IXP адреса в карточке IP) — ``AsyncConnection`` вызывающего.
"""

import hashlib
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import psycopg
from psycopg import Connection

from netscope.common.db import AsyncConn, fetch_one
from netscope.sources.public import (
    SourceId,
    set_dataset_status,
    sync_registry,
    upsert_dataset_version,
)


@dataclass(frozen=True, slots=True)
class IxpRecord:
    """IXP из экспорта IX-F: имя, площадки, LAN-префиксы и адреса участников."""

    ixf_id: int
    name: str
    long_name: str | None
    country_code: str | None
    places: tuple[tuple[str, str | None], ...]  # (город площадки, страна) по switch[]
    prefixes: tuple[tuple[str, int | None], ...]  # (префикс LAN, vlan_id)
    members: tuple[tuple[str, int, bool], ...]  # (адрес, ASN, это route server)
    member_count: int  # различных ASN участников (без самой IXP)


@dataclass(frozen=True, slots=True)
class IxpLoadReport:
    """Итог загрузки одного экспорта."""

    export_key: str
    dataset_version_id: int
    ixps: int
    positioned: int  # IXP хотя бы с одним сопоставленным городом
    prefixes: int
    members: int
    route_servers: int
    unmatched: dict[int, list[str]] = field(default_factory=dict)  # ixf_id → города без пары


@dataclass(frozen=True, slots=True)
class IxpMatch:
    """IXP, в LAN которого попадает адрес; участник с этим адресом, если он в экспорте."""

    ixf_id: int
    name: str
    lan_prefix: str
    member_asn: int | None
    is_route_server: bool


@dataclass(frozen=True, slots=True)
class IxpPoint:
    """IXP для слоя карты: точки городов площадок и число участников (ранг)."""

    ixf_id: int
    name: str
    member_count: int
    points: tuple[tuple[float, float], ...]  # (lon, lat)


# Город площадки → город GeoNames той же страны: точное имя (0), затем имя начинается с
# названия площадки и пробела («Frankfurt» → «Frankfurt am Main», 1); крупнее — выше.
_MATCH_CITIES = """
SELECT DISTINCT ON (q.idx) q.idx, c.geonameid
FROM unnest(%s::text[], %s::text[]) WITH ORDINALITY AS q(city, cc, idx)
JOIN catalog.city c ON c.country_code = q.cc
  AND (lower(c.name) = lower(q.city) OR lower(c.asciiname) = lower(q.city)
       OR lower(c.name) LIKE lower(q.city) || ' %%'
       OR lower(c.asciiname) LIKE lower(q.city) || ' %%')
ORDER BY q.idx,
  (lower(c.name) = lower(q.city) OR lower(c.asciiname) = lower(q.city)) DESC,
  c.population DESC
"""


def replace_export_ixps(
    conninfo: str,
    export_key: str,
    ixps: Iterable[IxpRecord],
    version_label: str,
    data_as_of: datetime,
) -> IxpLoadReport:
    """Подменяет IXP экспорта ``export_key`` новым снимком в одной транзакции."""
    records = list(ixps)
    unmatched: dict[int, list[str]] = {}
    positioned = prefixes = members = route_servers = 0
    with psycopg.connect(conninfo, autocommit=True) as conn, conn.transaction():
        sync_registry(conn)
        dv_id = upsert_dataset_version(
            conn, SourceId.IXF.value, version_label, data_as_of, "building"
        )
        ids = [r.ixf_id for r in records]
        conn.execute(
            "DELETE FROM catalog.ixp WHERE export_key = %s OR ixf_id = ANY(%s)", (export_key, ids)
        )
        countries = {r[0] for r in conn.execute("SELECT country_code FROM catalog.country")}
        for r in records:
            cities = _match_places(conn, r)
            missing = [city for (city, _), gid in zip(r.places, cities, strict=True) if gid is None]
            if missing:
                unmatched[r.ixf_id] = sorted(set(missing))
            found = [gid for gid in cities if gid is not None]
            main_city = Counter(found).most_common(1)[0][0] if found else None
            positioned += bool(found)
            conn.execute(
                """
                INSERT INTO catalog.ixp (ixf_id, name, long_name, country_code, city_id, geom,
                  member_count, unmatched_cities, export_key, dataset_version_id)
                SELECT %s, %s, %s, %s, %s,
                  (SELECT ST_Multi(ST_Collect(geom ORDER BY geonameid)) FROM catalog.city
                   WHERE geonameid = ANY(%s)),
                  %s, %s, %s, %s
                """,
                (
                    r.ixf_id,
                    r.name,
                    r.long_name,
                    r.country_code if r.country_code in countries else None,
                    main_city,
                    sorted(set(found)),
                    r.member_count,
                    unmatched.get(r.ixf_id, []),
                    export_key,
                    dv_id,
                ),
            )
            with conn.cursor().copy(
                "COPY catalog.ixp_lan_prefix (prefix, ixf_id, vlan_id) FROM STDIN"
            ) as copy:
                for prefix, vlan_id in dict(r.prefixes).items():
                    copy.write_row((prefix, r.ixf_id, vlan_id))
                    prefixes += 1
            seen: set[str] = set()
            with conn.cursor().copy(
                "COPY catalog.ixp_lan_member (address, ixf_id, asn, is_route_server) FROM STDIN"
            ) as copy:
                for address, asn, is_rs in r.members:
                    if address in seen:
                        continue
                    seen.add(address)
                    copy.write_row((address, r.ixf_id, asn, is_rs))
                    members += 1
                    route_servers += is_rs
        set_dataset_status(
            conn,
            [dv_id],
            "published",
            {"ixps": len(records), "prefixes": prefixes, "members": members},
        )
    return IxpLoadReport(
        export_key=export_key,
        dataset_version_id=dv_id,
        ixps=len(records),
        positioned=positioned,
        prefixes=prefixes,
        members=members,
        route_servers=route_servers,
        unmatched=unmatched,
    )


def _match_places(conn: Connection[Any], record: IxpRecord) -> list[int | None]:
    """geonameid города каждой площадки (по порядку ``places``); нет пары — None."""
    if not record.places:
        return []
    cities = [city for city, _ in record.places]
    ccs = [(cc or record.country_code or "").upper() for _, cc in record.places]
    rows = conn.execute(_MATCH_CITIES, (cities, ccs)).fetchall()
    found = {int(idx): int(gid) for idx, gid in rows}
    return [found.get(i + 1) for i in range(len(record.places))]


def prune_exports(conninfo: str, keep: Iterable[str]) -> int:
    """Удаляет IXP экспортов, которых больше нет в allowlist (fail-closed при отзыве).

    Returns:
        Сколько IXP удалено.
    """
    with psycopg.connect(conninfo, autocommit=True) as conn:
        cur = conn.execute(
            "DELETE FROM catalog.ixp WHERE export_key <> ALL(%s)", (sorted(set(keep)),)
        )
        return cur.rowcount


async def ixp_for_address(conn: AsyncConn, address: str) -> IxpMatch | None:
    """IXP, чей LAN-префикс покрывает адрес (самый специфичный), и участник с этим адресом."""
    row = await fetch_one(
        conn,
        """
        SELECT x.ixf_id, x.name, p.prefix::text, m.asn, coalesce(m.is_route_server, false)
        FROM catalog.ixp_lan_prefix p JOIN catalog.ixp x USING (ixf_id)
        LEFT JOIN catalog.ixp_lan_member m ON m.ixf_id = p.ixf_id AND m.address = %(ip)s::inet
        WHERE p.prefix >>= %(ip)s::inet
        ORDER BY masklen(p.prefix) DESC, x.ixf_id
        LIMIT 1
        """,
        {"ip": address},
    )
    if row is None:
        return None
    return IxpMatch(
        ixf_id=int(row[0]),
        name=str(row[1]),
        lan_prefix=str(row[2]),
        member_asn=int(row[3]) if row[3] is not None else None,
        is_route_server=bool(row[4]),
    )


def route_server_asns(conn: Connection[Any]) -> frozenset[int]:
    """ASN route server'ов IXP из allowlist — для санитизации AS-путей (08 §5.3, D-12)."""
    rows = conn.execute(
        "SELECT DISTINCT asn FROM catalog.ixp_lan_member WHERE is_route_server"
    ).fetchall()
    return frozenset(int(r[0]) for r in rows)


def iter_ixp_points(conn: Connection[Any]) -> Iterator[IxpPoint]:
    """IXP с позицией для слоя карты, крупные (по числу участников) — первыми."""
    rows = conn.execute(
        """
        SELECT x.ixf_id, x.name, x.member_count,
          array_agg(ST_X(d.geom) ORDER BY d.path), array_agg(ST_Y(d.geom) ORDER BY d.path)
        FROM catalog.ixp x, LATERAL ST_DumpPoints(x.geom) d
        WHERE x.geom IS NOT NULL
        GROUP BY x.ixf_id, x.name, x.member_count
        ORDER BY x.member_count DESC, x.ixf_id
        """
    ).fetchall()
    for ixf_id, name, count, xs, ys in rows:
        yield IxpPoint(int(ixf_id), str(name), int(count), tuple(zip(xs, ys, strict=True)))


def ixp_fingerprint(conn: Connection[Any]) -> str | None:
    """Отпечаток содержимого слоя IXP: меняется — слой пересобирается; IXP нет — None.

    Версия слоя — по содержимому, а не по последней загрузке: удаление IXP из allowlist
    тоже меняет слой (снятие, D-08).
    """
    row = conn.execute(
        "SELECT count(*), string_agg(ixf_id || ':' || name || ':' || member_count || ':' "
        "|| coalesce(ST_AsText(geom), ''), '|' ORDER BY ixf_id) FROM catalog.ixp "
        "WHERE geom IS NOT NULL"
    ).fetchone()
    if row is None or not row[0]:
        return None
    return hashlib.sha256(str(row[1]).encode()).hexdigest()[:10]


def loaded_exports(conn: Connection[Any]) -> list[str]:
    """Ключи экспортов, чьи IXP с позицией есть в каталоге (их атрибуция — в слое)."""
    rows = conn.execute(
        "SELECT DISTINCT export_key FROM catalog.ixp WHERE geom IS NOT NULL ORDER BY 1"
    ).fetchall()
    return [str(r[0]) for r in rows]


def ixp_dataset_versions(conn: Connection[Any]) -> list[int]:
    """Версии наборов IX-F, из которых собраны IXP каталога (lineage слоя, 06 §6.2)."""
    rows = conn.execute("SELECT DISTINCT dataset_version_id FROM catalog.ixp ORDER BY 1").fetchall()
    return [int(r[0]) for r in rows]
