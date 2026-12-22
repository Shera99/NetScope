"""Тайлы (BC8): заголовок PMTiles, сборщик Tippecanoe, публикация манифеста (D-08, 07 §11.6)."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import pytest
from test_catalog import CITIES, COUNTRIES

from netscope.catalog.public import replace_geonames
from netscope.sources.public import SourceId, sync_registry, upsert_dataset_version
from netscope.tiles._internal import manifest
from netscope.tiles._internal.open_class import city_minzoom
from netscope.tiles.public import (
    OPEN,
    PmtilesFormatError,
    TileBuildError,
    TilePublishError,
    VectorLayer,
    basemap_source_path,
    build_vector_tiles,
    current_manifest,
    feature,
    public_dir,
    publish_manifest,
    read_header,
)

T0 = datetime(2026, 12, 17, 8, 0, tzinfo=UTC)
POINTS = [
    feature({"type": "Point", "coordinates": [139.69, 35.69]}, {"kind": "city"}, 1),
    feature({"type": "Point", "coordinates": [6.96, 50.94]}, {"kind": "city"}, 2),
]


def _pmtiles(path: Path, max_zoom: int = 3) -> Path:
    return build_vector_tiles(POINTS, path, VectorLayer("earth", 0, max_zoom), ["-r1"])


def test_tippecanoe_builds_pmtiles_with_zoom_range(tmp_path: Path) -> None:
    """Сборщик пишет PMTiles v3 с заданным диапазоном zoom и не оставляет временных файлов."""
    out = _pmtiles(tmp_path / "open-test.pmtiles", max_zoom=4)
    header = read_header(out)
    assert (header.spec_version, header.min_zoom, header.max_zoom) == (3, 0, 4)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["open-test.pmtiles"]


def test_tippecanoe_failure_is_reported_and_cleaned(tmp_path: Path) -> None:
    """Ошибка Tippecanoe — TileBuildError с его stderr; ни итогового, ни временного файла."""
    with pytest.raises(TileBuildError, match="tippecanoe"):
        build_vector_tiles(POINTS, tmp_path / "bad.pmtiles", VectorLayer("x", 0, 2), ["--no-such"])
    assert list(tmp_path.iterdir()) == []


def test_header_rejects_other_files(tmp_path: Path) -> None:
    path = tmp_path / "not.pmtiles"
    path.write_bytes(b"\x00" * 200)
    with pytest.raises(PmtilesFormatError, match="не PMTiles"):
        read_header(path)


def _basemap(conninfo: str, tiles_dir: Path, label: str, as_of: datetime) -> None:
    """Выборка подложки, как её кладёт ingest: файл входа и опубликованная версия набора."""
    _pmtiles(basemap_source_path(tiles_dir, label), max_zoom=3)
    with psycopg.connect(conninfo, autocommit=True) as conn, conn.transaction():
        sync_registry(conn)
        upsert_dataset_version(conn, SourceId.PROTOMAPS_BASEMAP.value, label, as_of, "published")


def _layer(current: dict[str, Any], layer_id: str) -> dict[str, Any]:
    """Слой манифеста по id: порядок классов в записи не важен."""
    found: dict[str, Any] = next(x for x in current["layers"] if x["id"] == layer_id)
    return found


def _statuses(conninfo: str) -> dict[int, str]:
    with psycopg.connect(conninfo) as conn:
        rows = conn.execute("SELECT manifest_version, status FROM tiles.tile_manifest").fetchall()
    return {int(v): str(s) for v, s in rows}


@pytest.mark.integration
async def test_publish_writes_manifest_files_and_lineage(migrated_db: str, tmp_path: Path) -> None:
    """Слой base: файл класса в public/, current.json = manifest/1.json = запись БД, lineage."""
    _basemap(migrated_db, tmp_path, "20261216-z3", T0 - timedelta(hours=4))
    report = publish_manifest(migrated_db, tmp_path, "/tiles", now=T0)
    assert (report.manifest_version, report.changed, report.available) == (1, True, ("base",))

    public = public_dir(tmp_path)
    current = json.loads((public / "current.json").read_text(encoding="utf-8"))
    assert current == json.loads((public / "manifest" / "1.json").read_text(encoding="utf-8"))
    layer = _layer(current, "base")
    assert layer["url"] == "/tiles/base-20261216-z3.pmtiles"
    assert (layer["version"], layer["min_zoom"], layer["max_zoom"]) == ("20261216-z3", 0, 3)
    assert layer["data_as_of"] == "2026-12-17T04:00:00Z"
    assert layer["attribution"] == [
        {
            "source_id": "protomaps_basemap",
            "text": "Protomaps © OpenStreetMap",
            "url": "https://www.openstreetmap.org/copyright",
        }
    ]
    assert (public / "base-20261216-z3.pmtiles").stat().st_nlink == 2  # ссылка, не копия

    async with await psycopg.AsyncConnection.connect(migrated_db) as conn:
        assert await current_manifest(conn) == current
    with psycopg.connect(migrated_db) as conn:
        lineage = conn.execute(
            "SELECT a.artifact_type, a.ref, a.output_class, v.version_label "
            "FROM sources.artifact a JOIN sources.artifact_lineage USING (artifact_id) "
            "JOIN sources.dataset_version v USING (dataset_version_id)"
        ).fetchall()
    assert lineage == [("pmtiles", "base-20261216-z3.pmtiles", "bulk", "20261216-z3")]

    again = publish_manifest(migrated_db, tmp_path, "/tiles", now=T0 + timedelta(minutes=5))
    assert (again.manifest_version, again.changed) == (1, False)


@pytest.mark.integration
def test_new_version_supersedes_old_and_files_expire(migrated_db: str, tmp_path: Path) -> None:
    """Новая версия подложки — новый манифест; прежние файлы живут 7 суток, потом удаляются."""
    _basemap(migrated_db, tmp_path, "20261201-z3", T0 - timedelta(days=16))
    publish_manifest(migrated_db, tmp_path, "/tiles", now=T0)
    _basemap(migrated_db, tmp_path, "20261216-z3", T0 - timedelta(hours=4))
    second = publish_manifest(migrated_db, tmp_path, "/tiles", now=T0 + timedelta(hours=1))
    assert (second.manifest_version, second.removed_files) == (2, ())
    assert _statuses(migrated_db) == {1: "superseded", 2: "published"}
    public = public_dir(tmp_path)
    assert (public / "base-20261201-z3.pmtiles").exists()  # открытые сессии дочитывают тайлы

    later = publish_manifest(migrated_db, tmp_path, "/tiles", now=T0 + timedelta(days=8))
    assert later.changed is False
    assert sorted(later.removed_files) == ["base-20261201-z3.pmtiles", "manifest/1.json"]
    assert sorted(p.name for p in public.glob("*.pmtiles")) == ["base-20261216-z3.pmtiles"]


@pytest.mark.integration
def test_layer_unavailable_without_data_or_permission(migrated_db: str, tmp_path: Path) -> None:
    """Нет выборки — DATA_REBUILDING; источник приостановлен — класс не собирается (fail-closed)."""
    empty = publish_manifest(migrated_db, tmp_path, "/tiles", now=T0)
    assert (empty.available, empty.unavailable) == (
        (),
        (
            ("base", "DATA_REBUILDING"),
            ("imagery", "DATA_REBUILDING"),
            ("open", "DATA_REBUILDING"),
            ("ixp", "DATA_REBUILDING"),
            ("osm", "DATA_REBUILDING"),
            ("cables", "DATA_REBUILDING"),
        ),
    )

    _basemap(migrated_db, tmp_path, "20261216-z3", T0 - timedelta(hours=4))
    with psycopg.connect(migrated_db, autocommit=True) as conn:
        conn.execute(
            "UPDATE sources.data_source SET status = 'suspended' WHERE code = 'protomaps_basemap'"
        )
    denied = publish_manifest(migrated_db, tmp_path, "/tiles", now=T0 + timedelta(hours=1))
    assert denied.unavailable[0] == ("base", "SOURCE_NOT_DISPLAYABLE")
    assert list(public_dir(tmp_path).glob("*.pmtiles")) == []
    current = json.loads((public_dir(tmp_path) / "current.json").read_text(encoding="utf-8"))
    assert _layer(current, "base") == {
        "id": "base",
        "class": "base",
        "available": False,
        "reason_code": "SOURCE_NOT_DISPLAYABLE",
    }


@pytest.mark.integration
def test_withdrawn_class_is_removed_at_once(migrated_db: str, tmp_path: Path) -> None:
    """Отзыв источника: файл класса удаляется сразу, а не через 7 суток (D-29, ≤ 4 ч)."""
    _basemap(migrated_db, tmp_path, "20261216-z3", T0 - timedelta(hours=4))
    publish_manifest(migrated_db, tmp_path, "/tiles", now=T0)
    with psycopg.connect(migrated_db, autocommit=True) as conn:
        conn.execute(
            "UPDATE sources.data_source SET status = 'withdrawn' WHERE code = 'protomaps_basemap'"
        )
    report = publish_manifest(migrated_db, tmp_path, "/tiles", now=T0 + timedelta(hours=1))
    assert report.removed_files == ("base-20261216-z3.pmtiles",)


@pytest.mark.integration
def test_drop_old_removes_previous_versions(migrated_db: str, tmp_path: Path) -> None:
    """``drop_old``: прежние версии удаляются сразу, текущая остаётся (снят один поставщик)."""
    _basemap(migrated_db, tmp_path, "20261201-z3", T0 - timedelta(days=16))
    publish_manifest(migrated_db, tmp_path, "/tiles", now=T0)
    _basemap(migrated_db, tmp_path, "20261216-z3", T0 - timedelta(hours=4))
    report = publish_manifest(
        migrated_db, tmp_path, "/tiles", now=T0 + timedelta(hours=1), drop_old=True
    )
    assert report.removed_files == ("base-20261201-z3.pmtiles", "manifest/1.json")
    assert [p.name for p in public_dir(tmp_path).glob("*.pmtiles")] == ["base-20261216-z3.pmtiles"]


@pytest.mark.integration
def test_open_class_is_built_from_catalog(migrated_db: str, tmp_path: Path) -> None:
    """Класс open собирается Tippecanoe из городов каталога; версия — GeoNames и ревизия."""
    replace_geonames(migrated_db, COUNTRIES, CITIES, "geonames@2026-12-16", T0 - timedelta(days=1))
    report = publish_manifest(migrated_db, tmp_path, "/tiles", now=T0)
    assert report.available == ("open",)
    current = json.loads((public_dir(tmp_path) / "current.json").read_text(encoding="utf-8"))
    layer = _layer(current, "open")
    assert (layer["id"], layer["class"], layer["version"]) == (
        "open",
        "open",
        f"geonames-2026-12-16-{OPEN.revision}",
    )
    assert (layer["min_zoom"], layer["max_zoom"]) == (0, 9)
    assert layer["attribution"][0]["text"] == "Cities: GeoNames"
    assert (public_dir(tmp_path) / f"open-geonames-2026-12-16-{OPEN.revision}.pmtiles").exists()


@pytest.mark.parametrize(
    ("population", "zoom"), [(12_000_000, 1), (1_500_000, 3), (120_000, 5), (6_000, 7)]
)
def test_city_minzoom_by_population(population: int, zoom: int) -> None:
    """Крупные города — с малых zoom, мелкие — при приближении."""
    assert city_minzoom(population) == zoom


@pytest.mark.integration
def test_failed_class_keeps_layer_and_does_not_block_withdrawal(
    migrated_db: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Сбой сборки городов: их слой прежний, а отозванная подложка всё равно снята."""
    _basemap(migrated_db, tmp_path, "20261216-z3", T0 - timedelta(hours=4))
    replace_geonames(migrated_db, COUNTRIES, CITIES, "geonames@2026-12-16", T0 - timedelta(days=1))
    publish_manifest(migrated_db, tmp_path, "/tiles", now=T0)
    old_open = next(public_dir(tmp_path).glob("open-*.pmtiles")).name

    def broken(*_: object) -> Path:
        raise TileBuildError("нет места")

    monkeypatch.setitem(manifest._VECTOR_BUILDERS, "open", broken)
    replace_geonames(migrated_db, COUNTRIES, CITIES, "geonames@2026-12-17", T0)
    with psycopg.connect(migrated_db, autocommit=True) as conn:
        conn.execute(
            "UPDATE sources.data_source SET status = 'withdrawn' WHERE code = 'protomaps_basemap'"
        )
    with pytest.raises(TilePublishError, match="нет места") as caught:
        publish_manifest(migrated_db, tmp_path, "/tiles", now=T0 + timedelta(hours=1))
    report = caught.value.report
    assert report.available == ("open",)
    assert ("base", "SOURCE_NOT_DISPLAYABLE") in report.unavailable
    assert report.removed_files == ("base-20261216-z3.pmtiles",)
    current = json.loads((public_dir(tmp_path) / "current.json").read_text(encoding="utf-8"))
    assert _layer(current, "open")["url"] == f"/tiles/{old_open}"


@pytest.mark.integration
def test_lost_basemap_file_keeps_layer(migrated_db: str, tmp_path: Path) -> None:
    """БД восстановлена, том данных пуст: слой подложки остаётся — её файл цел в R2."""
    _basemap(migrated_db, tmp_path, "20261216-z3", T0 - timedelta(hours=4))
    publish_manifest(migrated_db, tmp_path, "/tiles", now=T0)
    basemap_source_path(tmp_path, "20261216-z3").unlink()
    next(public_dir(tmp_path).glob("base-*.pmtiles")).unlink()
    with pytest.raises(TilePublishError):
        publish_manifest(migrated_db, tmp_path, "/tiles", now=T0 + timedelta(hours=1))
    current = json.loads((public_dir(tmp_path) / "current.json").read_text(encoding="utf-8"))
    assert _layer(current, "base")["available"] is True
