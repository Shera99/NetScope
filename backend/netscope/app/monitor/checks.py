"""Что проверяет мониторинг (10 §14.2): правила — чистые функции, чтение — отдельно.

Каждая проверка возвращает список проблем; пустой список — всё в порядке. В тексте нет
адресов, паролей и данных посетителей: он уходит во внешний сервис.

Две группы — две проверки Healthchecks с разной терпимостью (docs/runbooks/monitoring.md):

- ``server`` — БД, ``api``, воркер, диск: чинить сразу;
- ``data`` — свежесть, RIB-вид, расчёт маршрута, задачи загрузок: допускает пересборку.
"""

import shutil
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from netscope.common.db import AsyncConn, fetch_all, fetch_one
from netscope.integrations.public import fetch_json, http_status
from netscope.routing.public import current_release
from netscope.sources.public import SourceId, SourceState, source_catalog
from netscope.tiles.public import MANIFEST_FILE, current_manifest

# Наборы, которые обязаны обновляться; порог — ``stale_after`` реестра. Не входят: RIS и
# RouteViews (входы RIB-вида и топологии), iptoasn (источник сам не обновляется неделями),
# IX-F (allowlist может быть пуст), OSM (выборка вручную). Сбой их загрузки виден в очереди.
WATCHED = (
    SourceId.NETSCOPE_RIB,
    SourceId.NETSCOPE_TOPOLOGY,
    SourceId.DBIP_LITE,
    SourceId.GEONAMES,
)
# Маршрут, который есть всегда: полный путь запроса api → БД → расчёт.
PROBE_ROUTE = "/v1/routes?a=AS6939&b=8.8.8.8"
# Воркер обновляет отметку каждые несколько секунд; запас — на перезапуск при выкатке.
WORKER_SILENT = timedelta(minutes=5)
# Самая долгая тяжёлая сборка — около часа; ждать или выполняться дольше задаче незачем.
JOB_STUCK = timedelta(hours=4)
# Успешные задачи очередь хранит 72 ч: за этим сроком «последняя неудачная» — уже не факт.
FAILED_WINDOW = timedelta(hours=72)

# Последняя завершённая задача каждого вида: неудача, за которой был успех, не проблема.
_LAST_FINISHED = """
SELECT DISTINCT ON (j.task_name) j.task_name, j.status::text, e.at
FROM procrastinate.procrastinate_jobs j
JOIN LATERAL (SELECT max(at) AS at FROM procrastinate.procrastinate_events
              WHERE job_id = j.id) e ON true
WHERE j.status IN ('succeeded', 'failed')
ORDER BY j.task_name, j.id DESC
"""
# Ждущие (кроме отложенных на будущее: повтор через 15 мин) и выполняемые задачи.
_PENDING = """
SELECT j.task_name, j.status::text,
       greatest(max(e.at), j.scheduled_at)
FROM procrastinate.procrastinate_jobs j
JOIN procrastinate.procrastinate_events e ON e.job_id = j.id
WHERE j.status IN ('todo', 'doing') AND (j.scheduled_at IS NULL OR j.scheduled_at <= %s)
GROUP BY j.id
"""


@dataclass(frozen=True, slots=True)
class LastJob:
    """Последняя завершённая задача вида ``task``."""

    task: str
    status: str
    at: datetime


@dataclass(frozen=True, slots=True)
class PendingJob:
    """Задача, которая ждёт (``todo``) или выполняется (``doing``) с момента ``since``."""

    task: str
    status: str
    since: datetime


def _hours(delta: timedelta) -> str:
    return f"{delta.total_seconds() / 3600:.1f} ч"


def stale_problems(states: Iterable[SourceState], now: datetime) -> list[str]:
    """Обязательные наборы (``WATCHED``) без данных или старше порога реестра."""
    problems = []
    for state in states:
        source = state.source
        if source.id not in WATCHED or source.stale_after is None:
            continue
        if state.data_as_of is None:
            problems.append(f"{source.id.value}: данных нет")
        elif (age := now - state.data_as_of) > source.stale_after:
            problems.append(
                f"{source.id.value}: данным {_hours(age)}, порог {_hours(source.stale_after)}"
            )
    return problems


