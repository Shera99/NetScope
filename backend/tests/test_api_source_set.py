"""``source_set`` на значениях ответа (07 §8.1, 06 §6.3, D-29).

Инварианты для каждого ответа: набор отсортирован, без повторов и неизвестных
идентификаторов; всё, что названо в значениях, есть в ``meta.sources`` и атрибуции;
отозванного набора нет ни в одном значении. Отдельно — S3: путь выбран по странам из
DB-IP (и iptoasn), поэтому они — предки пути и при отзыве в выборе не участвуют.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_api_ff04 import LEVELS, B, api  # noqa: F401  (фикстура: данные для S0–S4)
from test_api_withheld import _withhold

from netscope.sources.public import SourceId

KNOWN = {s.value for s in SourceId}
ARCHIVES = {"ripe_ris", "routeviews"}
COMPARE = {"routes": [{"a": "AS64510", "b": B}, {"a": "AS100", "b": B}]}


def _source_sets(value: Any) -> Iterator[list[str]]:
    """Все ``source_set`` внутри ответа, на любой глубине."""
    if isinstance(value, dict):
        for key, inner in value.items():
            if key == "source_set":
                yield inner
            else:
                yield from _source_sets(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _source_sets(inner)


def _check(body: dict[str, Any]) -> set[str]:
    """Инварианты ответа; возвращает все названные в значениях наборы."""
    sets = list(_source_sets(body["data"]))
    assert sets, "в ответе нет ни одного source_set"
    for s in sets:
        assert s == sorted(set(s))
        assert set(s) <= KNOWN
    named = {x for s in sets for x in s}
    assert named <= {s["id"] for s in body["meta"]["sources"]}
    assert named <= {a["source_id"] for a in body["meta"]["attribution"]}
    return named


def _route(client: TestClient, a: str) -> tuple[dict[str, Any], dict[str, Any]]:
    body = client.get("/v1/routes", params={"a": a, "b": B}).json()
    return body, body["data"]["items"][0]["route"]


@pytest.mark.integration
@pytest.mark.parametrize(
    "path",
    [
        "/v1/asns/64510",
        "/v1/asns/3356/neighbors",
        "/v1/asns/15169/prefixes",
        "/v1/prefixes/8.8.8.0/24",
        "/v1/ips/8.8.8.8",
        "/v1/ips/10.0.0.1",
        "/v1/search?q=EXAMPLE",
        "/v1/search?q=8.8.8.8",
    ],
)
def test_source_set_matches_meta(api: TestClient, path: str) -> None:  # noqa: F811
    """Карточки, списки и поиск: source_set есть и согласован с meta."""
    response = api.get(path)
    assert response.status_code == 200, response.text
    assert _check(response.json())


@pytest.mark.integration
@pytest.mark.parametrize("a", LEVELS)
def test_route_source_set_matches_provenance(api: TestClient, a: str) -> None:  # noqa: F811
    """На каждом уровне S0–S4: предки пути и узлов — ровно те, что в provenance."""
    body, route = _route(api, a)
    _check(body)
    path = route["path"]
    assert set(path["source_set"]) & ARCHIVES  # путь всегда держится на архивах BGP
    assert path["nodes"]
    for node in path["nodes"]:
        assert set(path["source_set"]) <= set(node["source_set"])
        assert ("iptoasn" in node["source_set"]) >= bool(node["name"])
    places = {"dbip_lite"} if route["source_endpoint"]["place"] else set()
    places |= {"dbip_lite"} if route["destination_endpoint"]["place"] else set()
    nodes = {x for n in path["nodes"] for x in n["source_set"]}
    assert nodes | places == {p["source_id"] for p in route["provenance"]}


@pytest.mark.integration
def test_s3_names_country_sources(api: TestClient) -> None:  # noqa: F811
    """S3: страна сессий — DB-IP, страна A — iptoasn; оба названы и атрибутированы."""
    body, route = _route(api, "AS64510")
    assert route["representativeness"]["level"] == "S3"
    substitution = route["source_endpoint"]["substitution"]
    assert {"dbip_lite", "iptoasn"} <= set(substitution["source_set"])
    assert {"dbip_lite", "iptoasn"} <= set(route["path"]["source_set"])
    assert {"dbip_lite", "iptoasn"} <= {a["source_id"] for a in body["meta"]["attribution"]}
    # У других уровней путь от справочников не зависит.
    assert set(_route(api, "AS100")[1]["path"]["source_set"]) <= ARCHIVES


@pytest.mark.integration
@pytest.mark.parametrize("code", ["dbip_lite", "iptoasn"])
def test_s3_not_chosen_by_withheld_source(
    api: TestClient,  # noqa: F811
    migrated_db: str,
    code: str,
) -> None:
    """Отозван справочник стран — S3 по нему не выбирается (ADF §3.5), остаётся S4."""
    route_id = _route(api, "AS64510")[1]["route_id"]
    _withhold(migrated_db, code)
    body, route = _route(api, "AS64510")
    assert route["representativeness"]["level"] == "S4"
    assert code not in _check(body)
    assert api.get(f"/v1/routes/{route_id}").status_code == 404  # путь S3 больше не выдаётся


@pytest.mark.integration
def test_compare_source_set(api: TestClient) -> None:  # noqa: F811
    """Сравнение: у метрик — предки своего маршрута, у итога — объединение."""
    response = api.post("/v1/routes/compare", json=COMPARE)
    assert response.status_code == 200, response.text
    body = response.json()
    _check(body)
    s3, s0 = (set(m["source_set"]) for m in body["data"]["metrics"])
    assert "dbip_lite" in s3
    assert s0 <= ARCHIVES
    assert set(body["data"]["source_set"]) == s3 | s0


@pytest.mark.integration
def test_same_as_route_has_provenance(api: TestClient) -> None:  # noqa: F811
    """A и B в одной AS: пути нет, но origin префикса — из архивов, и они названы (FF-04)."""
    body, route = _route(api, "AS15169")
    _check(body)
    assert len(route["path"]["nodes"]) == 1
    assert set(route["path"]["source_set"]) & ARCHIVES
    assert route["provenance"]
    assert route["vantage_point"]["collector"] is None  # путь никто не наблюдал
    assert route["vantage_point"]["observed_by"] == 0
    assert api.get(f"/v1/routes/{route['route_id']}").status_code == 200
