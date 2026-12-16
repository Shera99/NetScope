"""Загрузчик GeoNames (ingest): разбор выгрузки, тиры, русские имена, загрузка из кеша."""

import zipfile
from datetime import UTC, datetime
from pathlib import Path

import httpx
import psycopg
import pytest

from netscope.ingest._internal.geonames import (
    BASE_URL,
    load_geonames,
    parse_cities,
    parse_countries,
    russian_names,
)

COUNTRY_INFO = (
    "#ISO\tISO3\tISO-Numeric\tfips\tCountry\tCapital\tArea\tPopulation\tContinent\ttld\t"
    "CurrencyCode\tCurrencyName\tPhone\tPostal\tRegex\tLanguages\tgeonameid\tneighbours\tfips2\n"
    "RU\tRUS\t643\tRS\tRussia\tMoscow\t17100000\t144478050\tEU\t.ru\tRUB\tRuble\t7\t\t\tru\t"
    "2017370\t\t\n"
    "DE\tDEU\t276\tGM\tGermany\tBerlin\t357021\t82927922\tEU\t.de\tEUR\tEuro\t49\t\t\tde\t"
    "2921044\t\t\n"
)


def _city_line(geonameid: int, name: str, cc: str, population: int, code: str = "PPL") -> str:
    cols = [
        str(geonameid),
        name,
        name,
        "",
        "55.75222",
        "37.61556",
        "P",
        code,
        cc,
        "",
        "48",
        "",
        "",
        "",
        str(population),
        "",
        "144",
        "Europe/Moscow",
        "2026-01-01",
    ]
    return "\t".join(cols) + "\n"


def _zip(path: Path, inner: str, text: str) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(inner, text)


def _dump(folder: Path) -> Path:
    """Маленькая выгрузка: Москва — во всех трёх файлах, деревня — только в cities500."""
    folder.mkdir(parents=True)
    moscow = _city_line(524901, "Moscow", "RU", 12_000_000, "PPLC")
    berlin = _city_line(2950159, "Berlin", "DE", 3_400_000, "PPLC")
    village = _city_line(7, "Village", "DE", 700)
    _zip(folder / "cities5000.zip", "cities5000.txt", moscow + berlin)
    _zip(folder / "cities1000.zip", "cities1000.txt", moscow + berlin)
    _zip(folder / "cities500.zip", "cities500.txt", moscow + berlin + village)
    (folder / "countryInfo.txt").write_text(COUNTRY_INFO, encoding="utf-8")
    names = "".join(
        "\t".join(cols) + "\n"
        for cols in [
            ["1", "524901", "ru", "Москва", "1", "", "", "", "", ""],
            ["2", "524901", "ru", "Москва-река", "", "", "", "", "", ""],
            ["3", "2950159", "ru", "Берлин-старый", "", "", "", "1", "", ""],  # историческое
            ["4", "2950159", "ru", "Берлин", "", "", "", "", "", ""],
            ["5", "2950159", "de", "Berlin", "1", "", "", "", "", ""],
            ["6", "2017370", "ru", "Россия", "1", "", "", "", "", ""],
        ]
    )
    _zip(folder / "alternateNamesV2.zip", "alternateNamesV2.txt", names)
    return folder


def test_parse_dump(tmp_path: Path) -> None:
    """Страны без комментариев; тир — по самому «крупному» файлу; русские имена по правилам."""
    folder = _dump(tmp_path / "20261216")
    countries = {c.country_code: c for c in parse_countries(folder / "countryInfo.txt")}
    assert (countries["RU"].name, countries["RU"].geonameid) == ("Russia", 2017370)
    cities = parse_cities(folder)
    assert {i: c.tier for i, c in cities.items()} == {524901: "c5000", 2950159: "c5000", 7: "c500"}
    assert (cities[524901].lon, cities[524901].lat) == (37.61556, 55.75222)
    names = russian_names(folder / "alternateNamesV2.zip", {524901, 2950159, 2017370})
    assert names == {524901: "Москва", 2950159: "Берлин", 2017370: "Россия"}


@pytest.mark.integration
def test_load_from_cache_and_skip_same_version(migrated_db: str, tmp_path: Path) -> None:
    """Загрузка из кеша без сети; проверка «если новое» по HEAD не качает ту же версию."""
    _dump(tmp_path / "geonames" / "20261216")
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(f"{request.method} {request.url}")
        return httpx.Response(200, headers={"last-modified": "Wed, 16 Dec 2026 02:46:58 GMT"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        report = load_geonames(migrated_db, tmp_path, client, refresh=False)
        again = load_geonames(migrated_db, tmp_path, client, refresh=False, if_new=True)
    assert report is not None
    assert (report.version, report.catalog.countries) == ("geonames@2026-12-16", 2)
    assert report.catalog.cities == {"c5000": 2, "c1000": 0, "c500": 1}
    assert again is None
    assert calls == [f"HEAD {BASE_URL}cities500.zip"]
    with psycopg.connect(migrated_db) as conn:
        row = conn.execute(
            "SELECT name_ru, tier FROM catalog.city WHERE geonameid = 524901"
        ).fetchone()
        stamp = conn.execute(
            "SELECT data_as_of FROM sources.dataset_version v JOIN sources.data_source s "
            "USING (source_id) WHERE s.code = 'geonames'"
        ).fetchone()
    assert row == ("Москва", "c5000")
    assert stamp == (datetime(2026, 12, 16, tzinfo=UTC),)
