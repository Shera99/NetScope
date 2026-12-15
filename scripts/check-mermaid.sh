#!/usr/bin/env bash
# Проверка Mermaid-диаграмм архитектурной документации NetScope.
#
# Что делает:
#   1. Рендерит каждый исходник docs/architecture/diagrams/*.mmd через mermaid-cli
#      в Docker-контейнере: на хост ничего не ставится, нужен только Docker.
#   2. Сверяет каждый встроенный блок ```mermaid в docs/architecture/*.md с одним
#      из файлов .mmd (правило README: диаграмма встроена в документ как есть).
#      Встроенный блок без пары тоже рендерится, чтобы поймать его синтаксис.
#
# Код возврата: 0 — все диаграммы рендерятся и синхронизированы; 1 — есть ошибки.
# Скрипт пригоден для CI (условие У-8 финального аудита, docs.yml из 10 §9.2).
#
# Использование:
#   scripts/check-mermaid.sh              # только проверка
#   scripts/check-mermaid.sh --out DIR    # проверка и сохранение SVG в DIR
#
# Переменные окружения:
#   MMDC_IMAGE — образ mermaid-cli (по умолчанию закреплённая версия ниже);
#   DOCS_DIR   — каталог документации (по умолчанию docs/architecture).

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DOCS_DIR="${DOCS_DIR:-$ROOT/docs/architecture}"
# Версия закреплена ради воспроизводимости: образ 12.0.1 (Mermaid 12.2.0),
# мультиархитектурный (linux/amd64, linux/arm64).
IMAGE="${MMDC_IMAGE:-minlag/mermaid-cli:12.0.1}"
OUT_DIR=""

usage() {
  sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'
}

while [ $# -gt 0 ]; do
  case "$1" in
    --out) OUT_DIR="${2:?--out требует каталог}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Неизвестный аргумент: $1" >&2; usage >&2; exit 2 ;;
  esac
done

command -v docker >/dev/null 2>&1 || { echo "Docker не найден в PATH" >&2; exit 2; }
docker info >/dev/null 2>&1 || { echo "Docker daemon не запущен (запустите Docker Desktop)" >&2; exit 2; }
[ -d "$DOCS_DIR/diagrams" ] || { echo "Нет каталога $DOCS_DIR/diagrams" >&2; exit 2; }

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/render" "$WORK/embedded" "$WORK/out" "$WORK/norm"

# Нормализация для сверки: убрать хвостовые пробелы строк и пустые строки в конце файла.
normalize() {
  awk '{ sub(/[ \t\r]+$/, ""); lines[NR] = $0 }
       END { n = NR; while (n > 0 && lines[n] == "") n--; for (i = 1; i <= n; i++) print lines[i] }' "$1"
}

# 1. Исходники .mmd — все идут в рендер.
mmd_count=0
for f in "$DOCS_DIR"/diagrams/*.mmd; do
  [ -e "$f" ] || continue
  name="$(basename "$f")"
  cp "$f" "$WORK/render/$name"
  normalize "$f" > "$WORK/norm/$name"
  mmd_count=$((mmd_count + 1))
done

# 2. Встроенные блоки ```mermaid из документов → embedded/<документ>--<N>.mmd
for doc in "$DOCS_DIR"/*.md; do
  [ -e "$doc" ] || continue
  base="$(basename "$doc" .md)"
  awk -v dir="$WORK/embedded" -v base="$base" '
    /^```mermaid[ \t]*$/ { n++; out = sprintf("%s/%s--%d.mmd", dir, base, n); inblock = 1; next }
    inblock && /^```[ \t]*$/ { inblock = 0; close(out); next }
    inblock { print > out }
  ' "$doc"
done

# 3. Сверка встроенных блоков с исходниками.
embedded_count=0
unsynced=0
for e in "$WORK"/embedded/*.mmd; do
  [ -e "$e" ] || continue
  embedded_count=$((embedded_count + 1))
  normalize "$e" > "$e.norm"
  match=""
  for m in "$WORK"/norm/*.mmd; do
    if cmp -s "$e.norm" "$m"; then match="$(basename "$m")"; break; fi
  done
  if [ -z "$match" ]; then
    unsynced=$((unsynced + 1))
    label="$(basename "$e" .mmd)"
    echo "НЕ СИНХРОНИЗИРОВАН: блок ${label##*--} в ${label%--*}.md не совпадает ни с одним diagrams/*.mmd"
    cp "$e" "$WORK/render/embedded--$(basename "$e")"
  fi
done

echo "Исходников .mmd: $mmd_count; встроенных блоков: $embedded_count; без пары: $unsynced"
echo "Рендер через $IMAGE ..."

# 4. Рендер в одном контейнере: mmdc по очереди на каждый файл.
set +e
docker run --rm -u "$(id -u):$(id -g)" -v "$WORK":/work --entrypoint sh "$IMAGE" -c '
  fail=0
  for f in /work/render/*.mmd; do
    name=$(basename "$f" .mmd)
    if /home/mermaidcli/node_modules/.bin/mmdc -p /puppeteer-config.json -q \
         -i "$f" -o "/work/out/$name.svg" > "/work/out/$name.log" 2>&1; then
      echo "OK    $name"
    else
      echo "FAIL  $name"
      grep -v "^    at \|^Parser\.\|^Object\.\|^Generator\." "/work/out/$name.log" | head -6 | sed "s/^/      /"
      fail=$((fail + 1))
    fi
  done
  exit $fail
'
render_failed=$?
set -e

if [ -n "$OUT_DIR" ]; then
  mkdir -p "$OUT_DIR"
  cp "$WORK"/out/*.svg "$OUT_DIR"/ 2>/dev/null || true
  echo "SVG сохранены в $OUT_DIR"
fi

echo "Итог: ошибок рендера — $render_failed; несинхронизированных блоков — $unsynced"
[ "$render_failed" -eq 0 ] && [ "$unsynced" -eq 0 ]