def job_problems(
    finished: Iterable[LastJob], pending: Iterable[PendingJob], now: datetime
) -> list[str]:
    """Загрузки, чей последний запуск неудачен, и задачи, застрявшие в очереди."""
    problems = [
        f"задача {job.task}: последний запуск неудачен"
        for job in finished
        if job.status == "failed" and now - job.at <= FAILED_WINDOW
    ]
    problems += [
        f"задача {job.task}: {'выполняется' if job.status == 'doing' else 'ждёт'} "
        f"{_hours(now - job.since)}"
        for job in pending
        if now - job.since > JOB_STUCK
    ]
    return problems


def worker_problems(last_heartbeat: datetime | None, now: datetime) -> list[str]:
    """Воркер не отмечался дольше ``WORKER_SILENT`` или не запущен."""
    if last_heartbeat is None:
        return ["воркер не запущен"]
    silent = now - last_heartbeat
    return [f"воркер молчит {_hours(silent)}"] if silent > WORKER_SILENT else []


def disk_problems(path: Path, min_free_pct: float) -> list[str]:
    """Свободного места на диске каталога данных меньше ``min_free_pct`` процентов."""
    usage = shutil.disk_usage(path)
    free_pct = 100 * usage.free / usage.total
    if free_pct >= min_free_pct:
        return []
    return [f"диск: свободно {free_pct:.0f}% ({usage.free / 1e9:.0f} ГБ)"]


async def server_problems(
    conn: AsyncConn, api_url: str, data_dir: Path, min_free_pct: float, now: datetime
) -> list[str]:
    """Группа ``server``: ``api`` готов, воркер жив, на диске есть место."""
    problems = []
    status = await http_status(f"{api_url}/readyz")
    if status != 200:
        problems.append(f"api /readyz: {status or 'нет ответа'}")
    row = await fetch_one(
        conn, "SELECT max(last_heartbeat) FROM procrastinate.procrastinate_workers"
    )
    problems += worker_problems(row[0] if row else None, now)
    problems += disk_problems(data_dir, min_free_pct)
    return problems


async def tile_problems(conn: AsyncConn, tiles_url: str) -> list[str]:
    """На сайте тот же манифест тайлов, что опубликован в БД (выгрузка в R2 не отстала).

    Локальная раздача (префикс без ``https://``) не проверяется: выгрузки нет.
    """
    if not tiles_url.startswith("https://"):
        return []
    published = await current_manifest(conn)
    if published is None:
        return ["манифест тайлов не опубликован"]
    shown = await fetch_json(f"{tiles_url.rstrip('/')}/{MANIFEST_FILE}")
    if shown is None:
        return ["тайлы на сайте недоступны"]
    want, got = published.get("manifest_version"), shown.get("manifest_version")
    return [] if got == want else [f"тайлы на сайте: манифест v{got}, опубликован v{want}"]


async def data_problems(
    conn: AsyncConn, api_url: str, now: datetime, tiles_url: str = ""
) -> list[str]:
    """Группа ``data``: RIB-вид, расчёт маршрута, свежесть наборов, загрузки, тайлы на сайте."""
    problems = []
    if await current_release(conn) is None:
        problems.append("RIB-вида нет: данные пересобираются")
    else:
        status = await http_status(api_url + PROBE_ROUTE)
        if status != 200:
            problems.append(f"маршрут не строится: {status or 'нет ответа'}")
    problems += stale_problems(await source_catalog(conn, None, now), now)
    finished = [LastJob(*row) for row in await fetch_all(conn, _LAST_FINISHED)]
    pending = [PendingJob(*row) for row in await fetch_all(conn, _PENDING, (now,))]
    problems += job_problems(finished, pending, now)
    problems += await tile_problems(conn, tiles_url)
    return problems
