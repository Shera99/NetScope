"""Запуск роли ``ingest``: подготовка при старте и цикл воркера (10 §6.1).

Периодика procrastinate ставит задачу, только если её время прошло не больше 10 мин
назад: пропущенные запуски (воркер был остановлен, Mac спал) она не догоняет. Поэтому
при старте, до цикла:

1. задачи упавшего воркера возвращаются в очередь;
2. реестр версий RIB-вида сверяется с данными (брошенные сборки, потеря UNLOGGED);
3. догонялка: загрузки, чьи данные старше периода, ставятся сразу (``CATCH_UP``).
   Справочники проверяются при каждом старте: проверка — один HEAD, а файл качается,
   только если у источника новая версия. Подложка качается и тогда, когда её версия есть в
   БД, а файла нет: БД восстановили из бэкапа, том данных — новый.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from procrastinate.tasks import Task

from netscope.app.worker import tasks
from netscope.app.worker.app import INGEST_QUEUES, app
from netscope.common.config import Settings
from netscope.common.db import connect
from netscope.common.logging import configure_logging
from netscope.sources.public import SourceId, source_catalog
from netscope.tiles.public import basemap_source_path


@dataclass(frozen=True, slots=True)
class CatchUp:
    """Правило догонялки: задача обновляет набор ``source`` и нужна, если он старше ``max_age``.

    ``max_age=None`` — задача ставится при каждом старте (дешёвая проверка версии).
    """

    task: Task[Any, Any, Any]
    source: SourceId
    max_age: timedelta | None


CATCH_UP: tuple[CatchUp, ...] = (
    CatchUp(tasks.refresh_rib, SourceId.NETSCOPE_RIB, timedelta(hours=8)),
    CatchUp(tasks.refresh_topology, SourceId.NETSCOPE_TOPOLOGY, timedelta(hours=24)),
    CatchUp(tasks.refresh_as_registry, SourceId.IPTOASN, None),
    CatchUp(tasks.refresh_ip_geo, SourceId.DBIP_LITE, None),
    CatchUp(tasks.refresh_basemap, SourceId.PROTOMAPS_BASEMAP, timedelta(days=35)),
    CatchUp(tasks.refresh_geonames, SourceId.GEONAMES, timedelta(days=35)),
    CatchUp(tasks.refresh_cables, SourceId.NETSCOPE_CABLES, None),
    CatchUp(tasks.refresh_ixf, SourceId.IXF, timedelta(hours=24)),
)


def is_due(data_as_of: datetime | None, max_age: timedelta | None, now: datetime) -> bool:
    """Нужна ли загрузка при старте: данных нет, они старше ``max_age`` или проверка дешёвая.

    Момент данных у RIB-вида и топологии — самый старый входной дамп (каталог источников).
    """
    if max_age is None or data_as_of is None:
        return True
    return now - data_as_of > max_age


async def catch_up(settings: Settings, now: datetime | None = None) -> list[str]:
    """Ставит в очередь загрузки, пропущенные, пока воркер не работал.

    Returns:
        Имена поставленных задач (уже ждущие в очереди не повторяются).
    """
    moment = now or datetime.now(UTC)
    async with await connect(settings) as conn:
        states = await source_catalog(conn, None, moment)
    as_of = {state.source.id: state.data_as_of for state in states}
    for state in states:
        if (
            state.source.id is SourceId.PROTOMAPS_BASEMAP
            and state.dataset_version is not None
            and not basemap_source_path(settings.tiles_dir, state.dataset_version).exists()
        ):
            as_of[state.source.id] = None
    deferred: list[str] = []
    for rule in CATCH_UP:
        due = is_due(as_of.get(rule.source), rule.max_age, moment)
        if due and await tasks.defer_once(rule.task) is not None:
            deferred.append(rule.task.name)
    return deferred


async def prepare(settings: Settings) -> None:
    """Подготовка при старте: зависшие задачи, сверка версий RIB-вида, догонялка."""
    await tasks.requeue_stalled_jobs()
    await tasks.reconcile_and_rebuild()
    deferred = await catch_up(settings)
    tasks.logger.info(
        "Воркер ingest запускается",
        extra={"action": "worker_start", "queues": list(INGEST_QUEUES), "caught_up": deferred},
    )


async def run_ingest(settings: Settings) -> None:
    """Роль ``ingest``: тяжёлые загрузки и обслуживание в одном процессе (локально, шаг 1).

    Тяжёлые задачи идут по одной (``HEAVY_LOCK``), обслуживание — параллельно с ними.
    Периодику регистрирует этот же процесс (10 §6.1: роли ``scheduler`` нет). SIGTERM:
    новые задачи не берутся, текущие дорабатывают; убитая задача вернётся в очередь при
    следующем старте (``requeue_stalled``).
    """
    configure_logging()
    async with app.open_async():
        await prepare(settings)
        await app.run_worker_async(
            queues=list(INGEST_QUEUES),
            concurrency=settings.worker_concurrency,
            name="ingest",
        )
