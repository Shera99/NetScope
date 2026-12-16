"""Омнипоиск (07 §11.1, 09 §12): классификация ввода и результаты по типам.

Сейчас есть данные для типов ``asn`` (номер или имя AS — реестр iptoasn), ``ip`` и
``prefix`` (покрывающий префикс и его origin — LPM по RIB-виду). Города, страны, IXP и
организации появятся вместе с каталогом (BC2) — до тех пор их типы принимаются, но
результатов не дают. Hostname не резолвится: DNS только в ``endpoints/resolve``.
"""

import ipaddress
import re
from dataclasses import dataclass
from typing import Literal

from netscope.common.db import AsyncConn
from netscope.routing.public import (
    AsMatch,
    DataRebuildingError,
    lookup_as,
    pin_rib,
    search_as_names,
)

SearchType = Literal["asn", "ip", "prefix", "city", "country", "ixp", "org", "facility", "cable"]
SUPPORTED: frozenset[SearchType] = frozenset({"asn", "ip", "prefix"})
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
        ipaddress.ip_address(value)
        return "ip"
    except ValueError:
        pass
    if "/" in value:
        try:
            ipaddress.ip_network(value, strict=False)
            return "prefix"
        except ValueError:
            pass
    return "text"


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
    elif kind == "text" and "asn" in types:
        hits.extend(_as_hit(m) for m in await search_as_names(conn, value, limit))
    return SearchResult(hits=_limit(hits, limit), release_id=release)


async def _network_hits(
    conn: AsyncConn, value: str, kind: str, types: frozenset[SearchType]
) -> tuple[list[SearchHit], int | None]:
    """IP или префикс и покрывающий префикс RIB-вида с origin AS (LPM)."""
    target = str(ipaddress.ip_network(value, strict=False)) if kind == "prefix" else value
    try:
        rib = await pin_rib(conn)
    except DataRebuildingError:
        rib = None
    prefix: str | None = None
    origins: list[int] = []
    if rib is not None:
        lookup = await rib.paths_to(target)
        if lookup.covering_prefixes:
            prefix = max(lookup.covering_prefixes, key=lambda p: ipaddress.ip_network(p).prefixlen)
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
