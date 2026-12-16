"""Реестр источников: коллекторы, плановые моменты и адреса RIB-дампов."""

import re
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from netscope.sources.public import (
    SOURCES,
    SourceId,
    archive_version_label,
    get_collector,
    source_status,
    split_archive_label,
)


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


def _cyrillic(text: str) -> bool:
    return any("а" <= ch.lower() <= "я" or ch.lower() == "ё" for ch in text)


def test_api_texts_are_english_and_complete() -> None:
    """Тексты для /v1/sources заданы и без кириллицы; частота — «<число>h» или «<число>mo»."""
    for source in SOURCES.values():
        for text in (source.license_name, source.used_for, source.attribution_text):
            assert text, source.id
            assert not _cyrillic(text), (source.id, text)
        assert source.home_url.startswith("https://"), source.id
        if source.update_cadence is not None:
            assert re.fullmatch(r"\d+(h|mo)", source.update_cadence), source.id
            assert source.stale_after is not None, source.id


def test_derived_sources_name_their_ancestors() -> None:
    """У производного набора есть предки, у внешнего — нет."""
    for source in SOURCES.values():
        assert bool(source.derived_from) == (source.kind == "derived"), source.id
        assert source.id not in source.derived_from


def test_archive_label_roundtrip() -> None:
    """Метка версии файла архива разбирается обратно; метка без коллектора — как есть."""
    label = archive_version_label("rrc00", "bview.20261215.1600.gz")
    assert label == "rrc00/bview.20261215.1600.gz"
    assert split_archive_label(label) == ("rrc00", "bview.20261215.1600.gz")
    assert split_archive_label("dbip-city-lite-2026-12") == (None, "dbip-city-lite-2026-12")


NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("source", "registry_status", "as_of", "expected"),
    [
        (SourceId.RIPE_RIS, "active", NOW - timedelta(hours=9), "active"),
        (SourceId.RIPE_RIS, "active", NOW - timedelta(hours=11), "degraded"),
        (SourceId.RIPE_RIS, "active", None, "degraded"),
        (SourceId.RIPE_RIS, "withdrawn", NOW, "revoked"),
        (SourceId.RIPE_RIS, "suspended", NOW, "revoked"),
        (SourceId.DBIP_LITE, "active", NOW - timedelta(days=40), "active"),
        (SourceId.DBIP_LITE, "active", NOW - timedelta(days=46), "degraded"),
        (SourceId.NATURAL_EARTH, "active", None, "active"),
    ],
)
def test_source_status(
    source: SourceId, registry_status: str, as_of: datetime | None, expected: str
) -> None:
    """Статус 07 §11.14: отзыв важнее свежести; порог BGP — 10 ч, DB-IP — 45 дней."""
    assert source_status(SOURCES[source], registry_status, as_of, NOW) == expected


def test_hidden_source_is_not_displayed() -> None:
    """Источник с display_scope none/internal — только статус not_displayed (R2-6)."""
    hidden = replace(SOURCES[SourceId.IPTOASN], displayed=False)
    assert source_status(hidden, "withdrawn", None, NOW) == "not_displayed"
