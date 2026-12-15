"""Общие фикстуры тестов.

Интеграционные тесты со схемой пишут в отдельную базу ``netscope_test``: она
пересоздаётся под каждый тест и мигрируется до head, dev-база не затрагивается.
"""

from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from psycopg import sql

from netscope.common.config import get_settings
from netscope.common.db import psycopg_conninfo

TEST_DB = "netscope_test"
ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


@pytest.fixture
def migrated_db() -> Iterator[str]:
    """Чистая база ``netscope_test`` со схемой head; возвращает DSN psycopg."""
    settings = get_settings()
    admin = psycopg_conninfo(settings)
    with psycopg.connect(admin, autocommit=True) as conn:
        conn.execute(
            sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(TEST_DB))
        )
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(TEST_DB)))
    sa_url = str(settings.database_url).rsplit("/", 1)[0] + f"/{TEST_DB}"
    cfg = Config(str(ALEMBIC_INI))
    cfg.set_main_option("sqlalchemy.url", sa_url)
    command.upgrade(cfg, "head")
    yield sa_url.replace("postgresql+psycopg://", "postgresql://", 1)
