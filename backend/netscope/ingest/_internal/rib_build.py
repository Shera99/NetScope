"""Оркестрация сборки RIB-вида: набор путей → MRT-дампы → ``routing.build_rib_version``.

``ingest`` только читает MRT (bgpkit-parser с фильтром по сессиям на стороне Rust)
и передаёт строки модулю ``routing``, который владеет таблицами RIB-вида.
"""

from collections.abc import Iterable, Sequence
from datetime import datetime
from pathlib import Path

import httpx
import psycopg
from pybgpkit_parser import Filter, Parser

from netscope.catalog.public import route_server_asns
from netscope.ingest._internal.download import RibFile, fetch_latest_rib, latest_cached_rib
from netscope.ingest._internal.models import SessionSelection
from netscope.routing.public import (
    PathSession,
    RawPeerPath,
    RawRibRow,
    RibBuildReport,
    RibInput,
    TopologyAccumulator,
    TopologyReport,
    build_rib_version,
    publish_topology,
)
from netscope.sources.public import get_collector

_FIELDS = ["peer_ip", "prefix", "as_path", "timestamp"]
_BATCH = 50_000


def rib_rows(path: Path, peer_ips: Sequence[str]) -> Iterable[Sequence[RawRibRow]]:
    """Строки RIB-дампа только выбранных сессий: (peer_ip, prefix, as_path, originated_at)."""
    parser = Parser.from_filters(str(path), [Filter.peer_ips(list(peer_ips))])
    batches: Iterable[Sequence[RawRibRow]] = parser.iter_tuple_batches(_FIELDS, batch_size=_BATCH)
    return batches


def build_from_selection(
    conninfo: str,
    selection: SessionSelection,
    cache_dir: Path,
    client: httpx.Client,
    now: datetime,
    refresh: bool = False,
) -> RibBuildReport:
    """Собирает версию RIB-вида по отобранным сессиям и последним дампам их коллекторов.

    По умолчанию берётся последний дамп из MRT-кеша (сеть не нужна); архив
    опрашивается, если ``refresh`` или дампа коллектора в кеше нет.
    """
    sessions = [
        PathSession(
            collector=s.collector,
            source=s.source,
            peer_ip=s.peer_ip,
            peer_asn=s.peer_asn,
            afi=s.afi,
        )
        for s in selection.sessions
    ]
    collectors = sorted({s.collector for s in sessions})
    ribs = [_latest_rib(c, cache_dir, client, now, refresh) for c in collectors]
    files = {r.collector: r.path for r in ribs}
    peer_ips = {c: sorted({s.peer_ip for s in sessions if s.collector == c}) for c in collectors}
    inputs = [
        RibInput(
            collector=r.collector,
            source=get_collector(r.collector).source,
            file_name=r.path.name,
            dump_time=r.slot,
        )
        for r in ribs
    ]

    def read_rows(inp: RibInput) -> Iterable[Sequence[RawRibRow]]:
        return rib_rows(files[inp.collector], peer_ips[inp.collector])

    return build_rib_version(conninfo, sessions, inputs, read_rows, now, _rs_asns(conninfo))


def build_topology_from_cache(
    conninfo: str,
    collectors: Sequence[str],
    cache_dir: Path,
    client: httpx.Client,
    now: datetime,
    refresh: bool = False,
) -> TopologyReport:
    """Топологический набор по всем сессиям последних дампов коллекторов (08 §5.5).

    Дампы — из MRT-кеша (``refresh`` или пустой кеш — из архива). Сутки набора — дата ``now``.
    """
    acc = TopologyAccumulator(_rs_asns(conninfo))
    ribs = [_latest_rib(c, cache_dir, client, now, refresh) for c in collectors]
    for rib in ribs:
        acc.add_rows(rib.collector, topology_rows(rib.path))
    inputs = [
        RibInput(
            collector=r.collector,
            source=get_collector(r.collector).source,
            file_name=r.path.name,
            dump_time=r.slot,
        )
        for r in ribs
    ]
    return publish_topology(conninfo, acc, now.date(), now, inputs)


def topology_rows(path: Path) -> Iterable[Sequence[RawPeerPath]]:
    """Строки всех сессий дампа: (peer_ip, as_path)."""
    batches: Iterable[Sequence[RawPeerPath]] = Parser(url=str(path)).iter_tuple_batches(
        ["peer_ip", "as_path"], batch_size=_BATCH
    )
    return batches


def _latest_rib(
    name: str, cache_dir: Path, client: httpx.Client, now: datetime, refresh: bool
) -> RibFile:
    """Последний дамп коллектора: из кеша, при ``refresh`` или пустом кеше — из архива."""
    collector = get_collector(name)
    cached = None if refresh else latest_cached_rib(collector, cache_dir)
    return cached or fetch_latest_rib(collector, cache_dir, client, now)


def _rs_asns(conninfo: str) -> frozenset[int]:
    """ASN route server'ов IXP из каталога (IX-F allowlist) для санитизации путей (D-12)."""
    with psycopg.connect(conninfo) as conn:
        return route_server_asns(conn)
