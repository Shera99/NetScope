"""Подложка Protomaps: выборка ежедневной сборки планеты до заданного zoom (D-08).

Сборки — ``https://build.protomaps.com/<YYYYMMDD>.pmtiles`` (планета z0–15, ~140 ГБ),
список — ``builds.json``; хранятся неделю. Хотлинк не рекомендован, поэтому берём свою
копию: ``pmtiles extract`` читает из сборки Range-запросами только нужные zoom
(z6 — ~60 МБ, каждый следующий zoom — примерно вдвое больше; docs.protomaps.com,
проверено 2026-12-17). Стиль подложки во frontend написан под схему v4: сборки другой
мажорной версии схемы не берутся.

Из выборки остаются только слои и свойства, которые рисует карта (``tile-join``): суша, вода
и границы без подписей на десятках языков, дорог и зданий. Файл z7 — 38 МБ вместо 191,
тайлы первого экрана легче в 4–9 раз (замер 2026-12-22).

Выборка кладётся в ``<tiles>/sources/protomaps/`` и регистрируется версией набора
``protomaps_basemap``; класс ``base`` из неё публикует модуль ``tiles``.
"""

import json
import re
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import httpx
import psycopg

from netscope.ingest._internal.download import DownloadError, _with_retries
from netscope.sources.public import SourceId, sync_registry, upsert_dataset_version
from netscope.tiles.public import basemap_source_path

_BUILD_KEY = re.compile(r"\d{8}\.pmtiles")

BUILDS_URL = "https://build-metadata.protomaps.dev/builds.json"
BUILD_URL = "https://build.protomaps.com/{key}"
SCHEMA_MAJOR = "4"  # схема basemap v4 (слои earth, water, boundaries …)
PMTILES = "pmtiles"
TILE_JOIN = "tile-join"
# Что читает стиль карты (web/src/map/basemap.ts): новый слой или свойство в стиле — сюда же
# и новая ревизия, иначе в файле их не будет.
KEPT_LAYERS = ("earth", "water", "boundaries")
KEPT_PROPERTIES = ("kind", "disputed")
_REVISION = "m1"
_EXTRACT_TIMEOUT_S = 60 * 60
_OSM_TIME_PREFIX = "OSM data as of "


@dataclass(frozen=True, slots=True)
class ProtomapsBuild:
    """Сборка планеты Protomaps."""

    key: str  # имя файла сборки: 20261216.pmtiles
    uploaded: datetime
    schema_version: str  # версия схемы basemap: 4.15.2


@dataclass(frozen=True, slots=True)
class BasemapReport:
    """Итог выборки подложки."""

    version_label: str  # 20261216-z8-m1: дата сборки, верхний zoom и ревизия состава
    path: Path
    size_bytes: int
    seconds: float
    reused: bool  # такая выборка уже была — сеть не понадобилась
    build: ProtomapsBuild


def latest_build(client: httpx.Client) -> ProtomapsBuild:
    """Последняя сборка Protomaps со схемой v4.

    Raises:
        DownloadError: список сборок недоступен или в нём нет сборки схемы v4.
    """
    response = _with_retries(lambda: client.get(BUILDS_URL), BUILDS_URL)
    response.raise_for_status()
    builds = [
        ProtomapsBuild(
            key=str(item["key"]),
            uploaded=datetime.fromisoformat(str(item["uploaded"]).replace("Z", "+00:00")),
            schema_version=str(item.get("version", "")),
        )
        for item in response.json()
        # Ключ идёт в имя файла: только вид «YYYYMMDD.pmtiles», без путей и иного.
        if _BUILD_KEY.fullmatch(str(item.get("key", "")))
    ]
    fitting = [b for b in builds if b.schema_version.split(".")[0] == SCHEMA_MAJOR]
    if not fitting:
        raise DownloadError(f"Protomaps: нет сборки со схемой v{SCHEMA_MAJOR}")
    return max(fitting, key=lambda b: b.key)


