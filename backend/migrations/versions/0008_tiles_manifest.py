"""Тайлы (BC8): манифест слоёв ``tiles.tile_manifest`` и артефакты ``sources.artifact`` (06 §6.2).

- ``sources.artifact`` и ``sources.artifact_lineage`` — по 06 §6.2: файл PMTiles и версии
  наборов, из которых он собран (по lineage при отзыве ищутся файлы для снятия).
- ``tiles.tile_manifest`` — версии манифеста слоёв (06 §1.1, BC8). ``body`` — та же запись,
  что файл ``current.json`` (07 §11.6): её отдаёт ``GET /v1/map/layers``. Опубликована одна
  версия; прежние — ``superseded`` и хранятся до ``keep_until`` (≥ 7 суток, D-08).

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-17
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE sources.artifact (
          artifact_id     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
          artifact_type   text NOT NULL CHECK (artifact_type IN ('pmtiles', 'mv', 'snapshot')),
          ref             text NOT NULL,
          output_class    text NOT NULL CHECK (output_class IN ('per_object', 'aggregate', 'bulk')),
          built_at        timestamptz NOT NULL,
          withdrawn_at    timestamptz,
          withdraw_reason text,
          UNIQUE (artifact_type, ref)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE sources.artifact_lineage (
          artifact_id        bigint NOT NULL REFERENCES sources.artifact,
          dataset_version_id bigint NOT NULL REFERENCES sources.dataset_version,
          PRIMARY KEY (artifact_id, dataset_version_id)
        )
        """
    )
    op.execute("CREATE INDEX ON sources.artifact_lineage (dataset_version_id)")
    op.execute("CREATE SCHEMA IF NOT EXISTS tiles")
    op.execute(
        """
        CREATE TABLE tiles.tile_manifest (
          manifest_version int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
          status           text NOT NULL CHECK (status IN ('published', 'superseded', 'withdrawn')),
          body             jsonb NOT NULL,
          artifact_ids     bigint[] NOT NULL DEFAULT '{}',
          published_at     timestamptz NOT NULL,
          keep_until       timestamptz
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX tile_manifest_one_published ON tiles.tile_manifest ((true)) "
        "WHERE status = 'published'"
    )
    op.execute(
        "COMMENT ON COLUMN tiles.tile_manifest.artifact_ids IS "
        "'PMTiles манифеста: sources.artifact (без FK — чужая схема)'"
    )


def downgrade() -> None:
    op.execute("DROP SCHEMA tiles CASCADE")
    op.execute("DROP TABLE sources.artifact_lineage")
    op.execute("DROP TABLE sources.artifact")
