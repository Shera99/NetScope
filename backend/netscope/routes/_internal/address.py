"""Сценарий карточки префикса и IP (07 §11.4): что известно об адресе по данным атласа.

Собирает значения из модулей-владельцев: покрывающий префикс и origin (``routing``, LPM по
``prefix_origin``), знаменатель видимости и выпуск (``routing``), IXP, чей LAN покрывает
адрес (``catalog``, IX-F), место по geo-IP (``geo``, DB-IP). Карточка — сведения о конечной
точке маршрута, поэтому сценарий живёт в ``routes`` (05 §4.3: routes → routing, catalog, geo).
"""

from dataclasses import dataclass

from netscope.catalog.public import IxpMatch, ixp_for_address
from netscope.common.db import AsyncConn
from netscope.geo.public import GeoReader
from netscope.routing.public import PrefixMatch, current_release, lpm, path_set_size
from netscope.sources.public import SourceId, data_version

# Справочники, от которых зависит карточка, кроме выпуска RIB-вида (ETag).
ADDRESS_REFERENCES = (SourceId.IPTOASN, SourceId.DBIP_LITE, SourceId.IXF)


@dataclass(frozen=True, slots=True)
class AddressInfo:
    """Сведения об адресе или префиксе для карточки."""

    query: str
    match: PrefixMatch | None  # самый специфичный покрывающий префикс; None — вне RIB
    peers_total: int | None  # сессий в наборе путей (знаменатель видимости)
    release_id: int | None  # выпуск данных (meta.dataset_version)
    ixp: IxpMatch | None  # только для IP
    place: tuple[float, float, str | None, str | None] | None  # (lat, lon, город, страна)
    version: str  # отпечаток данных для ETag: выпуск, справочники, IXP адреса


async def address_info(conn: AsyncConn, query: str, *, is_ip: bool) -> AddressInfo:
    """Карточка префикса или IP: LPM и origin, видимость, IXP и место (только для IP)."""
    # Версия — раньше значений: подмена справочника между запросами даст лишнюю ревалидацию,
    # а не старое значение под новым ETag.
    version = await data_version(conn, ADDRESS_REFERENCES)
    match = await lpm(conn, query)
    ixp = await ixp_for_address(conn, query) if is_ip else None
    return AddressInfo(
        query=query,
        match=match,
        peers_total=await path_set_size(conn),
        release_id=await current_release(conn),
        ixp=ixp,
        place=await GeoReader(conn).locate(query) if is_ip else None,
        # Экспорт IX-F подменяет снимок своих IXP: IXP адреса входит в отпечаток целиком.
        version=f"{version}|{ixp!r}",
    )
