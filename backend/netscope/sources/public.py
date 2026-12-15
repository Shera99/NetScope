"""Публичный интерфейс реестра источников (BC1).

Таблица лицензий в упрощённом виде плана вдвоём (17 §4, D-29): у каждого набора —
лицензия, условия, атрибуция и разрешённое использование. Набор данных
используется только при наличии строки в реестре.

Реестр живёт в коде (``SOURCES``) и синхронизируется в ``sources.data_source``
функцией ``sync_registry``. Версии наборов и выпуски данных пишутся только через
этот модуль: схемой ``sources`` владеет он (05 §4.2).
"""

from netscope.sources._internal.registry import (
    SOURCES,
    BgpCollector,
    DatasetStatus,
    DataSource,
    SourceId,
    SourceKind,
    get_collector,
)
from netscope.sources._internal.store import (
    insert_data_release,
    latest_release,
    link_inputs,
    set_dataset_status,
    sync_registry,
    upsert_dataset_version,
)

__all__ = [
    "SOURCES",
    "BgpCollector",
    "DataSource",
    "DatasetStatus",
    "SourceId",
    "SourceKind",
    "get_collector",
    "insert_data_release",
    "latest_release",
    "link_inputs",
    "set_dataset_status",
    "sync_registry",
    "upsert_dataset_version",
]
