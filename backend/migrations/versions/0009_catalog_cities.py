"""Каталог (BC2): страны и города GeoNames — схема ``catalog`` (06 §7).

- ``catalog.country`` — страны из ``countryInfo.txt``: код, имя, русское имя. Геометрия
  страны (``geom_display`` эскиза 06 §7) появится вместе со слоем стран: границы на карте
  сейчас даёт подложка.
- ``catalog.city`` — города GeoNames (06 §7): ``tier`` по файлу выгрузки — ``c5000``
  (автокомплит и слой), ``c1000``/``c500`` (привязка позиций IXP, D-23). ``name_ru`` — из
  ``alternateNamesV2`` (русское предпочтительное имя).
- Поиск (07 §11.1, D-23): префикс — B-tree ``text_pattern_ops`` по ``lower()`` имён, близость
  — GIN ``gin_trgm_ops``; оба только по ``c5000`` (частичные индексы).

Каталог подменяется целиком при загрузке новой версии GeoNames (``TRUNCATE`` + ``COPY`` в
одной транзакции); индексы сохраняются.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-17
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NAMES = ("name", "asciiname", "name_ru")


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS catalog")
    op.execute(
        """
        CREATE TABLE catalog.country (
          country_code       char(2) PRIMARY KEY,
          name               text NOT NULL,
          name_ru            text,
          geonameid          bigint,
          continent          char(2),
          dataset_version_id bigint NOT NULL
        )
        """
    )
    op.execute(
        """
        CREATE TABLE catalog.city (
          geonameid          bigint PRIMARY KEY,
          name               text NOT NULL,
          asciiname          text NOT NULL,
          name_ru            text,
          country_code       char(2) NOT NULL REFERENCES catalog.country,
          admin1             text,
          population         bigint NOT NULL DEFAULT 0,
          feature_code       text NOT NULL,
          timezone           text,
          tier               text NOT NULL CHECK (tier IN ('c5000', 'c1000', 'c500')),
          geom               geometry(Point, 4326) NOT NULL,
          geo_precision      text NOT NULL DEFAULT 'city',
          dataset_version_id bigint NOT NULL
        )
        """
    )
    op.execute(
        "COMMENT ON COLUMN catalog.city.dataset_version_id IS "
        "'Версия набора GeoNames (sources.dataset_version, без FK — чужая схема); "
        "она же geo_source позиции'"
    )
    op.execute("CREATE INDEX city_geom ON catalog.city USING gist (geom)")
    op.execute("CREATE INDEX city_country ON catalog.city (country_code)")
    for column in _NAMES:
        op.execute(
            f"CREATE INDEX city_{column}_prefix ON catalog.city "
            f"(lower({column}) text_pattern_ops) WHERE tier = 'c5000'"
        )
        op.execute(
            f"CREATE INDEX city_{column}_trgm ON catalog.city "
            f"USING gin (lower({column}) gin_trgm_ops) WHERE tier = 'c5000'"
        )


def downgrade() -> None:
    op.execute("DROP SCHEMA catalog CASCADE")
