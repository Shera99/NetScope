"""Каталог подводных кабелей: файлы пакета, загрузка, слой тайлов, карточка API."""

import hashlib
import itertools
import json
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_api_routes import _client, _problem

from netscope.catalog._internal.cables import (
    CableFact,
    name_key,
    name_score,
    read_cable_files,
)
from netscope.catalog.public import (
    CableDataError,
    iter_cable_lines,
    iter_landing_points,
    load_cables,
)
from netscope.sources.public import published_version_label
from netscope.tiles.public import CABLES, public_dir, publish_manifest

NOW = datetime(2026, 12, 20, tzinfo=UTC)


def _fact(cable_id: str, keys: list[str], **extra: Any) -> dict[str, Any]:
    return {
        "id": cable_id,
        "name": cable_id.upper(),
        "status": "active",
        "rfs_year": 2018,
        "length_km": 6600,
        "owners": ["Meta"],
        "landings": [
            {"key": k, "place": k.title(), "country": "US", "lat": 1.0, "lon": 2.0} for k in keys
        ],
        "chains": [keys],
        "sources": ["https://example.org/x"],
        "note": None,
        **extra,
    }


def _write(directory: Path, cables: list[dict[str, Any]]) -> Path:
    directory.mkdir(exist_ok=True)
    raw = json.dumps({"as_of": "2026-12-20T00:00:00Z", "cables": cables}).encode()
    places = {"east": (5, 36.0, -75.0), "west": (6, 43.0, -2.0), "fiji": (7, -18.0, 178.0)}
    geo = {
        c["id"]: {
            "landings": [
                {
                    "name": x["place"],
                    "country": x["country"],
                    "geonameid": places[x["key"]][0],
                    "lat": places[x["key"]][1],
                    "lon": places[x["key"]][2],
                }
                for x in c["landings"]
            ],
            "lines": [[[-75.0, 36.0], [-40.0, 42.0], [-2.0, 43.0]]],
        }
        for c in cables
    }
    (directory / "cables.json").write_bytes(raw)
    (directory / "cables_geo.json").write_text(
        json.dumps({"facts_sha256": hashlib.sha256(raw).hexdigest(), "cables": geo})
    )
    return directory


@pytest.fixture
def files(tmp_path: Path) -> Path:
    """Два кабеля с общей точкой east."""
    return _write(
        tmp_path / "cables",
        [
            _fact("marea", ["east", "west"]),
            _fact("pacific-1", ["east", "fiji"], rfs_year=None, landings_confirmed=False),
        ],
    )


def test_package_files_are_consistent() -> None:
    """Файлы пакета: линии построены по этим фактам, координаты в пределах мира."""
    facts, geo, version = read_cable_files()
    assert version.startswith("cables@")
    for cable in facts.cables:
        shape = geo.cables[cable.id]
        assert len(shape.landings) == len(cable.landings)
        assert shape.lines, cable.id
        for line in shape.lines:
            assert len(line) >= 2
            assert all(-180 <= x <= 180 and -90 <= y <= 90 for x, y in line), cable.id
            # Скачок долготы — линия не разрезана по 180-му меридиану.
            assert all(abs(a[0] - b[0]) < 180 for a, b in itertools.pairwise(line))


def test_package_sources_are_allowed() -> None:
    """Закрытые данные и копии карт TeleGeography, а также Wikipedia источниками быть не могут."""
    banned = (
        "telegeography",
        "submarinecablemap",
        "kmcd.dev",
        "infrapedia",
        "submarinenetworks",
        "fibrecities",
        "commsupdate",
        # Wikipedia — указатель на первоисточник, не источник (решение владельца 2026-12-22).
        "wikipedia.org",
    )
    facts, _, _ = read_cable_files()
    for cable in facts.cables:
        for url in cable.sources:
            assert url.scheme in ("https", "http"), cable.id
            assert not any(b in str(url).lower() for b in banned), (cable.id, url)


def test_chains_must_cover_landings() -> None:
    with pytest.raises(ValidationError, match="цепочки"):
        CableFact.model_validate(_fact("x", ["east", "west"], chains=[["east", "fiji"]]))


def test_geometry_of_other_facts_is_rejected(files: Path) -> None:
    facts = files / "cables.json"
    facts.write_text(facts.read_text().replace("MAREA", "Marea"))
    with pytest.raises(CableDataError):
        read_cable_files(files)


