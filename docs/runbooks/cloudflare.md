# Runbook: лимиты L0 и кеш `/v1` в Cloudflare

Слой L0 (11 §8.1, 07 §7.1) — правило Cloudflare перед Tunnel: грубая защита origin по IP. Это настройка в панели Cloudflare, кода у неё нет. Остальные слои шага 2 (решение владельца 2026-12-17, 17 §4):

- **L1** — потолок одновременных расчётов маршрутов на процесс `api` (`NETSCOPE_L1_ROUTE_SLOTS`, по умолчанию 7; ответ `503 SERVICE_UNAVAILABLE` + `Retry-After`);
- **L2** (GCRA в PostgreSQL по псевдониму IP) — не делается до появления аккаунтов или реальной нагрузки.

## Что даёт тариф Free

Сведения проверены 2026-12-17 по странице https://developers.cloudflare.com/waf/rate-limiting-rules/ (страница изменена 2026-08-25):

- одно правило rate limiting;
- счёт только по IP;
- окно счёта — 10 с;
- время блокировки — 10 с;
- в выражении правила доступны путь и признак Verified Bot;
- счётчики запаздывают на несколько секунд.

Считаются ли ответы из кеша CDN, страница не говорит. Если это важно, проверить на домене: послать серию запросов к закешированному `/v1/sources` и посмотреть события в Security → Events.

## Правило

Security → WAF → Rate limiting rules → Create rule:

| Поле | Значение |
|---|---|
| Имя | `netscope-api-l0` |
| Выражение | `starts_with(http.request.uri.path, "/v1/") or http.request.uri.path eq "/readyz"` |
| Характеристика | IP (на Free — единственная) |
| Порог | 100 запросов за 10 с |
| Действие | Block на 10 с |

**Почему 100 за 10 с.** Интерфейс делает 1–3 запроса к API за действие пользователя (маршрут, карточка, поиск с задержкой ввода). 10 запросов в секунду с одного IP — это скрипт или очень большой NAT. Стартовые параметры GCRA L2 в 07 §7.2 (10 единиц/с, всплеск 100) дают тот же порядок. Если в Security → Events видны блокировки обычных пользователей (общий NAT, мобильные сети), поднять порог до 200.

**Что не покрыто.** Статика и тайлы идут через CDN и под правило не попадают. На шаге 3 правило перенацеливается на `POST /v1/measurements` и `/auth/*` (11 §8.2, уточнение Stage 5): правило на Free одно.

## Правило кеша для `/v1`

JSON Cloudflare по умолчанию не кеширует (07 §6.1, п. 3): без правила каждый запрос доходит до сервера, а при его сбое `stale-if-error` не работает. Домен сайта → Caching → Cache Rules → Create rule:

| Поле | Значение |
|---|---|
| Выражение | `http.host eq "<домен>" and starts_with(http.request.uri.path, "/v1/")` |
| Cache eligibility | Eligible for cache |
| Edge TTL | Use cache-control header if present, bypass cache if not |
| Browser TTL | Respect origin |

Сроки задаёт сам API (`Cloudflare-CDN-Cache-Control`, 60–300 с), ошибки приходят с `no-store`. Always Online в зоне выключить: он отключает `stale-if-error`.

Проверка — второй запрос подряд отвечает `cf-cache-status: HIT`:

```bash
for i in 1 2; do curl -s -D - -o /dev/null "https://<домен>/v1/sources" | grep -i cf-cache-status; done
```

## Проверка лимита после включения

1. Из своей сети сделать 150 запросов за несколько секунд:

   ```bash
   for i in $(seq 150); do curl -s -o /dev/null -w '%{http_code}\n' "https://<домен>/v1/sources?probe=$i"; done | sort | uniq -c
   ```

   Ожидается: первые ≈ 100 — `200`, затем `429` от Cloudflare (не Problem: тело и заголовки Cloudflare).
2. Через 10–20 с запросы снова проходят.
3. В Security → Events видно срабатывание правила `netscope-api-l0`.

Параметр `probe` нужен, чтобы запросы не отдавались из кеша CDN.
