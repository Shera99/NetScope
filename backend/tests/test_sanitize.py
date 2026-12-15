"""Санитизация AS-пути (08 §5.3)."""

import pytest

from netscope.routing.public import PathFlag, sanitize_path


def test_plain_path_kept_without_flags() -> None:
    """Обычный путь проходит без изменений и флагов; origin — последняя AS."""
    sp = sanitize_path("3356 1299 15169")
    assert sp is not None
    assert sp.asns == (3356, 1299, 15169)
    assert sp.origin == 15169
    assert sp.flags == PathFlag(0)
    assert sp.as_set is None


def test_prepending_kept_and_flagged() -> None:
    """Prepending хранится (нужен бейдж ×N), сравнение — без повторов."""
    sp = sanitize_path("174 3356 3356 3356 15169")
    assert sp is not None
    assert sp.asns == (174, 3356, 3356, 3356, 15169)
    assert sp.dedup == (174, 3356, 15169)
    assert sp.flags == PathFlag.PREPENDING_REMOVED


def test_as_set_split_out() -> None:
    """Члены AS_SET — отдельно; origin — последняя AS последовательности."""
    sp = sanitize_path("34549 1299 6849 {6877,6878}")
    assert sp is not None
    assert sp.asns == (34549, 1299, 6849)
    assert sp.as_set == (6877, 6878)
    assert sp.origin == 6849
    assert sp.flags == PathFlag.AS_SET_PRESENT


def test_loop_marked_as_poisoning_suspect() -> None:
    """Повтор ASN не подряд — путь остаётся, но помечается."""
    sp = sanitize_path("1299 3356 1299 15169")
    assert sp is not None
    assert sp.flags == PathFlag.POISONING_SUSPECT


def test_route_server_removed() -> None:
    """ASN route server'а IX-F убирается из пути с флагом."""
    sp = sanitize_path("6939 6695 15169", rs_asns=frozenset({6695}))
    assert sp is not None
    assert sp.asns == (6939, 15169)
    assert sp.flags == PathFlag.RS_REMOVED


@pytest.mark.parametrize(
    "raw",
    [
        "3356 64512 15169",  # private 16-bit
        "3356 4200000001 15169",  # private 32-bit
        "3356 23456 15169",  # AS_TRANS
        "0 3356",  # AS0
        "3356 65551",  # документация
    ],
)
def test_special_asn_discards_path(raw: str) -> None:
    """Путь со специальным ASN IANA отбрасывается."""
    assert sanitize_path(raw) is None


@pytest.mark.parametrize(
    "raw",
    [
        "3356 500000",
        "3356 15169 {404381}",
        # Реальный случай rrc00 2026-12-15: private 32-bit ASN в AS_SET переполнял int[].
        "3356 15169 {65900,65901,65910,4203902001}",
        "3356 15169 {64512}",
    ],
)
def test_unallocated_asn_discards_path(raw: str) -> None:
    """Нераспределённый ASN (в том числе private в AS_SET) — bogon: путь отбрасывается."""
    assert sanitize_path(raw) is None


def test_as112_is_not_special() -> None:
    """AS112 не исключается (08 §5.3)."""
    assert sanitize_path("3356 112") is not None


@pytest.mark.parametrize("raw", ["", "{}", "3356 x 15169", "(65000 65001) 3356 15169", "[1 2] 3"])
def test_malformed_or_confederation_discarded(raw: str) -> None:
    """Пустой, некорректный путь и путь с сегментом конфедерации отбрасываются."""
    assert sanitize_path(raw) is None
