"""Пути к адресу B по текущей версии RIB-вида — БД-часть логического маршрута (08 §5.4).

1. Покрывающие префиксы B в ``rib_prefix_v{N}`` (LPM по GiST ``inet_ops``).
2. Для каждой сессии — самый специфичный из присутствующих у неё префиксов:
   more-specific виден не всем peer'ам.

Имя таблицы берётся из указателя ``current_rib_version`` (не из ввода) и
подставляется через ``psycopg.sql.Identifier``.
"""

import ipaddress
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import psycopg
from psycopg import Connection, sql

from netscope.routing._internal.rib_store import table_names
from netscope.routing._internal.sanitize import PathFlag


class DataRebuildingError(RuntimeError):
    """Опубликованной версии RIB-вида нет (DATA_REBUILDING, 06 §8.3)."""


@dataclass(frozen=True, slots=True)
class PeerPath:
    """Наблюдаемый путь к B у одной сессии набора путей."""

    collector: str
    peer_asn: int
    peer_ip: str
    afi: int
    prefix: str
    asns: tuple[int, ...]
    as_set: tuple[int, ...] | None
    flags: PathFlag
    originated_at: datetime | None


@dataclass(frozen=True, slots=True)
class PathLookup:
    """Результат поиска путей к B."""

    target: str
    dataset_version_id: int
    table_suffix: int
    covering_prefixes: tuple[str, ...]
    paths: tuple[PeerPath, ...]
    seconds_db: float


def lookup_paths(conninfo: str, target: str) -> PathLookup:
    """Возвращает пути всех сессий набора путей к IP-адресу или префиксу ``target``.

    Raises:
        ValueError: ``target`` — не IP-адрес и не префикс.
        DataRebuildingError: опубликованной версии RIB-вида нет.
    """
    normalized = _normalize(target)
    with psycopg.connect(conninfo, autocommit=True) as conn:
        pointer = conn.execute(
            "SELECT dataset_version_id, table_suffix FROM routing.current_rib_version"
        ).fetchone()
        if pointer is None:
            raise DataRebuildingError("Опубликованной версии RIB-вида нет")
        dv_id, suffix = int(pointer[0]), int(pointer[1])
        peers = _peers(conn)
        started = time.monotonic()
        prefixes, rows = _query(conn, suffix, normalized)
        seconds = time.monotonic() - started
    paths = tuple(
        PeerPath(
            collector=peers[peer_id][0],
            peer_asn=peers[peer_id][1],
            peer_ip=peers[peer_id][2],
            afi=peers[peer_id][3],
            prefix=str(prefix),
            asns=tuple(asns),
            as_set=tuple(as_set) if as_set else None,
            flags=PathFlag(flags),
            originated_at=originated,
        )
        for peer_id, prefix, originated, flags, asns, as_set in rows
    )
    return PathLookup(
        target=normalized,
        dataset_version_id=dv_id,
        table_suffix=suffix,
        covering_prefixes=tuple(str(p) for p in prefixes),
        paths=paths,
        seconds_db=seconds,
    )


def _normalize(target: str) -> str:
    """Проверяет ввод: IP-адрес или префикс (хост-биты префикса обнуляются)."""
    value = target.strip()
    if "/" in value:
        return str(ipaddress.ip_network(value, strict=False))
    return str(ipaddress.ip_address(value))


def _peers(conn: Connection[Any]) -> dict[int, tuple[str, int, str, int]]:
    rows = conn.execute(
        "SELECT peer_id, collector, peer_asn, host(peer_ip), afi FROM routing.vantage_peer"
    ).fetchall()
    return {int(r[0]): (r[1], int(r[2]), r[3], int(r[4])) for r in rows}


def _query(conn: Connection[Any], suffix: int, target: str) -> tuple[list[Any], list[Any]]:
    """Два запроса 08 §5.4 в одной транзакции чтения."""
    rib_view, as_path, rib_prefix = table_names(suffix)
    with conn.transaction():
        prefixes = [
            r[0]
            for r in conn.execute(
                sql.SQL(
                    "SELECT prefix FROM {} WHERE prefix >>= %s::inet ORDER BY masklen(prefix) DESC"
                ).format(rib_prefix),
                (target,),
            )
        ]
        if not prefixes:
            return [], []
        rows = conn.execute(
            sql.SQL(
                "SELECT DISTINCT ON (r.peer_id) r.peer_id, r.prefix, r.originated_at, r.flags, "
                "p.asns, p.as_set FROM {} r JOIN {} p USING (path_id) "
                "WHERE r.prefix = ANY(%s::cidr[]) ORDER BY r.peer_id, masklen(r.prefix) DESC"
            ).format(rib_view, as_path),
            ([str(p) for p in prefixes],),
        ).fetchall()
    return prefixes, rows
