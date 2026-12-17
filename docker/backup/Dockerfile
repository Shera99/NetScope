# Образ бэкапа БД NetScope (шаг 2, решение владельца 2026-12-17, 17 §4): pg_dump раз в сутки,
# шифрование age (открытый ключ на сервере, закрытый — у владельца вне инфраструктуры),
# выгрузка rclone в R2. Клиент PostgreSQL той же major-версии, что сервер (18).
FROM postgres:18-trixie

RUN apt-get update \
    && apt-get install -y --no-install-recommends age rclone curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY docker/backup/netscope-db.sh /usr/local/bin/netscope-db
RUN chmod 0755 /usr/local/bin/netscope-db \
    && mkdir -p /work && chown postgres:postgres /work

# Хранилище rclone задаётся только переменными RCLONE_CONFIG_<ИМЯ>_*: файла конфигурации нет.
ENV RCLONE_CONFIG=/dev/null

USER postgres
WORKDIR /work
ENTRYPOINT ["netscope-db"]
CMD ["schedule"]
