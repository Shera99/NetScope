"""Слой OSM: выборка Overpass (повторы при перегрузке), каталог и класс тайлов open-osm."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import psycopg
import pytest

from netscope.catalog.public import iter_osm_telecom
from netscope.ingest._internal.download import DownloadError
from netscope.ingest._internal.osm_telecom import (
    OVERPASS_QUERY,
    fetch_overpass,
    load_osm_telecom,
    parse_overpass,
)
from netscope.tiles.public import OPEN_OSM, public_dir, publish_manifest

DOC: dict[str, Any] = {
    "osm3s": {"timestamp_osm_base": "2026-12-16T21:41:47Z"},
    "elements": [
        {
            "type": "node",
            "id": 42,
            "lat": 50.1,
            "lon": 8.7,
            "tags": {"telecom": "data_center", "name": "FR5", "operator": "Equinix"},
        },
        {
            "type": "way",
            "id": 42,
            "center": {"lat": 51.5, "lon": -0.1},
            "tags": {"telecom": "data_center"},
        },
        {
            "type": "relation",
            "id": 7,
            "center": {"lat": 43.3, "lon": 5.4},
            "tags": {"telecom": "cable_landing_station", "name": "Marseille CLS"},
        },
        {"type": "way", "id": 9, "tags": {"telecom": "data_center"}},  # без center
        {"type": "node", "id": 10, "lat": 1, "lon": 2, "tags": {"telecom": "exchange"}},
    ],
}


def test_parse_overpass_points_and_kinds() -> None:
    """Узел — свои координаты, way/relation — center; прочие telecom и без точки — мимо."""
    objects = parse_overpass(DOC)
    assert [(o.osm_type, o.osm_id, o.kind, o.lon, o.lat) for o in objects] == [
        ("node", 42, "data_center", 8.7, 50.1),
        ("way", 42, "data_center", -0.1, 51.5),
        ("relation", 7, "cable_landing_station", 5.4, 43.3),
    ]
    assert (objects[0].name, objects[0].operator) == ("FR5", "Equinix")
    assert len({o.feature_id for o in objects}) == 3  # узел и way с одним id различаются


def _client(statuses: list[int], requests: list[str]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.content.decode())
        status = statuses.pop(0)
        return httpx.Response(status, json=DOC if status == 200 else None)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_overpass_busy_is_retried_with_growing_pauses() -> None:
    """502/429 — пауза 30, 60 … и повтор; запрос — опубликованный OVERPASS_QUERY."""
    pauses: list[float] = []
    sent: list[str] = []
    with _client([502, 429, 200], sent) as client:
        doc, attempts = fetch_overpass(client, pauses.append)
    assert (attempts, pauses) == (3, [30, 60])
    assert doc["elements"]
    assert httpx.QueryParams(sent[0])["data"] == OVERPASS_QUERY


def test_overpass_gives_up_and_reports() -> None:
    pauses: list[float] = []
    with _client([504] * 5, []) as client, pytest.raises(DownloadError, match="перегружен"):
        fetch_overpass(client, pauses.append)
    assert pauses == [30, 60, 120, 240]
    with _client([400], []) as client, pytest.raises(DownloadError, match="HTTP 400"):
        fetch_overpass(client, pauses.append)


@pytest.mark.integration
def test_load_publish_and_layer(migrated_db: str, tmp_path: Path) -> None:
    """Выборка в каталог (версия — момент данных OSM) и класс open-osm в манифесте."""
    with _client([200], []) as client:
        report = load_osm_telecom(migrated_db, client, lambda _: None)
    assert report.version == "osm@2026-12-16T21:41:47Z"
    assert report.counts == {"data_center": 2, "cable_landing_station": 1}
    with psycopg.connect(migrated_db) as conn:
        assert len(list(iter_osm_telecom(conn))) == 3
    publish_manifest(migrated_db, tmp_path, "/tiles", now=datetime(2026, 12, 17, tzinfo=UTC))
    current = json.loads((public_dir(tmp_path) / "current.json").read_text(encoding="utf-8"))
    layer = next(x for x in current["layers"] if x["id"] == "osm")
    assert (layer["class"], layer["incomplete"]) == ("open-osm", True)
    assert layer["version"].endswith(f"-{OPEN_OSM.revision}")
    assert layer["attribution"][0]["text"] == "Data centers: © OpenStreetMap contributors"
