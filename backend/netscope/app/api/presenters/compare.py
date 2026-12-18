"""Сравнение → схема ответа ``CompareData`` (07 §9.6).

Отображение результата ``routes.compare``: маршруты с номерами, проекции, метрики, общее,
пары. Поля фазы 1b (hop'ы, RTT, доступность, IXP, город) — ``null`` с ``KIND_NOT_APPLICABLE``.

Сравнение держится на путях и местах конечных точек (нижняя граница RTT): если среди его
источников есть отозванный набор, ответ ``404`` (``app/api/policy.py``).
"""

from netscope.app.api.policy import NO_WITHHELD, require_displayable, source_set
from netscope.app.api.schemas.compare import (
    AlignmentOut,
    CompareData,
    CompareMetricsOut,
    CompareRouteOut,
    CompareWarningOut,
    ObservedWindowOut,
    PairOut,
    ProjectionOut,
    RttOut,
    SharedOut,
    SharedPartialOut,
    SimilarityOut,
)
from netscope.routes.public import CompareOutcome, PairComparison
from netscope.sources.public import SourceId


def compare_data(
    outcome: CompareOutcome, withheld: frozenset[SourceId] = NO_WITHHELD
) -> CompareData:
    """Результат сравнения → ``CompareData``; ``alignment`` и ``similarity`` — пара 1 и 2.

    Raises:
        ApiError: среди источников сравнения есть отозванный набор (``404``).
    """
    require_displayable(withheld, outcome.sources)
    result = outcome.compared
    first = _pair_out(result.pairs[0])
    return CompareData(
        routes=[
            CompareRouteOut(
                route_id=r.route_id,
                kind="logical_observed",
                observed_at=r.observed_at,
                label_index=i,
                superseded_route_id=outcome.superseded.get(r.route_id),
            )
            for i, r in enumerate(result.routes, start=1)
        ],
        granularity="as",
        projections=[
            ProjectionOut(
                source_kind="logical_observed",
                source_id=r.route_id,
                method="as_chain_dedup",
                lossy=True,
                sequence=list(seq),
            )
            for r, seq in zip(result.routes, result.sequences, strict=True)
        ],
        metrics=[
            CompareMetricsOut(
                route_id=m.route_id,
                as_count=m.as_count,
                hop_count=None,
                hop_count_reason_code="KIND_NOT_APPLICABLE",
                rtt_ms=RttOut(min=None, p50=None, reason_code="KIND_NOT_APPLICABLE"),
                rtt_lb_ms=m.rtt_lb_ms,
                rtt_lb_reason_code="ENDPOINT_NOT_POSITIONED" if m.rtt_lb_reason else None,
                reached_share=None,
                reached_share_reason_code="KIND_NOT_APPLICABLE",
                source_set=source_set(outcome.route_sources[m.route_id]),
            )
            for m in result.metrics
        ],
        shared=SharedOut(
            as_=list(result.shared_all),
            as_partial=[
                SharedPartialOut(asn=asn, route_ids=list(ids)) for asn, ids in result.shared_partial
            ],
            ixp=None,
            city=None,
            ixp_city_reason_code="KIND_NOT_APPLICABLE",
        ),
        similarity=first.similarity,
        alignment=first.alignment,
        pairs=[_pair_out(p) for p in result.pairs],
        observed_window=ObservedWindowOut(from_=result.window_from, to=result.window_to),
        warnings=[
            CompareWarningOut(reason_code="TIME_WINDOW_MISMATCH", span_hours=w.span_hours)
            for w in result.warnings
            if w.code == "TIME_WINDOW_MISMATCH"
        ],
        source_set=source_set(outcome.sources),
    )


def _pair_out(pair: PairComparison) -> PairOut:
    return PairOut(
        a=pair.a,
        b=pair.b,
        similarity=SimilarityOut(jaccard=round(pair.jaccard, 3), lcs=round(pair.lcs, 3)),
        alignment=AlignmentOut(
            a=pair.a,
            b=pair.b,
            method="lcs",
            length=pair.lcs_length,
            ops=list(pair.ops),
            divergence_point=pair.divergence_point,
            convergence_point=pair.convergence_point,
        ),
    )