@pytest.mark.integration
def test_load_layer_and_reload(migrated_db: str, files: Path, tmp_path: Path) -> None:
    """Загрузка, слой с атрибуцией обоих наборов; та же версия не грузится, новая — подменяет."""
    report = load_cables(migrated_db, files)
    assert (report.cables, report.landings, report.loaded) == (2, 4, True)
    assert load_cables(migrated_db, files, if_new=True).loaded is False
    with psycopg.connect(migrated_db) as conn:
        assert [c.cable_id for c in iter_cable_lines(conn)] == ["marea", "pacific-1"]
        assert [(p.name, p.cables, p.lon) for p in iter_landing_points(conn)] == [
            ("East", ("MAREA", "PACIFIC-1"), -75.0),
            ("West", ("MAREA",), -2.0),
            ("Fiji", ("PACIFIC-1",), 178.0),
        ]
    publish_manifest(migrated_db, tmp_path, "/tiles", now=NOW)
    current = json.loads((public_dir(tmp_path) / "current.json").read_text(encoding="utf-8"))
    layer = next(x for x in current["layers"] if x["id"] == "cables")
    assert (layer["available"], layer["incomplete"]) == (True, True)
    assert layer["version"].endswith(f"-{CABLES.revision}")
    assert [a["source_id"] for a in layer["attribution"]] == ["netscope_cables", "geonames"]

    _write(files, [_fact("marea", ["east", "west"])])
    assert load_cables(migrated_db, files, if_new=True).loaded is True
    with psycopg.connect(migrated_db) as conn:
        assert [c.cable_id for c in iter_cable_lines(conn)] == ["marea"]


@pytest.fixture
def api(migrated_db: str, files: Path) -> Iterator[TestClient]:
    load_cables(migrated_db, files)
    with _client(migrated_db) as client:
        yield client


@pytest.mark.integration
def test_cable_card(api: TestClient) -> None:
    """Карточка: факты, точки по порядку, условная геометрия, ссылки; ETag → 304."""
    r = api.get("/v1/cables/marea")
    assert r.status_code == 200
    card = r.json()["data"]
    assert (card["name"], card["rfs_year"], card["length_km"]) == ("MAREA", 2018, 6600)
    assert [x["name"] for x in card["landings"]] == ["East", "West"]
    assert card["geometry_kind"] == "schematic"
    assert card["landings_confirmed"] is True
    weak = api.get("/v1/cables/pacific-1").json()["data"]
    assert weak["landings_confirmed"] is False
    assert card["references"] == ["https://example.org/x"]
    assert card["source_set"] == ["geonames", "netscope_cables"]
    assert {a["source_id"] for a in r.json()["meta"]["attribution"]} == set(card["source_set"])
    again = api.get("/v1/cables/marea", headers={"If-None-Match": r.headers["ETag"]})
    assert again.status_code == 304


@pytest.mark.integration
def test_cable_card_errors(api: TestClient, migrated_db: str) -> None:
    _problem(api.get("/v1/cables/unknown"), 404, "NOT_FOUND")
    _problem(api.get("/v1/cables/Bad_Id"), 422, "VALIDATION_ERROR")
    with psycopg.connect(migrated_db, autocommit=True) as conn:
        conn.execute("UPDATE sources.data_source SET status = 'withdrawn' WHERE code = 'geonames'")
    _problem(api.get("/v1/cables/marea"), 404, "NOT_FOUND")


@pytest.mark.parametrize(
    ("query", "name", "found"),
    [
        ("marea", "MAREA", True),
        ("sea me we 5", "SEA-ME-WE 5", True),
        ("ac1", "AC-1", True),
        ("optica", "Fibra Óptica Austral", True),
        ("aae", "Asia-Africa-Europe 1 (AAE-1)", True),
        ("jupitr", "JUPITER", True),  # опечатка
        ("mareaa", "MAREA", True),
        ("tokyo", "Topaz", False),
        ("pi", "JUPITER", True),  # короткий запрос — только вхождение
        ("xx", "AC-1", False),
        ("x" * 128, "JUPITER", False),  # длинный мусор отсекается быстро
        ("echo", "AEConnect-1 (AEC-1)", False),
        ("--", "AC-1", False),
    ],
)
def test_name_score(query: str, name: str, found: bool) -> None:
    assert (name_score(name_key(query), name_key(name)) > 0) is found


