"""Справочники: разбор iptoasn и DB-IP Lite, реестр AS и страна по IP."""

import gzip
from datetime import UTC, datetime
from pathlib import Path

import psycopg
import pytest

from netscope.geo.public import DbipRow, GeoReader, replace_dbip
from netscope.ingest._internal.reference import iter_dbip, parse_iptoasn
from netscope.routing.public import AsRecord, replace_as_registry

AS_OF = datetime(2026, 12, 1, tzinfo=UTC)


def _gz(path: Path, text: str) -> Path:
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        fh.write(text)
    return path


def test_parse_iptoasn_aggregates_per_as(tmp_path: Path) -> None:
    """По AS — самое частое описание и страна; «Not routed» и None пропускаются."""
    path = _gz(
        tmp_path / "ip2asn.tsv.gz",
        "1.0.0.0\t1.0.0.255\t13335\tUS\tCLOUDFLARENET - Cloudflare, Inc.\n"
        "1.0.1.0\t1.0.3.255\t0\tNone\tNot routed\n"
        "1.1.1.0\t1.1.1.255\t13335\tUS\tCLOUDFLARENET - Cloudflare, Inc.\n"
        "104.16.0.0\t104.16.0.255\t13335\tGB\tCLOUDFLARENET - Cloudflare, Inc.\n"
        "8.8.8.0\t8.8.8.255\t15169\tNone\tGOOGLE\n"
        "8.8.4.0\t8.8.4.255\t15169\tUnknown\tGOOGLE\n",  # реальное значение из iptoasn
    )
    records = {r.asn: r for r in parse_iptoasn(path)}
    assert set(records) == {13335, 15169}
    assert records[13335].registration_cc == "US"
    assert records[13335].name == "CLOUDFLARENET - Cloudflare, Inc."
    assert records[15169].registration_cc is None


def test_iter_dbip_handles_quotes_and_unknown(tmp_path: Path) -> None:
    """Города с запятыми в кавычках; ZZ и координаты 0,0 → None."""
    path = _gz(
        tmp_path / "dbip.csv.gz",
        "0.0.0.0,0.255.255.255,ZZ,ZZ,,,0,0\n"
        '1.0.0.0,1.0.0.255,OC,AU,Queensland,"South Brisbane, Inner",-27.4767,153.017\n',
    )
    rows = list(iter_dbip(path))
    assert rows[0].country_code is None and rows[0].lat is None
    assert rows[1].city == "South Brisbane, Inner"
    assert rows[1].country_code == "AU"
    assert rows[1].lat == pytest.approx(-27.4767)


@pytest.mark.integration
def test_as_registry_roundtrip(migrated_db: str) -> None:
    """Реестр AS заменяется целиком и читается через RibReader."""
    replace_as_registry(migrated_db, [AsRecord(1, "OLD", "DE")], "v1", AS_OF)
    count = replace_as_registry(
        migrated_db, [AsRecord(15169, "GOOGLE", "US"), AsRecord(13335, None, None)], "v2", AS_OF
    )
    assert count == 2
    with psycopg.connect(migrated_db) as conn:
        rows = conn.execute(
            "SELECT asn, as_name, registration_cc FROM routing.autonomous_system ORDER BY asn"
        ).fetchall()
    assert rows == [(13335, None, None), (15169, "GOOGLE", "US")]


@pytest.mark.integration
async def test_dbip_swap_and_country_lookup(migrated_db: str) -> None:
    """Новая версия DB-IP подменяет старую целиком; страна ищется для IPv4 и IPv6."""
    replace_dbip(
        migrated_db,
        [DbipRow("1.0.0.0", "1.255.255.255", "CN", None, None, None, None)],
        "m1",
        AS_OF,
    )
    replace_dbip(
        migrated_db,
        [
            DbipRow("8.8.8.0", "8.8.8.255", "US", "California", "Mountain View", 37.4, -122.1),
            DbipRow(
                "2001:4860::",
                "2001:4860:ffff:ffff:ffff:ffff:ffff:ffff",
                "US",
                None,
                None,
                None,
                None,
            ),
        ],
        "m2",
        AS_OF,
    )
    async with await psycopg.AsyncConnection.connect(migrated_db, autocommit=True) as conn:
        geo = GeoReader(conn)
        found = await geo.countries(
            ["8.8.8.8", "2001:4860:4860::8888", "1.1.1.1", "2001:4860:4860:0:0:0:0:8888"]
        )
    assert found == {
        "8.8.8.8": "US",
        "2001:4860:4860::8888": "US",
        "1.1.1.1": None,  # прежняя версия удалена целиком
        "2001:4860:4860:0:0:0:0:8888": "US",  # другая запись того же адреса
    }
