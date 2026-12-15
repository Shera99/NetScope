"""Статистика сессий RIB-дампа: сколько префиксов видит каждый peer коллектора."""

from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path

from pybgpkit_parser import Parser

from netscope.ingest._internal.models import Afi, PeerStats
from netscope.sources.public import SourceId

# (peer_ip, peer_asn, prefix) — проекция полей bgpkit-parser без создания объектов Elem.
PeerRow = tuple[str, int, str]

_FIELDS = ["peer_ip", "peer_asn", "prefix"]
_BATCH = 50_000


def count_prefixes(
    batches: Iterable[Sequence[PeerRow]], collector: str, source: SourceId
) -> list[PeerStats]:
    """Считает префиксы по (peer, семейство адресов).

    Результат отсортирован по семейству, затем по убыванию числа префиксов.
    """
    counts: Counter[tuple[str, int, Afi]] = Counter()
    for batch in batches:
        for peer_ip, peer_asn, prefix in batch:
            afi: Afi = 6 if ":" in prefix else 4
            counts[(peer_ip, peer_asn, afi)] += 1
    stats = [
        PeerStats(
            collector=collector,
            source=source,
            peer_ip=peer_ip,
            peer_asn=peer_asn,
            afi=afi,
            prefixes=n,
        )
        for (peer_ip, peer_asn, afi), n in counts.items()
    ]
    stats.sort(key=lambda s: (s.afi, -s.prefixes, s.peer_ip))
    return stats


def peer_stats_from_file(path: Path, collector: str, source: SourceId) -> list[PeerStats]:
    """Разбирает RIB-дамп bgpkit-parser'ом и возвращает статистику сессий."""
    parser = Parser(url=str(path))
    batches: Iterable[Sequence[PeerRow]] = parser.iter_tuple_batches(_FIELDS, batch_size=_BATCH)
    return count_prefixes(batches, collector, source)
