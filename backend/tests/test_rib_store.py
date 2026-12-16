"""Сборка, публикация и смена версий RIB-вида; поиск путей к B (D-26, 08 §5.4)."""

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta

import psycopg
import pytest

from netscope.routes.public import RouteResult, find_logical_route
from netscope.routing.public import (
    BuildInProgressError,
    DataRebuildingError,
    PathLookup,
    PathSession,
    RawRibRow,
    RibInput,
    RibValidationError,
    build_rib_version,
    lookup_paths,
    pin_rib,
    reconcile_rib_versions,
)
from netscope.sources.public import SourceId, upsert_dataset_version

pytestmark = pytest.mark.integration

T0 = datetime(2026, 12, 15, 8, 0, tzinfo=UTC)
TS = T0.timestamp() - 3600

SESSIONS = [
    PathSession("rrc00", SourceId.RIPE_RIS, "10.0.0.1", 100, 4),
    PathSession("route-views2", SourceId.ROUTEVIEWS, "10.0.0.2", 200, 4),
]
INPUTS = [
    RibInput("rrc00", SourceId.RIPE_RIS, "bview.20261215.0800.gz", T0),
    RibInput("route-views2", SourceId.ROUTEVIEWS, "rib.20261215.0800.bz2", T0),
]
ROWS: dict[str, list[RawRibRow]] = {
    "rrc00": [
        ("10.0.0.1", "8.8.8.0/24", "100 3356 15169", TS),
        ("10.0.0.1", "8.0.0.0/9", "100 3356 3356", TS),
        ("10.0.0.1", "1.1.1.0/24", "100 64512 13335", TS),  # private ASN — отброшен
        ("10.0.0.9", "8.8.8.0/24", "999 15169", TS),  # сессия не в наборе путей
    ],
    "route-views2": [
        ("10.0.0.2", "8.0.0.0/9", "200 3356", TS),
        ("10.0.0.2", "0.0.0.0/0", "200", TS),  # default route — отброшен
    ],
}


def _rows(inp: RibInput) -> Iterable[Sequence[RawRibRow]]:
    return [ROWS[inp.collector]]


def _build(conninfo: str, minutes: int = 0) -> int:
    report = build_rib_version(conninfo, SESSIONS, INPUTS, _rows, T0 + timedelta(minutes=minutes))
    return report.table_suffix


def _statuses(conninfo: str) -> dict[int, str]:
    with psycopg.connect(conninfo) as conn:
        rows = conn.execute("SELECT table_suffix, status FROM routing.rib_version").fetchall()
    return {int(s): str(st) for s, st in rows}


async def test_build_publishes_version_and_lookup_finds_paths(migrated_db: str) -> None:
    """Версия публикуется; у каждой сессии — самый специфичный путь к B."""
    report = build_rib_version(migrated_db, SESSIONS, INPUTS, _rows, T0)
    assert (report.row_count, report.discarded_rows, report.peer_count) == (3, 2, 2)
    assert report.prefix_count == 2

    result = await _lookup(migrated_db, "8.8.8.8")
    assert result.table_suffix == report.table_suffix
    assert result.covering_prefixes == ("8.8.8.0/24", "8.0.0.0/9")
    by_peer = {p.peer_asn: p for p in result.paths}
    assert by_peer[100].prefix == "8.8.8.0/24"
    assert by_peer[100].asns == (100, 3356, 15169)
    assert by_peer[200].prefix == "8.0.0.0/9"  # у этой сессии /24 нет
    assert by_peer[200].asns == (200, 3356)


async def test_adjacency_built_from_paths(migrated_db: str) -> None:
    """Соседство AS из путей версии: соседи слева и транзитность (упрощение шага 0)."""
    _build(migrated_db)
    async with await psycopg.AsyncConnection.connect(migrated_db, autocommit=True) as conn:
        rib = await pin_rib(conn)
        assert await rib.upstream_candidates(3356) == {100: 2, 200: 1}
        assert await rib.is_observed_transit(3356)
        assert not await rib.is_observed_transit(15169)


