"""Отбор набора путей — full-feed сессий для RIB-вида (08 §5.2, ``select_path_sessions``).

Упрощение шага 0 относительно 08 §5.2: признак стабильного uptime и «тип peer'а»
по transit degree пока недоступны (нужны несколько дампов и топологический набор).
Поэтому прирост разнообразия считается так:

1. семейства IPv4 и IPv6 отбираются раздельно;
2. full-feed — таблица не меньше ``full_feed_ratio`` от наибольшей среди сессий;
3. одна сессия на peer-AS: вторая сессия той же AS почти не даёт нового вида;
4. порядок отбора чередует источники (RIS и RouteViews), внутри источника — коллекторы,
   внутри коллектора — сессии по убыванию таблицы.
"""

import math
from collections import defaultdict, deque
from collections.abc import Sequence
from datetime import datetime

from netscope.ingest._internal.models import Afi, AfiSelection, PeerStats, SessionSelection
from netscope.sources.public import SourceId


def select_path_sessions(
    stats: Sequence[PeerStats],
    n_v4: int,
    n_v6: int,
    now: datetime,
    full_feed_ratio: float = 0.9,
) -> SessionSelection:
    """Отбирает до ``n_v4`` сессий IPv4 и до ``n_v6`` сессий IPv6.

    Raises:
        ValueError: ``full_feed_ratio`` вне (0, 1] или отрицательное число сессий.
    """
    if not 0 < full_feed_ratio <= 1:
        raise ValueError("full_feed_ratio должен быть в (0, 1]")
    if n_v4 < 0 or n_v6 < 0:
        raise ValueError("Число сессий не может быть отрицательным")

    reports: list[AfiSelection] = []
    picked: list[PeerStats] = []
    targets: tuple[tuple[Afi, int], ...] = ((4, n_v4), (6, n_v6))
    for afi, n in targets:
        rows = [s for s in stats if s.afi == afi]
        if not rows:
            continue
        max_prefixes = max(s.prefixes for s in rows)
        threshold = math.ceil(max_prefixes * full_feed_ratio)
        full = [s for s in rows if s.prefixes >= threshold]
        best = _best_per_asn(full)
        chosen = _interleave(best, n)
        picked.extend(chosen)
        reports.append(
            AfiSelection(
                afi=afi,
                sessions_total=len(rows),
                max_prefixes=max_prefixes,
                full_feed_threshold=threshold,
                full_feed=len(full),
                distinct_asns=len(best),
                requested=n,
                selected=len(chosen),
            )
        )
    return SessionSelection(
        generated_at=now, full_feed_ratio=full_feed_ratio, afi=reports, sessions=picked
    )


def _rank(s: PeerStats) -> tuple[int, str, str]:
    """Порядок внутри группы: больше префиксов — раньше; дальше — детерминированно."""
    return (-s.prefixes, s.collector, s.peer_ip)


def _best_per_asn(rows: Sequence[PeerStats]) -> list[PeerStats]:
    """Оставляет по одной сессии на peer-AS — с наибольшей таблицей."""
    best: dict[int, PeerStats] = {}
    for s in sorted(rows, key=_rank):
        best.setdefault(s.peer_asn, s)
    return list(best.values())


def _interleave(rows: Sequence[PeerStats], n: int) -> list[PeerStats]:
    """Чередует источники, внутри источника — коллекторы; берёт первые ``n``."""
    by_source: dict[SourceId, dict[str, deque[PeerStats]]] = defaultdict(dict)
    for s in sorted(rows, key=_rank):
        by_source[s.source].setdefault(s.collector, deque()).append(s)

    # Для каждого источника — очередь коллекторов, которую обходим по кругу.
    source_queues: list[deque[deque[PeerStats]]] = [
        deque(by_source[src][c] for c in sorted(by_source[src]))
        for src in SourceId
        if src in by_source
    ]
    result: list[PeerStats] = []
    while len(result) < n and any(source_queues):
        for collectors in source_queues:
            if len(result) >= n or not collectors:
                continue
            queue = collectors.popleft()
            result.append(queue.popleft())
            if queue:
                collectors.append(queue)
    return result
