"""Окружение БД: PostgreSQL 18 с PostGIS 3 из Docker Compose."""

import pytest

from netscope.common.config import get_settings
from netscope.common.db import create_engine, probe_database

pytestmark = pytest.mark.integration


async def test_database_is_postgres18_with_postgis3() -> None:
    """В dev-окружении стоит PostgreSQL 18 и установлено расширение PostGIS 3."""
    engine = create_engine(get_settings())
    try:
        info = await probe_database(engine)
    finally:
        await engine.dispose()
    assert info.server_version.startswith("18")
    assert info.postgis_version is not None
    assert info.postgis_version.startswith("3.")