async def test_logical_route_end_to_end(migrated_db: str) -> None:
    """Сквозной путь A→B по опубликованной версии: S0 для AS-сессии."""
    _build(migrated_db)
    route = await _route(migrated_db, "AS100", "8.8.8.8")
    assert route.status == "ready"
    assert route.substitution is not None and route.substitution.method == "BGP_SELF"
    assert [v.as_chain for v in route.variants] == [(100, 3356, 15169)]


async def test_lookup_without_covering_prefix(migrated_db: str) -> None:
    """Для адреса вне RIB путей нет — в том числе через маршрут по умолчанию."""
    _build(migrated_db)
    result = await _lookup(migrated_db, "203.0.113.1")
    assert result.covering_prefixes == ()
    assert result.paths == ()


async def test_previous_version_kept_older_dropped(migrated_db: str) -> None:
    """После публикации N остаются N и N-1; более старые удаляются."""
    v1, v2, v3 = _build(migrated_db, 0), _build(migrated_db, 1), _build(migrated_db, 2)
    assert _statuses(migrated_db) == {v1: "dropped", v2: "published", v3: "published"}
    assert (await _lookup(migrated_db, "8.8.8.8")).table_suffix == v3
    with psycopg.connect(migrated_db) as conn:
        exists = conn.execute("SELECT to_regclass(%s)", (f"routing.rib_view_v{v1}",)).fetchone()
    assert exists == (None,)


async def test_failed_validation_keeps_current_version(migrated_db: str) -> None:
    """Пустая сборка отклоняется: таблицы удалены, указатель прежний."""
    good = _build(migrated_db)
    with pytest.raises(RibValidationError, match="нет ни одной строки"):
        build_rib_version(migrated_db, SESSIONS, INPUTS, lambda _: [], T0 + timedelta(minutes=5))
    statuses = _statuses(migrated_db)
    assert statuses[good] == "published"
    assert sorted(statuses.values()) == ["dropped", "published"]
    assert (await _lookup(migrated_db, "8.8.8.8")).table_suffix == good


def test_truncated_dump_rejected_but_fewer_sessions_allowed(migrated_db: str) -> None:
    """Объём сверяется по строкам на сессию в семействе, а не по общему числу строк."""
    _build(migrated_db)
    truncated = {"rrc00": [ROWS["rrc00"][0]], "route-views2": []}
    with pytest.raises(RibValidationError, match="строк на сессию"):
        build_rib_version(
            migrated_db,
            SESSIONS,
            INPUTS,
            lambda i: [truncated[i.collector]],
            T0 + timedelta(minutes=1),
        )
    # Намеренно меньше сессий, но полный дамп у оставшейся — версия принимается.
    report = build_rib_version(
        migrated_db, SESSIONS[:1], INPUTS[:1], _rows, T0 + timedelta(minutes=2)
    )
    assert report.peer_count == 1


async def test_lookup_without_published_version_is_data_rebuilding(migrated_db: str) -> None:
    """Нет указателя (например, после краха UNLOGGED-таблиц) — DATA_REBUILDING."""
    with pytest.raises(DataRebuildingError):
        await _lookup(migrated_db, "8.8.8.8")


@pytest.mark.parametrize("bad", ["8.8.8", "not-an-ip", "8.8.8.8/33"])
async def test_lookup_rejects_invalid_target(migrated_db: str, bad: str) -> None:
    """Ввод проверяется до запроса к БД."""
    with pytest.raises(ValueError):
        await _lookup(migrated_db, bad)


async def _lookup(conninfo: str, target: str) -> PathLookup:
    """Пути к B на отдельном async-соединении — как в API, но вне пула."""
    async with await psycopg.AsyncConnection.connect(conninfo, autocommit=True) as conn:
        return await lookup_paths(conn, target)


