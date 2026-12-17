"""Контракт «Источники и атрибуция»: GET /v1/sources и /v1/sources/{id} (07 §11.14)."""

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_api_routes import INPUTS, SESSIONS, T0, _client, _problem, _rows

from netscope.routing.public import AsRecord, build_rib_version, replace_as_registry
from netscope.sources.public import SOURCES


@pytest.fixture
def api(migrated_db: str) -> Iterator[TestClient]:
    """RIB-вид из дампов на T0 (давно — degraded) и свежий реестр AS (active)."""
    build_rib_version(migrated_db, SESSIONS, INPUTS, _rows, T0)
    replace_as_registry(migrated_db, [AsRecord(3356, "LEVEL3", "US")], "test", datetime.now(UTC))
    with _client(migrated_db) as client:
        yield client


def _by_id(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {i["id"]: i for i in items}


@pytest.mark.integration
def test_sources_list_contract(api: TestClient) -> None:
    """Все источники реестра по порядку; лицензия, атрибуция, версия, свежесть, статус."""
    r = api.get("/v1/sources")
    assert r.status_code == 200
    body = r.json()
    assert [i["id"] for i in body["data"]] == [s.value for s in SOURCES]
    items = _by_id(body["data"])

    ris = items["ripe_ris"]
    assert ris["kind"] == "external"
    assert ris["dataset_version"] == "bview.20261215.1600.gz"
    assert ris["collectors"] == ["rrc00"]
    assert ris["data_as_of"].startswith("2026-12-15T16:00:00")
    assert ris["status"] == "degraded"  # дамп старше порога 10 ч
    assert ris["update_cadence"] == "8h"
    assert ris["license"]["code"] == "RIPE-NCC-TOS"
    attribution = ris["attribution"]
    assert (attribution["text"], attribution["url"]) == (
        "Data: RIPE NCC RIS",
        "https://www.ripe.net/ris",
    )
    # Обязательное описание RIS дословно; логотип RIPE NCC — после согласия comms@ripe.net.
    assert attribution["notice"].startswith("The RIPE Routing Information Service (RIS)")
    assert attribution["logo_url"] is None
    rv = items["routeviews"]["attribution"]
    assert rv["text"].endswith("Use of this data is subject to the CC BY 4.0 license.")
    assert "archive.routeviews.org" in rv["notice"]
    assert rv["logo_url"] == "/logos/routeviews.svg"

    rib = items["netscope_rib"]
    assert rib["kind"] == "derived"
    assert rib["derived_from"] == ["ripe_ris", "routeviews"]
    assert rib["collectors"] == []
    # Момент данных производного набора — самый старый вход, а не время сборки.
    assert rib["data_as_of"].startswith("2026-12-15T16:00:00")

    assert items["iptoasn"]["status"] == "active"
    assert items["iptoasn"]["license"]["cite_required"] is False
    # DB-IP не загружен — версии нет, источник не свежий.
    assert (items["dbip_lite"]["dataset_version"], items["dbip_lite"]["status"]) == (
        None,
        "degraded",
    )
    # Статичная подложка не устаревает.
    assert (items["natural_earth"]["update_cadence"], items["natural_earth"]["status"]) == (
        None,
        "active",
    )

    meta = body["meta"]
    assert meta["dataset_version"] is not None
    assert meta["page"] == {"limit": 50, "has_more": False}
    assert meta["sources"] == [] and meta["attribution"] == []
    assert "ripe_ris" in meta["data_as_of"] and "dbip_lite" not in meta["data_as_of"]
    assert body["links"]["next"] is None
    assert r.headers["Cloudflare-CDN-Cache-Control"].startswith("max-age=300")


@pytest.mark.integration
def test_sources_pagination(api: TestClient) -> None:
    """Курсорная пагинация 07 §3.3: links.next ведёт на следующую страницу."""
    first = api.get("/v1/sources", params={"limit": 3}).json()
    assert len(first["data"]) == 3
    assert first["meta"]["page"] == {"limit": 3, "has_more": True}
    seen = [i["id"] for i in first["data"]]
    link = first["links"]["next"]
    while link:
        page = api.get(link).json()
        seen += [i["id"] for i in page["data"]]
        link = page["links"]["next"]
    assert seen == [s.value for s in SOURCES]
    _problem(api.get("/v1/sources", params={"cursor": "junk"}), 422, "VALIDATION_ERROR")
    _problem(api.get("/v1/sources", params={"limit": 0}), 422, "VALIDATION_ERROR")


@pytest.mark.integration
def test_source_by_id(api: TestClient) -> None:
    """Один источник; неизвестный — 404, недопустимый id — 422."""
    r = api.get("/v1/sources/routeviews")
    assert r.status_code == 200
    src = r.json()["data"]
    assert (src["id"], src["license"]["code"], src["collectors"]) == (
        "routeviews",
        "CC-BY-4.0",
        ["route-views2"],
    )
    _problem(api.get("/v1/sources/peeringdb"), 404, "NOT_FOUND")
    _problem(api.get("/v1/sources/Bad-Id"), 422, "VALIDATION_ERROR")


@pytest.mark.integration
def test_sources_etag_follows_content(api: TestClient, migrated_db: str) -> None:
    """304 по If-None-Match; новая версия справочника меняет ETag без нового выпуска."""
    r = api.get("/v1/sources")
    etag = r.headers["ETag"]
    assert api.get("/v1/sources", headers={"If-None-Match": etag}).status_code == 304
    replace_as_registry(migrated_db, [AsRecord(3356, "LEVEL3", "US")], "test-2", datetime.now(UTC))
    again = api.get("/v1/sources", headers={"If-None-Match": etag})
    assert again.status_code == 200
    assert again.headers["ETag"] != etag


@pytest.mark.integration
def test_sources_without_data(migrated_db: str) -> None:
    """Пустая база: реестр в коде всё равно перечислен, версий нет, выпуска нет."""
    with _client(migrated_db) as client:
        body = client.get("/v1/sources").json()
    assert [i["id"] for i in body["data"]] == [s.value for s in SOURCES]
    assert body["meta"]["dataset_version"] is None
    assert all(i["dataset_version"] is None for i in body["data"])
