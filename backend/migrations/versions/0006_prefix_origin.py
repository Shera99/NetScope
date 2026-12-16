"""Префиксы и origin с интервалами (06 §8.2): ``routing.ip_prefix`` и ``routing.prefix_origin``.

- ``ip_prefix`` — реестр префиксов с суррогатным ``prefix_id``: EXCLUDE интервальной
  таблицы идёт по ``bigint``, а не по ``cidr`` (S5-26). GiST ``inet_ops`` указан явно.
- ``prefix_origin`` — интервалы (prefix, origin) с разрешением RIB-вида (``tstzrange``,
  S5-60); пишется диффом после каждой сборки версии RIB-вида. Отличие от 06 §8.2: вместо
  ``open_run_id``/``close_run_id`` (журнала ``ingest_run`` пока нет) — ``open_version`` и
  ``close_version`` (``sources.dataset_version``), как у ``as_adjacency``.

Таблица постоянная (не UNLOGGED): карточки, LPM и «цель в RIB» работают и при пересборке
RIB-вида (07 §11.4, ``DATA_REBUILDING``).

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-16
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE routing.ip_prefix (
          prefix_id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
          prefix      cidr NOT NULL UNIQUE,
          first_seen  timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX ip_prefix_gist ON routing.ip_prefix USING gist (prefix inet_ops)")
    op.execute(
        """
        CREATE TABLE routing.prefix_origin (
          prefix_id     bigint NOT NULL REFERENCES routing.ip_prefix,
          origin_asn    bigint NOT NULL,
          valid         tstzrange NOT NULL,
          n_collectors  smallint NOT NULL,
          n_peers       int NOT NULL,
          source_id     smallint NOT NULL REFERENCES sources.data_source,
          open_version  bigint NOT NULL,
          close_version bigint,
          EXCLUDE USING gist (prefix_id WITH =, origin_asn WITH =, valid WITH &&)
        )
        """
    )
    op.execute(
        "CREATE INDEX prefix_origin_cur ON routing.prefix_origin (prefix_id) WHERE upper_inf(valid)"
    )
    op.execute(
        "CREATE INDEX prefix_origin_asn_cur ON routing.prefix_origin (origin_asn) "
        "WHERE upper_inf(valid)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE routing.prefix_origin")
    op.execute("DROP TABLE routing.ip_prefix")
