# Выгрузка тайлов в R2 (шаг 2, 17 §5; D-08): rclone, curl (очистка CDN) и jq. Ключи R2 есть
# только у этого контейнера — ни api, ни воркер их не видят (10 §10.2).
FROM alpine:3.23

RUN apk add --no-cache bash ca-certificates curl jq rclone \
    && adduser -D -u 10001 tiles && mkdir -p /state && chown tiles /state

COPY docker/tiles-sync/tiles-sync.sh /usr/local/bin/tiles-sync
RUN chmod 0755 /usr/local/bin/tiles-sync

# Хранилище задаётся только переменными RCLONE_CONFIG_<ИМЯ>_*: файла конфигурации нет.
ENV RCLONE_CONFIG=/dev/null

USER tiles
ENTRYPOINT ["tiles-sync"]
CMD ["watch"]
