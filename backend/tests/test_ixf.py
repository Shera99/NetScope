"""IXP из экспортов IX-F allowlist: разбор, каталог, позиции, LPM, слой и карточка IP."""

import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import psycopg
import pytest
from test_catalog import COUNTRIES, city

from netscope.catalog.public import (
    ixp_for_address,
    prune_exports,
    replace_export_ixps,
    replace_geonames,
    route_server_asns,
)
from netscope.ingest._internal.ixf import load_allowlist, parse_export
from netscope.sources.public import IxfExport
from netscope.tiles._internal import ixf_class
from netscope.tiles.public import IXF, public_dir, publish_manifest

T0 = datetime(2026, 12, 17, 8, 0, tzinfo=UTC)
EXPORT = IxfExport(
    key="testix",
    name="Test IX",
    url="https://ix.example/ixf.json",
    terms_url="https://ix.example/terms",
    attribution_text="IXP data: Test IX",
    home_url="https://ix.example/",
    checked="2026-12-17",
)


def _vlan(v4: str, v6: str, services: list[dict[str, str]] | None = None) -> dict[str, Any]:
    return {
        "vlan_id": 1,
        "ipv4": {"address": v4, "routeserver": True, "services": services or []},
        "ipv6": {"address": v6},
    }


DOC: dict[str, Any] = {
    "version": "1.0",
    "timestamp": "2026-12-17T06:00:00Z",
    "ixp_list": [
        {
            "ixp_id": 1,
            "ixf_id": 101,
            "shortname": "TEST-IX",
            "name": "Test Internet Exchange",
            "country": "DE",
            "switch": [
                {"id": 1, "city": "Frankfurt", "country": "DE"},
                {"id": 2, "city": "Frankfurt"},
                {"id": 3, "city": "Atlantis", "country": "DE"},
            ],
            "vlan": [
                {
                    "id": 1,
                    "ipv4": {"prefix": "192.0.2.0", "mask_length": 24},
                    "ipv6": {"prefix": "2001:db8::", "mask_length": 64},
                }
            ],
        },
        {
            "ixp_id": 2,
            "ixf_id": 102,
            "shortname": "TEST-IX MSK",
            "country": "RU",
            "switch": [{"id": 9, "city": "Moscow", "country": "RU"}],
            "vlan": [{"id": 7, "ipv4": {"prefix": "198.51.100.0", "mask_length": 24}}],
        },
    ],
    "member_list": [
        {
            "asnum": 64500,
            "member_type": "ixp",
            "connection_list": [
                {
                    "ixp_id": 1,
                    "vlan_list": [_vlan("192.0.2.1", "2001:db8::1", [{"type": "ixrouteserver"}])],
                }
            ],
        },
        {
            "asnum": 6939,
            "member_type": "peering",
            "connection_list": [
                {"ixp_id": 1, "vlan_list": [_vlan("192.0.2.10", "2001:db8::10")]},
                {"ixp_id": 2, "vlan_list": [{"vlan_id": 7, "ipv4": {"address": "198.51.100.5"}}]},
            ],
        },
        {
            "asnum": 15169,
            "connection_list": [
                {"ixp_id": 1, "vlan_list": [{"vlan_id": 1, "ipv4": {"address": "not-an-ip"}}]}
            ],
        },
    ],
}


def test_parse_export_reads_ixps_members_and_route_servers() -> None:
    """Каждая IXP файла: площадки, LAN, адреса; route server — только по services."""
    ixps = {r.ixf_id: r for r in parse_export(DOC, EXPORT)}
    assert set(ixps) == {101, 102}
    frankfurt = ixps[101]
    assert (frankfurt.name, frankfurt.long_name, frankfurt.country_code) == (
        "TEST-IX",
        "Test Internet Exchange",
        "DE",
    )
    assert frankfurt.places == (("Frankfurt", "DE"), ("Frankfurt", "DE"), ("Atlantis", "DE"))
    assert frankfurt.prefixes == (("192.0.2.0/24", 1), ("2001:db8::/64", 1))
    assert sorted(frankfurt.members) == [
        ("192.0.2.1", 64500, True),
        ("192.0.2.10", 6939, False),  # routeserver: true — лишь пиринг с RS
        ("2001:db8::1", 64500, False),
        ("2001:db8::10", 6939, False),
    ]
    assert frankfurt.member_count == 2  # сама IXP (member_type ixp) не считается
    assert ixps[102].members == (("198.51.100.5", 6939, False),)


