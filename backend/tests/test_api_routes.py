"""Контракт GET /v1/routes и OpenAPI (07 §9.5, §11.7, §13.8)."""

import base64
import json
from collections.abc import Iterable, Iterator, Sequence
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import PostgresDsn

from netscope.app.api.main import create_app
from netscope.common.config import Settings
from netscope.routing.public import PathSession, RawRibRow, RibInput, build_rib_version
from netscope.sources.public import SourceId

T0 = datetime(2026, 12, 15, 16, 0, tzinfo=UTC)
SESSIONS = [
    PathSession("rrc00", SourceId.RIPE_RIS, "10.0.0.1", 100, 4),
    PathSession("route-views2", SourceId.ROUTEVIEWS, "10.0.0.2", 200, 4),
]
INPUTS = [
    RibInput("rrc00", SourceId.RIPE_RIS, "bview.20261215.1600.gz", T0),
    RibInput("route-views2", SourceId.ROUTEVIEWS, "rib.20261215.1600.bz2", T0),
]
ROWS: dict[str, list[RawRibRow]] = {
    "rrc00": [
        ("10.0.0.1", "8.8.8.0/24", "100 3356 15169", T0.timestamp()),
        ("10.0.0.1", "9.9.9.0/24", "100 3356 19281", T0.timestamp()),
    ],
    "route-views2": [
        ("10.0.0.2", "8.0.0.0/9", "200 3356", T0.timestamp()),
        ("10.0.0.2", "9.9.9.0/24", "200 19282", T0.timestamp()),  # MOAS у 9.9.9.0/24
    ],
}


def _rows(inp: RibInput) -> Iterable[Sequence[RawRibRow]]:
    return [ROWS[inp.collector]]


def _client(conninfo: str) -> TestClient:
    url = conninfo.replace("postgresql://", "postgresql+psycopg://", 1)
    return TestClient(create_app(Settings(database_url=PostgresDsn(url))))


@pytest.fixture
def api(migrated_db: str) -> Iterator[TestClient]:
    """Клиент API на тестовой базе с опубликованной версией RIB-вида."""
    build_rib_version(migrated_db, SESSIONS, INPUTS, _rows, T0)
    with _client(migrated_db) as client:
        yield client


@pytest.mark.integration
def test_route_set_contract(api: TestClient) -> None:
    """Каждый маршрут несёт kind, provenance, confidence, representativeness, dataset_version."""
    r = api.get("/v1/routes", params={"a": "AS100", "b": "8.8.8.8"})
    assert r.status_code == 200
    body = r.json()
    data, meta = body["data"], body["meta"]
    assert meta["request_id"].startswith("req_")
    assert meta["request_id"] == r.headers["X-Request-ID"]
    assert data["dataset_version"] == meta["dataset_version"]
    item = data["items"][0]
    assert (item["status"], item["kind"], item["rank"]) == ("ready", "logical_observed", 1)
    route = item["route"]
    for field in ("kind", "provenance", "confidence", "representativeness"):
        assert route[field]
    assert route["kind"] == "logical_observed"
    assert route["final_level"] == route["confidence"]["level"]
    nodes = route["path"]["nodes"]
    assert all("registration_cc" in n for n in nodes)
    assert "place" in data["source_endpoint"] and "place" in data["destination_endpoint"]
    assert [(n["asn"], n["role"]) for n in nodes] == [
        (100, "source"),
        (3356, "transit"),
        (15169, "origin"),
    ]
    assert all(s["geometry_kind"] == "schematic" for s in route["path"]["segments"])
    assert {s["id"] for s in meta["sources"]} == {"ripe_ris"}
    # provenance — версия одного источника (07 §9.3): дамп коллектора, а не номер выпуска.
    assert [(p["source_id"], p["dataset_version"]) for p in route["provenance"]] == [
        ("ripe_ris", "rrc00/bview.20261215.1600.gz")
    ]
    # route_id обратим: r1.<base64url(spec)>.<release_id> (S5-47)
    prefix, token, release = route["route_id"].split(".")
    spec = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
    assert (prefix, int(release)) == ("r1", meta["dataset_version"])
    assert (spec["a"], spec["b"], spec["k"]) == ("AS100", "8.8.8.8", "lo")


