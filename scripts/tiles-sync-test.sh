#!/usr/bin/env bash
# Проверка выгрузки тайлов (docker/tiles-sync) на настоящем S3 API: Versity S3 Gateway вместо
# R2 и заглушка вместо API очистки Cloudflare. Проверяется: порядок и заголовки, повтор без
# выгрузок (и без случайных удалений при длинном списке файлов), удаление и очистка CDN при отзыве, сбой очистки с повтором, защита от пустого
# тома, CORS и Range. Всё временное удаляется в конце, на хост ничего не ставится.
set -euo pipefail

NET=netscope-tiles-test
S3=netscope-tiles-test-s3
CF=netscope-tiles-test-cf
VOL=netscope-tiles-test-src
STATE=netscope-tiles-test-state
IMG=netscope/tiles-sync:local
# v1.12.0
S3_IMAGE=versity/versitygw@sha256:6c597c8e9f7aa4ea25ebc1c414349949d1b385a08eac84705e1ec2a876bb8158
SITE=https://site.example

cleanup() {
  docker rm -f -v "$S3" "$CF" >/dev/null 2>&1 || true
  docker volume rm -f "$VOL" "$STATE" >/dev/null 2>&1 || true
  docker network rm "$NET" >/dev/null 2>&1 || true
}
trap cleanup EXIT
cleanup
fail() { echo "FAIL: $*" >&2; exit 1; }
ok() { echo "ok   $*"; }

docker build -q -f docker/tiles-sync/Dockerfile -t "$IMG" . >/dev/null
docker network create "$NET" >/dev/null
docker run -d --name "$S3" --network "$NET" -e ROOT_ACCESS_KEY_ID=testuser -e ROOT_SECRET_ACCESS_KEY=testpassword \
  --entrypoint sh "$S3_IMAGE" -c 'mkdir -p /data && exec versitygw --port :9000 posix /data' >/dev/null
# Заглушка Cloudflare: пишет тела запросов; /fail/… отвечает 500.
docker run -d --name "$CF" --network "$NET" python:3.14-slim-trixie python -uc '
import http.server as h
class H(h.BaseHTTPRequestHandler):
    def do_POST(s):
        b = s.rfile.read(int(s.headers["Content-Length"])).decode()
        bad = s.path.startswith("/fail")
        print("BAD" if bad else "PURGE", s.path, s.headers["Authorization"], b)
        s.send_response(500 if bad else 200); s.end_headers()
    def log_message(s, *a): pass
h.HTTPServer(("", 80), H).serve_forever()' >/dev/null

src() { docker run --rm -v "$VOL:/src" -u 0 --entrypoint bash "$IMG" -c "cd /src && $1"; }
RC=(-e RCLONE_CONFIG_R2_TYPE=s3 -e RCLONE_CONFIG_R2_PROVIDER=Other -e "RCLONE_CONFIG_R2_ENDPOINT=http://$S3:9000"
    -e RCLONE_CONFIG_R2_ACCESS_KEY_ID=testuser -e RCLONE_CONFIG_R2_SECRET_ACCESS_KEY=testpassword)
CF_PATH=
sync() {
  docker run --rm --network "$NET" --read-only --tmpfs /tmp --cap-drop ALL -v "$VOL:/src:ro" -v "$STATE:/state" \
    "${RC[@]}" -e TILES_DIR=/src -e TILES_REMOTE=r2:tiles/tiles -e TILES_ORIGIN=https://tiles.example \
    -e APP_ORIGIN="$SITE" -e CF_ZONE_ID=zone1 -e CF_PURGE_TOKEN=secret-token -e "CF_API=http://$CF$CF_PATH" \
    --entrypoint bash "$IMG" -c 'for _ in $(seq "$1"); do tiles-sync once || exit; done' _ "${ONCE_LOOP:-1}" 2>&1
}
rc() { docker run --rm --network "$NET" "${RC[@]}" --entrypoint rclone "$IMG" "$@" 2>/dev/null; }
get() { docker run --rm --network "$NET" --entrypoint curl "$IMG" -s -D - -o /dev/null -H "Origin: $SITE" "$@" | tr -d '\r'; }
manifest() { # manifest <версия> <файл base | ->
  local layer='{"id":"base","class":"base","available":false,"reason_code":"SOURCE_NOT_DISPLAYABLE"}'
  [[ "$2" == - ]] || layer="{\"id\":\"base\",\"class\":\"base\",\"available\":true,\"url\":\"https://tiles.example/tiles/$2\"}"
  echo "mkdir -p manifest && echo '{\"manifest_version\":$1,\"layers\":[$layer]}' | tee manifest/$1.json > current.json"
}

