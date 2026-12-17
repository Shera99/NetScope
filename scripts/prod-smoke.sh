#!/usr/bin/env bash
# Локальная проверка продакшен-стека (compose.prod.yaml) без Tunnel и без данных: стек
# поднимается, миграции проходят, nginx отдаёт SPA, маршруты SPA и проксирует /v1.
set -euo pipefail

PORT="${PROD_WEB_PORT:-8088}"
BASE="http://127.0.0.1:${PORT}"
export POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-smoke-only-password}"
export APP_ORIGIN="${APP_ORIGIN:-http://127.0.0.1:${PORT}}"
COMPOSE=(docker compose -f compose.prod.yaml)

"${COMPOSE[@]}" up -d --build --wait db api web

check() { # check <путь> <ожидаемый код> [строка в теле]
  local body code
  body="$(curl -s -o - -w '\n%{http_code}' "${BASE}$1")"
  code="${body##*$'\n'}"
  [[ "$code" == "$2" ]] || { echo "FAIL $1: HTTP $code, ждали $2" >&2; exit 1; }
  if [[ -n "${3:-}" && "$body" != *"$3"* ]]; then echo "FAIL $1: нет «$3»" >&2; exit 1; fi
  echo "ok   $1 → $code"
}

check / 200 '<div id="root">'
check /as/13335 200 '<div id="root">'
check /v1/sources 200 '"data"'
check /v1/openapi.json 200 '"openapi"'
check /healthz 200 '<div id="root">'   # /healthz api наружу не маршрутизируется
echo "== заголовки /assets"
asset="$(curl -s "${BASE}/" | grep -o '/assets/[^"]*\.js' | head -1)"
curl -sI "${BASE}${asset}" | grep -i '^cache-control'
echo "OK"
