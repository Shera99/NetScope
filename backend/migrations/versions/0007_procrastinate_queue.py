"""Очередь фоновых задач procrastinate в отдельной схеме ``procrastinate`` (06 §1.1, D-04).

Схему очереди ведёт сама библиотека (06 §17 п. 6), а применяем её мы — этой миграцией,
тем же запуском, что и остальную схему. Текст схемы закреплён копией
``migrations/sql/procrastinate-3.12.0.sql`` (``procrastinate/sql/schema.sql`` версии 3.12.0):
применённая миграция не меняется, даже если в образе уже другая версия библиотеки.
При обновлении procrastinate нужна новая миграция с файлами
``procrastinate/sql/migrations/`` между версиями.

Объекты очереди создаются в схеме ``procrastinate`` (``SET LOCAL search_path`` до конца
транзакции этой миграции). Библиотека обращается к своим таблицам и функциям без схемы:

- запросы воркера — соединения воркера открываются с ``search_path=procrastinate``
  (``netscope.app.worker.app``);
- тела функций и триггеров — ``search_path`` закреплён на каждой функции схемы
  (``PIN_SEARCH_PATH``): триггеры срабатывают и в соединениях без него (psql, тесты).
  ``CREATE OR REPLACE FUNCTION`` в будущих миграциях библиотеки этот параметр
  сбрасывает — такая миграция повторяет ``PIN_SEARCH_PATH``.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-17
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SCHEMA_SQL = Path(__file__).resolve().parents[1] / "sql" / "procrastinate-3.12.0.sql"

# Закрепляет search_path на всех функциях схемы procrastinate (и триггерных тоже).
PIN_SEARCH_PATH = """
DO $$
DECLARE f regprocedure;
BEGIN
  FOR f IN
    SELECT p.oid::regprocedure FROM pg_proc p
    JOIN pg_namespace n ON n.oid = p.pronamespace
    WHERE n.nspname = 'procrastinate' AND p.prokind = 'f'
  LOOP
    EXECUTE format('ALTER FUNCTION %s SET search_path = procrastinate, pg_catalog', f);
  END LOOP;
END
$$;
"""


def upgrade() -> None:
    op.execute("CREATE SCHEMA procrastinate")
    op.execute("COMMENT ON SCHEMA procrastinate IS 'Очередь задач procrastinate (D-04)'")
    op.execute("SET LOCAL search_path TO procrastinate, pg_catalog")
    # Текст схемы идёт драйверу как есть: без параметров psycopg не разбирает «%»
    # (в RAISE библиотеки), а SQLAlchemy не ищет в нём «:имя».
    driver = cast("Any", op.get_bind().connection.driver_connection)
    driver.execute(_SCHEMA_SQL.read_text(encoding="utf-8"))
    driver.execute(PIN_SEARCH_PATH)
    op.execute("RESET search_path")


def downgrade() -> None:
    op.execute("DROP SCHEMA procrastinate CASCADE")
