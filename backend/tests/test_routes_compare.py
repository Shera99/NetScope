"""Сравнение маршрутов на уровне AS (08 §11): выравнивание, сходство, общее, окно, RTT_lb."""

from datetime import UTC, datetime, timedelta

import pytest

from netscope.routes._internal.compare import align, compare_pair, normalize_as, rtt_lower_bound_ms
from netscope.routes.public import CompareInput, GeoPoint, compare_routes

T = datetime(2026, 12, 15, 16, 0, tzinfo=UTC)


def _route(route_id: str, *chain: int, at: datetime = T) -> CompareInput:
    return CompareInput(route_id, "logical_observed", tuple(chain), at)


def test_alignment_matches_contract_example() -> None:
    """Пример 07 §9.6: общие 64500 и 64505, различие в середине — gap_a, затем gap_b."""
    ops, length = align([64500, 64501, 64505], [64500, 64510, 64505])
    assert ops == (("match", 64500), ("gap_a", 64501), ("gap_b", 64510), ("match", 64505))
    assert length == 2


def test_pair_similarity_and_divergence() -> None:
    """Пути с общим началом и концом: точка расхождения и точка схождения."""
    pair = compare_pair("r1", [100, 3356, 1299, 15169], "r2", [100, 3356, 6939, 15169])
    assert (pair.lcs_length, pair.lcs) == (3, 0.75)
    assert pair.jaccard == pytest.approx(3 / 5)
    assert (pair.divergence_point, pair.convergence_point) == (3356, 15169)


def test_common_tail_converges_without_divergence() -> None:
    """Общий хвост S4 против полного пути: начала нет, схождение — в первой AS хвоста."""
    pair = compare_pair("tail", [3356, 15169], "full", [100, 3356, 15169])
    assert (pair.divergence_point, pair.convergence_point) == (None, 3356)
    assert pair.ops == (("gap_b", 100), ("match", 3356), ("match", 15169))


def test_identical_paths_have_no_divergence() -> None:
    """Одинаковые пути: сходство 1, точек расхождения и схождения нет."""
    pair = compare_pair("a", [1, 2, 3], "b", [1, 2, 3])
    assert (pair.lcs, pair.jaccard) == (1.0, 1.0)
    assert (pair.divergence_point, pair.convergence_point) == (None, None)


def test_disjoint_paths() -> None:
    """Совсем разные пути: LCS 0, Jaccard 0, все элементы — пропуски."""
    pair = compare_pair("a", [1, 2], "b", [3])
    assert (pair.lcs_length, pair.lcs, pair.jaccard) == (0, 0.0, 0.0)
    assert [op for op, _ in pair.ops] == ["gap_a", "gap_a", "gap_b"]


def test_prepending_is_collapsed() -> None:
    """Проекция as_chain_dedup снимает повторы подряд (prepending)."""
    assert normalize_as([100, 100, 100, 3356, 15169, 15169]) == (100, 3356, 15169)


def test_shared_all_and_partial_for_three_routes() -> None:
    """Общие для всех — в порядке первого маршрута; общие для части — с маршрутами."""
    result = compare_routes(
        [
            _route("r1", 100, 3356, 1299, 15169),
            _route("r2", 200, 3356, 6939, 15169),
            _route("r3", 300, 6939, 15169),
        ]
    )
    assert result.shared_all == (15169,)
    assert dict(result.shared_partial) == {3356: ("r1", "r2"), 6939: ("r2", "r3")}
    assert [(p.a, p.b) for p in result.pairs] == [("r1", "r2"), ("r1", "r3"), ("r2", "r3")]
    assert [m.as_count for m in result.metrics] == [4, 4, 3]


def test_time_window_mismatch_after_six_hours() -> None:
    """Маршруты одного kind с разницей observed_at больше 6 ч — предупреждение, не ошибка."""
    close = compare_routes([_route("a", 1, at=T), _route("b", 1, 2, at=T + timedelta(hours=6))])
    assert close.warnings == ()
    far = compare_routes([_route("a", 1, at=T), _route("b", 1, 2, at=T + timedelta(hours=8.1))])
    assert [(w.code, w.span_hours) for w in far.warnings] == [("TIME_WINDOW_MISMATCH", 8.1)]
    assert (far.window_from, far.window_to) == (T, T + timedelta(hours=8.1))


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ((55.7558, 37.6173), (50.1109, 8.6821), 20.2),  # Москва — Франкфурт, 08 §11.2
        ((52.3676, 4.9041), (40.7128, -74.0060), 58.6),  # Амстердам — Нью-Йорк
    ],
)
def test_rtt_lower_bound_reference_examples(
    a: tuple[float, float], b: tuple[float, float], expected: float
) -> None:
    """RTT_lb = 2·d/200 км/мс по большой окружности — контрольные примеры 08 §11.2."""
    p1 = GeoPoint(lat=a[0], lon=a[1], city=None, country_code=None)
    p2 = GeoPoint(lat=b[0], lon=b[1], city=None, country_code=None)
    assert rtt_lower_bound_ms(p1, p2) == pytest.approx(expected, abs=0.2)


def test_rtt_lb_needs_both_endpoints_positioned() -> None:
    """Без позиции конца (ASN, адрес без города) RTT_lb нет: ENDPOINT_NOT_POSITIONED."""
    here = GeoPoint(lat=50.1, lon=8.7, city="Frankfurt", country_code="DE")
    positioned = CompareInput("p", "logical_observed", (1, 2), T, here, here)
    unpositioned = CompareInput("u", "logical_observed", (1, 2), T, here, None)
    metrics = {m.route_id: m for m in compare_routes([positioned, unpositioned]).metrics}
    assert (metrics["p"].rtt_lb_ms, metrics["p"].rtt_lb_reason) == (0.0, None)
    assert (metrics["u"].rtt_lb_ms, metrics["u"].rtt_lb_reason) == (None, "ENDPOINT_NOT_POSITIONED")


@pytest.mark.parametrize("count", [1, 9])
def test_route_count_limits(count: int) -> None:
    """Сравниваются от 2 до 8 маршрутов (07 §11.9)."""
    with pytest.raises(ValueError, match="от 2 до 8"):
        compare_routes([_route(f"r{i}", i) for i in range(count)])


def test_duplicate_routes_rejected() -> None:
    """Один и тот же маршрут дважды не сравнивается."""
    with pytest.raises(ValueError, match="дважды"):
        compare_routes([_route("r1", 1), _route("r1", 1)])
