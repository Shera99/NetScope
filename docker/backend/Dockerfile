# Dev-образ backend NetScope: Python 3.14 + uv + компилятор для пакетов из sdist.
#
# Debian trixie — glibc ≥ 2.38 (требование ADF §1 для pytricia и pybgpkit-parser).
# Зависимости ставятся не в образ, а в именованный том /opt/venv командой uv sync:
# на хосте не появляется .venv, а пересборка образа не нужна при смене зависимостей.
# Продакшен-образ — отдельно, на шаге 2.
FROM python:3.14-slim-trixie

COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /uvx /bin/

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app/backend
