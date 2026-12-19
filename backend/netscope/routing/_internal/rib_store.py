"""Сборка и публикация версии RIB-вида (D-26; 08 §5.4; 06 §8.3–8.4).

Порядок:

1. реестр источников и сессии набора путей → ``vantage_peer``; запись ``rib_version``
   со статусом ``building``; UNLOGGED-таблицы версии N;
2. строки MRT потоком через ``COPY``: санитизация (08 §5.3) кешируется по сырой
   строке пути — у одного peer'а один путь повторяется на многих префиксах;
   маршруты по умолчанию (``0.0.0.0/0``, ``::/0``) отбрасываются;
3. индексы после ``COPY``, ``ANALYZE`` (шаг публикации D-26);
4. валидация: строки есть, peer'ы на месте, объём не провалился относительно
   предыдущей версии, ASN положительны (защита ``int[]``, S5-08);
5. в одной транзакции: указатель ``current_rib_version``, статус ``published``,
   выпуск ``data_release``, ``NOTIFY rib_version``;
6. версии старше предыдущей удаляются (статус ``dropped``).

Упрощения шага 0: строки ``COPY`` не сортируются по (prefix, peer_id); checksum
версии не считается; процедура сверки ``lost``/``dropped`` (06 §8.3) — позже.
"""

import time
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from itertools import pairwise
from typing import Any

import psycopg
from psycopg import Connection, sql
from psycopg.types.json import Jsonb

from netscope.common.db import required_row
from netscope.routing._internal.build_lock import RIB_BUILD_LOCK, acquire_build_lock
from netscope.routing._internal.prefix_origin import OriginReport, refresh_prefix_origin
from netscope.routing._internal.sanitize import PathFlag, sanitize_path
from netscope.sources.public import (
    SourceId,
    archive_version_label,
    insert_data_release,
    latest_graph_version,
    link_inputs,
    set_dataset_status,
    sync_registry,
    upsert_dataset_version,
)

# (peer_ip, prefix, as_path, originated_at в секундах UNIX) — проекция строки MRT.
RawRibRow = tuple[str, str, str | None, float]

# Версия меньше этой доли предыдущей отклоняется: вероятно, дамп обрезан [E]; пороги — SP-03.
MIN_ROW_RATIO = 0.7
# Версия, в которой осталось меньше этой доли сессий набора путей, отклоняется [E].
MIN_PEER_RATIO = 0.5

_MISSING = object()

# Маршрут по умолчанию — не путь к B: иначе сессия без префикса B «нашла» бы путь
# через default. На rrc00 и route-views6 2026-12-15 default анонсировали 7 сессий.
_DEFAULT_ROUTES = frozenset({"0.0.0.0/0", "::/0"})


class RibValidationError(RuntimeError):
    """Версия RIB-вида не прошла валидацию и не опубликована."""


@dataclass(frozen=True, slots=True)
class PathSession:
    """Сессия набора путей: peer коллектора в разрезе семейства адресов."""

    collector: str
    source: SourceId
    peer_ip: str
    peer_asn: int
    afi: int


@dataclass(frozen=True, slots=True)
class RibInput:
    """Входной MRT-дамп сборки."""

    collector: str
    source: SourceId
    file_name: str
    dump_time: datetime


@dataclass(frozen=True, slots=True)
class RibBuildReport:
    """Итог сборки версии RIB-вида."""

    dataset_version_id: int
    table_suffix: int
    release_id: int
    row_count: int
    discarded_rows: int
    path_count: int
    prefix_count: int
    peer_count: int
    seconds_load: float
    seconds_index: float
    seconds_total: float
    bytes_total: int
    edge_count: int
    origins: OriginReport | None = None


@dataclass(slots=True)
class _LoadStats:
    rows: int = 0
    discarded: int = 0
    paths: int = 0
    edges: int = 0
    rows_by_afi: Counter[int] = field(default_factory=Counter)
    sessions_by_afi: Counter[int] = field(default_factory=Counter)

    def afi_stats(self) -> dict[str, dict[str, int]]:
        """Строки и сессии по семействам: {"4": {"rows": N, "sessions": M}, ...}."""
        return {
            str(afi): {"rows": self.rows_by_afi[afi], "sessions": self.sessions_by_afi[afi]}
            for afi in sorted(self.sessions_by_afi)
        }


