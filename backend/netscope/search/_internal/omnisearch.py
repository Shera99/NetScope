"""Омнипоиск (07 §11.1, 09 §12): классификация ввода и результаты по типам.

Есть данные для типов ``asn`` (номер или имя AS — реестр iptoasn), ``ip`` и ``prefix``
(покрывающий префикс и его origin — LPM по RIB-виду), ``cable`` (подводные кабели каталога
NetScope по названию) и ``city`` (города GeoNames из каталога, латиницей и по-русски,
D-23). Страны, IXP и организации появятся вместе с их
данными — до тех пор их типы принимаются, но результатов не дают. Hostname не резолвится:
DNS только в ``endpoints/resolve``.
"""

import re
from dataclasses import dataclass
from typing import Literal

from netscope.catalog.public import CableMatch, CityMatch, search_cables, search_cities
from netscope.common.db import AsyncConn
from netscope.common.net import parse_ip, parse_network
from netscope.routing.public import (
    AsMatch,
    DataRebuildingError,
    lookup_as,
    pin_rib,
    search_as_names,
)

SearchType = Literal["asn", "ip", "prefix", "city", "country", "ixp", "org", "facility", "cable"]
SUPPORTED: frozenset[SearchType] = frozenset({"asn", "ip", "prefix", "city", "cable"})
MAX_ASN = 4_294_967_295
_ASN = re.compile(r"^(?:as\s*)?(\d{1,10})$", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class SearchHit:
    """Результат поиска: тип, идентификатор, подписи и близость к запросу."""

    type: SearchType
    id: str
    label: str
    sublabel: str | None
    score: float
    pos: tuple[float, float] | None = None  # (lon, lat) — у городов: карта перемещается к ним


@dataclass(frozen=True, slots=True)
class SearchResult:
    """Результаты и выпуск данных, по которому считались IP и префиксы."""

    hits: list[SearchHit]
    release_id: int | None


def classify(query: str) -> Literal["asn", "ip", "prefix", "text"]:
    """Что ввёл пользователь: номер AS, IP-адрес, префикс или текст."""
    value = query.strip()
    if _ASN.match(value):
        return "asn"
    try:
        parse_ip(value)
        return "ip"
    except ValueError:
        pass
    if "/" in value:
        try:
            parse_network(value)
            return "prefix"
        except ValueError:
            pass
    return "text"


def _city_hit(city: CityMatch) -> SearchHit:
    """Город: русское имя — в подписи, если оно есть; id — ``gn_<geonameid>`` (07 §11.1)."""
    sublabel = " · ".join(x for x in (city.name_ru, city.country_name) if x)
    return SearchHit(
        "city", f"gn_{city.geonameid}", city.name, sublabel, city.score, (city.lon, city.lat)
    )


def _cable_hit(cable: CableMatch) -> SearchHit:
    """Кабель: id — как в ``/v1/cables/{cable_id}``; уточнение — год и главные владельцы."""
    year = str(cable.rfs_year) if cable.rfs_year else None
    sublabel = " · ".join(x for x in (year, ", ".join(cable.owners[:3])) if x) or None
    return SearchHit("cable", cable.cable_id, cable.name, sublabel, cable.score)


def _as_hit(match: AsMatch) -> SearchHit:
    sublabel = " · ".join(x for x in (match.name, match.registration_cc) if x) or None
    return SearchHit("asn", str(match.asn), f"AS{match.asn}", sublabel, match.score)


async def search(
    conn: AsyncConn, query: str, types: frozenset[SearchType], limit: int
) -> SearchResult:
    """Результаты по запросу ``query`` для типов ``types``, не больше ``limit`` на тип.

    Соединение даёт вызывающий (ADF R5).
    """
    kind = classify(query)
    value = query.strip()
    hits: list[SearchHit] = []
    release: int | None = None
    if kind == "asn" and "asn" in types:
        number = _ASN.match(value)
        asn = int(number.group(1)) if number else -1
        if 0 < asn <= MAX_ASN:
            hits.extend(_as_hit(m) for m in await lookup_as(conn, [asn]))
    elif kind in ("ip", "prefix") and types & {"ip", "prefix"}:
        hits_ip, release = await _network_hits(conn, value, kind, types)
        hits.extend(hits_ip)
    elif kind == "text":
        # Сначала сети (их можно указать как A или B), затем кабели и города — каждая группа по
        # близости. Оценки разных типов несравнимы (у AS — близость ко всему имени), поэтому
        # группы между собой не смешиваются.
        if "asn" in types:
            hits.extend(_as_hit(m) for m in await search_as_names(conn, value, limit))
        if "cable" in types:
            hits.extend(_cable_hit(c) for c in await search_cables(conn, value, limit))
        if "city" in types:
            hits.extend(_city_hit(c) for c in await search_cities(conn, value, limit))
    return SearchResult(hits=_limit(hits, limit), release_id=release)


async def _network_hits(
    conn: AsyncConn, value: str, kind: str, types: frozenset[SearchType]
) -> tuple[list[SearchHit], int | None]:
    """IP или префикс и покрывающий префикс RIB-вида с origin AS (LPM)."""
    target = str(parse_network(value)) if kind == "prefix" else value
    try:
        rib = await pin_rib(conn)
    except DataRebuildingError:
        rib = None
    prefix: str | None = None
    origins: list[int] = []
    if rib is not None:
        lookup = await rib.paths_to(target)
        if lookup.covering_prefixes:
            prefix = max(lookup.covering_prefixes, key=lambda p: parse_network(p).prefixlen)
            origins = sorted({p.asns[-1] for p in lookup.paths if p.prefix == prefix and p.asns})
    origin_text = ", ".join(f"AS{a}" for a in origins)
    hits: list[SearchHit] = []
    if kind == "ip" and "ip" in types:
        ip_sub = (
            f"{prefix} · origin {origin_text}" if prefix and origins else "not in the routing table"
        )
        hits.append(SearchHit("ip", target, target, ip_sub, 1.0))
    if prefix and "prefix" in types:
        prefix_sub = f"origin {origin_text}" if origins else None
        hits.append(
            SearchHit("prefix", prefix, prefix, prefix_sub, 1.0 if kind == "prefix" else 0.9)
        )
    return hits, rib.release_id if rib is not None else None


def _limit(hits: list[SearchHit], limit: int) -> list[SearchHit]:
    """Не больше ``limit`` результатов каждого типа, порядок сохраняется."""
    seen: dict[str, int] = {}
    out = []
    for hit in hits:
        seen[hit.type] = seen.get(hit.type, 0) + 1
        if seen[hit.type] <= limit:
            out.append(hit)
    return out
