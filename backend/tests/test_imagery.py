"""Снимок Земли: растровая пирамида PMTiles и загрузчик NASA Blue Marble."""

import hashlib
import io
import subprocess
from pathlib import Path

import httpx
import psycopg
import pytest
from PIL import Image

from netscope.ingest._internal import imagery
from netscope.ingest._internal.imagery import load_imagery
from netscope.ingest.public import DownloadError
from netscope.tiles._internal.raster import mercator_latitude
from netscope.tiles.public import (
    TileBuildError,
    build_raster_tiles,
    imagery_source_path,
    publish_manifest,
    read_header,
)

RED, BLUE, WHITE = (220, 30, 30), (30, 60, 200), (245, 245, 245)
WIDTH, HEIGHT = 720, 360  # две точки на градус
PIXELS = WIDTH * HEIGHT


def _planet(path: Path) -> Path:
    """Планета: север красный, юг синий, белая полоса 58–62° с. ш."""
    image = Image.new("RGB", (WIDTH, HEIGHT), RED)
    image.paste(BLUE, (0, HEIGHT // 2, WIDTH, HEIGHT))
    image.paste(WHITE, (0, (90 - 62) * 2, WIDTH, (90 - 58) * 2))
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, "PNG")
    return path


def _tile(pmtiles: Path, z: int, x: int, y: int) -> Image.Image:
    data = subprocess.run(  # noqa: S603 — фиксированная команда, без shell
        ["pmtiles", "tile", str(pmtiles), str(z), str(x), str(y)],  # noqa: S607
        check=True,
        capture_output=True,
    ).stdout
    return Image.open(io.BytesIO(data))


def _near(pixel: object, color: tuple[int, int, int]) -> bool:
    assert isinstance(pixel, tuple)
    return all(abs(int(a) - b) < 25 for a, b in zip(pixel, color, strict=True))


def test_mercator_latitude_matches_projection() -> None:
    assert mercator_latitude(0.5) == pytest.approx(0)
    assert mercator_latitude(0) == pytest.approx(85.05113, abs=1e-4)
    assert mercator_latitude(0.25) == pytest.approx(66.51326, abs=1e-4)


def test_pyramid_is_reprojected_and_oriented(tmp_path: Path) -> None:
    """Север сверху, широта пересчитана в Mercator на каждом уровне, временных файлов нет."""
    source = _planet(tmp_path / "in" / "planet.png")
    out = build_raster_tiles(source, tmp_path / "out" / "x.pmtiles", 2, PIXELS)
    header = read_header(out)
    assert (header.min_zoom, header.max_zoom) == (0, 2)
    assert [p.name for p in out.parent.iterdir()] == ["x.pmtiles"]
    for zoom in (0, 2):  # нижний уровень — из снимка, верхний — сжатием
        world = 512 * 2**zoom
        for latitude, color in ((60, WHITE), (30, RED), (-30, BLUE)):
            row = next(i for i in range(world) if mercator_latitude(i / world) <= latitude)
            tile = _tile(out, zoom, 0, row // 512)
            assert tile.size == (512, 512)
            assert _near(tile.convert("RGB").getpixel((100, row % 512)), color), (zoom, latitude)


def test_wrong_image_is_rejected(tmp_path: Path) -> None:
    """Не вся планета, больше предела или не изображение — ошибка и ни одного файла."""
    square = tmp_path / "in" / "square.png"
    square.parent.mkdir()
    Image.new("RGB", (100, 100)).save(square)
    broken = tmp_path / "in" / "broken.png"
    broken.write_bytes(b"not an image")
    planet = _planet(tmp_path / "in" / "planet.png")
    out = tmp_path / "out" / "x.pmtiles"
    for source, limit, message in (
        (square, PIXELS, "2:1"),
        (broken, PIXELS, "не читается"),
        (planet, PIXELS // 4, "planet.png"),
    ):
        with pytest.raises(TileBuildError, match=message):
            build_raster_tiles(source, out, 0, limit)
    assert list(out.parent.iterdir()) == []


@pytest.fixture
def small_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> bytes:
    """Вместо файла NASA — маленькая планета с той же проверкой SHA-256."""
    data = _planet(tmp_path / "remote.png").read_bytes()
    monkeypatch.setattr(imagery, "IMAGE_SHA256", hashlib.sha256(data).hexdigest())
    monkeypatch.setattr(imagery, "IMAGE_PIXELS", PIXELS)
    monkeypatch.setattr(imagery, "MAX_ZOOM", 1)
    return data


@pytest.mark.integration
def test_load_publishes_layer_and_downloads_once(
    migrated_db: str, tmp_path: Path, small_source: bytes
) -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(200, content=small_source)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        first = load_imagery(migrated_db, tmp_path / "ref", tmp_path / "tiles", client)
        again = load_imagery(migrated_db, tmp_path / "ref", tmp_path / "tiles", client)
    assert calls == [imagery.IMAGE_URL]
    assert (first.reused, again.reused) == (False, True)
    assert first.path == imagery_source_path(tmp_path / "tiles", first.version_label)

    report = publish_manifest(migrated_db, tmp_path / "tiles", "/tiles")
    assert report.available == ("imagery",)
    with psycopg.connect(migrated_db) as conn:
        row = conn.execute(
            "SELECT body FROM tiles.tile_manifest WHERE status = 'published'"
        ).fetchone()
    assert row is not None
    layer = next(x for x in row[0]["layers"] if x["id"] == "imagery")
    assert layer["max_zoom"] == 1
    assert layer["data_as_of"] == "2004-07-31T00:00:00Z"
    assert [a["text"] for a in layer["attribution"]] == ["Imagery: NASA Blue Marble"]


@pytest.mark.integration
def test_foreign_file_is_not_used(migrated_db: str, tmp_path: Path, small_source: bytes) -> None:
    """Контрольная сумма не совпала — файл удалён, тайлы не собраны."""
    transport = httpx.MockTransport(lambda _: httpx.Response(200, content=small_source + b"x"))
    with (
        httpx.Client(transport=transport) as client,
        pytest.raises(DownloadError, match="SHA-256"),
    ):
        load_imagery(migrated_db, tmp_path / "ref", tmp_path / "tiles", client)
    assert not list((tmp_path / "ref").rglob("*.jpg"))
    assert not list((tmp_path / "tiles").rglob("*.pmtiles"))
