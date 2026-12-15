"""Справочники шага 1: iptoasn → реестр AS (``routing``), DB-IP Lite → гео по IP (``geo``).

Файлы кешируются в ``<data>/ref/<источник>/``. Без ``refresh`` берётся последний
файл из кеша (сеть не нужна); с ``refresh`` или при пустом кеше — свежий с сайта.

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

from netscope.geo.public import DbipRow, replace_dbip
from netscope.ingest._internal.download import DownloadError, _with_retries, download
from netscope.routing.public import AsRecord, replace_as_registry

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
    reports: list[ReferenceReport] = []

    started = time.monotonic()
    path, label, as_of = _iptoasn_file(cache_dir / "iptoasn", client, refresh)
    count = replace_as_registry(conninfo, parse_iptoasn(path), label, as_of)
    reports.append(ReferenceReport("iptoasn", label, count, time.monotonic() - started, path))

    started = time.monotonic()
    path, label, as_of = _dbip_file(cache_dir / "dbip_lite", client, now, refresh)
    count = replace_dbip(conninfo, iter_dbip(path), label, as_of)
    reports.append(ReferenceReport("dbip_lite", label, count, time.monotonic() - started, path))
    return reports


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


def _iptoasn_file(folder: Path, client: httpx.Client, refresh: bool) -> tuple[Path, str, datetime]:
    """Файл iptoasn: из кеша или свежий; имя версии — по Last-Modified."""
    cached = None if refresh else _latest(folder, "ip2asn-combined.*.tsv.gz")
    if cached is None:
        head = _with_retries(partial(client.head, IPTOASN_URL), IPTOASN_URL)
        head.raise_for_status()
        modified = parsedate_to_datetime(head.headers["last-modified"]).astimezone(UTC)
        cached = folder / f"ip2asn-combined.{modified:%Y%m%d}.tsv.gz"
        _with_retries(partial(download, IPTOASN_URL, cached, client), IPTOASN_URL)
    stamp = cached.name.split(".")[1]
    as_of = datetime.strptime(stamp, "%Y%m%d").replace(tzinfo=UTC)
    return cached, f"ip2asn-combined@{as_of:%Y-%m-%d}", as_of


def _dbip_file(
    folder: Path, client: httpx.Client, now: datetime, refresh: bool
) -> tuple[Path, str, datetime]:
    """Файл DB-IP City Lite: из кеша или выпуск текущего (иначе прошлого) месяца."""
    cached = None if refresh else _latest(folder, "dbip-city-lite-*.csv.gz")
    if cached is None:
        months = [now.replace(day=1)]
        months.append((months[0] - timedelta(days=1)).replace(day=1))
        for month in months:
            url = DBIP_URL.format(month=f"{month:%Y-%m}")
            status = _with_retries(partial(_head_status, client, url), url)
            if status == httpx.codes.OK:
                cached = folder / url.rsplit("/", 1)[-1]
                _with_retries(partial(download, url, cached, client), url)
                break
        else:
            raise DownloadError("DB-IP City Lite: нет выпуска за текущий и прошлый месяц")
    month_text = cached.name.removeprefix("dbip-city-lite-").removesuffix(".csv.gz")
    as_of = datetime.strptime(month_text, "%Y-%m").replace(tzinfo=UTC)
    return cached, f"dbip-city-lite-{month_text}", as_of


def _head_status(client: httpx.Client, url: str) -> int:
    return client.head(url).status_code
