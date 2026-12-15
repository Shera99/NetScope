"""Публичный интерфейс ``netscope.routing`` (BC3).

- ``sanitize_path`` — санитизация AS-пути (08 §5.3);
- ``build_rib_version`` — сборка, валидация и публикация версии RIB-вида (D-26);
- ``open_rib`` / ``pin_rib`` — чтение закреплённой версии: пути к B, соседи и
  транзитность AS, реестр AS;
- ``lookup_paths`` — наблюдаемые пути сессий набора путей к адресу B (08 §5.4);
- ``replace_as_registry`` — замена реестра AS (имена и страны регистрации, iptoasn).
"""

from netscope.routing._internal.as_registry import AsRecord, replace_as_registry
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

__all__ = [
    "AsInfo",
    "AsRecord",
    "DataRebuildingError",
    "PathFlag",
    "PathLookup",
    "PathSession",
    "PeerPath",
    "RawRibRow",
    "RibBuildReport",
    "RibInput",
    "RibReader",
    "RibValidationError",
    "SanitizedPath",
    "build_rib_version",
    "lookup_paths",
    "normalize_target",
    "open_rib",
    "pin_rib",
    "replace_as_registry",
    "sanitize_path",
]
