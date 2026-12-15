"""Топологический набор: соседство AS с интервалами и позиции AS (06 §8.5, 08 §5.5).

- ``routing.as_adjacency`` — рёбра AS по всем сессиям коллекторов, раз в сутки;
  интервал ``valid`` (разрешение 24 ч), ``position_stats`` — кто ближе к peer'у.
  EXCLUDE по (asn_a, asn_b, valid) требует ``btree_gist`` — только по bigint и
  daterange, никогда по inet/cidr (ADF §1).
- ``routing.as_position`` — текущие позиции AS: наблюдения на транзитной позиции,
  как origin, transit degree. Отдельно от ``autonomous_system``, потому что реестр
  AS заменяется целиком загрузчиком iptoasn (отличие от 06 §8.1, где эти поля в
  ``autonomous_system``).

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-16
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Создаёт соседство AS с интервалами и таблицу позиций AS."""
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute(
        """
        CREATE TABLE routing.as_adjacency (
          asn_a          bigint NOT NULL,
          asn_b          bigint NOT NULL,
          valid          daterange NOT NULL,
          n_collectors   smallint NOT NULL,
          n_peers        int NOT NULL,
          first_seen     date NOT NULL,
          last_seen      date NOT NULL,
          position_stats jsonb NOT NULL,
          open_version   bigint,
          close_version  bigint,
          CHECK (asn_a < asn_b),
          EXCLUDE USING gist (asn_a WITH =, asn_b WITH =, valid WITH &&)
        ) WITH (fillfactor = 85)
        """
    )
    op.execute(
        "CREATE INDEX as_adjacency_open_a ON routing.as_adjacency (asn_a) WHERE upper_inf(valid)"
    )
    op.execute(
        "CREATE INDEX as_adjacency_open_b ON routing.as_adjacency (asn_b) WHERE upper_inf(valid)"
    )
    op.execute(
        """
        CREATE TABLE routing.as_position (
          asn                bigint PRIMARY KEY,
          n_transit          int NOT NULL,
          n_origin           int NOT NULL,
          transit_degree     int NOT NULL,
          dataset_version_id bigint NOT NULL REFERENCES sources.dataset_version
        )
        """
    )


def downgrade() -> None:
    """Удаляет таблицы топологического набора."""
    op.execute("DROP TABLE IF EXISTS routing.as_position")
    op.execute("DROP TABLE IF EXISTS routing.as_adjacency")
