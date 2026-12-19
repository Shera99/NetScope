"""Чтение закреплённой версии RIB-вида (08 §5.4, 06 §8.4).

Запрос фиксирует версию в начале (``pin_rib``) и читает только её, в одном
соединении, которое даёт вызывающий (``AsyncConnection``, ADF R5). Имя таблицы берётся из
указателя ``current_rib_version`` (не из ввода) и подставляется через
``psycopg.sql.Identifier``.

Пути к адресу B — два запроса 08 §5.4:

1. покрывающие префиксы B в ``rib_prefix_v{N}`` (LPM по GiST ``inet_ops``);
2. для каждой сессии — самый специфичный из присутствующих у неё префиксов:
   more-specific виден не всем peer'ам.
"""

import time
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from psycopg import sql

from netscope.common.db import AsyncConn, fetch_all, fetch_one
from netscope.common.net import parse_ip, parse_network
from netscope.routing._internal.rib_store import edge_table, table_names
from netscope.routing._internal.sanitize import PathFlag
from netscope.sources.public import latest_release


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
class AsInfo:
    """Имя AS и страна регистрации (справочно, не якорь на карте)."""

    name: str | None
    registration_cc: str | None


@dataclass(frozen=True, slots=True)
class PathLookup:
    """Результат поиска путей к B."""

    target: str
    dataset_version_id: int
    table_suffix: int
    covering_prefixes: tuple[str, ...]
    paths: tuple[PeerPath, ...]
    seconds_db: float


