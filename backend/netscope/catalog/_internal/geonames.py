"""Страны и города GeoNames в схеме ``catalog`` (06 §7, D-23).

Запись — синхронный psycopg (пакетная загрузка); новая версия GeoNames подменяет каталог
целиком в одной транзакции: читатели видят либо старый, либо новый набор. Чтение для API
(поиск городов) — ``AsyncConnection`` вызывающего; точки городов для тайлов — синхронно.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

import psycopg
from psycopg import Connection

from netscope.common.db import AsyncConn, fetch_all
from netscope.sources.public import (
    SourceId,
    set_dataset_status,
    sync_registry,
    upsert_dataset_version,
)

CityTier = Literal["c5000", "c1000", "c500"]

# Не города для поиска и слоя: части городов (районы, PPLX — в cities5000 их тысячи, иначе
# наведение в центре Москвы даёт «Zamoskvorech'ye»), исторические, заброшенные и
# разрушенные поселения. В каталоге они остаются: нужны привязке по имени.
_NOT_A_CITY = "('PPLX', 'PPLH', 'PPLQ', 'PPLW')"


@dataclass(frozen=True, slots=True)
class CountryRow:
    """Страна из ``countryInfo.txt``."""

    country_code: str
    name: str
    name_ru: str | None
    geonameid: int | None
    continent: str | None


@dataclass(frozen=True, slots=True)
class CityRow:
    """Город из ``cities500/1000/5000`` (поля 06 §7)."""

    geonameid: int
    name: str
    asciiname: str
    name_ru: str | None
    country_code: str
    admin1: str | None
    population: int
    feature_code: str
    timezone: str | None
    tier: CityTier
    lon: float
    lat: float


@dataclass(frozen=True, slots=True)
class CatalogReport:
    """Итог загрузки версии GeoNames."""

    dataset_version_id: int
    countries: int
    cities: dict[str, int]  # tier → число городов


@dataclass(frozen=True, slots=True)
class CityMatch:
    """Город в результатах поиска."""

    geonameid: int
    name: str
    name_ru: str | None
    country_code: str
    country_name: str
    population: int
    lon: float
    lat: float
    score: float  # 1 — имя начинается с запроса; иначе близость триграмм


@dataclass(frozen=True, slots=True)
class CityPoint:
    """Город для слоя карты: минимум свойств (D-08)."""

    geonameid: int
    name: str
    country_code: str
    population: int
    lon: float
    lat: float


def replace_geonames(
    conninfo: str,
    countries: Iterable[CountryRow],
    cities: Iterable[CityRow],
    version_label: str,
    data_as_of: datetime,
) -> CatalogReport:
    """Загружает версию GeoNames и подменяет ею каталог стран и городов.

    Города, чья страна не в ``countries``, отбрасываются (FK); их число не учитывается.
    """
    by_tier: dict[str, int] = {"c5000": 0, "c1000": 0, "c500": 0}
    with psycopg.connect(conninfo, autocommit=True) as conn, conn.transaction():
        sync_registry(conn)
        dv_id = upsert_dataset_version(
            conn, SourceId.GEONAMES.value, version_label, data_as_of, "building"
        )
        conn.execute("TRUNCATE catalog.city, catalog.country")
        codes: set[str] = set()
        with conn.cursor().copy(
            "COPY catalog.country (country_code, name, name_ru, geonameid, continent, "
            "dataset_version_id) FROM STDIN"
        ) as copy:
            for c in countries:
                copy.write_row((c.country_code, c.name, c.name_ru, c.geonameid, c.continent, dv_id))
                codes.add(c.country_code)
        conn.execute(
            "CREATE TEMP TABLE city_stage (geonameid bigint, name text, asciiname text, "
            "name_ru text, country_code char(2), admin1 text, population bigint, "
            "feature_code text, timezone text, tier text, lon float8, lat float8) "
            "ON COMMIT DROP"
        )
        with conn.cursor().copy("COPY city_stage FROM STDIN") as copy:
            for r in cities:
                if r.country_code not in codes:
                    continue
                copy.write_row(
                    (
                        r.geonameid,
                        r.name,
                        r.asciiname,
                        r.name_ru,
                        r.country_code,
                        r.admin1,
                        r.population,
                        r.feature_code,
                        r.timezone,
                        r.tier,
                        r.lon,
                        r.lat,
                    )
                )
                by_tier[r.tier] += 1
        conn.execute(
            """
            INSERT INTO catalog.city (geonameid, name, asciiname, name_ru, country_code,
              admin1, population, feature_code, timezone, tier, geom, dataset_version_id)
            SELECT geonameid, name, asciiname, name_ru, country_code, admin1, population,
              feature_code, timezone, tier, ST_SetSRID(ST_MakePoint(lon, lat), 4326), %s
            FROM city_stage
            """,
            (dv_id,),
        )
        set_dataset_status(conn, [dv_id], "published", {"countries": len(codes), **by_tier})
    with psycopg.connect(conninfo, autocommit=True) as conn:
        conn.execute("ANALYZE catalog.country")
        conn.execute("ANALYZE catalog.city")
    return CatalogReport(dataset_version_id=dv_id, countries=len(codes), cities=by_tier)


# Поиск в два шага (бюджет поиска — p95 ≤ 100 мс, 07 §11.1):
# 1) имя начинается с запроса — частичные индексы text_pattern_ops, крупные города выше;
# 2) только если результатов мало — близость триграмм (GIN gin_trgm_ops): всей строки
#    («%», порог 0,3 — «tokio» → Tokyo) или слова внутри имени («<%», порог 0,6 —
#    «frankfrut» → Frankfurt am Main). «%» с параметрами экранирован как «%%».
_COLUMNS = """
SELECT c.geonameid, c.name, c.name_ru, c.country_code, co.name, c.population,
       ST_X(c.geom), ST_Y(c.geom)"""

_PREFIX = (
    _COLUMNS
    + """, 1.0
