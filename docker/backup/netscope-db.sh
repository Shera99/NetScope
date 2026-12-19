#!/usr/bin/env bash
# Бэкап и восстановление БД NetScope (шаг 2, 17 §4; классы данных — 10 §11.1).
#
#   netscope-db backup            снять дамп, зашифровать, выгрузить, удалить старше срока
#   netscope-db schedule          ждать BACKUP_AT (UTC) и делать backup каждые сутки
#   netscope-db list              дампы в хранилище, от старых к новым
#   netscope-db restore [ИМЯ]     восстановить дамп (по умолчанию — последний) в пустую БД
#
# Дамп — pg_dump custom с zstd, БЕЗ данных UNLOGGED-таблиц (RIB-вид, указатель текущей
# версии): они не бэкапятся по D-26 и пересобираются воркером из MRT (10 §11.6). Рядом с
# дампом — файл .meta: время, ревизия Alembic, версия pg_dump, число строк постоянных таблиц.
#
# Окружение:
#   PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE   источник (backup) или цель (restore)
#   BACKUP_REMOTE            куда класть дампы, адрес rclone, например r2:netscope-backups/pg
#   RCLONE_CONFIG_<ИМЯ>_*    настройка удалённого хранилища rclone (см. .env.prod.example)
#   BACKUP_AGE_RECIPIENT     открытый ключ age (backup)
#   BACKUP_AGE_IDENTITY      файл закрытого ключа age (restore); не задан — ключ читается из stdin:
#                            файл с правами 600 пользователь контейнера не прочитал бы
#   BACKUP_RETENTION_DAYS    срок хранения, сутки (по умолчанию 14, 10 §11.2)
#   BACKUP_AT                время ежедневного бэкапа UTC, ЧЧ:ММ (по умолчанию 01:30)
#   BACKUP_HEALTHCHECK_URL   адрес пинга Healthchecks (необязательно): /start, успех, /fail
#   RESTORE_JOBS             параллельность pg_restore (по умолчанию 4)
set -euo pipefail

PREFIX="netscope-"
REMOTE="${BACKUP_REMOTE:?задайте BACKUP_REMOTE}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
WORK="${BACKUP_WORK_DIR:-/work}"

log() { printf '{"ts":"%s","component":"backup","msg":"%s"}\n' "$(date -u +%FT%TZ)" "$*" >&2; }

ping_hc() { # ping_hc <суффикс: "" | /start | /fail>
  [[ -n "${BACKUP_HEALTHCHECK_URL:-}" ]] || return 0
  curl -fsS -m 10 --retry 3 -o /dev/null "${BACKUP_HEALTHCHECK_URL}$1" || log "healthcheck ping failed"
}

# Число строк постоянных (logged) таблиц схем приложения: для сверки после восстановления.
# row_counts [СНИМОК] — в снимке дампа: воркер пишет и во время бэкапа, и строки, посчитанные
# не в том же снимке, дали бы ложное расхождение на исправном дампе.
row_counts() {
  { [[ -z "${1:-}" ]] || echo "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY; SET TRANSACTION SNAPSHOT '$1';"
    psql -X -At -v ON_ERROR_STOP=1 <<'SQL'
SELECT format('SELECT %L || '' '' || count(*) FROM %I.%I;', n.nspname || '.' || c.relname, n.nspname, c.relname)
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 'p') AND c.relpersistence = 'p' AND NOT c.relispartition
  AND n.nspname NOT IN ('pg_catalog', 'information_schema') AND n.nspname NOT LIKE 'pg_%'
  AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = c.oid AND d.deptype = 'e')
ORDER BY 1;
SQL
  } | psql -X -At -q -v ON_ERROR_STOP=1
}

backup_exit() { # любой сбой бэкапа: недописанное убрать из хранилища, сообщить в Healthchecks
  local rc=$?
  (( rc != 0 )) || return 0
  log "backup failed: ${BACKUP_NAME:-not started}"
  if [[ -n "${BACKUP_NAME:-}" ]]; then
    rclone deletefile "${REMOTE}/${BACKUP_NAME}.dump.age" >/dev/null 2>&1 || true
    rclone deletefile "${REMOTE}/${BACKUP_NAME}.meta" >/dev/null 2>&1 || true
  fi
  ping_hc /fail
}

