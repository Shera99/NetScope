"""Скачивание RIB-дампов: поиск последнего, докачка, проверка размера, кеш."""

import os
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from netscope.ingest._internal import download as download_mod
from netscope.ingest._internal.download import (
    DownloadError,
    download,
    fetch_latest_rib,
    find_latest_rib,
    latest_cached_rib,
    prune_cache,
)
from netscope.sources.public import get_collector

PAYLOAD = bytes(range(256)) * 64  # 16 КиБ
URL = "https://example.test/rib.bz2"


def _server(*, honor_range: bool = True, truncate: int = 0) -> httpx.Client:
    """HTTP-клиент с подменённым транспортом, отдающим PAYLOAD."""

    def handler(request: httpx.Request) -> httpx.Response:
        rng = request.headers.get("range")
        if rng and honor_range:
            start = int(rng.removeprefix("bytes=").rstrip("-"))
            body = PAYLOAD[start:]
            headers = {"content-range": f"bytes {start}-{len(PAYLOAD) - 1}/{len(PAYLOAD)}"}
            return httpx.Response(206, content=body, headers=headers)
        body = PAYLOAD[: len(PAYLOAD) - truncate]
        return httpx.Response(200, content=body, headers={"content-length": str(len(PAYLOAD))})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_download_writes_complete_file(tmp_path: Path) -> None:
    """Файл появляется только целиком; временный .part не остаётся."""
    dest = tmp_path / "rib.bz2"
    size, reused = download(URL, dest, _server())
    assert (size, reused) == (len(PAYLOAD), False)
    assert dest.read_bytes() == PAYLOAD
    assert not (tmp_path / "rib.bz2.part").exists()


def test_download_resumes_partial_file(tmp_path: Path) -> None:
    """Недокачанный .part дописывается через HTTP Range."""
    dest = tmp_path / "rib.bz2"
    (tmp_path / "rib.bz2.part").write_bytes(PAYLOAD[:1000])
    download(URL, dest, _server())
    assert dest.read_bytes() == PAYLOAD


def test_download_restarts_when_range_unsupported(tmp_path: Path) -> None:
    """Если сервер игнорирует Range, файл качается заново, а не склеивается."""
    dest = tmp_path / "rib.bz2"
    (tmp_path / "rib.bz2.part").write_bytes(b"garbage")
    download(URL, dest, _server(honor_range=False))
    assert dest.read_bytes() == PAYLOAD


def test_download_rejects_truncated_body(tmp_path: Path) -> None:
    """Ответ короче Content-Length — ошибка; файл в кеш не попадает."""
    dest = tmp_path / "rib.bz2"
    with pytest.raises(DownloadError, match="получено"):
        download(URL, dest, _server(truncate=100))
    assert not dest.exists()


def test_cached_file_is_reused(tmp_path: Path) -> None:
    """Готовый файл в кеше не скачивается повторно."""
    dest = tmp_path / "rib.bz2"
    dest.write_bytes(b"cached")
    assert download(URL, dest, _server()) == (6, True)


def test_find_latest_rib_steps_back_until_published() -> None:
    """Свежий слот ещё не опубликован — берётся предыдущий."""
    collector = get_collector("rrc00")
    published = collector.rib_url(datetime(2026, 12, 15, 8, 0, tzinfo=UTC))

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200 if str(request.url) == published else 404)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    url, slot = find_latest_rib(collector, client, datetime(2026, 12, 15, 17, 0, tzinfo=UTC))
    assert url == published
    assert slot == datetime(2026, 12, 15, 8, 0, tzinfo=UTC)


def test_find_latest_rib_gives_up() -> None:
    """Если дампа нет ни в одном из последних слотов — понятная ошибка."""
    client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(404)))
    with pytest.raises(DownloadError, match="не найден"):
        find_latest_rib(get_collector("rrc00"), client, datetime.now(UTC), max_back=2)


