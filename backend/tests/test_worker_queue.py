"""Воркер против PostgreSQL: схема очереди, выполнение задач, зависшие задачи, догонялка."""

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import psycopg
import pytest

from netscope.app.worker import runner, tasks
from netscope.app.worker.app import QUEUE_DEFAULT, app, make_connector
from netscope.catalog.public import CableLoadReport
from netscope.common.config import get_settings
from netscope.routing.public import RibReconcileReport
from netscope.sources.public import SourceId, sync_registry, upsert_dataset_version
from netscope.tiles.public import basemap_source_path

pytestmark = pytest.mark.integration


@pytest.fixture
def worker_db(migrated_db: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Очередь и задачи воркера смотрят в тестовую БД, каталог данных — временный.

    Периодика, которую воркер ставит сам, тоже идёт в тестовую БД и не трогает dev-данные.
    """
    monkeypatch.setenv("NETSCOPE_DATABASE_URL", migrated_db)
    monkeypatch.setenv("NETSCOPE_DATA_DIR", str(tmp_path))
    get_settings.cache_clear()
    with app.replace_connector(make_connector(migrated_db)):
        yield migrated_db
    get_settings.cache_clear()


def _jobs(conninfo: str) -> list[tuple[str, str, int]]:
    with psycopg.connect(conninfo) as conn:
        rows = conn.execute(
            "SELECT task_name, status::text, attempts FROM procrastinate.procrastinate_jobs "
            "ORDER BY id"
        ).fetchall()
    return [(str(t), str(s), int(a)) for t, s, a in rows]


def test_queue_lives_in_its_own_schema(migrated_db: str) -> None:
    """Таблицы procrastinate — в схеме procrastinate (06 §1.1), не в public."""
    with psycopg.connect(migrated_db) as conn:
        rows = conn.execute(
            "SELECT schemaname, tablename FROM pg_tables "
            "WHERE tablename LIKE 'procrastinate%' ORDER BY tablename"
        ).fetchall()
    assert rows == [
        ("procrastinate", "procrastinate_events"),
        ("procrastinate", "procrastinate_jobs"),
        ("procrastinate", "procrastinate_periodic_defers"),
        ("procrastinate", "procrastinate_workers"),
    ]


async def test_worker_runs_queued_job_once(worker_db: str) -> None:
    """Задача ставится один раз (queueing_lock) и выполняется воркером."""
    async with app.open_async():
        assert await tasks.defer_once(tasks.purge_finished_jobs) is not None
        assert await tasks.defer_once(tasks.purge_finished_jobs) is None
        await app.run_worker_async(
            queues=[QUEUE_DEFAULT], wait=False, install_signal_handlers=False
        )
    jobs = _jobs(worker_db)
    # attempts считается с запуска. Периодику воркер ставит сам: что попадёт в очередь,
    # зависит от часа (загрузки ingest этот воркер не берёт), но неудачных быть не должно.
    assert [j for j in jobs if j[0] == "purge_finished_jobs"] == [
        ("purge_finished_jobs", "succeeded", 1)
    ]
    assert "failed" not in {status for _, status, _ in jobs}


async def test_stalled_job_returns_to_queue(worker_db: str) -> None:
    """Задача убитого воркера (doing без живого воркера) снова ждёт в очереди."""
    async with app.open_async():
        job_id = await tasks.defer_once(tasks.refresh_rib)
        assert job_id is not None
        with psycopg.connect(worker_db, autocommit=True) as conn:
            conn.execute(
                "UPDATE procrastinate.procrastinate_jobs "
                "SET status = 'doing', worker_id = NULL WHERE id = %s",
                (job_id,),
            )
        assert await tasks.requeue_stalled_jobs() == [job_id]
    assert _jobs(worker_db) == [("refresh_rib", "todo", 1)]


async def test_catch_up_defers_missing_loads_once(worker_db: str) -> None:
    """На пустой БД догоняются все загрузки; повторный старт дублей не ставит."""
    settings = get_settings()
    async with app.open_async():
        first = await runner.catch_up(settings)
        second = await runner.catch_up(settings)
    assert sorted(first) == sorted(
        [
            "refresh_rib",
            "refresh_topology",
            "refresh_as_registry",
            "refresh_ip_geo",
            "refresh_basemap",
            "refresh_geonames",
            "refresh_ixf",
            "refresh_cables",
        ]
    )
    assert second == []
    assert sorted(t for t, s, _ in _jobs(worker_db) if s == "todo") == sorted(first)


async def test_lost_rib_triggers_rebuild(worker_db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Сверка нашла потерянные данные RIB-вида — пересборка ставится в очередь."""
    monkeypatch.setattr(
        tasks, "reconcile_rib_versions", lambda _: RibReconcileReport(abandoned=(), lost=(5,))
    )
    async with app.open_async():
        report = await tasks.reconcile_and_rebuild()
    assert report is not None
    assert report.needs_rebuild
    assert _jobs(worker_db) == [("refresh_rib", "todo", 0)]


async def test_catch_up_refetches_lost_basemap_file(worker_db: str) -> None:
    """БД из бэкапа, том данных пуст: подложка свежая по БД, но файла нет — загрузка нужна."""
    now = datetime.now(UTC)
    with psycopg.connect(worker_db, autocommit=True) as conn, conn.transaction():
        sync_registry(conn)
        upsert_dataset_version(
            conn, SourceId.PROTOMAPS_BASEMAP.value, "20261216-z3", now, "published"
        )
    settings = get_settings()
    source_file = basemap_source_path(settings.tiles_dir, "20261216-z3")
    source_file.parent.mkdir(parents=True)
    source_file.touch()
    async with app.open_async():
        assert "refresh_basemap" not in await runner.catch_up(settings)
        source_file.unlink()
        assert await runner.catch_up(settings) == ["refresh_basemap"]


def test_refresh_cables_publishes_even_without_new_catalog(monkeypatch: pytest.MonkeyPatch) -> None:
    """Каталог уже загружен, а слой мог не собраться: публикация повторяется всегда."""
    published: list[str] = []
    monkeypatch.setattr(
        tasks, "load_cables", lambda *_a, **_k: CableLoadReport("cables@x", 1, 2, loaded=False)
    )
    monkeypatch.setattr(tasks, "publish_manifest", lambda *a, **k: published.append("yes"))
    tasks.refresh_cables()
    assert published == ["yes"]
