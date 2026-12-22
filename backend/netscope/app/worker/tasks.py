"""Задачи роли ``ingest`` и расписание периодики (10 §6.2).

| Задача | Очередь | Расписание, UTC | Что делает |
|---|---|---|---|
| ``refresh_rib`` | ingest | 00:20, 08:20, 16:20 | свежие дампы → новая версия RIB-вида (D-12) |
| ``refresh_topology`` | ingest | 03:00 | топологический набор по всем сессиям (08 §5.5) |
| ``refresh_as_registry`` | ingest | каждый час, :10 | iptoasn, если у источника новая версия |
| ``refresh_ip_geo`` | ingest | 04:00 | DB-IP Lite, если вышел новый месяц |
| ``refresh_basemap`` | ingest | 1-е число, 05:00 | подложка Protomaps и манифест слоёв (D-08) |
| ``refresh_geonames`` | ingest | 2-е число, 05:00 | GeoNames, если выгрузка новее; слой городов |
| ``refresh_ixf`` | ingest | 05:30 | экспорты IX-F allowlist; слой IXP |
| ``reconcile_rib`` | default | каждые 10 мин | сверка версий RIB-вида; потеря данных → пересборка |
| ``requeue_stalled`` | default | каждые 10 мин | задачи упавшего воркера — снова в очередь |
| ``prune_mrt_cache`` | default | каждый час, :40 | дампы старше ``mrt_cache_max_age_hours`` |
| ``purge_finished_jobs`` | default | 06:00 | завершённые задачи старше 72 ч, неудачные — 14 сут |

Задачи очереди ``ingest`` выполняются по одной (общая блокировка ``HEAVY_LOCK``).
``queueing_lock`` с именем задачи не даёт поставить вторую такую же, пока первая ждёт:
периодика и догонялка при старте (``runner``) не плодят дублей. Сбои сети повторяются
до 3 раз через 15 мин (10 §6.2); прочие ошибки — нет, задача остаётся ``failed``.

Сборку, которую уже ведёт другой процесс (CLI), задача пропускает: данные и так
обновятся.
"""

import asyncio
import logging
from typing import Any

from procrastinate import RetryStrategy
from procrastinate.exceptions import AlreadyEnqueued
from procrastinate.tasks import Task

from netscope.app.worker.app import HEAVY_LOCK, QUEUE_DEFAULT, QUEUE_INGEST, app
from netscope.catalog.public import load_cables
from netscope.common.config import get_settings
from netscope.common.db import connect, psycopg_conninfo
from netscope.edge.public import ensure_partitions
from netscope.ingest.public import (
    DEFAULT_COLLECTORS,
    TRANSIENT_ERRORS,
    BuildInProgressError,
    ReferenceReport,
    build_rib,
    build_topology,
    fetch_basemap,
    load_ixf,
    refresh_geonames_if_new,
    refresh_reference_if_new,
)
from netscope.ingest.public import prune_mrt_cache as prune_cache_files
from netscope.routing.public import RibReconcileReport, reconcile_rib_versions
from netscope.sources.public import SourceId
from netscope.tiles.public import publish_manifest

logger = logging.getLogger("netscope.worker")

_NETWORK_RETRY = RetryStrategy(max_attempts=3, wait=15 * 60, retry_exceptions=TRANSIENT_ERRORS)
# Сроки хранения завершённых задач очереди (10 §6.1: очистка — периодическая задача default).
_KEEP_SUCCEEDED_HOURS = 72
_KEEP_FAILED_HOURS = 14 * 24


@app.periodic(cron="20 0,8,16 * * *", periodic_id="refresh_rib")
@app.task(
    name="refresh_rib",
    queue=QUEUE_INGEST,
    lock=HEAVY_LOCK,
    queueing_lock="refresh_rib",
    retry=_NETWORK_RETRY,
)
def refresh_rib(timestamp: int | None = None) -> None:
    """Новая версия RIB-вида из свежих дампов коллекторов набора путей (D-12, 08 §5.1).

    Набор путей — ``<data>/sessions.json`` (``netscope ingest select-sessions``); его
    отбор — решение, а не расписание, поэтому воркер его не пересчитывает.

    Raises:
        FileNotFoundError: набора путей нет.
    """
    settings = get_settings()
    sessions = settings.data_dir / "sessions.json"
    if not sessions.exists():
        raise FileNotFoundError(
            f"Нет набора путей {sessions}: сначала netscope ingest select-sessions"
        )
    try:
        report = build_rib(
            psycopg_conninfo(settings), sessions, settings.mrt_cache_dir, refresh=True
        )
    except BuildInProgressError as exc:
        _skipped("refresh_rib", exc)
        return
    logger.info(
        "RIB-вид опубликован",
        extra={
            "action": "rib_published",
            "table_suffix": report.table_suffix,
            "release_id": report.release_id,
            "rows": report.row_count,
            "peers": report.peer_count,
            "seconds": round(report.seconds_total),
        },
    )


