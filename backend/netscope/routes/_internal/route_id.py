"""Идентификатор маршрута ``route_id`` (07 §3.2, 08 §3.3, S5-47).

Логический элемент — ``r1.<base64url(канонический spec + ключ элемента)>.<release_id>``.
Идентификатор обратим: хранилища спецификаций нет, маршрут по нему пересчитывается.
Формат — правило движка маршрутов, поэтому живёт в модуле ``routes``, а не в HTTP-слое.

- spec: точки A и B в канонической форме (ASN — ``AS<n>``, IP и префикс — нормализованные),
  ``k = lo`` (logical_observed), ``at = latest``, ``v = auto``; JSON с отсортированными
  ключами без пробелов, base64url без ``=``;
- ключ элемента — какой из вариантов RouteSet: peer (``p:<коллектор>:<ASN>``), upstream-
  кандидат S2 (``u:<ASN>:<peer>``) или общий хвост S4 (``t``).
"""

import base64
import binascii
import json
from dataclasses import dataclass
from datetime import datetime

from netscope.routes._internal.endpoints import classify
from netscope.routes._internal.models import PathVariant, RouteResult, SubstitutionLevel

ROUTE_ID_VERSION = "r1"


class RouteIdError(ValueError):
    """Идентификатор не разбирается: формат, base64 или spec."""


@dataclass(frozen=True, slots=True)
class RouteSpec:
    """Что закодировано в ``route_id``: пара A→B, ключ элемента и выпуск данных."""

    a: str
    b: str
    element: str
    release_id: int | None


def canonical_endpoint(raw: str) -> str:
    """Каноническая форма точки для spec: ``AS<n>`` для ASN, иначе нормализованный адрес."""
    c = classify(raw)
    return f"AS{c.value}" if c.kind == "asn" else c.value


def make_route_id(a: str, b: str, element: str, release_id: int | None) -> str:
    """``r1.<base64url(канонический spec + ключ элемента)>.<release_id>`` (07 §3.2)."""
    spec = {
        "a": canonical_endpoint(a),
        "b": canonical_endpoint(b),
        "k": "lo",
        "at": "latest",
        "v": "auto",
        "e": element,
    }
    token = base64.urlsafe_b64encode(
        json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()
    ).rstrip(b"=")
    return f"{ROUTE_ID_VERSION}.{token.decode()}.{release_id}"


def parse_route_id(raw: str) -> RouteSpec:
    """Разбирает ``route_id``.

    Raises:
        RouteIdError: не ``r1``, испорченный base64 или spec без нужных полей.
    """
    parts = raw.split(".")
    if len(parts) != 3 or parts[0] != ROUTE_ID_VERSION:
        raise RouteIdError(raw)
    try:
        token = parts[1] + "=" * (-len(parts[1]) % 4)
        spec = json.loads(base64.urlsafe_b64decode(token))
        release = None if parts[2] == "None" else int(parts[2])
    except (ValueError, binascii.Error) as exc:
        raise RouteIdError(raw) from exc
    if (
        not isinstance(spec, dict)
        or spec.get("k") != "lo"
        or not all(isinstance(spec.get(key), str) and spec.get(key) for key in ("a", "b", "e"))
    ):
        raise RouteIdError(raw)
    return RouteSpec(a=str(spec["a"]), b=str(spec["b"]), element=str(spec["e"]), release_id=release)


def element_key(level: SubstitutionLevel, variant: PathVariant) -> str:
    """Ключ элемента в ``route_id``: peer, upstream-кандидат U (S2) или общий хвост (S4).

    A и B в одной AS (``support = 0``) — ``s``: пути нет, ``peers`` там лишь видели префикс.
    """
    if variant.support == 0:
        return "s"
    peer = f"p:{variant.peers[0][0]}:{variant.peers[0][1]}" if variant.peers else ""
    if variant.attachment is not None:
        return f"u:{variant.attachment[1]}:{peer}"
    if level is SubstitutionLevel.S4:
        return "t"
    return peer or "s"


def variant_observed_at(result: RouteResult, variant: PathVariant) -> datetime | None:
    """Момент наблюдения варианта: самый старый дамп коллекторов его сессий."""
    times = [result.dump_times[c] for c, _ in variant.peers if c in result.dump_times]
    return min(times) if times else result.data_as_of
