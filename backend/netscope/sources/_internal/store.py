"""Запись в схему ``sources``: реестр источников, версии наборов данных, выпуски (06 §5).

Функции принимают открытое соединение psycopg и не управляют транзакцией: так
вызывающий модуль объединяет запись в ``sources`` со своей в одной транзакции
(например, публикацию RIB-вида и выпуск ``data_release``, 06 §5.4).
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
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


def retire_other_versions(conn: Connection[Any], source_code: str, keep_id: int) -> None:
    """Прочие опубликованные версии набора — ``retired``: в работе остаётся одна ``keep_id``.

    Нужно наборам, которые едут вместе с кодом (каталог кабелей): после отката выкладки старая
    версия снова в работе, хотя у новой момент данных позже.
    """
    conn.execute(
        "UPDATE sources.dataset_version SET status = 'retired' "
        "WHERE status = 'published' AND dataset_version_id <> %s "
        "AND source_id = (SELECT source_id FROM sources.data_source WHERE code = %s)",
        (keep_id, source_code),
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


def published_version_label(conn: Connection[Any], code: str) -> str | None:
    """Метка версии набора в работе — последней опубликованной по моменту данных.

    Тот же порядок, что у каталога источников (``_LATEST_PUBLISHED``); ``None`` — набор
    ещё не загружался.
    """
    row = conn.execute(
        "SELECT dv.version_label FROM sources.dataset_version dv "
        "JOIN sources.data_source ds USING (source_id) "
        "WHERE ds.code = %s AND dv.status = 'published' "
        "ORDER BY dv.data_as_of DESC, dv.dataset_version_id DESC LIMIT 1",
        (code,),
    ).fetchone()
    return str(row[0]) if row else None


@dataclass(frozen=True, slots=True)
class PublishedVersion:
    """Версия набора в работе и состояние его источника в реестре БД."""

    dataset_version_id: int
    version_label: str
    data_as_of: datetime
    source_status: str  # sources.data_source.status: active, suspended, withdrawn, planned


def published_version(conn: Connection[Any], code: str) -> PublishedVersion | None:
    """Версия набора в работе (последняя опубликованная) со статусом источника; ``None`` — нет."""
    row = conn.execute(
        "SELECT dv.dataset_version_id, dv.version_label, dv.data_as_of, ds.status "
        "FROM sources.dataset_version dv JOIN sources.data_source ds USING (source_id) "
        "WHERE ds.code = %s AND dv.status = 'published' "
        "ORDER BY dv.data_as_of DESC, dv.dataset_version_id DESC LIMIT 1",
        (code,),
    ).fetchone()
    if row is None:
        return None
    return PublishedVersion(int(row[0]), str(row[1]), row[2], str(row[3]))


def register_artifact(
    conn: Connection[Any],
    artifact_type: str,
    ref: str,
    output_class: str,
    built_at: datetime,
    input_ids: Iterable[int],
) -> int:
    """Регистрирует артефакт (PMTiles, MV, snapshot) и его lineage (06 §6.2); повтор безопасен.

    Returns:
        ``artifact_id``.
    """
    row = conn.execute(
        """
        INSERT INTO sources.artifact (artifact_type, ref, output_class, built_at)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (artifact_type, ref) DO UPDATE SET output_class = EXCLUDED.output_class
        RETURNING artifact_id
        """,
        (artifact_type, ref, output_class, built_at),
    ).fetchone()
    new_id = int(required_row(row, "artifact RETURNING")[0])
    for dv_id in input_ids:
        conn.execute(
            "INSERT INTO sources.artifact_lineage (artifact_id, dataset_version_id) "
            "VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (new_id, dv_id),
        )
    return new_id


def artifact_id(conn: Connection[Any], artifact_type: str, ref: str) -> int | None:
    """Ключ зарегистрированного артефакта или ``None``."""
    row = conn.execute(
        "SELECT artifact_id FROM sources.artifact WHERE artifact_type = %s AND ref = %s",
        (artifact_type, ref),
    ).fetchone()
    return int(row[0]) if row else None


def registry_status(conn: Connection[Any], code: str) -> str | None:
    """Статус разрешения набора в ``sources.data_source``; набора в таблице нет — None."""
    row = conn.execute("SELECT status FROM sources.data_source WHERE code = %s", (code,))
    found = row.fetchone()
    return str(found[0]) if found else None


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