@app.periodic(cron="0 3 * * *", periodic_id="refresh_topology")
@app.task(
    name="refresh_topology",
    queue=QUEUE_INGEST,
    lock=HEAVY_LOCK,
    queueing_lock="refresh_topology",
    retry=_NETWORK_RETRY,
)
def refresh_topology(timestamp: int | None = None) -> None:
    """Топологический набор: соседство AS по всем сессиям коллекторов (раз в сутки, 08 §5.5)."""
    settings = get_settings()
    try:
        report = build_topology(
            psycopg_conninfo(settings), DEFAULT_COLLECTORS, settings.mrt_cache_dir, refresh=True
        )
    except BuildInProgressError as exc:
        _skipped("refresh_topology", exc)
        return
    logger.info(
        "Топологический набор опубликован",
        extra={
            "action": "topology_published",
            "dataset_version_id": report.dataset_version_id,
            "release_id": report.release_id,
            "edges": report.edges_kept,
            "as_count": report.as_count,
            "seconds": round(report.seconds_parse + report.seconds_publish),
        },
    )


@app.periodic(cron="10 * * * *", periodic_id="refresh_as_registry")
@app.task(
    name="refresh_as_registry",
    queue=QUEUE_INGEST,
    lock=HEAVY_LOCK,
    queueing_lock="refresh_as_registry",
    retry=_NETWORK_RETRY,
)
def refresh_as_registry(timestamp: int | None = None) -> None:
    """Реестр AS из iptoasn — только если у источника новая версия (проверка — HEAD)."""
    _refresh_reference(SourceId.IPTOASN)


@app.periodic(cron="0 4 * * *", periodic_id="refresh_ip_geo")
@app.task(
    name="refresh_ip_geo",
    queue=QUEUE_INGEST,
    lock=HEAVY_LOCK,
    queueing_lock="refresh_ip_geo",
    retry=_NETWORK_RETRY,
)
def refresh_ip_geo(timestamp: int | None = None) -> None:
    """Гео по IP из DB-IP Lite — только если вышел новый ежемесячный выпуск."""
    _refresh_reference(SourceId.DBIP_LITE)


@app.periodic(cron="0 5 1 * *", periodic_id="refresh_basemap")
@app.task(
    name="refresh_basemap",
    queue=QUEUE_INGEST,
    lock=HEAVY_LOCK,
    queueing_lock="refresh_basemap",
    retry=_NETWORK_RETRY,
)
def refresh_basemap(timestamp: int | None = None) -> None:
    """Подложка: выборка последней сборки Protomaps и публикация манифеста слоёв (D-08).

    Раз в месяц: суше, воде и границам ежедневная свежесть не нужна, а сборки Protomaps
    хранятся неделю — берётся последняя. Верхний zoom — ``basemap_max_zoom``.
    """
    settings = get_settings()
    conninfo = psycopg_conninfo(settings)
    basemap = fetch_basemap(conninfo, settings.tiles_dir, settings.basemap_max_zoom)
    manifest = publish_manifest(conninfo, settings.tiles_dir, settings.tiles_url_prefix)
    logger.info(
        "Подложка обновлена",
        extra={
            "action": "basemap_published",
            "version": basemap.version_label,
            "mb": round(basemap.size_bytes / 1e6),
            "reused": basemap.reused,
            "manifest_version": manifest.manifest_version,
            "manifest_changed": manifest.changed,
        },
    )


@app.periodic(cron="0 5 2 * *", periodic_id="refresh_geonames")
@app.task(
    name="refresh_geonames",
    queue=QUEUE_INGEST,
    lock=HEAVY_LOCK,
    queueing_lock="refresh_geonames",
    retry=_NETWORK_RETRY,
)
def refresh_geonames(timestamp: int | None = None) -> None:
    """Города и страны GeoNames — если выгрузка у источника новее версии в работе (HEAD).

    Раз в месяц: выгрузка ежедневная, но ~250 МБ файлов (``alternateNamesV2``) ради
    редких изменений городов качать каждый день незачем. После загрузки слой городов
    (класс ``open``) пересобирается и публикуется новый манифест.
    """
    settings = get_settings()
    conninfo = psycopg_conninfo(settings)
    report = refresh_geonames_if_new(conninfo, settings.data_dir / "ref")
    if report is None:
        logger.info(
            "Справочник не изменился", extra={"action": "reference_unchanged", "source": "geonames"}
        )
        return
    manifest = publish_manifest(conninfo, settings.tiles_dir, settings.tiles_url_prefix)
    logger.info(
        "GeoNames загружен",
        extra={
            "action": "geonames_loaded",
            "version": report.version,
            "countries": report.catalog.countries,
            "cities": report.catalog.cities,
            "seconds": round(report.seconds),
            "manifest_version": manifest.manifest_version,
        },
    )


