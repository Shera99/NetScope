"""Результаты омнипоиска → схема ответа ``SearchResults`` (07 §11.1)."""

from netscope.app.api.schemas.search import SearchResultOut, SearchResults
from netscope.search.public import SearchResult
from netscope.sources.public import SourceId


def search_results(result: SearchResult) -> tuple[SearchResults, set[SourceId]]:
    """Найденные объекты и источники их значений: AS — iptoasn, IP и префикс — RIB-вид."""
    used: set[SourceId] = set()
    if any(h.type == "asn" for h in result.hits):
        used.add(SourceId.IPTOASN)
    if any(h.type in ("ip", "prefix") for h in result.hits):
        used.update({SourceId.RIPE_RIS, SourceId.ROUTEVIEWS})
    data = SearchResults(
        results=[
            SearchResultOut(
                type=h.type, id=h.id, label=h.label, sublabel=h.sublabel, score=h.score, links={}
            )
            for h in result.hits
        ]
    )
    return data, used