@pytest.mark.integration
def test_cache_headers_and_etag(api: TestClient) -> None:
    """Публичный GET: CDN-срок только в Cloudflare-CDN-Cache-Control, без s-maxage; ETag и 304."""
    r = api.get("/v1/routes", params={"a": "AS100", "b": "8.8.8.8"})
    assert r.headers["Cache-Control"] == "public, max-age=0"
    cdn = r.headers["Cloudflare-CDN-Cache-Control"]
    assert "max-age=60" in cdn and "stale-if-error=14400" in cdn
    assert all("s-maxage" not in v for v in r.headers.values())
    again = api.get(
        "/v1/routes",
        params={"b": "8.8.8.8", "a": "AS100"},  # другой порядок — тот же ключ
        headers={"If-None-Match": r.headers["ETag"]},
    )
    assert again.status_code == 304
    assert again.content == b""


@pytest.mark.integration
def test_target_not_in_rib_is_unavailable_item(api: TestClient) -> None:
    """Цель вне RIB — элемент unavailable при статусе 200 (07 §11.7)."""
    r = api.get("/v1/routes", params={"a": "AS100", "b": "203.0.113.1"})
    assert r.status_code == 200
    item = r.json()["data"]["items"][0]
    assert (item["status"], item["reason_code"], item["route"]) == (
        "unavailable",
        "TARGET_NOT_IN_RIB",
        None,
    )


def _problem(r: Any, status: int, code: str) -> dict[str, Any]:
    assert r.status_code == status
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.headers["Cache-Control"] == "no-store"
    body: dict[str, Any] = r.json()
    assert body["code"] == code
    assert body["request_id"] == r.headers["X-Request-ID"]
    return body


@pytest.mark.integration
def test_ambiguous_source_is_422_with_candidates(api: TestClient) -> None:
    """MOAS у префикса точки A — 422 ENDPOINT_AMBIGUOUS с кандидатами."""
    body = _problem(
        api.get("/v1/routes", params={"a": "9.9.9.9", "b": "8.8.8.8"}), 422, "ENDPOINT_AMBIGUOUS"
    )
    assert {c["asn"] for c in body["candidates"]} == {19281, 19282}


@pytest.mark.integration
def test_place_needs_network_choice(api: TestClient) -> None:
    """Город вместо сети — 422 ENDPOINT_NEEDS_NETWORK_CHOICE."""
    _problem(
        api.get("/v1/routes", params={"a": "Moscow", "b": "8.8.8.8"}),
        422,
        "ENDPOINT_NEEDS_NETWORK_CHOICE",
    )


@pytest.mark.integration
@pytest.mark.parametrize(
    ("params", "pointer"),
    [
        ({"a": "AS100"}, "b"),
        ({"a": "AS100", "b": "8.8.8.8", "at": "2026-01-01"}, "at"),
    ],
)
def test_validation_errors_are_problems(
    api: TestClient, params: dict[str, str], pointer: str
) -> None:
    """Ошибки валидации — Problem VALIDATION_ERROR с параметром, без сырого detail FastAPI."""
    body = _problem(api.get("/v1/routes", params=params), 422, "VALIDATION_ERROR")
    assert body["errors"][0]["pointer"] == pointer
    assert "detail" not in body or isinstance(body["detail"], str)


@pytest.mark.integration
def test_asn_out_of_range_is_validation_error(api: TestClient) -> None:
    """Номер AS длиннее 32 бит — 422 VALIDATION_ERROR, а не «это место» (NEEDS_NETWORK_CHOICE)."""
    _problem(
        api.get("/v1/routes", params={"a": "AS99999999999", "b": "8.8.8.8"}),
        422,
        "VALIDATION_ERROR",
    )


