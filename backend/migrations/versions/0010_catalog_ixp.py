"""Каталог (BC2): IXP из экспортов IX-F allowlist — ``catalog.ixp``, LAN-префиксы, участники.

По эскизу 06 §7 с упрощениями шага 1:

- ключ IXP — глобальный ``ixf_id`` (IX-F), а не суррогатный ``ixp_id``: в API — ``ixf_<id>``;
- данные IXP — снимок последней загрузки её экспорта (``export_key``): загрузка подменяет
  строки IXP этого экспорта целиком; интервалов ``valid`` (история членства) пока нет;
- вместо ``source_id``/``source_set`` — версия набора (``dataset_version_id``) экспорта;
- позиция — мультиточка городов площадок (GeoNames), точность ``metro`` (06 §7.2);
  город без совпадения не позиционируется. ``city_id`` — geonameid главного города без
  внешнего ключа: каталог городов подменяется целиком (``TRUNCATE``), а позиция IXP
  считается при загрузке её экспорта.

LPM адреса по LAN-префиксам IXP — GiST ``inet_ops`` (карточка IP, разметка hop'ов).

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-17
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE catalog.ixp (
          ixf_id             int PRIMARY KEY,
          name               text NOT NULL,
          long_name          text,
          country_code       char(2),
          city_id            bigint,
          geom               geometry(MultiPoint, 4326),
          geo_precision      text NOT NULL DEFAULT 'metro',
          member_count       int NOT NULL DEFAULT 0,
          unmatched_cities   text[] NOT NULL DEFAULT '{}',
          export_key         text NOT NULL,
          dataset_version_id bigint NOT NULL
        )
        """
    )
    op.execute("CREATE INDEX ixp_export ON catalog.ixp (export_key)")
    op.execute(
        """
        CREATE TABLE catalog.ixp_lan_prefix (
          prefix  cidr NOT NULL,
          ixf_id  int NOT NULL REFERENCES catalog.ixp ON DELETE CASCADE,
          vlan_id int,
          PRIMARY KEY (prefix, ixf_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX ixp_lan_prefix_gist ON catalog.ixp_lan_prefix USING gist (prefix inet_ops)"
    )
    op.execute(
        """
        CREATE TABLE catalog.ixp_lan_member (
          address         inet NOT NULL,
          ixf_id          int NOT NULL REFERENCES catalog.ixp ON DELETE CASCADE,
          asn             bigint NOT NULL,
          is_route_server boolean NOT NULL DEFAULT false,
          PRIMARY KEY (address, ixf_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX ixp_lan_member_rs ON catalog.ixp_lan_member (asn) WHERE is_route_server"
    )


def downgrade() -> None:
    op.execute("DROP TABLE catalog.ixp_lan_member")
    op.execute("DROP TABLE catalog.ixp_lan_prefix")
    op.execute("DROP TABLE catalog.ixp")