@app.task(
    name="refresh_cables",
    queue=QUEUE_INGEST,
    lock=HEAVY_LOCK,
    queueing_lock="refresh_cables",
)
def refresh_cables(timestamp: int | None = None) -> None:
    """Каталог подводных кабелей из файлов пакета, если после выкладки он изменился.

    Расписания нет: данные едут вместе с кодом, поэтому проверка — при старте воркера.
    """
    settings = get_settings()
    conninfo = psycopg_conninfo(settings)
    report = load_cables(conninfo, if_new=True)
    # Публикация — и без новой версии: прошлая могла упасть на сборке слоя (повтор безопасен).
    manifest = publish_manifest(conninfo, settings.tiles_dir, settings.tiles_url_prefix)
    if not report.loaded:
        return
    logger.info(
        "Каталог кабелей загружен",
        extra={
            "action": "cables_loaded",
            "version": report.version,
            "cables": report.cables,
            "landings": report.landings,
            "manifest_version": manifest.manifest_version,
        },
    )


@app.periodic(cron="30 5 * * *", periodic_id="refresh_ixf")
@app.task(
    name="refresh_ixf",
    queue=QUEUE_INGEST,
    lock=HEAVY_LOCK,
    queueing_lock="refresh_ixf",
    retry=_NETWORK_RETRY,
)
def refresh_ixf(timestamp: int | None = None) -> None:
    """Экспорты IX-F из allowlist (раз в сутки, 10 §6.2), затем слой IXP и манифест.

    IXP, исключённые из allowlist, удаляются из каталога и слоя (fail-closed). Недоступный
    экспорт не валит задачу: у его IXP остаётся прежний снимок, причина — в логе.
    """
    settings = get_settings()
    conninfo = psycopg_conninfo(settings)
    report = load_ixf(conninfo)
    manifest = publish_manifest(conninfo, settings.tiles_dir, settings.tiles_url_prefix)
    logger.info(
        "IX-F загружен",
        extra={
            "action": "ixf_loaded",
            "exports": [x.export_key for x in report.loaded],
            "ixps": sum(x.ixps for x in report.loaded),
            "failed": [key for key, _ in report.failed],
            "removed": report.removed,
            "manifest_version": manifest.manifest_version,
        },
    )


@app.periodic(cron="*/10 * * * *", periodic_id="reconcile_rib")
@app.task(name="reconcile_rib", queue=QUEUE_DEFAULT, queueing_lock="reconcile_rib")
async def reconcile_rib(timestamp: int | None = None) -> None:
    """Сверка реестра версий RIB-вида с данными (10 §6.1); потеря данных → пересборка."""
    await reconcile_and_rebuild()


@app.periodic(cron="*/10 * * * *", periodic_id="requeue_stalled")
@app.task(name="requeue_stalled", queue=QUEUE_DEFAULT, queueing_lock="requeue_stalled")
async def requeue_stalled(timestamp: int | None = None) -> None:
    """Задачи упавшего воркера (``doing`` без heartbeat) — снова в очередь (10 §6.1)."""
    await requeue_stalled_jobs()


@app.periodic(cron="40 * * * *", periodic_id="prune_mrt_cache")
@app.task(name="prune_mrt_cache", queue=QUEUE_DEFAULT, queueing_lock="prune_mrt_cache")
def prune_mrt_cache(timestamp: int | None = None) -> None:
    """Удаляет из MRT-кеша дампы старше ``mrt_cache_max_age_hours`` (08 §5.1: ≤ 72 ч)."""
    settings = get_settings()
    removed = prune_cache_files(settings.mrt_cache_dir, settings.mrt_cache_max_age_hours)
    if removed:
        logger.info(
            "MRT-кеш очищен",
            extra={
                "action": "mrt_cache_pruned",
                "files": len(removed),
                "mb": round(sum(size for _, size in removed) / 1e6),
            },
        )


