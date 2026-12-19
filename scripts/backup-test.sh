#!/usr/bin/env bash
# Проверка бэкапа и восстановления (шаг 2; restore-test 10 §11.4 в малом, локально):
#   1. бэкап dev-БД образом netscope/backup в локальное хранилище rclone (вместо R2) с
#      одноразовым ключом age;
#   2. восстановление последнего дампа в чистый PostgreSQL + PostGIS (тот же образ, что в
#      проде) со сверкой ревизии Alembic и числа строк постоянных таблиц (.meta);
#   3. UNLOGGED RIB-вид и указатель версии пусты (D-26, 10 §11.6);
#   2а. ключ age передаётся как в runbook (stdin, файл 600 другого пользователя); сбой выгрузки
#      .meta и пустой ключ — ошибка и сигнал /fail, а не «успешный» бэкап;
#   4. продакшен-образ: migrate на восстановленной БД — без изменений, API отвечает /readyz,
#      а маршрут — 503 DATA_REBUILDING (до пересборки воркером).
# Источник — dev-БД compose.yaml; воркер на время проверки лучше остановить (иначе счётчики
# строк могут разойтись). На хост ничего не ставится, всё временное удаляется в конце.
set -euo pipefail

NET="netscope_default"
PGPASS_DEV="${POSTGRES_PASSWORD:-netscope}"
PGUSER_DEV="${POSTGRES_USER:-netscope}"
PGDB_DEV="${POSTGRES_DB:-netscope}"
STORE="netscope-backup-test-store"   # том «хранилища» (локальный бэкенд rclone)
KEYS="netscope-backup-test-keys"     # том с одноразовым ключом age
TARGET="netscope-restore-test-db"
API="netscope-restore-test-api"
APP_IMAGE="${APP_IMAGE:-netscope/app:local}"

cleanup() {
  local rc=$?
  if (( rc != 0 )); then
    echo "== лог целевого PostgreSQL (провал)" >&2
    docker logs --tail 30 "$TARGET" >&2 2>&1 || true
  fi
  # -v: анонимный том данных PostgreSQL удаляется вместе с контейнером.
  docker rm -f -v "$TARGET" "$API" >/dev/null 2>&1 || true
  docker volume rm -f "$STORE" "$KEYS" >/dev/null 2>&1 || true
}
trap cleanup EXIT
cleanup

docker compose up -d --wait db >/dev/null
docker build -q -f docker/backup/Dockerfile -t netscope/backup:local . >/dev/null
docker image inspect "$APP_IMAGE" >/dev/null 2>&1 || make image

BK=(docker run --rm --network "$NET"
    -v "$STORE:/store" -v "$KEYS:/keys"
    -e RCLONE_CONFIG_STORE_TYPE=local -e BACKUP_REMOTE=store:/store/pg
    -e PGPORT=5432)

echo "== ключ age (одноразовый)"
docker run --rm -v "$KEYS:/keys" -u 0 --entrypoint sh netscope/backup:local -c \
  'age-keygen -o /keys/age.key 2>/dev/null && chown -R 1000 /keys && chmod 600 /keys/age.key'
docker run --rm -v "$STORE:/store" -u 0 --entrypoint chown netscope/backup:local postgres /store
RECIPIENT="$(docker run --rm -v "$KEYS:/keys" -u 1000 --entrypoint age-keygen netscope/backup:local -y /keys/age.key)"

echo "== бэкап dev-БД"
SRC=(-e PGHOST=db -e PGUSER="$PGUSER_DEV" -e PGPASSWORD="$PGPASS_DEV" -e PGDATABASE="$PGDB_DEV")
"${BK[@]}" "${SRC[@]}" -e BACKUP_AGE_RECIPIENT="$RECIPIENT" netscope/backup:local backup
"${BK[@]}" --entrypoint sh netscope/backup:local -c 'ls -l /store/pg; head -3 /store/pg/*.meta'

