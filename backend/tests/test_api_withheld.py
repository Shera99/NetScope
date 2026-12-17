"""Лицензионная политика fail-closed в API (D-29, 07 §2 п. 14, §8.2).

Разрешение набора приостановлено (``sources.data_source.status = suspended``): объект,
который держится на нём, — ``404``; поле из него — ``null`` с ``*_reason_code``; вариант
пути убирается; ETag меняется, чтобы закешированный ответ не подтверждался ``304``.
"""

from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from test_api_cards import api  # noqa: F401  (фикстура: RIB-вид, реестр AS, ребро)
from test_api_routes import _problem

ROUTE = {"a": "AS100", "b": "8.8.8.8"}


def _withhold(conninfo: str, code: str) -> None:
    with psycopg.connect(conninfo, autocommit=True) as conn:
        cur = conn.execute(
            "UPDATE sources.data_source SET status = 'suspended' WHERE code = %s", (code,)
        )
        assert cur.rowcount == 1, code


@pytest.mark.integration
def test_names_withheld_with_reason(api: TestClient, migrated_db: str) -> None:  # noqa: F811
    """iptoasn отозван: имена и страны AS — null с SOURCE_NOT_DISPLAYABLE, без атрибуции."""
    before = api.get("/v1/asns/3356")
    assert before.json()["data"]["name"] is not None
    _withhold(migrated_db, "iptoasn")

    card = api.get("/v1/asns/3356", headers={"If-None-Match": before.headers["ETag"]})
    assert card.status_code == 200  # ETag учитывает политику: не 304
    body = card.json()
    assert body["data"]["name"] is None
    assert body["data"]["country"] is None
    assert body["data"]["name_reason_code"] == "SOURCE_NOT_DISPLAYABLE"
    assert "iptoasn" not in {s["id"] for s in body["meta"]["sources"]}
    assert "iptoasn" not in {a["source_id"] for a in body["meta"]["attribution"]}

    neighbor = api.get("/v1/asns/15169/neighbors").json()["data"][0]
    assert (neighbor["name"], neighbor["name_reason_code"]) == (None, "SOURCE_NOT_DISPLAYABLE")

    route = api.get("/v1/routes", params=ROUTE).json()["data"]["items"][0]["route"]
    named = [n for n in route["path"]["nodes"] if n["asn"] in (3356, 15169)]
    assert all(n["name"] is None and n["registration_cc"] is None for n in named)
    assert all(n["name_reason_code"] == "SOURCE_NOT_DISPLAYABLE" for n in named)
    assert "iptoasn" not in {p["source_id"] for p in route["provenance"]}

    hits = api.get("/v1/search", params={"q": "GOOGLE"}).json()["data"]["results"]
    assert not [h for h in hits if h["type"] == "asn"]


@pytest.mark.integration
def test_routing_source_withheld(api: TestClient, migrated_db: str) -> None:  # noqa: F811
    """RIS отозван: путь, видимый только на rrc00, не выдаётся; карточки на RIB-виде — 404."""
    ready = api.get("/v1/routes", params=ROUTE).json()["data"]["items"][0]
    route_id = ready["route"]["route_id"]
    _withhold(migrated_db, "ripe_ris")

    item = api.get("/v1/routes", params=ROUTE).json()["data"]["items"][0]
    assert (item["status"], item["reason_code"], item["route"]) == (
        "unavailable",
        "SOURCE_NOT_DISPLAYABLE",
        None,
    )
    _problem(api.get(f"/v1/routes/{route_id}"), 404, "NOT_FOUND")
    _problem(api.get("/v1/asns/3356"), 404, "NOT_FOUND")
    _problem(api.get("/v1/asns/3356/neighbors"), 404, "NOT_FOUND")
    _problem(api.get("/v1/prefixes/8.8.8.0/24"), 404, "NOT_FOUND")
    # Адрес вне RIB-вида на нём не держится — карточка есть.
    assert api.get("/v1/ips/203.0.113.1").status_code == 200


@pytest.mark.integration
def test_other_collector_project_does_not_hide_path(
    api: TestClient,  # noqa: F811
    migrated_db: str,
) -> None:
    """RouteViews отозван: путь, наблюдаемый на сессии RIS, остаётся (provenance без RouteViews)."""
    _withhold(migrated_db, "routeviews")
    item = api.get("/v1/routes", params=ROUTE).json()["data"]["items"][0]
    assert item["status"] == "ready"
    versions = {p["source_id"]: p["dataset_version"] for p in item["route"]["provenance"]}
    assert versions == {"ripe_ris": "rrc00/bview.20261215.1600.gz", "iptoasn": "test"}


def _audit(conninfo: str) -> list[tuple[Any, ...]]:
    """Строки журнала: actor_type, action, decision, resource_type, payload, resource_id."""
    with psycopg.connect(conninfo, autocommit=True) as conn:
        return conn.execute(
            """
            SELECT actor_type, action, decision, resource_type, payload, resource_id
            FROM edge.audit_event ORDER BY id
            """
        ).fetchall()


@pytest.mark.integration
def test_withheld_values_are_audited_once(api: TestClient, migrated_db: str) -> None:  # noqa: F811
    """Скрытое поле пишется в edge.audit_event (07 §8.1) — одна запись на эндпоинт в час."""
    api.get("/v1/asns/3356")
    assert _audit(migrated_db) == []  # политика не сработала — журнал пуст
    _withhold(migrated_db, "iptoasn")
    for _ in range(3):
        assert api.get("/v1/asns/3356").status_code == 200
    api.get("/v1/asns/15169")  # тот же шаблон пути — та же запись
    assert _audit(migrated_db) == [
        (
            "anonymous",
            "license.source_not_displayable",
            "deny",
            "/v1/asns/{asn}",
            {"effect": "field_hidden", "source_set": ["iptoasn"]},
            None,  # объект не пишется: в пути бывает IP пользователя
        )
    ]


@pytest.mark.integration
def test_license_404_and_hidden_variant_are_audited(
    api: TestClient,  # noqa: F811
    migrated_db: str,
) -> None:
    """404 по причине лицензии (07 §8.2) и скрытый вариант пути пишутся в журнал."""
    _withhold(migrated_db, "ripe_ris")
    _problem(api.get("/v1/prefixes/8.8.8.0/24"), 404, "NOT_FOUND")
    api.get("/v1/routes", params=ROUTE)
    rows = {(r[3], r[4]["effect"], tuple(r[4]["source_set"])) for r in _audit(migrated_db)}
    assert ("/v1/prefixes/{network}/{length}", "not_found", ("ripe_ris",)) in rows
    assert ("/v1/routes", "variant_hidden", ("ripe_ris",)) in rows
    # В журнале нет запросов пользователя: ни адресов из ?a=/?b=, ни путей с IP.
    dump = repr(_audit(migrated_db))
    assert "8.8.8.8" not in dump and "AS100" not in dump
