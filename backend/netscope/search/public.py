"""Публичный интерфейс модуля search (BC9): омнипоиск для ``GET /v1/search``."""

from netscope.search._internal.omnisearch import (
    SUPPORTED,
    SearchHit,
    SearchResult,
    SearchType,
    classify,
    search,
)

__all__ = ["SUPPORTED", "SearchHit", "SearchResult", "SearchType", "classify", "search"]
