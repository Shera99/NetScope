"""Контракт сравнения маршрутов: GET и POST /v1/routes/compare (07 §9.6, §11.9)."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_api_routes import INPUTS, SESSIONS, T0, _client, _problem, _rows

from netscope.app.api.routes_v1 import make_route_id, parse_route_id
from netscope.routing.public import build_rib_version

APP_ORIGIN = "http://127.0.0.1:5173"


@pytest.fixture
def api(migrated_db: str) -> Iterator[TestClient]:
    """Версия RIB-вида: AS100 видит 8.8.8.0/24 через 3356 и 15169, AS200 — 8.0.0.0/9 через 3356."""
    build_rib_version(migrated_db, SESSIONS, INPUTS, _rows, T0)
    with _client(migrated_db) as client:
        yield client


def _route_id(api: TestClient, a: str, b: str) -> str:
    item = api.get("/v1/routes", params={"a": a, "b": b}).json()["data"]["items"][0]
    assert item["status"] == "ready"
    return str(item["route_id"])


@pytest.mark.integration
def test_compare_by_ids_contract(api: TestClient) -> None:
    """Два маршрута к 8.8.8.8: общая AS3356, выравнивание, метрики 1b — null с причиной."""
    first, second = _route_id(api, "AS100", "8.8.8.8"), _route_id(api, "AS200", "8.8.8.8")
    r = api.get("/v1/routes/compare", params={"ids": f"{first},{second}"})
    assert r.status_code == 200
    body = r.json()
    data = body["data"]
    assert [(x["route_id"], x["label_index"]) for x in data["routes"]] == [(first, 1), (second, 2)]
    assert data["granularity"] == "as"
    assert [p["sequence"] for p in data["projections"]] == [[100, 3356, 15169], [200, 3356]]
    assert {p["method"] for p in data["projections"]} == {"as_chain_dedup"}
    metrics = data["metrics"][0]
    assert metrics["as_count"] == 3
    assert (metrics["hop_count"], metrics["hop_count_reason_code"]) == (None, "KIND_NOT_APPLICABLE")
    assert (metrics["rtt_lb_ms"], metrics["rtt_lb_reason_code"]) == (
        None,
        "ENDPOINT_NOT_POSITIONED",
    )
    assert metrics["rtt_ms"] == {"min": None, "p50": None, "reason_code": "KIND_NOT_APPLICABLE"}
    assert data["shared"]["as"] == [3356]
    assert data["shared"]["ixp_city_reason_code"] == "KIND_NOT_APPLICABLE"
    assert data["alignment"]["ops"] == [
        ["gap_a", 100],
        ["gap_b", 200],
        ["match", 3356],
        ["gap_a", 15169],
    ]
    assert data["alignment"]["length"] == 1
    assert data["similarity"] == {"jaccard": 0.25, "lcs": 0.333}
    assert [(p["a"], p["b"]) for p in data["pairs"]] == [(first, second)]
    assert data["observed_window"]["from"] == data["observed_window"]["to"]
    assert data["warnings"] == []
    assert {s["id"] for s in body["meta"]["sources"]} == {"ripe_ris", "routeviews"}
    assert body["meta"]["dataset_version"] is not None
    assert r.headers["Cloudflare-CDN-Cache-Control"].startswith("max-age=60")
    assert api.get(r.request.url, headers={"If-None-Match": r.headers["ETag"]}).status_code == 304


@pytest.mark.integration
def test_compare_three_routes_has_all_pairs(api: TestClient) -> None:
    """Три маршрута: три пары, общая для всех — AS3356."""
    ids = [
        _route_id(api, "AS100", "8.8.8.8"),
        _route_id(api, "AS200", "8.8.8.8"),
        _route_id(api, "AS100", "9.9.9.9"),
    ]
    data = api.get("/v1/routes/compare", params={"ids": ",".join(ids)}).json()["data"]
    assert len(data["pairs"]) == 3
    assert data["shared"]["as"] == [3356]
    partial = {p["asn"]: p["route_ids"] for p in data["shared"]["as_partial"]}
    assert partial == {100: [ids[0], ids[2]]}


@pytest.mark.integration
def test_compare_by_specs_and_mixed(api: TestClient) -> None:
    """POST по спецификациям даёт те же маршруты, что GET; можно смешивать со route_id."""
    second = _route_id(api, "AS200", "8.8.8.8")
    r = api.post(
        "/v1/routes/compare",
        json={"routes": [{"a": "AS100", "b": "8.8.8.8"}, {"route_id": second}]},
        headers={"Origin": APP_ORIGIN},
    )
    assert r.status_code == 200
    assert r.headers["Cache-Control"] == "no-store"
    data = r.json()["data"]
    assert data["routes"][0]["route_id"] == _route_id(api, "AS100", "8.8.8.8")
    assert data["routes"][1]["route_id"] == second
    assert data["shared"]["as"] == [3356]


@pytest.mark.integration
def test_old_release_id_is_recomputed(api: TestClient) -> None:
    """Идентификатор с заменённым выпуском пересчитывается: superseded_route_id у маршрута."""
    current = _route_id(api, "AS100", "8.8.8.8")
    spec, _release = parse_route_id(current)
    old = make_route_id(spec["a"], spec["b"], spec["e"], 1_000_000)
    data = api.get(
        "/v1/routes/compare", params={"ids": f"{old},{_route_id(api, 'AS200', '8.8.8.8')}"}
    ).json()["data"]
    assert data["routes"][0]["route_id"] == current
    assert data["routes"][0]["superseded_route_id"] == old


@pytest.mark.integration
@pytest.mark.parametrize(
    ("ids", "status", "code"),
    [
        ("{a}", 422, "VALIDATION_ERROR"),  # один маршрут
        ("{a},{a}", 422, "VALIDATION_ERROR"),  # тот же маршрут дважды
        (",".join(["{a}"] * 9), 422, "VALIDATION_ERROR"),  # больше восьми
        ("{a},m.msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM.0", 401, "AUTH_REQUIRED"),  # measured — 1b
        ("{a},r1.garbage.1", 404, "NOT_FOUND"),
    ],
)
def test_compare_by_ids_errors(api: TestClient, ids: str, status: int, code: str) -> None:
    """Число маршрутов, повторы, m.-идентификаторы и испорченные id."""
    a = _route_id(api, "AS100", "8.8.8.8")
    _problem(api.get("/v1/routes/compare", params={"ids": ids.format(a=a)}), status, code)


@pytest.mark.integration
def test_long_url_is_414(api: TestClient) -> None:
    """URL длиннее 2 КБ — 414 URI_TOO_LONG: клиент переходит на POST."""
    a = _route_id(api, "AS100", "8.8.8.8")
    _problem(
        api.get("/v1/routes/compare", params={"ids": a + "," + "x" * 2100}), 414, "URI_TOO_LONG"
    )


@pytest.mark.integration
def test_spec_without_route_is_422_with_pointer(api: TestClient) -> None:
    """Пара без маршрута (B вне RIB) — 422 с указанием элемента запроса."""
    r = api.post(
        "/v1/routes/compare",
        json={"routes": [{"a": "AS100", "b": "8.8.8.8"}, {"a": "AS100", "b": "203.0.113.1"}]},
    )
    problem = _problem(r, 422, "VALIDATION_ERROR")
    assert problem["errors"][0]["pointer"] == "routes[1]"
    assert problem["errors"][0]["code"] == "TARGET_NOT_IN_RIB"


@pytest.mark.integration
@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({"Origin": "https://evil.example"}, 403),
        ({"Origin": APP_ORIGIN, "Sec-Fetch-Site": "cross-site"}, 403),
        ({"Origin": APP_ORIGIN, "Sec-Fetch-Site": "same-origin"}, 200),
        ({}, 200),  # не браузер: Origin нет, подделать запрос чужой страницей нельзя
    ],
)
def test_post_origin_rules(api: TestClient, headers: dict[str, str], status: int) -> None:
    """Анонимный POST (07 §5.3): чужой Origin и кросс-сайтовый запрос — 403 CSRF_FAILED."""
    r = api.post(
        "/v1/routes/compare",
        json={"routes": [{"a": "AS100", "b": "8.8.8.8"}, {"a": "AS200", "b": "8.8.8.8"}]},
        headers=headers,
    )
    if status == 403:
        _problem(r, 403, "CSRF_FAILED")
    else:
        assert r.status_code == 200


@pytest.mark.integration
def test_post_rejects_unknown_fields_and_kinds(api: TestClient) -> None:
    """В фазе 1a только logical_observed и гранулярность as; лишние поля — 422."""
    two = [{"a": "AS100", "b": "8.8.8.8"}, {"a": "AS200", "b": "8.8.8.8"}]
    bad: list[dict[str, Any]] = [
        {"routes": two, "granularity": "ixp"},
        {"routes": [{**two[0], "kind": "measured"}, two[1]]},
        {"routes": [{**two[0], "extra": 1}, two[1]]},
        {"routes": two[:1]},
    ]
    for body in bad:
        _problem(api.post("/v1/routes/compare", json=body), 422, "VALIDATION_ERROR")


@pytest.mark.integration
def test_compare_without_rib_is_503(migrated_db: str) -> None:
    """Нет опубликованной версии RIB-вида — 503 DATA_REBUILDING."""
    with _client(migrated_db) as client:
        r = client.post(
            "/v1/routes/compare",
            json={"routes": [{"a": "AS100", "b": "8.8.8.8"}, {"a": "AS200", "b": "8.8.8.8"}]},
        )
    _problem(r, 503, "DATA_REBUILDING")