def test_parse_export_respects_ixf_filter() -> None:
    only = replace(EXPORT, ixf_ids=(102,))
    assert [r.ixf_id for r in parse_export(DOC, only)] == [102]


@pytest.fixture
def ixp_db(migrated_db: str) -> str:
    """Каталог городов и загруженный экспорт Test IX."""
    cities = [
        city(2925533, "Frankfurt am Main", "DE", 650_000),
        city(2925535, "Frankfurt (Oder)", "DE", 57_000),
        city(524901, "Moscow", "RU", 12_000_000, feature_code="PPLC"),
    ]
    replace_geonames(migrated_db, COUNTRIES, cities, "geonames@2026-12-16", T0)
    replace_export_ixps(migrated_db, "testix", parse_export(DOC, EXPORT), "testix@1", T0)
    return migrated_db


@pytest.mark.integration
def test_positions_by_city_and_unmatched_report(ixp_db: str) -> None:
    """«Frankfurt» → Frankfurt am Main (крупнее); город без пары — в отчёт, без позиции."""
    with psycopg.connect(ixp_db) as conn:
        rows = conn.execute(
            "SELECT ixf_id, city_id, ST_NumGeometries(geom), unmatched_cities, member_count "
            "FROM catalog.ixp ORDER BY ixf_id"
        ).fetchall()
    assert rows == [(101, 2925533, 1, ["Atlantis"], 2), (102, 524901, 1, [], 1)]


@pytest.mark.integration
async def test_address_lookup_and_route_servers(ixp_db: str) -> None:
    """LPM по LAN IXP; участник по адресу; ASN route server'ов для санитизации."""
    async with await psycopg.AsyncConnection.connect(ixp_db) as conn:
        member = await ixp_for_address(conn, "192.0.2.10")
        rs = await ixp_for_address(conn, "192.0.2.1")
        stranger = await ixp_for_address(conn, "192.0.2.200")
        outside = await ixp_for_address(conn, "8.8.8.8")
    assert member is not None and (member.ixf_id, member.member_asn) == (101, 6939)
    assert member.lan_prefix == "192.0.2.0/24"
    assert rs is not None and rs.is_route_server
    assert stranger is not None and stranger.member_asn is None
    assert outside is None
    with psycopg.connect(ixp_db) as conn:
        assert route_server_asns(conn) == frozenset({64500})


@pytest.mark.integration
def test_export_removed_from_allowlist_is_pruned(ixp_db: str) -> None:
    """Экспорт исключён из allowlist — его IXP удаляются вместе с LAN и участниками."""
    assert prune_exports(ixp_db, ["other"]) == 2
    with psycopg.connect(ixp_db) as conn:
        counts = conn.execute(
            "SELECT (SELECT count(*) FROM catalog.ixp), "
            "(SELECT count(*) FROM catalog.ixp_lan_member)"
        ).fetchone()
    assert counts == (0, 0)


@pytest.mark.integration
def test_load_allowlist_keeps_going_when_one_export_fails(migrated_db: str) -> None:
    """Недоступный экспорт — в отчёт, остальные грузятся."""
    broken = replace(EXPORT, key="broken", url="https://bad.example/x")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "bad.example":
            return httpx.Response(500)
        return httpx.Response(200, json=DOC)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        report = load_allowlist(migrated_db, client, (EXPORT, broken))
    assert [x.export_key for x in report.loaded] == ["testix"]
    assert report.failed == (("broken", "IX-F broken: HTTP 500"),)
    assert report.loaded[0].route_servers == 1


@pytest.mark.integration
def test_ixf_class_layer_with_attribution(
    ixp_db: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Слой ixp: «неполные данные», версия по содержимому, атрибуция IXP из allowlist."""
    monkeypatch.setattr(ixf_class, "IXF_ALLOWLIST", (EXPORT,))
    publish_manifest(ixp_db, tmp_path, "/tiles", now=T0)
    current = json.loads((public_dir(tmp_path) / "current.json").read_text(encoding="utf-8"))
    layer = next(x for x in current["layers"] if x["id"] == "ixp")
    assert (layer["class"], layer["incomplete"]) == ("ixf", True)
    assert layer["version"].endswith(f"-{IXF.revision}")
    assert layer["attribution"] == [
        {"source_id": "ixf", "text": "IXP data: Test IX", "url": "https://ix.example/"}
    ]
    first = layer["version"]
    prune_exports(ixp_db, [])  # снятие: слой недоступен, файл больше не в манифесте
    report = publish_manifest(ixp_db, tmp_path, "/tiles", now=T0)
    assert ("ixp", "DATA_REBUILDING") in report.unavailable
    assert first