@app.periodic(cron="15 0 * * *", periodic_id="ensure_audit_partitions")
@app.task(
    name="ensure_audit_partitions", queue=QUEUE_DEFAULT, queueing_lock="ensure_audit_partitions"
)
async def ensure_audit_partitions(timestamp: int | None = None) -> None:
    """Секции журнала ``edge.audit_event`` на текущий и два следующих месяца (06 §12).

    Раз в сутки: пропуск запусков на месяц не оставляет журнал без секции.
    """
    conn = await connect(get_settings())
    try:
        created = await ensure_partitions(conn)
    finally:
        await conn.close()
    if created:
        logger.info(
            "Секции журнала аудита созданы",
            extra={"action": "audit_partitions_created", "partitions": created},
        )


@app.periodic(cron="0 6 * * *", periodic_id="purge_finished_jobs")
@app.task(name="purge_finished_jobs", queue=QUEUE_DEFAULT, queueing_lock="purge_finished_jobs")
async def purge_finished_jobs(timestamp: int | None = None) -> None:
    """Удаляет из очереди завершённые задачи: успешные — через 72 ч, остальные — через 14 сут."""
    await app.job_manager.delete_old_jobs(nb_hours=_KEEP_SUCCEEDED_HOURS)
    await app.job_manager.delete_old_jobs(
        nb_hours=_KEEP_FAILED_HOURS,
        include_failed=True,
        include_cancelled=True,
        include_aborted=True,
    )


async def defer_once(task: Task[Any, Any, Any]) -> int | None:
    """Ставит задачу в очередь, если такая же там ещё не ждёт (``queueing_lock``).

    Returns:
        Номер задачи или ``None``: такая же уже в очереди.
    """
    try:
        return await task.defer_async()
    except AlreadyEnqueued:
        return None


async def reconcile_and_rebuild() -> RibReconcileReport | None:
    """Сверяет версии RIB-вида и ставит пересборку, если опубликованных данных не осталось.

    Returns:
        Итог сверки или ``None``: идёт сборка, сверка отложена до следующего запуска.
    """
    conninfo = psycopg_conninfo(get_settings())
    try:
        report = await asyncio.to_thread(reconcile_rib_versions, conninfo)
    except BuildInProgressError:
        return None
    if report.abandoned:
        logger.warning(
            "Удалены брошенные сборки RIB-вида",
            extra={"action": "rib_builds_abandoned", "table_suffixes": list(report.abandoned)},
        )
    if report.needs_rebuild:
        job_id = await defer_once(refresh_rib)
        logger.warning(
            "Данные RIB-вида потеряны (аварийный рестарт PostgreSQL), поставлена пересборка",
            extra={"action": "rib_lost", "table_suffixes": list(report.lost), "job_id": job_id},
        )
    return report


async def requeue_stalled_jobs() -> list[int]:
    """Задачи воркеров без heartbeat дольше 30 с снова ставятся в очередь.

    Воркер, убитый посреди тяжёлой задачи (перезапуск контейнера, OOM), оставляет её в
    ``doing`` с блокировкой ``HEAVY_LOCK`` — без этого остальные загрузки ждали бы вечно.
    Задача начинается заново (10 §6.1). Если такая же уже ждёт в очереди, procrastinate
    закрывает зависшую как ``failed``.

    Returns:
        Номера задач, возвращённых в очередь.
    """
    stalled = list(await app.job_manager.get_stalled_jobs())
    for job in stalled:
        await app.job_manager.retry_job(job)
    ids = [job.id for job in stalled if job.id is not None]
    if ids:
        logger.warning(
            "Зависшие задачи возвращены в очередь",
            extra={"action": "stalled_jobs_requeued", "job_ids": ids},
        )
    return ids


def _refresh_reference(source: SourceId) -> ReferenceReport | None:
    """Справочник ``source``: загрузка, только если у источника новая версия."""
    settings = get_settings()
    report = refresh_reference_if_new(psycopg_conninfo(settings), settings.data_dir / "ref", source)
    if report is None:
        logger.info(
            "Справочник не изменился",
            extra={"action": "reference_unchanged", "source": source.value},
        )
    else:
        logger.info(
            "Справочник загружен",
            extra={
                "action": "reference_loaded",
                "source": report.source,
                "version": report.version,
                "rows": report.rows,
                "seconds": round(report.seconds),
            },
        )
    return report


def _skipped(task: str, exc: BuildInProgressError) -> None:
    logger.info(
        "Сборка пропущена: её уже ведёт другой процесс",
        extra={"action": "build_skipped", "task": task, "reason": str(exc)},
    )
