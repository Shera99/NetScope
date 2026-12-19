"""Реестр AS: имя и страна регистрации (06 §8.1, упрощённо; источник — iptoasn).

Страна регистрации — справочно (S3 для точки A, заданной ASN); якорем на карте
никогда не служит (IR-4). Реестр заменяется целиком в одной транзакции.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

import psycopg

from netscope.common.db import AsyncConn, fetch_all
from netscope.sources.public import (
    SourceId,
    set_dataset_status,
    sync_registry,
    upsert_dataset_version,
)


@dataclass(frozen=True, slots=True)
class AsRecord:
    """Строка реестра AS."""

    asn: int
    name: str | None
    registration_cc: str | None


def replace_as_registry(
    conninfo: str, records: Iterable[AsRecord], version_label: str, data_as_of: datetime
) -> int:
    """Заменяет реестр AS версией из iptoasn; возвращает число AS."""
    count = 0
    with psycopg.connect(conninfo, autocommit=True) as conn, conn.transaction():
        source_ids = sync_registry(conn)
        dv_id = upsert_dataset_version(
            conn, SourceId.IPTOASN.value, version_label, data_as_of, "building"
        )
        source_id = source_ids[SourceId.IPTOASN.value]
        conn.execute("TRUNCATE routing.autonomous_system")
        with conn.cursor().copy(
            "COPY routing.autonomous_system "
            "(asn, as_name, registration_cc, as_name_source, dataset_version_id) FROM STDIN"
        ) as copy:
            for r in records:
                copy.write_row((r.asn, r.name, r.registration_cc, source_id, dv_id))
                count += 1
        set_dataset_status(conn, [dv_id], "published", {"rows": count})
    return count


@dataclass(frozen=True, slots=True)
class AsMatch:
    """AS, найденная по номеру или имени, и близость к запросу (0–1)."""

    asn: int
    name: str | None
    registration_cc: str | None
    score: float


async def lookup_as(conn: AsyncConn, asns: Iterable[int]) -> list[AsMatch]:
    """AS из реестра по номерам (точное совпадение, score = 1)."""
    wanted = sorted(set(asns))
    if not wanted:
        return []
    rows = await fetch_all(
        conn,
        "SELECT asn, as_name, registration_cc FROM routing.autonomous_system "
        "WHERE asn = ANY(%s) ORDER BY asn",
        (wanted,),
    )
    return [AsMatch(int(a), n, cc, 1.0) for a, n, cc in rows]


# Сколько совпадений «в середине имени» сравнивать по близости. Частое сочетание («net») есть
# у четверти реестра: сортировка всех заняла бы 200 мс при бюджете поиска 100 мс (16).
_CONTAINS_SCAN_LIMIT = 3000
_NAME_STARTS = """
SELECT asn, as_name, registration_cc, similarity(as_name, %(q)s) AS score
FROM routing.autonomous_system
WHERE as_name ILIKE %(word)s OR as_name ILIKE %(prefix)s
ORDER BY score DESC, asn LIMIT %(limit)s
"""
_NAME_CONTAINS = """
SELECT asn, as_name, registration_cc, similarity(as_name, %(q)s) AS score
FROM (
  SELECT asn, as_name, registration_cc FROM routing.autonomous_system
  WHERE as_name ILIKE %(contains)s LIMIT %(scan)s
) found
ORDER BY score DESC, asn LIMIT %(limit)s
"""


async def search_as_names(conn: AsyncConn, text: str, limit: int) -> list[AsMatch]:
    """AS, в имени которых есть ``text`` (без учёта регистра); сначала совпадения с начала имени
    и по слову, затем по trigram-близости. Индекс — ``autonomous_system_name_trgm`` (0005).

    У частых сочетаний близость среди остальных имён считается по части совпадений
    (``_CONTAINS_SCAN_LIMIT``): имена, начинающиеся с запроса, находятся всегда.
    """
    needle = text.strip()
    if not needle:
        return []
    escaped = needle.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    if len(needle) < 3:
        # trigram-индекс работает с 3 символов: короткий запрос — только начало имени и слова
        short = await fetch_all(
            conn,
            "SELECT asn, as_name, registration_cc FROM routing.autonomous_system "
            "WHERE as_name ILIKE %(prefix)s OR as_name ILIKE %(word)s ORDER BY asn LIMIT %(limit)s",
            {"prefix": f"{escaped}%", "word": f"%- {escaped}%", "limit": limit},
        )
        return [AsMatch(int(a), n, cc, 0.5) for a, n, cc in short]
    params = {
        "q": needle,
        "contains": f"%{escaped}%",
        "prefix": f"{escaped}%",
        "word": f"%- {escaped}%",
        "limit": limit,
        "scan": _CONTAINS_SCAN_LIMIT,
    }
    rows = await fetch_all(conn, _NAME_STARTS, params)
    if len(rows) < limit:
        seen = {row[0] for row in rows}
        rest = await fetch_all(conn, _NAME_CONTAINS, params)
        rows = [*rows, *(row for row in rest if row[0] not in seen)][:limit]
    return [AsMatch(int(a), n, cc, round(float(s), 3)) for a, n, cc, s in rows]
