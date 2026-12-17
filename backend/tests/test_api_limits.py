"""Слой лимитов L1 в API (11 §8.1, 07 §7.1, 16 §7): потолок одновременных расчётов.

Расчёты маршрутов и сравнения занимают единицы класса ``route``; свободных нет — ``503
SERVICE_UNAVAILABLE`` с ``Retry-After``. Подтверждение кеша (``304``) единиц не требует.
"""

import pytest
from fastapi.testclient import TestClient
from test_api_cards import api  # noqa: F401  (фикстура: RIB-вид, реестр AS, ребро)
from test_api_routes import _problem

from netscope.edge.public import ConcurrencyLimiter

ROUTE = {"a": "AS100", "b": "8.8.8.8"}


def _limiter(client: TestClient) -> ConcurrencyLimiter:
    limiter: ConcurrencyLimiter = client.app.state.route_limiter  # type: ignore[attr-defined]
    return limiter


@pytest.mark.integration
def test_route_computation_rejected_when_slots_busy(api: TestClient) -> None:  # noqa: F811
    """Все единицы заняты — 503 с Retry-After и Problem; освободились — 200, слоты вернулись."""
    limiter = _limiter(api)
    assert limiter.capacity == 7  # NETSCOPE_L1_ROUTE_SLOTS по умолчанию (16 §7)
    ok = api.get("/v1/routes", params=ROUTE)
    assert ok.status_code == 200
    assert limiter.in_use == 0  # единицы возвращены после ответа

    taken = limiter.try_acquire(limiter.capacity)
    try:
        busy = api.get("/v1/routes", params={**ROUTE, "b": "8.8.4.4"})
        _problem(busy, 503, "SERVICE_UNAVAILABLE")
        assert busy.headers["Retry-After"] == "1"
        route_id = ok.json()["data"]["items"][0]["route"]["route_id"]
        _problem(api.get(f"/v1/routes/{route_id}"), 503, "SERVICE_UNAVAILABLE")
        # Подтверждение кеша — до расчёта: единицы не нужны.
        cached = api.get("/v1/routes", params=ROUTE, headers={"If-None-Match": ok.headers["ETag"]})
        assert cached.status_code == 304
    finally:
        limiter.release(taken)
    assert api.get("/v1/routes", params={**ROUTE, "b": "8.8.4.4"}).status_code == 200


@pytest.mark.integration
def test_compare_takes_one_slot_per_route(api: TestClient) -> None:  # noqa: F811
    """Сравнение из n маршрутов занимает n единиц: свободных меньше n — 503."""
    limiter = _limiter(api)
    taken = limiter.try_acquire(limiter.capacity - 1)  # свободна одна единица
    try:
        body = {"routes": [{"a": "AS100", "b": "8.8.8.8"}, {"a": "AS100", "b": "8.8.4.4"}]}
        _problem(api.post("/v1/routes/compare", json=body), 503, "SERVICE_UNAVAILABLE")
    finally:
        limiter.release(taken)
    assert limiter.in_use == 0


def test_busy_documented_in_openapi() -> None:
    """503 SERVICE_UNAVAILABLE описан у эндпоинтов с расчётом маршрутов (07 §13.3)."""
    from netscope.app.api.main import create_app

    schema = create_app().openapi()
    for path, method in [
        ("/v1/routes", "get"),
        ("/v1/routes/{route_id}", "get"),
        ("/v1/routes/compare", "get"),
        ("/v1/routes/compare", "post"),
    ]:
        examples = schema["paths"][path][method]["responses"]["503"]["content"][
            "application/problem+json"
        ]["examples"]
        assert "SERVICE_UNAVAILABLE" in examples, (path, method)
