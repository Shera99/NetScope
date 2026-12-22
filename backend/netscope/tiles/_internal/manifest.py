"""Публикация манифеста слоёв карты (D-08, 07 §11.6, 06 §1.1).

Один шаг публикации (07 §12.2 п. 5):

1. для каждого класса — файл ``public/<класс>-<версия>.pmtiles``: выборка из ``sources/``
   (жёсткая ссылка, файл не копируется) или сборка Tippecanoe из БД (векторные классы, если
   файла этой версии ещё нет); артефакт с lineage — в ``sources.artifact``;
2. если слои не изменились — новая версия не создаётся (повтор безопасен);
3. иначе в одной транзакции: прежняя версия — ``superseded`` с ``keep_until`` = +7 суток,
   новая — ``published``;
4. после фиксации — ``manifest/<N>.json`` и атомарная замена ``current.json``;
5. файлы версий, срок которых истёк и на которые не ссылается ни один живой манифест,
   удаляются. Класс отозванного источника не ждёт 7 суток: его файлы удаляются сразу
   (снятие тайлов ≤ 4 ч, D-29), а ``drop_old`` убирает все прежние версии — для снятия
   одного поставщика внутри класса. В R2 удаление повторяет ``docker/tiles-sync``.

Класс собирается отдельно: сбой одного (Tippecanoe, диск, битый файл, пропавший вход
подложки) не отменяет публикацию остальных и, главное, снятие отозванного. У такого класса
остаётся прежний слой, а публикация после записи файлов заканчивается ``TilePublishError`` —
задача воркера и CLI видят неудачу.

``current.json`` всегда переписывается из опубликованной записи БД: если процесс упал
между фиксацией и записью файла, следующий запуск восстановит указатель.
"""

import json
import logging
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
from psycopg import Connection
from psycopg.types.json import Jsonb

from netscope.catalog.public import ixp_dataset_versions, ixp_fingerprint
from netscope.common.db import AsyncConn, fetch_one, required_row
from netscope.sources.public import (
    SOURCES,
    artifact_id,
    published_version,
    register_artifact,
    registry_status,
    sync_registry,
)
from netscope.tiles._internal.cables_class import build_cables_class, cables_attribution
from netscope.tiles._internal.classes import (
    CLASSES,
    MANIFEST_FILE,
    RETAINED_DAYS,
    TileClass,
    basemap_source_path,
    class_file_name,
    imagery_source_path,
    layer_version,
    public_dir,
)
from netscope.tiles._internal.ixf_class import build_ixf_class, ixf_attribution
from netscope.tiles._internal.open_class import build_open_class
from netscope.tiles._internal.osm_class import build_osm_class
from netscope.tiles._internal.pmtiles import PmtilesFormatError, read_header
from netscope.tiles._internal.tippecanoe import TileBuildError

logger = logging.getLogger(__name__)

# pg_advisory_lock публикации манифеста: публикация короткая, вторая ждёт первую.
_PUBLISH_LOCK = 0x4E53_0003
_HIDDEN_STATUSES = frozenset({"planned", "suspended", "withdrawn"})
# Готовые файлы классов вида extract: где их оставил ingest.
_EXTRACT_PATHS: dict[str, Callable[[Path, str], Path]] = {
    "base": basemap_source_path,
    "imagery": imagery_source_path,
}
# Сборщики векторных классов: читают БД в транзакции публикации, пишут файл Tippecanoe.
_VECTOR_BUILDERS: dict[str, Callable[[Connection[Any], Path], Path]] = {
    "open": build_open_class,
    "ixf": build_ixf_class,
    "open-osm": build_osm_class,
    "cables": build_cables_class,
}
# Классы, чья версия — отпечаток содержимого (снятие источника тоже меняет слой), их lineage
# и атрибуция (несколько поставщиков в одном классе); остальным — версия и атрибуция набора.
_CONTENT_VERSIONS: dict[str, Callable[[Connection[Any]], str | None]] = {"ixf": ixp_fingerprint}
_LINEAGE: dict[str, Callable[[Connection[Any]], list[int]]] = {"ixf": ixp_dataset_versions}
_ATTRIBUTION: dict[str, Callable[[Connection[Any]], list[dict[str, str]]]] = {
    "ixf": ixf_attribution,
    "cables": cables_attribution,
}


@dataclass(frozen=True, slots=True)
class PublishReport:
    """Итог публикации манифеста."""

    manifest_version: int
    changed: bool  # False — слои не изменились, осталась прежняя версия
    available: tuple[str, ...]  # id доступных слоёв
    unavailable: tuple[tuple[str, str], ...]  # (id слоя, reason_code)
    removed_files: tuple[str, ...]  # файлы истёкших версий
    failed: tuple[tuple[str, str], ...] = ()  # (id слоя, ошибка): остался прежний слой


class TilePublishError(RuntimeError):
    """Часть классов не собралась; остальное опубликовано (``report``)."""

    def __init__(self, report: PublishReport) -> None:
        self.report = report
        super().__init__("; ".join(f"{layer}: {error}" for layer, error in report.failed))


