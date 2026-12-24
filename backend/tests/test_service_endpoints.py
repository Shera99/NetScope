"""Служебные эндпоинты: liveness, readiness и их отсутствие в публичной схеме."""

import pytest
from fastapi.testclient import TestClient
from pydantic import PostgresDsn

from netscope.app.api.main import create_app
from netscope.common.config import Settings, get_settings

# Порт 1 на localhost закрыт: соединение отклоняется сразу, без ожидания таймаута.
UNREACHABLE_DB = Settings(
    database_url=PostgresDsn("postgresql+psycopg://nobody:nothing@127.0.0.1:1/none"),
    db_connect_timeout_s=1,
    db_pool_min_size=0,
    db_pool_timeout_s=0.5,
)


def test_healthz_ok_without_database() -> None:
    """Liveness не зависит от БД."""
    with TestClient(create_app(UNREACHABLE_DB)) as client:
        response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readyz_503_when_database_unreachable() -> None:
    """Если БД недоступна, readiness отвечает 503 без внутренних деталей."""
    with TestClient(create_app(UNREACHABLE_DB)) as client:
        response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_api_503_when_database_unreachable() -> None:
    """Нет соединения из пула — 503 SERVICE_UNAVAILABLE с Retry-After, а не 500."""
    with TestClient(create_app(UNREACHABLE_DB)) as client:
        response = client.get("/v1/asns/174")
    assert response.status_code == 503
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.headers["Retry-After"] == "5"
    assert response.json()["code"] == "SERVICE_UNAVAILABLE"


def test_service_paths_not_in_public_schema() -> None:
    """``/healthz`` и ``/readyz`` не публикуются в OpenAPI (07-api-design.md)."""
    with TestClient(create_app(UNREACHABLE_DB)) as client:
        paths = client.get("/v1/openapi.json").json()["paths"]
    assert "/healthz" not in paths
    assert "/readyz" not in paths


def test_code_license_in_public_schema() -> None:
    """Лицензия кода видна в OpenAPI: схема собирается вручную, поле легко потерять."""
    with TestClient(create_app(UNREACHABLE_DB)) as client:
        info = client.get("/v1/openapi.json").json()["info"]
    assert info["license"] == {"name": "GNU AGPL v3.0", "identifier": "AGPL-3.0-only"}


@pytest.mark.integration
def test_readyz_ok_with_database() -> None:
    """С живой БД из Docker Compose readiness отвечает 200."""
    with TestClient(create_app(get_settings())) as client:
        response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
