"""Омнипоиск: классификация ввода и контракт GET /v1/search (07 §11.1)."""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from test_api_routes import INPUTS, SESSIONS, T0, _client, _problem, _rows
from test_catalog import CITIES, COUNTRIES

from netscope.catalog.public import replace_geonames
from netscope.routing.public import AsRecord, build_rib_version, replace_as_registry
from netscope.search.public import classify


@pytest.mark.parametrize(
    ("query", "kind"),
    [
        ("AS6939", "asn"),
        ("as 6939", "asn"),
        ("6939", "asn"),
        ("8.8.8.8", "ip"),
        ("2001:db8::1", "ip"),
        ("8.8.8.0/24", "prefix"),
        ("8.8.8.1/24", "prefix"),
        ("hurricane", "text"),
        ("google.com", "text"),
    ],
)
def test_classify(query: str, kind: str) -> None:
    """Номер AS, IP, префикс или текст; hostname — текст (DNS не резолвится)."""
    assert classify(query) == kind


@pytest.fixture
def api(migrated_db: str) -> Iterator[TestClient]:
    """API на тестовой базе: RIB-вид и реестр AS."""
    build_rib_version(migrated_db, SESSIONS, INPUTS, _rows, T0)
    replace_as_registry(
        migrated_db,
        [
            AsRecord(3356, "LEVEL3 - Level 3 Parent, LLC", "US"),
            AsRecord(15169, "GOOGLE - Google LLC", "US"),
            AsRecord(19281, "QUAD9-AS-1 - Quad9", "US"),
            AsRecord(6939, "HURRICANE - Hurricane Electric LLC", "US"),
        ],
        "test",
        T0,
    )
    with _client(migrated_db) as client:
        yield client


@pytest.mark.integration
def test_search_asn_by_number_and_name(api: TestClient) -> None:
    """AS по номеру — точное совпадение; по имени — без учёта регистра."""
    by_number = api.get("/v1/search", params={"q": "AS15169"}).json()["data"]["results"]
    assert [(r["type"], r["id"], r["label"]) for r in by_number] == [("asn", "15169", "AS15169")]
    assert by_number[0]["sublabel"] == "GOOGLE - Google LLC · US"
    by_name = api.get("/v1/search", params={"q": "google"}).json()
    assert [r["id"] for r in by_name["data"]["results"]] == ["15169"]
    assert {s["id"] for s in by_name["meta"]["sources"]} == {"iptoasn"}


@pytest.mark.integration
def test_search_ip_gives_covering_prefix_and_origin(api: TestClient) -> None:
    """IP — покрывающий префикс RIB-вида (самый специфичный) и его origin."""
    r = api.get("/v1/search", params={"q": "8.8.8.8"})
    assert r.status_code == 200
    results = r.json()["data"]["results"]
    assert [(x["type"], x["id"]) for x in results] == [("ip", "8.8.8.8"), ("prefix", "8.8.8.0/24")]
    assert results[0]["sublabel"] == "8.8.8.0/24 · origin AS15169"
    assert r.headers["Cache-Control"] == "public, max-age=0"


@pytest.mark.integration
def test_search_types_filter_and_limit(api: TestClient) -> None:
    """types ограничивает типы; limit — число результатов на тип."""
    only_prefix = api.get("/v1/search", params={"q": "8.8.8.8", "types": "prefix"}).json()
    assert [x["type"] for x in only_prefix["data"]["results"]] == ["prefix"]
    many = api.get("/v1/search", params={"q": "LLC", "limit": 1}).json()["data"]["results"]
    assert len(many) == 1


@pytest.mark.integration
def test_search_city_with_position_and_attribution(api: TestClient, migrated_db: str) -> None:
    """Город: id gn_<geonameid>, русское имя и страна в подписи, координаты, атрибуция GeoNames."""
    replace_geonames(
        migrated_db, COUNTRIES, CITIES, "geonames@2026-12-16", datetime(2026, 12, 16, tzinfo=UTC)
    )
    body = api.get("/v1/search", params={"q": "москва", "types": "city"}).json()
    first = body["data"]["results"][0]
    assert (first["type"], first["id"], first["label"]) == ("city", "gn_524901", "Moscow")
    assert first["sublabel"] == "Москва · Russia"
    assert first["pos"] == {"lon": 37.6, "lat": 55.7}
    assert [s["id"] for s in body["meta"]["sources"]] == ["geonames"]
    assert body["meta"]["attribution"][0]["text"] == "Cities: GeoNames"
    networks = api.get("/v1/search", params={"q": "google"}).json()["data"]["results"]
    assert all(r.get("pos") is None for r in networks)


@pytest.mark.integration
@pytest.mark.parametrize(
    "params", [{"q": "a"}, {"q": "google", "types": "planet"}, {"q": "google", "limit": 11}]
)
def test_search_validation(api: TestClient, params: dict[str, str | int]) -> None:
    """Короткий запрос, неизвестный тип и limit > 10 — 422 VALIDATION_ERROR."""
    _problem(api.get("/v1/search", params=params), 422, "VALIDATION_ERROR")