FROM catalog.city c JOIN catalog.country co USING (country_code)
WHERE c.tier = 'c5000' AND c.feature_code NOT IN """
    + _NOT_A_CITY
    + """
  AND (lower(c.name) LIKE %(p)s OR lower(c.asciiname) LIKE %(p)s OR lower(c.name_ru) LIKE %(p)s)
ORDER BY c.population DESC, c.geonameid
LIMIT %(limit)s
"""
)

_FUZZY = (
    _COLUMNS
    + """,
       greatest(similarity(lower(c.name), %(q)s), similarity(lower(c.asciiname), %(q)s),
                coalesce(similarity(lower(c.name_ru), %(q)s), 0),
                word_similarity(%(q)s, lower(c.name)), word_similarity(%(q)s, lower(c.asciiname)),
                coalesce(word_similarity(%(q)s, lower(c.name_ru)), 0)) AS sim
FROM catalog.city c JOIN catalog.country co USING (country_code)
WHERE c.tier = 'c5000' AND c.feature_code NOT IN """
    + _NOT_A_CITY
    + """
  AND (lower(c.name) %% %(q)s OR lower(c.asciiname) %% %(q)s OR lower(c.name_ru) %% %(q)s
       OR %(q)s <%% lower(c.name) OR %(q)s <%% lower(c.asciiname) OR %(q)s <%% lower(c.name_ru))
  AND c.geonameid <> ALL(%(seen)s)
ORDER BY sim DESC, c.population DESC, c.geonameid
LIMIT %(limit)s
"""
)

_FUZZY_MIN_LEN = 3  # по двум буквам близость триграмм бессмысленна


def _like_prefix(text: str) -> str:
    """Шаблон LIKE «начинается с» с экранированием служебных символов."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"{escaped}%"


async def search_cities(conn: AsyncConn, query: str, limit: int) -> list[CityMatch]:
    """Города (``c5000``, D-23): сначала по началу имени, затем по близости.

    Имена — латиницей, ASCII-транслитерацией (``asciiname``) и по-русски (``name_ru``).
    """
    q = query.strip().lower()
    if len(q) < 2:
        return []
    rows = list(await fetch_all(conn, _PREFIX, {"p": _like_prefix(q), "limit": limit}))
    if len(rows) < limit and len(q) >= _FUZZY_MIN_LEN:
        seen = [int(r[0]) for r in rows]
        rows += await fetch_all(conn, _FUZZY, {"q": q, "seen": seen, "limit": limit - len(rows)})
    return [
        CityMatch(
            geonameid=int(r[0]),
            name=str(r[1]),
            name_ru=r[2],
            country_code=str(r[3]),
            country_name=str(r[4]),
            population=int(r[5]),
            lon=float(r[6]),
            lat=float(r[7]),
            score=round(float(r[8]), 3),
        )
        for r in rows
    ]


def iter_city_points(conn: Connection[Any], tier: CityTier = "c5000") -> Iterator[CityPoint]:
    """Города слоя карты по убыванию населения (сначала крупные — им ранний zoom).

    Курсор клиентский: городов ``c5000`` ≈ 70 тыс., строки короткие.
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT geonameid, name, country_code, population, ST_X(geom), ST_Y(geom) "
            "FROM catalog.city WHERE tier = %s AND feature_code NOT IN "
            + _NOT_A_CITY
            + " ORDER BY population DESC, geonameid",
            (tier,),
        )
        for r in cur:
            yield CityPoint(int(r[0]), str(r[1]), str(r[2]), int(r[3]), float(r[4]), float(r[5]))
