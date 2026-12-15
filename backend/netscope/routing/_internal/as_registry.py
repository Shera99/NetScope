"""Реестр AS: имя и страна регистрации (06 §8.1, упрощённо; источник — iptoasn).

Страна регистрации — справочно (S3 для точки A, заданной ASN); якорем на карте
никогда не служит (IR-4). Реестр заменяется целиком в одной транзакции.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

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
