"""Wire-схемы карточек AS, префикса и IP (07 §11.3–11.4).

Отношения AS (``rel_type``) и cone в MVP не публикуются (C-03): поле есть, всегда null.
Группа организаций (``org_group``) появится после подключения данных RIR (D-28).
"""

from typing import Literal

from pydantic import BaseModel, Field

from netscope.app.api.errors import ReasonCode
from netscope.app.api.schemas.lineage import SourceSet
from netscope.app.api.schemas.routes import WithheldReason


class NameRef(BaseModel):
    """Значение с источником."""

    value: str = Field(description="Значение.", examples=["HURRICANE - Hurricane Electric LLC"])
    source_id: str = Field(description="Источник значения.", examples=["iptoasn"])


class OrgGroup(BaseModel):
    """Группа организаций RIR (зарезервировано; в MVP не заполняется)."""

    id: str = Field(
        description="Непрозрачный идентификатор группы.", examples=["rir_ripe_org_8f3a"]
    )
    name: str | None = Field(description="Имя группы.", examples=[None])
    member_count: int = Field(description="Сколько AS в группе.", examples=[2])


class ObservedRole(BaseModel):
    """Роль AS в путях топологического набора (08 §3.5)."""

    is_stub: bool | None = Field(
        description="Ни разу не была транзитом (n_transit = 0); null — AS нет в наборе.",
        examples=[False],
    )
    transit_degree: int | None = Field(
        description="Различных соседей по обе стороны, когда AS — транзит.", examples=[6573]
    )
    n_transit: int | None = Field(
        description="Наблюдений на транзитной позиции.", examples=[2565307]
    )
    n_origin: int | None = Field(description="Наблюдений как origin.", examples=[423])


class Visibility(BaseModel):
    """Сколько сессий набора путей видят объект."""

    peers_seen: int | None = Field(
        description="Наибольшее число сессий, видящих префикс (для AS — любой её префикс).",
        examples=[40],
    )
    peers_total: int | None = Field(
        description="Сессий в наборе путей текущей версии RIB-вида.", examples=[60]
    )
    reason_code: ReasonCode | None = Field(
        description="Почему значения нет (DATA_REBUILDING — RIB-вид пересобирается).",
        examples=[None],
    )


class AsCounts(BaseModel):
    """Счётчики карточки AS."""

    neighbors: int = Field(description="Соседей в топологическом наборе.", examples=[6332])
    prefixes_v4: int = Field(description="IPv4-префиксов, которые AS анонсирует.", examples=[4543])
    prefixes_v6: int = Field(description="IPv6-префиксов, которые AS анонсирует.", examples=[468])


class AsCard(BaseModel):
    """Карточка AS (07 §11.3)."""

    asn: int = Field(description="Номер AS.", examples=[174])
    name: NameRef | None = Field(description="Имя AS (iptoasn).")
    country: str | None = Field(
        description="Страна регистрации (iptoasn): справочно, не место трафика.", examples=["US"]
    )
    org_group: OrgGroup | None = Field(description="Группа организаций RIR (пока null).")
    observed_role: ObservedRole = Field(description="Роль в путях.")
    visibility: Visibility = Field(description="Видимость префиксов AS.")
    counts: AsCounts = Field(description="Соседи и префиксы.")
    rel_type: str | None = Field(
        description="Тип отношения — Phase 2 (C-03); в MVP всегда null.", examples=[None]
    )
    source_set: SourceSet
    name_reason_code: WithheldReason | None = Field(
        default=None,
        description="`SOURCE_NOT_DISPLAYABLE` — имя и страна не отданы: iptoasn отозван.",
        examples=[None],
    )


class EdgePositionStats(BaseModel):
    """``position_stats`` ребра (a — AS карточки, b — сосед), 08 §3.5."""

    a_left_of_b: int = Field(
        description="Сколько раз AS карточки стояла ближе к peer'у.", examples=[5730]
    )
    b_left_of_a: int = Field(description="Сколько раз сосед стоял ближе к peer'у.", examples=[7])
    n_peers: int = Field(description="Сессий, видевших ребро.", examples=[222])
    n_collectors: int = Field(description="Коллекторов, видевших ребро.", examples=[11])


class NeighborOut(BaseModel):
    """Сосед AS."""

    asn: int = Field(description="Номер соседней AS.", examples=[8452])
    name: str | None = Field(description="Имя AS (iptoasn).", examples=["TE-AS - TE-AS"])
    registration_cc: str | None = Field(description="Страна регистрации.", examples=["EG"])
    position_stats: EdgePositionStats = Field(description="Кто ближе к точке наблюдения.")
    upstream_candidate: bool = Field(
        description="Сосед хоть раз стоял ближе к peer'у: кандидат в upstream (без типов связи).",
        examples=[True],
    )
    seen_at_peers: int = Field(description="Сессий, видевших ребро.", examples=[222])
    source_set: SourceSet
    name_reason_code: WithheldReason | None = Field(
        default=None,
        description="`SOURCE_NOT_DISPLAYABLE` — имя и страна не отданы: iptoasn отозван.",
        examples=[None],
    )


