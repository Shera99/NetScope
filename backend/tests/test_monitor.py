"""Мониторинг (17 §4): правила проверок, сигналы Healthchecks, чтение очереди из БД."""

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import psycopg
import pytest
from pydantic import PostgresDsn, SecretStr

from netscope.app.monitor import checks, runner
from netscope.app.monitor.checks import LastJob, PendingJob
from netscope.common.config import Settings
from netscope.integrations.public import PingKind, fetch_json, http_status, send_ping
from netscope.sources.public import SOURCES, SourceId, SourceState

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
URL = "https://hc.example/secret-uuid"


def _state(source: SourceId, age: timedelta | None) -> SourceState:
    as_of = None if age is None else NOW - age
    return SourceState(SOURCES[source], "active", "v", as_of, ())


def test_stale_only_for_watched_sources() -> None:
    """Порог — из реестра; iptoasn и пустой IX-F устаревают законно и тревоги не дают."""
    states = [
        _state(SourceId.NETSCOPE_RIB, timedelta(hours=11)),
        _state(SourceId.NETSCOPE_TOPOLOGY, timedelta(hours=20)),
        _state(SourceId.DBIP_LITE, None),
        _state(SourceId.IPTOASN, timedelta(days=50)),
        _state(SourceId.IXF, None),
    ]
    problems = checks.stale_problems(states, NOW)
    assert problems == [
        "netscope_rib: данным 11.0 ч, порог 10.0 ч",
        "dbip_lite: данных нет",
    ]


def test_watched_sources_have_threshold() -> None:
    """У каждого обязательного набора есть порог: иначе проверка молча пропускала бы его."""
    assert all(SOURCES[s].stale_after is not None for s in checks.WATCHED)


def test_job_problems() -> None:
    """Неудача без последующего успеха и застрявшая задача — проблемы; старая неудача — нет."""
    finished = [
        LastJob("refresh_rib", "failed", NOW - timedelta(hours=1)),
        LastJob("refresh_ip_geo", "succeeded", NOW),
        LastJob("refresh_basemap", "failed", NOW - timedelta(days=5)),
    ]
    pending = [
        PendingJob("refresh_topology", "doing", NOW - timedelta(hours=5)),
        PendingJob("refresh_ixf", "todo", NOW - timedelta(hours=1)),
    ]
    assert checks.job_problems(finished, pending, NOW) == [
        "задача refresh_rib: последний запуск неудачен",
        "задача refresh_topology: выполняется 5.0 ч",
    ]


def test_worker_and_disk(tmp_path: Path) -> None:
    assert checks.worker_problems(NOW - timedelta(minutes=1), NOW) == []
    assert checks.worker_problems(NOW - timedelta(hours=1), NOW) == ["воркер молчит 1.0 ч"]
    assert checks.worker_problems(None, NOW) == ["воркер не запущен"]
    assert checks.disk_problems(tmp_path, 0) == []
    assert checks.disk_problems(tmp_path, 100)[0].startswith("диск: свободно")


