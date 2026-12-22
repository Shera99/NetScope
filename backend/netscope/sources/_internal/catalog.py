"""Каталог источников для страницы «Источники и атрибуция» (07 §11.14).

Для каждого набора из реестра в коде — версии, которые сейчас в работе, их свежесть и
статус. Версии в работе:

- у набора, вошедшего в выпуск данных (RIB-вид, топологический набор, их входные дампы
  RIS и RouteViews), — версии этого выпуска;
- у остальных (iptoasn, DB-IP Lite, подменяются на месте) — последняя опубликованная.

Момент данных производной версии — самый старый из её входов: RIB-вид, собранный в 20:00
из дампов 16:00, описывает сеть на 16:00. У набора из нескольких файлов (дампы разных
коллекторов) свежесть определяет самый старый файл.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from netscope.common.db import AsyncConn, fetch_all, fetch_one
from netscope.sources._internal.registry import SOURCES, DataSource, SourceId, split_archive_label

SourceStatus = Literal["active", "degraded", "revoked", "not_displayed"]

# Версии выпуска: RIB-вид, топологический набор и их входы. Момент данных версии —
# у производной самый старый вход, у листовой — свой (так же в _LATEST_PUBLISHED).
_RELEASE_VERSIONS = """
WITH rel AS (
  SELECT rib_version, graph_version FROM sources.data_release
  WHERE release_id = COALESCE(%s, (SELECT max(release_id) FROM sources.data_release))
), roots AS (
  SELECT rib_version AS id FROM rel
  UNION SELECT graph_version FROM rel WHERE graph_version IS NOT NULL
), used AS (
  SELECT id FROM roots
  UNION SELECT i.input_dataset_version_id FROM sources.dataset_version_input i
  JOIN roots r ON r.id = i.dataset_version_id
)
SELECT ds.code, dv.version_label,
  COALESCE(
    (SELECT min(x.data_as_of) FROM sources.dataset_version_input i
     JOIN sources.dataset_version x ON x.dataset_version_id = i.input_dataset_version_id
     WHERE i.dataset_version_id = dv.dataset_version_id),
    dv.data_as_of)
FROM sources.dataset_version dv JOIN sources.data_source ds USING (source_id)
WHERE dv.dataset_version_id IN (SELECT id FROM used)
"""

# Последняя опубликованная версия каждого набора — для наборов вне выпуска.
_LATEST_PUBLISHED = """
SELECT DISTINCT ON (ds.code) ds.code, dv.version_label,
  COALESCE(
    (SELECT min(x.data_as_of) FROM sources.dataset_version_input i
     JOIN sources.dataset_version x ON x.dataset_version_id = i.input_dataset_version_id
     WHERE i.dataset_version_id = dv.dataset_version_id),
    dv.data_as_of)
