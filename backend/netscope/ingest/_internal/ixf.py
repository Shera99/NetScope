"""IX-F Member Export: IXP из allowlist (03 §6.2, D-13 упрощённо; схема IX-F 1.0).

Берутся только экспорты из ``IXF_ALLOWLIST`` (реестр ``sources``): условия IXP проверены и
утверждены владельцем; IXP, исключённые из списка, при следующей загрузке удаляются из
каталога (fail-closed). Поля схемы 1.0 (github.com/euro-ix/json-schemas, проверено
2026-12-17):

- ``ixp_list[]``: ``ixf_id`` (глобальный ключ IX-F), ``ixp_id`` (локальный ключ файла),
  ``shortname``, ``name``, ``country``, ``switch[].city/country``, ``vlan[].ipv4/ipv6``
  (``prefix`` + ``mask_length``);
- ``member_list[]``: ``asnum``, ``member_type``, ``connection_list[].ixp_id`` (локальный),
  ``vlan_list[].ipv4/ipv6.address``. Route server — адрес с ``services[].type =
  ixrouteserver``; флаг ``routeserver`` у участника означает лишь пиринг с route server'ом.
"""

import ipaddress
import time
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from typing import Any

import httpx

from netscope.catalog.public import IxpLoadReport, IxpRecord, prune_exports, replace_export_ixps
from netscope.ingest._internal.download import DownloadError, _with_retries
from netscope.sources.public import IXF_ALLOWLIST, IxfExport

_FAMILIES = ("ipv4", "ipv6")


@dataclass(frozen=True, slots=True)
class IxfReport:
    """Итог загрузки allowlist IX-F."""

    loaded: tuple[IxpLoadReport, ...]
    failed: tuple[tuple[str, str], ...]  # (ключ экспорта, причина)
    removed: int  # IXP экспортов, исключённых из allowlist
    seconds: float


def fetch_export(client: httpx.Client, export: IxfExport) -> dict[str, Any]:
    """Скачивает экспорт IX-F.

    Raises:
        DownloadError: экспорт недоступен или это не IX-F JSON.
    """
    response = _with_retries(partial(client.get, export.url), export.url)
    if response.status_code != httpx.codes.OK:
        raise DownloadError(f"IX-F {export.key}: HTTP {response.status_code}")
    try:
        doc = response.json()
    except ValueError as exc:
        raise DownloadError(f"IX-F {export.key}: не JSON") from exc
    if not isinstance(doc, dict) or not isinstance(doc.get("ixp_list"), list):
        raise DownloadError(f"IX-F {export.key}: нет ixp_list")
    return doc


def parse_export(doc: Mapping[str, Any], export: IxfExport) -> list[IxpRecord]:
    """IXP файла (с фильтром ``ixf_ids`` из allowlist), их площадки, LAN и участники."""
    members = [m for m in doc.get("member_list") or [] if isinstance(m, dict)]
    out: list[IxpRecord] = []
    for ixp in doc.get("ixp_list") or []:
        ixf_id = ixp.get("ixf_id")
        if not isinstance(ixf_id, int) or (export.ixf_ids and ixf_id not in export.ixf_ids):
            continue
        local_id = ixp.get("ixp_id")
        country = _cc(ixp.get("country"))
        places = tuple(
            (str(sw["city"]).strip(), _cc(sw.get("country")) or country)
            for sw in ixp.get("switch") or []
            if isinstance(sw, dict) and str(sw.get("city") or "").strip()
        )
        addresses = list(_member_addresses(members, local_id))
        out.append(
            IxpRecord(
                ixf_id=ixf_id,
                name=str(ixp.get("shortname") or ixp.get("name") or f"IXP {ixf_id}"),
                long_name=str(ixp["name"]) if ixp.get("name") else None,
                country_code=country,
                places=places,
                prefixes=tuple(_lan_prefixes(ixp)),
                members=tuple(addresses),
                member_count=len(
                    {
                        m["asnum"]
                        for m in members
                        if m.get("member_type") != "ixp"
                        and isinstance(m.get("asnum"), int)
                        and _connected(m, local_id)
                    }
                ),
            )
        )
    return out


def load_allowlist(
    conninfo: str, client: httpx.Client, allowlist: tuple[IxfExport, ...] = IXF_ALLOWLIST
) -> IxfReport:
    """Загружает экспорты allowlist; недоступный экспорт оставляет прежний снимок IXP.

    IXP экспортов, которых больше нет в allowlist, удаляются.
    """
    started = time.monotonic()
    loaded: list[IxpLoadReport] = []
    failed: list[tuple[str, str]] = []
    for export in allowlist:
        try:
            doc = fetch_export(client, export)
        except DownloadError as exc:
            failed.append((export.key, str(exc)))
            continue
        stamp = _timestamp(doc.get("timestamp"))
        records = parse_export(doc, export)
        label = f"{export.key}@{stamp:%Y-%m-%dT%H:%M:%SZ}"
        loaded.append(replace_export_ixps(conninfo, export.key, records, label, stamp))
    removed = prune_exports(conninfo, [e.key for e in allowlist])
    return IxfReport(
        loaded=tuple(loaded),
        failed=tuple(failed),
        removed=removed,
        seconds=time.monotonic() - started,
    )


def _cc(value: Any) -> str | None:
    text = str(value or "").strip().upper()
    return text if len(text) == 2 and text.isalpha() else None


def _timestamp(value: Any) -> datetime:
    """Момент экспорта (``timestamp`` IX-F, ISO 8601); нет или не разобрать — сейчас."""
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return datetime.now(UTC).replace(microsecond=0)
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=UTC)


def _lan_prefixes(ixp: Mapping[str, Any]) -> Iterator[tuple[str, int | None]]:
    for vlan in ixp.get("vlan") or []:
        for family in _FAMILIES:
            net = vlan.get(family) if isinstance(vlan, dict) else None
            if not isinstance(net, dict) or not net.get("prefix"):
                continue
            try:
                prefix = ipaddress.ip_network(
                    f"{net['prefix']}/{net.get('mask_length', '')}".rstrip("/"), strict=False
                )
            except ValueError:
                continue
            yield str(prefix), vlan.get("id") if isinstance(vlan.get("id"), int) else None


def _connected(member: Mapping[str, Any], local_id: Any) -> bool:
    return any(
        isinstance(c, dict) and c.get("ixp_id") == local_id
        for c in member.get("connection_list") or []
    )


def _member_addresses(
    members: list[dict[str, Any]], local_id: Any
) -> Iterator[tuple[str, int, bool]]:
    """(адрес, ASN, это route server) участников, подключённых к IXP ``local_id``."""
    for member in members:
        asn = member.get("asnum")
        if not isinstance(asn, int):
            continue
        for conn in member.get("connection_list") or []:
            if not isinstance(conn, dict) or conn.get("ixp_id") != local_id:
                continue
            for vlan in conn.get("vlan_list") or []:
                for family in _FAMILIES:
                    entry = vlan.get(family) if isinstance(vlan, dict) else None
                    if not isinstance(entry, dict) or not entry.get("address"):
                        continue
                    try:
                        address = str(ipaddress.ip_address(str(entry["address"]).split("/")[0]))
                    except ValueError:
                        continue
                    is_rs = any(
                        isinstance(s, dict) and s.get("type") == "ixrouteserver"
                        for s in entry.get("services") or []
                    )
                    yield address, asn, is_rs
