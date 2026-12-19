#!/usr/bin/env bash
# Выгрузка тайлов карты в R2 (шаг 2, 17 §5; D-08, 10 §4.7): хранилище повторяет каталог
# public/, который публикует netscope tiles publish.
#
#   tiles-sync once     одна сверка; код выхода 1 — не получилось
#   tiles-sync watch    сверка, когда каталог изменился, и раз в SYNC_FULL_S
#
# Порядок: файлы классов и manifest/<N>.json → указатель current.json → удаление лишнего →
# очистка CDN. Поэтому указатель никогда не ссылается на невыгруженный файл, а снятый слой
# (отзыв источника) исчезает и из R2, и из кеша: файлы неизменны и кешируются на год.
#
# Окружение:
#   TILES_REMOTE          каталог в хранилище, адрес rclone: r2:netscope-tiles/tiles; пусто —
#                         выгрузка не настроена, контейнер ждёт
#   RCLONE_CONFIG_<ИМЯ>_* настройка хранилища rclone (.env.prod.example)
#   TILES_ORIGIN          https://tiles.<домен> — адреса для очистки CDN
#   APP_ORIGIN            origin сайта: Cloudflare хранит ответы на CORS-запросы отдельно
#   CF_ZONE_ID, CF_PURGE_TOKEN  зона и токен «Cache Purge»; пусто — очистка не делается
#   CF_API                API Cloudflare (меняют только тесты)
set -euo pipefail

SRC="${TILES_DIR:-/app/data/tiles/public}"
STATE="${STATE_DIR:-/state}"
REMOTE="${TILES_REMOTE:-}"
FULL_S="${SYNC_FULL_S:-3600}"
POLL_S="${SYNC_POLL_S:-30}"
CF_API="${CF_API:-https://api.cloudflare.com/client/v4}"
PENDING="${STATE}/purge.txt"   # адреса, которые ещё не очищены: переживают сбой и рестарт
# Больше Cloudflare Free не кеширует (план Б тайлов — 17 §5).
MAX_CACHED=$((512 * 1024 * 1024))

log() { printf '{"ts":"%s","component":"tiles-sync","msg":"%s"}\n' "$(date -u +%FT%TZ)" "$*" >&2; }

# Имя и размер файлов, которые раздаются: классы, версии манифеста; временные (.имя) — нет.
local_files() {
  (cd "$SRC" && find . -type f \( -name '*.pmtiles' -o -path './manifest/*.json' \) ! -name '.*' \
    -exec stat -c '%s %n' {} + | sed 's# \./# #' | sort)
}

remote_files() { # пустого каталога в S3 нет — это не ошибка
  local out rc=0
  out="$(rclone lsf -R --files-only --format sp --separator ' ' "$REMOTE")" || rc=$?
  if (( rc == 3 )); then return 0; fi
  if (( rc != 0 )); then log "list failed, code ${rc}"; return 1; fi
  [[ -z "$out" ]] || sort <<<"$out"
}

upload() { # upload <файл> <имя> <Cache-Control>
  local type="application/json"
  [[ "$2" == *.pmtiles ]] && type="application/vnd.pmtiles"
  # --ignore-times: у current.json может совпасть размер — всё равно перезаписать.
  rclone copyto --ignore-times --retries 3 --header-upload "Cache-Control: $3" \
    --header-upload "Content-Type: ${type}" "$1" "${REMOTE}/$2"
}

purge() { # адреса из PENDING — пачками по 30; очищенные вычёркиваются
  [[ -s "$PENDING" ]] || return 0
  if [[ -z "${CF_ZONE_ID:-}" || -z "${CF_PURGE_TOKEN:-}" || -z "${TILES_ORIGIN:-}" ]]; then
    log "CDN purge is not configured: $(wc -l < "$PENDING") urls may stay cached"
    : > "$PENDING"
    return 0
  fi
  sort -u "$PENDING" -o "$PENDING"
  local batch body
  while [[ -s "$PENDING" ]]; do
    batch="$(head -n 15 "$PENDING")"
    # Каждый адрес — дважды: без Origin и с Origin сайта (разные ключи кеша).
    body="$(jq -Rnc --arg base "${TILES_ORIGIN%/}/tiles" --arg origin "${APP_ORIGIN:-}" \
      '{files: [inputs | ($base + "/" + .) as $u | $u, (if $origin == "" then empty else {url: $u, headers: {Origin: $origin}} end)]}' \
      <<<"$batch")"
    # Токен — через stdin (-H @-): в списке процессов его не видно.
    curl -fsS -m 30 --retry 3 -o /dev/null -X POST -H @- -H 'Content-Type: application/json' \
      --data "$body" "${CF_API}/zones/${CF_ZONE_ID}/purge_cache" \
      <<<"Authorization: Bearer ${CF_PURGE_TOKEN}" || { log "CDN purge failed"; return 1; }
    sed -i '1,15d' "$PENDING"
  done
  log "CDN purged"
}

