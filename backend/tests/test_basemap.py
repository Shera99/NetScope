"""Подложка Protomaps в ingest: выбор сборки и выборка до zoom (D-08)."""

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import httpx
import psycopg
import pytest
from test_tiles import _pmtiles

from netscope.ingest._internal import basemap
from netscope.ingest._internal.basemap import (
    BUILDS_URL,
    _osm_replication_time,
    extract_basemap,
    latest_build,
    slim_basemap,
)
from netscope.ingest.public import DownloadError
from netscope.tiles.public import (
    VectorLayer,
    basemap_source_path,
    build_vector_tiles,
    feature,
    read_header,
)

BUILDS = [
    {"key": "20261214.pmtiles", "uploaded": "2026-12-14T08:57:07Z", "version": "4.15.2"},
    {"key": "20261216.pmtiles", "uploaded": "2026-12-16T09:03:12Z", "version": "4.15.2"},
    {"key": "20261217.pmtiles", "uploaded": "2026-12-17T09:00:00Z", "version": "5.0.0"},
    {"key": "notes.txt", "uploaded": "2026-12-17T09:00:00Z", "version": "4.15.2"},
    # Ключ идёт в имя файла: путь или иной вид отбрасывается.
    {"key": "../../99999999.pmtiles", "uploaded": "2026-12-17T09:00:00Z", "version": "4.15.2"},
]


def _client(builds: list[dict[str, str]]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == BUILDS_URL
        return httpx.Response(200, json=builds)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_latest_build_takes_newest_of_schema_v4() -> None:
    """Сборка другой мажорной схемы стилю не подходит — берётся последняя v4."""
    with _client(BUILDS) as client:
        build = latest_build(client)
    assert (build.key, build.schema_version) == ("20261216.pmtiles", "4.15.2")


def test_latest_build_without_v4_is_download_error() -> None:
    with _client(BUILDS[2:3]) as client, pytest.raises(DownloadError, match="v4"):
        latest_build(client)


@pytest.mark.integration
def test_extract_registers_version_and_is_idempotent(
    migrated_db: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Выборка регистрируется версией набора; повтор не качает; старые выборки удаляются."""
    calls: list[tuple[str, int]] = []

    def fake_extract(url: str, out: Path, max_zoom: int) -> None:
        calls.append((url, max_zoom))
        _pmtiles(out, max_zoom=max_zoom)

    monkeypatch.setattr(basemap, "_extract", fake_extract)
    old = basemap_source_path(tmp_path, "20261201-z3")
    _pmtiles(old)

    with _client(BUILDS) as client:
        first = extract_basemap(migrated_db, tmp_path, client, 3)
        second = extract_basemap(migrated_db, tmp_path, client, 3)
    assert calls == [("https://build.protomaps.com/20261216.pmtiles", 3)]
    assert (first.version_label, first.reused, second.reused) == ("20261216-z3-m1", False, True)
    assert not old.exists()
    with psycopg.connect(migrated_db) as conn:
        rows = conn.execute(
            "SELECT v.version_label, v.status FROM sources.dataset_version v "
            "JOIN sources.data_source s USING (source_id) WHERE s.code = 'protomaps_basemap'"
        ).fetchall()
    assert rows == [("20261216-z3-m1", "published")]


def test_slim_keeps_only_what_the_map_draws(tmp_path: Path) -> None:
    """Лишние слои и подписи отброшены, zoom прежний, момент данных OSM не потерян."""
    line = {"type": "LineString", "coordinates": [[0, 0], [40, 30]]}
    names = {"name": "Граница", "name:en": "Border"}
    full = build_vector_tiles(
        [
            feature(line, {"kind": "country", "disputed": True, **names}, layer="boundaries"),
            feature(line, {"kind": "highway", **names}, layer="roads"),
        ],
        tmp_path / "full.pmtiles",
        VectorLayer("earth", 0, 3),
        ["--description=OSM data as of 2026-12-16T04:00:00+00:00"],
    )
    out = tmp_path / "slim.pmtiles"
    slim_basemap(full, out)
    shown = subprocess.run(  # noqa: S603 — фиксированная команда, без shell
        ["pmtiles", "show", str(out), "--metadata"],  # noqa: S607
        check=True,
        capture_output=True,
        text=True,
    )
    layers = json.loads(shown.stdout)["vector_layers"]
    assert [(x["id"], sorted(x["fields"])) for x in layers] == [
        ("boundaries", ["disputed", "kind"])
    ]
    header = read_header(out)
    assert (header.min_zoom, header.max_zoom) == (0, 3)
    assert _osm_replication_time(out) == datetime(2026, 12, 16, 4, tzinfo=UTC)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["full.pmtiles", "slim.pmtiles"]


def test_slim_failure_leaves_no_files(tmp_path: Path) -> None:
    broken = tmp_path / "full.pmtiles"
    broken.write_bytes(b"not tiles")
    with pytest.raises(DownloadError, match="tile-join"):
        slim_basemap(broken, tmp_path / "slim.pmtiles")
    assert [p.name for p in tmp_path.iterdir()] == ["full.pmtiles"]
