"""Каталог подводных кабелей NetScope: ``catalog.cable`` и ``catalog.cable_landing``.

Данные — два файла в пакете: ``data/cables.json`` (факты, правятся вручную: каждый кабель со
ссылками на открытые источники) и ``data/cables_geo.json`` (точки GeoNames и линии, их строит
``tools/build_cables.py``). Линии условны: это не трассы кабелей. Загрузка не ходит в сеть и
подменяет каталог целиком. Данные TeleGeography и производные от них не используются (03 §6.5).
"""

import difflib
import hashlib
import json
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import psycopg
from psycopg import Connection
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from netscope.common.db import AsyncConn, fetch_all, fetch_one
from netscope.sources.public import (
    SourceId,
    published_version_label,
    retire_other_versions,
    set_dataset_status,
    sync_registry,
    upsert_dataset_version,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CableStatus = Literal["active", "planned"]
_SLUG = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class CableDataError(RuntimeError):
    """Файлы каталога не согласованы: линии построены по другим фактам."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class LandingFact(_Strict):
    """Точка высадки: населённый пункт; ``lat``/``lon`` — чтобы найти его в GeoNames.

    ``approximate`` — посёлка в выгрузке GeoNames нет, на карте стоят эти же координаты.
    """

    key: str
    place: str
    country: str = Field(pattern=r"^[A-Z]{2}$")
    lat: float
    lon: float
    approximate: bool = False


class CableFact(_Strict):
    """Факты о кабеле; ``chains`` — порядок точек вдоль магистрали и ответвлений."""

    id: str = Field(pattern=_SLUG)
    name: str
    status: CableStatus
    rfs_year: int | None = Field(ge=1980, le=2035)
    length_km: int | None = Field(gt=0)
    owners: list[str]
    landings: list[LandingFact] = Field(min_length=2)
    chains: list[list[str]] = Field(min_length=1)
    # False — часть городов источники не подтверждают (известна страна или сведения косвенные).
    landings_confirmed: bool = True
    sources: list[HttpUrl] = Field(min_length=1)
    note: str | None

    @model_validator(mode="after")
    def _chains_cover_landings(self) -> "CableFact":
        keys = [x.key for x in self.landings]
        used = {k for chain in self.chains for k in chain}
        if len(set(keys)) != len(keys) or used != set(keys) or min(map(len, self.chains)) < 2:
            raise ValueError(f"{self.id}: цепочки и точки высадки не совпадают")
        return self


class CableFacts(_Strict):
    """Файл ``cables.json``."""

    as_of: datetime
    cables: list[CableFact]

    @model_validator(mode="after")
    def _unique_ids(self) -> "CableFacts":
        if len({c.id for c in self.cables}) != len(self.cables):
            raise ValueError("id кабелей повторяются")
        return self


class LandingPlace(_Strict):
    """Точка высадки с координатами города GeoNames (``geonameid`` нет — приблизительными)."""

    name: str
    country: str
    geonameid: int | None
    lon: float
    lat: float


class CableGeometry(_Strict):
    """Точки и линии кабеля (куски по 180-му меридиану уже разрезаны)."""

    landings: list[LandingPlace]
    lines: list[list[tuple[float, float]]]


class CableGeo(_Strict):
    """Файл ``cables_geo.json``."""

    facts_sha256: str
    # Из чего построены линии и точки: файл суши Natural Earth и версия GeoNames.
    built_from: dict[str, str] = Field(default_factory=dict)
    cables: dict[str, CableGeometry]


@dataclass(frozen=True, slots=True)
class CableLoadReport:
    """Итог загрузки каталога."""

    version: str
    cables: int
    landings: int
    loaded: bool = True  # False — эта версия уже была


@dataclass(frozen=True, slots=True)
class CableLine:
    """Кабель для слоя карты."""

    feature_id: int
    cable_id: str
    name: str
    status: CableStatus
    geometry: dict[str, Any]  # GeoJSON MultiLineString


@dataclass(frozen=True, slots=True)
class LandingPoint:
    """Населённый пункт, где выходят на берег кабели каталога, для слоя карты."""

    feature_id: int  # geonameid; посёлка в GeoNames нет — хеш имени и страны
    name: str
    country_code: str
    cables: tuple[str, ...]  # названия кабелей по алфавиту
    lon: float
    lat: float


@dataclass(frozen=True, slots=True)
class CableLanding:
    """Точка высадки в карточке кабеля."""

    name: str
    country_code: str
    lon: float
    lat: float


@dataclass(frozen=True, slots=True)
class Cable:
    """Карточка кабеля."""

    cable_id: str
    name: str
    status: CableStatus
    rfs_year: int | None
    length_km: int | None
    owners: tuple[str, ...]
    source_urls: tuple[str, ...]
    landings_confirmed: bool
    landings: tuple[CableLanding, ...]


@dataclass(frozen=True, slots=True)
class CableMatch:
    """Кабель, найденный по названию."""

    cable_id: str
    name: str
    rfs_year: int | None
    owners: tuple[str, ...]
    score: float  # 0–1


# Опечатка в названии: доля совпавших символов, с которой кабель ещё считается похожим.
_FUZZY = 0.8
# Длиннее названий в каталоге не бывает: остаток запроса не сравнивается.
_MAX_KEY = 48


def feature_id(key: str) -> int:
    """Целый id объекта в тайлах: 31 бит хеша — не меняется при правке каталога."""
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:4]) >> 1


def read_cable_files(directory: Path = DATA_DIR) -> tuple[CableFacts, CableGeo, str]:
    """Читает и сверяет оба файла; третье значение — метка версии.

    Raises:
        CableDataError: факты изменили, а линии не перестроили.
    """
    raw_facts = (directory / "cables.json").read_bytes()
    raw_geo = (directory / "cables_geo.json").read_bytes()
    facts = CableFacts.model_validate_json(raw_facts)
    geo = CableGeo.model_validate_json(raw_geo)
    if geo.facts_sha256 != hashlib.sha256(raw_facts).hexdigest() or set(geo.cables) != {
        c.id for c in facts.cables
    }:
        raise CableDataError("cables_geo.json построен по другим фактам: tools/build_cables.py")
    digest = hashlib.sha256(raw_facts + raw_geo).hexdigest()[:10]
    return facts, geo, f"cables@{facts.as_of:%Y-%m-%d}-{digest}"


def load_cables(
    conninfo: str, directory: Path = DATA_DIR, *, if_new: bool = False
) -> CableLoadReport:
    """Подменяет каталог кабелей содержимым файлов в одной транзакции.

    ``if_new`` — ничего не делать, если эта версия уже загружена (``loaded=False``).
    """
    facts, geo, version = read_cable_files(directory)
    as_of = facts.as_of if facts.as_of.tzinfo else facts.as_of.replace(tzinfo=UTC)
    total = sum(len(x.landings) for x in geo.cables.values())
    with psycopg.connect(conninfo, autocommit=True) as conn, conn.transaction():
        sync_registry(conn)
        code = SourceId.NETSCOPE_CABLES.value
        if if_new and published_version_label(conn, code) == version:
            return CableLoadReport(version, len(facts.cables), total, loaded=False)
        dv_id = upsert_dataset_version(conn, code, version, as_of, "building")
        conn.execute("DELETE FROM catalog.cable")
        with conn.cursor() as cur:
            for c in facts.cables:
                shape = geo.cables[c.id]
                cur.execute(
                    "INSERT INTO catalog.cable (cable_id, feature_id, name, status, rfs_year, "
                    "length_km, owners, source_urls, landings_confirmed, geom, dataset_version_id) "
                    "VALUES (%s, %s, %s, "
                    "%s, %s, %s, %s, %s, %s, ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326), %s)",
                    (
                        c.id,
                        feature_id(c.id),
                        c.name,
                        c.status,
                        c.rfs_year,
                        c.length_km,
                        c.owners,
                        [str(u) for u in c.sources],
                        c.landings_confirmed,
                        json.dumps({"type": "MultiLineString", "coordinates": shape.lines}),
                        dv_id,
                    ),
                )
                cur.executemany(
                    "INSERT INTO catalog.cable_landing (cable_id, position, name, country_code, "
                    "geonameid, geom) VALUES (%s, %s, %s, %s, %s, "
                    "ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
                    [
                        (c.id, i, p.name, p.country, p.geonameid, p.lon, p.lat)
                        for i, p in enumerate(shape.landings)
                    ],
                )
        counts = {"cables": len(facts.cables), "landings": total}
        set_dataset_status(conn, [dv_id], "published", counts)
        retire_other_versions(conn, code, dv_id)
    return CableLoadReport(version, len(facts.cables), total)


def iter_cable_lines(conn: Connection[Any]) -> Iterator[CableLine]:
    """Линии кабелей для тайлов."""
    rows = conn.execute(
        "SELECT feature_id, cable_id, name, status, ST_AsGeoJSON(geom, 4) "
        "FROM catalog.cable ORDER BY cable_id"
    ).fetchall()
    for fid, cable_id, name, status, geometry in rows:
        yield CableLine(int(fid), cable_id, name, status, json.loads(geometry))


def iter_landing_points(conn: Connection[Any]) -> Iterator[LandingPoint]:
    """Точки высадки для тайлов: один населённый пункт — одна точка на все его кабели."""
    rows = conn.execute(
        "SELECT l.geonameid, string_agg(DISTINCT l.name, ' / '), min(l.country_code), "
        "array_agg(DISTINCT c.name), "
        "ST_X(min(l.geom::text)::geometry), ST_Y(min(l.geom::text)::geometry) "
        "FROM catalog.cable_landing l JOIN catalog.cable c USING (cable_id) "
        "GROUP BY l.geonameid, CASE WHEN l.geonameid IS NULL "
        "THEN l.name || '|' || l.country_code END "
        "ORDER BY l.geonameid, min(l.name)"
    ).fetchall()
    for gid, name, cc, cables, lon, lat in rows:
        fid = int(gid) if gid is not None else feature_id(f"{name}|{cc}")
        yield LandingPoint(fid, name, cc, tuple(cables), float(lon), float(lat))


async def cable_by_id(conn: AsyncConn, cable_id: str) -> Cable | None:
    """Кабель с точками высадки по порядку; нет в каталоге — None."""
    row = await fetch_one(
        conn,
        "SELECT name, status, rfs_year, length_km, owners, source_urls, landings_confirmed "
        "FROM catalog.cable WHERE cable_id = %s",
        (cable_id,),
    )
    if row is None:
        return None
    landings = await fetch_all(
        conn,
        "SELECT name, country_code, ST_X(geom), ST_Y(geom) FROM catalog.cable_landing "
        "WHERE cable_id = %s ORDER BY position",
        (cable_id,),
    )
    name, status, rfs_year, length_km, owners, urls, confirmed = row
    return Cable(
        cable_id,
        name,
        status,
        rfs_year,
        length_km,
        tuple(owners),
        tuple(urls),
        confirmed,
        tuple(CableLanding(n, cc, float(x), float(y)) for n, cc, x, y in landings),
    )


def name_key(text: str) -> str:
    """Название для сравнения: без регистра, диакритики, пробелов и знаков («AC-1» → «ac1»)."""
    plain = unicodedata.normalize("NFKD", text).casefold()
    return "".join(ch for ch in plain if ch.isalnum())


def name_score(query: str, name: str) -> float:
    """Близость названия к запросу (оба — ``name_key``); 0 — не подходит.

    Точное совпадение, начало, середина, затем опечатка (от трёх символов: у коротких
    названий похоже всё).
    """
    if not query:
        return 0.0
    if name == query:
        return 1.0
    if name.startswith(query):
        return 0.9
    if query in name:
        return 0.8
    if len(query) < 3:
        return 0.0
    # Недописанное название с опечаткой сравнивается с началом такой же длины.
    # Быстрые верхние оценки отсекают явно непохожее до полного сравнения (запрос — до 128
    # символов, названий — сотни, а поиск идёт на каждый ввод).
    ratio = 0.0
    for part in (name, name[: len(query)]):
        matcher = difflib.SequenceMatcher(None, query, part)
        if matcher.real_quick_ratio() >= _FUZZY and matcher.quick_ratio() >= _FUZZY:
            ratio = max(ratio, matcher.ratio())
    return round(0.7 * ratio, 3) if ratio >= _FUZZY else 0.0


async def search_cables(conn: AsyncConn, query: str, limit: int) -> list[CableMatch]:
    """Кабели по названию, близкие — выше. Каталог — сотни строк: сравнение здесь, без индекса."""
    key = name_key(query)[:_MAX_KEY]
    if not key:
        return []
    rows = await fetch_all(conn, "SELECT cable_id, name, rfs_year, owners FROM catalog.cable")
    scored = [
        CableMatch(cable_id, name, year, tuple(owners), score)
        for cable_id, name, year, owners in rows
        if (score := name_score(key, name_key(name))) > 0
    ]
    return sorted(scored, key=lambda c: (-c.score, c.name))[:limit]
