"""Edge (BC11): журнал аудита ``edge.audit_event`` — append-only, секции по месяцу.

DDL — по 06 §12 и 11 §9.2. Отличия шага 2 (17 §5, решение владельца 2026-12-17):

- ``actor_type`` допускает ``anonymous``: в атласе нет аккаунтов, а событие (например,
  ``SOURCE_NOT_DISPLAYABLE``) вызвал анонимный запрос;
- ``ip_hmac`` и ``ip_prefix`` есть в схеме, но на шаге 2 не заполняются: атлас не хранит
  персональных данных (17 §4, D-17/D-31), ключа псевдонимов IP ещё нет;
- роли ``ns_api``/``ns_audit_reader`` не созданы (одна роль БД на шаге 2), поэтому
  append-only держит триггер: ``UPDATE``, ``DELETE`` и ``TRUNCATE`` отклоняются для всех,
  кроме владельца, который явно отключит триггер (миграция, разбор инцидента);
- WORM-выгрузки нет: журнал попадает в суточный ``pg_dump`` (10 §11, 17 §4).

Секции создаёт функция ``edge.ensure_audit_partitions(months_ahead)``: миграция — на
текущий и два следующих месяца, дальше — суточная задача воркера (``edge.public``).

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-17
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS edge")
    op.execute(
        """
        CREATE TABLE edge.audit_event (
          id            bigint GENERATED ALWAYS AS IDENTITY,
          ts            timestamptz NOT NULL DEFAULT now(),
          actor_type    text NOT NULL
                        CHECK (actor_type IN ('anonymous', 'user', 'api_key', 'admin', 'system')),
          actor_id      text,
          action        text NOT NULL,
          decision      text CHECK (decision IN ('allow', 'deny')),
          rule_id       text,
          resource_type text,
          resource_id   text,
          payload       jsonb NOT NULL DEFAULT '{}'::jsonb,
          ip_hmac       bytea,
          ip_prefix     inet,
          PRIMARY KEY (ts, id)
        ) PARTITION BY RANGE (ts)
        """
    )
    # Append-only (06 §12): изменение и удаление строк отклоняются. Строчный триггер на
    # секционированной таблице наследуется секциями; TRUNCATE — триггер уровня оператора,
    # его функция секций вешает на каждую секцию (TRUNCATE секции минует родителя).
    op.execute(
        """
        CREATE FUNCTION edge.audit_event_append_only() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
          RAISE EXCEPTION 'edge.audit_event is append-only (% rejected)', TG_OP
            USING ERRCODE = 'insufficient_privilege';
        END
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER audit_event_no_change
        BEFORE UPDATE OR DELETE ON edge.audit_event
        FOR EACH ROW EXECUTE FUNCTION edge.audit_event_append_only()
        """
    )
    op.execute(
        """
        CREATE TRIGGER audit_event_no_truncate
        BEFORE TRUNCATE ON edge.audit_event
        FOR EACH STATEMENT EXECUTE FUNCTION edge.audit_event_append_only()
        """
    )
    # Секции по месяцу UTC: audit_event_y2026m12 = [2026-12-01, 2027-01-01).
    # Повторный вызов безопасен; возвращает число созданных секций.
    op.execute(
        """
        CREATE FUNCTION edge.ensure_audit_partitions(months_ahead integer)
        RETURNS integer
        LANGUAGE plpgsql
        SET search_path = pg_catalog, pg_temp
        AS $$
        DECLARE
          first_month date := date_trunc('month', now() AT TIME ZONE 'UTC')::date;
          lo date;
          hi date;
          part text;
          created integer := 0;
        BEGIN
          FOR i IN 0..months_ahead LOOP
            lo := (first_month + make_interval(months => i))::date;
            hi := (lo + interval '1 month')::date;
            part := format('audit_event_y%sm%s', to_char(lo, 'YYYY'), to_char(lo, 'MM'));
            IF to_regclass(format('edge.%I', part)) IS NULL THEN
              EXECUTE format(
                'CREATE TABLE edge.%I PARTITION OF edge.audit_event '
                'FOR VALUES FROM (%L) TO (%L)',
                part, lo::timestamp AT TIME ZONE 'UTC', hi::timestamp AT TIME ZONE 'UTC'
              );
              EXECUTE format(
                'CREATE TRIGGER audit_event_no_truncate BEFORE TRUNCATE ON edge.%I '
                'FOR EACH STATEMENT EXECUTE FUNCTION edge.audit_event_append_only()',
                part
              );
              created := created + 1;
            END IF;
          END LOOP;
          RETURN created;
        END
        $$
        """
    )
    op.execute("SELECT edge.ensure_audit_partitions(2)")
    op.execute("CREATE INDEX audit_event_action_ts ON edge.audit_event (action, ts DESC)")


def downgrade() -> None:
    # DROP не вызывает триггеры строк и TRUNCATE: схема удаляется целиком.
    op.execute("DROP SCHEMA edge CASCADE")
