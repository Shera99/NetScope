"""Контракт карточек AS, префикса и IP (07 §11.3–11.4)."""

import base64
from collections.abc import Iterator
from datetime import date

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb
from test_api_routes import INPUTS, SESSIONS, T0, _client, _problem, _rows
from test_catalog import COUNTRIES
from test_ixf import DOC, EXPORT

from netscope.catalog.public import replace_export_ixps, replace_geonames
from netscope.ingest._internal.ixf import parse_export
from netscope.routing.public import AsRecord, RawRibRow, build_rib_version, replace_as_registry


@pytest.fixture
def api(migrated_db: str) -> Iterator[TestClient]:
    """API на тестовой базе: RIB-вид с prefix_origin, реестр AS и одно ребро топологии."""
    build_rib_version(migrated_db, SESSIONS, INPUTS, _rows, T0)
    replace_as_registry(
        migrated_db,
        [
            AsRecord(3356, "LEVEL3 - Level 3 Parent, LLC", "US"),
            AsRecord(15169, "GOOGLE - Google LLC", "US"),
        ],
        "test",
        T0,
    )
    with psycopg.connect(migrated_db, autocommit=True) as conn:
        conn.execute(
            "INSERT INTO routing.as_adjacency (asn_a, asn_b, valid, n_collectors, n_peers, "
            "first_seen, last_seen, position_stats, open_version) "
            "VALUES (3356, 15169, daterange(%s, NULL), 2, 5, %s, %s, %s, 1)",
            (
                date(2026, 12, 15),
                date(2026, 12, 15),
                date(2026, 12, 15),
                Jsonb({"a_left_of_b": 9, "b_left_of_a": 0, "n_peers": 5, "n_collectors": 2}),
            ),
        )
        conn.execute(
            "INSERT INTO routing.as_position (asn, n_transit, n_origin, transit_degree, "
            "dataset_version_id) VALUES (3356, 120, 4, 2, 1)"
        )
    with _client(migrated_db) as client:
        yield client


@pytest.mark.integration
def test_as_card(api: TestClient) -> None:
    """Имя и страна, роль, видимость, счётчики; rel_type всегда null (C-03)."""
    r = api.get("/v1/asns/3356")
    assert r.status_code == 200
    card = r.json()["data"]
    assert card["name"] == {"value": "LEVEL3 - Level 3 Parent, LLC", "source_id": "iptoasn"}
    assert card["country"] == "US"
    assert card["observed_role"]["is_stub"] is False
    assert card["observed_role"]["transit_degree"] == 2
    assert card["counts"] == {"neighbors": 1, "prefixes_v4": 1, "prefixes_v6": 0}
    assert card["visibility"]["peers_total"] == 2
    assert card["rel_type"] is None
    assert r.headers["Cloudflare-CDN-Cache-Control"].startswith("max-age=300")


@pytest.mark.integration
def test_as_card_not_observed(api: TestClient) -> None:
    """AS нет ни в реестре, ни в наблюдениях — 404; неверный номер — 422."""
    _problem(api.get("/v1/asns/64999"), 404, "NOT_FOUND")
    _problem(api.get("/v1/asns/0"), 422, "VALIDATION_ERROR")


@pytest.mark.integration
def test_as_neighbors_and_prefixes(api: TestClient) -> None:
    """Соседи с position_stats (сосед справа — не upstream); префиксы AS. Списки — 07 §3.3."""
    neighbors = api.get("/v1/asns/15169/neighbors").json()
    item = neighbors["data"][0]
    assert item["asn"] == 3356
    assert item["upstream_candidate"] is True  # 3356 стоял левее 15169
    assert item["position_stats"] == {
        "a_left_of_b": 0,
        "b_left_of_a": 9,
        "n_peers": 5,
        "n_collectors": 2,
    }
    assert neighbors["meta"]["page"] == {"limit": 50, "has_more": False}
    assert api.get("/v1/asns/3356/neighbors").json()["data"][0]["upstream_candidate"] is False
    prefixes = api.get("/v1/asns/15169/prefixes").json()
    assert [p["prefix"] for p in prefixes["data"]] == ["8.8.8.0/24"]
    assert prefixes["links"]["next"] is None
    # Последняя страница известна точно: при limit=1 и одном префиксе следующей нет.
    page = api.get("/v1/asns/15169/prefixes", params={"limit": 1}).json()
    assert (page["meta"]["page"], page["links"]["next"]) == ({"limit": 1, "has_more": False}, None)
    _problem(api.get("/v1/asns/15169/prefixes", params={"cursor": "junk"}), 422, "VALIDATION_ERROR")
    # Смещение больше bigint не доходит до SQL (было 500).
    huge = "c1." + base64.urlsafe_b64encode(b"99999999999999999999").decode().rstrip("=")
    _problem(api.get("/v1/asns/15169/neighbors", params={"cursor": huge}), 422, "VALIDATION_ERROR")


