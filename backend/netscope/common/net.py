"""Разбор IP-адресов и префиксов — одно правило для всех модулей.

``ipaddress`` принимает IPv6 с зоной (``fe80::1%eth0`` — так адрес печатает ``ifconfig``),
а типы ``inet`` и ``cidr`` PostgreSQL — нет: такой ввод дошёл бы до БД ошибкой. Зона имеет
смысл только внутри одного узла, поэтому адрес с ней — не адрес в интернете.
"""

import ipaddress

type IpAddress = ipaddress.IPv4Address | ipaddress.IPv6Address
type IpNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network


def parse_ip(value: str) -> IpAddress:
    """IP-адрес без зоны.

    Raises:
        ValueError: не адрес или адрес с зоной.
    """
    _reject_scope(value)
    return ipaddress.ip_address(value)


def parse_network(value: str) -> IpNetwork:
    """Префикс ``адрес/длина``; биты хоста обнуляются.

    Raises:
        ValueError: не префикс или адрес с зоной.
    """
    _reject_scope(value)
    return ipaddress.ip_network(value, strict=False)


def _reject_scope(value: str) -> None:
    if "%" in value:
        raise ValueError(f"Адрес с зоной не поддерживается: {value!r}")
