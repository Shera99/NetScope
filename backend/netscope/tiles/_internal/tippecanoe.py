"""Сборка векторного класса PMTiles из точек и линий через Tippecanoe (D-08).

Объекты идут в Tippecanoe потоком GeoJSONSeq (одна Feature на строку) через stdin:
в памяти и на диске не нужен общий GeoJSON. В тайлах — минимум свойств (D-08): детали
объекта клиент берёт по ``id`` запросом. Файл пишется во временный и переименовывается,
поэтому раздаваемый каталог не видит недописанных файлов.

Первый класс на этом сборщике — города GeoNames (``open-*``), следом ЦОД OSM и IXP.
"""

import json
import subprocess
import tempfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TIPPECANOE = "tippecanoe"


class TileBuildError(RuntimeError):
    """Tippecanoe завершился с ошибкой; текст — его stderr."""


@dataclass(frozen=True, slots=True)
class VectorLayer:
    """Слой внутри PMTiles: имя source-layer и диапазон zoom."""

    name: str
    min_zoom: int
    max_zoom: int


def feature(
    geometry: Mapping[str, Any],
    properties: Mapping[str, Any],
    feature_id: int | None = None,
    minzoom: int | None = None,
    layer: str | None = None,
) -> dict[str, Any]:
    """GeoJSON Feature для сборщика.

    ``id`` — целое: так его понимают MapLibre и Tippecanoe. ``minzoom`` — с какого zoom
    объект в тайлах, ``layer`` — source-layer, если он не общий слой файла (расширения
    Tippecanoe ``"tippecanoe": {"minzoom": …, "layer": …}``).
    """
    out: dict[str, Any] = {
        "type": "Feature",
        "geometry": dict(geometry),
        "properties": dict(properties),
    }
    if feature_id is not None:
        out["id"] = feature_id
    extra = {k: v for k, v in {"minzoom": minzoom, "layer": layer}.items() if v is not None}
    if extra:
        out["tippecanoe"] = extra
    return out


def build_vector_tiles(
    features: Iterable[Mapping[str, Any]],
    out: Path,
    layer: VectorLayer,
    extra_args: Sequence[str] = (),
) -> Path:
    """Собирает PMTiles из объектов одного слоя.

    ``extra_args`` — параметры Tippecanoe класса (пороги по zoom, ``-r1`` для точек и т. п.).

    Raises:
        TileBuildError: Tippecanoe завершился с ошибкой (временный файл удалён).
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f".{out.stem}.building.pmtiles")
    tmp.unlink(missing_ok=True)
    cmd = [
        TIPPECANOE,
        "--output",
        str(tmp),
        "--force",
        "--quiet",
        "--layer",
        layer.name,
        "--minimum-zoom",
        str(layer.min_zoom),
        "--maximum-zoom",
        str(layer.max_zoom),
        *extra_args,
    ]
    # stderr — во временный файл, а не в pipe: иначе при многих предупреждениях Tippecanoe
    # заполнил бы буфер pipe и ждал, пока мы пишем в его stdin (взаимная блокировка).
    with (
        tempfile.TemporaryFile("w+", encoding="utf-8") as errors,
        subprocess.Popen(  # noqa: S603 — фиксированная команда, без shell
            cmd, stdin=subprocess.PIPE, stderr=errors, text=True, encoding="utf-8"
        ) as proc,
    ):
        stdin = proc.stdin
        if stdin is None:  # Popen со stdin=PIPE всегда даёт поток; проверка — для типов
            raise TileBuildError("tippecanoe: нет stdin")
        try:
            for item in features:
                stdin.write(json.dumps(item, ensure_ascii=False, separators=(",", ":")))
                stdin.write("\n")
        except BrokenPipeError:
            pass  # Tippecanoe уже упал — причина будет в stderr
        finally:
            stdin.close()
        code = proc.wait()
        errors.seek(0)
        stderr = errors.read()
    if code != 0:
        tmp.unlink(missing_ok=True)
        raise TileBuildError(f"tippecanoe завершился с кодом {code}: {stderr.strip()[-2000:]}")
    tmp.replace(out)
    return out
