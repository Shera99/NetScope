#!/usr/bin/env bash
# Проверка server-setup.sh и deploy.sh без сервера: «сервер» — контейнер Debian 13 с systemd
# и своим Docker внутри. Проверяется:
#   1. отказ настройки без ключа у root; настройка и её повтор; ufw, sshd, вход по ключу;
#   2. выкладка коммита, выкладка следующего (образы другие — контейнеры заменяются), откат;
#      откат при схеме БД новее кода; версия, где api не поднимается, — диагностика и откат;
#   3. отказы: правки в репозитории, открытый .env.prod, идущая загрузка;
#   4. перезапуск Docker останавливает PostgreSQL чисто — UNLOGGED (RIB-вид) цел.
# Образы собираются здесь и загружаются в «сервер» готовыми: сборка на сервере — те же
# docker compose build. Перед выкладкой сеть «сервера» отключается, воркер ничего не качает.
# Диск «сервера» — временный файл на хосте (до 20 ГБ, разреженный): место в Docker не нужно.
# SKIP_BUILD=1 — взять уже собранные образы netscope/*:local (сборка просит ≈ 2 ГБ в Docker).
# Репозиторий «сервера» — временная копия рабочего дерева; git проекта не меняется.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

SRV=netscope-server-test
WORK="$(mktemp -d)"

cleanup() {
  local rc=$?
  docker rm -f -v "$SRV" >/dev/null 2>&1 || true
  rm -rf "$WORK"
  if ((rc == 0)); then echo "OK"; else echo "ПРОВАЛ (код $rc)" >&2; fi
}
trap cleanup EXIT

fail() { echo "FAIL: $*" >&2; exit 1; }
root() { docker exec -i "$SRV" bash -c "$1"; }
deploy() { docker exec -i -u deploy -w /opt/netscope "$SRV" bash -c "$1"; }
expect_refusal() { # expect_refusal <строка> <команда от deploy>
  local out
  if out="$(deploy "$2" 2>&1)"; then fail "ждали отказ «$1»"; fi
  [[ "$out" == *"$1"* ]] || fail "ждали отказ «$1», получили: $out"
  echo "ok   отказ: $1"
}

amd64_works() { docker run --rm --platform linux/amd64 --entrypoint true netscope/app:local 2>/dev/null; }

echo "== продакшен-образы"
export POSTGRES_PASSWORD=server-test APP_ORIGIN=http://127.0.0.1:8088
export OPERATOR_NAME="Server Test" PRIVACY_EMAIL=privacy@example.org
[[ "${SKIP_BUILD:-}" == 1 ]] || docker compose -f compose.prod.yaml build --quiet

amd64_works || fail "Docker не запускает образы linux/amd64: перезапустите Docker Desktop"

