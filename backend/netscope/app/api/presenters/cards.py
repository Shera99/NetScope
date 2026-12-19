"""Карточки → схемы ответа: AS, соседи, префиксы, префикс и IP (07 §11.3–11.4).

Отображение результатов ``routing`` (профиль AS, соседи, LPM) и ``geo`` (место по IP).
Видимость без знаменателя (RIB-вид пересобирается) — ``reason_code: DATA_REBUILDING``.

Лицензионная политика (``app/api/policy.py``): карточки держатся на RIB-виде — отозван RIS
или RouteViews, ответ ``404``; имя AS (iptoasn), место (DB-IP), IXP (IX-F) отозванного
набора — ``null`` с ``*_reason_code``.
"""

from netscope.app.api.errors import ReasonCode
from netscope.app.api.policy import (
    NO_WITHHELD,
    reason,
    require_displayable,
    source_set,
)
from netscope.app.api.policy_hits import ROUTING_SOURCES
from netscope.app.api.schemas.cards import (
    AddressCard,
    AsCard,
    AsCounts,
    EdgePositionStats,
    GeoOut,
    IxpRef,
    NameRef,
    NeighborOut,
    ObservedRole,
    OriginOut,
    OriginPrefixOut,
    Visibility,
)
from netscope.catalog.public import IxpMatch
from netscope.routing.public import AsProfile, Neighbor, PrefixMatch
from netscope.sources.public import SourceId


def as_card(profile: AsProfile, withheld: frozenset[SourceId] = NO_WITHHELD) -> AsCard:
    """Карточка AS; ``rel_type`` и cone — Phase 2 (C-03), ``org_group`` — после данных RIR.

    Raises:
        ApiError: RIS или RouteViews отозван (``404``).
    """
    require_displayable(withheld, ROUTING_SOURCES)
    info, position, total = profile.registry, profile.position, profile.peers_total
    name_reason = reason(withheld, SourceId.IPTOASN) if info else None
    if name_reason:
        info = None
    return AsCard(
        asn=profile.asn,
        name=NameRef(value=info.name, source_id="iptoasn") if info and info.name else None,
        name_reason_code=name_reason,
        country=info.registration_cc if info else None,
        org_group=None,
        observed_role=ObservedRole(
            is_stub=(position.n_transit == 0) if position else None,
            transit_degree=position.transit_degree if position else None,
            n_transit=position.n_transit if position else None,
            n_origin=position.n_origin if position else None,
        ),
        visibility=_visibility(profile.max_peers_seen, total),
        counts=AsCounts(
            neighbors=profile.neighbors,
            prefixes_v4=profile.prefixes_v4,
            prefixes_v6=profile.prefixes_v6,
        ),
        rel_type=None,
        source_set=_routing_set(named=bool(info and (info.name or info.registration_cc))),
    )


def neighbor_out(n: Neighbor, withheld: frozenset[SourceId] = NO_WITHHELD) -> NeighborOut:
    """Сосед AS: ``position_stats`` ребра и признак кандидата в upstream."""
    name_reason = reason(withheld, SourceId.IPTOASN) if n.name or n.registration_cc else None
    return NeighborOut(
        asn=n.asn,
        name=None if name_reason else n.name,
        registration_cc=None if name_reason else n.registration_cc,
        name_reason_code=name_reason,
        position_stats=EdgePositionStats(
            a_left_of_b=n.self_left,
            b_left_of_a=n.neighbor_left,
            n_peers=n.n_peers,
            n_collectors=n.n_collectors,
        ),
        upstream_candidate=n.neighbor_left > 0,
        seen_at_peers=n.n_peers,
        source_set=_routing_set(named=bool(n.name or n.registration_cc) and not name_reason),
    )


def routing_rows[T](rows: list[T], withheld: frozenset[SourceId]) -> list[T]:
    """Строки списков соседей и префиксов AS — значения RIB-вида.

    Raises:
        ApiError: RIS или RouteViews отозван (``404``).
    """
    require_displayable(withheld, ROUTING_SOURCES)
    return rows


def prefix_out(row: tuple[str, int, int]) -> OriginPrefixOut:
    """Префикс AS: сколько сессий и коллекторов его видят."""
    prefix, peers, collectors = row
    return OriginPrefixOut(
        prefix=prefix,
        peers_seen=peers,
        collectors_seen=collectors,
        source_set=_routing_set(named=False),
    )


def _routing_set(*, named: bool) -> list[str]:
    """``source_set`` значений RIB-вида; ``named`` — в объекте есть имя или страна из iptoasn."""
    return source_set(ROUTING_SOURCES | {SourceId.IPTOASN} if named else ROUTING_SOURCES)


def address_card(
    query: str,
    match: PrefixMatch | None,
    peers_total: int | None,
    place: tuple[float, float, str | None, str | None] | None,
    ixp: IxpMatch | None = None,
    withheld: frozenset[SourceId] = NO_WITHHELD,
) -> tuple[AddressCard, set[SourceId]]:
    """Карточка префикса или IP и источники её значений.

    Адрес участника в LAN IXP: IP→AS — по IX-F (``ip_asn_source = ixf``), он точнее RIB
    для адресов IXP (03 §6.2).

    Raises:
        ApiError: адрес покрыт RIB-видом, а RIS или RouteViews отозван (``404``).
    """
    if match is not None:
        require_displayable(withheld, ROUTING_SOURCES)
    origins = match.origins if match else ()
    used: set[SourceId] = set(ROUTING_SOURCES) if match else set()
    names_reason = reason(withheld, SourceId.IPTOASN) if any(o.name for o in origins) else None
    if any(o.name for o in origins) and not names_reason:
        used.add(SourceId.IPTOASN)
    geo_reason = reason(withheld, SourceId.DBIP_LITE) if place is not None else None
    ixp_reason = reason(withheld, SourceId.IXF) if ixp is not None else None
    if ixp_reason:
        ixp = None
    geo = None
    if place is not None and not geo_reason:
        _lat, _lon, city, country = place
        geo = GeoOut(
            country=country,
            city=city,
            geo_precision="city" if city else "country",
            source_id="dbip_lite",
            note="geo_ip_not_verified",
        )
        used.add(SourceId.DBIP_LITE)
    if ixp:
        used.add(SourceId.IXF)
    card = AddressCard(
        query=query,
        matched_prefix=match.prefix if match else None,
        match_type=None if match is None else ("exact" if match.prefix == query else "covering"),
        origin_asns=[
            OriginOut(
                asn=o.asn,
                name=None if names_reason else o.name,
                name_reason_code=names_reason if o.name else None,
                peers_seen=o.n_peers,
                source_set=_routing_set(named=bool(o.name) and not names_reason),
            )
            for o in origins
        ],
        visibility=_visibility(max((o.n_peers for o in origins), default=None), peers_total),
        rov=None,
        ip_asn_source=("ixf" if ixp and ixp.member_asn is not None else "rib" if match else None),
        geo=geo,
        geo_reason_code=geo_reason,
        ixp_reason_code=ixp_reason,
        ixp=(
            IxpRef(
                id=f"ixf_{ixp.ixf_id}",
                name=ixp.name,
                lan_prefix=ixp.lan_prefix,
                member_asn=ixp.member_asn,
                is_route_server=ixp.is_route_server,
            )
            if ixp
            else None
        ),
        source_set=source_set(used),
    )
    return card, used


def _visibility(seen: int | None, total: int | None) -> Visibility:
    return Visibility(
        peers_seen=seen,
        peers_total=total,
        reason_code=None if total is not None else ReasonCode.DATA_REBUILDING,
    )