for _ in $(seq 30); do rc mkdir r2:tiles && break; sleep 1; done
# Анонимное чтение — как публичный бакет R2 за поддоменом; CORS — из файла для панели R2.
s3api() { # s3api <параметр запроса> <тело>
  docker run --rm -i --network "$NET" --entrypoint bash "$IMG" -c 'body="$(cat)"
    curl -fsS -X PUT --aws-sigv4 aws:amz:us-east-1:s3 -u testuser:testpassword \
      -H "x-amz-content-sha256: $(printf %s "$body" | sha256sum | cut -d" " -f1)" \
      -H "Content-MD5: $(printf %s "$body" | md5sum | cut -d" " -f1 | xxd -r -p | base64)" \
      --data-binary "$body" "$1"' _ "http://$S3:9000/tiles?$1" <<<"$2"
}
s3api policy '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":"*","Action":"s3:GetObject","Resource":"arn:aws:s3:::tiles/*"}]}'
s3api cors "$(docker run --rm -i --entrypoint jq "$IMG" -r --arg site "$SITE" '.[0] | "<CORSConfiguration><CORSRule>"
  + "<AllowedOrigin>\($site)</AllowedOrigin>"
  + ([.AllowedMethods[] | "<AllowedMethod>\(.)</AllowedMethod>"] | add)
  + ([.AllowedHeaders[] | "<AllowedHeader>\(.)</AllowedHeader>"] | add)
  + ([.ExposeHeaders[] | "<ExposeHeader>\(.)</ExposeHeader>"] | add)
  + "</CORSRule></CORSConfiguration>"' < docker/tiles-sync/cors.json)"

echo "== первая выгрузка"
src "head -c 300000 /dev/urandom > base-v1.pmtiles; touch .base-v2.pmtiles.copy; $(manifest 1 base-v1.pmtiles)"
out="$(sync)" || fail "выгрузка: $out"
[[ "$(rc lsf -R --files-only r2:tiles/tiles | sort | xargs)" == "base-v1.pmtiles current.json manifest/1.json" ]] || fail "состав: $out"
pm=$(grep -n 'uploaded base-v1' <<<"$out" | cut -d: -f1); cur=$(grep -n 'current.json is now' <<<"$out" | cut -d: -f1)
(( pm < cur )) || fail "указатель раньше файла"
ok "файлы, затем указатель; временный файл не выгружен"
h="$(get "http://$S3:9000/tiles/tiles/base-v1.pmtiles" -H 'Range: bytes=0-99')"
for want in '206' 'immutable' 'application/vnd.pmtiles' 'Content-Range: bytes 0-99/300000' "Access-Control-Allow-Origin: $SITE"; do
  grep -qi -- "$want" <<<"$h" || fail "нет «$want»: $h"
done
h="$(get "http://$S3:9000/tiles/tiles/current.json")"
grep -qi 'max-age=60, stale-while-revalidate=60, stale-if-error=14400' <<<"$h" || fail "current.json: $h"
grep -qi 'application/json' <<<"$h" || fail "current.json: $h"
ok "Cache-Control, Content-Type, Range, CORS"

echo "== повтор без изменений"
out="$(sync)"; grep -q 'uploaded\|deleted\|is now\|purged' <<<"$out" && fail "лишняя работа: $out"
ok "ничего не выгружено"

echo "== длинная история манифеста: 40 сверок подряд ничего не удаляют"
src 'for i in $(seq 100 140); do echo "{}" > manifest/$i.json; done; echo x > open-v1.pmtiles'
out="$(ONCE_LOOP=40 sync)" || fail "сверка: $out"
[[ "$(grep -c 'deleted' <<<"$out")" == 0 ]] || fail "удалён живой файл: $(grep -m3 deleted <<<"$out")"
src 'for i in $(seq 100 140); do unlink manifest/$i.json; done; unlink open-v1.pmtiles'
out="$(sync)" || fail "сверка: $out"
[[ "$(grep -c 'deleted' <<<"$out")" == 42 ]] || fail "лишнее не удалено: $out"
ok "живые файлы на месте, лишние удалены"

echo "== отзыв: слой снят, очистка CDN сначала не удаётся"
src "rm base-v1.pmtiles; $(manifest 2 -)"
CF_PATH=/fail; out="$(sync)" && fail "сбой очистки не замечен: $out"
[[ "$(rc lsf -R --files-only r2:tiles/tiles | sort | xargs)" == "current.json manifest/1.json manifest/2.json" ]] || fail "файл не удалён: $out"
CF_PATH=; docker restart "$CF" >/dev/null; out="$(sync)" || fail "повтор очистки: $out"
log="$(docker logs "$CF" 2>&1 | grep ^PURGE | tail -1)"
for want in /zones/zone1/purge_cache 'Bearer secret-token' '"https://tiles.example/tiles/base-v1.pmtiles"' "{\"url\":\"https://tiles.example/tiles/base-v1.pmtiles\",\"headers\":{\"Origin\":\"$SITE\"}}" '"https://tiles.example/tiles/current.json"'; do
  grep -qF -- "$want" <<<"$log" || fail "очистка без «$want»: $log"
done
ok "файл удалён из хранилища, адреса очищены со второй попытки"

echo "== указатель без файла (том не подключён): хранилище не трогаем"
src "$(manifest 3 base-lost.pmtiles)"
out="$(sync)" && fail "пропущена потеря файла: $out"
[[ "$(rc cat r2:tiles/tiles/current.json)" == *'"manifest_version":2'* ]] || fail "указатель сменился"
ok "остановлено: $(grep -o 'file is missing[^"]*' <<<"$out")"
echo "OK"