class _SourceFileMissingError(RuntimeError):
    """Версия набора опубликована, а файла входа в каталоге данных нет."""


def publish_manifest(
    conninfo: str,
    tiles_dir: Path,
    url_prefix: str,
    now: datetime | None = None,
    *,
    drop_old: bool = False,
) -> PublishReport:
    """Собирает классы, публикует манифест и чистит истёкшие версии (см. модуль).

    Raises:
        TilePublishError: часть классов не собралась; манифест и чистка при этом выполнены.
    """
    moment = now or datetime.now(UTC)
    public = public_dir(tiles_dir)
    (public / "manifest").mkdir(parents=True, exist_ok=True)
    with psycopg.connect(conninfo, autocommit=True) as conn:
        conn.execute("SELECT pg_advisory_lock(%s)", (_PUBLISH_LOCK,))
        with conn.transaction():
            sync_registry(conn)
            current = conn.execute(
                "SELECT manifest_version, body FROM tiles.tile_manifest WHERE status = 'published'"
            ).fetchone()
            previous = {x["class"]: x for x in (current[1].get("layers", []) if current else [])}
            failed: list[tuple[str, str]] = []
            built: list[tuple[dict[str, Any], int | None]] = []
            for cls in CLASSES:
                try:
                    with conn.transaction():  # точка сохранения: сбой класса не рвёт публикацию
                        built.append(_build_layer(conn, cls, tiles_dir, url_prefix, moment))
                except (TileBuildError, PmtilesFormatError, _SourceFileMissingError, OSError) as e:
                    logger.error(
                        "Класс тайлов не собран",
                        extra={"action": "tile_class_failed", "class": cls.class_name},
                        exc_info=True,
                    )
                    failed.append((cls.layer_id, f"{type(e).__name__}: {e}"))
                    built.append(_keep_previous(conn, cls, previous.get(cls.class_name)))
            layers = [layer for layer, _ in built]
            artifact_ids = sorted({a for _, a in built if a is not None})
            if current is not None and current[1].get("layers") == layers:
                changed = False
                version, body = int(current[0]), dict(current[1])
            else:
                changed = True
                version, body = _insert_version(conn, layers, artifact_ids, moment)
        _write_files(public, version, body)
        if drop_old:
            conn.execute(
                "UPDATE tiles.tile_manifest SET keep_until = %s "
                "WHERE status = 'superseded' AND keep_until > %s",
                (moment, moment),
            )
        denied = {x["class"] for x in layers if x.get("reason_code") == "SOURCE_NOT_DISPLAYABLE"}
        removed = _prune(conn, public, moment, denied)
    report = PublishReport(
        manifest_version=version,
        changed=changed,
        available=tuple(layer["id"] for layer in layers if layer["available"]),
        unavailable=tuple(
            (layer["id"], layer["reason_code"]) for layer in layers if not layer["available"]
        ),
        removed_files=removed,
        failed=tuple(failed),
    )
    if failed:
        raise TilePublishError(report)
    return report


async def current_manifest(conn: AsyncConn) -> dict[str, Any] | None:
    """Опубликованная запись манифеста — та же, что в ``current.json``; ``None`` — её ещё нет."""
    row = await fetch_one(conn, "SELECT body FROM tiles.tile_manifest WHERE status = 'published'")
    return dict(row[0]) if row else None


def _build_layer(
    conn: Connection[Any], cls: TileClass, tiles_dir: Path, url_prefix: str, now: datetime
) -> tuple[dict[str, Any], int | None]:
    """Слой манифеста класса и артефакт его файла; недоступный слой — без артефакта.

    Fail-closed (D-08): источник не публичен или приостановлен — класс не собирается.
    """
    source = SOURCES[cls.source]
    version = published_version(conn, cls.source.value)
    if not source.displayed or (version is not None and version.source_status in _HIDDEN_STATUSES):
        return _unavailable(cls, "SOURCE_NOT_DISPLAYABLE"), None
    # Прочие наборы, значения которых в файле класса: отозван любой — слоя нет.
    for required in cls.requires:
        if (
            not SOURCES[required].displayed
            or registry_status(conn, required.value) in _HIDDEN_STATUSES
        ):
            return _unavailable(cls, "SOURCE_NOT_DISPLAYABLE"), None
    if version is None:
        return _unavailable(cls, "DATA_REBUILDING"), None
    content = _CONTENT_VERSIONS.get(cls.class_name)
    if content is not None:
        fingerprint = content(conn)
        if fingerprint is None:
            return _unavailable(cls, "DATA_REBUILDING"), None
        layer_ver = layer_version(cls, fingerprint)
    else:
        layer_ver = layer_version(cls, version.version_label)
    name = class_file_name(cls, layer_ver)
    target = public_dir(tiles_dir) / name
    if not target.exists():
        if cls.kind == "vector":
            _VECTOR_BUILDERS[cls.class_name](conn, target)
        else:
            origin = _EXTRACT_PATHS[cls.class_name](tiles_dir, version.version_label)
            if not origin.exists():
                # Том данных потерян, а БД восстановлена: файл может быть цел в R2 (tiles-sync).
                raise _SourceFileMissingError(f"нет файла входа {origin.name}")
            _link_or_copy(origin, target)
    try:
        header = read_header(target)
    except PmtilesFormatError:
        target.unlink()  # иначе битый файл считался бы готовым и в следующий раз
        raise
    lineage = _LINEAGE.get(cls.class_name)
    inputs = lineage(conn) if lineage is not None else [version.dataset_version_id]
    for required in cls.requires:
        if (used := published_version(conn, required.value)) is not None:
            inputs.append(used.dataset_version_id)
    artifact = register_artifact(conn, "pmtiles", name, "bulk", now, inputs)
    attribution_of = _ATTRIBUTION.get(cls.class_name)
    layer: dict[str, Any] = {
        "id": cls.layer_id,
        "class": cls.class_name,
        "kind": "pmtiles",
        "url": f"{url_prefix.rstrip('/')}/{name}",
        "version": layer_ver,
        "available": True,
        "incomplete": cls.incomplete,
        "data_as_of": version.data_as_of.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        "tile_distribution": "static",
        "min_zoom": header.min_zoom,
        "max_zoom": header.max_zoom,
        "attribution": (
            attribution_of(conn)
            if attribution_of is not None
            else [
                {
                    "source_id": source.id.value,
                    "text": source.attribution_text,
                    "url": source.home_url,
                }
            ]
        ),
    }
    return layer, artifact


