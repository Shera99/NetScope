"""Справочники шага 1: iptoasn → реестр AS (``routing``), DB-IP Lite → гео по IP (``geo``).

Файлы кешируются в ``<data>/ref/<источник>/``. Без ``refresh`` берётся последний
файл из кеша (сеть не нужна); с ``refresh`` или при пустом кеше — свежий с сайта.
Воркер вызывает ``refresh_if_new``: версия у источника сверяется с версией в работе,
и файл качается и грузится, только если она новая.

Форматы (проверены 2026-12-16):

- iptoasn ``ip2asn-combined.tsv.gz``: ``начало⇥конец⇥ASN⇥страна⇥описание``,
  ASN 0 — «Not routed». Файл обновлялся 2026-11-01, а не ежечасно, как сказано в 03 §7.
- DB-IP ``dbip-city-lite-YYYY-MM.csv.gz``: ``начало,конец,континент,страна,регион,город,
  широта,долгота``; страна ``ZZ`` — неизвестно. Выпуск ежемесячный.
"""

import csv
import gzip
import time
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from functools import partial
from pathlib import Path

import httpx
import psycopg

from netscope.geo.public import DbipRow, replace_dbip
from netscope.ingest._internal.download import DownloadError, _with_retries, download
from netscope.routing.public import AsRecord, replace_as_registry
from netscope.sources.public import SourceId, published_version_label

IPTOASN_URL = "https://iptoasn.com/data/ip2asn-combined.tsv.gz"
DBIP_URL = "https://download.db-ip.com/free/dbip-city-lite-{month}.csv.gz"
# Не страны: в iptoasn встречаются «None» и «Unknown» (загрузка 2026-12-16), в DB-IP — «ZZ».
_UNKNOWN_CC = {"ZZ"}


def _is_country(code: str) -> bool:
    """Код страны ISO 3166-1 alpha-2: ровно две латинские заглавные буквы, не «ZZ»."""
    return (
        len(code) == 2
        and code.isascii()
        and code.isalpha()
        and code.isupper()
        and code not in _UNKNOWN_CC
    )


@dataclass(frozen=True, slots=True)
class ReferenceReport:
    """Итог загрузки одного справочника."""

    source: str
    version: str
    rows: int
    seconds: float
    path: Path


def load_reference(
    conninfo: str, cache_dir: Path, client: httpx.Client, now: datetime, refresh: bool
) -> list[ReferenceReport]:
    """Загружает оба справочника: реестр AS из iptoasn и гео по IP из DB-IP Lite."""
    started = time.monotonic()
    path = _iptoasn_file(cache_dir / "iptoasn", client, refresh)
    reports = [_load_iptoasn(conninfo, path, started)]
    started = time.monotonic()
    path = _dbip_file(cache_dir / "dbip_lite", client, now, refresh)
    reports.append(_load_dbip(conninfo, path, started))
    return reports


def refresh_if_new(
    conninfo: str, cache_dir: Path, client: httpx.Client, now: datetime, source: SourceId
) -> ReferenceReport | None:
    """Проверяет версию справочника у источника и загружает его, только если она новая.

    Версия у источника определяется без скачивания (HEAD): у iptoasn — по Last-Modified,
    у DB-IP — по месяцу выпуска. Совпала с версией в работе — ``None``, файл не качается
    и таблицы не трогаются: проверку можно запускать часто (10 §6.2).

    Raises:
        ValueError: ``source`` — не справочник.
        DownloadError: источник недоступен или файл скачан не полностью.
    """
    started = time.monotonic()
    if source is SourceId.IPTOASN:
        url, name = IPTOASN_URL, _iptoasn_remote_name(client)
        path = cache_dir / "iptoasn" / name
        label = _iptoasn_version(path)[0]
    elif source is SourceId.DBIP_LITE:
        url, name = _dbip_remote(client, now)
        path = cache_dir / "dbip_lite" / name
        label = _dbip_version(path)[0]
    else:
        raise ValueError(f"{source.value} — не справочник")
    with psycopg.connect(conninfo) as conn:
        if published_version_label(conn, source.value) == label:
            return None
    if not path.exists():
        _with_retries(partial(download, url, path, client), url)
    if source is SourceId.IPTOASN:
        return _load_iptoasn(conninfo, path, started)
    return _load_dbip(conninfo, path, started)


def _load_iptoasn(conninfo: str, path: Path, started: float) -> ReferenceReport:
    """Подменяет реестр AS файлом iptoasn (``started`` — начало, вместе со скачиванием)."""
    label, as_of = _iptoasn_version(path)
    count = replace_as_registry(conninfo, parse_iptoasn(path), label, as_of)
    return ReferenceReport("iptoasn", label, count, time.monotonic() - started, path)


