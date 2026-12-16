"""Результаты омнипоиска → схема ответа ``SearchResults`` (07 §11.1)."""

from netscope.app.api.policy import NO_WITHHELD, ROUTING_SOURCES
from netscope.app.api.schemas.search import SearchPosition, SearchResultOut, SearchResults
from netscope.search.public import SearchResult
from netscope.sources.public import SourceId


def search_results(
    result: SearchResult, withheld: frozenset[SourceId] = NO_WITHHELD
) -> tuple[SearchResults, set[SourceId]]:
    """Найденные объекты и источники их значений: AS — iptoasn, IP и префикс — RIB-вид,
    город — GeoNames (атрибуция CC BY 4.0 обязательна рядом с результатом).

    Результаты отозванного набора не выдаются (``app/api/policy.py``).
    """
    hits = [h for h in result.hits if not _hit_sources(h.type) & withheld]
    used: set[SourceId] = set()
    if any(h.type == "asn" for h in hits):
        used.add(SourceId.IPTOASN)
    if any(h.type in ("ip", "prefix") for h in hits):
        used.update({SourceId.RIPE_RIS, SourceId.ROUTEVIEWS})
    if any(h.type == "city" for h in hits):
        used.add(SourceId.GEONAMES)
    data = SearchResults(
        results=[
            SearchResultOut(
                type=h.type,
                id=h.id,
                label=h.label,
                sublabel=h.sublabel,
                score=h.score,
                links={},
                pos=SearchPosition(lon=h.pos[0], lat=h.pos[1]) if h.pos else None,
            )
            for h in hits
        ]
    )
    return data, used


def _hit_sources(kind: str) -> frozenset[SourceId]:
    """Источники результата поиска по его типу."""
    if kind == "asn":
        return frozenset({SourceId.IPTOASN})
    if kind in ("ip", "prefix"):
        return ROUTING_SOURCES
    if kind == "city":
        return frozenset({SourceId.GEONAMES})
    return frozenset()
