#!/usr/bin/env bash
# Выкладка NetScope на сервере (docs/runbooks/server.md). Запускается в каталоге репозитория
# на сервере по команде владельца; реестра образов нет — образы собираются здесь (17 §4, D-25).
#
#   scripts/deploy.sh [<коммит|ветка>] [--rebuild] [--force]
#
# Без аргумента — origin/main. Откат — та же команда с прежним коммитом: его образы хранятся
# (KEEP последних выкладок), сборки не будет.
#   --rebuild  собрать образы заново (сменились TILES_ORIGIN, OPERATOR_NAME, PRIVACY_EMAIL;
#              обновление базовых образов);
#   --force    не ждать конца тяжёлой загрузки: прерванная начнётся заново.
#
# Порядок: проверки → сборка (сайт работает на прежних образах) → миграции → замена
# контейнеров → проверка сайта. Схема БД назад не откатывается (expand/contract, 10 §7.3):
# если миграций БД нет в выбранном коммите, migrate пропускается.
set -euo pipefail

KEEP=3
ENV_FILE=.env.prod
LOG=.deploy.log # история выкладок: время и коммит
COMPOSE=(docker compose -f compose.prod.yaml --env-file "$ENV_FILE")
IMAGES=(netscope/app netscope/web netscope/backup netscope/tiles-sync)

die() { echo "ОШИБКА: $*" >&2; exit 1; }
step() { echo "== $*"; }

env_value() { # env_value <имя> — значение из .env.prod (пусто, если нет)
  sed -n "s/^$1=//p" "$ENV_FILE" | tail -1
}

psql_db() { # psql_db <SQL> — запрос к рабочей БД
  "${COMPOSE[@]}" exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -AtX -v ON_ERROR_STOP=1 -c "$1"' sh "$1" </dev/null
}

check_env() {
  [[ -f "$ENV_FILE" ]] || die "нет $ENV_FILE: скопируйте .env.prod.example и заполните"
  local mode name value empty=""
  mode="$(stat -c %a "$ENV_FILE")"
  [[ "$mode" == 600 ]] || die "$ENV_FILE читают другие пользователи (права $mode): chmod 600 $ENV_FILE"
  for name in POSTGRES_PASSWORD APP_ORIGIN OPERATOR_NAME PRIVACY_EMAIL; do
    [[ -n "$(env_value "$name")" ]] || die "в $ENV_FILE пусто: $name"
  done
  for name in APP_ORIGIN TILES_ORIGIN; do
    value="$(env_value "$name")"
    [[ "$value" != *netscope.example* ]] || die "$name в $ENV_FILE — значение из примера"
  done
  for name in APP_IMAGE WEB_IMAGE BACKUP_IMAGE TILES_SYNC_IMAGE; do
    [[ -z "$(env_value "$name")${!name:-}" ]] || die "$name задан: выкладка управляет образами сама"
  done
  for name in CLOUDFLARE_TUNNEL_TOKEN TILES_ORIGIN TILES_BUCKET R2_ENDPOINT R2_TILES_ACCESS_KEY_ID \
    R2_TILES_SECRET_ACCESS_KEY CF_ZONE_ID CF_PURGE_TOKEN BACKUP_AGE_RECIPIENT R2_BACKUP_ACCESS_KEY_ID \
    R2_BACKUP_SECRET_ACCESS_KEY BACKUP_HEALTHCHECK_URL HEALTHCHECK_SERVER_URL HEALTHCHECK_DATA_URL; do
    [[ -n "$(env_value "$name")" ]] || empty+=" $name"
  done
  [[ -z "$empty" ]] || echo "внимание: пусты${empty} — эти части работать не будут"
}

images_exist() { # images_exist <тег>
  local image
  for image in "${IMAGES[@]}"; do
    docker image inspect "$image:$1" >/dev/null 2>&1 || return 1
  done
}

tag_images() { # tag_images <откуда> <куда>
  local image
  for image in "${IMAGES[@]}"; do docker tag "$image:$1" "$image:$2"; done
}

prune_images() { # оставляет образы KEEP последних выкладок
  local keep image tag
  keep="$(awk '{print $2}' "$LOG" | tac | awk '!seen[$0]++' | head -n "$KEEP")"
  for image in "${IMAGES[@]}"; do
    while read -r tag; do
      [[ "$tag" =~ ^[0-9a-f]{12}$ ]] || continue
      grep -qx "$tag" <<<"$keep" || docker rmi "$image:$tag" >/dev/null || true
    done < <(docker image ls --format '{{.Tag}}' "$image")
  done
  docker image prune -f >/dev/null
}

busy_work() { # что прервёт замена контейнеров: загрузка воркера или бэкап; пусто — ничего
  local jobs
  if [[ "$(psql_db "SELECT to_regclass('procrastinate.procrastinate_jobs') IS NOT NULL")" == t ]]; then
    jobs="$(psql_db "SELECT string_agg(task_name, ', ') FROM procrastinate.procrastinate_jobs WHERE status = 'doing' AND queue_name = 'ingest'")"
    [[ -z "$jobs" ]] || echo "загрузка: $jobs"
  fi
  if [[ "$(psql_db "SELECT count(*) FROM pg_stat_activity WHERE application_name = 'pg_dump'")" != 0 ]]; then
    echo "бэкап"
  fi
}

