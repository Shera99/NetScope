"""Публичный интерфейс реестра источников (BC1).

Таблица лицензий в упрощённом виде плана вдвоём (17 §4, D-29): у каждого набора —
лицензия, условия, атрибуция и разрешённое использование. Набор данных
используется только при наличии строки в реестре.

Реестр живёт в коде (``SOURCES``) и синхронизируется в ``sources.data_source``
функцией ``sync_registry``. Версии наборов и выпуски данных пишутся только через
этот модуль: схемой ``sources`` владеет он (05 §4.2), другие модули читают её только
через этот интерфейс.

- Запись (пакетная загрузка, синхронный psycopg): ``sync_registry``, версии, выпуски,
  ``latest_graph_version``, ``source_db_id``, ``published_version_label``,
  ``published_version``; артефакты (PMTiles) и их lineage — ``register_artifact`` (06 §6.2).
- Чтение в пути API (``AsyncConnection``): ``latest_release``, ``source_catalog`` — каталог
  для страницы «Источники и атрибуция» (версии в работе, свежесть, статус);
  ``published_labels`` — версии справочников в работе (``provenance`` маршрута);
  ``data_version`` — отпечаток выпуска и справочников для ETag (проверка ``304`` до расчёта);
  ``withheld_sources`` — наборы с приостановленным или отозванным разрешением: их значения
  API не отдаёт (fail-closed, D-29).
"""

from netscope.sources._internal.catalog import (
    SourceState,
    SourceStatus,
    data_version,
    latest_release,
    published_labels,
    source_catalog,
    source_status,
    withheld_sources,
)
from netscope.sources._internal.registry import (
    IXF_ALLOWLIST,
    SOURCES,
    BgpCollector,
    DatasetStatus,
    DataSource,
    IxfExport,
    SourceId,
    SourceKind,
    archive_version_label,
    get_collector,
    get_ixf_export,
    split_archive_label,
)
from netscope.sources._internal.store import (
    PublishedVersion,
    artifact_id,
    insert_data_release,
    latest_graph_version,
    link_inputs,
    published_version,
    published_version_label,
    register_artifact,
    registry_status,
    retire_other_versions,
    set_dataset_status,
    source_db_id,
    sync_registry,
    upsert_dataset_version,
)

__all__ = [
    "IXF_ALLOWLIST",
    "SOURCES",
    "BgpCollector",
    "DataSource",
    "DatasetStatus",
    "IxfExport",
    "PublishedVersion",
    "SourceId",
    "SourceKind",
    "SourceState",
    "SourceStatus",
    "archive_version_label",
    "artifact_id",
    "data_version",
    "get_collector",
    "get_ixf_export",
    "insert_data_release",
    "latest_graph_version",
    "latest_release",
    "link_inputs",
    "published_labels",
    "published_version",
    "published_version_label",
    "register_artifact",
    "registry_status",
    "retire_other_versions",
    "set_dataset_status",
    "source_catalog",
    "source_db_id",
    "source_status",
    "split_archive_label",
    "sync_registry",
    "upsert_dataset_version",
    "withheld_sources",
]
