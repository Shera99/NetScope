"""Заголовок PMTiles v3: диапазон zoom файла для манифеста без внешних инструментов.

Заголовок — первые 127 байт (спецификация PMTiles v3, github.com/protomaps/PMTiles,
spec/v3): магия ``PMTiles``, версия 3, …, ``min_zoom`` — байт 100, ``max_zoom`` — 101.
"""

from dataclasses import dataclass
from pathlib import Path

_HEADER_LEN = 127
_MAGIC = b"PMTiles"


class PmtilesFormatError(ValueError):
    """Файл не PMTiles v3."""


@dataclass(frozen=True, slots=True)
class PmtilesHeader:
    """Нужные манифесту поля заголовка."""

    spec_version: int
    min_zoom: int
    max_zoom: int


def read_header(path: Path) -> PmtilesHeader:
    """Читает заголовок PMTiles.

    Raises:
        PmtilesFormatError: файл короче заголовка, не PMTiles или не версии 3.
    """
    with path.open("rb") as fh:
        head = fh.read(_HEADER_LEN)
    if len(head) < _HEADER_LEN or not head.startswith(_MAGIC):
        raise PmtilesFormatError(f"{path.name}: не PMTiles")
    if head[7] != 3:
        raise PmtilesFormatError(f"{path.name}: PMTiles версии {head[7]}, нужна 3")
    return PmtilesHeader(spec_version=head[7], min_zoom=head[100], max_zoom=head[101])
