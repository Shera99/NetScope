"""Сравнение маршрутов на уровне AS (08 §11, 07 §9.6): нормализация, выравнивание, общее.

Фаза 1a: только ``logical_observed``, общая гранулярность — AS. Последовательность маршрута —
проекция ``as_chain_dedup``: AS-цепочка без повторов подряд (prepending снят), без AS_SET.
Узел A при S2–S4 и сегмент-присоединение в неё не входят: их нет в ``as_chain`` (08 §7.2).
Route server'ы (нужен IX-F) и свёртка siblings по группе организаций (нужен SP-01, FR-14)
в 1a не применяются.

Выравнивание — LCS динамическим программированием: при 3–15 AS на путь и не больше
28 пар это микросекунды, а результат совпадает с LCS Myers по длине. При равных вариантах
порядок операций детерминирован: сначала совпадение, затем элемент только из первого
маршрута, затем только из второго.

Всё здесь — чистые функции без ввода-вывода: данные приходят готовыми из ``logical_route``.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import combinations
from typing import Literal

from netscope.routes._internal.models import GeoPoint

# Порог предупреждения TIME_WINDOW_MISMATCH для маршрутов одного kind (07 §9.6, S5-12) [E].
SAME_KIND_WINDOW = timedelta(hours=6)
# Скорость света в волокне ≈ 2/3 c: 200 км/мс, то есть 1 мс RTT на каждые 100 км (08 §11.2) [S].
FIBER_KM_PER_MS = 200.0
EARTH_RADIUS_KM = 6371.0
MIN_ROUTES = 2
MAX_ROUTES = 8

AlignOp = Literal["match", "gap_a", "gap_b"]


@dataclass(frozen=True, slots=True)
class CompareInput:
    """Маршрут для сравнения: идентификатор, AS-цепочка и то, что нужно метрикам."""

    route_id: str
    kind: str
    as_chain: tuple[int, ...]
    observed_at: datetime | None
    source_position: GeoPoint | None = None
    destination_position: GeoPoint | None = None


@dataclass(frozen=True, slots=True)
class RouteMetrics:
    """Метрики одного маршрута на уровне AS (08 §11.2)."""

    route_id: str
    as_count: int
    rtt_lb_ms: float | None  # нижняя граница RTT по расстоянию между концами
    rtt_lb_reason: str | None  # ENDPOINT_NOT_POSITIONED, если у конца нет позиции


@dataclass(frozen=True, slots=True)
class PairComparison:
    """Сравнение двух маршрутов: сходство и LCS-выравнивание (08 §11.4, ``align_pair``)."""

    a: str
    b: str
    ops: tuple[tuple[AlignOp, int], ...]
    lcs_length: int
    lcs: float  # длина LCS / длина большей последовательности
    jaccard: float
    divergence_point: int | None  # последняя AS общего начала, если пути потом расходятся
    convergence_point: int | None  # первая AS общего конца, если до него пути различались


@dataclass(frozen=True, slots=True)
class CompareWarning:
    """Предупреждение сравнения: ответ остаётся 200."""

    code: str
    span_hours: float | None = None


@dataclass(frozen=True, slots=True)
class CompareResult:
    """Итог сравнения 2–8 маршрутов на уровне AS."""

    routes: tuple[CompareInput, ...]
    sequences: tuple[tuple[int, ...], ...]  # нормализованная последовательность каждого маршрута
    metrics: tuple[RouteMetrics, ...]
    shared_all: tuple[int, ...]  # AS во всех маршрутах, в порядке первого маршрута
    shared_partial: tuple[tuple[int, tuple[str, ...]], ...]  # AS в части маршрутов (≥ 2)
    pairs: tuple[PairComparison, ...]  # все пары (i < j) в порядке маршрутов
    window_from: datetime | None
    window_to: datetime | None
    warnings: tuple[CompareWarning, ...]


def normalize_as(chain: Sequence[int]) -> tuple[int, ...]:
    """Проекция ``as_chain_dedup``: без повторов подряд (prepending, 08 §11.3)."""
    out: list[int] = []
    for asn in chain:
        if not out or out[-1] != asn:
            out.append(asn)
    return tuple(out)


def align(a: Sequence[int], b: Sequence[int]) -> tuple[tuple[tuple[AlignOp, int], ...], int]:
    """LCS-выравнивание двух последовательностей: операции и длина LCS.

    ``gap_a`` — элемент только первого маршрута, ``gap_b`` — только второго (07 §9.6).
    """
    n, m = len(a), len(b)
    # suffix[i][j] — длина LCS для a[i:] и b[j:]
    suffix = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            if a[i] == b[j]:
                suffix[i][j] = suffix[i + 1][j + 1] + 1
            else:
                suffix[i][j] = max(suffix[i + 1][j], suffix[i][j + 1])
    ops: list[tuple[AlignOp, int]] = []
    i = j = 0
    while i < n and j < m:
        if a[i] == b[j]:
            ops.append(("match", a[i]))
            i, j = i + 1, j + 1
        elif suffix[i + 1][j] >= suffix[i][j + 1]:
            ops.append(("gap_a", a[i]))
            i += 1
        else:
            ops.append(("gap_b", b[j]))
            j += 1
    ops.extend(("gap_a", x) for x in a[i:])
    ops.extend(("gap_b", x) for x in b[j:])
    return tuple(ops), suffix[0][0] if n and m else 0


def compare_pair(a_id: str, a: Sequence[int], b_id: str, b: Sequence[int]) -> PairComparison:
    """Сходство и выравнивание пары нормализованных последовательностей (08 §11.4)."""
    ops, lcs_length = align(a, b)
    union = set(a) | set(b)
    prefix = _common_prefix(a, b)
    suffix = _common_prefix(a[::-1], b[::-1])
    identical = tuple(a) == tuple(b)
    return PairComparison(
        a=a_id,
        b=b_id,
        ops=ops,
        lcs_length=lcs_length,
        lcs=lcs_length / max(len(a), len(b)) if a or b else 1.0,
        jaccard=len(set(a) & set(b)) / len(union) if union else 1.0,
        divergence_point=a[prefix - 1] if prefix and not identical else None,
        convergence_point=a[len(a) - suffix] if suffix and not identical else None,
    )


def rtt_lower_bound_ms(a: GeoPoint, b: GeoPoint) -> float:
    """Нижняя граница RTT по большой окружности: 2 · d / v, v = 200 км/мс (08 §11.2)."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    distance_km = 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(h)))
    return round(2 * distance_km / FIBER_KM_PER_MS, 1)


