"""Воркер ingest без БД: расписание 10 §6.2, свойства задач, догонялка, поведение задач."""

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from procrastinate import RetryStrategy

from netscope.app.worker import runner, tasks
from netscope.app.worker.app import HEAVY_LOCK, QUEUE_DEFAULT, QUEUE_INGEST, app
from netscope.common.config import Settings, get_settings
from netscope.common.logging import JsonFormatter
from netscope.ingest.public import TRANSIENT_ERRORS, BuildInProgressError
from netscope.sources.public import SourceId

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)

HEAVY = (
    "refresh_rib",
    "refresh_topology",
    "refresh_as_registry",
    "refresh_ip_geo",
    "refresh_basemap",
    "refresh_geonames",
    "refresh_ixf",
)
LIGHT = (
    "reconcile_rib",
    "requeue_stalled",
    "prune_mrt_cache",
    "purge_finished_jobs",
    "ensure_audit_partitions",
)


def test_schedule_matches_infra_doc() -> None:
    """Расписание периодики — по 10 §6.2 (UTC)."""
    crons = {p.task.name: p.cron for p in app.periodic_registry.periodic_tasks.values()}
    assert crons == {
        "refresh_rib": "20 0,8,16 * * *",
        "refresh_topology": "0 3 * * *",
        "refresh_as_registry": "10 * * * *",
        "refresh_ip_geo": "0 4 * * *",
        "refresh_basemap": "0 5 1 * *",
        "refresh_geonames": "0 5 2 * *",
        "refresh_ixf": "30 5 * * *",
        "reconcile_rib": "*/10 * * * *",
        "requeue_stalled": "*/10 * * * *",
        "prune_mrt_cache": "40 * * * *",
        "purge_finished_jobs": "0 6 * * *",
        "ensure_audit_partitions": "15 0 * * *",
    }


@pytest.mark.parametrize("name", HEAVY)
def test_heavy_tasks_run_one_at_a_time_and_retry_network(name: str) -> None:
    """Загрузки — в очереди ingest под общей блокировкой; сеть повторяется 3 раза через 15 мин."""
    task = app.tasks[name]
    assert (task.queue, task.lock, task.queueing_lock) == (QUEUE_INGEST, HEAVY_LOCK, name)
    retry = task.retry_strategy
    assert isinstance(retry, RetryStrategy)
    assert (retry.max_attempts, retry.wait) == (3, 15 * 60)
    assert set(retry.retry_exceptions or ()) == set(TRANSIENT_ERRORS)


@pytest.mark.parametrize("name", LIGHT)
def test_light_tasks_do_not_block_loads(name: str) -> None:
    """Обслуживание — в очереди default без блокировки загрузок и без дублей в очереди."""
    task = app.tasks[name]
    assert (task.queue, task.lock, task.queueing_lock) == (QUEUE_DEFAULT, None, name)


def test_catch_up_rules_cover_every_load() -> None:
    """Каждая загрузка по расписанию догоняется при старте."""
    # Каталог кабелей едет с кодом: расписания нет, только проверка при старте.
    assert {rule.task.name for rule in runner.CATCH_UP} == {*HEAVY, "refresh_cables"}
    sources = {rule.task.name: rule.source for rule in runner.CATCH_UP}
    assert sources["refresh_rib"] is SourceId.NETSCOPE_RIB
    assert sources["refresh_as_registry"] is SourceId.IPTOASN


@pytest.mark.parametrize(
    ("as_of", "max_age", "due"),
    [
        (None, timedelta(hours=8), True),  # данных ещё нет
        (NOW - timedelta(hours=9), timedelta(hours=8), True),  # пропущен цикл
        (NOW - timedelta(hours=7), timedelta(hours=8), False),  # свежие
        (NOW - timedelta(minutes=5), None, True),  # дешёвая проверка — всегда
    ],
)
def test_is_due(as_of: datetime | None, max_age: timedelta | None, due: bool) -> None:
    assert runner.is_due(as_of, max_age, NOW) is due


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Настройки задач с каталогом данных во временной папке."""
    settings: Settings = get_settings().model_copy(update={"data_dir": tmp_path})
    monkeypatch.setattr(tasks, "get_settings", lambda: settings)
    return tmp_path


def test_refresh_rib_requires_path_set(data_dir: Path) -> None:
    """Без набора путей сборка не начинается: ошибка понятная, не сетевая (без повтора)."""
    with pytest.raises(FileNotFoundError, match="select-sessions"):
        tasks.refresh_rib()


def test_refresh_rib_builds_from_fresh_dumps(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Воркер всегда берёт свежие дампы (refresh) по набору путей из каталога данных."""
    (data_dir / "sessions.json").write_text("{}", encoding="utf-8")
    calls: list[tuple[Any, ...]] = []

    def fake_build(conninfo: str, sessions: Path, cache: Path, refresh: bool) -> Any:
        calls.append((sessions, cache, refresh))
        raise BuildInProgressError("RIB-вид: сборка уже идёт в другом процессе")

    monkeypatch.setattr(tasks, "build_rib", fake_build)
    tasks.refresh_rib()  # чужая сборка — пропуск, а не ошибка
    assert calls == [(data_dir / "sessions.json", data_dir / "mrt", True)]


def test_reference_tasks_check_their_source(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Задачи справочников проверяют каждая свой источник; кеш — <data>/ref."""
    seen: list[tuple[Path, SourceId]] = []

    def fake_refresh(conninfo: str, cache_dir: Path, source: SourceId) -> None:
        seen.append((cache_dir, source))

    monkeypatch.setattr(tasks, "refresh_reference_if_new", fake_refresh)
    tasks.refresh_as_registry()
    tasks.refresh_ip_geo()
    assert seen == [(data_dir / "ref", SourceId.IPTOASN), (data_dir / "ref", SourceId.DBIP_LITE)]


def test_prune_uses_configured_age(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Срок MRT-кеша — из настроек (NETSCOPE_MRT_CACHE_MAX_AGE_HOURS)."""
    seen: list[tuple[Path, float]] = []

    def fake_prune(cache_dir: Path, max_age_hours: float) -> list[tuple[Path, int]]:
        seen.append((cache_dir, max_age_hours))
        return [(cache_dir / "old.gz", 10**6)]

    monkeypatch.setattr(tasks, "prune_cache_files", fake_prune)
    tasks.prune_mrt_cache()
    assert seen == [(data_dir / "mrt", 72.0)]


def test_json_log_line_carries_extra_fields() -> None:
    """Лог — одна строка JSON: время UTC, уровень, сообщение и поля из extra."""
    record = logging.LogRecord(
        "netscope.worker", logging.INFO, __file__, 1, "готово %s", ("x",), None
    )
    record.action = "rib_published"
    record.table_suffix = 7
    line = JsonFormatter().format(record)
    payload = json.loads(line)
    assert "\n" not in line
    assert payload["msg"] == "готово x"
    assert payload["level"] == "info"
    assert payload["action"] == "rib_published"
    assert payload["table_suffix"] == 7
    assert payload["ts"].endswith("+00:00")