FROM sources.dataset_version dv JOIN sources.data_source ds USING (source_id)
WHERE dv.status = 'published'
ORDER BY ds.code, dv.data_as_of DESC, dv.dataset_version_id DESC
"""


@dataclass(frozen=True, slots=True)
class SourceState:
    """Набор данных из реестра и его текущее состояние."""

    source: DataSource
    status: SourceStatus
    dataset_version: str | None  # метка версии; у дампов коллекторов — файл самого старого
    data_as_of: datetime | None
    collectors: tuple[str, ...]  # коллекторы, чьи дампы в работе (RIS, RouteViews)


def source_status(
    source: DataSource, registry_status: str, data_as_of: datetime | None, now: datetime
) -> SourceStatus:
    """Статус источника в API (07 §11.14).

    ``not_displayed`` — источник с display_scope none/internal (R2-6); ``revoked`` —
    разрешение приостановлено или отозвано; ``degraded`` — данные старше порога свежести
    или их ещё нет; иначе ``active``.
    """
    if not source.displayed:
        return "not_displayed"
    if registry_status in ("suspended", "withdrawn"):
        return "revoked"
    if source.stale_after is not None and (
        data_as_of is None or now - data_as_of > source.stale_after
    ):
        return "degraded"
    return "active"


WITHHELD_STATUSES = ("suspended", "withdrawn")


async def withheld_sources(conn: AsyncConn) -> frozenset[SourceId]:
    """Наборы, значения которых API не отдаёт (fail-closed, D-29, 07 §8.2).

    Разрешение приостановлено или отозвано (``sources.data_source.status``). Набор, ещё не
    записанный в таблицу, считается действующим, как в ``source_catalog``. Читается на
    каждом запросе: политика применяется при каждом чтении, а не при сборке (07 §14).
    """
    rows = await fetch_all(
        conn,
        "SELECT code FROM sources.data_source WHERE status = ANY(%s)",
        (list(WITHHELD_STATUSES),),
    )
    known = {s.value for s in SourceId}
    return frozenset(SourceId(code) for (code,) in rows if code in known)


async def latest_release(conn: AsyncConn, rib_version: int) -> int | None:
    """Последний выпуск данных с этим RIB-видом — ``meta.dataset_version`` в API (06 §5.4)."""
    row = await fetch_one(
        conn,
        "SELECT max(release_id) FROM sources.data_release WHERE rib_version = %s",
        (rib_version,),
    )
    return int(row[0]) if row and row[0] is not None else None


async def source_catalog(
    conn: AsyncConn, release_id: int | None, now: datetime
) -> list[SourceState]:
    """Состояние всех наборов реестра в порядке реестра.

    ``release_id`` — текущий выпуск данных; ``None`` (RIB-вид пересобирается) — последний
    выпуск. Набор, ещё не записанный в ``sources.data_source``, считается действующим:
    реестр в коде — источник истины. Плановые (``planned``) наборы не показываются.
    """
    statuses = dict(await fetch_all(conn, "SELECT code, status FROM sources.data_source"))
    in_release: dict[str, list[tuple[str, datetime]]] = defaultdict(list)
    for code, label, as_of in await fetch_all(conn, _RELEASE_VERSIONS, (release_id,)):
        in_release[code].append((label, as_of))
    latest = {
        code: [(label, as_of)] for code, label, as_of in await fetch_all(conn, _LATEST_PUBLISHED)
    }
    out: list[SourceState] = []
    for source in SOURCES.values():
        registry_status = statuses.get(source.id.value, "active")
        if registry_status == "planned":
            continue
        versions = in_release.get(source.id.value) or latest.get(source.id.value, [])
        out.append(_state(source, registry_status, versions, now))
    return out


def _state(
    source: DataSource, registry_status: str, versions: list[tuple[str, datetime]], now: datetime
) -> SourceState:
    if not versions:
        return SourceState(
            source=source,
            status=source_status(source, registry_status, None, now),
            dataset_version=None,
            data_as_of=None,
            collectors=(),
        )
    label, as_of = min(versions, key=lambda v: (v[1], v[0]))
    collectors = sorted({c for c, _ in map(split_archive_label, (v[0] for v in versions)) if c})
    return SourceState(
        source=source,
        status=source_status(source, registry_status, as_of, now),
        dataset_version=split_archive_label(label)[1],
        data_as_of=as_of,
        collectors=tuple(collectors),
    )


async def published_labels(conn: AsyncConn, sources: Iterable[SourceId]) -> dict[SourceId, str]:
    """Метки версий в работе (последних опубликованных) у справочников — ``provenance``.

    Для ответов, где версия источника не задана выпуском RIB-вида: реестр AS (iptoasn), гео
    по IP (DB-IP). Набор без опубликованной версии в результат не попадает.
    """
    wanted = {s.value: s for s in sources}
    if not wanted:
        return {}
    rows = await fetch_all(
        conn,
        "SELECT DISTINCT ON (ds.code) ds.code, dv.version_label "
        "FROM sources.dataset_version dv JOIN sources.data_source ds USING (source_id) "
        "WHERE dv.status = 'published' AND ds.code = ANY(%s) "
        "ORDER BY ds.code, dv.data_as_of DESC, dv.dataset_version_id DESC",
        (list(wanted),),
    )
    return {wanted[code]: str(label) for code, label in rows}


async def data_version(
    conn: AsyncConn, sources: Iterable[SourceId] = (), *, release: bool = True
) -> str:
    """Отпечаток данных ответа для ETag: последний выпуск и версии справочников в работе.

    Выпуск меняется с каждой сборкой RIB-вида и топологии; справочники (iptoasn, DB-IP,
    GeoNames) подменяются на месте без нового выпуска, поэтому их версии входят отдельно.
    Запрос дешёвый: им проверяется ``If-None-Match`` до расчёта ответа. ``release=False`` —
    ответ от выпуска не зависит (каталог кабелей): пересборка RIB-вида ETag не меняет.
    """
    labels = await published_labels(conn, sources)
    parts: list[str] = []
    if release:
        row = await fetch_one(conn, "SELECT max(release_id) FROM sources.data_release")
        parts.append(f"r{row[0] if row else None}")
    parts += [f"{s.value}={labels.get(s)}" for s in sorted(set(sources))]
    return "|".join(parts)
