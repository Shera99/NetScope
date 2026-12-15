"""Поиск AS по имени: trigram-индекс по ``routing.autonomous_system.as_name`` (07 §11.1).

GIN ``gin_trgm_ops`` обслуживает ``ILIKE '%…%'`` и ``similarity`` (расширение ``pg_trgm``
создано в 0001). Реестр заменяется через ``TRUNCATE`` + ``COPY``, индекс при этом сохраняется.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-16
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX autonomous_system_name_trgm ON routing.autonomous_system "
        "USING gin (as_name gin_trgm_ops)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX routing.autonomous_system_name_trgm")
