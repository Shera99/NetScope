"""Реестр источников: коллекторы, плановые моменты и адреса RIB-дампов."""

from datetime import UTC, datetime

import pytest

from netscope.sources.public import SOURCES, SourceId, get_collector


def test_every_source_has_license_and_attribution() -> None:
    """У каждого набора есть лицензия, условия и атрибуция (17 §4, D-29)."""
    for source in SourceId:
        entry = SOURCES[source]
        assert entry.license
        assert entry.terms_url.startswith("https://")
        assert entry.attribution


@pytest.mark.parametrize(
    ("at", "expected"),
    [
        (datetime(2026, 12, 15, 7, 59, tzinfo=UTC), datetime(2026, 12, 15, 0, 0, tzinfo=UTC)),
        (datetime(2026, 12, 15, 8, 0, tzinfo=UTC), datetime(2026, 12, 15, 8, 0, tzinfo=UTC)),
        (datetime(2026, 12, 15, 23, 30, tzinfo=UTC), datetime(2026, 12, 15, 16, 0, tzinfo=UTC)),
    ],
)
def test_ris_slot_every_8_hours(at: datetime, expected: datetime) -> None:
    """RIS публикует bview раз в 8 ч: 00:00, 08:00, 16:00 UTC."""
    assert get_collector("rrc00").rib_slot(at) == expected


def test_routeviews_slot_every_2_hours() -> None:
    """RouteViews публикует RIB раз в 2 ч."""
    at = datetime(2026, 12, 15, 15, 10, tzinfo=UTC)
    assert get_collector("route-views2").rib_slot(at) == datetime(2026, 12, 15, 14, 0, tzinfo=UTC)


def test_rib_urls_match_archive_layout() -> None:
    """Адреса совпадают со структурой архивов, проверенной 2026-12-15."""
    slot = datetime(2026, 12, 15, 8, 0, tzinfo=UTC)
    assert get_collector("rrc00").rib_url(slot) == (
        "https://data.ris.ripe.net/rrc00/2026.12/bview.20261215.0800.gz"
    )
    assert get_collector("route-views2").rib_url(slot) == (
        "https://archive.routeviews.org/bgpdata/2026.12/RIBS/rib.20261215.0800.bz2"
    )
    assert get_collector("route-views.linx").rib_url(slot) == (
        "https://archive.routeviews.org/route-views.linx/bgpdata/2026.12/RIBS/rib.20261215.0800.bz2"
    )


@pytest.mark.parametrize("name", ["rrc1", "rrc00/../x", "routeviews", "../etc", "RRC00", ""])
def test_unknown_collector_rejected(name: str) -> None:
    """Имя коллектора попадает в URL и путь кеша, поэтому проверяется строго."""
    with pytest.raises(ValueError, match="Неизвестный коллектор"):
        get_collector(name)


def test_public_names_are_english() -> None:
    """Имя источника в API (meta.sources[].name) задано и без кириллицы: текст API — английский."""
    for source in SOURCES.values():
        assert source.public_name
        assert not any("а" <= ch.lower() <= "я" for ch in source.public_name)