echo "== сбой бэкапа — ошибка и сигнал /fail"
failed_backup() { # failed_backup <что> <настройка: команды bash перед backup> — ждём код ≠ 0, /start и /fail
  local out
  # Подмена curl пишет адреса сигналов; подмена rclone ломает только выгрузку .meta.
  if out="$("${BK[@]}" "${SRC[@]}" -e BACKUP_REMOTE=store:/store/failed -e BACKUP_AGE_RECIPIENT="$RECIPIENT" \
    -e BACKUP_HEALTHCHECK_URL=http://hc --entrypoint bash netscope/backup:local -c '
    mkdir -p /tmp/bin && export PATH="/tmp/bin:$PATH"
    printf "#!/bin/sh\nfor a; do :; done; echo SIGNAL:\$a\n" > /tmp/bin/curl
    printf "#!/bin/sh\ncase \"\$*\" in *.meta*) exit 1;; esac; exec /usr/bin/rclone \"\$@\"\n" > /tmp/bin/rclone
    chmod +x /tmp/bin/curl; '"$2"'
    netscope-db backup' 2>&1)"; then echo "FAIL: $1 — бэкап сообщил об успехе: $out" >&2; exit 1; fi
  [[ "$out" == *SIGNAL:http://hc/start* && "$out" == *SIGNAL:http://hc/fail* && "$out" != *"backup done"* ]] \
    || { echo "FAIL: $1 — нет сигналов: $out" >&2; exit 1; }
  echo "ok   $1: код ошибки и /fail"
}
failed_backup "ключ не задан" 'export BACKUP_AGE_RECIPIENT='
failed_backup "не выгружен .meta" 'chmod +x /tmp/bin/rclone'
failed_backup "БД недоступна" 'export PGHOST=127.0.0.1'
[[ -z "$("${BK[@]}" --entrypoint sh netscope/backup:local -c 'ls /store/failed 2>/dev/null')" ]] \
  || { echo "FAIL: недописанный бэкап остался в хранилище" >&2; exit 1; }

echo "== чистый PostgreSQL + PostGIS"
docker run -d --name "$TARGET" --network "$NET" --shm-size 1g \
  -e POSTGRES_USER=netscope -e POSTGRES_PASSWORD=restore -e POSTGRES_DB=netscope \
  netscope/postgres:18-postgis3 -c max_wal_size=256MB -c checkpoint_timeout=60s >/dev/null
for _ in $(seq 1 60); do
  # По TCP: временный сервер initdb слушает только unix-сокет и потом перезапускается.
  docker exec "$TARGET" pg_isready -h 127.0.0.1 -U netscope -d netscope -q 2>/dev/null && break
  sleep 2
done

echo "== восстановление последнего дампа"
docker run --rm -v "$KEYS:/keys" -u 1000 --entrypoint cat netscope/backup:local /keys/age.key \
  | docker run -i "${BK[@]:2}" --read-only --tmpfs /tmp -v /work -e PGHOST="$TARGET" -e PGUSER=netscope \
    -e PGPASSWORD=restore -e PGDATABASE=netscope netscope/backup:local restore latest

echo "== UNLOGGED пусты, реестр версий сохранён"
docker exec -i "$TARGET" psql -U netscope -d netscope -v ON_ERROR_STOP=1 -At <<'SQL'
DO $$
DECLARE r record; n bigint;
BEGIN
  FOR r IN SELECT n.nspname, c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
           WHERE c.relkind = 'r' AND c.relpersistence = 'u' AND n.nspname NOT LIKE 'pg_%' LOOP
    EXECUTE format('SELECT count(*) FROM %I.%I', r.nspname, r.relname) INTO n;
    IF n <> 0 THEN RAISE EXCEPTION 'UNLOGGED %.% не пуста: %', r.nspname, r.relname, n; END IF;
  END LOOP;
END $$;
SELECT 'unlogged tables: ' || count(*) || ', all empty' FROM pg_class WHERE relkind = 'r' AND relpersistence = 'u';
SELECT 'rib_version: ' || string_agg(status || '=' || cnt, ', ') FROM (SELECT status, count(*) cnt FROM routing.rib_version GROUP BY 1 ORDER BY 1) s;
SQL

DSN="postgresql+psycopg://netscope:restore@${TARGET}:5432/netscope"
echo "== migrate продакшен-образа на восстановленной БД"
docker run --rm --platform linux/amd64 --network "$NET" -e NETSCOPE_DATABASE_URL="$DSN" "$APP_IMAGE" migrate

echo "== API на восстановленной БД: /readyz и маршрут до пересборки"
docker run -d --name "$API" --platform linux/amd64 --network "$NET" -e NETSCOPE_DATABASE_URL="$DSN" \
  -e NETSCOPE_APP_ORIGINS=http://localhost "$APP_IMAGE" >/dev/null
probe='import sys, urllib.request as u, urllib.error as e
try:
    r = u.urlopen("http://127.0.0.1:8000" + sys.argv[1], timeout=10); print(r.status, r.read()[:200].decode())
except e.HTTPError as x:
    print(x.code, x.read()[:300].decode())'
for _ in $(seq 1 60); do
  [[ "$(docker exec "$API" python -c "$probe" /readyz 2>/dev/null)" == 200* ]] && break
  sleep 2
done
docker exec "$API" python -c "$probe" /readyz
route="$(docker exec "$API" python -c "$probe" '/v1/routes?a=AS13335&b=8.8.8.8')"
echo "$route"
[[ "$route" == 503* && "$route" == *DATA_REBUILDING* ]] || { echo "FAIL: ждали 503 DATA_REBUILDING" >&2; exit 1; }
echo "OK"
