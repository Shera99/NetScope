"""Публичный интерфейс ``netscope.routing`` (BC3).

- ``sanitize_path`` — санитизация AS-пути (08 §5.3);
- ``build_rib_version`` — сборка, валидация и публикация версии RIB-вида (D-26);
- ``TopologyAccumulator`` / ``publish_topology`` — топологический набор: соседство
  AS с интервалами и позиции AS по всем сессиям (08 §5.5);
- ``replace_as_registry``, ``refresh_current_prefix_origin`` — замена реестра AS и
  догрузка интервалов origin;
- ``reconcile_rib_versions`` — сверка реестра версий с данными: брошенные сборки и
  версии, потерянные после аварийного рестарта PostgreSQL (10 §6.1).

Сборки RIB-вида и публикации топологии не идут параллельно: вторая сразу получает
``BuildInProgressError`` (блокировка ``pg_advisory_lock``).

Пакетная запись — синхронный psycopg. Чтение в пути API — ``AsyncConnection``, которое
даёт вызывающий (ADF R5):

- ``pin_rib`` — закреплённая версия RIB-вида: пути к B, соседи и транзитность AS, реестр AS;
- ``lookup_paths`` — наблюдаемые пути сессий набора путей к адресу B (08 §5.4);
- ``as_profile`` — карточка AS; ``as_neighbors``, ``as_prefixes`` — её списки (07 §11.3);
- ``lpm`` — покрывающий префикс и origin для карточек префикса и IP (07 §11.4);
- ``lookup_as``, ``search_as_names`` — AS по номеру и по имени (поиск, 07 §11.1);
- ``current_release``, ``path_set_size`` — выпуск данных и знаменатель видимости.
"""

from netscope.routing._internal.as_profile import (
    AsPositionInfo,
    AsProfile,
    Neighbor,
    as_neighbors,
    as_profile,
    current_release,
    path_set_size,
)
from netscope.routing._internal.as_registry import (
    AsMatch,
    AsRecord,
    lookup_as,
    replace_as_registry,
    search_as_names,
)
from netscope.routing._internal.build_lock import BuildInProgressError
from netscope.routing._internal.lookup import (
    AsInfo,
    DataRebuildingError,
    PathLookup,
    PeerPath,
    RibReader,
    lookup_paths,
    normalize_target,
    pin_rib,
)
from netscope.routing._internal.prefix_origin import (
    OriginReport,
    PrefixMatch,
    PrefixOrigin,
    as_prefixes,
    lpm,
    refresh_current_prefix_origin,
)
from netscope.routing._internal.rib_store import (
    PathSession,
    RawRibRow,
    RibBuildReport,
    RibInput,
    RibReconcileReport,
    RibValidationError,
    build_rib_version,
    reconcile_rib_versions,
)
from netscope.routing._internal.sanitize import PathFlag, SanitizedPath, sanitize_path
from netscope.routing._internal.topology import (
    MIN_EDGE_PEERS,
    RawPeerPath,
    TopologyAccumulator,
    TopologyReport,
    publish_topology,
)

__all__ = [
    "MIN_EDGE_PEERS",
    "AsInfo",
    "AsMatch",
    "AsPositionInfo",
    "AsProfile",
    "AsRecord",
    "BuildInProgressError",
    "DataRebuildingError",
    "Neighbor",
    "OriginReport",
    "PathFlag",
    "PathLookup",
    "PathSession",
    "PeerPath",
    "PrefixMatch",
    "PrefixOrigin",
    "RawPeerPath",
    "RawRibRow",
    "RibBuildReport",
    "RibInput",
    "RibReader",
    "RibReconcileReport",
    "RibValidationError",
    "SanitizedPath",
    "TopologyAccumulator",
    "TopologyReport",
    "as_neighbors",
    "as_prefixes",
    "as_profile",
    "build_rib_version",
    "current_release",
    "lookup_as",
    "lookup_paths",
    "lpm",
    "normalize_target",
    "path_set_size",
    "pin_rib",
    "publish_topology",
    "reconcile_rib_versions",
    "refresh_current_prefix_origin",
    "replace_as_registry",
    "sanitize_path",
    "search_as_names",
]