def extract_basemap(
    conninfo: str, tiles_dir: Path, client: httpx.Client, max_zoom: int
) -> BasemapReport:
    """Выборка последней сборки до ``max_zoom`` в ``<tiles>/sources/protomaps/``.

    Уже сделанная выборка той же сборки и того же zoom не повторяется. Старые выборки
    удаляются: опубликованные копии остаются в ``public/`` (жёсткие ссылки, ``tiles``).

    Raises:
        DownloadError: сборка недоступна или ``pmtiles extract`` завершился с ошибкой.
    """
    started = time.monotonic()
    build = latest_build(client)
    label = f"{build.key.removesuffix('.pmtiles')}-z{max_zoom}-{_REVISION}"
    out = basemap_source_path(tiles_dir, label)
    reused = out.exists()
    if not reused:
        full = out.with_name(f".{out.stem}.full.pmtiles")
        try:
            _extract(BUILD_URL.format(key=build.key), full, max_zoom)
            slim_basemap(full, out)
        finally:
            full.unlink(missing_ok=True)
    as_of = _osm_replication_time(out) or build.uploaded
    with psycopg.connect(conninfo, autocommit=True) as conn, conn.transaction():
        sync_registry(conn)
        upsert_dataset_version(conn, SourceId.PROTOMAPS_BASEMAP.value, label, as_of, "published")
    for old in out.parent.glob("protomaps-*.pmtiles"):
        if old != out:
            old.unlink()
    return BasemapReport(
        version_label=label,
        path=out,
        size_bytes=out.stat().st_size,
        seconds=time.monotonic() - started,
        reused=reused,
        build=build,
    )


def _extract(url: str, out: Path, max_zoom: int) -> None:
    """``pmtiles extract`` во временный файл и переименование (раздача не видит недописанного)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f".{out.stem}.partial.pmtiles")
    tmp.unlink(missing_ok=True)
    cmd = [PMTILES, "extract", url, str(tmp), f"--maxzoom={max_zoom}"]
    try:
        subprocess.run(  # noqa: S603 — фиксированная команда, без shell
            cmd, check=True, capture_output=True, text=True, timeout=_EXTRACT_TIMEOUT_S
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        tmp.unlink(missing_ok=True)
        detail = getattr(exc, "stderr", "") or ""
        raise DownloadError(f"pmtiles extract {url}: {str(detail).strip()[-500:]}") from exc
    tmp.replace(out)


def slim_basemap(full: Path, out: Path) -> None:
    """Оставляет в выборке слои ``KEPT_LAYERS`` со свойствами ``KEPT_PROPERTIES``.

    ``tile-join`` не переносит поля метаданных сборки, поэтому момент данных OSM
    записывается в описание файла (``--description``) — его читает ``_osm_replication_time``.

    Raises:
        DownloadError: ``tile-join`` завершился с ошибкой.
    """
    tmp = out.with_name(f".{out.stem}.slim.pmtiles")
    replicated = _osm_replication_time(full)
    cmd = [TILE_JOIN, "--quiet", "--force", "--no-tile-size-limit", "--output", str(tmp)]
    cmd += [f"--layer={name}" for name in KEPT_LAYERS]
    cmd += [f"--include={name}" for name in KEPT_PROPERTIES]
    if replicated is not None:
        cmd.append(f"--description={_OSM_TIME_PREFIX}{replicated.isoformat()}")
    cmd.append(str(full))
    try:
        subprocess.run(  # noqa: S603 — фиксированная команда, без shell
            cmd, check=True, capture_output=True, text=True, timeout=_EXTRACT_TIMEOUT_S
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        for leftover in (tmp, tmp.with_name(f"{tmp.name}-journal")):  # tile-join пишет SQLite
            leftover.unlink(missing_ok=True)
        detail = getattr(exc, "stderr", "") or ""
        raise DownloadError(f"tile-join {full.name}: {str(detail).strip()[-500:]}") from exc
    tmp.replace(out)


def _osm_replication_time(path: Path) -> datetime | None:
    """Момент данных OSM: поле сборки ``planetiler:osm:osmosisreplicationtime`` или, после
    ``slim_basemap``, описание файла.

    Сборка выкладывается через несколько часов после среза OSM: момент данных — срез.
    Нет поля или ``pmtiles`` не прочитал файл — ``None`` (берётся время выкладки).
    """
    try:
        shown = subprocess.run(  # noqa: S603 — фиксированная команда, без shell
            [PMTILES, "show", str(path), "--metadata"],
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
        )
        metadata = json.loads(shown.stdout)
        value = metadata.get("planetiler:osm:osmosisreplicationtime")
        described = str(metadata.get("description", ""))
        if value is None and described.startswith(_OSM_TIME_PREFIX):
            value = described.removeprefix(_OSM_TIME_PREFIX)
    except (subprocess.SubprocessError, ValueError):
        return None
    if not isinstance(value, str):
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
