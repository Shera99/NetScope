"""Разбор адресов: зона IPv6 — не адрес в интернете, до PostgreSQL она не доходит."""

import pytest

from netscope.common.net import parse_ip, parse_network


def test_plain_addresses() -> None:
    assert str(parse_ip("2001:DB8::1")) == "2001:db8::1"
    assert str(parse_network("8.8.8.8/24")) == "8.8.8.0/24"


@pytest.mark.parametrize("value", ["fe80::1%eth0", "fe80::%a/64", "nope", ""])
def test_rejected(value: str) -> None:
    with pytest.raises(ValueError):
        parse_ip(value)
    with pytest.raises(ValueError):
        parse_network(value)
