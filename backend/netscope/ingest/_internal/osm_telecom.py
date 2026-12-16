"""Выборка OSM: ЦОД и станции высадки кабелей через Overpass API (06 §7.1, ODbL).

Один глобальный запрос ``OVERPASS_QUERY`` (≈ 5 тыс. объектов, ~100 с на сервере, проверено
2026-12-17). Текст запроса — «способ получения выборки» для ODbL: он указан у источника на
странице «Источники». Публичный overpass-api.de рассчитан на запуск человеком, а при
перегрузке отвечает 429/502/504 и просит повторить с нарастающей паузой: команду запускает
владелец (``netscope ingest osm-telecom``), воркер её не ставит (решение 2026-12-17).
"""

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx

from netscope.catalog.public import OsmTelecomObject, replace_osm_telecom
from netscope.ingest._internal.download import DownloadError

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
OVERPASS_QUERY = (
    '[out:json][timeout:180];nwr["telecom"~"^(data_center|cable_landing_station)$"];'
    "out center tags;"
)
_BUSY = {429, 502, 503, 504}
_PAUSES_S = (30, 60, 120, 240)  # пауза перед повтором при перегрузке
_TIMEOUT = httpx.Timeout(30.0, read=300.0)
_KINDS = {"data_center", "cable_landing_station"}


@dataclass(frozen=True, slots=True)
class OsmTelecomReport:
    """Итог выборки."""

    version: str  # osm@<момент данных OSM>
    counts: dict[str, int]
    seconds: float
    attempts: int


def fetch_overpass(
    client: httpx.Client, sleep: Callable[[float], None] = time.sleep
) -> tuple[dict[str, Any], int]:
    """Выполняет запрос Overpass; при перегрузке ждёт и повторяет.

    Returns:
        Ответ JSON и число попыток.

    Raises:
        DownloadError: сервер так и не ответил или ответил ошибкой.
    """
    for attempt in range(1, len(_PAUSES_S) + 2):
        try:
            response = client.post(OVERPASS_URL, data={"data": OVERPASS_QUERY}, timeout=_TIMEOUT)
        except httpx.TransportError as exc:
            status: int | None = None
            error = str(exc)
        else:
            status, error = response.status_code, ""
            if status == httpx.codes.OK:
                try:
                    return response.json(), attempt
                except ValueError as exc:
                    raise DownloadError("Overpass: ответ не JSON") from exc
            if status not in _BUSY:
                raise DownloadError(f"Overpass: HTTP {status}")
        if attempt > len(_PAUSES_S):
            break
        sleep(_PAUSES_S[attempt - 1])
    raise DownloadError(f"Overpass перегружен, попыток {len(_PAUSES_S) + 1}: {status or error}")


def parse_overpass(doc: Mapping[str, Any]) -> list[OsmTelecomObject]:
    """Объекты ответа: узел — свои координаты, way/relation — ``center``."""
    out: list[OsmTelecomObject] = []
    for el in doc.get("elements") or []:
        tags = el.get("tags") or {}
        kind = tags.get("telecom")
        point = el if el.get("type") == "node" else el.get("center") or {}
        if kind not in _KINDS or "lat" not in point or "lon" not in point:
            continue
        out.append(
            OsmTelecomObject(
                osm_type=el["type"],
                osm_id=int(el["id"]),
                kind=kind,
                name=(tags.get("name") or None),
                operator=(tags.get("operator") or None),
                lon=float(point["lon"]),
                lat=float(point["lat"]),
            )
        )
    return out


def load_osm_telecom(
    conninfo: str, client: httpx.Client, sleep: Callable[[float], None] = time.sleep
) -> OsmTelecomReport:
    """Делает выборку и подменяет ею слой OSM в каталоге."""
    started = time.monotonic()
    doc, attempts = fetch_overpass(client, sleep)
    stamp = _base_time(doc)
    objects = parse_overpass(doc)
    label = f"osm@{stamp:%Y-%m-%dT%H:%M:%SZ}"
    counts = replace_osm_telecom(conninfo, objects, label, stamp)
    return OsmTelecomReport(label, counts, time.monotonic() - started, attempts)


def _base_time(doc: Mapping[str, Any]) -> datetime:
    """Момент данных OSM у сервера (``osm3s.timestamp_osm_base``); нет — сейчас."""
    raw = str((doc.get("osm3s") or {}).get("timestamp_osm_base") or "")
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return datetime.now(UTC).replace(microsecond=0)
