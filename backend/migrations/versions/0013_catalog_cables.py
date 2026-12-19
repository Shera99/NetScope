"""Каталог (BC2): подводные кабели ``catalog.cable`` и точки высадки ``catalog.cable_landing``.

Собственный каталог NetScope (решение владельца 2026-12-20, 17 §4 D-13/D-14): факты из
открытых источников, линии построены по сетке моря и условны. Загрузка подменяет обе
таблицы целиком. ``feature_id`` — целый id объекта в тайлах. ``dataset_version_id`` — без
FK (чужая схема), ``geonameid`` — тоже: города подменяются своей загрузкой.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-20
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE catalog.cable (
          cable_id           text PRIMARY KEY CHECK (cable_id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
          feature_id         integer NOT NULL UNIQUE,
          name               text NOT NULL,
          status             text NOT NULL CHECK (status IN ('active', 'planned')),
          rfs_year           smallint,
          length_km          integer CHECK (length_km > 0),
          owners             text[] NOT NULL,
          source_urls        text[] NOT NULL CHECK (cardinality(source_urls) > 0),
          geom               geometry(MultiLineString, 4326) NOT NULL,
          dataset_version_id bigint NOT NULL
        )
        """
    )
    op.execute(
        """
        CREATE TABLE catalog.cable_landing (
          cable_id     text NOT NULL REFERENCES catalog.cable ON DELETE CASCADE,
          position     smallint NOT NULL,
          name         text NOT NULL,
          country_code character(2) NOT NULL,
          geonameid    bigint,
          geom         geometry(Point, 4326) NOT NULL,
          PRIMARY KEY (cable_id, position)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE catalog.cable_landing")
    op.execute("DROP TABLE catalog.cable")
