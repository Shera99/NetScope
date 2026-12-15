"""Оркестрация сборки RIB-вида: набор путей → MRT-дампы → ``routing.build_rib_version``.

``ingest`` только читает MRT (bgpkit-parser с фильтром по сессиям на стороне Rust)
и передаёт строки модулю ``routing``, который владеет таблицами RIB-вида.
"""

from collections.abc import Iterable, Sequence
from datetime import datetime
from pathlib import Path

import httpx
from pybgpkit_parser import Filter, Parser

from netscope.ingest._internal.download import RibFile, fetch_latest_rib, latest_cached_rib
from netscope.ingest._internal.models import SessionSelection
from netscope.routing.public import (
    PathSession,
    RawRibRow,
    RibBuildReport,
    RibInput,
    build_rib_version,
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

    def latest(name: str) -> RibFile:
        collector = get_collector(name)
        cached = None if refresh else latest_cached_rib(collector, cache_dir)
        return cached or fetch_latest_rib(collector, cache_dir, client, now)

    ribs = [latest(c) for c in collectors]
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

    return build_rib_version(conninfo, sessions, inputs, read_rows, now)
