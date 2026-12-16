"""Запись в схему ``sources``: реестр источников, версии наборов данных, выпуски (06 §5).

Функции принимают открытое соединение psycopg и не управляют транзакцией: так
вызывающий модуль объединяет запись в ``sources`` со своей в одной транзакции
(например, публикацию RIB-вида и выпуск ``data_release``, 06 §5.4).
"""

from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any

from psycopg import Connection
from psycopg.types.json import Jsonb

from netscope.common.db import required_row
from netscope.sources._internal.registry import SOURCES, DatasetStatus


def sync_registry(conn: Connection[Any]) -> dict[str, int]:
    """Сверяет таблицу ``data_source`` с реестром в коде; возвращает code → source_id.

    Реестр в коде — источник истины: условия и атрибуция обновляются при каждом вызове.
    """
    ids: dict[str, int] = {}
    for src in SOURCES.values():
        row = conn.execute(
            """
            INSERT INTO sources.data_source
              (code, name, kind, license, terms_url, attribution, allowed_use)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (code) DO UPDATE SET
              name = EXCLUDED.name, kind = EXCLUDED.kind, license = EXCLUDED.license,
              terms_url = EXCLUDED.terms_url, attribution = EXCLUDED.attribution,
              allowed_use = EXCLUDED.allowed_use
            RETURNING source_id
            """,
            (
                src.id.value,
                src.title,
                src.kind,
                src.license,
                src.terms_url,
                src.attribution,
                src.allowed_use,
            ),
        ).fetchone()
        ids[src.id.value] = int(required_row(row, "data_source RETURNING")[0])
    return ids


def upsert_dataset_version(
    conn: Connection[Any],
    source_code: str,
    version_label: str,
    data_as_of: datetime,
    status: DatasetStatus,
) -> int:
    """Создаёт версию набора данных или обновляет её статус (запуск идемпотентен, 06 §5.2)."""
    row = conn.execute(
        """
        INSERT INTO sources.dataset_version (source_id, version_label, data_as_of, status)
        SELECT source_id, %s, %s, %s FROM sources.data_source WHERE code = %s
        ON CONFLICT (source_id, version_label) DO UPDATE SET
          status = EXCLUDED.status, data_as_of = EXCLUDED.data_as_of, collected_at = now()
        RETURNING dataset_version_id
        """,
        (version_label, data_as_of, status, source_code),
    ).fetchone()
    if row is None:
        raise LookupError(f"Источник {source_code!r} не зарегистрирован в sources.data_source")
    return int(row[0])


def link_inputs(conn: Connection[Any], derived_id: int, input_ids: Iterable[int]) -> None:
    """Записывает, из каких версий источников собрана производная версия."""
    for input_id in input_ids:
        conn.execute(
            """
            INSERT INTO sources.dataset_version_input (dataset_version_id, input_dataset_version_id)
            VALUES (%s, %s) ON CONFLICT DO NOTHING
            """,
            (derived_id, input_id),
        )


def set_dataset_status(
    conn: Connection[Any],
    dataset_version_ids: Iterable[int],
    status: DatasetStatus,
    row_counts: Mapping[str, int] | None = None,
) -> None:
    """Меняет статус версий наборов данных (и, если передано, их счётчики строк)."""
    for dv_id in dataset_version_ids:
        conn.execute(
            """
            UPDATE sources.dataset_version
            SET status = %s, row_counts = COALESCE(%s, row_counts)
            WHERE dataset_version_id = %s
            """,
            (status, Jsonb(dict(row_counts)) if row_counts else None, dv_id),
        )


def insert_data_release(
    conn: Connection[Any],
    rib_version: int,
    graph_version: int | None,
    source_versions: Mapping[str, Any],
) -> int:
    """Создаёт выпуск данных — «версию данных» API (06 §5.4); возвращает release_id."""
    row = conn.execute(
        """
        INSERT INTO sources.data_release (rib_version, graph_version, source_versions)
        VALUES (%s, %s, %s) RETURNING release_id
        """,
        (rib_version, graph_version, Jsonb(dict(source_versions))),
    ).fetchone()
    return int(required_row(row, "data_release RETURNING")[0])


def latest_graph_version(conn: Connection[Any]) -> int | None:
    """Топологический набор последнего выпуска: недостающая компонента нового выпуска
    берётся из предыдущего (06 §5.4, п. 1)."""
    row = conn.execute(
        "SELECT graph_version FROM sources.data_release ORDER BY release_id DESC LIMIT 1"
    ).fetchone()
    return int(row[0]) if row and row[0] is not None else None


def source_db_id(conn: Connection[Any], code: str) -> int:
    """Ключ источника в ``sources.data_source`` по коду реестра.

    Raises:
        LookupError: источник не зарегистрирован (``sync_registry`` не вызывался).
    """
    row = conn.execute("SELECT source_id FROM sources.data_source WHERE code = %s", (code,))
    found = row.fetchone()
    if found is None:
        raise LookupError(f"Источник {code!r} не зарегистрирован в sources.data_source")
    return int(found[0])