def build_rib_version(
    conninfo: str,
    sessions: Sequence[PathSession],
    inputs: Sequence[RibInput],
    read_rows: Callable[[RibInput], Iterable[Sequence[RawRibRow]]],
    now: datetime,
    rs_asns: frozenset[int] = frozenset(),
) -> RibBuildReport:
    """Собирает, проверяет и публикует новую версию RIB-вида.

    ``rs_asns`` — ASN route server'ов IXP (IX-F allowlist): удаляются из путей (08 §5.3).

    Raises:
        BuildInProgressError: другая сборка RIB-вида ещё идёт (ничего не изменено).
        RibValidationError: версия не прошла валидацию (таблицы удалены, указатель прежний).
    """
    started = time.monotonic()
    # autocommit: каждый явный блок conn.transaction() — настоящая транзакция, а не
    # точка сохранения внутри неявной; ANALYZE и служебные запросы идут вне транзакций.
    with psycopg.connect(conninfo, autocommit=True) as conn:
        acquire_build_lock(conn, RIB_BUILD_LOCK, "RIB-вид")
        with conn.transaction():
            sync_registry(conn)
            peer_ids = _upsert_sessions(conn, sessions, now)
            dv_id = upsert_dataset_version(
                conn, SourceId.NETSCOPE_RIB.value, f"{now:%Y%m%dT%H%M%SZ}", now, "building"
            )
            input_ids = [
                upsert_dataset_version(
                    conn,
                    i.source.value,
                    archive_version_label(i.collector, i.file_name),
                    i.dump_time,
                    "published",
                )
                for i in inputs
            ]
            link_inputs(conn, dv_id, input_ids)
            suffix = _scalar(conn, "SELECT nextval('routing.rib_table_suffix_seq')")
            conn.execute(
                "INSERT INTO routing.rib_version (dataset_version_id, table_suffix, status) "
                "VALUES (%s, %s, 'building')",
                (dv_id, suffix),
            )
            _create_tables(conn, suffix)
        try:
            t_load = time.monotonic()
            stats = _load(conn, suffix, peer_ids, inputs, read_rows, rs_asns)
            seconds_load = time.monotonic() - t_load
            t_index = time.monotonic()
            _index_and_analyze(conn, suffix)
            seconds_index = time.monotonic() - t_index
            counts = _validate(conn, suffix, stats, expected_peers=len(peer_ids))
            # Интервалы origin (06 §8.2): дифф по новой версии на момент последнего дампа. До
            # публикации: выпуск входит в ETag карточек, и карточка, собранная во время диффа
            # (≈ 3 мин) уже с новым выпуском, закрепила бы в кешах прежние origin.
            origins = refresh_prefix_origin(conn, suffix, dv_id, max(i.dump_time for i in inputs))
            release_id = _publish(
                conn, dv_id, suffix, stats, counts, inputs, time.monotonic() - started
            )
        except BaseException:
            _abandon(conn, dv_id, suffix)
            raise
        _drop_old_versions(conn, current_suffix=suffix)
        bytes_total = _version_bytes(conn, suffix)
    return RibBuildReport(
        dataset_version_id=dv_id,
        table_suffix=suffix,
        release_id=release_id,
        row_count=stats.rows,
        discarded_rows=stats.discarded,
        path_count=stats.paths,
        prefix_count=counts["prefixes"],
        peer_count=counts["peers"],
        seconds_load=seconds_load,
        seconds_index=seconds_index,
        seconds_total=time.monotonic() - started,
        bytes_total=bytes_total,
        edge_count=stats.edges,
        origins=origins,
    )


@dataclass(frozen=True, slots=True)
class RibReconcileReport:
    """Итог сверки реестра версий RIB-вида с данными (10 §6.1)."""

    abandoned: tuple[int, ...]  # table_suffix брошенных сборок (status building) — удалены
    lost: tuple[int, ...]  # table_suffix опубликованных версий без данных — status lost

    @property
    def needs_rebuild(self) -> bool:
        """Опубликованных данных не осталось: нужна новая сборка."""
        return bool(self.lost)