release_failed() { # release_failed <причина> <прежний коммит>
  "${COMPOSE[@]}" ps -a >&2 || true
  "${COMPOSE[@]}" logs --tail 30 api web >&2 || true
  [[ -z "$2" ]] || die "$1. Откат: scripts/deploy.sh $2"
  die "$1"
}

main() {
  local ref=origin/main rebuild=0 force=0
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --rebuild) rebuild=1 ;;
      --force) force=1 ;;
      -*) die "неизвестный ключ: $1" ;;
      *) ref="$1" ;;
    esac
    shift
  done
  cd "$(dirname "${BASH_SOURCE[0]}")/.."
  exec 9>.deploy.lock
  flock -n 9 || die "выкладка уже идёт"

  step "проверки"
  check_env
  [[ -z "$(git status --porcelain --untracked-files=no)" ]] || die "в репозитории на сервере есть правки: git status"
  git fetch --quiet --prune origin
  # Имя ветки — это ветка на GitHub, а не её старая копия на сервере.
  if git rev-parse -q --verify "origin/$ref^{commit}" >/dev/null; then ref="origin/$ref"; fi
  local sha tag previous running=0
  sha="$(git rev-parse -q --verify "$ref^{commit}")" || die "нет такого коммита: $ref"
  tag="${sha:0:12}"
  touch "$LOG"
  previous="$(awk -v t="$tag" '$2 != t {p = $2} END {print p}' "$LOG")"
  echo "коммит: $(git log -1 --format='%h %s' "$sha"); прежняя выкладка: ${previous:-нет}"

  if [[ -n "$("${COMPOSE[@]}" ps -q --status running db)" ]]; then running=1; fi
  local busy
  if ((running && !force)); then
    busy="$(busy_work)"
    [[ -z "$busy" ]] || die "идёт $busy: дождитесь конца или повторите с --force"
  fi

  local head
  head="$(git rev-parse HEAD)"
  git checkout --quiet --detach "$sha"
  if ((rebuild)) || ! images_exist "$tag"; then
    step "сборка образов"
    local pull=()
    ((!rebuild)) || pull=(--pull) # заодно свежие базовые образы
    # Без аттестаций: в них время сборки, и образ PostgreSQL менялся бы при каждой выкладке —
    # БД перезапускалась бы без причины.
    if ! BUILDX_NO_DEFAULT_ATTESTATIONS=1 "${COMPOSE[@]}" build "${pull[@]}"; then
      # compose.prod.yaml в каталоге должен соответствовать работающим контейнерам.
      git checkout --quiet --detach "$head"
      die "сборка не удалась, работает прежняя версия"
    fi
    tag_images local "$tag"
  else
    step "образы $tag уже собраны"
    tag_images "$tag" local
  fi

  # Сборка идёт до 20 минут: за это время могла начаться загрузка.
  if ((running && !force)); then
    busy="$(busy_work)"
    if [[ -n "$busy" ]]; then
      git checkout --quiet --detach "$head"
      die "образы собраны, но началось: $busy. Повторите позже (сборки не будет) или с --force"
    fi
  fi

  step "запуск"
  local services=(api worker monitor web backup tiles-sync)
  local profile=()
  if [[ -n "$(env_value CLOUDFLARE_TUNNEL_TOKEN)" ]]; then
    profile=(--profile tunnel)
    services+=(cloudflared)
  fi
  "${COMPOSE[@]}" up -d --no-build --wait db
  local revision="" up=("${COMPOSE[@]}" "${profile[@]}" up -d --no-build)
  if [[ -n "$(psql_db "SELECT to_regclass('public.alembic_version')")" ]]; then
    revision="$(psql_db 'SELECT version_num FROM public.alembic_version')"
  fi
  if [[ -n "$revision" ]] && ! grep -rqE "^revision[^=]*= *[\"']${revision}[\"']" backend/migrations/versions; then
    echo "внимание: схема БД новее кода (ревизия $revision) — миграции пропущены"
    up+=(--no-deps)
  else
    # Сначала миграции: при их сбое прежние контейнеры продолжают работать.
    "${COMPOSE[@]}" run --rm -T migrate </dev/null
  fi
  # Запись до замены: с этого момента прежних контейнеров нет, откатываться — к предыдущему.
  echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $tag" >> "$LOG"
  # web ждёт готовности api: api не поднялся — up возвращает ошибку.
  "${up[@]}" "${services[@]}" || release_failed "контейнеры не запустились" "$previous"

  step "проверка сайта"
  local base ok=0
  base="$(env_value PROD_WEB_PORT)"
  base="http://127.0.0.1:${base:-8088}"
  for _ in $(seq 1 60); do
    if [[ "$(curl -fsS -m 5 "$base/readyz" 2>/dev/null)" == *'"status":"ok"'* \
      && "$(curl -fsS -m 5 "$base/" 2>/dev/null)" == *'<div id="root">'* \
      && "$(curl -fsS -m 5 "$base/v1/sources" 2>/dev/null)" == *'"data"'* ]]; then ok=1; break; fi
    sleep 2
  done
  ((ok)) || release_failed "сайт не отвечает" "$previous"
  prune_images
  echo "OK: выложен $tag"
  if [[ -n "$previous" ]]; then echo "откат: scripts/deploy.sh $previous"; fi
}

# Всё тело — в функциях, вызов в последней строке: checkout меняет этот файл на ходу.
main "$@"; exit
