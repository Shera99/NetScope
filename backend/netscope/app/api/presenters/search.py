"""Результаты омнипоиска → схема ответа ``SearchResults`` (07 §11.1)."""

from netscope.app.api.policy import NO_WITHHELD, source_set, sources_of
from netscope.app.api.policy_hits import ROUTING_SOURCES, note_withheld
from netscope.app.api.schemas.search import SearchPosition, SearchResultOut, SearchResults
from netscope.search.public import SearchResult
from netscope.sources.public import SourceId


def search_results(
    result: SearchResult, withheld: frozenset[SourceId] = NO_WITHHELD
) -> tuple[SearchResults, set[SourceId]]:
    """Найденные объекты и источники их значений: AS — iptoasn, IP и префикс — RIB-вид,
    город — GeoNames (атрибуция CC BY 4.0 обязательна рядом с результатом), кабель — каталог
    NetScope (без GeoNames его карточки нет, поэтому источники — те же, что у неё).

    Результаты отозванного набора не выдаются (``app/api/policy.py``).
    """
    hits = []
    for hit in result.hits:
        if blocked := _hit_sources(hit.type) & withheld:
            note_withheld("result_hidden", blocked)
        else:
            hits.append(hit)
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
                source_set=source_set(_hit_sources(h.type)),
            )
            for h in hits
        ]
    )
    return data, sources_of(*(r.source_set for r in data.results))


def _hit_sources(kind: str) -> frozenset[SourceId]:
    """Источники результата поиска по его типу."""
    if kind == "asn":
        return frozenset({SourceId.IPTOASN})
    if kind in ("ip", "prefix"):
        return ROUTING_SOURCES
    if kind == "city":
        return frozenset({SourceId.GEONAMES})
    if kind == "cable":
        return frozenset({SourceId.NETSCOPE_CABLES, SourceId.GEONAMES})
    return frozenset()