def reconcile_rib_versions(conninfo: str) -> RibReconcileReport:
    """Сверяет реестр ``routing.rib_version`` с таблицами (при старте воркера и раз в 10 мин).

    - ``building`` без живой сборки — процесс убит посреди сборки (перезапуск воркера,
      OOM): таблицы удаляются, версия — ``dropped``, набор — ``failed``. Живую сборку
      исключает блокировка сборки: пока она взята здесь, никто не строит.
    - ``published`` без данных — после аварийного рестарта PostgreSQL обнуляет UNLOGGED
      таблицы, и указатель ``current_rib_version`` тоже: версия — ``lost``, её таблицы
      удаляются, указатель снимается (API отвечает 503 ``DATA_REBUILDING``, а не пустым
      маршрутом). Пересборку ставит вызывающий (``needs_rebuild``).

    Raises:
        BuildInProgressError: идёт сборка — сверять нечего, повторить позже.
    """
    with psycopg.connect(conninfo, autocommit=True) as conn:
        acquire_build_lock(conn, RIB_BUILD_LOCK, "сверка RIB-вида")
        building = conn.execute(
            "SELECT dataset_version_id, table_suffix FROM routing.rib_version "
            "WHERE status = 'building' ORDER BY table_suffix"
        ).fetchall()
        for dv_id, suffix in building:
            _abandon(conn, int(dv_id), int(suffix))
        published = conn.execute(
            "SELECT dataset_version_id, table_suffix FROM routing.rib_version "
            "WHERE status = 'published' ORDER BY table_suffix"
        ).fetchall()
        lost = [(int(dv), int(sfx)) for dv, sfx in published if _is_empty(conn, int(sfx))]
        for dv_id, suffix in lost:
            _mark_lost(conn, dv_id, suffix)
    return RibReconcileReport(
        abandoned=tuple(int(s) for _, s in building), lost=tuple(s for _, s in lost)
    )


def _is_empty(conn: Connection[Any], suffix: int) -> bool:
    """Таблицы версии нет или в ней ни одной строки (UNLOGGED после аварийного рестарта)."""
    rib_view = table_names(suffix)[0]
    exists = conn.execute(
        "SELECT to_regclass(%s) IS NOT NULL", (f"routing.rib_view_v{suffix}",)
    ).fetchone()
    if exists is None or not exists[0]:
        return True
    row = conn.execute(sql.SQL("SELECT NOT EXISTS (SELECT 1 FROM {})").format(rib_view)).fetchone()
    return bool(row and row[0])


def _mark_lost(conn: Connection[Any], dv_id: int, suffix: int) -> None:
    """Версия без данных: таблицы удаляются, указатель на неё снимается, статус — lost."""
    with conn.transaction():
        conn.execute("DELETE FROM routing.current_rib_version WHERE table_suffix = %s", (suffix,))
        for table in _all_tables(suffix):
            conn.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(table))
        conn.execute(
            "UPDATE routing.rib_version SET status = 'lost' WHERE dataset_version_id = %s",
            (dv_id,),
        )


def table_names(suffix: int) -> tuple[sql.Identifier, sql.Identifier, sql.Identifier]:
    """Имена таблиц версии N: rib_view, as_path, rib_prefix (схема routing)."""
    return (
        sql.Identifier("routing", f"rib_view_v{suffix}"),
        sql.Identifier("routing", f"as_path_v{suffix}"),
        sql.Identifier("routing", f"rib_prefix_v{suffix}"),
    )


def edge_table(suffix: int) -> sql.Identifier:
    """Таблица соседства AS версии N: (asn_left, asn_right, n_paths).

    Упрощение шага 0: в 08 §5.5 соседство строится из топологического набора (все
    peer'ы, раз в сутки) в logged ``as_adjacency``. Пока его нет, рёбра берутся из
    путей набора путей этой версии: ``asn_left`` ближе к peer'у, ``n_paths`` —
    число различных путей с этим ребром. Пути с подозрением на poisoning не идут.
    """
    return sql.Identifier("routing", f"as_edge_v{suffix}")


def _all_tables(suffix: int) -> tuple[sql.Identifier, ...]:
    """Все таблицы версии N — для удаления."""
    return (*table_names(suffix), edge_table(suffix))


def _scalar(conn: Connection[Any], query: str) -> int:
    row = conn.execute(query).fetchone()
    return int(required_row(row, query)[0])


