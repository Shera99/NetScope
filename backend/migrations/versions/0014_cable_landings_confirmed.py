"""Каталог (BC2): признак подтверждённости городов высадки у ``catalog.cable``.

``landings_confirmed = false`` — часть показанных городов источники не подтверждают (известна
только страна или сведения косвенные); карточка кабеля это подписывает (2026-12-22).

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-22
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE catalog.cable ADD COLUMN landings_confirmed boolean NOT NULL DEFAULT true"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE catalog.cable DROP COLUMN landings_confirmed")
