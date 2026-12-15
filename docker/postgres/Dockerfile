# PostgreSQL 18 + PostGIS 3 для NetScope.
#
# Официальный образ postgis/postgis публикуется только под linux/amd64, поэтому
# собираем свой поверх postgres:18-trixie (есть arm64): пакет PostGIS ставится из
# репозитория PGDG, который уже подключён в базовом образе.
FROM postgres:18-trixie

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        postgresql-18-postgis-3 \
        postgresql-18-postgis-3-scripts \
    && rm -rf /var/lib/apt/lists/*

# Расширения создаются при первой инициализации кластера (только dev-окружение).
# В схеме приложения они дополнительно объявляются миграциями Alembic.
COPY initdb/ /docker-entrypoint-initdb.d/