echo "== «сервер»: Debian 13 с systemd"
docker build -q -t netscope/server-test:local - >/dev/null <<'EOF'
FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends systemd systemd-sysv dbus e2fsprogs iproute2 procps \
    && rm -rf /var/lib/apt/lists/* /usr/sbin/policy-rc.d
# Ядро у «сервера» общее с Docker хоста: службы, которые меняют его настройки, выключены.
# Без этого systemd-binfmt стирает эмуляцию amd64 у всех контейнеров до перезапуска Docker.
RUN systemctl mask systemd-binfmt.service proc-sys-fs-binfmt_misc.automount proc-sys-fs-binfmt_misc.mount \
    systemd-sysctl.service systemd-modules-load.service systemd-udevd.service systemd-udev-trigger.service \
    systemd-udevd-control.socket systemd-udevd-kernel.socket apparmor.service
# /usr и /var — overlay поверх файла-диска; /var/lib/docker — прямо на нём.
COPY <<'SH' /boot-on-disk
#!/bin/bash
set -e
mkdir -p /disk && mount -o loop /host/disk.img /disk
for d in usr var; do
  mkdir -p /disk/$d /disk/.$d
  mount -t overlay -o lowerdir=/$d,upperdir=/disk/$d,workdir=/disk/.$d overlay /$d
done
mkdir -p /disk/docker /var/lib/docker /disk/containerd /var/lib/containerd /disk/srv /disk/opt
mount --bind /disk/docker /var/lib/docker
mount --bind /disk/containerd /var/lib/containerd
mount --bind /disk/srv /srv
mount --bind /disk/opt /opt
exec /sbin/init
SH
STOPSIGNAL SIGRTMIN+3
CMD ["bash", "/boot-on-disk"]
EOF
docker rm -f -v "$SRV" >/dev/null 2>&1 || true
docker run --rm -v "$WORK:/host" netscope/server-test:local \
  sh -c 'truncate -s 20G /host/disk.img && mkfs.ext4 -q /host/disk.img'
docker run -d --name "$SRV" --privileged --cgroupns private --tmpfs /run --tmpfs /tmp \
  -v "$WORK:/host" netscope/server-test:local >/dev/null
for _ in $(seq 1 30); do
  state="$(root 'systemctl is-system-running' 2>/dev/null || true)"
  [[ "$state" == running || "$state" == degraded ]] && break
  sleep 1
done

echo "== server-setup.sh"
setup() { docker exec -i -e ALLOW_ANY_ARCH=1 "$SRV" bash -s -- < scripts/server-setup.sh; }
if setup >"$WORK/setup.log" 2>&1; then fail "настройка прошла без ключа у root"; fi
grep -q 'нет ключа' "$WORK/setup.log" || { cat "$WORK/setup.log"; fail "не тот отказ"; }
echo "ok   отказ без ключа SSH"
root 'apt-get update -q && apt-get install -yq openssh-client' >/dev/null 2>&1
root 'mkdir -p -m 700 /root/.ssh && ssh-keygen -q -t ed25519 -N "" -f /root/test_key && cp /root/test_key.pub /root/.ssh/authorized_keys'
setup >"$WORK/setup.log" 2>&1 || { tail -40 "$WORK/setup.log"; fail "настройка"; }
setup >"$WORK/setup.log" 2>&1 || { tail -40 "$WORK/setup.log"; fail "повторная настройка"; }
echo "ok   настройка и повтор"
[[ "$(root 'ufw status verbose')" == *"deny (incoming)"* ]] || fail "ufw не закрывает входящие"
[[ "$(root "ufw status | grep -c ALLOW")" == 2 ]] || fail "ufw: открыто не только SSH (v4 и v6)"
SSH='ssh -i /root/test_key -o IdentitiesOnly=yes -o StrictHostKeyChecking=no -o BatchMode=yes'
[[ "$(root "$SSH deploy@127.0.0.1 'id -un; docker ps -q | wc -l'" 2>/dev/null)" == $'deploy\n0' ]] || fail "вход deploy по ключу"
methods="$(root "$SSH -o PreferredAuthentications=none deploy@127.0.0.1 true" 2>&1 || true)"
[[ "$methods" == *'(publickey)'* ]] || fail "sshd предлагает не только ключ: $methods"
[[ "$(root 'wc -l < /home/deploy/.ssh/authorized_keys')" == 1 ]] || fail "повтор продублировал ключ"
echo "ok   ufw, вход deploy по ключу, другие способы выключены"

echo "== репозиторий и образы на «сервере»"
git ls-files -z --cached --others --exclude-standard | tar --null -T - -cf - 2>/dev/null | (mkdir "$WORK/src" && tar -xf - -C "$WORK/src")
g() { git -C "$WORK/src" -c user.name=test -c user.email=test@example.org -c commit.gpgsign=false "$@"; }
g init -q -b main && g add -A && g commit -qm one
first="$(g rev-parse --short=12 HEAD)"
echo two > "$WORK/src/SERVER_TEST" && g add -A && g commit -qm two
second="$(g rev-parse --short=12 HEAD)"
echo broken > "$WORK/src/SERVER_TEST" && g add -A && g commit -qm broken
broken="$(g rev-parse --short=12 HEAD)"
g branch broken && g reset -q --hard "$second"
git clone -q --bare "$WORK/src" "$WORK/origin.git"
root 'cp -r /host/origin.git /srv/origin.git'
load_images() { # load_images <коммит> [Dockerfile для app] — образы «сервера» с тегом коммита
  local image extra images=(netscope/postgres:18-postgis3)
  for image in app web backup tiles-sync; do
    # Метка: у каждого коммита свои образы, иначе compose не заменил бы контейнеры.
    extra="LABEL commit=$1"
    [[ "$image" != app || -z "${2:-}" ]] || extra="$2"
    printf 'FROM netscope/%s:local\n%s\n' "$image" "$extra" \
      | docker build -q --platform "$(docker image inspect -f '{{.Os}}/{{.Architecture}}' "netscope/$image:local")" \
        -t "netscope/$image:$1" - >/dev/null
    images+=("netscope/$image:$1")
  done
  docker save "${images[@]}" | docker exec -i "$SRV" docker load >/dev/null
  docker rmi "${images[@]:1}" >/dev/null
}
load_images "$first"
root 'chown -R deploy: /srv/origin.git'
deploy "git clone -q /srv/origin.git . && cp .env.prod.example .env.prod"
expect_refusal 'chmod 600' 'chmod 644 .env.prod && scripts/deploy.sh'
deploy "cat > .env.prod && chmod 600 .env.prod" <<EOF
POSTGRES_PASSWORD=$POSTGRES_PASSWORD
APP_ORIGIN=$APP_ORIGIN
OPERATOR_NAME=$OPERATOR_NAME
PRIVACY_EMAIL=$PRIVACY_EMAIL
EOF
docker network disconnect bridge "$SRV"

echo "== выкладка"
released() { # released <коммит> — работает именно он
  [[ "$(deploy 'git rev-parse --short=12 HEAD')" == "$1" ]] || fail "выложен не $1"
  [[ "$(deploy "tail -1 .deploy.log")" == *" $1" ]] || fail "в журнале не $1"
  echo "ok   выложен $1"
}
deploy "scripts/deploy.sh $first" || fail "первая выкладка"
released "$first"
# Образов второго коммита ещё нет, сети тоже: сборка падает, прежняя версия остаётся.
# --force: воркер без сети держит загрузки в работе, отказ из-за них проверяется ниже.
expect_refusal 'сборка не удалась' 'scripts/deploy.sh --force'
released "$first"
load_images "$second"
deploy "scripts/deploy.sh --force" || fail "выкладка main"
released "$second"
[[ "$(deploy "docker inspect -f '{{.Config.Image}} {{index .Config.Labels \"commit\"}}' netscope-prod-api-1")" == *" $second" ]] \
  || fail "контейнер api не заменён"
load_images "$broken" 'ENTRYPOINT ["sh", "-c", "[ \"$1\" = api ] && exec sleep 900; exec netscope \"$@\"", "sh"]'
expect_refusal "Откат: scripts/deploy.sh $second" 'scripts/deploy.sh broken --force'
out="$(deploy "scripts/deploy.sh $second --force")" || fail "откат со сломанной версии: $out"
released "$second"
out="$(deploy "scripts/deploy.sh $first --force")" || fail "откат: $out"
[[ "$out" == *"уже собраны"* ]] || fail "откат пересобирает образы"
released "$first"

P="docker compose -f compose.prod.yaml --env-file .env.prod"
sql() { deploy "$P exec -T db psql -U netscope -AtX -v ON_ERROR_STOP=1 -c \"$1\""; }
revision="$(sql 'SELECT version_num FROM alembic_version')"
sql "UPDATE alembic_version SET version_num = '9999'" >/dev/null
out="$(deploy "scripts/deploy.sh $second --force")" || fail "схема новее кода: $out"
[[ "$out" == *"миграции пропущены"* ]] || fail "миграции не пропущены"
sql "UPDATE alembic_version SET version_num = '$revision'" >/dev/null
released "$second"

echo "== отказы"
expect_refusal 'есть правки' 'echo x >> README.md; scripts/deploy.sh; rc=$?; git checkout -q README.md; exit $rc'
deploy "$P stop worker" 2>/dev/null
sql "INSERT INTO procrastinate.procrastinate_jobs (queue_name, task_name, status) VALUES ('ingest', 'test_build', 'doing')" >/dev/null
expect_refusal 'test_build' 'scripts/deploy.sh'
sql "DELETE FROM procrastinate.procrastinate_jobs WHERE task_name = 'test_build'" >/dev/null

echo "== перезапуск Docker: PostgreSQL закрывается чисто"
sql "CREATE UNLOGGED TABLE public.t AS SELECT generate_series(1, 1000) AS i" >/dev/null
root 'systemctl restart docker'
for _ in $(seq 1 60); do
  rows="$(sql 'SELECT count(*) FROM public.t' 2>/dev/null || true)"
  [[ -n "$rows" ]] && break
  sleep 2
done
[[ "$rows" == 1000 ]] || fail "UNLOGGED после перезапуска Docker: строк ${rows:-нет ответа}"
echo "ok   UNLOGGED цел"
amd64_works || fail "тест сломал эмуляцию amd64 в Docker: перезапустите Docker Desktop"