@pytest.mark.integration
def test_as_prefixes_follow_next_link(migrated_db: str) -> None:
    """links.next ведёт на следующую страницу и сохраняет limit; страницы не пересекаются."""
    prefixes = ("8.8.8.0/24", "8.8.4.0/24", "8.34.208.0/20")
    rows: dict[str, list[RawRibRow]] = {
        "rrc00": [("10.0.0.1", p, "100 3356 15169", T0.timestamp()) for p in prefixes],
        "route-views2": [("10.0.0.2", "8.8.8.0/24", "200 3356 15169", T0.timestamp())],
    }
    build_rib_version(migrated_db, SESSIONS, INPUTS, lambda inp: [rows[inp.collector]], T0)
    with _client(migrated_db) as api:
        first = api.get("/v1/asns/15169/prefixes", params={"limit": 2}).json()
        assert first["meta"]["page"] == {"limit": 2, "has_more": True}
        seen = [p["prefix"] for p in first["data"]]
        link = first["links"]["next"]
        assert "limit=2" in link
        second = api.get(link).json()
        assert second["links"]["next"] is None
        seen += [p["prefix"] for p in second["data"]]
        everything = [p["prefix"] for p in api.get("/v1/asns/15169/prefixes").json()["data"]]
    assert sorted(everything) == sorted(prefixes)
    assert seen == everything


@pytest.mark.integration
def test_ip_and_prefix_cards(api: TestClient) -> None:
    """IP — покрывающий префикс и origin; префикс — exact; MOAS — несколько origin."""
    ip = api.get("/v1/ips/8.8.8.8").json()["data"]
    assert (ip["matched_prefix"], ip["match_type"], ip["ip_asn_source"]) == (
        "8.8.8.0/24",
        "covering",
        "rib",
    )
    assert [o["asn"] for o in ip["origin_asns"]] == [15169]
    exact = api.get("/v1/prefixes/8.8.8.0/24").json()["data"]
    assert exact["match_type"] == "exact"
    moas = api.get("/v1/prefixes/9.9.9.0/24").json()["data"]
    assert sorted(o["asn"] for o in moas["origin_asns"]) == [19281, 19282]
    outside = api.get("/v1/ips/203.0.113.1")
    assert outside.status_code == 200
    assert outside.json()["data"]["matched_prefix"] is None
    _problem(api.get("/v1/ips/not-an-ip"), 422, "VALIDATION_ERROR")


@pytest.mark.integration
def test_ip_card_shows_ixp_and_ixf_member_asn(api: TestClient, migrated_db: str) -> None:
    """Адрес из LAN IXP: IXP в карточке, ASN участника — из IX-F (ip_asn_source = ixf)."""
    replace_geonames(migrated_db, COUNTRIES, [], "geonames@2026-12-16", T0)
    replace_export_ixps(migrated_db, "testix", parse_export(DOC, EXPORT), "testix@1", T0)
    member = api.get("/v1/ips/192.0.2.10").json()
    assert member["data"]["ixp"] == {
        "id": "ixf_101",
        "name": "TEST-IX",
        "lan_prefix": "192.0.2.0/24",
        "member_asn": 6939,
        "is_route_server": False,
    }
    assert member["data"]["ip_asn_source"] == "ixf"
    assert "ixf" in {s["id"] for s in member["meta"]["sources"]}
    plain = api.get("/v1/ips/8.8.8.8").json()["data"]
    assert (plain["ixp"], plain["ip_asn_source"]) == (None, "rib")
    prefix = api.get("/v1/prefixes/192.0.2.0/24").json()["data"]
    assert prefix["ixp"] is None  # IXP — только в карточке IP


@pytest.mark.integration
def test_reference_reload_changes_etag(api: TestClient, migrated_db: str) -> None:
    """Реестр AS подменён без нового выпуска: старый ETag карточки не подтверждается 304."""
    card = api.get("/v1/asns/3356")
    ip = api.get("/v1/ips/8.8.8.8")
    same = api.get("/v1/asns/3356", headers={"If-None-Match": card.headers["ETag"]})
    assert same.status_code == 304
    replace_as_registry(
        migrated_db, [AsRecord(3356, "LUMEN - Lumen Technologies", "US")], "test-2", T0
    )
    after = api.get("/v1/asns/3356", headers={"If-None-Match": card.headers["ETag"]})
    assert after.status_code == 200
    assert after.json()["data"]["name"]["value"] == "LUMEN - Lumen Technologies"
    ip_after = api.get("/v1/ips/8.8.8.8", headers={"If-None-Match": ip.headers["ETag"]})
    assert ip_after.status_code == 200


@pytest.mark.integration
@pytest.mark.parametrize(
    "url",
    [
        "/v1/ips/fe80::1%25eth0",
        "/v1/prefixes/fe80::%25a/64",
        "/v1/routes?a=fe80::1%25eth0&b=8.8.8.8",
        "/v1/routes?a=8.8.8.8&b=fe80::1%25eth0",
        "/v1/search?q=ab%00c",
    ],
)
def test_unparsable_input_is_422(api: TestClient, url: str) -> None:
    """Зона IPv6 и NUL не доходят до PostgreSQL: 422, а не 500."""
    assert api.get(url).status_code == 422


@pytest.mark.integration
def test_search_with_ipv6_zone_is_text(api: TestClient) -> None:
    r = api.get("/v1/search", params={"q": "fe80::1%a"})
    assert (r.status_code, r.json()["data"]["results"]) == (200, [])


@pytest.mark.integration
def test_statement_timeout_is_set(api: TestClient) -> None:
    """Запрос API к БД ограничен по времени (11 §8)."""

    async def shown() -> str:
        async with api.app.state.pool.connection() as conn:  # type: ignore[attr-defined]
            row = await (await conn.execute("SHOW statement_timeout")).fetchone()
            return str(row[0])

    assert api.portal is not None
    assert api.portal.call(shown) == "5s"