async def _route(conninfo: str, source: str, destination: str) -> RouteResult:
    async with await psycopg.AsyncConnection.connect(conninfo, autocommit=True) as conn:
        return await find_logical_route(conn, source, destination, T0)


# Ключ блокировки сборки RIB-вида (routing/_internal/build_lock.py).
_RIB_BUILD_LOCK = 0x4E53_0001


def test_second_build_refused_while_first_runs(migrated_db: str) -> None:
    """Пока блокировку сборки держит другой процесс, новая сборка сразу отказывает."""
    with psycopg.connect(migrated_db, autocommit=True) as other:
        other.execute("SELECT pg_advisory_lock(%s)", (_RIB_BUILD_LOCK,))
        with pytest.raises(BuildInProgressError, match="RIB-вид"):
            _build(migrated_db)
        with pytest.raises(BuildInProgressError):
            reconcile_rib_versions(migrated_db)
    assert _statuses(migrated_db) == {}
    version = _build(migrated_db)  # блокировка снята — сборка проходит
    assert _statuses(migrated_db) == {version: "published"}


def test_reconcile_noop_on_consistent_state(migrated_db: str) -> None:
    """Опубликованная версия с данными и без брошенных сборок — сверка ничего не меняет."""
    v1 = _build(migrated_db)
    report = reconcile_rib_versions(migrated_db)
    assert (report.abandoned, report.lost, report.needs_rebuild) == ((), (), False)
    assert _statuses(migrated_db) == {v1: "published"}


async def test_reconcile_drops_abandoned_build(migrated_db: str) -> None:
    """Сборка, убитая посреди работы (status building), удаляется вместе с таблицами."""
    v1 = _build(migrated_db)
    with psycopg.connect(migrated_db, autocommit=True) as conn, conn.transaction():
        dv = upsert_dataset_version(
            conn, SourceId.NETSCOPE_RIB.value, "killed", T0 + timedelta(hours=1), "building"
        )
        conn.execute(
            "INSERT INTO routing.rib_version (dataset_version_id, table_suffix, status) "
            "VALUES (%s, 999, 'building')",
            (dv,),
        )
        conn.execute("CREATE UNLOGGED TABLE routing.rib_view_v999 (x int)")
    report = reconcile_rib_versions(migrated_db)
    assert (report.abandoned, report.lost) == ((999,), ())
    assert _statuses(migrated_db) == {v1: "published", 999: "dropped"}
    with psycopg.connect(migrated_db) as conn:
        assert conn.execute("SELECT to_regclass('routing.rib_view_v999')").fetchone() == (None,)
        status = conn.execute(
            "SELECT status FROM sources.dataset_version WHERE dataset_version_id = %s", (dv,)
        ).fetchone()
    assert status == ("failed",)
    assert (await _lookup(migrated_db, "8.8.8.8")).table_suffix == v1


async def test_reconcile_marks_lost_after_unlogged_truncate(migrated_db: str) -> None:
    """Аварийный рестарт PG обнуляет UNLOGGED: версия — lost, API — DATA_REBUILDING."""
    v1, v2 = _build(migrated_db, 0), _build(migrated_db, 1)
    with psycopg.connect(migrated_db, autocommit=True) as conn:
        # Так выглядит БД после crash recovery: UNLOGGED-таблицы и указатель пусты.
        for suffix in (v1, v2):
            conn.execute(f"TRUNCATE routing.rib_view_v{suffix}")
        conn.execute("TRUNCATE routing.current_rib_version")
    report = reconcile_rib_versions(migrated_db)
    assert report.lost == (v1, v2)
    assert report.needs_rebuild
    assert _statuses(migrated_db) == {v1: "lost", v2: "lost"}
    with pytest.raises(DataRebuildingError):
        await _lookup(migrated_db, "8.8.8.8")
    v3 = _build(migrated_db, 2)
    assert (await _lookup(migrated_db, "8.8.8.8")).table_suffix == v3