def _load_dbip(conninfo: str, path: Path, started: float) -> ReferenceReport:
    """Подменяет гео по IP файлом DB-IP Lite (``started`` — начало, вместе со скачиванием)."""
    label, as_of = _dbip_version(path)
    count = replace_dbip(conninfo, iter_dbip(path), label, as_of)
    return ReferenceReport("dbip_lite", label, count, time.monotonic() - started, path)


def parse_iptoasn(path: Path) -> list[AsRecord]:
    """Сводит диапазоны iptoasn в реестр AS: самое частое описание и страна по AS."""
    names: defaultdict[int, Counter[str]] = defaultdict(Counter)
    countries: defaultdict[int, Counter[str]] = defaultdict(Counter)
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 5 or not parts[2].isdigit():
                continue
            asn = int(parts[2])
            if asn == 0:  # «Not routed»
                continue
            names[asn][parts[4].strip()] += 1
            if _is_country(parts[3]):
                countries[asn][parts[3]] += 1
    return [
        AsRecord(
            asn=asn,
            name=names[asn].most_common(1)[0][0] or None,
            registration_cc=countries[asn].most_common(1)[0][0] if countries[asn] else None,
        )
        for asn in sorted(names)
    ]


def iter_dbip(path: Path) -> Iterator[DbipRow]:
    """Построчно читает DB-IP City Lite; страна ``ZZ`` и координаты 0,0 → None."""
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        for row in csv.reader(fh):
            if len(row) < 8:
                continue
            start, end, _continent, cc, region, city, lat, lon = row[:8]
            known = _is_country(cc)
            yield DbipRow(
                start=start,
                end=end,
                country_code=cc if known else None,
                region=region or None,
                city=city or None,
                lat=float(lat) if known and lat else None,
                lon=float(lon) if known and lon else None,
            )


def _latest(folder: Path, pattern: str) -> Path | None:
    files = sorted(p for p in folder.glob(pattern) if not p.name.endswith(".part"))
    return files[-1] if files else None


def _iptoasn_file(folder: Path, client: httpx.Client, refresh: bool) -> Path:
    """Файл iptoasn: из кеша или свежий (уже скачанная версия не перекачивается)."""
    cached = None if refresh else _latest(folder, "ip2asn-combined.*.tsv.gz")
    if cached is None:
        cached = folder / _iptoasn_remote_name(client)
        if not cached.exists():
            _with_retries(partial(download, IPTOASN_URL, cached, client), IPTOASN_URL)
    return cached


def _iptoasn_remote_name(client: httpx.Client) -> str:
    """Имя файла iptoasn у источника; версия — дата Last-Modified (без скачивания)."""
    head = _with_retries(partial(client.head, IPTOASN_URL), IPTOASN_URL)
    head.raise_for_status()
    modified = parsedate_to_datetime(head.headers["last-modified"]).astimezone(UTC)
    return f"ip2asn-combined.{modified:%Y%m%d}.tsv.gz"


def _iptoasn_version(path: Path) -> tuple[str, datetime]:
    """Метка версии и момент данных по имени файла ``ip2asn-combined.YYYYMMDD.tsv.gz``."""
    stamp = path.name.split(".")[1]
    as_of = datetime.strptime(stamp, "%Y%m%d").replace(tzinfo=UTC)
    return f"ip2asn-combined@{as_of:%Y-%m-%d}", as_of


def _dbip_file(folder: Path, client: httpx.Client, now: datetime, refresh: bool) -> Path:
    """Файл DB-IP City Lite: из кеша или выпуск текущего (иначе прошлого) месяца."""
    cached = None if refresh else _latest(folder, "dbip-city-lite-*.csv.gz")
    if cached is None:
        url, name = _dbip_remote(client, now)
        cached = folder / name
        if not cached.exists():
            _with_retries(partial(download, url, cached, client), url)
    return cached


def _dbip_remote(client: httpx.Client, now: datetime) -> tuple[str, str]:
    """Адрес и имя последнего выпуска DB-IP City Lite: текущего месяца, иначе прошлого.

    Raises:
        DownloadError: нет выпуска ни за текущий, ни за прошлый месяц.
    """
    this_month = now.replace(day=1)
    for month in (this_month, (this_month - timedelta(days=1)).replace(day=1)):
        url = DBIP_URL.format(month=f"{month:%Y-%m}")
        if _with_retries(partial(_head_status, client, url), url) == httpx.codes.OK:
            return url, url.rsplit("/", 1)[-1]
    raise DownloadError("DB-IP City Lite: нет выпуска за текущий и прошлый месяц")


def _dbip_version(path: Path) -> tuple[str, datetime]:
    """Метка версии и момент данных по имени файла ``dbip-city-lite-YYYY-MM.csv.gz``."""
    month_text = path.name.removeprefix("dbip-city-lite-").removesuffix(".csv.gz")
    as_of = datetime.strptime(month_text, "%Y-%m").replace(tzinfo=UTC)
    return f"dbip-city-lite-{month_text}", as_of


def _head_status(client: httpx.Client, url: str) -> int:
    return client.head(url).status_code
