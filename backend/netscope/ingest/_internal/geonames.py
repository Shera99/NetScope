"""GeoNames: страны и города для каталога (06 §7, D-23; CC BY 4.0).

Файлы выгрузки ``download.geonames.org/export/dump`` (формат — ``readme.txt``, проверено
2026-12-17):

- ``cities5000/1000/500.zip`` — города, 19 колонок через табуляцию. ``tier`` города — по
  самому «крупному» файлу, в котором он есть: ``c5000`` — автокомплит и слой карты,
  ``c1000``/``c500`` — привязка позиций IXP по городу;
- ``countryInfo.txt`` — страны (строки ``#`` — комментарии);
- ``alternateNamesV2.zip`` (~205 МБ) — альтернативные имена с кодом языка: отсюда
  ``name_ru``. Читается потоком из архива, на диск не распаковывается.

Версия набора — дата Last-Modified ``cities500.zip`` (выгрузка ежедневная). Файлы кешируются
в ``<data>/ref/geonames/<YYYYMMDD>/``; после загрузки прежние каталоги удаляются.
"""

import csv
import io
import shutil
import time
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from functools import partial
from pathlib import Path

import httpx
import psycopg

from netscope.catalog.public import CatalogReport, CityRow, CityTier, CountryRow, replace_geonames
from netscope.ingest._internal.download import _with_retries, download
from netscope.sources.public import SourceId, published_version_label

BASE_URL = "https://download.geonames.org/export/dump/"
CITY_FILES: tuple[tuple[CityTier, str], ...] = (
    ("c5000", "cities5000.zip"),
    ("c1000", "cities1000.zip"),
    ("c500", "cities500.zip"),
)
COUNTRY_FILE = "countryInfo.txt"
NAMES_FILE = "alternateNamesV2.zip"
ALL_FILES = (*(name for _, name in CITY_FILES), COUNTRY_FILE, NAMES_FILE)
_STAMP_FILE = "cities500.zip"


@dataclass(frozen=True, slots=True)
class GeonamesReport:
    """Итог загрузки GeoNames."""

    version: str  # geonames@YYYY-MM-DD
    catalog: CatalogReport
    names_ru: int  # сколько стран и городов получили русское имя
    seconds: float
    folder: Path


def version_label(stamp: datetime) -> str:
    """Метка версии набора по дате выгрузки."""
    return f"geonames@{stamp:%Y-%m-%d}"


def remote_stamp(client: httpx.Client) -> datetime:
    """Дата выгрузки у источника: Last-Modified ``cities500.zip`` (без скачивания)."""
    url = BASE_URL + _STAMP_FILE
    head = _with_retries(partial(client.head, url), url)
    head.raise_for_status()
    return parsedate_to_datetime(head.headers["last-modified"]).astimezone(UTC)


def load_geonames(
    conninfo: str, cache_dir: Path, client: httpx.Client, refresh: bool, if_new: bool = False
) -> GeonamesReport | None:
    """Скачивает (или берёт из кеша) выгрузку GeoNames и подменяет ею каталог.

    ``refresh`` — свежая выгрузка с сайта, иначе последняя полная из кеша. ``if_new`` — только
    если версия у источника отличается от версии в работе (иначе ``None``, сеть — один HEAD).

    Raises:
        DownloadError: файл не скачан.
    """
    started = time.monotonic()
    root = cache_dir / "geonames"
    folder = None if refresh or if_new else _latest_complete(root)
    if folder is None:
        stamp = remote_stamp(client)
        if if_new:
            with psycopg.connect(conninfo) as conn:
                if published_version_label(conn, SourceId.GEONAMES.value) == version_label(stamp):
                    return None
        folder = root / f"{stamp:%Y%m%d}"
        for name in ALL_FILES:
            target = folder / name
            if not target.exists():
                url = BASE_URL + name
                _with_retries(partial(download, url, target, client), url)
    stamp = datetime.strptime(folder.name, "%Y%m%d").replace(tzinfo=UTC)
    countries = parse_countries(folder / COUNTRY_FILE)
    cities = parse_cities(folder)
    wanted = {c.geonameid for c in countries if c.geonameid} | set(cities)
    names_ru = russian_names(folder / NAMES_FILE, wanted)
    countries = [_with_ru_country(c, names_ru) for c in countries]
    rows = [_with_ru_city(r, names_ru) for r in cities.values()]
    report = replace_geonames(conninfo, countries, rows, version_label(stamp), stamp)
    for old in root.iterdir():
        if old.is_dir() and old != folder:
            shutil.rmtree(old)
    return GeonamesReport(
        version=version_label(stamp),
        catalog=report,
        names_ru=len(names_ru),
        seconds=time.monotonic() - started,
        folder=folder,
    )