def _upsert_sessions(
    conn: Connection[Any], sessions: Sequence[PathSession], now: datetime
) -> dict[tuple[str, str, int], int]:
    """Пишет сессии набора путей в ``vantage_peer``; остальные сессии набора — неактивны."""
    conn.execute("UPDATE routing.vantage_peer SET active = false WHERE feed_set = 'path'")
    ids: dict[tuple[str, str, int], int] = {}
    for s in sessions:
        row = conn.execute(
            """
            INSERT INTO routing.vantage_peer (collector, peer_asn, peer_ip, afi,
              full_feed, feed_set, active, first_seen, last_seen)
            VALUES (%s, %s, %s, %s, true, 'path', true, %s, %s)
            ON CONFLICT (collector, peer_ip, afi) DO UPDATE SET
              peer_asn = EXCLUDED.peer_asn, full_feed = true, feed_set = 'path',
              active = true, last_seen = EXCLUDED.last_seen
            RETURNING peer_id
            """,
            (s.collector, s.peer_asn, s.peer_ip, s.afi, now, now),
        ).fetchone()
        ids[(s.collector, s.peer_ip, s.afi)] = int(required_row(row, "vantage_peer RETURNING")[0])
    return ids


def _create_tables(conn: Connection[Any], suffix: int) -> None:
    """UNLOGGED-таблицы версии N без индексов (индексы — после COPY)."""
    rib_view, as_path, rib_prefix = table_names(suffix)
    conn.execute(
        sql.SQL(
            "CREATE UNLOGGED TABLE {} (path_id int PRIMARY KEY, asns int[] NOT NULL, as_set int[])"
        ).format(as_path)
    )
    conn.execute(
        sql.SQL(
            "CREATE UNLOGGED TABLE {} (peer_id smallint NOT NULL, prefix cidr NOT NULL, "
            "path_id int NOT NULL, originated_at timestamptz, flags smallint NOT NULL DEFAULT 0)"
        ).format(rib_view)
    )
    conn.execute(sql.SQL("CREATE UNLOGGED TABLE {} (prefix cidr NOT NULL)").format(rib_prefix))
    conn.execute(
        sql.SQL(
            "CREATE UNLOGGED TABLE {} (asn_left int NOT NULL, asn_right int NOT NULL, "
            "n_paths int NOT NULL, PRIMARY KEY (asn_left, asn_right))"
        ).format(edge_table(suffix))
    )


def _load(
    conn: Connection[Any],
    suffix: int,
    peer_ids: dict[tuple[str, str, int], int],
    inputs: Sequence[RibInput],
    read_rows: Callable[[RibInput], Iterable[Sequence[RawRibRow]]],
    rs_asns: frozenset[int] = frozenset(),
) -> _LoadStats:
    """Потоковая загрузка строк RIB-вида и путей через COPY."""
    rib_view, as_path, rib_prefix = table_names(suffix)
    stats = _LoadStats()
    stats.sessions_by_afi.update(afi for (_, _, afi) in peer_ids)
    path_cache: dict[str, Any] = {}  # сырой путь → (path_id, flags) | None (отброшен)
    path_lines: list[str] = []
    edges: Counter[tuple[int, int]] = Counter()
    ts_text = _TimestampText()
    copy_rib = sql.SQL(
        "COPY {} (peer_id, prefix, path_id, originated_at, flags) FROM STDIN"
    ).format(rib_view)
    with conn.transaction():
        with conn.cursor().copy(copy_rib) as copy:
            for inp in inputs:
                for batch in read_rows(inp):
                    buf: list[str] = []
                    for peer_ip, prefix, raw_path, originated in batch:
                        afi = 6 if ":" in prefix else 4
                        peer_id = peer_ids.get((inp.collector, peer_ip, afi))
                        if peer_id is None:  # сессия не входит в набор путей этого семейства
                            continue
                        if prefix in _DEFAULT_ROUTES:
                            stats.discarded += 1
                            continue
                        hit = path_cache.get(raw_path, _MISSING) if raw_path else None
                        if hit is _MISSING:
                            hit = _intern(raw_path or "", path_lines, edges, rs_asns)
                            path_cache[raw_path or ""] = hit
                        if hit is None:
                            stats.discarded += 1
                            continue
                        path_id, flags = hit
                        stats.rows_by_afi[afi] += 1
                        buf.append(
                            f"{peer_id}\t{prefix}\t{path_id}\t{ts_text(originated)}\t{flags}\n"
                        )
                    stats.rows += len(buf)
                    copy.write("".join(buf))
        stats.paths = len(path_lines)
        path_cache.clear()
        with conn.cursor().copy(sql.SQL("COPY {} FROM STDIN").format(as_path)) as copy:
            for start in range(0, len(path_lines), 100_000):
                copy.write("".join(path_lines[start : start + 100_000]))
        path_lines.clear()
        stats.edges = len(edges)
        with conn.cursor().copy(sql.SQL("COPY {} FROM STDIN").format(edge_table(suffix))) as copy:
            copy.write("".join(f"{a}\t{b}\t{n}\n" for (a, b), n in edges.items()))
        edges.clear()
        conn.execute(
            sql.SQL("INSERT INTO {} SELECT DISTINCT prefix FROM {}").format(rib_prefix, rib_view)
        )
    return stats


