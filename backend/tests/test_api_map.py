"""Контракт «Слои карты»: GET /v1/map/layers отдаёт запись current.json (07 §11.6)."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psycopg
import pytest
from test_api_routes import _client
from test_tiles import _basemap

from netscope.tiles.public import public_dir, publish_manifest

pytestmark = pytest.mark.integration

T0 = datetime(2026, 12, 17, 8, 0, tzinfo=UTC)


def test_no_manifest_yet_is_empty_list(migrated_db: str) -> None:
    """Тайлы ещё не публиковались — 200 и пустой список слоёв, а не ошибка."""
    with _client(migrated_db) as client:
        r = client.get("/v1/map/layers")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data == {
        "manifest_version": None,
        "published_at": None,
        "layers": [],
        "retained_versions_days": 7,
    }


def test_layers_match_current_json_and_cache(migrated_db: str, tmp_path: Path) -> None:
    """Ответ — та же запись, что current.json; атрибуция слоя — в meta.sources; ETag → 304."""
    _basemap(migrated_db, tmp_path, "20261216-z3", T0 - timedelta(hours=4))
    publish_manifest(migrated_db, tmp_path, "/tiles", now=T0)
    current = json.loads((public_dir(tmp_path) / "current.json").read_text(encoding="utf-8"))

    with _client(migrated_db) as client:
        r = client.get("/v1/map/layers")
        assert r.status_code == 200
        body = r.json()
        # Та же запись; поля, которых у слоя нет, API отдаёт как null или [] (в файле их нет).
        layers = [
            {k: v for k, v in layer.items() if v is not None and v != []}
            for layer in body["data"]["layers"]
        ]
        assert {**body["data"], "layers": layers} == current
        assert [s["id"] for s in body["meta"]["sources"]] == ["protomaps_basemap"]
        assert body["links"]["self"] == "/v1/map/layers"
        assert "max-age=60" in r.headers["cloudflare-cdn-cache-control"]
        etag = r.headers["etag"]
        again = client.get("/v1/map/layers", headers={"If-None-Match": etag})
    assert again.status_code == 304


def test_layer_of_withdrawn_source_is_hidden_before_republish(
    migrated_db: str, tmp_path: Path
) -> None:
    """Источник отозван, тайлы ещё не переопубликованы: API уже не объявляет слой."""
    _basemap(migrated_db, tmp_path, "20261216-z3", T0 - timedelta(hours=4))
    publish_manifest(migrated_db, tmp_path, "/tiles", now=T0)
    with _client(migrated_db) as client:
        etag = client.get("/v1/map/layers").headers["etag"]
        with psycopg.connect(migrated_db, autocommit=True) as conn:
            conn.execute(
                "UPDATE sources.data_source SET status = 'suspended' "
                "WHERE code = 'protomaps_basemap'"
            )
        r = client.get("/v1/map/layers", headers={"If-None-Match": etag})
    assert r.status_code == 200
    layer = r.json()["data"]["layers"][0]
    assert (layer["available"], layer["url"]) == (False, None)
    assert layer["reason_code"] == "SOURCE_NOT_DISPLAYABLE"
    assert r.json()["meta"]["sources"] == []
