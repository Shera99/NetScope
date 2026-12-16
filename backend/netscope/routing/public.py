"""Публичный интерфейс ``netscope.routing`` (BC3).

- ``sanitize_path`` — санитизация AS-пути (08 §5.3);
- ``build_rib_version`` — сборка, валидация и публикация версии RIB-вида (D-26);
- ``TopologyAccumulator`` / ``publish_topology`` — топологический набор: соседство
  AS с интервалами и позиции AS по всем сессиям (08 §5.5);
- ``open_rib`` / ``pin_rib`` — чтение закреплённой версии: пути к B, соседи и
  транзитность AS, реестр AS;
- ``lookup_paths`` — наблюдаемые пути сессий набора путей к адресу B (08 §5.4);
- ``replace_as_registry`` — замена реестра AS (имена и страны регистрации, iptoasn);
- ``lookup_as``, ``search_as_names`` — AS по номеру и по имени (поиск, 07 §11.1).
"""

from netscope.routing._internal.as_profile import (
    AsPositionInfo,
    Neighbor,
    as_neighbor_count,
    as_neighbors,
    as_position,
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
from netscope.routing._internal.lookup import (
    AsInfo,
    DataRebuildingError,
    PathLookup,
    PeerPath,
    RibReader,
    lookup_paths,
    normalize_target,
    open_rib,
    pin_rib,
)
from netscope.routing._internal.prefix_origin import (
    OriginReport,
    PrefixMatch,
    PrefixOrigin,
    as_prefix_stats,
    as_prefixes,
    lpm,
    refresh_current_prefix_origin,
)
from netscope.routing._internal.rib_store import (
    PathSession,
    RawRibRow,
    RibBuildReport,
    RibInput,
    RibValidationError,
    build_rib_version,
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
    "AsRecord",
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
    "RibValidationError",
    "SanitizedPath",
    "TopologyAccumulator",
    "TopologyReport",
    "as_neighbor_count",
    "as_neighbors",
    "as_position",
    "as_prefix_stats",
    "as_prefixes",
    "build_rib_version",
    "current_release",
    "lookup_as",
    "lookup_paths",
    "lpm",
    "normalize_target",
    "open_rib",
    "path_set_size",
    "pin_rib",
    "publish_topology",
    "refresh_current_prefix_origin",
    "replace_as_registry",
    "sanitize_path",
    "search_as_names",
]