def test_name_score_order() -> None:
    """Точное название выше начала, начало — выше середины, опечатка — ниже всех."""
    scores = [
        name_score("jupiter", n) for n in ("jupiter", "jupiternorth", "newjupiter", "jupitor")
    ]
    assert scores == sorted(scores, reverse=True)
    assert len(set(scores)) == 4


@pytest.mark.integration
def test_search_finds_cable(api: TestClient, migrated_db: str) -> None:
    """Кабель в /v1/search: id карточки, год и владельцы; фильтр типов и отзыв набора."""
    params = {"q": "Pacific 1", "types": "asn,cable"}
    r = api.get("/v1/search", params=params)
    (hit,) = r.json()["data"]["results"]
    assert (hit["type"], hit["id"], hit["label"]) == ("cable", "pacific-1", "PACIFIC-1")
    assert hit["sublabel"] == "Meta"  # года нет — только владельцы
    assert hit["source_set"] == ["geonames", "netscope_cables"]
    assert api.get(f"/v1/cables/{hit['id']}").status_code == 200
    marea = api.get("/v1/search", params={"q": "marea"}).json()["data"]["results"]
    assert marea[0]["sublabel"] == "2018 · Meta"
    assert api.get("/v1/search", params={"q": "marea", "types": "asn"}).json()["data"] == {
        "results": []
    }
    with psycopg.connect(migrated_db, autocommit=True) as conn:
        conn.execute(
            "UPDATE sources.data_source SET status = 'withdrawn' WHERE code = 'netscope_cables'"
        )
    assert api.get("/v1/search", params=params).json()["data"]["results"] == []


@pytest.mark.integration
def test_geonames_withdrawn_hides_layer(migrated_db: str, files: Path, tmp_path: Path) -> None:
    """Точки высадки — координаты GeoNames: его отзыв снимает слой, как и карточку (fail-closed)."""
    load_cables(migrated_db, files)
    with psycopg.connect(migrated_db, autocommit=True) as conn:
        conn.execute("UPDATE sources.data_source SET status = 'withdrawn' WHERE code = 'geonames'")
    report = publish_manifest(migrated_db, tmp_path, "/tiles", now=NOW)
    assert ("cables", "SOURCE_NOT_DISPLAYABLE") in report.unavailable


@pytest.mark.integration
def test_rollback_restores_old_catalog_once(migrated_db: str, tmp_path: Path) -> None:
    """Откат выкладки: прежний каталог снова в работе (версия, данные, ETag), второй старт — без
    повторной загрузки."""
    old = _write(tmp_path / "old", [_fact("marea", ["east", "west"])])
    new = _write(
        tmp_path / "new", [_fact("marea", ["east", "west"]), _fact("echo", ["east", "fiji"])]
    )
    first = load_cables(migrated_db, old)
    load_cables(migrated_db, new)
    back = load_cables(migrated_db, old, if_new=True)
    assert (back.loaded, back.version) == (True, first.version)
    assert load_cables(migrated_db, old, if_new=True).loaded is False
    with psycopg.connect(migrated_db) as conn:
        assert [c.cable_id for c in iter_cable_lines(conn)] == ["marea"]
        assert published_version_label(conn, "netscope_cables") == first.version


@pytest.mark.integration
def test_approximate_landings_are_grouped_by_place(migrated_db: str, tmp_path: Path) -> None:
    """Посёлок не из GeoNames (geonameid нет) — своя точка; у одной точки — все имена посёлков."""
    files = _write(
        tmp_path / "c", [_fact("marea", ["east", "west"]), _fact("echo", ["east", "west"])]
    )
    geo = json.loads((files / "cables_geo.json").read_text())
    for landing in geo["cables"]["echo"]["landings"]:
        if landing["name"] == "West":
            landing["geonameid"] = None
    geo["cables"]["echo"]["landings"][0]["name"] = "East Bay"
    (files / "cables_geo.json").write_text(json.dumps(geo))
    load_cables(migrated_db, files)
    with psycopg.connect(migrated_db) as conn:
        points = sorted((p.name, p.cables, p.feature_id) for p in iter_landing_points(conn))
    east, west_gn, west_approx = points[0], *sorted(points[1:], key=lambda x: x[2] != 6)
    assert east[:2] == ("East / East Bay", ("ECHO", "MAREA"))  # одна точка, оба названия
    assert west_gn == ("West", ("MAREA",), 6)  # город GeoNames: id точки — geonameid
    assert west_approx[:2] == ("West", ("ECHO",))  # без GeoNames — отдельная точка со своим id
    assert west_approx[2] not in (5, 6)