# Вызывать только отдельным процессом (schedule: «if "$0" backup»): в «cmd_backup || …» bash
# отключает set -e во всей функции, и бэкап без .meta сообщил бы об успехе.
cmd_backup() {
  trap backup_exit EXIT
  ping_hc /start
  local recipient="${BACKUP_AGE_RECIPIENT:-}" ts started revision snapshot rows size
  [[ -n "$recipient" ]] || { log "BACKUP_AGE_RECIPIENT is not set"; return 1; }
  ts="$(date -u +%Y%m%dT%H%M%SZ)"
  BACKUP_NAME="${PREFIX}${ts}"
  started="$(date +%s)"
  log "backup start: ${BACKUP_NAME}"

  # Один снимок на счётчики и дамп; его держит открытая транзакция, пока жив coproc.
  coproc HOLD { psql -X -At -q -v ON_ERROR_STOP=1; }
  local hold_in="${HOLD[1]}"
  echo "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY; SELECT pg_export_snapshot();" >&"$hold_in"
  read -r -t 30 snapshot <&"${HOLD[0]}" || { log "no database snapshot"; return 1; }
  revision="$(psql -X -At -v ON_ERROR_STOP=1 -c 'SELECT version_num FROM alembic_version')"
  rows="$(row_counts "$snapshot" | sed 's/^/rows /')"
  [[ -n "$rows" ]] || { log "no tables to back up"; return 1; }

  pg_dump --format=custom --compress=zstd:6 --no-unlogged-table-data --snapshot="$snapshot" \
    | age --encrypt --recipient "${recipient}" \
    | rclone rcat "${REMOTE}/${BACKUP_NAME}.dump.age"
  exec {hold_in}>&-
  printf '%s\n' "created_at ${ts}" "alembic_revision ${revision}" \
    "pg_dump $(pg_dump --version | awk '{print $3}')" "$rows" \
    | rclone rcat "${REMOTE}/${BACKUP_NAME}.meta"
  size="$(rclone size --json "${REMOTE}/${BACKUP_NAME}.dump.age" | sed -n 's/.*"bytes":\([0-9]*\).*/\1/p')"
  log "backup done: ${BACKUP_NAME} bytes=${size} seconds=$(( $(date +%s) - started ))"
  BACKUP_NAME=  # дамп готов: сбой ниже его уже не удаляет

  # Срок хранения: дампы и .meta старше RETENTION_DAYS суток (10 §11.2, S5-65).
  rclone delete "${REMOTE}" --min-age "${RETENTION_DAYS}d" --include "${PREFIX}*" -v 2>&1 \
    | sed -n 's/.*: \(netscope-[^:]*\): Deleted.*/\1/p' | while read -r f; do log "expired: ${f}"; done
  ping_hc ""
}

cmd_list() {
  rclone lsf "${REMOTE}" --include "${PREFIX}*.dump.age" | sort
}

cmd_restore() {
  local name="${1:-}"
  local identity="${BACKUP_AGE_IDENTITY:-}"
  if [[ -z "$identity" ]]; then
    [[ ! -t 0 ]] || { log "pass the age identity on stdin: … restore latest < age.key"; return 1; }
    identity=/tmp/age.key # tmpfs: на диск ключ не попадает
    (umask 077 && cat > "$identity")
  fi
  grep -q '^AGE-SECRET-KEY-' "$identity" || { log "no age identity in ${BACKUP_AGE_IDENTITY:-stdin}"; return 1; }
  if [[ -z "${name}" || "${name}" == "latest" ]]; then
    name="$(cmd_list | tail -1)"
    [[ -n "${name}" ]] || { log "no backups in ${REMOTE}"; return 1; }
  fi

  # Только в пустую БД: восстановление поверх живых данных — не этот сценарий (RB-05).
  local tables
  tables="$(psql -X -At -c "SELECT count(*) FROM pg_tables WHERE schemaname NOT IN ('pg_catalog','information_schema','tiger','tiger_data','topology') AND schemaname NOT LIKE 'pg_%' AND tablename <> 'spatial_ref_sys'")"
  [[ "${tables}" == "0" ]] || { log "target database is not empty (${tables} tables)"; return 1; }

  local started dump
  started="$(date +%s)"
  dump="${WORK}/restore.dump"
  log "restore start: ${name}"
  rclone cat "${REMOTE}/${name}" | age --decrypt --identity "${identity}" > "${dump}"
  pg_restore --exit-on-error --no-owner --no-privileges --jobs "${RESTORE_JOBS:-4}" \
    --dbname "${PGDATABASE:-postgres}" "${dump}"
  rm -f "${dump}"
  vacuumdb --analyze-only --quiet --dbname "${PGDATABASE:-postgres}"
  log "restore done: ${name} seconds=$(( $(date +%s) - started ))"

  # Сверка с .meta: ревизия схемы и число строк постоянных таблиц.
  local meta="${WORK}/restore.meta"
  rclone copyto "${REMOTE}/${name%.dump.age}.meta" "${meta}"
  local want got
  want="$(sed -n 's/^alembic_revision //p' "${meta}")"
  got="$(psql -X -At -c 'SELECT version_num FROM alembic_version')"
  [[ "${want}" == "${got}" ]] || { log "alembic revision mismatch: ${want} != ${got}"; return 1; }
  if ! diff <(sed -n 's/^rows //p' "${meta}") <(row_counts) >&2; then
    log "row counts differ from ${name%.dump.age}.meta"
    return 1
  fi
  rm -f "${meta}"
  log "restore verified: alembic ${got}, row counts match"
}

seconds_until() { # seconds_until ЧЧ:ММ — до ближайшего такого момента UTC
  local now target
  now="$(date -u +%s)"
  target="$(date -u -d "today $1" +%s)"
  (( target > now )) || target="$(date -u -d "tomorrow $1" +%s)"
  echo $(( target - now ))
}

cmd_schedule() {
  local at="${BACKUP_AT:-01:30}"
  log "scheduler: daily at ${at} UTC, retention ${RETENTION_DAYS}d, remote ${REMOTE}"
  [[ -n "${BACKUP_AGE_RECIPIENT:-}" ]] || { log "BACKUP_AGE_RECIPIENT is not set: backups will fail"; ping_hc /fail; }
  while true; do
    sleep "$(seconds_until "${at}")" & wait $!
    if ! "$0" backup; then log "next attempt tomorrow"; fi
  done
}

trap 'exit 0' TERM INT
case "${1:-schedule}" in
  backup) cmd_backup ;;
  schedule) cmd_schedule ;;
  list) cmd_list ;;
  restore) shift; cmd_restore "${1:-}" ;;
  *) echo "usage: netscope-db backup|schedule|list|restore [NAME|latest]" >&2; exit 2 ;;
esac