def _keep_previous(
    conn: Connection[Any], cls: TileClass, layer: dict[str, Any] | None
) -> tuple[dict[str, Any], int | None]:
    """Прежний слой класса, который не собрался; не было доступного — ``DATA_REBUILDING``.

    Отозванный источник сюда не попадает: ``_build_layer`` решает это до сборки.
    """
    if layer is None or not layer.get("available"):
        return _unavailable(cls, "DATA_REBUILDING"), None
    return layer, artifact_id(conn, "pmtiles", Path(layer["url"]).name)


def _unavailable(cls: TileClass, reason_code: str) -> dict[str, Any]:
    return {
        "id": cls.layer_id,
        "class": cls.class_name,
        "available": False,
        "reason_code": reason_code,
    }


def _link_or_copy(origin: Path, target: Path) -> None:
    """Жёсткая ссылка на вход (тот же том); иначе копия через временный файл."""
    try:
        target.hardlink_to(origin)
    except OSError:
        tmp = target.with_name(f".{target.name}.copy")
        shutil.copyfile(origin, tmp)
        tmp.replace(target)


def _insert_version(
    conn: Connection[Any], layers: list[dict[str, Any]], artifact_ids: list[int], now: datetime
) -> tuple[int, dict[str, Any]]:
    """Новая опубликованная версия; прежняя — ``superseded`` и живёт ещё 7 суток."""
    conn.execute(
        "UPDATE tiles.tile_manifest SET status = 'superseded', keep_until = %s "
        "WHERE status = 'published'",
        (now + timedelta(days=RETAINED_DAYS),),
    )
    row = conn.execute(
        "INSERT INTO tiles.tile_manifest (status, body, artifact_ids, published_at) "
        "VALUES ('published', '{}'::jsonb, %s, %s) RETURNING manifest_version",
        (artifact_ids, now),
    ).fetchone()
    version = int(required_row(row, "tile_manifest RETURNING")[0])
    body: dict[str, Any] = {
        "manifest_version": version,
        "published_at": now.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        "layers": layers,
        "retained_versions_days": RETAINED_DAYS,
    }
    conn.execute(
        "UPDATE tiles.tile_manifest SET body = %s WHERE manifest_version = %s",
        (Jsonb(body), version),
    )
    return version, body


def _write_files(public: Path, version: int, body: dict[str, Any]) -> None:
    """``manifest/<N>.json`` и атомарная замена ``current.json`` той же записью."""
    text = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
    _atomic_write(public / "manifest" / f"{version}.json", text)
    _atomic_write(public / MANIFEST_FILE, text)


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _prune(conn: Connection[Any], public: Path, now: datetime, denied: set[str]) -> tuple[str, ...]:
    """Удаляет файлы версий старше срока хранения, если на них не ссылается живой манифест.

    Файлы классов ``denied`` (источник отозван) удаляются, даже если манифест ещё живой.
    """
    rows = conn.execute(
        "SELECT manifest_version, body, status = 'published' OR keep_until > %s "
        "FROM tiles.tile_manifest WHERE status <> 'withdrawn'",
        (now,),
    ).fetchall()
    alive_files: set[str] = set()
    expired_versions: list[int] = []
    for version, body, alive in rows:
        if alive:
            alive_files.update(
                Path(layer["url"]).name
                for layer in body.get("layers", [])
                if layer.get("url") and layer["class"] not in denied
            )
        else:
            expired_versions.append(int(version))
    removed: list[str] = []
    for path in sorted(public.glob("*.pmtiles")):
        if path.name not in alive_files:
            path.unlink()
            removed.append(path.name)
    for version in expired_versions:
        manifest = public / "manifest" / f"{version}.json"
        if manifest.exists():
            manifest.unlink()
            removed.append(f"manifest/{version}.json")
    return tuple(removed)
