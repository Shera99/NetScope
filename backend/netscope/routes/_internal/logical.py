"""Логический путь A→B: лестница подстановки S0–S4 (08 §7.2, D-27, C-10).

Путь не собирается обходом графа: показываются только наблюдаемые пути сессий
набора путей (или их суффиксы), а граф нужен лишь для S2 — найти upstream-кандидатов.

Упрощение шага 0: S3 (``NEAREST_PEER``, пути peer'ов той же страны или региона)
требует страны AS(A) и сессий; гео-справочники появятся на шаге 1. До этого
лестница — S0 → S1 → S2 → S4.
"""

from collections import Counter
from collections.abc import Iterable
from dataclasses import replace
from datetime import datetime
from typing import Protocol

from netscope.routes._internal.confidence import representativeness, route_confidence
from netscope.routes._internal.endpoints import (
    EndpointError,
    classify,
    resolve_destination,
    resolve_source,
)
from netscope.routes._internal.models import (
    METHOD,
    BasisItem,
    Endpoint,
    GeoPoint,
    PathVariant,
    RouteResult,
    Substitution,
    SubstitutionLevel,
)
from netscope.routing.public import AsInfo, PathFlag, PathLookup, PeerPath
from netscope.sources.public import SourceId

# Не больше линий, чем рисует desktop (D-18); остальные варианты отбрасываются с пометкой.
MAX_VARIANTS = 8
# Общий хвост S4 — суффикс, общий не меньше чем для этой доли peer'ов (08 §7.2).
COMMON_TAIL_THETA = 0.5
# S3 показывает не больше стольких путей peer'ов той же страны (08 §7.2, top_k) [E].
NEAREST_PEER_K = 3


class RibView(Protocol):
    """Закреплённая версия RIB-вида (``netscope.routing.public.RibReader``)."""

    dataset_version_id: int
    release_id: int | None
    data_as_of: datetime | None
    dump_times: dict[str, datetime]
    seconds_db: float

    async def paths_to(self, target: str) -> PathLookup: ...

    async def upstream_candidates(self, asn: int) -> dict[int, int]: ...

    async def is_observed_transit(self, asn: int) -> bool: ...

    async def as_registry(self, asns: Iterable[int]) -> dict[int, AsInfo]: ...


class GeoView(Protocol):
    """Страна по IP (``netscope.geo.public.GeoReader``)."""

    async def countries(self, ips: Iterable[str]) -> dict[str, str | None]: ...

    async def locate(self, ip: str) -> tuple[float, float, str | None, str | None] | None: ...


async def logical_route(
    rib: RibView,
    geo: GeoView,
    source: str,
    destination: str,
    now: datetime,
    withheld: frozenset[SourceId] = frozenset(),
) -> RouteResult:
    """Логический путь A→B (08 §7.2) с данными для API: выпуск, origin B, позиции концов.

    Позиция конечной точки — только для IP: город DB-IP Lite, «по geo-IP, не проверено»
    (S5-66); у ASN и префикса позиции нет (FR-6; префикс одного города — позже).

    ``withheld`` — отозванные наборы: подстановка по ним не выбирается (ADF §3.5 — расчёт
    только на допустимых источниках), S3 без DB-IP пропускается.
    """
    result = await _logical_route(rib, geo, source, destination, now, withheld)
    origins = {v.as_chain[-1] for v in result.variants}
    moas = result.confidence is not None and any(
        b.code == "DST_PREFIX_MOAS" for b in result.confidence.basis
    )
    return replace(
        result,
        release_id=rib.release_id,
        dump_times=dict(rib.dump_times),
        destination_origin=next(iter(origins)) if len(origins) == 1 and not moas else None,
        source_position=await _position(geo, result.source),
        destination_position=await _position(geo, result.destination),
    )


async def _position(geo: GeoView, endpoint: Endpoint | None) -> GeoPoint | None:
    """Позиция конечной точки, заданной IP-адресом (город DB-IP Lite)."""
    if endpoint is None or classify(endpoint.requested).kind != "ip":
        return None
    found = await geo.locate(classify(endpoint.requested).value)
    if found is None:
        return None
    lat, lon, city, country = found
    return GeoPoint(lat=lat, lon=lon, city=city, country_code=country)


