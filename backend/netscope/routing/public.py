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
    "AsRecord",
    "DataRebuildingError",
    "PathFlag",
    "PathLookup",
    "PathSession",
    "PeerPath",
    "RawPeerPath",
    "RawRibRow",
    "RibBuildReport",
    "RibInput",
    "RibReader",
    "RibValidationError",
    "SanitizedPath",
    "TopologyAccumulator",
    "TopologyReport",
    "build_rib_version",
    "lookup_as",
    "lookup_paths",
    "normalize_target",
    "open_rib",
    "pin_rib",
    "publish_topology",
    "replace_as_registry",
    "sanitize_path",
    "search_as_names",
]
