"""Разрешение конечных точек логического пути (08 §6, D-27).

Шаг 0 поддерживает IP, префикс и ASN для точки A и IP или префикс для точки B.
Hostname (DNS через egress-политику, FR-7) и ASN как точка B (выбор префикса
origin-AS) — шаг 1.
"""

import ipaddress
import re
from dataclasses import dataclass
from typing import Literal, Protocol

from netscope.routes._internal.models import Endpoint
from netscope.routing.public import PathLookup

InputType = Literal["ip", "prefix", "asn", "hostname", "place"]

_ASN = re.compile(r"^(?:AS)?(\d+)$", re.IGNORECASE)  # длина — проверкой диапазона
_HOSTNAME = re.compile(
    r"^(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}\.?$", re.I
)
_MAX_ASN = 4_294_967_295


class EndpointError(ValueError):
    """Конечную точку нельзя разрешить; ``code`` — reason_code каталога 07."""

    def __init__(self, code: str, message: str, candidates: tuple[int, ...] = ()) -> None:
        super().__init__(message)
        self.code = code
        self.candidates = candidates


class PathSource(Protocol):
    """Источник путей к адресу — закреплённая версия RIB-вида."""

    async def paths_to(self, target: str) -> PathLookup: ...


@dataclass(frozen=True, slots=True)
class Classified:
    """Тип ввода и нормализованное значение."""

    kind: InputType
    value: str


def classify(raw: str) -> Classified:
    """Определяет тип ввода: ip, prefix, asn, hostname или place (город, страна).

    Raises:
        EndpointError: пустой ввод или ASN вне диапазона (``VALIDATION_ERROR``).
    """
    value = raw.strip()
    if not value:
        raise EndpointError("VALIDATION_ERROR", "Пустая конечная точка")
    if m := _ASN.fullmatch(value):
        asn = int(m.group(1))
        if not 0 < asn <= _MAX_ASN:
            raise EndpointError("VALIDATION_ERROR", f"ASN вне диапазона: {value}")
        return Classified("asn", str(asn))
    try:
        if "/" in value:
            return Classified("prefix", str(ipaddress.ip_network(value, strict=False)))
        return Classified("ip", str(ipaddress.ip_address(value)))
    except ValueError:
        pass
    if _HOSTNAME.fullmatch(value):
        return Classified("hostname", value.rstrip(".").lower())
    return Classified("place", value)


async def resolve_source(rib: PathSource, raw: str) -> Endpoint:
    """Точка A: ASN как есть, IP или префикс → origin AS по LPM своей RIB.

    Raises:
        EndpointError: адрес не маршрутизируется (``TARGET_NOT_IN_RIB``), у префикса
            несколько origin AS (``ENDPOINT_AMBIGUOUS``), город или страна
            (``ENDPOINT_NEEDS_NETWORK_CHOICE``), hostname (пока не поддержан).
    """
    c = classify(raw)
    if c.kind == "asn":
        return Endpoint(
            requested=raw, effective=f"AS{c.value}", resolution_method="asn", asn=int(c.value)
        )
    _reject_unsupported(c)
    lookup = await rib.paths_to(c.value)
    if not lookup.covering_prefixes:
        raise EndpointError("TARGET_NOT_IN_RIB", f"{c.value} не покрыт ни одним префиксом RIB")
    prefix = lookup.covering_prefixes[0]
    origins = sorted({p.asns[-1] for p in lookup.paths if p.prefix == prefix})
    if len(origins) > 1:
        raise EndpointError(
            "ENDPOINT_AMBIGUOUS",
            f"У {prefix} несколько origin AS (MOAS): выберите одну из "
            + ", ".join(f"AS{a}" for a in origins),
            candidates=tuple(origins),
        )
    address = c.value if c.kind == "ip" else str(ipaddress.ip_network(c.value).network_address)
    return Endpoint(
        requested=raw,
        effective=f"AS{origins[0]}",
        resolution_method="lpm",
        asn=origins[0],
        address=address,
    )


def resolve_destination(raw: str) -> Endpoint:
    """Точка B: IP или префикс; покрывающие префиксы ищутся при построении пути.

    Raises:
        EndpointError: ASN, hostname, город или страна (на шаге 0 не поддержаны).
    """
    c = classify(raw)
    if c.kind == "asn":
        raise EndpointError(
            "VALIDATION_ERROR",
            "Точка B как ASN (выбор префикса origin-AS) — шаг 1; укажите IP или префикс",
        )
    _reject_unsupported(c)
    return Endpoint(requested=raw, effective=c.value, resolution_method="lpm")


def _reject_unsupported(c: Classified) -> None:
    if c.kind == "hostname":
        raise EndpointError(
            "VALIDATION_ERROR",
            "Hostname (резолв через egress-политику) — шаг 1; укажите IP, префикс или ASN",
        )
    if c.kind == "place":
        raise EndpointError(
            "ENDPOINT_NEEDS_NETWORK_CHOICE", f"«{c.value}» — не сеть: укажите IP, префикс или ASN"
        )