def _intern(
    raw_path: str,
    path_lines: list[str],
    edges: Counter[tuple[int, int]],
    rs_asns: frozenset[int] = frozenset(),
) -> tuple[int, int] | None:
    """Санитизирует новый сырой путь, добавляет его в as_path и его рёбра — в соседство.

    Returns:
        (path_id, flags) или None, если путь отброшен.
    """
    sp = sanitize_path(raw_path, rs_asns)
    if sp is None:
        return None
    path_id = len(path_lines)
    asns = "{" + ",".join(map(str, sp.asns)) + "}"
    as_set = "{" + ",".join(map(str, sp.as_set)) + "}" if sp.as_set else "\\N"
    path_lines.append(f"{path_id}\t{asns}\t{as_set}\n")
    if not sp.flags & PathFlag.POISONING_SUSPECT:  # 08 §5.3: такие пути в соседство не идут
        dedup = sp.dedup
        edges.update(pairwise(dedup))
    return path_id, int(sp.flags)


class _TimestampText:
    """Форматирует время UNIX в текст timestamptz для COPY, с кешем повторов."""

    _LIMIT = 2_000_000

    def __init__(self) -> None:
        self._cache: dict[int, str] = {}

    def __call__(self, ts: float) -> str:
        key = int(ts)
        if key <= 0:
            return "\\N"
        text = self._cache.get(key)
        if text is None:
            if len(self._cache) >= self._LIMIT:
                self._cache.clear()
            text = datetime.fromtimestamp(key, UTC).strftime("%Y-%m-%d %H:%M:%S+00")
            self._cache[key] = text
        return text


def _index_and_analyze(conn: Connection[Any], suffix: int) -> None:
    """Индексы версии и ANALYZE (06 §8.4)."""
    rib_view, as_path, rib_prefix = table_names(suffix)
    as_edge = edge_table(suffix)
    with conn.transaction():
        conn.execute(sql.SQL("CREATE INDEX ON {} (prefix, peer_id)").format(rib_view))
        conn.execute(sql.SQL("CREATE INDEX ON {} USING gist (prefix inet_ops)").format(rib_prefix))
        # Соседи слева от AS (upstream-кандидаты); PK (asn_left, asn_right) — «AS транзитом?».
        conn.execute(sql.SQL("CREATE INDEX ON {} (asn_right)").format(as_edge))
    for table in (rib_view, as_path, rib_prefix, as_edge):
        conn.execute(sql.SQL("ANALYZE {}").format(table))


def _validate(
    conn: Connection[Any], suffix: int, stats: _LoadStats, expected_peers: int
) -> dict[str, int]:
    """Проверки перед публикацией; при провале — RibValidationError.

    Объём сравнивается с предыдущей версией по строкам на одну сессию отдельно для
    каждого семейства: намеренная смена набора путей не считается обрезанным дампом.
    """
    rib_view, as_path, rib_prefix = table_names(suffix)
    if stats.rows == 0:
        raise RibValidationError("В версии нет ни одной строки")
    peers = _count(conn, sql.SQL("SELECT count(DISTINCT peer_id) FROM {}").format(rib_view))
    if peers < expected_peers * MIN_PEER_RATIO:
        raise RibValidationError(f"Сессий с данными {peers} из {expected_peers}")
    bad_asn = _count(
        conn,
        sql.SQL(
            "SELECT count(*) FROM {} p WHERE EXISTS ("
            "SELECT 1 FROM unnest(p.asns || coalesce(p.as_set, '{{}}'::int[])) a WHERE a <= 0)"
        ).format(as_path),
    )
    if bad_asn:
        raise RibValidationError(f"Путей с недопустимыми ASN: {bad_asn}")
    previous = conn.execute(
        "SELECT afi_stats FROM routing.rib_version WHERE status = 'published' "
        "ORDER BY table_suffix DESC LIMIT 1"
    ).fetchone()
    for afi, prev in ((previous[0] if previous else None) or {}).items():
        cur = stats.afi_stats().get(afi)
        if not cur or not prev.get("sessions") or not cur["sessions"]:
            continue
        cur_avg = cur["rows"] / cur["sessions"]
        prev_avg = prev["rows"] / prev["sessions"]
        if cur_avg < prev_avg * MIN_ROW_RATIO:
            raise RibValidationError(
                f"IPv{afi}: {cur_avg:,.0f} строк на сессию — меньше 70 % предыдущей версии "
                f"({prev_avg:,.0f}); вероятно, дамп обрезан"
            )
    prefixes = _count(conn, sql.SQL("SELECT count(*) FROM {}").format(rib_prefix))
    return {"peers": peers, "prefixes": prefixes}


