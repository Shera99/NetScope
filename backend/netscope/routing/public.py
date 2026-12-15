"""Публичный интерфейс ``netscope.routing`` (BC3).

- ``sanitize_path`` — санитизация AS-пути (08 §5.3);
- ``build_rib_version`` — сборка, валидация и публикация версии RIB-вида (D-26);
- ``open_rib`` — чтение закреплённой версии: пути к B, соседи и транзитность AS;
- ``lookup_paths`` — наблюдаемые пути сессий набора путей к адресу B (08 §5.4).
"""

from netscope.routing._internal.lookup import (
    DataRebuildingError,
    PathLookup,
    PeerPath,
    RibReader,
    lookup_paths,
    normalize_target,
    open_rib,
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
    "sanitize_path",
]