def compare_routes(routes: Sequence[CompareInput]) -> CompareResult:
    """Сравнение 2–8 маршрутов на уровне AS: метрики, общее, попарные выравнивания, окно.

    Raises:
        ValueError: маршрутов меньше двух или больше восьми, есть повторы ``route_id``.
    """
    if not MIN_ROUTES <= len(routes) <= MAX_ROUTES:
        raise ValueError(f"Сравниваются от {MIN_ROUTES} до {MAX_ROUTES} маршрутов")
    if len({r.route_id for r in routes}) != len(routes):
        raise ValueError("Один и тот же маршрут указан дважды")
    sequences = tuple(normalize_as(r.as_chain) for r in routes)
    times = [r.observed_at for r in routes if r.observed_at is not None]
    window_from, window_to = (min(times), max(times)) if times else (None, None)
    return CompareResult(
        routes=tuple(routes),
        sequences=sequences,
        metrics=tuple(_metrics(r, s) for r, s in zip(routes, sequences, strict=True)),
        shared_all=_shared_all(sequences),
        shared_partial=_shared_partial(routes, sequences),
        pairs=tuple(
            compare_pair(routes[i].route_id, sequences[i], routes[j].route_id, sequences[j])
            for i, j in combinations(range(len(routes)), 2)
        ),
        window_from=window_from,
        window_to=window_to,
        warnings=_window_warnings(routes, window_from, window_to),
    )


def _metrics(route: CompareInput, sequence: tuple[int, ...]) -> RouteMetrics:
    src, dst = route.source_position, route.destination_position
    if src is None or dst is None:
        return RouteMetrics(route.route_id, len(sequence), None, "ENDPOINT_NOT_POSITIONED")
    return RouteMetrics(route.route_id, len(sequence), rtt_lower_bound_ms(src, dst), None)


def _shared_all(sequences: Sequence[tuple[int, ...]]) -> tuple[int, ...]:
    common = set(sequences[0]).intersection(*map(set, sequences[1:]))
    return tuple(a for a in sequences[0] if a in common)


def _shared_partial(
    routes: Sequence[CompareInput], sequences: Sequence[tuple[int, ...]]
) -> tuple[tuple[int, tuple[str, ...]], ...]:
    """AS, которые есть больше чем в одном маршруте, но не во всех; порядок — первое появление."""
    seen: dict[int, list[str]] = {}
    for route, sequence in zip(routes, sequences, strict=True):
        for asn in dict.fromkeys(sequence):
            seen.setdefault(asn, []).append(route.route_id)
    return tuple((asn, tuple(ids)) for asn, ids in seen.items() if 2 <= len(ids) < len(routes))


def _window_warnings(
    routes: Sequence[CompareInput], start: datetime | None, end: datetime | None
) -> tuple[CompareWarning, ...]:
    """TIME_WINDOW_MISMATCH: маршруты одного kind сняты с разницей больше 6 ч (S5-12)."""
    if start is None or end is None or len({r.kind for r in routes}) != 1:
        return ()
    span = end - start
    if span <= SAME_KIND_WINDOW:
        return ()
    return (CompareWarning("TIME_WINDOW_MISMATCH", round(span.total_seconds() / 3600, 1)),)


def _common_prefix(a: Sequence[int], b: Sequence[int]) -> int:
    length = 0
    for x, y in zip(a, b, strict=False):
        if x != y:
            break
        length += 1
    return length