sync_once() {
  local pointer="${STATE}/current.json" have want keep name size
  [[ -f "${SRC}/current.json" ]] || { log "nothing published yet"; return 0; }
  # Снимок указателя: публикация может идти одновременно с выгрузкой.
  cp "${SRC}/current.json" "$pointer"
  local referenced
  referenced="$(jq -er '.layers | map(select(.available) | .url | split("/") | last) | .[]' "$pointer")" \
    || [[ "$(jq -r '.layers | type' "$pointer" 2>/dev/null)" == "array" ]] \
    || { log "current.json is not a manifest"; return 1; }
  # Указатель без файлов — повод остановиться, а не стирать хранилище (том не подключён).
  for name in $referenced; do
    [[ -f "${SRC}/${name}" ]] || { log "file is missing: ${name}"; return 1; }
  done

  want="$(local_files)"
  have="$(remote_files)"
  while read -r size name; do
    [[ -n "$name" ]] || continue
    (( size <= MAX_CACHED )) || log "${name} is larger than 512 MB: CDN will not cache it"
    if ! grep -qxF "${size} ${name}" <<<"$have"; then
      upload "${SRC}/${name}" "$name" "public, max-age=31536000, immutable"
      log "uploaded ${name} bytes=${size}"
    fi
  done <<<"$want"

  if ! rclone cat "${REMOTE}/current.json" 2>/dev/null | cmp -s - "$pointer"; then
    echo current.json >> "$PENDING"
    upload "$pointer" current.json \
      "public, max-age=60, stale-while-revalidate=60, stale-if-error=14400"
    log "current.json is now v$(jq -r .manifest_version "$pointer")"
  fi

  # Без конвейера: grep -q выходит на первом совпадении, предыдущая команда получает SIGPIPE,
  # и с pipefail «нашёл» превращалось бы в «нет такого файла» — удалялся бы живой слой.
  keep="$(cut -d' ' -f2- <<<"$want")"$'\n'"$referenced"
  while read -r size name; do
    [[ -n "$name" && "$name" != current.json ]] || continue
    if ! grep -qxF -- "$name" <<<"$keep"; then
      echo "$name" >> "$PENDING"
      rclone deletefile "${REMOTE}/${name}"
      log "deleted ${name}"
    fi
  done <<<"$have"
  purge
}

fingerprint() { { local_files; cat "${SRC}/current.json"; } 2>/dev/null | sha256sum; }

watch() {
  local seen="" now last=0
  log "watching ${SRC} → ${REMOTE}"
  while true; do
    now="$(fingerprint || true)"
    if [[ "$now" != "$seen" ]] || (( $(date +%s) - last >= FULL_S )); then
      # В отдельном процессе: внутри «if sync_once» bash отключил бы set -e, и после
      # сбоя выгрузки файла указатель всё равно бы сменился.
      if "$0" once; then seen="$now"; last="$(date +%s)"; else log "sync failed, will retry"; fi
    fi
    sleep "$POLL_S" & wait $!
  done
}

trap 'exit 0' TERM INT
if [[ -z "$REMOTE" ]]; then
  [[ "${1:-watch}" == watch ]] || { log "TILES_REMOTE is not set"; exit 1; }
  log "TILES_REMOTE is not set: tiles are not uploaded"
  sleep infinity & wait $!
fi
touch "$PENDING"
case "${1:-watch}" in
  once) sync_once ;;
  watch) watch ;;
  *) echo "usage: tiles-sync once|watch" >&2; exit 2 ;;
esac
