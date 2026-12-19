#!/usr/bin/env bash
# Локальная проверка продакшен-стека (compose.prod.yaml) без Tunnel и без данных: стек
# поднимается, миграции проходят, nginx отдаёт SPA, маршруты SPA и проксирует /v1.
set -euo pipefail

PORT="${PROD_WEB_PORT:-8088}"
BASE="http://127.0.0.1:${PORT}"
export POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-smoke-only-password}"
export APP_ORIGIN="${APP_ORIGIN:-http://127.0.0.1:${PORT}}"
export OPERATOR_NAME="${OPERATOR_NAME:-Smoke Test}" PRIVACY_EMAIL="${PRIVACY_EMAIL:-privacy@example.org}"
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
check /readyz 200 '"status":"ok"'   # внешний пробник
check /healthz 200 '<div id="root">'   # /healthz api наружу не маршрутизируется
header() { # header <путь> <заголовок> <строка в значении>
  local value
  value="$(curl -s -D - -o /dev/null "${BASE}$1" | tr -d '\r' | grep -i "^$2:" | head -1)"
  [[ "$value" == *"$3"* ]] || { echo "FAIL $1: $2 без «$3»: ${value:-нет}" >&2; exit 1; }
  echo "ok   $1 $2 ∋ $3"
}

echo "== конфигурация nginx"
"${COMPOSE[@]}" exec -T web nginx -t
echo "== заголовки безопасности (11 §10.1)"
asset="$(curl -s "${BASE}/" | grep -o '/assets/[^"]*\.js' | head -1)"
header "$asset" cache-control 'immutable'
# Воркер MapLibre — .mjs: без типа JavaScript браузер его не запустит (карта пустая).
worker="$("${COMPOSE[@]}" exec -T web sh -c 'cd /srv/www/assets && ls maplibre-gl-worker-*.mjs')"
header "/assets/$worker" content-type text/javascript
for path in / /as/13335 "$asset" /v1/sources /v1/docs; do
  header "$path" x-content-type-options nosniff
  header "$path" x-frame-options DENY
  header "$path" referrer-policy strict-origin-when-cross-origin
  header "$path" strict-transport-security max-age=
  header "$path" permissions-policy 'camera=()'
done
header /readyz cache-control no-store
header / content-security-policy "script-src 'self';"
header / content-security-policy "frame-ancestors 'none'"
header /v1/sources content-security-policy "default-src 'none'"
header /v1/docs content-security-policy 'https://cdn.jsdelivr.net'
header "/assets/no-such-chunk.js" cache-control no-store   # 404 не должен осесть в CDN на год
# Сжатие делает ETag слабым (W/"…"): с ним клиент всё равно должен получить 304.
etag="$(curl -s -D - -o /dev/null -H 'Accept-Encoding: gzip' "${BASE}/v1/sources" | tr -d '\r' | sed -n 's/^etag: //Ip')"
[[ "$etag" == W/* ]] || { echo "FAIL: ответ не сжат, ETag: ${etag:-нет}" >&2; exit 1; }
code="$(curl -s -o /dev/null -w '%{http_code}' -H 'Accept-Encoding: gzip' -H "If-None-Match: $etag" "${BASE}/v1/sources")"
[[ "$code" == 304 ]] || { echo "FAIL: повтор с $etag: $code, ждали 304" >&2; exit 1; }
echo "ok   304 на сжатый ответ"
echo "== nginx находит api после замены контейнера"
ip_of() { docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$("${COMPOSE[@]}" ps -q api)"; }
before="$(ip_of)"
"${COMPOSE[@]}" rm -sf api >/dev/null 2>&1
# Прежний адрес занимает другой контейнер, как monitor или worker при выкладке.
docker run -d --rm --name netscope-smoke-ip --network netscope-prod_default --ip "$before" \
  --entrypoint sleep netscope/web:local 300 >/dev/null 2>&1 \
  || docker run -d --rm --name netscope-smoke-ip --network netscope-prod_default \
    --entrypoint sleep netscope/web:local 300 >/dev/null
"${COMPOSE[@]}" up -d --wait --no-deps api >/dev/null 2>&1
after="$(ip_of)"
docker rm -f netscope-smoke-ip >/dev/null
[[ "$before" != "$after" ]] || { echo "FAIL: адрес api не сменился, проверка не состоялась" >&2; exit 1; }
sleep 6 # срок записи DNS в nginx — 5 с
check /v1/sources 200 '"data"'
echo "== логи без личных данных (11 §12.2, /privacy)"
probe() { # запрос с метками в адресе, заголовках и User-Agent
  curl -s -o /dev/null -A probe-agent -H 'X-Forwarded-For: 203.0.113.77' -H 'CF-Connecting-IP: 203.0.113.77' \
    -e 'https://ref.example/probe-ref' "${BASE}$1"
}
probe '/v1/routes?a=198.51.100.77&b=192.0.2.77'
probe '/ip/198.51.100.77'
# При недоступном api nginx пишет ошибку со строкой запроса — её тоже быть не должно.
"${COMPOSE[@]}" stop api >/dev/null 2>&1
probe '/v1/routes?a=198.51.100.77&b=192.0.2.77'
"${COMPOSE[@]}" up -d --wait api >/dev/null 2>&1
logs="$("${COMPOSE[@]}" logs --no-color web api)"
grep -q '"logger":"nginx"' <<<"$logs" || { echo "FAIL: нет access-лога nginx" >&2; exit 1; }
if grep -E '203\.0\.113\.77|198\.51\.100\.77|192\.0\.2\.77|probe-(agent|ref)' <<<"$logs"; then
  echo "FAIL: в логах личные данные" >&2; exit 1
fi
echo "ok   в логах web и api нет IP, запроса, Referer и User-Agent"
echo "== мониторинг: в пустом стеке без воркера он обязан найти проблемы"
report="$("${COMPOSE[@]}" run --rm -T monitor monitor --once 2>/dev/null)" && { echo "FAIL: проблем не найдено" >&2; exit 1; }
for want in 'воркер не запущен' 'RIB-вида нет'; do
  grep -q "$want" <<<"$report" || { echo "FAIL: мониторинг не сообщил «$want»: $report" >&2; exit 1; }
done
if grep -E 'проверка не выполнена|api /readyz' <<<"$report"; then echo "FAIL: мониторинг не работает" >&2; exit 1; fi
echo "ok   $(wc -l <<<"$report" | tr -d ' ') строк отчёта"
echo "OK"
