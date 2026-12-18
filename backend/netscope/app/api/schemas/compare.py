"""Схемы сравнения маршрутов ``compare`` (07 §9.6, §11.9).

Фаза 1a: только ``logical_observed`` и гранулярность AS. Поля фазы 1b (hop'ы, RTT,
доступность, IXP, город) присутствуют в схеме и равны ``null`` с ``reason_code``.

Дополнения к примеру 07 §9.6 (аддитивно, решение шага 1.2, срез 5): ``alignment`` и
``similarity`` относятся к паре маршрутов 1 и 2, а ``pairs[]`` — ко всем парам (при трёх и
более маршрутах, предложение 08 §11.6); ``shared.as_partial`` — AS, общие для части
маршрутов; у маршрута — ``superseded_route_id``, если идентификатор пересчитан на текущем
выпуске (правило 07 §11.8).
"""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.config import JsonDict

from netscope.app.api.schemas.lineage import SourceSet

AlignOpName = Literal["match", "gap_a", "gap_b"]
ProjectionMethod = Literal[
    "as_chain_dedup", "as_sequence", "ixp_label_sequence", "city_elements_mvp"
]
NotApplicable = Literal["KIND_NOT_APPLICABLE"]

_ROUTE_ID = "r1.eyJhIjoiQVMxMDAiLCJhdCI6ImxhdGVzdCIsImIiOiI4LjguOC44In0.13"
_ROUTE_ID_2 = "r1.eyJhIjoiQVMyMDAiLCJhdCI6ImxhdGVzdCIsImIiOiI4LjguOC44In0.13"


class RouteSpecIn(BaseModel):
    """Маршрут по спецификации — как в ``GET /v1/routes``; берётся первый по rank путь."""

    model_config = ConfigDict(extra="forbid")

    a: str = Field(
        min_length=1, max_length=128, description="Точка A: IP, CIDR или ASN.", examples=["AS100"]
    )
    b: str = Field(
        min_length=1, max_length=128, description="Точка B: IP или CIDR.", examples=["8.8.8.8"]
    )
    kind: Literal["logical_observed"] = Field(
        default="logical_observed",
        description="Тип маршрута; в фазе 1a — только logical_observed.",
        examples=["logical_observed"],
    )
    vantage: Literal["auto"] = Field(
        default="auto",
        description="Точка наблюдения: auto — лестница S0–S4 (08 §3.5).",
        examples=["auto"],
    )


class RouteIdIn(BaseModel):
    """Маршрут по идентификатору из ``RouteSet`` (``r1.…``)."""

    model_config = ConfigDict(extra="forbid")

    route_id: str = Field(
        min_length=3,
        max_length=1024,
        description="Идентификатор маршрута; m.-идентификаторы — только вошедшим (фаза 1b).",
        examples=[_ROUTE_ID],
    )