@pytest.mark.integration
def test_data_rebuilding_is_503(migrated_db: str) -> None:
    """Нет опубликованной версии — 503 DATA_REBUILDING с Retry-After."""
    with _client(migrated_db) as client:
        r = client.get("/v1/routes", params={"a": "AS100", "b": "8.8.8.8"})
    body = _problem(r, 503, "DATA_REBUILDING")
    assert r.headers["Retry-After"] == "30" and body["retry_after"] == 30


def _schema() -> dict[str, Any]:
    url = "postgresql+psycopg://nobody:nothing@127.0.0.1:1/none"
    with TestClient(create_app(Settings(database_url=PostgresDsn(url)))) as client:
        schema: dict[str, Any] = client.get("/v1/openapi.json").json()
    return schema


def test_openapi_operations_documented() -> None:
    """У операций summary, tags, operationId, описание и Problem-примеры ошибок (07 §13.8)."""
    schema = _schema()
    assert "/healthz" not in schema["paths"] and "/readyz" not in schema["paths"]
    for path, ops in schema["paths"].items():
        for method, op in ops.items():
            where = f"{method.upper()} {path}"
            assert op.get("summary") and op.get("tags") and op.get("operationId"), where
            assert op.get("description"), where
            for status, resp in op["responses"].items():
                if status.startswith(("4", "5")):
                    assert "application/problem+json" in resp["content"], where
                    assert resp["content"]["application/problem+json"]["examples"], where
    assert set(schema["components"]["securitySchemes"]) == {"cookieAuth", "bearerAuth", "csrfToken"}


def test_openapi_fields_have_descriptions_and_examples() -> None:
    """Каждое поле схем ответа — с описанием; скалярные поля — с примером (07 §13.4)."""
    missing = []
    for name, comp in _schema()["components"]["schemas"].items():
        for field, prop in comp.get("properties", {}).items():
            if not prop.get("description"):
                missing.append(f"{name}.{field}: description")
            nested = (
                "$ref" in prop
                or "items" in prop
                or ("anyOf" in prop and any("$ref" in x for x in prop["anyOf"]))
            )
            if not nested and "examples" not in prop and "additionalProperties" not in prop:
                missing.append(f"{name}.{field}: examples")
    assert missing == []


@pytest.mark.integration
def test_route_by_id_roundtrip(api: TestClient) -> None:
    """route_id из RouteSet открывает тот же маршрут (07 §11.8)."""
    item = api.get("/v1/routes", params={"a": "AS100", "b": "8.8.8.8"}).json()["data"]["items"][0]
    r = api.get(f"/v1/routes/{item['route_id']}")
    assert r.status_code == 200
    body = r.json()
    assert body["data"]["route_id"] == item["route_id"]
    assert body["data"]["kind"] == "logical_observed"
    assert body["meta"]["superseded_route_id"] is None
    assert r.headers["Cache-Control"] == "public, max-age=0"


@pytest.mark.integration
def test_route_by_id_superseded(api: TestClient) -> None:
    """Выпуск из идентификатора заменён — пересчёт на текущем выпуске (правило superseded)."""
    item = api.get("/v1/routes", params={"a": "AS100", "b": "8.8.8.8"}).json()["data"]["items"][0]
    prefix, token, release = item["route_id"].split(".")
    old = f"{prefix}.{token}.{int(release) - 1}"
    body = api.get(f"/v1/routes/{old}").json()
    assert body["data"]["route_id"] == item["route_id"]
    assert body["meta"]["superseded_route_id"] == old


@pytest.mark.integration
@pytest.mark.parametrize("bad", ["r1.garbage.1", "x1.e30.1", "r1.e30.1"])
def test_route_by_id_not_found(api: TestClient, bad: str) -> None:
    """Испорченный или неизвестный идентификатор — 404 NOT_FOUND."""
    _problem(api.get(f"/v1/routes/{bad}"), 404, "NOT_FOUND")