def _latest_complete(root: Path) -> Path | None:
    """Последний каталог выгрузки, где есть все файлы."""
    if not root.exists():
        return None
    complete = [
        d for d in root.iterdir() if d.is_dir() and all((d / f).exists() for f in ALL_FILES)
    ]
    return max(complete, key=lambda d: d.name) if complete else None


def parse_countries(path: Path) -> list[CountryRow]:
    """Страны из ``countryInfo.txt``: ISO, …, имя (5-я колонка), континент, geonameid (17-я)."""
    out: list[CountryRow] = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("#") or not line.strip():
                continue
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 17 or len(cols[0]) != 2:
                continue
            out.append(
                CountryRow(
                    country_code=cols[0],
                    name=cols[4],
                    name_ru=None,
                    geonameid=int(cols[16]) if cols[16].isdigit() else None,
                    continent=cols[8] or None,
                )
            )
    return out


def parse_cities(folder: Path) -> dict[int, CityRow]:
    """Города трёх файлов; ``tier`` — по самому «крупному» файлу, где город есть."""
    cities: dict[int, CityRow] = {}
    for tier, name in CITY_FILES:
        for row in _city_rows(folder / name, tier):
            cities.setdefault(row.geonameid, row)
    return cities


def _city_rows(path: Path, tier: CityTier) -> Iterator[CityRow]:
    with zipfile.ZipFile(path) as archive:
        inner = next(n for n in archive.namelist() if n.endswith(".txt"))
        with archive.open(inner) as raw:
            reader = csv.reader(
                io.TextIOWrapper(raw, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE
            )
            for cols in reader:
                if len(cols) < 19:
                    continue
                yield CityRow(
                    geonameid=int(cols[0]),
                    name=cols[1],
                    asciiname=cols[2] or cols[1],
                    name_ru=None,
                    country_code=cols[8],
                    admin1=cols[10] or None,
                    population=int(cols[14] or 0),
                    feature_code=cols[7],
                    timezone=cols[17] or None,
                    tier=tier,
                    lon=float(cols[5]),
                    lat=float(cols[4]),
                )


def russian_names(path: Path, wanted: set[int]) -> dict[int, str]:
    """Русские имена объектов ``wanted`` из ``alternateNamesV2``.

    Берётся предпочтительное имя (``isPreferredName``), иначе первое; разговорные и
    исторические имена пропускаются.
    """
    best: dict[int, tuple[bool, str]] = {}
    with zipfile.ZipFile(path) as archive:
        inner = next(n for n in archive.namelist() if n.startswith("alternateNamesV2"))
        with archive.open(inner) as raw:
            for line in io.TextIOWrapper(raw, encoding="utf-8"):
                cols = line.rstrip("\n").split("\t")
                if len(cols) < 8 or cols[2] != "ru":
                    continue
                geonameid = int(cols[1])
                if geonameid not in wanted or cols[6] == "1" or cols[7] == "1":
                    continue
                preferred = cols[4] == "1"
                current = best.get(geonameid)
                if current is None or (preferred and not current[0]):
                    best[geonameid] = (preferred, cols[3])
    return {geonameid: name for geonameid, (_, name) in best.items()}


def _with_ru_country(row: CountryRow, names: dict[int, str]) -> CountryRow:
    name_ru = names.get(row.geonameid) if row.geonameid else None
    return CountryRow(row.country_code, row.name, name_ru, row.geonameid, row.continent)


def _with_ru_city(row: CityRow, names: dict[int, str]) -> CityRow:
    return CityRow(
        geonameid=row.geonameid,
        name=row.name,
        asciiname=row.asciiname,
        name_ru=names.get(row.geonameid),
        country_code=row.country_code,
        admin1=row.admin1,
        population=row.population,
        feature_code=row.feature_code,
        timezone=row.timezone,
        tier=row.tier,
        lon=row.lon,
        lat=row.lat,
    )
