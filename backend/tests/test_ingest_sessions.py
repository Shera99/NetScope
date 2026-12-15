"""Статистика сессий и отбор набора путей (08 §5.2)."""

from datetime import UTC, datetime

import pytest

from netscope.ingest._internal.peer_stats import count_prefixes
from netscope.ingest.public import PeerStats, select_path_sessions
from netscope.sources.public import SourceId

NOW = datetime(2026, 12, 15, tzinfo=UTC)


def _peer(
    collector: str, ip: str, asn: int, afi: int, prefixes: int, source: SourceId
) -> PeerStats:
    return PeerStats.model_validate(
        {
            "collector": collector,
            "source": source,
            "peer_ip": ip,
            "peer_asn": asn,
            "afi": afi,
            "prefixes": prefixes,
        }
    )


RIS, RV = SourceId.RIPE_RIS, SourceId.ROUTEVIEWS


def test_count_prefixes_splits_by_peer_and_afi() -> None:
    """Префиксы считаются по (peer, семейство); IPv6 узнаётся по двоеточию."""
    batches = [
        [("10.0.0.1", 1, "1.0.0.0/24"), ("10.0.0.1", 1, "2001:db8::/32")],
        [("10.0.0.1", 1, "1.0.1.0/24"), ("10.0.0.2", 2, "1.0.0.0/24")],
    ]
    stats = count_prefixes(batches, "rrc00", RIS)
    got = {(s.peer_ip, s.afi): s.prefixes for s in stats}
    assert got == {("10.0.0.1", 4): 2, ("10.0.0.1", 6): 1, ("10.0.0.2", 4): 1}


def test_partial_feeds_are_excluded() -> None:
    """Сессии с неполной таблицей не попадают в набор путей."""
    stats = [
        _peer("rrc00", "a", 1, 4, 1_000_000, RIS),
        _peer("rrc00", "b", 2, 4, 950_000, RIS),
        _peer("rrc00", "c", 3, 4, 50_000, RIS),
    ]
    sel = select_path_sessions(stats, n_v4=10, n_v6=0, now=NOW)
    assert [s.peer_ip for s in sel.sessions] == ["a", "b"]
    report = sel.afi[0]
    assert (report.full_feed_threshold, report.full_feed, report.selected) == (900_000, 2, 2)


def test_one_session_per_peer_asn() -> None:
    """Из нескольких сессий одной AS остаётся одна — с наибольшей таблицей."""
    stats = [
        _peer("rrc00", "a1", 100, 4, 990_000, RIS),
        _peer("route-views2", "a2", 100, 4, 1_000_000, RV),
        _peer("rrc00", "b", 200, 4, 995_000, RIS),
    ]
    sel = select_path_sessions(stats, n_v4=10, n_v6=0, now=NOW)
    assert sorted(s.peer_ip for s in sel.sessions) == ["a2", "b"]


def test_sources_and_collectors_alternate() -> None:
    """Отбор чередует RIS и RouteViews, внутри источника — коллекторы."""
    stats = [
        _peer("rrc00", "r0a", 1, 4, 1_000_000, RIS),
        _peer("rrc00", "r0b", 2, 4, 999_000, RIS),
        _peer("rrc01", "r1a", 3, 4, 998_000, RIS),
        _peer("route-views2", "v2a", 4, 4, 997_000, RV),
        _peer("route-views2", "v2b", 5, 4, 996_000, RV),
    ]
    sel = select_path_sessions(stats, n_v4=4, n_v6=0, now=NOW)
    assert [s.peer_ip for s in sel.sessions] == ["r0a", "v2a", "r1a", "v2b"]


def test_afis_are_selected_separately() -> None:
    """IPv4 и IPv6 отбираются раздельно, каждое со своим порогом."""
    stats = [
        _peer("rrc00", "a", 1, 4, 1_000_000, RIS),
        _peer("rrc00", "a6", 1, 6, 250_000, RIS),
        _peer("rrc00", "b6", 2, 6, 240_000, RIS),
    ]
    sel = select_path_sessions(stats, n_v4=1, n_v6=5, now=NOW)
    assert [(s.peer_ip, s.afi) for s in sel.sessions] == [("a", 4), ("a6", 6), ("b6", 6)]
    assert [r.afi for r in sel.afi] == [4, 6]


@pytest.mark.parametrize("ratio", [0.0, -0.1, 1.5])
def test_invalid_ratio_rejected(ratio: float) -> None:
    """Порог full-feed — доля в (0, 1]."""
    with pytest.raises(ValueError, match="full_feed_ratio"):
        select_path_sessions([], n_v4=1, n_v6=1, full_feed_ratio=ratio, now=NOW)