async def test_ping_sends_text_and_hides_url(caplog: pytest.LogCaptureFixture) -> None:
    """Сигнал — POST на адрес проверки; при сбое три попытки, адреса в логе нет."""
    seen: list[tuple[str, str]] = []

    def ok(request: httpx.Request) -> httpx.Response:
        seen.append((str(request.url), request.content.decode()))
        return httpx.Response(200)

    assert await send_ping(URL, PingKind.LOG, "диск", httpx.MockTransport(ok))
    assert seen == [(f"{URL}/log", "диск")]

    attempts = 0

    def down(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ConnectError(f"cannot reach {request.url}")

    caplog.set_level(logging.DEBUG)
    assert not await send_ping(URL, PingKind.OK, "OK", httpx.MockTransport(down))
    assert attempts == 3
    assert "secret-uuid" not in caplog.text
    assert await http_status(URL, httpx.MockTransport(down)) is None


async def test_problem_withholds_success_signal(monkeypatch: pytest.MonkeyPatch) -> None:
    """Проблема — только запись /log (тревогу поднимает молчание); без адреса сигнала нет."""
    sent: list[tuple[str, PingKind, str]] = []

    async def fake(url: str, kind: PingKind, text: str) -> bool:
        sent.append((url, kind, text))
        return True

    monkeypatch.setattr(runner, "send_ping", fake)
    reports = (runner.Report("server", ()), runner.Report("data", ("a", "b")))
    dsn = PostgresDsn("postgresql+psycopg://u:p@127.0.0.1:1/none")
    await runner.report_all(Settings(database_url=dsn), reports)
    assert sent == []
    settings = Settings(
        database_url=dsn,
        healthcheck_server_url=SecretStr("s"),
        healthcheck_data_url=SecretStr("d"),
    )
    await runner.report_all(settings, reports)
    assert sent == [("s", PingKind.OK, "OK"), ("d", PingKind.LOG, "a\nb")]


async def test_unreachable_database_is_a_problem() -> None:
    """БД недоступна — проблема в обеих группах, без адреса и учётной записи в тексте."""
    settings = Settings(
        database_url=PostgresDsn("postgresql+psycopg://nobody:nothing@127.0.0.1:1/none"),
        db_connect_timeout_s=1,
    )
    for report in await runner.check_all(settings):
        assert report.text == "проверка не выполнена: OperationalError"


@pytest.mark.integration
async def test_checks_read_queue(migrated_db: str, tmp_path: Path) -> None:
    """Чтение из БД: пустая база — проблемы; успех после неудачи и отложенный повтор — нет."""
    add = (
        "INSERT INTO procrastinate.procrastinate_jobs (queue_name, task_name, status, scheduled_at)"
        " VALUES ('ingest', %s, 'todo', %s) RETURNING id"
    )
    with psycopg.connect(migrated_db, autocommit=True, options="-csearch_path=procrastinate") as c:

        def job(task: str, status: str, scheduled: datetime | None = None) -> None:
            row = c.execute(add, (task, scheduled)).fetchone()
            assert row is not None
            if status != "todo":
                c.execute("UPDATE procrastinate_jobs SET status='doing' WHERE id=%s", row)
                c.execute(
                    "UPDATE procrastinate_jobs SET status=%s::procrastinate_job_status WHERE id=%s",
                    (status, row[0]),
                )

        job("refresh_rib", "failed")
        job("refresh_ip_geo", "failed")
        job("refresh_ip_geo", "succeeded")
        job("refresh_topology", "todo")
        job("refresh_ixf", "todo", datetime.now(UTC) + timedelta(days=1))
        c.execute("INSERT INTO procrastinate_workers DEFAULT VALUES")

    later = datetime.now(UTC) + timedelta(hours=5)
    async with await psycopg.AsyncConnection.connect(migrated_db, autocommit=True) as conn:
        data = await checks.data_problems(conn, "http://127.0.0.1:1", later)
        server = await checks.server_problems(
            conn, "http://127.0.0.1:1", tmp_path, 0, datetime.now(UTC)
        )
    assert data[0] == "RIB-вида нет: данные пересобираются"
    assert "netscope_rib: данных нет" in data
    assert [p for p in data if p.startswith("задача")] == [
        "задача refresh_rib: последний запуск неудачен",
        "задача refresh_topology: ждёт 5.0 ч",
    ]
    assert server == ["api /readyz: нет ответа"]


@pytest.mark.integration
async def test_tiles_on_site_match_published(
    migrated_db: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Манифест на сайте отстал или недоступен — проблема; локальный префикс не проверяется."""
    shown: dict[str, int] | None = {"manifest_version": 1}

    async def fake(url: str) -> dict[str, int] | None:
        assert url == "https://tiles.example/tiles/current.json"
        return shown

    monkeypatch.setattr(checks, "fetch_json", fake)
    url = "https://tiles.example/tiles"
    async with await psycopg.AsyncConnection.connect(migrated_db, autocommit=True) as conn:
        assert await checks.tile_problems(conn, "/tiles") == []
        assert await checks.tile_problems(conn, url) == ["манифест тайлов не опубликован"]
        await conn.execute(
            "INSERT INTO tiles.tile_manifest (status, body, artifact_ids, published_at) "
            "VALUES ('published', '{\"manifest_version\": 1}', '{}', now())"
        )
        assert await checks.tile_problems(conn, url) == []
        shown = {"manifest_version": 0}
        assert await checks.tile_problems(conn, url) == [
            "тайлы на сайте: манифест v0, опубликован v1"
        ]
        shown = None
        assert await checks.tile_problems(conn, url) == ["тайлы на сайте недоступны"]


async def test_fetch_json_rejects_not_objects() -> None:
    def reply(request: httpx.Request) -> httpx.Response:
        bodies = {"/ok": '{"a": 1}', "/list": "[1]", "/html": "<html>"}
        return httpx.Response(200, text=bodies[request.url.path])

    transport = httpx.MockTransport(reply)
    assert await fetch_json("https://x.example/ok", transport) == {"a": 1}
    assert await fetch_json("https://x.example/list", transport) is None
    assert await fetch_json("https://x.example/html", transport) is None
