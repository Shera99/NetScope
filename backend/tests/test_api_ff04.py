"""FF-04 (ADF §2.6, 07 §17 п. 3): поля маршрута на каждом уровне подстановки S0–S4.

У каждого готового маршрута — ``kind``, ``provenance``, ``confidence``,
``representativeness``, ``dataset_version``; в одном наборе нет смешанного ``kind``; то же
у ``GET /v1/routes/{route_id}``. Уровни задаются данными: S0 — сессия самой A, S1 — путь
через A, S2 — наблюдаемый stub с upstream-кандидатом, S3 — сессия той же страны
(регистрация A по iptoasn, гео сессии по DB-IP), S4 — общий хвост.
"""

from collections.abc import Iterator
from datetime import date
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb
from test_api_routes import INPUTS, SESSIONS, T0, _client, _rows

from netscope.geo.public import DbipRow, replace_dbip
from netscope.routing.public import AsRecord, build_rib_version, replace_as_registry

B = "8.8.8.8"
LEVELS = {"AS100": "S0", "AS3356": "S1", "AS64500": "S2", "AS64510": "S3", "AS64999": "S4"}
FF04 = ("kind", "provenance", "confidence", "representativeness")


@pytest.fixture
def api(migrated_db: str) -> Iterator[TestClient]:
    """RIB-вид двух сессий; stub 64500 за 3356; AS64510 зарегистрирована в стране сессий."""
    build_rib_version(migrated_db, SESSIONS, INPUTS, _rows, T0)
    replace_as_registry(migrated_db, [AsRecord(64510, "EXAMPLE-NET", "DE")], "test", T0)
    # Сессии 10.0.0.1 и 10.0.0.2 — в DE: для AS64510 это S3 (та же страна).
    replace_dbip(
        migrated_db,
        [DbipRow("10.0.0.0", "10.255.255.255", "DE", None, "Frankfurt", 50.1, 8.7)],
        "test",
        T0,
    )
    with psycopg.connect(migrated_db, autocommit=True) as conn:
        conn.execute(
            "INSERT INTO routing.as_adjacency (asn_a, asn_b, valid, n_collectors, n_peers, "
            "first_seen, last_seen, position_stats, open_version) "
            "VALUES (3356, 64500, daterange(%s, NULL), 2, 5, %s, %s, %s, 1)",
            (
                date(2026, 12, 15),
                date(2026, 12, 15),
                date(2026, 12, 15),
                Jsonb({"a_left_of_b": 9, "b_left_of_a": 0, "n_peers": 5, "n_collectors": 2}),
            ),
        )
        conn.execute(
            "INSERT INTO routing.as_position (asn, n_transit, n_origin, transit_degree, "
            "dataset_version_id) VALUES (64500, 0, 3, 0, 1)"
        )
    with _client(migrated_db) as client:
        yield client


def _check_route(route: dict[str, Any], dataset_version: int) -> None:
    for field in FF04:
        assert route[field], field
    assert route["kind"] == "logical_observed"
    assert route["route_id"].rsplit(".", 1)[1] == str(dataset_version)
    for p in route["provenance"]:
        assert p["source_id"] and p["dataset_version"] and p["license_code"]
    assert route["confidence"]["level"] == route["final_level"]


@pytest.mark.integration
@pytest.mark.parametrize(("a", "level"), LEVELS.items())
def test_ff04_on_every_substitution_level(api: TestClient, a: str, level: str) -> None:
    """RouteSet и маршрут по route_id несут поля FF-04; kind в наборе один."""
    body = api.get("/v1/routes", params={"a": a, "b": B}).json()
    data, meta = body["data"], body["meta"]
    assert data["dataset_version"] == meta["dataset_version"] is not None
    ready = [i for i in data["items"] if i["status"] == "ready"]
    assert ready, data["items"]
    assert {i["kind"] for i in data["items"]} == {"logical_observed"}  # нет смешанного kind
    assert {i["route"]["representativeness"]["level"] for i in ready} == {level}
    for item in ready:
        _check_route(item["route"], meta["dataset_version"])

    one = api.get(f"/v1/routes/{ready[0]['route']['route_id']}").json()
    assert one["meta"]["dataset_version"] == meta["dataset_version"]
    _check_route(one["data"], meta["dataset_version"])
    assert one["data"]["representativeness"]["level"] == level
