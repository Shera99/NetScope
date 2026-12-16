"""Публичный интерфейс ``netscope.catalog`` (BC2).

- ``replace_geonames`` — загрузка версии GeoNames: страны и города (пакетная запись);
- ``search_cities`` — поиск городов по имени, латиницей и по-русски (путь чтения API,
  ``AsyncConnection`` от вызывающего; 07 §11.1, D-23);
- ``iter_city_points`` — города для слоя карты (сборка класса тайлов ``open``);
- IXP из экспортов IX-F allowlist: ``replace_export_ixps`` и ``prune_exports`` (запись),
  ``ixp_for_address`` (карточка IP), ``route_server_asns`` (санитизация путей),
  ``iter_ixp_points`` и ``ixp_fingerprint`` (слой ``ixf``).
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
from netscope.catalog._internal.ixp import (
    IxpLoadReport,
    IxpMatch,
    IxpPoint,
    IxpRecord,
    iter_ixp_points,
    ixp_dataset_versions,
    ixp_fingerprint,
    ixp_for_address,
    loaded_exports,
    prune_exports,
    replace_export_ixps,
    route_server_asns,
)

__all__ = [
    "CatalogReport",
    "CityMatch",
    "CityPoint",
    "CityRow",
    "CityTier",
    "CountryRow",
    "IxpLoadReport",
    "IxpMatch",
    "IxpPoint",
    "IxpRecord",
    "iter_city_points",
    "iter_ixp_points",
    "ixp_dataset_versions",
    "ixp_fingerprint",
    "ixp_for_address",
    "loaded_exports",
    "prune_exports",
    "replace_export_ixps",
    "replace_geonames",
    "route_server_asns",
    "search_cities",
]
