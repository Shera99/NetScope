"""Каталог (BC2): загрузка GeoNames, поиск городов, точки слоя карты (06 §7, D-23)."""

from datetime import UTC, datetime

import psycopg
import pytest

from netscope.catalog.public import (
    CityRow,
    CityTier,
    CountryRow,
    iter_city_points,
    replace_geonames,
    search_cities,
)

pytestmark = pytest.mark.integration

AS_OF = datetime(2026, 12, 16, tzinfo=UTC)
COUNTRIES = [
    CountryRow("RU", "Russia", "Россия", 2017370, "EU"),
    CountryRow("DE", "Germany", "Германия", 2921044, "EU"),
    CountryRow("US", "United States", "США", 6252001, "NA"),
]


def city(
    geonameid: int,
    name: str,
    cc: str,
    population: int,
    name_ru: str | None = None,
    tier: CityTier = "c5000",
    feature_code: str = "PPL",
    asciiname: str | None = None,
) -> CityRow:
    return CityRow(
        geonameid=geonameid,
        name=name,
        asciiname=asciiname or name,
        name_ru=name_ru,
        country_code=cc,
        admin1=None,
        population=population,
        feature_code=feature_code,
        timezone=None,
        tier=tier,
        lon=37.6,
        lat=55.7,
    )


CITIES = [
    city(524901, "Moscow", "RU", 12_000_000, "Москва", feature_code="PPLC"),
    city(5601538, "Moscow", "US", 25_000, "Москва"),
    city(1, "Zamoskvorech'ye", "RU", 200_000, "Замоскворечье", feature_code="PPLX"),
    city(2925533, "Frankfurt am Main", "DE", 650_000, "Франкфурт-на-Майне"),
    city(2, "Mosquito Town", "US", 6_000),
    city(3, "Tokyo-ish", "XX", 1_000),  # страны нет в каталоге — отбрасывается
    city(4, "Small Village", "DE", 600, tier="c500"),
    city(5, "São Paulo do Teste", "DE", 7_000, asciiname="Sao Paulo do Teste"),
]


@pytest.fixture
def catalog(migrated_db: str) -> str:
    replace_geonames(migrated_db, COUNTRIES, CITIES, "geonames@2026-12-16", AS_OF)
    return migrated_db


def test_replace_counts_and_drops_unknown_countries(migrated_db: str) -> None:
    """Город страны вне каталога не грузится; тиры считаются отдельно; версия опубликована."""
    report = replace_geonames(migrated_db, COUNTRIES, CITIES, "geonames@2026-12-16", AS_OF)
    assert (report.countries, report.cities) == (3, {"c5000": 6, "c1000": 0, "c500": 1})
    again = replace_geonames(migrated_db, COUNTRIES, CITIES[:2], "geonames@2026-12-17", AS_OF)
    assert again.cities["c5000"] == 2  # новая версия подменяет каталог целиком
    with psycopg.connect(migrated_db) as conn:
        assert conn.execute("SELECT count(*) FROM catalog.city").fetchone() == (2,)


async def _search(conninfo: str, query: str) -> list[tuple[int, str]]:
    async with await psycopg.AsyncConnection.connect(conninfo) as conn:
        return [(m.geonameid, m.country_code) for m in await search_cities(conn, query, 5)]


async def test_prefix_search_latin_russian_and_ascii(catalog: str) -> None:
    """Начало имени — латиницей, по-русски и транслитерацией; крупнее город — выше."""
    assert await _search(catalog, "mos") == [(524901, "RU"), (5601538, "US"), (2, "US")]
    assert await _search(catalog, "москва") == [(524901, "RU"), (5601538, "US")]
    assert await _search(catalog, "франкфурт") == [(2925533, "DE")]
    assert await _search(catalog, "sao paulo") == [(5, "DE")]


async def test_districts_and_small_tiers_are_not_found(catalog: str) -> None:
    """Части городов (PPLX) и города вне c5000 в поиске не показываются."""
    assert await _search(catalog, "zamosk") == []
    assert await _search(catalog, "small vil") == []


async def test_fuzzy_search_after_prefix(catalog: str) -> None:
    """Опечатка находит город по близости триграмм; по двум буквам — только префикс."""
    async with await psycopg.AsyncConnection.connect(catalog) as conn:
        fuzzy = await search_cities(conn, "frankfrut", 5)
        short = await search_cities(conn, "zz", 5)
    assert [m.geonameid for m in fuzzy] == [2925533]
    assert 0 < fuzzy[0].score < 1
    assert short == []


async def test_special_characters_are_literal(catalog: str) -> None:
    """«%» и «_» в запросе — буквы, а не шаблон LIKE."""
    assert await _search(catalog, "m%") == []
    assert await _search(catalog, "m_s") == []


def test_city_points_for_map_layer(catalog: str) -> None:
    """Точки слоя: только города c5000 без частей городов, крупные — первыми."""
    with psycopg.connect(catalog) as conn:
        points = [(p.geonameid, p.country_code) for p in iter_city_points(conn)]
    assert points == [(524901, "RU"), (2925533, "DE"), (5601538, "US"), (5, "DE"), (2, "US")]
