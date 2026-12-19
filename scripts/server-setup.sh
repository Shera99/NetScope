#!/usr/bin/env bash
# Настройка чистого сервера под NetScope (17 §4, D-25: скриптом, без IaC). Порядок действий
# вокруг скрипта — docs/runbooks/server.md.
#
#   ssh root@<сервер> bash -s -- [--user deploy] < scripts/server-setup.sh
#
# Debian 12/13 или Ubuntu 22.04/24.04, linux/amd64, запуск от root. Повторный запуск безопасен.
# Делает:
#   1. пакеты, автоматические обновления безопасности (без самостоятельной перезагрузки);
#   2. Docker Engine и Compose из репозитория Docker;
#   3. пользователя для выкладки: ключи — те же, что у root, группа docker (она равна root);
#   4. SSH только по ключам (root — тоже только по ключу);
#   5. ufw: входящие запрещены, кроме SSH. Сайт портов не открывает: трафик идёт через Tunnel;
#   6. каталог /opt/netscope для репозитория.
set -euo pipefail

DEPLOY_USER=deploy
APP_DIR=/opt/netscope
# Отпечаток ключа репозитория Docker (docs.docker.com/engine/install).
DOCKER_KEY_FPR=9DC858229FC7DD38854AE2D88D81803C0EBFCD88

die() { echo "ОШИБКА: $*" >&2; exit 1; }
step() { echo "== $*"; }

main() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --user) DEPLOY_USER="${2:?--user требует имя}"; shift 2 ;;
      *) die "неизвестный аргумент: $1" ;;
    esac
  done

  # Все проверки — до первого изменения.
  [[ "$(id -u)" == 0 ]] || die "нужен root"
  [[ "$DEPLOY_USER" =~ ^[a-z][a-z0-9-]*$ && "$DEPLOY_USER" != root ]] || die "имя пользователя: $DEPLOY_USER"
  # shellcheck source=/dev/null
  . /etc/os-release
  case "$ID:$VERSION_ID" in
    debian:12 | debian:13 | ubuntu:22.04 | ubuntu:24.04) ;;
    *) die "система $ID $VERSION_ID не поддержана: нужен Debian 12/13 или Ubuntu 22.04/24.04" ;;
  esac
  # Образ backend есть только под amd64 (10 §5.3).
  [[ "$(dpkg --print-architecture)" == amd64 || "${ALLOW_ANY_ARCH:-}" == 1 ]] || die "нужен сервер amd64"
  # Вход по паролю отключается: без ключа у root доступ к серверу был бы потерян.
  grep -qE '^[^#]*(ssh-|ecdsa-|sk-)' /root/.ssh/authorized_keys 2>/dev/null \
    || die "в /root/.ssh/authorized_keys нет ключа: сначала добавьте его, иначе вход закроется"

  step "пакеты и обновления безопасности"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -q
  apt-get install -yq --no-install-recommends \
    ca-certificates curl git gnupg make openssh-server ufw unattended-upgrades
  cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF
  # Перезагрузка — вручную, вне окон загрузки данных (runbook).
  echo 'Unattended-Upgrade::Automatic-Reboot "false";' > /etc/apt/apt.conf.d/52netscope

  step "Docker"
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL --retry 5 "https://download.docker.com/linux/$ID/gpg" -o /etc/apt/keyrings/docker.asc
  grep -q "^fpr:.*:${DOCKER_KEY_FPR}:" <<<"$(gpg --show-keys --with-colons /etc/apt/keyrings/docker.asc 2>/dev/null)" \
    || { rm -f /etc/apt/keyrings/docker.asc; die "ключ репозитория Docker не совпал с ожидаемым"; }
  chmod a+r /etc/apt/keyrings/docker.asc
  cat > /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/$ID
