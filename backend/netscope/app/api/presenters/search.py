"""Результаты омнипоиска → схема ответа ``SearchResults`` (07 §11.1)."""

from netscope.app.api.schemas.search import SearchPosition, SearchResultOut, SearchResults
from netscope.search.public import SearchResult
from netscope.sources.public import SourceId


def search_results(result: SearchResult) -> tuple[SearchResults, set[SourceId]]:
    """Найденные объекты и источники их значений: AS — iptoasn, IP и префикс — RIB-вид,
    город — GeoNames (атрибуция CC BY 4.0 обязательна рядом с результатом)."""
    used: set[SourceId] = set()
    if any(h.type == "asn" for h in result.hits):
        used.add(SourceId.IPTOASN)
    if any(h.type in ("ip", "prefix") for h in result.hits):
        used.update({SourceId.RIPE_RIS, SourceId.ROUTEVIEWS})
    if any(h.type == "city" for h in result.hits):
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
            for h in result.hits
        ]
    )
    return data, used
