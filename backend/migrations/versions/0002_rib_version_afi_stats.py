"""rib_version.afi_stats: строки и сессии версии по семействам адресов.

Валидация версии сравнивает с предыдущей число строк на одну сессию отдельно для
IPv4 и IPv6 (у сессии IPv4 ≈ 1,1 млн строк, у IPv6 ≈ 0,27 млн): так намеренная
смена набора путей не выглядит обрезанным дампом. Expand-миграция.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-15
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Добавляет колонку afi_stats: {"4": {"rows": N, "sessions": M}, "6": {...}}."""
    op.execute("ALTER TABLE routing.rib_version ADD COLUMN afi_stats jsonb")


def downgrade() -> None:
    """Удаляет колонку afi_stats."""
    op.execute("ALTER TABLE routing.rib_version DROP COLUMN afi_stats")