def _count(conn: Connection[Any], query: sql.Composed) -> int:
    row = conn.execute(query).fetchone()
    return int(row[0]) if row else 0


def _publish(
    conn: Connection[Any],
    dv_id: int,
    suffix: int,
    stats: _LoadStats,
    counts: dict[str, int],
    inputs: Sequence[RibInput],
    seconds: float,
) -> int:
    """Переключает указатель и создаёт выпуск данных в одной транзакции (06 §5.4, §8.4)."""
    dump_times = {i.collector: i.dump_time.isoformat() for i in inputs}
    with conn.transaction():
        conn.execute(
            """
            INSERT INTO routing.current_rib_version
              (singleton, dataset_version_id, table_suffix, switched_at)
            VALUES (true, %s, %s, now())
            ON CONFLICT (singleton) DO UPDATE SET
              dataset_version_id = EXCLUDED.dataset_version_id,
              table_suffix = EXCLUDED.table_suffix, switched_at = EXCLUDED.switched_at
            """,
            (dv_id, suffix),
        )
        conn.execute(
            """
            UPDATE routing.rib_version SET status = 'published', published_at = now(),
              row_count = %s, discarded_rows = %s, path_count = %s, prefix_count = %s,
              peer_count = %s, collector_dump_times = %s, build_seconds = %s, afi_stats = %s
            WHERE dataset_version_id = %s
            """,
            (
                stats.rows,
                stats.discarded,
                stats.paths,
                counts["prefixes"],
                counts["peers"],
                Jsonb(dump_times),
                seconds,
                Jsonb(stats.afi_stats()),
                dv_id,
            ),
        )
        set_dataset_status(
            conn,
            [dv_id],
            "published",
            {"rows": stats.rows, "paths": stats.paths, "prefixes": counts["prefixes"]},
        )
        # Недостающая компонента выпуска берётся из предыдущего (06 §5.4, п. 1).
        release_id = insert_data_release(
            conn,
            rib_version=dv_id,
            graph_version=latest_graph_version(conn),
            source_versions={"rib_inputs": dump_times},
        )
        conn.execute(sql.SQL("NOTIFY rib_version, {}").format(sql.Literal(str(suffix))))
    return release_id


def _abandon(conn: Connection[Any], dv_id: int, suffix: int) -> None:
    """Неудачная сборка: таблицы удаляются, версия — dropped, набор — failed."""
    if conn.closed:
        return
    with conn.transaction():
        for table in _all_tables(suffix):
            conn.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(table))
        conn.execute(
            "UPDATE routing.rib_version SET status = 'dropped' WHERE dataset_version_id = %s",
            (dv_id,),
        )
        set_dataset_status(conn, [dv_id], "failed")


def _drop_old_versions(conn: Connection[Any], current_suffix: int) -> None:
    """Удаляет таблицы версий старше предыдущей опубликованной (текущая и N-1 остаются)."""
    with conn.transaction():
        rows = conn.execute(
            "SELECT dataset_version_id, table_suffix FROM routing.rib_version "
            "WHERE status = 'published' AND table_suffix < %s ORDER BY table_suffix DESC",
            (current_suffix,),
        ).fetchall()
        for dv_id, suffix in rows[1:]:  # rows[0] — предыдущая версия, её оставляем
            for table in _all_tables(suffix):
                conn.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(table))
            conn.execute(
                "UPDATE routing.rib_version SET status = 'dropped' WHERE dataset_version_id = %s",
                (dv_id,),
            )


def _version_bytes(conn: Connection[Any], suffix: int) -> int:
    """Полный размер таблиц версии с индексами, байты."""
    total = 0
    for kind in ("rib_view", "as_path", "rib_prefix", "as_edge"):
        name = f"{kind}_v{suffix}"
        query = sql.SQL("SELECT pg_total_relation_size({})").format(sql.Literal(f"routing.{name}"))
        total += _count(conn, query)
    return total
