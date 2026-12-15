"""Схемы sources и routing: реестр источников, версии данных, сессии и версии RIB-вида.

Упрощение плана вдвоём (17 §4, D-29): лицензия хранится прямо в ``data_source``,
без ``license_profile`` и ``license_grant``; поля выбраны так, чтобы полный
механизм добавлялся expand-миграцией.

Отличие от 06 §8.3: ``vantage_peer`` уникален по (collector, peer_ip, afi), а не по
(collector, peer_ip). Одна BGP-сессия коллектора несёт и IPv4, и IPv6 (например,
peer с IPv4-адресом отдаёт IPv6-префиксы), а набор путей отбирается по семействам
раздельно (08 §5.2), поэтому peer_id — это сессия в разрезе семейства.

Таблицы самой версии RIB-вида (``rib_view_v{N}``, ``as_path_v{N}``,
``rib_prefix_v{N}``) создаёт код ingest, а не Alembic (06 §8.4).

Revision ID: 0001
Revises:
Create Date: 2026-12-15
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Создаёт расширения, схемы и таблицы реестра источников и маршрутизации."""
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE SCHEMA IF NOT EXISTS sources")
    op.execute("CREATE SCHEMA IF NOT EXISTS routing")

    op.execute(
        """
        CREATE TABLE sources.data_source (
          source_id   smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
          code        text NOT NULL UNIQUE,
          name        text NOT NULL,
          kind        text NOT NULL CHECK (kind IN ('external', 'derived')),
          license     text NOT NULL,
          terms_url   text NOT NULL,
          attribution text NOT NULL,
          allowed_use text NOT NULL,
          status      text NOT NULL DEFAULT 'active'
                      CHECK (status IN ('planned', 'active', 'suspended', 'withdrawn'))
        )
        """
    )
    op.execute(
        """
        CREATE TABLE sources.dataset_version (
          dataset_version_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
          source_id     smallint NOT NULL REFERENCES sources.data_source,
          version_label text NOT NULL,
          data_as_of    timestamptz NOT NULL,
          collected_at  timestamptz NOT NULL DEFAULT now(),
          row_counts    jsonb,
          status        text NOT NULL CHECK (status IN
                          ('building', 'validating', 'published', 'retired', 'failed')),
          UNIQUE (source_id, version_label)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE sources.dataset_version_input (
          dataset_version_id       bigint NOT NULL REFERENCES sources.dataset_version,
          input_dataset_version_id bigint NOT NULL REFERENCES sources.dataset_version,
          PRIMARY KEY (dataset_version_id, input_dataset_version_id)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE sources.data_release (
          release_id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
          -- rib_version: routing.rib_version.dataset_version_id (без FK: чужая схема)
          rib_version     bigint NOT NULL,
          graph_version   bigint,            -- топологический набор; NULL, пока его нет (шаг 0)
          source_versions jsonb NOT NULL DEFAULT '{}'::jsonb,
          published_at    timestamptz NOT NULL DEFAULT now()
        )
        """
    )

    op.execute(
        """
        CREATE TABLE routing.vantage_peer (
          peer_id      smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
          collector    text NOT NULL,
          peer_asn     bigint NOT NULL,
          peer_ip      inet NOT NULL,
          afi          smallint NOT NULL CHECK (afi IN (4, 6)),
          full_feed    boolean NOT NULL,
          feed_set     text NOT NULL CHECK (feed_set IN ('path', 'topology')),
          peer_country char(2),
          active       boolean NOT NULL DEFAULT true,
          first_seen   timestamptz NOT NULL DEFAULT now(),
          last_seen    timestamptz NOT NULL DEFAULT now(),
          UNIQUE (collector, peer_ip, afi)
        )
        """
    )
    op.execute("CREATE SEQUENCE routing.rib_table_suffix_seq")
    op.execute(
        """
        CREATE TABLE routing.rib_version (
          dataset_version_id   bigint PRIMARY KEY REFERENCES sources.dataset_version,
          table_suffix         int NOT NULL UNIQUE,
          status               text NOT NULL
                               CHECK (status IN ('building', 'published', 'lost', 'dropped')),
          row_count            bigint,
          peer_count           int,
          prefix_count         int,
          path_count           int,
          discarded_rows       bigint,
          checksum             bytea,
          collector_dump_times jsonb,
          build_seconds        real,
          published_at         timestamptz
        )
        """
    )
    op.execute(
        """
        CREATE UNLOGGED TABLE routing.current_rib_version (
          singleton          boolean PRIMARY KEY DEFAULT true CHECK (singleton),
          dataset_version_id bigint NOT NULL,
          table_suffix       int NOT NULL,
          switched_at        timestamptz NOT NULL
        )
        """
    )


def downgrade() -> None:
    """Удаляет схемы routing и sources вместе с таблицами версий RIB-вида."""
    op.execute("DROP SCHEMA IF EXISTS routing CASCADE")
    op.execute("DROP SCHEMA IF EXISTS sources CASCADE")
