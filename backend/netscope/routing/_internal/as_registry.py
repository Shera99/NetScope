"""Реестр AS: имя и страна регистрации (06 §8.1, упрощённо; источник — iptoasn).

Страна регистрации — справочно (S3 для точки A, заданной ASN); якорем на карте
никогда не служит (IR-4). Реестр заменяется целиком в одной транзакции.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import psycopg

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


def lookup_as(conn: psycopg.Connection[Any], asns: Iterable[int]) -> list[AsMatch]:
    """AS из реестра по номерам (точное совпадение, score = 1)."""
    wanted = sorted(set(asns))
    if not wanted:
        return []
    rows = conn.execute(
        "SELECT asn, as_name, registration_cc FROM routing.autonomous_system "
        "WHERE asn = ANY(%s) ORDER BY asn",
        (wanted,),
    ).fetchall()
    return [AsMatch(int(a), n, cc, 1.0) for a, n, cc in rows]


def search_as_names(conn: psycopg.Connection[Any], text: str, limit: int) -> list[AsMatch]:
    """AS, в имени которых есть ``text`` (без учёта регистра); сначала совпадения с начала имени
    и по слову, затем по trigram-близости. Индекс — ``autonomous_system_name_trgm`` (0005)."""
    needle = text.strip()
    if not needle:
        return []
    escaped = needle.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    if len(needle) < 3:
        # trigram-индекс работает с 3 символов: короткий запрос — только начало имени и слова
        short = conn.execute(
            "SELECT asn, as_name, registration_cc FROM routing.autonomous_system "
            "WHERE as_name ILIKE %(prefix)s OR as_name ILIKE %(word)s ORDER BY asn LIMIT %(limit)s",
            {"prefix": f"{escaped}%", "word": f"%- {escaped}%", "limit": limit},
        ).fetchall()
        return [AsMatch(int(a), n, cc, 0.5) for a, n, cc in short]
    rows = conn.execute(
        "SELECT asn, as_name, registration_cc, similarity(as_name, %(q)s) AS score "
        "FROM routing.autonomous_system "
        "WHERE as_name ILIKE %(contains)s "
        "ORDER BY (as_name ILIKE %(word)s OR as_name ILIKE %(prefix)s) DESC, score DESC, asn "
        "LIMIT %(limit)s",
        {
            "q": needle,
            "contains": f"%{escaped}%",
            "prefix": f"{escaped}%",
            "word": f"%- {escaped}%",
            "limit": limit,
        },
    ).fetchall()
    return [AsMatch(int(a), n, cc, round(float(s), 3)) for a, n, cc, s in rows]
