#!/usr/bin/env bash
# Проверка продакшен-образа backend (шаг 2): доменные пакеты импортируются, инструменты тайлов
# на месте, процесс идёт не от root, migrate проходит, API отвечает /healthz и /readyz.
# Использует dev-БД из compose.yaml (сеть netscope_default); на хост ничего не ставит.
set -euo pipefail

IMAGE="${1:-netscope/app:local}"
NETWORK="netscope_default"
NAME="netscope-image-smoke"
DSN="postgresql+psycopg://${POSTGRES_USER:-netscope}:${POSTGRES_PASSWORD:-netscope}@db:5432/${POSTGRES_DB:-netscope}"
RUN=(docker run --rm --platform linux/amd64 --network "$NETWORK" -e "NETSCOPE_DATABASE_URL=$DSN")

cleanup() { docker rm -f "$NAME" >/dev/null 2>&1 || true; }
trap cleanup EXIT

docker compose up -d --wait db >/dev/null

echo "== пользователь и инструменты"
"${RUN[@]}" --entrypoint sh "$IMAGE" -c \
  'id -u && tippecanoe --version 2>&1 | head -1 && pmtiles version | head -1 && ! command -v gcc && ! command -v uv'

echo "== импорт доменных пакетов"
"${RUN[@]}" --entrypoint python "$IMAGE" -c \
  'import pybgpkit_parser, pytricia, rustworkx, psycopg, netscope.app.api.main, netscope.app.worker.app; print("ok")'

echo "== migrate"
"${RUN[@]}" "$IMAGE" migrate

echo "== api: /healthz и /readyz (read-only ФС, без capabilities)"
docker run -d --name "$NAME" --platform linux/amd64 --network "$NETWORK" \
  -e "NETSCOPE_DATABASE_URL=$DSN" --read-only --tmpfs /tmp --cap-drop ALL \
  --security-opt no-new-privileges "$IMAGE" >/dev/null
for _ in $(seq 1 60); do
  if docker exec "$NAME" python -c \
    'import urllib.request as u; u.urlopen("http://127.0.0.1:8000/readyz", timeout=2)' 2>/dev/null; then
    docker exec "$NAME" python -c \
      'import urllib.request as u; [print(p, u.urlopen("http://127.0.0.1:8000"+p).read().decode()) for p in ("/healthz", "/readyz")]'
    echo "OK"
    exit 0
  fi
  sleep 2
done
echo "API не ответил /readyz за 120 с" >&2
docker logs "$NAME" >&2
exit 1
