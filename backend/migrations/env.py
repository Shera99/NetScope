"""Окружение Alembic: миграции применяются синхронным движком на psycopg 3.

URL базы: ``sqlalchemy.url`` из конфигурации (задают тесты), иначе
``NETSCOPE_DATABASE_URL`` из окружения.
"""

from alembic import context
from sqlalchemy import create_engine, pool

from netscope.common.config import get_settings

config = context.config


def _database_url() -> str:
    """URL базы для миграций."""
    return config.get_main_option("sqlalchemy.url") or str(get_settings().database_url)


def run_migrations_offline() -> None:
    """Генерация SQL без подключения к базе (``alembic upgrade --sql``)."""
    context.configure(url=_database_url(), literal_binds=True, transaction_per_migration=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Применение миграций к живой базе."""
    engine = create_engine(_database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, transaction_per_migration=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