async def _logical_route(
    rib: RibView,
    geo: GeoView,
    source: str,
    destination: str,
    now: datetime,
    withheld: frozenset[SourceId],
) -> RouteResult:
    """Лестница подстановки S0–S4 по закреплённой версии RIB-вида (``logical_route``, 08 §7.2)."""
    try:
        dst = resolve_destination(destination)
        src = await resolve_source(rib, source)
    except EndpointError as exc:
        return replace(_unavailable(rib, None, None, exc.code, str(exc)), candidates=exc.candidates)
    if src.asn is None:  # resolve_source всегда даёт AS; проверка — для типов
        return _unavailable(rib, src, None, "VALIDATION_ERROR", "Точка A не разрешена в AS")

    lookup = await rib.paths_to(dst.effective)
    if not lookup.covering_prefixes:
        return _unavailable(rib, src, dst, "TARGET_NOT_IN_RIB", f"{dst.effective} нет в RIB")
    pfx_b = lookup.covering_prefixes[0]
    dst = Endpoint(dst.requested, pfx_b, dst.resolution_method)
    rows = lookup.paths
    origins_b = {p.asns[-1] for p in rows if p.prefix == pfx_b}
    moas = len(origins_b) > 1
    a = src.asn

    if a in origins_b:  # A и B в одной AS: межсетевого пути нет
        # Путь не наблюдался (support = 0), но origin префикса известен от этих сессий.
        seen = {(p.collector, p.peer_asn) for p in rows if p.prefix == pfx_b and p.asns[-1] == a}
        variant = PathVariant(
            as_chain=(a,), prefix=pfx_b, support=0, vantages=(), peers=tuple(sorted(seen))
        )
        return await _ready(
            rib,
            src,
            dst,
            SubstitutionLevel.S0,
            [variant],
            moas,
            now,
            substitution=None,
            extra=[BasisItem("CAVEAT_SAME_AS_ENDPOINTS", "info")],
        )

    s0 = [(p, _dedup(p.asns)) for p in rows if p.peer_asn == a]
    if s0:
        return await _ready(
            rib,
            src,
            dst,
            SubstitutionLevel.S0,
            _variants(s0),
            moas,
            now,
            substitution=Substitution(SubstitutionLevel.S0, METHOD[SubstitutionLevel.S0], a, (a,)),
            extra=[BasisItem("CAVEAT_HOT_POTATO", "info")],
        )

    s1 = [(p, suffix) for p in rows if (suffix := _suffix_from(p.asns, a)) is not None]
    if s1:
        variants = _variants(s1)
        extra = [BasisItem("CAVEAT_HOT_POTATO", "info")]
        if len(variants) > 1:  # разные роутеры AS(A) выбирают разные пути
            extra.append(BasisItem("CAVEAT_REGIONAL_POLICY", "info"))
        via = tuple(sorted({p.peer_asn for p, _ in s1}))
        return await _ready(
            rib,
            src,
            dst,
            SubstitutionLevel.S1,
            variants,
            moas,
            now,
            substitution=Substitution(SubstitutionLevel.S1, METHOD[SubstitutionLevel.S1], a, via),
            extra=extra,
        )

    if not await rib.is_observed_transit(a):  # наблюдаемый stub → пути upstream-кандидатов
        s2_variants: list[PathVariant] = []
        via_u: list[int] = []
        for u in await rib.upstream_candidates(a):
            u_rows = [(p, _dedup(p.asns)) for p in rows if p.peer_asn == u] or [
                (p, sfx) for p in rows if (sfx := _suffix_from(p.asns, u)) is not None
            ]
            if u_rows:
                via_u.append(u)
                s2_variants.extend(_variants(u_rows, attachment=(a, u)))
        if s2_variants:
            banner = (
                f"Показаны пути upstream-кандидатов AS{', AS'.join(map(str, via_u))}; "
                "A использует один из них, выбор не наблюдался"
                if len(via_u) > 1
                else f"Показан путь upstream-кандидата AS{via_u[0]}; "
                "присоединение A→U не наблюдалось"
            )
            return await _ready(
                rib,
                src,
                dst,
                SubstitutionLevel.S2,
                s2_variants,
                moas,
                now,
                substitution=Substitution(
                    SubstitutionLevel.S2, METHOD[SubstitutionLevel.S2], a, tuple(via_u), banner
                ),
                extra=[BasisItem("CAVEAT_HOT_POTATO", "info")],
            )

    country_a, country_source = await _country_of_source(rib, geo, src, withheld)
    # S3: пути сессий той же страны (страна сессии — по гео её IP, FR-6).
    if country_a and country_source:
        peer_cc = await geo.countries({p.peer_ip for p in rows})
        near = [(p, _dedup(p.asns)) for p in rows if peer_cc.get(p.peer_ip) == country_a]
        if near:
            # Предки выбора: страна сессий — всегда DB-IP, страна A — DB-IP или iptoasn.
            selected_by = frozenset({SourceId.DBIP_LITE, country_source})
            s3_variants = [
                replace(v, selected_by=selected_by) for v in _variants(near)[:NEAREST_PEER_K]
            ]
            shown = {v.as_chain for v in s3_variants}
            via = tuple(sorted({p.peer_asn for p, chain in near if chain in shown}))
            banner = (
                f"Показан путь из сети той же страны ({country_a}): "
                f"AS{', AS'.join(map(str, via))}, не из A"
            )
            return await _ready(
                rib,
                src,
                dst,
                SubstitutionLevel.S3,
                s3_variants,
                moas,
                now,
                substitution=Substitution(
                    SubstitutionLevel.S3, METHOD[SubstitutionLevel.S3], a, via, banner
                ),
            )

    tail, support = common_tail([_dedup(p.asns) for p in rows], COMMON_TAIL_THETA)
    if tail:
        # Происхождение хвоста — сессии, чей путь к B на нём заканчивается.
        peers = tuple(
            sorted(
                {(p.collector, p.peer_asn) for p in rows if _dedup(p.asns)[-len(tail) :] == tail}
            )
        )
        variant = PathVariant(
            as_chain=tail, prefix=pfx_b, support=support, vantages=(), peers=peers
        )
        banner = "Показан только общий хвост путей к B; путь из A не утверждается"
        return await _ready(
            rib,
            src,
            dst,
            SubstitutionLevel.S4,
            [variant],
            moas,
            now,
            substitution=Substitution(
                SubstitutionLevel.S4, METHOD[SubstitutionLevel.S4], a, (), banner
            ),
        )
    return _unavailable(
        rib, src, dst, "NO_VANTAGE_FOR_SUBSTITUTION", "pfx(B) в RIB есть, но S0–S4 пути не дали"
    )


