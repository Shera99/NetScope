"""Публичный интерфейс ``netscope.catalog`` (BC2).

- ``replace_geonames`` — загрузка версии GeoNames: страны и города (пакетная запись);
- ``search_cities`` — поиск городов по имени, латиницей и по-русски (путь чтения API,
  ``AsyncConnection`` от вызывающего; 07 §11.1, D-23);
- ``iter_city_points`` — города для слоя карты (сборка класса тайлов ``open``);
- IXP из экспортов IX-F allowlist: ``replace_export_ixps`` и ``prune_exports`` (запись),
  ``ixp_for_address`` (карточка IP), ``route_server_asns`` (санитизация путей),
  ``iter_ixp_points`` и ``ixp_fingerprint`` (слой ``ixf``);
- слой OSM (ЦОД, станции высадки): ``replace_osm_telecom``, ``iter_osm_telecom``;
- подводные кабели (свой каталог): ``load_cables`` (запись), ``cable_by_id`` (карточка),
  ``search_cables`` (поиск по названию),
  ``iter_cable_lines`` и ``iter_landing_points`` (слой ``cables``).
"""

from netscope.catalog._internal.cables import (
    Cable,
    CableDataError,
    CableLine,
    CableLoadReport,
    CableMatch,
    LandingPoint,
    cable_by_id,
    iter_cable_lines,
    iter_landing_points,
    load_cables,
    search_cables,
)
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
from netscope.catalog._internal.osm_telecom import (
    OsmTelecomObject,
    iter_osm_telecom,
    replace_osm_telecom,
)

__all__ = [
    "Cable",
    "CableDataError",
    "CableLine",
    "CableLoadReport",
    "CableMatch",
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
    "LandingPoint",
    "OsmTelecomObject",
    "cable_by_id",
    "iter_cable_lines",
    "iter_city_points",
    "iter_ixp_points",
    "iter_landing_points",
    "iter_osm_telecom",
    "ixp_dataset_versions",
    "ixp_fingerprint",
    "ixp_for_address",
    "load_cables",
    "loaded_exports",
    "prune_exports",
    "replace_export_ixps",
    "replace_geonames",
    "replace_osm_telecom",
    "route_server_asns",
    "search_cables",
    "search_cities",
]
