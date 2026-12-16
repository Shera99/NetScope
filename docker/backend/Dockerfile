# Dev-образ backend NetScope: Python 3.14 + uv + компилятор для пакетов из sdist
# + инструменты тайлов (Tippecanoe, pmtiles).
#
# Debian trixie — glibc ≥ 2.38 (требование ADF §1 для pytricia и pybgpkit-parser).
# Зависимости ставятся не в образ, а в именованный том /opt/venv командой uv sync:
# на хосте не появляется .venv, а пересборка образа не нужна при смене зависимостей.
# Продакшен-образ — отдельно, на шаге 2.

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
FROM python:3.14-slim-trixie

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