async def _country_of_source(
    rib: RibView, geo: GeoView, src: Endpoint, withheld: frozenset[SourceId]
) -> tuple[str | None, SourceId | None]:
    """Страна точки A для S3 и её источник: гео IP (DB-IP), иначе регистрация AS (iptoasn).

    Страна сессий — только DB-IP, поэтому без него S3 невозможна; отозванный iptoasn лишь
    убирает запасной вариант.
    """
    if SourceId.DBIP_LITE in withheld:
        return None, None
    if src.address:
        country = (await geo.countries([src.address])).get(src.address)
        if country:
            return country, SourceId.DBIP_LITE
    if src.asn is None or SourceId.IPTOASN in withheld:
        return None, None
    info = (await rib.as_registry([src.asn])).get(src.asn)
    return (info.registration_cc, SourceId.IPTOASN) if info else (None, None)


def common_tail(chains: list[tuple[int, ...]], theta: float) -> tuple[tuple[int, ...], int]:
    """Самый длинный суффикс путей, общий не меньше чем для доли ``theta`` peer'ов.

    Returns:
        Хвост и число путей, где он встречается; пустой хвост — общего нет.
    """
    tail: tuple[int, ...] = ()
    support = 0
    if not chains:
        return tail, support
    k = 1
    while True:
        counts = Counter(ch[-k:] for ch in chains if len(ch) >= k)
        if not counts:
            break
        candidate, n = counts.most_common(1)[0]
        if n / len(chains) < theta or (k > 1 and candidate[1:] != tail):
            break
        tail, support = candidate, n
        k += 1
    return tail, support


def _dedup(asns: tuple[int, ...]) -> tuple[int, ...]:
    """Проекция ``as_chain_dedup``: без подряд идущих повторов (prepending)."""
    out: list[int] = []
    for asn in asns:
        if not out or out[-1] != asn:
            out.append(asn)
    return tuple(out)


