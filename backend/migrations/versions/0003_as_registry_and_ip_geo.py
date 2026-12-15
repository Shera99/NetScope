"""Реестр AS (routing.autonomous_system) и гео по IP (geo.ip_geo_dbip).

- ``routing.autonomous_system`` (06 §8.1, упрощённо): имя AS и страна регистрации
  из iptoasn. Страна регистрации — справочно, никогда не якорь на карте (IR-4);
  ``org_group``, ``transit_degree``, ``is_stub`` — с топологическим набором.
- ``geo.ip_geo_dbip`` (06 §10.3): диапазон IP → страна, регион, город, координаты
  из DB-IP Lite. Обновление — загрузка в новую таблицу и переименование в одной
  транзакции (делает код ``geo``).

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-16
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Создаёт реестр AS, схему geo, тип диапазона inet и таблицу DB-IP."""
    op.execute(
        """
        CREATE TABLE routing.autonomous_system (
          asn                bigint PRIMARY KEY,
          as_name            text,
          registration_cc    char(2),
          as_name_source     smallint NOT NULL REFERENCES sources.data_source,
          dataset_version_id bigint NOT NULL REFERENCES sources.dataset_version
        )
        """
    )
    op.execute("CREATE SCHEMA IF NOT EXISTS geo")
    op.execute("CREATE TYPE geo.inetrange AS RANGE (subtype = inet)")
    op.execute(
        """
        CREATE TABLE geo.ip_geo_dbip (
          ip_range           geo.inetrange NOT NULL,
          country_code       char(2),
          region             text,
          city               text,
          lat                real,
          lon                real,
          dataset_version_id bigint NOT NULL
        )
        """
    )
    op.execute("CREATE INDEX ip_geo_dbip_range ON geo.ip_geo_dbip USING gist (ip_range)")


def downgrade() -> None:
    """Удаляет схему geo и реестр AS."""
    op.execute("DROP SCHEMA IF EXISTS geo CASCADE")
    op.execute("DROP TABLE IF EXISTS routing.autonomous_system")