Suites: $VERSION_CODENAME
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
  # Настройки — до установки: первый запуск демона сразу с ними. live-restore не включаем:
  # с ним при перезагрузке хоста контейнеры останавливает не Docker, и PostgreSQL может не
  # успеть закрыться чисто — тогда RIB-вид (UNLOGGED) пропадает. shutdown-timeout и
  # TimeoutStopSec больше stop_grace_period базы (120 с).
  install -d /etc/docker /etc/systemd/system/docker.service.d
  cat > /etc/docker/daemon.json <<'EOF'
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "20m", "max-file": "5" },
  "shutdown-timeout": 150
}
EOF
  printf '[Service]\nTimeoutStopSec=180\n' > /etc/systemd/system/docker.service.d/netscope.conf
  apt-get update -q
  apt-get install -yq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

  step "пользователь $DEPLOY_USER и каталог $APP_DIR"
  id "$DEPLOY_USER" >/dev/null 2>&1 || useradd --create-home --shell /bin/bash "$DEPLOY_USER"
  usermod -aG docker "$DEPLOY_USER"
  local home
  home="$(getent passwd "$DEPLOY_USER" | cut -d: -f6)"
  install -d -m 0700 -o "$DEPLOY_USER" -g "$DEPLOY_USER" "$home/.ssh"
  # Дописываем недостающие ключи: добавленные вручную остаются.
  touch "$home/.ssh/authorized_keys"
  local key
  while IFS= read -r key; do
    [[ -z "$key" || "$key" == \#* ]] || grep -qxF -- "$key" "$home/.ssh/authorized_keys" \
      || printf '%s\n' "$key" >> "$home/.ssh/authorized_keys"
  done < /root/.ssh/authorized_keys
  chown "$DEPLOY_USER:$DEPLOY_USER" "$home/.ssh/authorized_keys"
  chmod 0600 "$home/.ssh/authorized_keys"
  install -d -m 0750 -o "$DEPLOY_USER" -g "$DEPLOY_USER" "$APP_DIR"

  step "SSH только по ключам"
  # sshd берёт первое встреченное значение, файлы читаются по алфавиту: 00- раньше
  # 50-cloud-init.conf, который может включать пароль.
  cat > /etc/ssh/sshd_config.d/00-netscope.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
X11Forwarding no
EOF
  mkdir -p /run/sshd
  sshd -t || { rm -f /etc/ssh/sshd_config.d/00-netscope.conf; die "sshd не принял настройки, они удалены"; }
  local effective
  effective="$(sshd -T)"
  grep -qx 'passwordauthentication no' <<<"$effective" \
    || die "вход по паролю всё ещё включён: проверьте /etc/ssh/sshd_config (нет Include sshd_config.d?)"

  step "ufw: входящие — только SSH"
  # Порт — фактический: нестандартный порт не должен закрыться.
  local port
  ufw default deny incoming >/dev/null
  ufw default allow outgoing >/dev/null
  while read -r port; do ufw allow "$port/tcp" >/dev/null; done < <(awk '$1 == "port" {print $2}' <<<"$effective")

  if [[ -d /run/systemd/system ]]; then
    ufw --force enable
    systemctl daemon-reload
    systemctl enable docker
    # Повторный запуск: настройки демона применятся, БД остановится чисто.
    systemctl restart docker
    # Служба может быть не запущена (Ubuntu поднимает sshd по сокету) — тогда настройки
    # прочтёт следующий запуск.
    systemctl try-reload-or-restart ssh
    docker run --rm hello-world >/dev/null || die "Docker не запускает контейнеры"
  else
    echo "systemd не запущен (проверка в контейнере): службы и ufw не включены"
  fi

  step "готово"
  docker --version
  docker compose version
  echo "Не закрывая этот сеанс, проверьте вход: ssh $DEPLOY_USER@<сервер>"
  if [[ -f /run/reboot-required || -f /var/run/reboot-required ]]; then
    echo "Обновления просят перезагрузку: reboot"
  fi
}

# Вызов в последней строке: оборванная передача по ssh не выполнит половину скрипта.
main "$@"