class OriginPrefixOut(BaseModel):
    """Префикс, который AS анонсирует."""

    prefix: str = Field(description="Префикс.", examples=["2.58.4.0/22"])
    peers_seen: int = Field(description="Сессий набора путей видят префикс.", examples=[40])
    collectors_seen: int = Field(description="Коллекторов видят префикс.", examples=[10])
    source_set: SourceSet


class OriginOut(BaseModel):
    """Origin префикса."""

    asn: int = Field(description="Номер AS.", examples=[15169])
    name: str | None = Field(description="Имя AS (iptoasn).", examples=["GOOGLE - Google LLC"])
    peers_seen: int = Field(description="Сессий видят префикс с этим origin.", examples=[40])
    source_set: SourceSet
    name_reason_code: WithheldReason | None = Field(
        default=None,
        description="`SOURCE_NOT_DISPLAYABLE` — имя не отдано: разрешение iptoasn отозвано.",
        examples=[None],
    )


class RovOut(BaseModel):
    """ROV-статус (RPKI) — информационно; источник подключается позже."""

    status: Literal["valid", "invalid", "not_found"] = Field(
        description="Статус.", examples=["valid"]
    )
    source_id: str = Field(description="Источник.", examples=["rpki"])
    informational: bool = Field(description="Только для справки.", examples=[True])


class GeoOut(BaseModel):
    """Место IP по geo-IP (DB-IP Lite) — не проверено."""

    country: str | None = Field(description="Страна, ISO 3166-1 alpha-2.", examples=["NL"])
    city: str | None = Field(description="Город.", examples=["Amsterdam"])
    geo_precision: Literal["city", "country"] = Field(description="Точность.", examples=["city"])
    source_id: Literal["dbip_lite"] = Field(description="Источник.", examples=["dbip_lite"])
    note: Literal["geo_ip_not_verified"] = Field(
        description="Подпись «по geo-IP, не проверено».", examples=["geo_ip_not_verified"]
    )


class IxpRef(BaseModel):
    """IXP, в LAN которого попадает адрес (экспорт IX-F из allowlist, 03 §6.2)."""

    id: str = Field(description="Идентификатор IXP: ixf_<ixf_id> (IX-F).", examples=["ixf_26"])
    name: str = Field(description="Имя IXP.", examples=["AMS-IX"])
    lan_prefix: str = Field(
        description="LAN-префикс IXP, покрывающий адрес.", examples=["80.249.208.0/21"]
    )
    member_asn: int | None = Field(
        description="ASN участника с этим адресом по экспорту IX-F; null — адреса нет в экспорте.",
        examples=[6939],
    )
    is_route_server: bool = Field(
        description="Адрес — route server IXP (services[].type = ixrouteserver).",
        examples=[False],
    )


class AddressCard(BaseModel):
    """Карточка префикса или IP (07 §11.4): LPM, origin (MOAS — несколько), видимость."""

    query: str = Field(description="Запрос: IP или префикс.", examples=["8.8.8.8"])
    matched_prefix: str | None = Field(
        description="Самый специфичный покрывающий префикс; null — адрес не покрыт RIB.",
        examples=["8.8.8.0/24"],
    )
    match_type: Literal["exact", "covering"] | None = Field(
        description="exact — префикс совпал с запросом; covering — покрывающий.",
        examples=["covering"],
    )
    origin_asns: list[OriginOut] = Field(description="Origin AS префикса.")
    visibility: Visibility = Field(description="Видимость префикса.")
    rov: RovOut | None = Field(description="ROV-статус (RPKI пока не подключён — null).")
    ip_asn_source: Literal["ixf", "rib"] | None = Field(
        description=(
            "Откуда IP→AS (03 §6.2): `ixf` — адрес участника в LAN IXP по экспорту IX-F "
            "(тогда ASN — `ixp.member_asn`), `rib` — по RIB-виду (prefix_origin)."
        ),
        examples=["rib"],
    )
    geo: GeoOut | None = Field(description="Место IP по geo-IP (только для IP).")
    ixp: IxpRef | None = Field(
        description="IXP, чей LAN-префикс покрывает IP (экспорты IX-F allowlist); только для IP."
    )
    source_set: SourceSet
    geo_reason_code: WithheldReason | None = Field(
        default=None,
        description="`SOURCE_NOT_DISPLAYABLE` — место не отдано: разрешение DB-IP отозвано.",
        examples=[None],
    )
    ixp_reason_code: WithheldReason | None = Field(
        default=None,
        description="`SOURCE_NOT_DISPLAYABLE` — IXP не отдан: разрешение IX-F отозвано.",
        examples=[None],
    )