class RibReader:
    """Чтение одной закреплённой версии RIB-вида в одном соединении (создаёт ``pin_rib``)."""

    def __init__(
        self,
        conn: AsyncConn,
        dataset_version_id: int,
        table_suffix: int,
        data_as_of: datetime | None,
        *,
        peers: dict[int, tuple[str, int, str, int]],
        has_topology: bool,
        release_id: int | None = None,
        dump_times: dict[str, datetime] | None = None,
    ) -> None:
        self._conn = conn
        self.dump_times = dump_times or {}
        self.dataset_version_id = dataset_version_id
        self.release_id = release_id
        self.table_suffix = table_suffix
        self.data_as_of = data_as_of
        self.seconds_db = 0.0
        self._peers = peers
        self.has_topology = has_topology

    async def paths_to(self, target: str) -> PathLookup:
        """Пути всех сессий набора путей к IP-адресу или префиксу ``target``.

        Raises:
            ValueError: ``target`` — не IP-адрес и не префикс.
        """
        normalized = normalize_target(target)
        started = time.monotonic()
        prefixes, rows = await _query_paths(self._conn, self.table_suffix, normalized)
        elapsed = time.monotonic() - started
        self.seconds_db += elapsed
        paths = tuple(
            PeerPath(
                collector=self._peers[peer_id][0],
                peer_asn=self._peers[peer_id][1],
                peer_ip=self._peers[peer_id][2],
                afi=self._peers[peer_id][3],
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
            dataset_version_id=self.dataset_version_id,
            table_suffix=self.table_suffix,
            covering_prefixes=tuple(str(p) for p in prefixes),
            paths=paths,
            seconds_db=elapsed,
        )

    async def upstream_candidates(self, asn: int) -> dict[int, int]:
        """Соседи слева от AS (ближе к peer'у) → число наблюдений.

        Из топологического набора (``as_adjacency``, все сессии, порог видимости), а
        если он ещё не опубликован — из рёбер набора путей этой версии. Без типов
        отношений провайдера от peer'а не отличить, поэтому это «кандидаты» (08 §7.2, S2).
        """
        if self.has_topology:
            rows = await self._timed(
                sql.SQL(
                    "SELECT asn_a, (position_stats->>'a_left_of_b')::int FROM routing.as_adjacency "
                    "WHERE upper_inf(valid) AND asn_b = %(a)s "
                    "AND (position_stats->>'a_left_of_b')::int > 0 "
                    "UNION ALL "
                    "SELECT asn_b, (position_stats->>'b_left_of_a')::int FROM routing.as_adjacency "
                    "WHERE upper_inf(valid) AND asn_a = %(a)s "
                    "AND (position_stats->>'b_left_of_a')::int > 0 "
                    "ORDER BY 2 DESC"
                ),
                {"a": asn},
            )
        else:
            rows = await self._timed(
                sql.SQL(
                    "SELECT asn_left, n_paths FROM {} WHERE asn_right = %(a)s ORDER BY n_paths DESC"
                ).format(edge_table(self.table_suffix)),
                {"a": asn},
            )
        return {int(a): int(n) for a, n in rows}

    async def is_observed_transit(self, asn: int) -> bool:
        """Бывает ли AS на транзитной позиции; ``is_observed_stub`` = не транзит (08 §3.5).

        Из топологического набора (``as_position.n_transit``), а если он ещё не
        опубликован — по рёбрам набора путей этой версии (AS стоит левее другой AS).
        """
        if self.has_topology:
            rows = await self._timed(
                sql.SQL("SELECT n_transit > 0 FROM routing.as_position WHERE asn = %(a)s"),
                {"a": asn},
            )
            return bool(rows and rows[0][0])
        rows = await self._timed(
            sql.SQL("SELECT EXISTS (SELECT 1 FROM {} WHERE asn_left = %(a)s)").format(
                edge_table(self.table_suffix)
            ),
            {"a": asn},
        )
        return bool(rows[0][0])

    async def as_registry(self, asns: Iterable[int]) -> dict[int, AsInfo]:
        """Имя и страна регистрации AS из реестра (iptoasn); AS вне реестра пропускаются."""
        wanted = sorted(set(asns))
        if not wanted:
            return {}
        started = time.monotonic()
        rows = await fetch_all(
            self._conn,
            "SELECT asn, as_name, registration_cc FROM routing.autonomous_system "
            "WHERE asn = ANY(%s)",
            (wanted,),
        )
        self.seconds_db += time.monotonic() - started
        return {int(a): AsInfo(name=n, registration_cc=cc) for a, n, cc in rows}

    async def _timed(
        self, query: sql.Composed | sql.SQL, params: tuple[Any, ...] | dict[str, Any]
    ) -> list[Any]:
        started = time.monotonic()
        rows = await fetch_all(self._conn, query, params)
        self.seconds_db += time.monotonic() - started
        return rows


async def pin_rib(conn: AsyncConn) -> RibReader:
    """Закрепляет текущую версию RIB-вида на соединении вызывающего (autocommit).

    В том же соединении запрос читает и другие модули (geo): версия одна на весь запрос.

    Raises:
        DataRebuildingError: опубликованной версии нет.
    """
    pointer = await fetch_one(
        conn,
        "SELECT p.dataset_version_id, p.table_suffix, v.collector_dump_times "
        "FROM routing.current_rib_version p "
        "JOIN routing.rib_version v USING (dataset_version_id)",
    )
    if pointer is None:
        raise DataRebuildingError("Опубликованной версии RIB-вида нет")
    dump_times = {c: datetime.fromisoformat(t) for c, t in (pointer[2] or {}).items()}
    dv_id = int(pointer[0])
    topology = await fetch_one(conn, "SELECT EXISTS (SELECT 1 FROM routing.as_position)")
    return RibReader(
        conn,
        dv_id,
        int(pointer[1]),
        min(dump_times.values(), default=None),
        peers=await _peers(conn),
        has_topology=bool(topology and topology[0]),
        release_id=await latest_release(conn, dv_id),
        dump_times=dump_times,
    )


async def lookup_paths(conn: AsyncConn, target: str) -> PathLookup:
    """Пути всех сессий набора путей к ``target`` по текущей версии RIB-вида.

    Raises:
        ValueError: ``target`` — не IP-адрес и не префикс.
        DataRebuildingError: опубликованной версии RIB-вида нет.
    """
    normalized = normalize_target(target)
    return await (await pin_rib(conn)).paths_to(normalized)


def normalize_target(target: str) -> str:
    """Проверяет ввод: IP-адрес или префикс (хост-биты префикса обнуляются).

    Raises:
        ValueError: не IP-адрес и не префикс.
    """
    value = target.strip()
    if "/" in value:
        return str(parse_network(value))
    return str(parse_ip(value))


async def _peers(conn: AsyncConn) -> dict[int, tuple[str, int, str, int]]:
    """Все сессии, включая неактивные: строки закреплённой версии могут ссылаться на них."""
    rows = await fetch_all(
        conn, "SELECT peer_id, collector, peer_asn, host(peer_ip), afi FROM routing.vantage_peer"
    )
    return {int(r[0]): (r[1], int(r[2]), r[3], int(r[4])) for r in rows}


async def _query_paths(conn: AsyncConn, suffix: int, target: str) -> tuple[list[Any], list[Any]]:
    """Два запроса 08 §5.4 в одной транзакции чтения."""
    rib_view, as_path, rib_prefix = table_names(suffix)
    async with conn.transaction():
        prefixes = [
            r[0]
            for r in await fetch_all(
                conn,
                sql.SQL(
                    "SELECT prefix FROM {} WHERE prefix >>= %s::inet ORDER BY masklen(prefix) DESC"
                ).format(rib_prefix),
                (target,),
            )
        ]
        if not prefixes:
            return [], []
        rows = await fetch_all(
            conn,
            sql.SQL(
                "SELECT DISTINCT ON (r.peer_id) r.peer_id, r.prefix, r.originated_at, r.flags, "
                "p.asns, p.as_set FROM {} r JOIN {} p USING (path_id) "
                "WHERE r.prefix = ANY(%s::cidr[]) ORDER BY r.peer_id, masklen(r.prefix) DESC"
            ).format(rib_view, as_path),
            ([str(p) for p in prefixes],),
        )
    return prefixes, rows
