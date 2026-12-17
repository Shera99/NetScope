# Образы backend NetScope (10 §5.1). Цели сборки:
#   dev  — Python 3.14 + uv + компилятор для пакетов из sdist + инструменты тайлов.
#          Зависимости ставятся не в образ, а в именованный том /opt/venv командой uv sync:
#          на хосте не появляется .venv, а пересборка не нужна при смене зависимостей.
#   prod — продакшен-образ netscope-app (шаг 2): venv и код внутри образа, без компилятора
#          и uv, пользователь без прав root (UID 10001, 10 §5.2), точка входа — netscope
#          (api / worker / migrate). Только linux/amd64: у pybgpkit-parser 0.25.0 Linux-wheel
#          есть лишь manylinux_2_38_x86_64 (10 §5.3).
#
# Debian trixie — glibc ≥ 2.38 (требование ADF §1 для pytricia и pybgpkit-parser).

# --- Инструменты тайлов (D-08) ------------------------------------------------------
# Версии и SHA-256 закреплены: архивы — официальные релизы GitHub (проверено 2026-12-17).
# У go-pmtiles нет файла контрольных сумм в релизе — сумма посчитана при закреплении.
FROM debian:trixie-slim AS tile-tools

ARG TIPPECANOE_VERSION=2.79.0
ARG TIPPECANOE_SHA256=b0fd9df49b6efc988288ea48774822c6de19eb48428017f27ee0b3b01d44f05d
ARG PMTILES_VERSION=1.31.2
ARG PMTILES_SHA256_ARM64=f8bd47e7ea866863489cad588fbaf2f31f42e5821f7a03f009b3769f05801cb1
ARG PMTILES_SHA256_AMD64=3ed7dbf4ec2e6dfe5e25b6f70d1ffc932729f93c86db353bf514dd71010a312f
ARG TARGETARCH

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       build-essential ca-certificates curl libsqlite3-dev zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build
RUN curl -fsSL --retry 5 --retry-all-errors --retry-delay 3 -o tippecanoe.tar.gz \
       "https://github.com/felt/tippecanoe/archive/refs/tags/${TIPPECANOE_VERSION}.tar.gz" \
    && echo "${TIPPECANOE_SHA256}  tippecanoe.tar.gz" | sha256sum -c - \
    && tar -xzf tippecanoe.tar.gz \
    && make -C "tippecanoe-${TIPPECANOE_VERSION}" -j"$(nproc)" tippecanoe tile-join \
    && install -m 0755 "tippecanoe-${TIPPECANOE_VERSION}/tippecanoe" \
       "tippecanoe-${TIPPECANOE_VERSION}/tile-join" /usr/local/bin/

RUN case "${TARGETARCH}" in \
       arm64) arch=arm64; sum="${PMTILES_SHA256_ARM64}" ;; \
       amd64) arch=x86_64; sum="${PMTILES_SHA256_AMD64}" ;; \
       *) echo "pmtiles: архитектура ${TARGETARCH} не поддержана" >&2; exit 1 ;; \
     esac \
    && curl -fsSL --retry 5 --retry-all-errors --retry-delay 3 -o pmtiles.tar.gz \
       "https://github.com/protomaps/go-pmtiles/releases/download/v${PMTILES_VERSION}/go-pmtiles_${PMTILES_VERSION}_Linux_${arch}.tar.gz" \
    && echo "${sum}  pmtiles.tar.gz" | sha256sum -c - \
    && tar -xzf pmtiles.tar.gz pmtiles \
    && install -m 0755 pmtiles /usr/local/bin/pmtiles

# --- Dev-образ -----------------------------------------------------------------------
FROM python:3.14-slim-trixie AS dev

COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /uvx /bin/
COPY --from=tile-tools /usr/local/bin/tippecanoe /usr/local/bin/tile-join /usr/local/bin/pmtiles /usr/local/bin/

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libsqlite3-0 zlib1g \
    && rm -rf /var/lib/apt/lists/*

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app/backend

# --- Сборка venv для продакшена ------------------------------------------------------
# Сначала слой зависимостей (меняется только с uv.lock), затем код проекта. Проект ставится
# в режиме editable: код лежит в /app/backend рядом с alembic.ini и migrations/, которые
# netscope migrate ищет относительно пакета (app/cli/main.py).
FROM python:3.14-slim-trixie AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /bin/

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_COMPILE_BYTECODE=1 \
    UV_NO_DEV=1

WORKDIR /app/backend
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=backend/uv.lock,target=uv.lock \
    --mount=type=bind,source=backend/pyproject.toml,target=pyproject.toml \
    uv sync --frozen --no-install-project

COPY backend/pyproject.toml backend/uv.lock backend/README.md backend/alembic.ini ./
COPY backend/migrations ./migrations
COPY backend/netscope ./netscope
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked

# --- Продакшен-образ -----------------------------------------------------------------
FROM python:3.14-slim-trixie AS prod

# Библиотеки времени выполнения Tippecanoe (сборка класса тайлов в воркере).
RUN apt-get update \
    && apt-get install -y --no-install-recommends libsqlite3-0 zlib1g ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 netscope \
    && useradd --system --uid 10001 --gid netscope --home-dir /app --no-create-home netscope \
    && mkdir -p /app/data && chown netscope:netscope /app/data

COPY --from=tile-tools /usr/local/bin/tippecanoe /usr/local/bin/tile-join /usr/local/bin/pmtiles /usr/local/bin/
COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /app/backend /app/backend

ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    NETSCOPE_ENV=prod \
    NETSCOPE_DATA_DIR=/app/data

WORKDIR /app/backend
USER 10001:10001
EXPOSE 8000
ENTRYPOINT ["netscope"]
CMD ["api", "--host", "0.0.0.0", "--port", "8000"]
