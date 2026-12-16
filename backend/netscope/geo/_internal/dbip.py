"""DB-IP Lite в ``geo.ip_geo_dbip``: загрузка новой версии и поиск страны по IP (06 §10.3).

Обновление: загрузка в ``geo.ip_geo_dbip_load``, индекс, затем в одной транзакции
старая таблица удаляется, а новая переименовывается — читатели видят либо старую
версию, либо новую целиком.
"""

import ipaddress
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

import psycopg

from netscope.common.db import AsyncConn, fetch_all, fetch_one
from netscope.sources.public import (
    SourceId,
    set_dataset_status,
    sync_registry,
    upsert_dataset_version,
)


@dataclass(frozen=True, slots=True)
class DbipRow:
    """Диапазон IP и его гео по DB-IP Lite (``ZZ`` — неизвестно → None)."""

    start: str
    end: str
    country_code: str | None
    region: str | None
    city: str | None
    lat: float | None
    lon: float | None


def replace_dbip(
    conninfo: str, rows: Iterable[DbipRow], version_label: str, data_as_of: datetime
) -> int:
    """Загружает версию DB-IP Lite и атомарно подменяет ею текущую; возвращает число диапазонов."""
    count = 0
    with psycopg.connect(conninfo, autocommit=True) as conn:
        with conn.transaction():
            sync_registry(conn)
            dv_id = upsert_dataset_version(
                conn, SourceId.DBIP_LITE.value, version_label, data_as_of, "building"
            )
            conn.execute("DROP TABLE IF EXISTS geo.ip_geo_dbip_load")
            conn.execute(
                "CREATE TABLE geo.ip_geo_dbip_load (LIKE geo.ip_geo_dbip INCLUDING DEFAULTS)"
            )
        with (
            conn.transaction(),
            conn.cursor().copy(
                "COPY geo.ip_geo_dbip_load "
                "(ip_range, country_code, region, city, lat, lon, dataset_version_id) FROM STDIN"
            ) as copy,
        ):
            for r in rows:
                copy.write_row(
                    (f"[{r.start},{r.end}]", r.country_code, r.region, r.city, r.lat, r.lon, dv_id)
                )
                count += 1
        conn.execute(
            "CREATE INDEX ip_geo_dbip_load_range ON geo.ip_geo_dbip_load USING gist (ip_range)"
        )
        conn.execute("ANALYZE geo.ip_geo_dbip_load")
        with conn.transaction():
            conn.execute("DROP TABLE geo.ip_geo_dbip")
            conn.execute("ALTER TABLE geo.ip_geo_dbip_load RENAME TO ip_geo_dbip")
            conn.execute("ALTER INDEX geo.ip_geo_dbip_load_range RENAME TO ip_geo_dbip_range")
            set_dataset_status(conn, [dv_id], "published", {"rows": count})
    return count


class GeoReader:
    """Страна и город по IP на соединении вызывающего (``AsyncConnection``, путь чтения API);
    ответы кешируются на время читателя."""

    def __init__(self, conn: AsyncConn) -> None:
        self._conn = conn
        self._cache: dict[str, str | None] = {}

    async def countries(self, ips: Iterable[str]) -> dict[str, str | None]:
        """Страна DB-IP для каждого IP (None — диапазона нет или страна неизвестна)."""
        wanted = {ip: _norm(ip) for ip in ips if ip}
        missing = sorted(set(wanted.values()) - self._cache.keys())
        if missing:
            rows = await fetch_all(
                self._conn,
                "SELECT host(ip), g.country_code FROM unnest(%s::inet[]) AS ip "
                "LEFT JOIN LATERAL (SELECT country_code FROM geo.ip_geo_dbip "
                "WHERE ip_range @> ip LIMIT 1) g ON true",
                (missing,),
            )
            found = {_norm(str(ip)): (str(cc) if cc else None) for ip, cc in rows}
            for ip in missing:
                self._cache[ip] = found.get(ip)
        return {raw: self._cache[norm] for raw, norm in wanted.items()}

    async def locate(self, ip: str) -> tuple[float, float, str | None, str | None] | None:
        """Город и координаты IP по DB-IP Lite: (lat, lon, город, страна) или None."""
        row = await fetch_one(
            self._conn,
            "SELECT lat, lon, city, country_code FROM geo.ip_geo_dbip "
            "WHERE ip_range @> %s::inet AND lat IS NOT NULL LIMIT 1",
            (_norm(ip),),
        )
        if row is None:
            return None
        return float(row[0]), float(row[1]), row[2], (str(row[3]) if row[3] else None)


def _norm(ip: str) -> str:
    """Канонический вид адреса (без маски, сжатый IPv6): ключ кеша и сопоставления."""
    return str(ipaddress.ip_address(ip.split("/", 1)[0]))
