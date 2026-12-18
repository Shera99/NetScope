"""Wire-схемы маршрутов: конечные точки, ``PathObservation`` (``logical_observed``), ``RouteSet``.

Нормативно — 07 §9.1–9.3, §9.5 и перечни 08 §3.5. ``measured`` (1b) добавится в
discriminated union по ``kind`` аддитивно.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from netscope.app.api.errors import ReasonCode
from netscope.app.api.schemas.lineage import SourceSet

LevelLabel = Literal["high", "medium", "low", "speculative"]
SLevel = Literal["S0", "S1", "S2", "S3", "S4"]
SMethod = Literal["BGP_SELF", "OBSERVED_SUFFIX", "NEIGHBOR_VIEW", "NEAREST_PEER", "COMMON_TAIL"]
Effect = Literal["info", "cap", "step_down", "element_low", "exclude_from_alignment"]
# Значение не отдано: разрешение набора приостановлено или отозвано (fail-closed, 07 §2 п. 14).
WithheldReason = Literal["SOURCE_NOT_DISPLAYABLE"]


class AsnRef(BaseModel):
    """Ссылка на автономную систему."""

    type: Literal["asn"] = Field(description="Тип объекта.", examples=["asn"])
    asn: int = Field(description="Номер AS.", examples=[6939])


class EffectiveEndpoint(BaseModel):
    """Во что разрешён ввод конечной точки."""

    type: Literal["asn", "prefix", "ip"] = Field(description="Тип ввода.", examples=["ip"])
    asn: int | None = Field(
        description="AS точки (origin по LPM; null при MOAS у B).", examples=[15169]
    )
    prefix: str | None = Field(
        description="Покрывающий префикс (для B — самый специфичный).", examples=["8.8.8.0/24"]
    )
    ip: str | None = Field(description="IP-адрес, если ввод — адрес.", examples=["8.8.8.8"])


class SubstitutionOut(BaseModel):
    """Подстановка точки наблюдения для A (08 §7.1)."""

    level: SLevel = Field(description="Уровень подстановки S0–S4.", examples=["S2"])
    method: SMethod = Field(description="Метод уровня (08 §3.5).", examples=["NEIGHBOR_VIEW"])
    vantage: AsnRef | None = Field(
        description="Откуда показан путь (null у S4).", examples=[{"type": "asn", "asn": 6939}]
    )
    banner: Literal["path_from_vantage_not_from_a", "common_tail_only"] | None = Field(
        description=(
            "Код баннера для клиента: «Путь из <vantage>, не из A» (S2, S3) или «только общий "
            "хвост путей к B» (S4); текст локализует клиент."
        ),
        examples=["path_from_vantage_not_from_a"],
    )
    source_set: SourceSet


class EndpointPlace(BaseModel):
    """Место конечной точки по geo-IP: только у точек, заданных IP-адресом (FR-6)."""

    lon: float = Field(description="Долгота.", examples=[6.909])
    lat: float = Field(description="Широта.", examples=[50.949])
    city: str | None = Field(description="Город (DB-IP Lite).", examples=["Cologne"])
    country_code: str | None = Field(description="Страна, ISO 3166-1 alpha-2.", examples=["DE"])
    geo_source: Literal["dbip_lite"] = Field(
        description="Источник позиции.", examples=["dbip_lite"]
    )
    note: Literal["geo_ip_not_verified"] = Field(
        description="Подпись «по geo-IP, не проверено».", examples=["geo_ip_not_verified"]
    )


class EndpointOut(BaseModel):
    """Конечная точка: ``{requested, effective, resolution_method, substitution}`` (07 §9.1)."""

    requested: str = Field(description="Ввод пользователя как есть.", examples=["AS17117"])
    effective: EffectiveEndpoint = Field(description="Разрешённая точка.")
    resolution_method: Literal["literal", "lpm", "asn", "asn_origin_prefix", "dns"] = Field(
        description="Как разрешён ввод (08 §3.5).", examples=["asn"]
    )
    substitution: SubstitutionOut | None = Field(
        description="Подстановка (только у A).", examples=[None]
    )
    place: EndpointPlace | None = Field(
        description=(
            "Место точки на карте по geo-IP. Есть и тогда, когда путь показан не из A "
            "(S3, S4): клиент рисует точку A и соединитель к точке наблюдения."
        ),
        examples=[None],
    )
    place_reason_code: WithheldReason | None = Field(
        default=None,
        description="`SOURCE_NOT_DISPLAYABLE` — место не отдано: разрешение DB-IP отозвано.",
        examples=[None],
    )


class VantagePoint(BaseModel):
    """Точка наблюдения пути: сессия коллектора BGP."""

    provider: Literal["bgp"] = Field(description="Провайдер наблюдения.", examples=["bgp"])
    collector: str | None = Field(
        description="Коллектор (null у общего хвоста S4).", examples=["route-views2"]
    )
    peer_asn: int | None = Field(description="AS сессии, видевшей путь.", examples=[6939])
    observed_by: int = Field(description="Сколько сессий видели этот путь.", examples=[1])
    level: SLevel = Field(description="Уровень подстановки.", examples=["S2"])
    method: SMethod = Field(description="Метод уровня.", examples=["NEIGHBOR_VIEW"])


class Position(BaseModel):
    """Координаты: объект, а не массив, чтобы не путать порядок (07 §3.1)."""

    lon: float = Field(description="Долгота.", examples=[4.9])
    lat: float = Field(description="Широта.", examples=[52.37])


class PathNode(BaseModel):
    """Узел логического пути: AS. Промежуточные узлы без географии (D-30)."""

    index: int = Field(description="Номер узла от начала пути.", examples=[0])
    asn: int = Field(description="Номер AS.", examples=[6939])
    name: str | None = Field(
        description="Имя AS (iptoasn).", examples=["HURRICANE - Hurricane Electric LLC"]
    )
    registration_cc: str | None = Field(
        description="Страна регистрации AS (iptoasn): справочно, не место прохождения трафика.",
        examples=["US"],
    )
    role: Literal["source", "vantage", "transit", "origin"] = Field(
        description="Роль узла: точка A, точка наблюдения (S3/S4), транзит, origin B.",
        examples=["transit"],
    )
    pos: Position | None = Field(
        description="Позиция: только у концов, заданных IP (S5-66).", examples=[None]
    )
    geo_precision: Literal["none", "city"] = Field(
        description="Точность позиции.", examples=["none"]
    )
    geo_source: Literal["dbip_lite"] | None = Field(
        description="Источник позиции.", examples=[None]
    )
    anchor_kind: Literal["endpoint_geoip"] | None = Field(
        description="Основание позиции.", examples=[None]
    )
    note: Literal["geo_ip_not_verified"] | None = Field(
        description="Подпись «по geo-IP, не проверено».", examples=[None]
    )
    source_set: SourceSet
    name_reason_code: WithheldReason | None = Field(
        default=None,
        description="`SOURCE_NOT_DISPLAYABLE` — имя и страна регистрации не отданы (iptoasn).",
        examples=[None],
    )
    geo_reason_code: WithheldReason | None = Field(
        default=None,
        description="`SOURCE_NOT_DISPLAYABLE` — позиция не отдана: разрешение DB-IP отозвано.",
        examples=[None],
    )


class PathSegment(BaseModel):
    """Сегмент между узлами: схема, не география."""

    model_config = ConfigDict(populate_by_name=True)

    from_: int = Field(alias="from", description="Индекс начального узла.", examples=[0])
    to: int = Field(description="Индекс конечного узла.", examples=[1])
    geometry_kind: Literal["schematic", "attachment"] = Field(
        description="schematic — схема; attachment — присоединение A→U у S2 (не наблюдалось).",
        examples=["schematic"],
    )


class PathOut(BaseModel):
    """Путь: узлы и сегменты."""

    nodes: list[PathNode] = Field(description="Узлы от A (или точки наблюдения) к origin B.")
    segments: list[PathSegment] = Field(description="Сегменты между узлами.")
    source_set: SourceSet


class Provenance(BaseModel):
    """Происхождение значения: источник, версия, лицензия."""

    source_id: str = Field(description="Источник.", examples=["routeviews"])
    dataset_version: str = Field(
        description=(
            "Версия одного источника (07 §9.3): у RIS и RouteViews — самый старый дамп "
            "`<коллектор>/<файл>` в версии RIB-вида, у справочников — их версия в работе."
        ),
        examples=["rrc00/bview.20261216.1600.gz"],
    )
    license_code: str = Field(description="Код лицензии.", examples=["CC-BY-4.0"])


class BasisOut(BaseModel):
    """Основание уровня достоверности (08 §3.5)."""

    code: str = Field(description="Код основания.", examples=["CAVEAT_HOT_POTATO"])
    effect: Effect = Field(description="Эффект на уровень.", examples=["info"])


class WeakestOut(BaseModel):
    """Самый слабый элемент маршрута (уровень ≤ Low) — 07 §9.3."""

    position: str = Field(description="Позиция элемента в пути.", examples=["hop:5"])
    level: LevelLabel = Field(description="Уровень элемента.", examples=["low"])


class ConfidenceOut(BaseModel):
    """Достоверность по таблице правил MVP, без числового score (08 §10)."""

    level: LevelLabel = Field(
        description="Итоговый уровень (клиент не пересчитывает).", examples=["medium"]
    )
    observation_level: LevelLabel = Field(
        description="Уровень наблюдения до потолка.", examples=["medium"]
    )
    weakest: WeakestOut | None = Field(
        description="Самый слабый элемент (≤ Low); у логического пути — null.", examples=[None]
    )
    coverage: float = Field(description="Покрытие; у логического пути 1.0.", examples=[1.0])
    basis: list[BasisOut] = Field(description="Основания уровня.")


class RepresentativenessOut(BaseModel):
    """Насколько показанный путь представляет путь из A (08 §10.2)."""

    level: SLevel = Field(description="Уровень подстановки.", examples=["S2"])
    substituted_from: AsnRef | None = Field(
        description="Из какой AS путь подставлен (null у S0).",
        examples=[{"type": "asn", "asn": 17117}],
    )
    cap: LevelLabel | None = Field(description="Потолок итогового уровня.", examples=["medium"])


class FlagsOut(BaseModel):
    """Флаги пути."""

    flow_stable: bool | None = Field(
        description="Только у measured; у логического — null.", examples=[None]
    )
    prepending_removed: bool = Field(
        description="В пути был prepending (сравнение — без него).", examples=[False]
    )
    as_set_present: bool = Field(description="В пути был AS_SET.", examples=[False])


class LogicalObserved(BaseModel):
    """Наблюдаемый BGP-путь (``kind = logical_observed``, 07 §9.3)."""

    kind: Literal["logical_observed"] = Field(
        description="Тип маршрута (discriminator).", examples=["logical_observed"]
    )
    route_id: str = Field(
        description="Детерминированный обратимый идентификатор: r1.<base64url(spec)>.<release_id>.",
        examples=["r1.eyJhIjoiQVMxNzExNyJ9.12"],
    )
    granularity: Literal["as"] = Field(description="Гранулярность пути.", examples=["as"])
    source_endpoint: EndpointOut = Field(description="Точка A.")
    destination_endpoint: EndpointOut = Field(description="Точка B.")
    vantage_point: VantagePoint = Field(description="Точка наблюдения.")
    observed_at: datetime | None = Field(
        description="Время дампа сессии.", examples=["2026-12-15T16:00:00Z"]
    )
    valid_as_of: datetime | None = Field(
        description="На какой момент путь верен.", examples=["2026-12-15T16:00:00Z"]
    )
    direction: Literal["a_to_b"] = Field(description="Направление.", examples=["a_to_b"])
    dst_prefix_matched: str = Field(
        description="Какой префикс B виден у сессии.", examples=["8.8.8.0/24"]
    )
    path: PathOut = Field(description="Узлы и сегменты.")
    provenance: list[Provenance] = Field(description="Источники значений пути.")
    confidence: ConfidenceOut = Field(description="Достоверность.")
    representativeness: RepresentativenessOut = Field(description="Репрезентативность.")
    final_level: LevelLabel = Field(
        description="Итоговый уровень = confidence.level.", examples=["medium"]
    )
    evidence_class: Literal["observed_at_peer"] = Field(
        description="Класс доказательства: «наблюдалось у peer Y».", examples=["observed_at_peer"]
    )
    flags: FlagsOut = Field(description="Флаги: prepending, AS_SET, стабильность потока.")


class RouteSetItem(BaseModel):
    """Элемент RouteSet: готовый путь или причина недоступности (D-18)."""

    route_id: str | None = Field(
        description="Идентификатор пути (null у unavailable).", examples=["r1.eyJ9.12"]
    )
    kind: Literal["logical_observed", "measured"] = Field(
        description="Тип маршрута.", examples=["logical_observed"]
    )
    status: Literal["ready", "pending", "unavailable"] = Field(
        description="Статус элемента.", examples=["ready"]
    )
    rank: int | None = Field(description="Порядок показа (08 §3.5, rank).", examples=[1])
    reason_code: ReasonCode | None = Field(description="Причина недоступности.", examples=[None])
    route: LogicalObserved | None = Field(description="Путь (у ready).")


class RouteSet(BaseModel):
    """Ответ GET /v1/routes: одинаков для всех пользователей и кешируется (07 §9.5)."""

    source_endpoint: EndpointOut | None = Field(description="Точка A (null, если не разрешена).")
    destination_endpoint: EndpointOut | None = Field(
        description="Точка B (null, если не разрешена)."
    )
    dataset_version: int | None = Field(description="Выпуск данных (release_id).", examples=[12])
    items: list[RouteSetItem] = Field(description="Пути в порядке rank.")
    n_alt_paths: int = Field(
        description="Альтернативных путей (только на ступени отступления D-26).", examples=[0]
    )