class CompareRequest(BaseModel):
    """Тело ``POST /v1/routes/compare``: 2–8 маршрутов по спецификациям или идентификаторам."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "routes": [{"a": "AS100", "b": "8.8.8.8"}, {"route_id": _ROUTE_ID_2}],
                    "granularity": "as",
                }
            ]
        },
    )

    routes: Annotated[list[RouteSpecIn | RouteIdIn], Field(min_length=2, max_length=8)] = Field(
        description="Маршруты в порядке сравнения: номер маршрута — его позиция (label_index)."
    )
    granularity: Literal["as"] = Field(
        default="as", description="Общая гранулярность; в фазе 1a — только as.", examples=["as"]
    )


class CompareRouteOut(BaseModel):
    """Маршрут в сравнении."""

    route_id: str = Field(description="Идентификатор маршрута.", examples=[_ROUTE_ID])
    kind: Literal["logical_observed", "measured"] = Field(
        description="Тип маршрута.", examples=["logical_observed"]
    )
    observed_at: datetime | None = Field(
        description="Момент наблюдения пути (дамп коллектора).", examples=["2026-12-15T16:00:00Z"]
    )
    label_index: int = Field(
        description="Номер маршрута в сравнении, с 1 (бейдж на карте и в таблице).", examples=[1]
    )
    superseded_route_id: str | None = Field(
        description=(
            "Запрошенный идентификатор, если его выпуск данных заменён и маршрут пересчитан "
            "на текущем (07 §11.8); иначе null."
        ),
        examples=[None],
    )


class ProjectionOut(BaseModel):
    """Представление маршрута на общей гранулярности (не kind маршрута; на карте не рисуется)."""

    source_kind: Literal["logical_observed", "measured"] = Field(
        description="Тип исходного маршрута.", examples=["logical_observed"]
    )
    source_id: str = Field(description="Идентификатор исходного маршрута.", examples=[_ROUTE_ID])
    method: ProjectionMethod = Field(
        description="Метод проекции (08 §3.5): as_chain_dedup — AS-цепочка без prepending.",
        examples=["as_chain_dedup"],
    )
    lossy: bool = Field(
        description="Проекция теряет детали исходного маршрута (prepending, AS_SET).",
        examples=[True],
    )
    sequence: list[int] = Field(
        description="Нормализованная последовательность AS, по которой идёт сравнение.",
        examples=[[100, 3356, 15169]],
    )


class RttOut(BaseModel):
    """RTT измеренного маршрута; у логического — null с причиной."""

    min: float | None = Field(description="Минимальный RTT до цели, мс.", examples=[None])
    p50: float | None = Field(description="Медиана RTT до цели, мс.", examples=[None])
    reason_code: NotApplicable | None = Field(
        description="Почему значения нет.", examples=["KIND_NOT_APPLICABLE"]
    )


class CompareMetricsOut(BaseModel):
    """Метрики маршрута (08 §11.2); неприменимое — null и reason_code."""

    route_id: str = Field(description="Идентификатор маршрута.", examples=[_ROUTE_ID])
    as_count: int = Field(
        description="Число AS в нормализованной последовательности.", examples=[3]
    )
    hop_count: int | None = Field(description="Число hop'ов (measured, 1b).", examples=[None])
    hop_count_reason_code: NotApplicable | None = Field(
        description="Почему hop_count нет.", examples=["KIND_NOT_APPLICABLE"]
    )
    rtt_ms: RttOut = Field(description="RTT до цели (measured, 1b).")
    rtt_lb_ms: float | None = Field(
        description=(
            "Нижняя граница RTT по расстоянию между городами A и B (2·d / 200 км/мс): оценка "
            "снизу, не измерение; позиции — по geo-IP, не проверены."
        ),
        examples=[20.2],
    )
    rtt_lb_reason_code: Literal["ENDPOINT_NOT_POSITIONED", "KIND_NOT_APPLICABLE"] | None = Field(
        description="Почему rtt_lb_ms нет: у конца нет позиции (ASN, адрес без города).",
        examples=[None],
    )
    reached_share: float | None = Field(
        description="Доля измерений, дошедших до цели (measured, 1b).", examples=[None]
    )
    reached_share_reason_code: NotApplicable | None = Field(
        description="Почему reached_share нет.", examples=["KIND_NOT_APPLICABLE"]
    )
    source_set: SourceSet


class SharedPartialOut(BaseModel):
    """AS, общая для части маршрутов (больше одного, но не всех)."""

    asn: int = Field(description="Номер AS.", examples=[3356])
    route_ids: list[str] = Field(
        description="Маршруты, в которых она есть, в порядке сравнения.",
        examples=[[_ROUTE_ID, _ROUTE_ID_2]],
    )


class SharedOut(BaseModel):
    """Общие элементы на гранулярности AS; IXP и город — фаза 1b, только для measured."""

    model_config = ConfigDict(populate_by_name=True)

    as_: list[int] = Field(
        alias="as",
        description="AS, общие для всех маршрутов, в порядке первого маршрута.",
        examples=[[3356, 15169]],
    )
    as_partial: list[SharedPartialOut] = Field(
        description="AS, общие для части маршрутов (при трёх и более маршрутах)."
    )
    ixp: list[str] | None = Field(description="Общие IXP (measured, 1b).", examples=[None])
    city: list[str] | None = Field(description="Общие города (measured, 1b).", examples=[None])
    ixp_city_reason_code: NotApplicable | None = Field(
        description="Почему IXP и городов нет: в сравнении есть логический путь.",
        examples=["KIND_NOT_APPLICABLE"],
    )


class SimilarityOut(BaseModel):
    """Сходство пары маршрутов."""

    jaccard: float = Field(description="Jaccard: общие AS / все AS двух маршрутов.", examples=[0.6])
    lcs: float = Field(description="Длина LCS / длина большей последовательности.", examples=[0.75])


class AlignmentOut(BaseModel):
    """LCS-выравнивание пары маршрутов (08 §11.4)."""

    a: str = Field(description="Первый маршрут пары.", examples=[_ROUTE_ID])
    b: str = Field(description="Второй маршрут пары.", examples=[_ROUTE_ID_2])
    method: Literal["lcs"] = Field(description="Алгоритм выравнивания.", examples=["lcs"])
    length: int = Field(description="Длина LCS — число совпавших AS.", examples=[3])
    ops: list[tuple[AlignOpName, int]] = Field(
        description=(
            "Операции по порядку: match — AS в обоих маршрутах, gap_a — только в первом, "
            "gap_b — только во втором."
        ),
        examples=[[["match", 3356], ["gap_a", 1299], ["gap_b", 6939], ["match", 15169]]],
    )
    divergence_point: int | None = Field(
        description="Последняя AS общего начала, после которой пути расходятся.",
        examples=[3356],
    )
    convergence_point: int | None = Field(
        description="Первая AS общего конца, где пути снова сходятся.", examples=[15169]
    )


class PairOut(BaseModel):
    """Сравнение одной пары маршрутов."""

    a: str = Field(description="Первый маршрут пары.", examples=[_ROUTE_ID])
    b: str = Field(description="Второй маршрут пары.", examples=[_ROUTE_ID_2])
    similarity: SimilarityOut = Field(description="Сходство пары.")
    alignment: AlignmentOut = Field(description="Выравнивание пары.")


class ObservedWindowOut(BaseModel):
    """Окно моментов наблюдения сравниваемых маршрутов."""

    model_config = ConfigDict(populate_by_name=True)

    from_: datetime | None = Field(
        alias="from", description="Самый ранний observed_at.", examples=["2026-12-15T16:00:00Z"]
    )
    to: datetime | None = Field(
        description="Самый поздний observed_at.", examples=["2026-12-15T16:00:00Z"]
    )


class CompareWarningOut(BaseModel):
    """Предупреждение сравнения; ответ остаётся 200."""

    reason_code: Literal["TIME_WINDOW_MISMATCH"] = Field(
        description="Код предупреждения (07 §4.3).", examples=["TIME_WINDOW_MISMATCH"]
    )
    span_hours: float | None = Field(description="Разница observed_at, часы.", examples=[8.1])


_EXAMPLE: JsonDict = {
    "routes": [
        {
            "route_id": _ROUTE_ID,
            "kind": "logical_observed",
            "observed_at": "2026-12-15T16:00:00Z",
            "label_index": 1,
            "superseded_route_id": None,
        },
        {
            "route_id": _ROUTE_ID_2,
            "kind": "logical_observed",
            "observed_at": "2026-12-15T16:00:00Z",
            "label_index": 2,
            "superseded_route_id": None,
        },
    ],
    "granularity": "as",
    "shared": {
        "as": [3356, 15169],
        "as_partial": [],
        "ixp": None,
        "city": None,
        "ixp_city_reason_code": "KIND_NOT_APPLICABLE",
    },
    "similarity": {"jaccard": 0.6, "lcs": 0.75},
    "observed_window": {"from": "2026-12-15T16:00:00Z", "to": "2026-12-15T16:00:00Z"},
    "warnings": [],
    "source_set": ["ripe_ris", "routeviews"],
}


class CompareData(BaseModel):
    """Результат сравнения 2–8 маршрутов (07 §9.6)."""

    model_config = ConfigDict(json_schema_extra={"examples": [_EXAMPLE]})

    routes: list[CompareRouteOut] = Field(description="Маршруты в порядке сравнения.")
    granularity: Literal["as"] = Field(
        description="Общая гранулярность сравнения; в фазе 1a — as.", examples=["as"]
    )
    projections: list[ProjectionOut] = Field(
        description="Проекции маршрутов на общую гранулярность, по одной на маршрут."
    )
    metrics: list[CompareMetricsOut] = Field(description="Метрики, по одной строке на маршрут.")
    shared: SharedOut = Field(description="Общие элементы.")
    similarity: SimilarityOut = Field(description="Сходство маршрутов 1 и 2.")
    alignment: AlignmentOut = Field(description="Выравнивание маршрутов 1 и 2.")
    pairs: list[PairOut] = Field(
        description="Все пары маршрутов (i < j): сходство и выравнивание; первая — пара 1 и 2."
    )
    observed_window: ObservedWindowOut = Field(description="Окно observed_at.")
    warnings: list[CompareWarningOut] = Field(
        description="Предупреждения (TIME_WINDOW_MISMATCH); сравнение при них продолжается."
    )
    source_set: SourceSet