def test_fetch_latest_rib_layout(tmp_path: Path) -> None:
    """Кеш раскладывается по источнику и коллектору."""
    collector = get_collector("route-views2")
    client = httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=b"x"))
    )
    rib = fetch_latest_rib(collector, tmp_path, client, datetime(2026, 12, 15, 15, 0, tzinfo=UTC))
    assert rib.path == tmp_path / "routeviews" / "route-views2" / "rib.20261215.1400.bz2"
    assert rib.path.read_bytes() == b"x"


def test_transient_disconnect_is_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    """Обрыв соединения архивом повторяется (замечено на RouteViews 2026-12-15)."""
    monkeypatch.setattr(download_mod, "_SLEEP", lambda _: None)
    calls = {"n": 0}
    published = get_collector("rrc00").rib_url(datetime(2026, 12, 15, 8, 0, tzinfo=UTC))

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.RemoteProtocolError("Server disconnected", request=request)
        return httpx.Response(200 if str(request.url) == published else 404)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    url, _ = find_latest_rib(
        get_collector("rrc00"), client, datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
    )
    assert url == published
    assert calls["n"] == 2


def test_persistent_network_failure_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    """Сбой, повторившийся во всех попытках, — понятная DownloadError."""
    monkeypatch.setattr(download_mod, "_SLEEP", lambda _: None)

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("unreachable", request=request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(DownloadError, match="сбой сети после 3 попыток"):
        find_latest_rib(get_collector("rrc00"), client, datetime.now(UTC))


def test_latest_cached_rib_picks_newest_complete_file(tmp_path: Path) -> None:
    """Из кеша берётся самый свежий целый дамп; недокачанный .part игнорируется."""
    collector = get_collector("route-views2")
    folder = tmp_path / "routeviews" / "route-views2"
    folder.mkdir(parents=True)
    (folder / "rib.20261215.1000.bz2").write_bytes(b"old")
    (folder / "rib.20261215.1200.bz2").write_bytes(b"new")
    (folder / "rib.20261215.1400.bz2.part").write_bytes(b"partial")
    rib = latest_cached_rib(collector, tmp_path)
    assert rib is not None
    assert rib.path.name == "rib.20261215.1200.bz2"
    assert rib.slot == datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
    assert latest_cached_rib(get_collector("rrc00"), tmp_path) is None


def test_prune_cache_removes_only_old_files(tmp_path: Path) -> None:
    """Удаляются только файлы старше порога; размеры возвращаются."""
    old, fresh = tmp_path / "a" / "old.gz", tmp_path / "a" / "fresh.gz"
    old.parent.mkdir()
    old.write_bytes(b"12345")
    fresh.write_bytes(b"1")
    now = 1_000_000.0
    os.utime(old, (now - 80 * 3600, now - 80 * 3600))
    os.utime(fresh, (now - 3600, now - 3600))
    assert prune_cache(tmp_path, 72, now) == [(old, 5)]
    assert fresh.exists()


def test_parallel_downloads_of_one_file_do_not_mix(tmp_path: Path) -> None:
    """Воркер и CLI просят один дамп сразу: качает один, второй получает готовый файл."""
    dest = tmp_path / "rib.bz2"
    started = threading.Barrier(2)

    def slow() -> Iterator[bytes]:
        for i in range(0, len(PAYLOAD), 1024):
            time.sleep(0.005)
            yield PAYLOAD[i : i + 1024]

    def handler(request: httpx.Request) -> httpx.Response:
        assert "range" not in request.headers
        return httpx.Response(200, content=slow(), headers={"content-length": str(len(PAYLOAD))})

    def run() -> tuple[int, bool]:
        started.wait()
        return download(URL, dest, httpx.Client(transport=httpx.MockTransport(handler)))

    with ThreadPoolExecutor(2) as pool:
        results = sorted(f.result() for f in [pool.submit(run), pool.submit(run)])
    assert results == [(len(PAYLOAD), False), (len(PAYLOAD), True)]
    assert dest.read_bytes() == PAYLOAD
    assert not (tmp_path / "rib.bz2.part").exists()
