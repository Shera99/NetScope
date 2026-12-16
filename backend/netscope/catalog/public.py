"""Публичный интерфейс ``netscope.catalog`` (BC2).

- ``replace_geonames`` — загрузка версии GeoNames: страны и города (пакетная запись);
- ``search_cities`` — поиск городов по имени, латиницей и по-русски (путь чтения API,
  ``AsyncConnection`` от вызывающего; 07 §11.1, D-23);
- ``iter_city_points`` — города для слоя карты (сборка класса тайлов ``open``).
"""

from netscope.catalog._internal.geonames import (
    CatalogReport,
    CityMatch,
    CityPoint,
    CityRow,
    CityTier,
    CountryRow,
    iter_city_points,
    replace_geonames,
    search_cities,
)

__all__ = [
    "CatalogReport",
    "CityMatch",
    "CityPoint",
    "CityRow",
    "CityTier",
    "CountryRow",
    "iter_city_points",
    "replace_geonames",
    "search_cities",
]
