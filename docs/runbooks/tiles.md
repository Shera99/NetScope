# Runbook: тайлы карты в R2

Подложка и слои карты лежат в бакете R2 и раздаются через CDN Cloudflare с поддомена `tiles.<домен>` (17 §4, D-08). Сервер их не раздаёт, поэтому карта работает и при упавшем сервере.

Дальше `P` — это `docker compose -f compose.prod.yaml --env-file .env.prod`.

## Как это устроено

1. Воркер собирает файлы и публикует их в том `data` (`netscope tiles publish`).
2. Сервис `tiles-sync` раз в 30 секунд смотрит, изменился ли каталог, и повторяет его в R2. Порядок: файлы, затем указатель `current.json`, затем удаление лишнего и очистка CDN. Раз в час — полная сверка.
3. Браузер раз в минуту читает `current.json` и берёт файлы, которые в нём названы.

Файлы неизменны (версия в имени) и кешируются на год, `current.json` — на минуту. Ключи R2 и Cloudflare есть только у `tiles-sync`.

## Настройка (один раз)

1. **Бакет.** R2 → Create bucket → `netscope-tiles`. Отдельный от бэкапов: этот бакет публичный.
2. **Поддомен.** Бакет → Settings → Custom Domains → `tiles.<домен>`. Адрес `r2.dev` не включать.
3. **CORS.** Бакет → Settings → CORS Policy → JSON: вставить [docker/tiles-sync/cors.json](../../docker/tiles-sync/cors.json), заменив `https://netscope.example` на адрес сайта. Без этого браузер не отдаст карте ни один файл.
4. **Правило кеша.** Без него Cloudflare не кеширует `.json` и `.pmtiles`. Домен → Caching → Cache Rules → Create rule:

   | Поле | Значение |
   |---|---|
   | Выражение | `http.host eq "tiles.<домен>"` |
   | Cache eligibility | Eligible for cache |
   | Edge TTL | Use cache-control header if present |
   | Browser TTL | Respect origin |

5. **Токен R2.** R2 → Manage API tokens → Object Read & Write, только бакет `netscope-tiles`.
6. **Токен очистки.** My Profile → API Tokens → Custom token, единственное право Zone → Cache Purge → Purge, только эта зона. Zone ID — на странице Overview домена.
7. **`.env.prod`:** `TILES_ORIGIN`, `TILES_BUCKET`, `R2_ENDPOINT`, `R2_TILES_ACCESS_KEY_ID`, `R2_TILES_SECRET_ACCESS_KEY`, `CF_ZONE_ID`, `CF_PURGE_TOKEN`. `TILES_ORIGIN` вшивается в SPA: после его смены образ `web` нужно пересобрать, а манифест опубликовать заново.
8. Запустить: `scripts/deploy.sh --rebuild`, затем `$P exec worker netscope tiles publish`. Не `up --build`: он подменил бы образ мимо выкладки, и откат вернул бы старый адрес тайлов.

Бесплатный объём R2 — 10 ГБ, 1 млн записей и 10 млн чтений в месяц (developers.cloudflare.com/r2/pricing, проверено 2026-12-19). Тайлы с подложкой z7 — около 200 МБ на версию.

## Проверка

```bash
$P logs --tail 20 tiles-sync
```

Должна быть строка `current.json is now v<N>`. Затем заголовки снаружи:

```bash
curl -s -D - -o /dev/null -H "Origin: https://<домен>" -H "Range: bytes=0-99" "https://tiles.<домен>/tiles/<файл>.pmtiles"
```

Ожидается: `206`, `access-control-allow-origin` с адресом сайта, `cache-control: … immutable`, а при повторе — `cf-cache-status: HIT`. Если `DYNAMIC` — не работает правило кеша.

## Отзыв источника: снять слой не позже чем за 4 часа

1. Приостановить источник (код — из `GET /v1/sources`):

   ```bash
   $P exec db psql -U netscope -c "UPDATE sources.data_source SET status = 'suspended' WHERE code = '<код>'"
   ```

2. Опубликовать манифест без слоя и сразу удалить файлы:

   ```bash
   $P exec worker netscope tiles publish --drop-old
   ```

3. В логе `tiles-sync` в течение минуты должны появиться `deleted <файл>` и `CDN purged`.
4. Убедиться, что прежний адрес файла отвечает `404`.

Снимается один поставщик IXP, а слой остаётся: убрать его из `IXF_ALLOWLIST`, выкатить, выполнить `netscope ingest ixf`, затем шаг 2. Ключ `--drop-old` здесь обязателен: без него прежний файл с данными поставщика лежал бы ещё 7 суток.

Возврат источника — `status = 'active'` и снова `netscope tiles publish`.

## Если что-то не так

| Симптом | Причина и действие |
|---|---|
| Карта пустая, в консоли браузера ошибка CORS | Не настроен CORS (шаг 3) или указан другой адрес сайта. После правки — Purge by hostname для `tiles.<домен>` |
| Карта пустая, в консоли Content Security Policy | Образ `web` собран с другим `TILES_ORIGIN`: пересобрать |
| `file is missing` в логе | Указатель называет файл, которого в томе нет. Выгрузка остановлена намеренно, хранилище цело. `$P exec worker netscope tiles publish`; если нет и подложки — `netscope ingest basemap`, затем publish |
| `sync failed, will retry` повторяется | Строка выше в логе: токен, бакет или `R2_ENDPOINT` |
| `CDN purge failed` | Токен очистки или Zone ID. Адреса сохранены и очистятся при следующей сверке |
| `CDN purge is not configured` | Нет `CF_ZONE_ID` или `CF_PURGE_TOKEN`: удалённые файлы могут оставаться в кеше до года |
| `is larger than 512 MB` | Cloudflare Free не кеширует такие файлы. Уменьшить `NETSCOPE_BASEMAP_MAX_ZOOM` или план Б тайлов (17 §5) |
| Мониторинг: `тайлы на сайте: манифест v…, опубликован v…` | Выгрузка отстала: лог `tiles-sync` |

Локальная проверка всей выгрузки без аккаунтов — `make tiles-sync-test` (S3-сервер вместо R2).