def _suffix_from(asns: tuple[int, ...], asn: int) -> tuple[int, ...] | None:
    """Суффикс пути от ``asn``, если она стоит в нём транзитом (не первой и не последней)."""
    chain = _dedup(asns)
    if asn in chain[1:-1]:
        return chain[chain.index(asn) :]
    return None


def _variants(
    items: Iterable[tuple[PeerPath, tuple[int, ...]]], attachment: tuple[int, int] | None = None
) -> list[PathVariant]:
    """Группирует одинаковые цепочки; ранг — число peer'ов, затем длина (08 §3.5, ``rank``)."""
    groups: dict[tuple[int, ...], list[PeerPath]] = {}
    for path, chain in items:
        groups.setdefault(chain, []).append(path)
    variants = [
        PathVariant(
            as_chain=chain,
            prefix=max(paths, key=lambda p: int(p.prefix.rsplit("/", 1)[1])).prefix,
            support=len(paths),
            vantages=tuple(sorted(f"{p.collector}/AS{p.peer_asn}" for p in paths)),
            attachment=attachment,
            as_set_present=any(p.as_set for p in paths),
            poisoning_suspect=any(p.flags & PathFlag.POISONING_SUSPECT for p in paths),
            prepending_removed=any(p.flags & PathFlag.PREPENDING_REMOVED for p in paths),
            peers=tuple(sorted({(p.collector, p.peer_asn) for p in paths})),
        )
        for chain, paths in groups.items()
    ]
    variants.sort(key=lambda v: (-v.support, len(v.as_chain), v.as_chain))
    return variants


async def _ready(
    rib: RibView,
    src: Endpoint,
    dst: Endpoint,
    level: SubstitutionLevel,
    variants: list[PathVariant],
    moas: bool,
    now: datetime,
    substitution: Substitution | None,
    extra: list[BasisItem] | None = None,
) -> RouteResult:
    """Готовый маршрут: варианты (не больше MAX_VARIANTS), confidence, репрезентативность.

    Оговорка о региональной политике (08 §3.5) — на любом уровне: путь виден с одной сессии,
    а из других регионов AS может отдавать трафик иначе. У S1 — только при разных суффиксах
    (её ставит сам уровень); у точек в одной AS межсетевого пути нет — оговорки нет.
    """
    basis = list(extra or [])
    codes = {b.code for b in basis}
    if level is not SubstitutionLevel.S1 and "CAVEAT_SAME_AS_ENDPOINTS" not in codes:
        basis.append(BasisItem("CAVEAT_REGIONAL_POLICY", "info"))
    message = None
    if len(variants) > MAX_VARIANTS:
        message = f"Показано {MAX_VARIANTS} вариантов из {len(variants)}"
        variants = variants[:MAX_VARIANTS]
    if any(v.poisoning_suspect for v in variants):
        basis.append(BasisItem("POISONING_SUSPECT", "info"))
    confidence = route_confidence(level, variants, moas, rib.data_as_of, now, basis)
    asns = {a for v in variants for a in (*v.as_chain, *(v.attachment or ()))}
    if src.asn is not None:
        asns.add(src.asn)
    registry = await rib.as_registry(asns)
    names = {a: i.name for a, i in registry.items() if i.name}
    countries = {a: i.registration_cc for a, i in registry.items() if i.registration_cc}
    return RouteResult(
        as_names=names,
        as_countries=countries,
        status="ready",
        source=src,
        destination=dst,
        dataset_version_id=rib.dataset_version_id,
        data_as_of=rib.data_as_of,
        message=message,
        substitution=substitution,
        variants=tuple(variants),
        confidence=confidence,
        representativeness=representativeness(level, src.asn or 0),
        seconds_db=rib.seconds_db,
    )


def _unavailable(
    rib: RibView, src: Endpoint | None, dst: Endpoint | None, code: str, message: str
) -> RouteResult:
    """Элемент ``unavailable`` с reason_code каталога 07."""
    return RouteResult(
        status="unavailable",
        source=src,
        destination=dst,
        dataset_version_id=rib.dataset_version_id,
        data_as_of=rib.data_as_of,
        reason_code=code,
        message=message,
        seconds_db=rib.seconds_db,
    )
