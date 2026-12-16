"""Каталог (BC2): слой OSM — ЦОД и станции высадки кабелей ``catalog.osm_telecom_object``.

По 06 §7.1: отдельная таблица без слияния с IX-F, PeeringDB и другими источниками
(Collective Database ODbL); точка — сам узел или центр way/relation (``out center``).
Отличие от эскиза: вместо ``source_id``/``geo_source`` — версия выборки
(``dataset_version_id``, без FK — чужая схема); добавлен ``operator`` для подсказки.
Выборка подменяет таблицу целиком.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-17
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE catalog.osm_telecom_object (
          osm_type           text NOT NULL CHECK (osm_type IN ('node', 'way', 'relation')),
          osm_id             bigint NOT NULL,
          kind               text NOT NULL CHECK (kind IN ('data_center', 'cable_landing_station')),
          name               text,
          operator           text,
          geom               geometry(Point, 4326) NOT NULL,
          geo_precision      text NOT NULL DEFAULT 'point',
          dataset_version_id bigint NOT NULL,
          PRIMARY KEY (osm_type, osm_id)
        )
        """
    )
    op.execute("CREATE INDEX osm_telecom_geom ON catalog.osm_telecom_object USING gist (geom)")


def downgrade() -> None:
    op.execute("DROP TABLE catalog.osm_telecom_object")
