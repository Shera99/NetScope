# 07. API Design — REST `/v1`, OpenAPI 3.1, сценарии

| Поле | Значение |
|---|---|
| Документ | 07-api-design.md |
| Владелец (агент) | netscope-backend-architect |
| Модель | Sonnet 5.5 (`claude-sonnet-5-5`) |
| Дата | 2026-12-15 |
| Статус | Stage 6 — финальная редакция (2026-12-15) |
| Основание | ADF §4 (D-18), §3.5 и D-29 (лицензии, `source_set`), §5.1 и D-10 (`PathObservation`), §5.3–5.5 и D-27, D-11 (измерения), §8.3 и D-17 (безопасность), D-05 (кеш, лимиты), D-26 (`DATA_REBUILDING`), D-21 (confidence); FR-5, FR-7, FR-12, FR-13; R2-6; R3-7, R3-8; ревизия 4 (10.15, 10.16). ТЗ: `research/00-master-prompt.md` §5.5 |

**Приоритет источников.** Реестры ADF 10.12–10.16 и «Ревизия 1/2/3/4» (R4 > R3 > R2 > R1) > текст разделов ADF > Stage 2/3 (`research/stage4/handoff-digest.md` §0). Новых архитектурных решений в документе нет. Детализация в рамках утверждённого помечена **«уточнение Stage 5»**; в Stage 6 уточнения, перечисленные в реестре 10.15 и 10.16, ратифицированы ревизией 4 (метка снята там, где указано). Места, где ADF не хватало или противоречил сам себе, вынесены в раздел 16; у каждого указан итог.

**Связанные документы:** [05-system-architecture.md](05-system-architecture.md) (роли, потоки), [06-database-design.md](06-database-design.md) (таблицы `measurement`, `idempotency_key`, `rate_limit_gcra`), [08-network-routing-engine.md](08-network-routing-engine.md) (содержимое `RouteSet`, S0–S4, геопроекция, confidence), [09-frontend-map-architecture.md](09-frontend-map-architecture.md) (клиент API, SSE, URL-состояние), [10-infrastructure-devops.md](10-infrastructure-devops.md) (Cloudflare, единый origin, `/readyz`), [11-security.md](11-security.md) (аутентификация, TargetPolicy, согласие, антисибил), [14-architecture-decisions.md](14-architecture-decisions.md), [15-risks-and-limitations.md](15-risks-and-limitations.md), [16-performance-and-capacity.md](16-performance-and-capacity.md).

**Маркировка.** `[V]` — проверено по первичному источнику; `[S]` — вторичный источник; `[U]` — не проверено; `[E]` — оценка, калибруется в Phase 0 (SP-04) и не является гарантией. Числа без пометки взяты из ADF и выжимки (`handoff-digest.md` §5). Числа, которых там нет, помечены `[E]`.

---

## Содержание

1. Назначение и охват
2. Принципы API
3. Сквозные соглашения (конверт, идентификаторы, пагинация, версионирование)
4. Ошибки: RFC 9457, `reason_code`, транспортные коды
5. Аутентификация, CSRF, единый origin
6. Кеширование
7. Лимиты: слои L0–L4, GCRA, квоты, `Idempotency-Key`
8. Лицензионная сериализация и атрибуция
9. Модель данных ответов
10. Каталог эндпоинтов (обзор)
11. Карточки эндпоинтов
12. Сценарии end-to-end
13. Требования к OpenAPI-документации реализации
14. Соответствие ТЗ §5.5
15. Открытые вопросы
16. Замечания к утверждённым решениям
17. Источники

---

## 1. Назначение и охват

API — единственный программный интерфейс SPA к `api` (modular monolith, [05](05-system-architecture.md)). Публичный API с ключами — Phase 3; тот же контракт.

В документе описано, что видит клиент: пути, параметры, тела, ответы, кеш, лимиты, ошибки, фаза. Как считаются маршруты и confidence — в [08](08-network-routing-engine.md); схема БД — в [06](06-database-design.md).

**Фазы и охват.** Метки фаз: `1a` (закрытая бета), `1b` (публичная бета), `1.5`, `2`, `3`.

| Фаза | Что даёт API |
|---|---|
| 1a | Search, endpoints, ASN, Prefix/IP, Catalog, Map layers, Routes (`logical_observed`, S0–S4), Compare (уровень AS), Snapshots, Sources, Health |
| 1b | Me/Auth (включая `sessions[]`, `DELETE /v1/me`), `GET /v1/me/measurements`, Measurements (SSE и polling), `measured` + `geo_projection`, Compare по IXP, городу и RTT для измеренных, Opt-out, квоты Free, Turnstile, `POST /v1/snapshots/{snap_id}/hide` |
| 1.5 | `logical_inferred` за флагом (условие №11), `physical_inferred` (при C-04 и SP-05), экспорт, SEO-оболочка; `GEO_METHOD_NOT_VALIDATED`; системные тесты (без публичных эндпоинтов) |
| 2 | History, events stream, `map/objects`, topology, alternatives |
| 3 | Projects, shares, API keys, usage, analysis/dependency |

**Порядок релизов (S6-37, «атлас сначала»).** 1a заканчивается публичным атласом: анонимный периметр (чтение `/v1/*` без сессии, лимиты L0, класс данных B/C и детектор перебора) публичен с конца 1a. `measured` — второй публичный релиз в конце 1b (по инвайтам после G0-2, публично после G0-1b и юридических артефактов). Контракт от этого не меняется: порядок влияет только на то, какие эндпоинты включены в какой момент.

**Сущностей плана, подписки и биллинга в MVP нет** (S5-72): они появятся в Phase 3 через ADR до лицензионного гейта.

**Вне API MVP:** GraphQL, WebSocket-only, отдельный внутренний API, `POST /v1/routes/query` как основной способ чтения, анонимные измерения, типы `http` и `dns` (D-18, D-11).

---

## 2. Принципы API

| № | Принцип | Основание |
|---|---|---|
| 1 | REST, префикс `/v1`, OpenAPI 3.1, контракт первым. SPA генерирует типы из схемы | ADF §4.1 п. 1 |
| 2 | Wire-формат `snake_case`. Маршруты — discriminated union (`oneOf` + `discriminator: kind`) | §4.1 п. 2, D-10 |
| 3 | Конверт `{data, meta, links}`. Неприменимая метрика — `null` + `reason_code`. Локализация — на клиенте | §4.1 п. 3 |
| 4 | Ошибки — RFC 9457 `application/problem+json` с расширениями `code`, `request_id`, `retry_after`, `provider` `[V]` | §4.1 п. 4 |
| 5 | `/v1` меняется только аддитивно; ломающее — `/v2` параллельно | §4.1 п. 5 |
| 6 | Курсорная пагинация. Списки данных уровня B/C анонимам целиком не отдаются | §4.1 п. 6, D-29 |
| 7 | `Idempotency-Key` обязателен на `POST`, которые создают ресурс или тратят квоту: `/v1/measurements`, `/v1/opt-out-requests`; на `POST /v1/snapshots` необязателен; на `compare`, `hide`, `/auth/*` не требуется. Хранилище — PG | §4.1 п. 7; S5-54, S6-17 |
| 8 | Асинхронные операции: `202` + `Location`, затем SSE с обязательным polling-fallback | §4.1 п. 8 |
| 9 | Кеш по классам ответов (раздел 6) | §4.1 п. 9 |
| 10 | Единый origin, CORS не нужен; CSRF — токен для запросов с сессионной cookie; анонимные `POST` — `Origin`, `Content-Type`, `Sec-Fetch-Site` | §4.1 п. 10; S6-17 |
| 11 | Веса стоимости запросов; потолки тела и числа маршрутов | §4.1 п. 11 |
| 12 | Документация по стандарту заказчика для FastAPI (раздел 13) | §4.1 п. 12; глобальный `CLAUDE.md` |
| 13 | Три типа маршрута (`logical_observed`, `measured`, `physical_inferred`) не смешиваются в поле, сегменте или метрике. Сравнение — только через `projection` | протокол команды §2, D-10 |
| 14 | Лицензионная сериализация fail-closed: недопустимый `source_set` даёт `null` + `SOURCE_NOT_DISPLAYABLE` и запись в audit | D-29, §3.5 |
| 15 | Уровень confidence считает API; клиент его не пересчитывает | D-21, FRONTEND-11 |
| 16 | Клиент обязан игнорировать неизвестные поля и терпимо относиться к новым значениям enum (`reason_code`, `kind`, `status`) — иначе «аддитивность» неисполнима | уточнение Stage 5 |

---

## 3. Сквозные соглашения

### 3.1. Конверт успешного ответа

```json
{
  "data": { },
  "meta": {
    "request_id": "req_01JF3Q8Z7M2K9T4VXW6N5B0C1D",
    "dataset_version": 412,
    "policy_epoch": 17,
    "data_as_of": {
      "ris": "2026-12-15T08:00:00Z",
      "routeviews": "2026-12-15T08:00:00Z",
      "iptoasn": "2026-12-15T09:00:00Z"
    },
    "sources": [
      {"id": "ris", "name": "RIPE RIS", "license_code": "RIPE-NCC-TOS", "url": "https://ris.ripe.net/"},
      {"id": "routeviews", "name": "RouteViews", "license_code": "CC-BY-4.0", "url": "https://www.routeviews.org/"}
    ],
    "attribution": [
      {"source_id": "ris", "text": "Data: RIPE NCC RIS", "url": "https://ris.ripe.net/"}
    ]
  },
  "links": {"self": "/v1/routes?a=AS64500&b=198.51.100.7"}
}
```

- Значения `license_code` и URL в примерах иллюстративные. Нормативный перечень требований к атрибуции — `research/stage2/infra.md` §D.4 (ADF §3.5).
- `meta.dataset_version` — `release_id` выпуска данных `data_release(release_id, rib_version, graph_version, source_versions jsonb, published_at)` (целое; S5-33, [06](06-database-design.md)). Выпуск создаётся при публикации RIB-вида или графа; версии справочников (IX-F, DB-IP, iptoasn, `org_group`, VRP) закрепляются в ближайшем выпуске и отдельного выпуска не создают. Клиент сравнивает значение только на равенство. Версия одного источника (`provenance[].dataset_version`, `GET /v1/sources`) — другое понятие: BC1 `dataset_version` остаётся версией одного источника.
- `policy_epoch` — целое, растёт при каждом пересчёте эффективной политики (раздел 8.4). Поле **утверждено** (S5-50, ревизия 4); входит в ETag, в `meta.policy_epoch` и в ключ слоя кеша L1; в `route_id` не входит.
- `meta.superseded_route_id` — только в ответе `GET /v1/routes/{route_id}` и `compare?ids=`, если выпуск `release_id` из идентификатора удалён и расчёт выполнен на текущем выпуске (раздел 11.8).
- `data_as_of` — по источникам, RFC 3339 UTC. Время у каждого peer своё (`observed_at` на уровне маршрута).
- Поля `sources[]` и `attribution[]` перечисляют только источники, вошедшие в `source_set` значений этого ответа. Список, который не публикуется, туда не попадает (см. 8.3).
- `links` — абсолютные пути (без хоста); для списков — `next`.
- Единицы: расстояния — километры (`radius_km`), RTT — миллисекунды (`rtt_ms`), время — RFC 3339 UTC, координаты — объект `{"lon": …, "lat": …}` (не массив — чтобы не путать порядок).
- Ответы без тела: `204` (logout). Ошибки — только раздел 4.

### 3.2. Идентификаторы

| Сущность | Формат | Примечание |
|---|---|---|
| `request_id` | `req_` + ULID | Дублируется в заголовке `X-Request-ID` |
| `route_id` | Логический: `r1.<base64url(канонический spec + ключ элемента)>.<release_id>`. Измеренный: `m.<measurement_id>.<result_index>` | **Обратим, хранилища спецификаций нет** (S5-47): `GET /v1/routes/{route_id}` и `compare?ids=` декодируют spec и пересчитывают. Ключ элемента — peer или U. Канонизация spec (нормализация `a`, `b`, `kinds`, `at`, `vantage`, ключа элемента) — [08](08-network-routing-engine.md). Таблица `route_spec` не вводится ([06](06-database-design.md)) |
| `measurement_id` | `msr_` + 26 символов base32 из CSPRNG | Не перечислимый; доступ только владельцу |
| `snap_id` | `snp_` + 26 символов base32 из CSPRNG | ≥ 128 бит энтропии (ADF §4.2) |
| ASN | число в пути (`/v1/asns/64500`); в параметрах `a`, `b` — `AS64500` | `AS`-префикс отличает ASN от целого числа |
| IP, CIDR | канонический текст RFC 5952 для IPv6; в пути CIDR — см. раздел 11.4 | |

Формат `route_id` утверждён ревизией 4 (S5-47); формат остальных id — уточнение Stage 5: ADF требует лишь энтропию `snap_id`. Долговременная ссылка — только snapshot: `release_id` в `route_id` удаляется вместе с выпуском.

### 3.3. Пагинация

- Курсорная, keyset: `?limit=&cursor=`. `limit` по умолчанию 50, максимум 100 `[E]`.
- Ответ: `data` — массив, `links.next` — URL со следующим курсором (отсутствует на последней странице), `meta.page = {"limit": 50, "has_more": true}`.
- Курсор непрозрачен (base64url от `(sort_key, id, release_id)`). `total` не отдаётся по умолчанию (дорого `[S]`, Stage 2 backend §3.9).
- Если версия данных в курсоре уже снята (предыдущий выпуск данных живёт ≥ 10 мин), сервер отвечает `410` с `code: CURSOR_EXPIRED`; клиент начинает список заново.
- Список целиком анонимам не отдаётся, если его элементы относятся к данным уровня B/C (D-29): потолок глубины страницы и суточный потолок уникальных объектов B/C (раздел 8.5). Эндпоинтов-списков `ixps`, `facilities`, `cables` нет — поиск идёт через `/v1/search`.

### 3.4. Версионирование и депрекация

1. `/v1` меняется только **аддитивно**: новые необязательные поля и параметры, новые эндпоинты, новые значения enum (поэтому п. 16 раздела 2). Удаление, переименование, смена типа и смысла — только `/v2`.
2. Депрекация эндпоинта или поля:
   - `Deprecation: @<unix-time>` — RFC 9745 (Proposed Standard, март 2025), значение — Structured Field Date `[V]` https://www.rfc-editor.org/rfc/rfc9745;
   - `Sunset: <HTTP-date>` — RFC 8594; дата Sunset не раньше даты Deprecation `[V]`;
   - `Link: <…>; rel="deprecation"` на документ с описанием миграции (рекомендация RFC 9745) `[S]`;
   - в OpenAPI — `deprecated: true`.
3. Срок параллельной поддержки `/v1` после выхода `/v2` в ADF не назван. **Предложение Stage 5:** фиксировать ADR при выпуске `/v2`; для публичного API Phase 3 — не менее 6 мес. `[E]`.
4. `info.version` OpenAPI — semver контракта; он не равен номеру `/v1`.
5. CI: сравнение схемы с предыдущей версией (инструмент `openapi-diff` или аналог — выбор при реализации `[U]`) блокирует ломающие изменения в `/v1`.
6. Фазовые поля и значения enum (`logical_inferred`, `physical_inferred`, `GEO_METHOD_NOT_VALIDATED`) **присутствуют в схеме с Phase 0**, но возвращаются только при включении фазы. Поэтому включение фазы не меняет контракт.

### 3.5. Время, `at`, история

- `at` в `GET /v1/routes` в MVP принимает только `latest` (по умолчанию). Любое иное значение — `422`, `code: VALIDATION_ERROR`, `errors[].pointer = "at"`: история — Phase 2 (BC7 пишет данные с 1a, интерфейса нет).

---

## 4. Ошибки

### 4.1. Формат

`Content-Type: application/problem+json`, RFC 9457 `[V]` https://www.rfc-editor.org/rfc/rfc9457. Стандартные поля `type`, `title`, `status`, `detail`, `instance`; расширения ADF: `code`, `request_id`, `retry_after`, `provider`.

**Уточнение Stage 5** — дополнительные расширения (клиент их игнорирует, если не знает, RFC 9457 §3.2 `[V]`):

| Расширение | Когда |
|---|---|
| `errors[]` | Ошибки валидации: `{pointer, message, code}`; `pointer` — JSON Pointer или имя query-параметра |
| `candidates[]` | `ENDPOINT_AMBIGUOUS`, `ENDPOINT_NEEDS_NETWORK_CHOICE` |
| `quota` | `QUOTA_EXHAUSTED`: `{name, limit, used, reset_at}` |
| `links` | Подсказки: `links.current` у `ROUTE_VERSION_RETIRED`, `links.resolve` у `ENDPOINT_*` |

Текст `title` и `detail` — на английском (машинно-стабильный); локализует клиент по `code`. `type` — URI `https://<домен>/problems/<code-kebab-case>` (домен — после G0-1 `[U]`; в примерах `netscope.example`).

```json
{
  "type": "https://netscope.example/problems/quota-exhausted",
  "title": "Daily measurement quota exhausted",
  "status": 429,
  "detail": "The daily limit of 10 measurements is used up.",
  "instance": "/v1/measurements",
  "code": "QUOTA_EXHAUSTED",
  "request_id": "req_01JF3Q8Z7M2K9T4VXW6N5B0C1D",
  "retry_after": 41230,
  "quota": {"name": "measurements_per_day", "limit": 10, "used": 10, "reset_at": "2026-12-16T00:00:00Z"}
}
```

`Retry-After` (секунды, RFC 9110) дублирует `retry_after` на 429 и 503. Идентификатор запроса — заголовок `X-Request-ID`.

### 4.2. `code` и `reason_code`: два слоя

- **`reason_code`** — доменный каталог ADF §4.4 + выжимка 6.4 (**22 кода**: 17 + 5 по S5-06, S5-48, S5-53; раздел 4.3). Используется и в ошибках (`code`), и внутри успешных ответов (`null` + `reason_code`, статус элемента `unavailable`). Владелец доменного каталога — архитектор; новые коды согласуются с ним.
- **Транспортные коды `code`** (раздел 4.4) — отдельный словарь протокольного уровня (валидация, аутентификация, лимиты, идемпотентность). Они утверждены ревизией 4 (S5-53), не являются `reason_code` и в полях `reason_code` не встречаются. Владелец транспортного словаря — этот документ.
- **Правило двух словарей.** `Problem.code` берёт значение из объединения двух словарей. Элементы данных (`null` + причина, статус `unavailable`) несут только `reason_code`.

### 4.3. Каталог `reason_code` (полный, 22 кода)

Колонки: где встречается, HTTP-статус при возврате ошибкой, поведение в успешном ответе. «Поле» — `null` + `reason_code` в теле при статусе `200`.

| Код | Когда | Ошибка (HTTP) | В успешном ответе | Фаза |
|---|---|---|---|---|
| `TARGET_NOT_IN_RIB` | Цель не покрыта префиксом из нашей RIB (проверка по `prefix_origin`, не по RIB-виду) | `422` на `POST /v1/measurements` (ворота 3 TargetPolicy) | Элемент `RouteSet` `unavailable` | 1a |
| `NO_PROBE_WITHIN_LEVEL` | Нет probe в допустимом уровне L0–L5 | `422` на `POST /v1/measurements` | — | 1b |
| `LEVEL_REQUIRES_EXPLICIT_CHOICE` | L4–L5 запрошены без явного выбора | `422` | — | 1b |
| `QUOTA_EXHAUSTED` | Исчерпана квота пользователя | `429` + `Retry-After` | — | 1b |
| `PROVIDER_BUDGET_EXHAUSTED` | Исчерпан бюджет провайдера (час, сутки) или admission control: оценка ожидания в очереди > 60 с (S6-27) | `503` + `Retry-After` | Статус измерения `failed` или `rejected` | 1b |
| `POLICY_DENIED` | Отказ TargetPolicy: канонизация, deny-list IANA, allowlist `2000::/3`, абонентская цель для непроверенного пользователя (ворота 5, S6-20, S5-76), sweep-эвристики (без `Retry-After`) | `403` | Измерение `rejected` (повторная проверка при отправке) | 1b |
| `TARGET_OPTED_OUT` | Цель в opt-out | `403` | Измерение `rejected`; кеш не отдаётся | 1b |
| `SOURCE_NOT_DISPLAYABLE` | Недопустимый `source_set` (fail-closed) | — (код только внутри полей; объект целиком → `404 NOT_FOUND` без этого кода, раздел 8.2) | Поле `null` | 1a |
| `KIND_NOT_APPLICABLE` | Метрика неприменима к `kind` (например RTT у `logical_observed`) | — | Метрика `null` | 1a |
| `ENDPOINT_AMBIGUOUS` | Ввод неоднозначен (несколько origin AS у адресов hostname) | `422` + `candidates[]` | `GET /v1/endpoints/resolve` отдаёт `status: ambiguous` | 1a |
| `ENDPOINT_NEEDS_NETWORK_CHOICE` | Город или объект карты — нужно выбрать сеть | `422` + `candidates[]` | `resolve` отдаёт `status: needs_network_choice` | 1a |
| `GEO_RADIUS_TOO_LARGE` | Радиус диска 100 км × RTT_min + `u_anchor_km` > 300 км (при `u_anchor_km` = 100 км — RTT_min > 2 мс; единый критерий S6-15, S6-30; совместим с `CHECK radius_km <= 300`, [06](06-database-design.md) §10.1) | — | У hop'а нет диска, есть `distance_bound_km` | 1b |
| `TIME_WINDOW_MISMATCH` | В `compare` разница `observed_at` > 6 ч `[E]` для маршрутов одного `kind` и > 16 ч `[E]` для пары `logical_observed` ↔ `measured` (S5-12; калибровка в SP-08) | — | Предупреждение в `data.warnings[]` | 1a |
| `PROVIDER_UNAVAILABLE` | Провайдер недоступен, circuit breaker или kill-switch | `503` + `Retry-After` | Измерение `failed` | 1b |
| `DATA_REBUILDING` | Нет текущей версии RIB-вида (FR-13, D-26) | `503` + `Retry-After` на `routes` и `compare` | Поле `null` у карточек Prefix/IP; остальное работает | 1a |
| `GEO_PROBE_POSITION_UNVERIFIED` | У hop'а нет диска: probe не якорь по тегу облачного региона | — | У hop'а нет диска, есть `distance_bound_km` | 1b |
| `GEO_METHOD_NOT_VALIDATED` | Пара (`method`, `hop_class`) не допущена или hop вне области валидности | — | У hop'а нет позиции | 1.5 |
| `ENDPOINT_NOT_POSITIONED` | Метрика или геометрия требует позиции конечной точки, а её нет: ASN, prefix без единого города, geo-IP только до страны (`RTT_lb`, логическая дуга) (S5-06, S5-66) | — | Метрика или дуга `null` | 1a |
| `NO_VANTAGE_FOR_SUBSTITUTION` | `pfx(B)` есть в RIB, но ни один уровень S0–S4 не дал пути (S5-06) | — | Элемент `RouteSet` `unavailable` | 1a |
| `MEASUREMENT_NOT_REQUESTED` | Элемент `measured` в `GET /v1/routes`: измерение для этой пары не запрошено или цель не курируемая (S5-48) | — | Элемент `unavailable` + `links.measure` | 1b |
| `ENDPOINT_UNRESOLVABLE` | Hostname не резолвится или резолвер недоступен (FR-7; S5-53) | `422` | `resolve`: `422` как ошибка ввода | 1a |
| `TARGET_RATE_LIMITED` | Глобальный лимит на цель исчерпан (S5-53, S6-21); порог не раскрывается | `429` + `Retry-After` до конца окна | Измерение `rejected` при повторной проверке | 1b |

**Прочее.**
- `UNCONFIRMED_HOP_AS` — флаг в `confidence.basis[]`, а не `reason_code` (R2-2, R3-6).
- Код `PROVIDER_RATE_LIMITED` из примера Stage 2 в каталог не входит; 429 провайдера отражается как `PROVIDER_BUDGET_EXHAUSTED` или `PROVIDER_UNAVAILABLE`.
- Сбой DNS-резолва hostname (FR-7) — `ENDPOINT_UNRESOLVABLE` (`422`; hostname не разрешился, истёк таймаут, нет A/AAAA или резолвер недоступен). Если хотя бы один из адресов hostname в deny-list — `POLICY_DENIED`.
- Лимит на цель — `429 TARGET_RATE_LIMITED` + `Retry-After` до конца окна, без раскрытия порога. Sweep-эвристики отвечают `403 POLICY_DENIED` без `Retry-After`.
- Метрики и геометрия, которым нужна позиция конечной точки, получают `ENDPOINT_NOT_POSITIONED`, а не `KIND_NOT_APPLICABLE`: `KIND_NOT_APPLICABLE` — только когда метрика не определена для `kind`.

### 4.4. Транспортные коды (утверждены ревизией 4, S5-53)

| `code` | HTTP | Когда |
|---|---|---|
| `BAD_REQUEST` | 400 | Неразбираемое тело или заголовок |
| `IDEMPOTENCY_KEY_REQUIRED` | 400 | У `POST /v1/measurements` или `/v1/opt-out-requests` нет `Idempotency-Key` `[V]` (draft-ietf-httpapi-idempotency-key-header) |
| `AUTH_REQUIRED` | 401 | Нужна сессия |
| `FORBIDDEN` | 403 | Действие над **видимым**, но чужим ресурсом, где существование уже раскрыто (например `hide` чужого snapshot'а, который пользователь видит). Чужое измерение, недоступное по правилам видимости (S5-57), и неизвестный id дают одинаковый `404 NOT_FOUND` |
| `REAUTH_REQUIRED` | 403 | `DELETE /v1/me` без свежего входа (≤ 10 мин `[E]`) |
| `CSRF_FAILED` | 403 | Нет или неверный CSRF-токен либо `Origin` |
| `TURNSTILE_FAILED` | 403 | Проверка Turnstile не пройдена или просрочена |
| `NOT_FOUND` | 404 | Нет объекта; также объект скрыт лицензией (раздел 8.2); чужое измерение, недоступное по правилам видимости |
| `IDEMPOTENCY_IN_PROGRESS` | 409 | Повтор ключа во время обработки `[V]` |
| `STATE_CONFLICT` | 409 | Операция несовместима с состоянием (например `hide` для чужого) |
| `ROUTE_VERSION_RETIRED` | 410 | Резерв: пересчёт `route_id` невозможен (например, снят источник); обычно выпуск `release_id` удалён — тогда расчёт идёт на текущем выпуске, ответ `200` с новым `route_id` и `meta.superseded_route_id` (S5-47); `links.current` ведёт на пересчёт |
| `CURSOR_EXPIRED` | 410 | Версия данных курсора снята |
| `PAYLOAD_TOO_LARGE` | 413 | Тело больше потолка |
| `URI_TOO_LONG` | 414 | URL длиннее потолка (например `compare?ids=` с 8 длинными `route_id`); клиент использует `POST compare` `[E]` |
| `VALIDATION_ERROR` | 422 | Ошибка параметра или тела; `errors[]` |
| `IDEMPOTENCY_KEY_REUSED` | 422 | Тот же ключ с другим телом `[V]` |
| `RATE_LIMITED` | 429 | Слой лимитов L1 или L2 (GCRA), суточный потолок snapshot'ов |
| `INTERNAL_ERROR` | 500 | Необработанная ошибка (в Sentry без PII) |
| `SERVICE_UNAVAILABLE` | 503 | Перегрузка (насыщение класса приоритета, слой L1), недоступна проверка Turnstile (fail-closed) |
| `SERVICE_READ_ONLY` | 503 | Режим read-only: флаг конфигурации; изменяющие запросы получают этот код, `GET` работают, kill-switch измерений включается автоматически (S5-36) |

Правила:
- ошибки валидации FastAPI (`422` по умолчанию) переписываются в формат Problem; сырой формат `detail: [...]` наружу не уходит;
- `403` на `POLICY_DENIED` и `TARGET_OPTED_OUT` и `429 TARGET_RATE_LIMITED` не раскрывает диапазоны deny-list и сведения о владельце цели; детали — только в audit;
- коды `5xx` не содержат стек и имена внутренних сервисов.

---

## 5. Аутентификация, CSRF, единый origin

### 5.1. Субъекты

| Субъект | Как определяется | Что доступно |
|---|---|---|
| Аноним | без сессии; идентификатор для лимитов — HMAC-псевдоним IP `[E]` | Чтение публичных GET, `routes`, `compare` (без `m.`-идентификаторов), `snapshots`, `sources`, `opt-out-requests` (Turnstile). Из `measured` — только измерения курируемых целей (S5-57) |
| Пользователь | серверная сессия в PG | Всё выше + измерения, `me`, квоты |
| API key (механизм есть, публично — Phase 3) | `Authorization: Bearer <ключ>`; в БД SHA-256, scopes, префикс | В MVP не выдаётся; для пользователей SPA не используется |
| Внутренний | сеть `internal` и Cloudflare Access | `/metrics`, admin kill-switch |

**Измерения только для вошедших пользователей** (D-11). Анонимные измерения отклонены. Результаты `measured` видят вошедшие; анонимы — только измерения курируемых целей (≈ 20–50 общеизвестных целей `[E]`, список ведёт product; такие измерения запускают вошедшие пользователи с согласием, системных измерений в MVP нет; S5-57).

### 5.2. Вход: OIDC + PKCE (Google), OAuth 2.0 + PKCE (GitHub) (1b)

Authorization Code + PKCE, провайдеры Google и GitHub (D-17, D-09, S6-05). Пути вне `/v1` (ADF §4.2): `GET /auth/login`, `GET /auth/callback`, `POST /auth/logout`.

**Два пути получения личности.** GitHub не реализует OIDC и не выдаёт ID-токенов `[V]`; PKCE (S256) для GitHub поддерживается с 2025-07-14 `[V]`. Поэтому:

| Провайдер | Протокол | Как получается личность | Проверки |
|---|---|---|---|
| Google | OIDC + PKCE | ID-токен; `iss`, `aud`, `exp`, `nonce`, `email_verified` | все перечисленные |
| GitHub | OAuth 2.0 + PKCE | `GET /user` через egress-proxy; ключ личности — числовой `id`; e-mail — `GET /user/emails` (primary, verified); scopes `read:user user:email`; токен не хранится | `nonce`, `iss`, `aud` неприменимы; проверка возраста и активности аккаунта |

| Шаг | Детали |
|---|---|
| 1. `GET /auth/login?provider=github\|google&return_to=/path` | Сервер генерирует `state` и `code_verifier` и ставит короткоживущую cookie `__Host-ns_login` (случайное значение ≥ 128 бит; `HttpOnly; Secure; SameSite=Lax`; ≤ 10 мин `[E]`). На сервере `state` сохраняется вместе с хешем этой cookie, `code_verifier` и `return_to` (FRONTEND-9). `return_to` — только относительный путь SPA; иначе `400`. `302` на IdP |
| 2. `GET /auth/callback?code=&state=` | Если cookie `__Host-ns_login` нет или её хеш не совпадает с записью `state` — `400`; запись одноразовая (RFC 9700, защита от CSRF при входе `[V]` https://www.rfc-editor.org/rfc/rfc9700: без привязки жертва входит в аккаунт атакующего по его callback-ссылке). Затем обмен кода с `code_verifier` и получение личности по таблице выше. Блок одноразовых доменов (антисибил, §7.3). Turnstile — на регистрации. То же правило — при связывании второго провайдера |
| 3. Сессия | Запись в `session` (PG). Cookie `__Host-` (имя `__Host-ns_session` `[E]`): `HttpOnly; Secure; Path=/; SameSite=Lax`, без `Domain`. TTL — [11](11-security.md) §6.3: простой 30 сут., абсолютный 90 сут. `[E]` |
| 4. `302` на `return_to` | Состояние SPA восстанавливается по URL (D-09) |
| `POST /auth/logout` | Удаляет сессию; `204`; CSRF-токен обязателен. `scope=all` — завершить все сессии пользователя. Идемпотентность не требуется |

Пока G0-1 не пройден, регистрация закрыта (`/auth/login` для новых пользователей возвращает `403`, `code: FORBIDDEN`, `detail: "registration closed"`); RU публично не включается (D-31). Закрытая бета 1a — Cloudflare Access или инвайт-коды (FR-9, [10](10-infrastructure-devops.md)).

### 5.3. CSRF

- **Запросы с сессионной cookie** (небезопасные методы `POST`, `PUT`, `PATCH`, `DELETE` и `POST /auth/logout`) требуют **обоих**: заголовок `X-CSRF-Token` (токен выдаёт `GET /v1/me`, он остаётся 1b) и `Origin`, совпадающий с origin сервиса (ADF: «токен + проверка `Origin`»; S6-17).
- **Анонимные `POST`** (`compare`, `snapshots`, `opt-out-requests`) токена не требуют: проверяются `Origin` = origin приложения, `Content-Type: application/json` и отказ при `Sec-Fetch-Site: cross-site`. Клиент 1a CSRF-токен не запрашивает (`GET /v1/me` в 1a не вызывается).
- `Content-Type: application/json` обязателен на `POST` — это не «простой» запрос, кросс-сайтовая форма его не отправит `[S]`.
- SSE и остальные `GET` не требуют токена (нет побочных эффектов).
- `SameSite=Lax` не пропускает cookie на кросс-сайтовые `POST`. Остаточный риск — переход по ссылке (top-level `GET`) — не страшен, потому что `GET` безопасны.

### 5.4. Единый origin и CORS

- Cloudflare маршрутизирует на origin (через Tunnel → kamal-proxy) **ровно четыре пути: `/v1/*`, `/auth/*`, `/readyz`, `/health/data`**; остальное идёт на Pages (S5-52, FR-15(б), [10](10-infrastructure-devops.md)). `/healthz`, `/metrics` и admin наружу не маршрутизируются. `/readyz` и `/health/data` отдают минимальный JSON без внутренних деталей и ограничены слоем лимитов L0.
- **Идентичность клиента (S6-24).** Tunnel-hostname находится в той же зоне, что `app.<domain>`: в same-zone подзапросах `CF-Connecting-IP` равен IP клиента `[V]`; Worker не меняет `x-real-ip` и `CF-Connecting-IP`. Tunnel-hostname закрыт секретным заголовком Worker (правило WAF + middleware `api`, ротация раз в квартал); `X-Forwarded-For` клиента игнорируется; cross-zone запрещён (там виден адрес Worker `[V]`). Ключ IP для слоёв L0 и L2 — `CF-Connecting-IP`; проверки — SP-04 и SP-11.
- Раз origin один, `Access-Control-Allow-*` **не отдаются**; предзапросы CORS не обслуживаются. В dev — прокси Vite на тот же origin.
- CORS для публичного API Phase 3 (сторонние origin) — отдельный ADR вместе с выпуском ключей.
- Анонимные `POST` с `Sec-Fetch-Site: cross-site` отклоняются (раздел 5.3).
- SSE-соединение живёт в рамках единого origin; обрыв Cloudflare Tunnel при простое ~100 с — известный риск (11.2 №11, SP-04), смягчается heartbeat 15–20 с. При недоступном origin карта и тайлы работают (манифест `current.json` и тайлы в R2, S5-32), закешированные публичные ответы отдаются до 4 ч; поиск, новые маршруты, измерения и вход недоступны — SPA показывает баннер «сервис данных недоступен».

### 5.5. API keys и bearer

Механизм заложен (BC10, `api_key`: SHA-256, scopes, префикс), публичный API — Phase 3. В OpenAPI с MVP описываются обе схемы безопасности (раздел 13): `cookieAuth` и `bearerAuth`. Ключ **не JWT**: ADF не вводит JWT; `bearerFormat: "API key"` (непрозрачный токен). Требование заказчика «`bearerAuth` / JWT» выполняется описанием схемы в компонентах; фактическая реализация — серверные сессии и ключи.

### 5.6. Матрица доступа

| Эндпоинт | Аноним | Вошедший | Особенности |
|---|---|---|---|
| Search, Resolve, ASN, Prefix/IP, Catalog, Map layers, Sources | Да | Да | B/C — потолок уникальных объектов в сутки для анонима; считается на origin |
| `GET /v1/routes`, `compare` по `r1.`-id и спецификациям, snapshots | Да | Да | Вес стоимости выше. `GET /v1/routes` одинаков для всех |
| `compare` с `m.`-идентификаторами | Нет (`401 AUTH_REQUIRED`) | Да | `private, no-store` |
| `POST /v1/measurements` и всё `measurements/*` | Нет (`401`; для чужого — `404`) | Да | Только владелец |
| `GET /v1/me`, `/v1/me/quota`, `/v1/me/measurements`, `DELETE /v1/me` | `me` — да (пустой профиль); остальное — `401` | Да | `no-store` |
| `POST /v1/snapshots/{snap_id}/hide` | Нет | Да (только автор) | Скрытый snapshot → `404` |
| `POST /v1/opt-out-requests` | Да (Turnstile) | Да | Владельцы целей — не обязательно пользователи |

---

## 6. Кеширование

Слои кеша (D-05): слой кеша L0 — CDN и HTTP; слой L1 — in-process 1–60 с; слой L2 — PG (`external_response_cache`, single-flight). Здесь описан слой L0 и заголовки.

### 6.1. Классы ответов

CDN-срок (TTL на edge) задаётся **только** в `Cloudflare-CDN-Cache-Control`. Браузеру отдаётся `Cache-Control: public, max-age=0` и сильный ETag. **`s-maxage` не используется нигде**: на Cloudflare он отключает `stale-while-revalidate` и `stale-if-error` `[V]`. Всё в таблице — S5-30; числа `[E]`, кроме `stale-if-error=14400` (= 4 ч, SLA снятия тайлов).

| Класс | Заголовки | Валидация | Эндпоинты |
|---|---|---|---|
| Публичные GET | `Cloudflare-CDN-Cache-Control: max-age=<60–300>, stale-while-revalidate=60, stale-if-error=14400` + `Cache-Control: public, max-age=0` | `ETag` | search (60), resolve (60), ASN/prefix/IP (300; 60 для prefix/IP `[E]`), sources (300), routes (60), compare GET без `m.`-id (60), `map/layers` (60) |
| Манифест карты (для SPA) | `Cache-Control: public, max-age=60, stale-while-revalidate=60, stale-if-error=14400` (файл `current.json` в R2, не `/v1/*`) | `ETag` | `current.json` (S5-32); `GET /v1/map/layers` отдаёт ту же запись в конверте API и кешируется как публичные GET |
| Snapshot (без measured некурируемых целей) | `Cache-Control: public, max-age=300` + `Cloudflare-CDN-Cache-Control: max-age=3600, stale-if-error=14400` | `ETag` (`snap_id`, `policy_epoch`) | `GET /v1/snapshots/{snap_id}` (раздел 11.12; S5-51) |
| Snapshot с measured некурируемых целей | `Cache-Control: private, no-store`, без CDN-заголовков | — | то же (T-07-01: видят только вошедшие) |
| Персональные и измерительные | `private, no-store` | — | `me`, `quota`, `me/measurements`, `measurements/*`, SSE, `auth/*`, `compare` с `m.`-id |
| Ошибки | `no-store` | — | все Problem, включая `DATA_REBUILDING` |
| Данные B/C с лимитом на уникальные объекты | `Cache-Control: private, max-age=60` (CDN не кеширует) | `ETag` | карточки `ixps`, `facilities`, `cables` (S5-49; раздел 16 №3) |

Правила:
1. **ETag**: `"<хеш(отпечаток данных, policy_epoch, отпечаток кода, нормализованный запрос)>"` (S5-33, S5-50). API отдаёт сильный тег, но nginx и CDN при сжатии делают его слабым (`W/"…"`), поэтому `If-None-Match` сравнивается слабо (RFC 9110 §13.1.2). Без отпечатка кода после выкладки с новой схемой ответа клиент получил бы `304` на старое тело. Без `policy_epoch` после отзыва источника `304` оставил бы клиента с отозванным значением (раздел 16 №4). `If-None-Match` → `304` без тела. Сохранение ETag при сжатии Cloudflare проверяет SP-04 (11.2 №34).
2. **`Vary`:** `Accept-Encoding`. Ответы не зависят от cookie и от языка (локализация на клиенте), поэтому `Vary: Cookie` не нужен. **Исключения** (на edge не кешируются, `private, no-store` или `private`): классы «Персональные», «B/C с лимитом», **snapshot с measured некурируемых целей и `compare` с `m.`-идентификаторами**. Иначе CDN отдал бы анониму измерение, закешированное по запросу вошедшего. Для этого `GET /v1/routes` намеренно одинаков для всех пользователей (S5-48).
3. Cloudflare не кеширует JSON по умолчанию: нужны **Cache Rules «eligible for cache»** для публичных `/v1/*` GET (с обходом кеша при `Authorization` и сессионной cookie на персональных путях `[U]`, SP-04). **Always Online выключен** `[V]`: он отключает SWR и `stale-if-error` для зоны. Browser Cache TTL — «respect origin» ([10](10-infrastructure-devops.md)).
4. **Запрещён purge «всё».** Purge по URL — только для снятия лицензионного контента и для `current.json` при отзыве (D-05, S5-32).
5. Стоимость устаревания: после смены `release_id` публичные GET устаревают не дольше `max-age` CDN (≤ 300 с) + `stale-while-revalidate` (60 с).
6. `GET /v1/routes` кешируется по полному нормализованному query (параметры отсортированы, пустые отброшены, `a` и `b` канонизированы), что даёт один ключ для эквивалентных ссылок. При включённом кеше `routes` слой L1 удерживает горячие вычисления 1–60 с.
7. 5xx и `DATA_REBUILDING` не кешируются.
8. **Недоступный origin.** `stale-if-error` ≤ 4 ч не дольше SLA снятия тайлов, поэтому при простое origin отзыв не требует purge API-ответов. Закешированные публичные ответы отдаются до 4 ч; поиск, новые маршруты, измерения и вход недоступны. Поведение при Tunnel down проверяет SP-04 (11.2 №34).
9. Контрактный тест: ни один ответ не содержит `s-maxage`.

### 6.2. Что именно кеширует CDN, а что — нет

- Почти весь публичный `/v1/*` GET кешируется на edge. Origin держит нагрузку, у которой нет попадания: `routes` с новыми парами, `resolve`, измерения, карточки B/C (`private`, S5-49), `me/*`. Манифест карты `current.json` отдаётся с edge и не нагружает origin; задержка ≤ 50 мс относится к `current.json` с edge, ≤ 100 мс — к `GET /v1/map/layers` на origin ([16](16-performance-and-capacity.md) §3.1).
- Проектная точка NFR (200 API RPS всплеск, 15 RPS обычный пик) учитывает попадания CDN `[E]`. Доля попаданий для JSON API в NFR не задана; SP-04 её измерит ([16](16-performance-and-capacity.md)).

---

## 7. Лимиты, квоты, идемпотентность

### 7.1. Слои лимитов L0–L4 (D-17, ADF §8.3)

| Слой лимитов | Где | Что считает | Отказ |
|---|---|---|---|
| L0 | Cloudflare WAF и правила | Правила WAF Free: одно правило rate limiting по IP, управляемые правила; Turnstile на чувствительных путях. Гранулярный bot score — только Enterprise Bot Management `[V]` (https://developers.cloudflare.com/bots/concepts/bot-score/), не планируется. Bot Fight Mode (Free) — только после проверки в SP-04: не отключается для путей и может challenge'ить API и внешний пробник `[V]` | Cloudflare `429`/`403`/challenge (не Problem) |
| L1 | In-process префильтр | Всплески на уровне процесса; лимит одновременных запросов по классам приоритета P0–P3 ([16](16-performance-and-capacity.md) §7) | `429` `RATE_LIMITED`; при насыщении — `503` `SERVICE_UNAVAILABLE` + `Retry-After` (сначала P3, затем P2) |
| L2 | GCRA в PG UNLOGGED (`rate_limit_gcra`) | Стоимость запросов на субъект (пользователь или HMAC-псевдоним IP) | `429` `RATE_LIMITED` + `Retry-After` |
| L3 | Квоты и ledger в PG | Квоты Free, MC, антисибил | `429` `QUOTA_EXHAUSTED` |
| L4 | Бюджеты к провайдерам в PG | Сглаживающий GCRA Globalping: 350 тестов/ч, пачка ≤ 30 `[E]` (в часе ≤ 380 < 500 `[V]`); admission control | `503` `PROVIDER_BUDGET_EXHAUSTED` + `Retry-After` |

*Реализация шага 2 (решение владельца 2026-12-17, 17 §4):* L0 — правило Cloudflare ([runbook](../runbooks/cloudflare.md)); L1 — потолок одновременных расчётов класса route на процесс (`NETSCOPE_L1_ROUTE_SLOTS` = 7), отказ `503 SERVICE_UNAVAILABLE` + `Retry-After: 1`, `429` слоя L1 нет; L2 не реализован.

Класс лимитов «данные уровня B/C для анонимов» (раздел 8.5) считается на origin поверх L2 (GCRA в PG); счёт на edge-Worker для MVP отклонён: это новый компонент (S5-49).

Бюджет проверки слоя L2: p95 ≤ 5 мс; превышение — триггер Valkey (SP-04, D-05). Ключ GCRA — HMAC-псевдоним IP (из `CF-Connecting-IP`, раздел 5.4), а не IP в открытом виде (**уточнение Stage 5**, согласуется с D-16 и D-31; согласование — [11](11-security.md)).

### 7.2. Вес стоимости запросов (D-18, SECURITY-12)

GCRA считает не запросы, а единицы стоимости. Значения — **`[E]`, калибруются в SP-04**.

| Эндпоинт | Вес (единиц) |
|---|---|
| `search`, карточки ASN/prefix/IP/catalog, `sources`, `map/layers` | 1 |
| `endpoints/resolve` | 2; +3, если нужен DNS-резолв hostname (FR-7) |
| списки `neighbors`, `prefixes` | 2 |
| `GET /v1/routes` | 5 |
| `GET/POST /v1/routes/compare` | 3 + 2 × число маршрутов (класс приоритета и учёт как n маршрутов задаёт [16](16-performance-and-capacity.md) §7) |
| `GET /v1/me/measurements`, `GET /v1/me` | 1 |
| `POST /v1/snapshots` | 10 |
| `POST /v1/measurements` | 20 (плюс квота, раздел 7.3) |
| `POST /v1/opt-out-requests` | 20 |

Параметры GCRA для старта `[E]`: анонимный субъект — скорость 10 единиц/с, допуск всплеска 100 единиц; вошедший — вдвое выше. Расчёт: проектная точка — 200 API RPS на 1 000 сессий, то есть ≈ 0,2 RPS на сессию; при среднем весе ≈ 2 это ≈ 0,4 единицы/с, то есть в ≈ 25 раз ниже порога анонима. Запас нужен для общих NAT и мобильных сетей. Калибровка — SP-04, shadow-режим.

Потолки размера: `compare` ≤ 8 маршрутов; тело `POST compare` ≤ 16 КБ, `POST snapshots` ≤ 32 КБ (`ui_state` ≤ 8 КБ), `q` ≤ 128 символов, URL ≤ 2 КБ `[E]`. Длина URL `compare?ids=` при 8 идентификаторах `r1.…` проверяется контрактным тестом: `route_id` содержит base64url канонического spec (≈ 100–150 символов), поэтому 8 id могут не уместиться в 2 КБ; в этом случае `414 URI_TOO_LONG` и клиент использует `POST compare` (S5-47) `[E]`.

**Суточные потолки snapshot'ов** (T-07-05, SEC-13): аноним ≤ 20 в сутки на HMAC-псевдоним IP, вошедший ≤ 100 в сутки `[E]` (калибровка в shadow); превышение — `429 RATE_LIMITED` + `Retry-After`. Без суточного потолка один IP при GCRA 10 ед./с и весе 10 создаёт ≈ 86 тыс. снимков в сутки (≈ 2,6 ГБ). Алерт на рост `route_snapshot` выше ≈ 1 ГБ в сутки `[E]`.

### 7.3. Квоты Free и антисибил (1b)

Значения из ADF §8.3, все `[E]`, калибруются в shadow:

| Параметр | Значение |
|---|---|
| Активных измерений одновременно | 2 |
| Измерений в сутки | ≤ 10 |
| Уникальных целей в сутки | ≤ 5 |
| Probes на измерение | ≤ 3 |
| Карантин нового аккаунта | 24–72 ч, ≤ 3 измерения в сутки |

Антисибил: Turnstile на регистрации и запуске (ограничения тарифа `[U]`, 11.2 №10); минимальный возраст и активность GitHub-аккаунта; блок одноразовых доменов. Расширение лимитов — только через ADR.

Лимиты на **цель** (enforce с первого дня, общие для всех пользователей): ≤ 6/ч на IP, ≤ 30/ч на /24; на ASN цели — ≤ 30% часовой ёмкости измерений платформы (≈ 35/ч при 350 тестах/ч и 3 probes `[E]`; масштабируется с custom limits; S6-16). /24 — только единица подсчёта, не ключ кеша. Лимит ASN на 3 порядка строже прежнего: «/16 одного ASN» (65 534 адреса) при ≈ 35/ч занимает ≥ 65 534 / 35 ≈ 1 870 ч ≈ 78 сут. Лимиты на цель считают **только обращения к провайдеру** (S6-21); превышение — `429 TARGET_RATE_LIMITED` + `Retry-After` до конца окна, без раскрытия порога. Sweep-эвристики отвечают `403 POLICY_DENIED` без `Retry-After`.

Попадание в кеш результата не вызывает провайдера и не тратит MC, но **считается в лимите «≤ 5 уникальных целей в сутки»** (S5-57).

Ёмкость платформы: ≤ 70% часового лимита Globalping ≈ 350 тестов/ч; доля пользователя ≤ ~5% часового лимита. `GET /v1/me/quota` показывает остаток по каждой строке; поле `window` и `reset_at` задают окно.

### 7.4. `Idempotency-Key`

Семантика — draft-ietf-httpapi-idempotency-key-header (статус «I-D Exists», не RFC) `[V]` https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/ (Stage 2 backend §3.9 — версия -09 от 2026-11-21).

| Случай | Ответ |
|---|---|
| Нет заголовка у `POST /v1/measurements` или `POST /v1/opt-out-requests` | `400` `IDEMPOTENCY_KEY_REQUIRED` |
| Первый запрос | Выполняется; результат сохраняется |
| Повтор с тем же ключом и тем же телом (`request_hash`) | Тот же статус и тело, заголовок `Idempotent-Replayed: true` `[E]` |
| Повтор во время обработки | `409` `IDEMPOTENCY_IN_PROGRESS` |
| Тот же ключ с другим телом | `422` `IDEMPOTENCY_KEY_REUSED` |

- Хранилище: `idempotency_key (key, user_id, request_hash, response, expires_at)` в PG (ADF §4.1 п. 7); TTL 24 ч `[E]` (Stage 2).
- Формат ключа: UUID v4, ≤ 255 символов. У анонимных `POST` `user_id` пуст; повтор отдаёт сохранённый ответ только при совпадении `request_hash`, а UUID v4 даёт ≥ 122 бит, поэтому чужой ответ не угадывается.
- Для измерений ключ идемпотентно связан с `measurement_id` и резервом в ledger (двухфазный `reserve → settle/refund`, ADF §5.5): повтор не создаёт второй резерв.
- **Где требуется ключ** (S5-54, S6-17): `Idempotency-Key` обязателен только на `POST`, которые создают ресурс или тратят квоту — `POST /v1/measurements`, `POST /v1/opt-out-requests`; в OpenAPI заголовок `required` только для них. На `POST /v1/snapshots` ключ необязателен (повтор безвреден, лимит на IP/аккаунт и дедупликация сохраняются; при наличии ключа семантика та же). На `POST /v1/routes/compare`, `POST /v1/measurements/{id}/hide`, `POST /v1/snapshots/{snap_id}/hide` и `/auth/*` ключ не требуется.

---

## 8. Лицензионная сериализация и атрибуция

Главный архитектурный драйвер проекта — лицензии (D-14, D-29). API — последний рубеж: сериализатор применяет эффективную политику к каждому значению.

### 8.1. Правило

- Эффективная политика = профиль ∩ действующие grants ∩ режим (`community`/`commercial`) ∩ статус оператора (ADF §3.5).
- Каждое публичное значение, **производное** от нескольких источников, несёт `source_set` — множество `data_source_id` всех предков. Класс вывода значения (`per_object` — карточки и маршруты; `aggregate`; `bulk` — PMTiles, списки, экспорт) должен входить в пересечение разрешённых классов **всех** предков.
- Предок с `display_scope ∈ {none, internal}` запрещает публикацию значения.
- Поэтому API: значение заменяется на `null` + `reason_code = SOURCE_NOT_DISPLAYABLE`, пишется `audit_event` (fail-closed). Применяется к: `hop_geo`, `measurement_hop.ip_asn_source`, `org_group`, меткам IXP на hop'ах, `geo_source` узлов, полям карточек.
- В MVP до `license_grant` PeeringDB (C-07′) в публичных значениях не участвует: IXP, facility и IP→AS для IXP-hop'ов — из IX-F allowlist. `ip_asn_source` ∈ {`ixf`, `rib`, `iptoasn`}; `pdb` — только после grant.
- Тест реестра на уровне значений и тест невмешательства (ADF §2.6) — критерий выхода; `/v1/*` входит в эталонный набор запросов.

*Реализация (шаг 1, 2026-12-17, ревью шага):* политика читается на каждом запросе по статусу набора (`sources.data_source.status` ∈ {`suspended`, `withdrawn`}; `app/api/policy.py`, зависимость `Withheld`). Объект, который держится на отозванном наборе, — `404 NOT_FOUND` (карточки AS, префикса и IP — на RIB-виде, то есть RIS и RouteViews вместе; сравнение — на путях и местах конечных точек). Вариант пути, среди коллекторов которого есть отозванный проект, в RouteSet не выдаётся; не осталось ни одного — элемент `unavailable` с `reason_code: SOURCE_NOT_DISPLAYABLE`. Поля — `name_reason_code` (имя и страна AS, iptoasn), `place_reason_code` и `geo_reason_code` (DB-IP), `ixp_reason_code` (IX-F); результаты поиска отозванного набора не выдаются. Отозванные наборы входят в ETag (`policy_token`), атрибуции у них в `meta` нет. *Шаг 2 (2026-12-17):* срабатывания политики (скрытое поле, `404` по лицензии, убранный вариант пути) пишутся в `edge.audit_event` — действие `license.source_not_displayable`, `payload` = `{effect, source_set}`, `resource_type` = шаблон пути; с дедупликацией (одна запись на действие, наборы и шаблон пути в час на процесс) и без объекта и IP (17 §4). *`source_set` (2026-12-18):* публикуется в ответе (17 §4, D-29) у объектов, значения которых собраны из нескольких наборов: `substitution`, `path` и его узлы, карточка AS, сосед, префикс AS, origin, карточка префикса и IP, `metrics[]` и итог сравнения, результат поиска. Формат — идентификаторы `/v1/sources` по алфавиту; `meta.sources` и атрибуция содержат все названные наборы. Значение с одним источником несёт `source_id` или `geo_source`. S3 выбирает путь по стране, поэтому DB-IP (и iptoasn, если страна A взята из реестра AS) — предки пути: они есть в `source_set`, `provenance` и атрибуции, а отозванный набор в выборе не участвует (ADF §3.5; тогда остаётся S4). Разрешение ввода в AS и префикс (`effective`) своего `source_set` не имеет. Тест — `tests/test_api_source_set.py`.

*Уточнение (шаг 2, 2026-12-19, ревью):* если показать нельзя ни одного варианта пути, вместе с ними не отдаётся и остальное из RIB-вида: `effective.asn` и `effective.prefix`, найденные по LPM, и `substitution` — `null` (введённое пользователем остаётся), `candidates` в `422 ENDPOINT_AMBIGUOUS` нет. `GET /v1/map/layers` помечает слой отозванного источника недоступным сразу, не дожидаясь публикации тайлов. Скрытый результат поиска пишется в аудит (`result_hidden`).

### 8.2. Как это выглядит в ответе

Поле:

```json
{
  "ixp": {"id": "ixp_1234", "name": null, "reason_code": "SOURCE_NOT_DISPLAYABLE"}
}
```

Правила:
- **Скалярное значение или вложенный объект** — `null` и рядом `reason_code` (в объекте-обёртке `{"value": null, "reason_code": …}` либо в соседнем поле `<name>_reason_code` — один выбор на схему OpenAPI; выбирается при реализации, но единый для всех схем `[E]`).
- **Весь объект недоступен** (карточка IXP или кабеля, у которых все данные от `none`/`internal`): `404`, `code: NOT_FOUND`. Не `403` и не `SOURCE_NOT_DISPLAYABLE`, чтобы не подтверждать существование (**уточнение Stage 5**). Слой на карте управляется манифестом (`available: false`).
- **`confidence.basis[]`** не нарушает политику: причина понижения пишется кодом без значения запрещённого источника.
- `404` с причиной лицензии обязательно пишется в audit.

### 8.3. `meta.sources[]` и страница «Источники и атрибуция»

- `meta.sources[]` и `meta.attribution[]` генерируются по `source_set` ответа (по видимым слоям — для манифеста).
- Страница и `GET /v1/sources` перечисляют все источники, включая непубличные, но у непубличных — только статус `not_displayed` (R2-6): без имён значений, версий и полей. Тест невмешательства сравнивает эти ответы по отдельному правилу: допустимое различие — только строки источников `none`/`internal` с этим статусом.
- Атрибуция в ответе — текст и URL, а не HTML. Требования по источникам: RIS — логотип, ссылка, boilerplate; OSM — © и `/copyright`; DB-IP — ссылка на страницах с результатами; CAIDA — цитирование и отчёт ([03](03-data-sources.md)).
- В экспорте (Phase 1.5) PNG несёт атрибуцию в изображении (INFRA-8).

### 8.4. `policy_epoch` и отзыв

- `policy_epoch` — целое, растёт при каждом пересчёте эффективной политики (grant, отзыв, смена режима, license watch). **Утверждено ревизией 4** (S5-50; пометка «уточнение Stage 5, не часть ADF» снята). Хранится в BC1 (`license_policy_state`, logged), входит в `meta.policy_epoch`, в ETag = хеш(`release_id`, `policy_epoch`, нормализованный запрос) и в ключ слоя L1; в `route_id` не входит. Смена рассылается через `NOTIFY`, процессы `api` сбрасывают L1.
- После отзыва: сериализаторы начинают скрывать значения сразу после `NOTIFY`; ETag всех кешированных ответов меняется; CDN-копии живут ≤ `max-age` + `stale-while-revalidate` (≤ 360 с `[E]`); для лицензионно чувствительных URL (по `artifact_lineage`, в том числе snapshot'ов) делается purge по URL. При недоступном origin `stale-if-error` ≤ 4 ч не дольше SLA снятия тайлов, поэтому purge API-ответов не требуется. Тайлы — ≤ 4 ч; источник целиком — ≤ 1 рабочий день (D-29). Сценарий — раздел 12.3.
- **Тест отзыва (IR15-3).** В CI после имитации отзыва: растёт `policy_epoch`, меняется ETag, запрос с `If-None-Match` получает `200` без отозванного значения, меняется ключ слоя L1. Отдельный контрактный тест: ни один ответ не содержит `s-maxage`. На staging через edge проводятся учения — перед выходом 1a и раз в квартал: отозванное значение не должно отдаваться через CDN дольше SLA ([10](10-infrastructure-devops.md)).

### 8.5. Анти-bulk

- Анонимам — потолок уникальных объектов B/C в сутки (значение — `[E]`, калибруется в shadow; не задано в ADF); счёт и детектор — на origin (слой L2, GCRA в PG), карточки B/C CDN не кеширует (S5-49); детектор перебора `id` и обхода bbox (shadow, затем enforce); запрет автоматизированного извлечения в ToS.
- Поля PeeringDB отдаются без контактов (после grant). Уровень C и PeeringDB — никогда целиком.
- `GET /v1/map/objects` — Phase 2 (`z ≥ 5`, ≤ 500 mobile / ≤ 2 000 desktop, без слоёв B/C).
- Списки по B/C для анонима — только через поиск с ограничением числа результатов (≤ 10 на тип `[E]`).

---

## 9. Модель данных ответов

### 9.1. Конечные точки (D-27, §5.3)

```json
{
  "requested": "AS64500",
  "effective": {"type": "asn", "asn": 64500, "prefix": null, "ip": null},
  "resolution_method": "asn",
  "substitution": null
}
```

- Контракт — `{requested, effective, resolution_method, substitution}` для `source_endpoint` и `destination_endpoint`.
- `substitution` заполняется только у A при подстановке S0–S4; иначе `null`:

```json
{
  "level": "S2",
  "method": "NEIGHBOR_VIEW",
  "vantage": {"type": "asn", "asn": 64511},
  "banner": "path_from_vantage_not_from_a"
}
```

  Заголовок на клиенте — «Путь из <vantage>, не из A»; текст — на клиенте по `banner` (локализация клиентская).
- Значения `resolution_method` — нормативный перечень [08](08-network-routing-engine.md) §3.5 (S5-58): `literal`, `lpm`, `asn`, `asn_origin_prefix`, `dns`, `target_policy_pick`, `place_explicit_choice`. Это отдельный смысл слова `method` (не S-метод и не метод геолокации).
- Если `pfx(B)` есть в RIB, но ни один уровень S0–S4 не дал пути, элемент `RouteSet` — `unavailable` + `NO_VANTAGE_FOR_SUBSTITUTION` (S5-06).
- **Город или объект карты как B** автоматически не разрешается: `ENDPOINT_NEEDS_NETWORK_CHOICE`.
- **A = город без сети** в измерении — уровень L4, потолок Low, подпись «региональная выборка», только по явному выбору (FR-5; раздел 11.10).

### 9.2. `PathObservation`

Общие поля (D-10, §5.1), для всех `kind`:

| Поле | Тип | Описание |
|---|---|---|
| `kind` | enum | `logical_observed`, `measured`, `logical_inferred` (Phase 2), `physical_inferred` (резерв) — discriminator |
| `granularity` | enum | `IP`, `router`, `AS`, `IXP`, `city`, `facility` — в wire `snake_case`-совместимо: `ip`, `router`, `as`, `ixp`, `city`, `facility` |
| `source_endpoint`, `destination_endpoint` | объект | раздел 9.1 |
| `vantage_point` | объект | Провайдер; для BGP — `peer_id`, коллектор; для Globalping — `measurement_id`, индекс результата, `location`, `asn`, `network`, `tags`, `position_basis`, `level`, `method`, `measurement_type`. **Без `probe_id`**. `method` — селектор подбора из [08](08-network-routing-engine.md) §3.5 (`asn_city`, `asn`, `sibling_or_single_upstream`, `place_shared_upstream`, `place_only`, `country_eyeball`) либо S-метод (`BGP_SELF`, `OBSERVED_SUFFIX`, `NEIGHBOR_VIEW`, `NEAREST_PEER`, `COMMON_TAIL`). Тип измерения (`mtr`) — отдельное поле `measurement_type` (S5-11) |
| `observed_at`, `valid_as_of` | RFC 3339 | У каждого peer своё время дампа |
| `direction`, `dst_prefix_matched` | | Направление; какой префикс B виден у peer |
| `provenance[]` | массив | `source_id`, `dataset_version` (версия одного источника), `license_code` — код профиля лицензии (`license_profile.license_code`, [06](06-database-design.md) §5.1), атрибуция. Внутренний `license_profile_id` наружу не отдаётся |
| `confidence` | объект | MVP — порядковая шкала без числового `score` (S6-41): `{level, observation_level, weakest, coverage, basis[]}`. `observation_level` — уровень наблюдения до потолка репрезентативности; `level` — итог (min с потолком); `weakest` — позиция элемента и его уровень (`{position, level}`; элемент ≤ Low) или `null`; `basis[]` — `{code, effect, position?}`. Числовой индекс (веса, T½, B для S3/S4) — Phase 2 после калибровки ECE < 0,05 (условие №41), аддитивно |
| `representativeness` | объект | `{level, substituted_from, cap}` — насколько это путь из A (без `score` в MVP) |
| `final_level`, `evidence_class` | | `final_level` = min(уровень наблюдения, потолок репрезентативности) = `confidence.level` |
| `metrics` | объект | Только у `measured`: `reached` (последний hop — цель), `dst_loss_pct` (из MTR). Доступность — 1b, только `measured` (S6-18); физическая длина — Phase 1.5 с калиброванным профилем; стабильность и `originated_at` — Phase 2; новые поля — аддитивно |
| `geo_projection` | объект | Только у `measured` |
| `flags` | объект | `flow_stable`, `prepending_removed`, `as_set_present` |

Правила:
- `final_level` и `confidence.level` отдаёт API; клиент их не пересчитывает.
- Метки уровней в wire — в нижнем регистре: `high`, `medium`, `low`, `speculative`.
- `evidence_class` — «измерено из X», «наблюдалось у peer Y», «гипотеза»; wire-значения enum `measured_from`, `observed_at_peer`, `hypothesis` — нормативные ([08](08-network-routing-engine.md) §3.5, S5-58), текст — на клиенте.
- Перечни `resolution_method`, `evidence_class`, `basis[].code` и `effect`, `projection.method`, состав `position_stats`, грамматика `vantage` и правило `rank` — нормативные в [08](08-network-routing-engine.md) §3.5; здесь они не дублируются.
- Таблица соответствия внутренних имён и wire-имён enum публикуется в OpenAPI (BACKEND-6).
- `vantage_point.tags` — **уточнение Stage 5:** наружу только системные теги облачного региона и провайдера (`aws-eu-central-1` и т. п.); пользовательские теги Globalping содержат имя GitHub-пользователя или организации `[V]` и не публикуются (минимизация, D-31).

### 9.3. `logical_observed` (1a)

Пример. Значения иллюстративные: ASN из диапазона документации RFC 5398 (64496–64511), адреса — RFC 5737 `[V]` https://www.rfc-editor.org/rfc/rfc5398.

```json
{
  "kind": "logical_observed",
  "route_id": "r1.eyJhIjoiQVM2NDUwMCIsImIiOiIxOTguNTEuMTAwLjciLCJrIjoibG8iLCJhdCI6ImxhdGVzdCIsInYiOiJhdXRvIiwiZSI6InA0MTIifQ.412",
  "granularity": "as",
  "source_endpoint": {
    "requested": "AS64500",
    "effective": {"type": "asn", "asn": 64500, "prefix": null, "ip": null},
    "resolution_method": "asn",
    "substitution": {"level": "S1", "method": "OBSERVED_SUFFIX", "vantage": {"type": "asn", "asn": 64500}, "banner": null}
  },
  "destination_endpoint": {
    "requested": "198.51.100.7",
    "effective": {"type": "ip", "asn": 64505, "prefix": "198.51.100.0/24", "ip": "198.51.100.7"},
    "resolution_method": "lpm",
    "substitution": null
  },
  "vantage_point": {"provider": "bgp", "collector": "rrc00", "peer_id": 412, "level": "S1", "method": "OBSERVED_SUFFIX"},
  "observed_at": "2026-12-15T08:00:00Z",
  "valid_as_of": "2026-12-15T08:00:00Z",
  "direction": "a_to_b",
  "dst_prefix_matched": "198.51.100.0/24",
  "path": {
    "nodes": [
      {"index": 0, "asn": 64500, "name": "Example Access", "pos": null, "geo_precision": "none", "role": "source"},
      {"index": 1, "asn": 64501, "name": "Example Transit", "pos": null, "geo_precision": "none", "role": "transit"},
      {"index": 2, "asn": 64505, "name": "Example Content", "role": "origin",
       "pos": {"lon": 4.90, "lat": 52.37}, "geo_precision": "city", "geo_source": "dbip_lite",
       "anchor_kind": "endpoint_geoip", "note": "geo_ip_not_verified"}
    ],
    "segments": [
      {"from": 0, "to": 1, "geometry_kind": "schematic"},
      {"from": 1, "to": 2, "geometry_kind": "schematic"}
    ]
  },
  "provenance": [
    {"source_id": "ris", "dataset_version": "dv_2026121508", "license_code": "RIPE-NCC-TOS"},
    {"source_id": "iptoasn", "dataset_version": "dv_2026121509", "license_code": "PDDL-1.0"}
  ],
  "confidence": {
    "level": "high", "observation_level": "high",
    "weakest": null,
    "coverage": 0.92,
    "basis": [
      {"code": "CAVEAT_REGIONAL_POLICY", "effect": "info"},
      {"code": "CAVEAT_ADD_PATH_AT_COLLECTOR", "effect": "info"}
    ]
  },
  "representativeness": {"level": "S1", "substituted_from": {"type": "asn", "asn": 64500}, "cap": "high"},
  "final_level": "high",
  "evidence_class": "observed_at_peer",
  "flags": {"flow_stable": null, "prepending_removed": true, "as_set_present": false}
}
```

- Логический путь **не имеет географии пути**: промежуточные узлы `pos: null`, сегменты `geometry_kind: "schematic"` («схема, не география»). Запрещённые якоря — штаб-квартира, страна регистрации, центроид присутствия AS (D-30).
- **Конечные точки (S5-66).** `path.nodes[0]` и `path.nodes[last]` несут `pos` конечной точки: IP — город DB-IP Lite (`geo_source = dbip_lite`, `geo_precision = city`, `anchor_kind = endpoint_geoip`, подпись «по geo-IP, не проверено»); prefix — только если весь префикс покрыт одной записью DB-IP с одним городом; **ASN и geo-IP уровня страны — `pos: null`** (FR-6, запрещённые якоря D-30). В примере A — ASN, поэтому `nodes[0].pos = null`, а `nodes[2]` (B — IP) несёт город по geo-IP. Для S3/S4 начальный узел — vantage (город или страна коллектора либо geo peer_ip, FR-6).
- **Дуга.** Логическая дуга рисуется, только если `pos` есть у обоих концов; иначе клиент показывает маркеры доступных концов и панель AS-цепочки, а `RTT_lb` получает `ENDPOINT_NOT_POSITIONED`. Для S3/S4 клиент рисует схематичный узел vantage с пунктиром.
- `confidence.basis[]`: объекты `{code, effect, position?}`; коды (`CAVEAT_*` и др.) и перечень `effect` — нормативные, [08](08-network-routing-engine.md) §3.5. ADF называет оговорки: региональные политики, hot-potato у A, add-path у коллектора. Правила шкалы — 08 §10 (таблица правил MVP).
- Метрика RTT в этом `kind` не применима: `null` + `KIND_NOT_APPLICABLE`; `RTT_lb` без позиции конечной точки — `null` + `ENDPOINT_NOT_POSITIONED` (раздел 9.6).

### 9.4. `measured` и `geo_projection` (1b)

Измеренный маршрут возвращается в ресурсе измерения (раздел 11.11). Фрагмент:

```json
{
  "kind": "measured",
  "route_id": "m.msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM.0",
  "granularity": "ip",
  "vantage_point": {
    "provider": "globalping", "measurement_id": "msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM", "result_index": 0,
    "location": {"country": "DE", "city": "Frankfurt am Main"},
    "asn": 64496, "network": "Example Cloud",
    "tags": ["aws", "aws-eu-central-1"],
    "position_basis": "cloud_region", "level": "L2", "method": "asn", "measurement_type": "mtr"
  },
  "hops": [
    {
      "index": 1, "result_index": 0, "ip": "192.0.2.1",
      "rdns_ptr": null, "rdns_source": "globalping",
      "geo_country_text": {"value": "DE", "source": "dbip_lite"},
      "ip_asn": 64496, "ip_asn_source": "rib",
      "rtt_ms": {"min": 0.4, "avg": 0.5, "max": 0.9}, "loss_pct": 0,
      "hop_class": "access",
      "geo": {"node": "g1", "radius_km": 140.0, "method": "rtt_proximity", "radius_basis": "rtt_bound", "reason_code": null}
    },
    {
      "index": 4, "result_index": 0, "ip": "192.0.2.77",
      "rdns_ptr": "ae1.example-ix.net", "rdns_source": "globalping",
      "geo_country_text": {"value": "DE", "source": "dbip_lite"},
      "ip_asn": 64510, "ip_asn_source": "ixf",
      "rtt_ms": {"min": 1.6, "avg": 1.8, "max": 2.3}, "loss_pct": 0,
      "hop_class": "ixp_lan",
      "ixp": {"id": "ixp_1234", "label": "address_from_ixp_lan", "facility_cities": ["Frankfurt am Main"], "node": "g2"},
      "geo": {"node": "g1", "radius_km": 260.0, "method": "rtt_proximity", "radius_basis": "rtt_bound", "reason_code": null}
    },
    {
      "index": 5, "result_index": 0, "ip": "192.0.2.90",
      "rdns_ptr": null, "rdns_source": "globalping",
      "geo_country_text": null,
      "ip_asn": 64511, "ip_asn_source": "rib",
      "rtt_ms": {"min": 3.1, "avg": 3.4, "max": 4.2}, "loss_pct": 0,
      "hop_class": "backbone",
      "geo": {"node": null, "radius_km": null, "reason_code": "GEO_RADIUS_TOO_LARGE", "distance_bound_km": 310}
    },
    {
      "index": 6, "result_index": 0, "ip": "198.51.100.7",
      "rdns_ptr": null, "rdns_source": "globalping",
      "geo_country_text": {"value": "NL", "source": "dbip_lite"},
      "ip_asn": 64505, "ip_asn_source": "rib",
      "rtt_ms": {"min": 11.8, "avg": 12.1, "max": 14.0}, "loss_pct": 0,
      "hop_class": "backbone",
      "geo": {"node": null, "radius_km": null, "reason_code": "GEO_RADIUS_TOO_LARGE", "distance_bound_km": 1180}
    }
  ],
  "metrics": {"reached": true, "dst_loss_pct": 0},
  "geo_projection": {
    "profile": "mvp",
    "nodes": [
      {"id": "g1", "role": "probe", "pos": {"lon": 8.68, "lat": 50.11}, "geo_precision": "radius", "accuracy_radius_m": 100000,
       "geo_source": "cloud_region_table", "anchor_kind": "probe_anchor", "radius_basis": "rtt_bound"},
      {"id": "g2", "role": "ixp", "pos": null, "sites": [{"lon": 8.57, "lat": 50.12}, {"lon": 8.62, "lat": 50.10}],
       "geo_precision": "metro", "geo_source": "ixf", "anchor_kind": "ixp_fabric"},
      {"id": "g3", "role": "destination", "pos": {"lon": 4.90, "lat": 52.37}, "geo_precision": "city",
       "geo_source": "dbip_lite", "anchor_kind": "endpoint_geoip", "note": "geo_ip_not_verified"}
    ],
    "segments": [
      {"from": "g1", "to": "g2", "geometry_kind": "schematic"},
      {"from": "g2", "to": "g3", "geometry_kind": "schematic"}
    ],
    "disclaimer": "traversal_order_not_a_trace"
  },
  "confidence": {"level": "medium", "observation_level": "high",
                 "weakest": {"position": "hop:5", "level": "low", "code": "UNCONFIRMED_HOP_AS"},
                 "coverage": 0.5,
                 "basis": [{"code": "UNCONFIRMED_HOP_AS", "position": "hop:5", "effect": "element_low"}]},
  "representativeness": {"level": "L2", "substituted_from": {"type": "asn", "asn": 64496}, "cap": "medium"},
  "final_level": "medium",
  "evidence_class": "measured_from",
  "flags": {"flow_stable": true, "prepending_removed": null, "as_set_present": false}
}
```

Правила профиля MVP (ADF §5.6, `radius_basis = rtt_bound`):
- **Диск** есть только у hop'а, у которого `position_basis = cloud_region` у probe и радиус = 100 км × RTT_min + `u_anchor_km` региона из `cloud_region_metro` (по умолчанию 100 км, [06](06-database-design.md) §10.2) ≤ 300 км. Иначе `distance_bound_km` = 100 км × RTT_min («≤ N км от probe (по RTT)») и `reason_code` — `GEO_PROBE_POSITION_UNVERIFIED` (probe не якорь) или `GEO_RADIUS_TOO_LARGE`. Подписи и контрактный тест берут значение `u_anchor_km` региона.
- **Узел probe.** Для `position_basis = cloud_region` — `g1` (метро региона, `anchor_kind = probe_anchor`); для `declared` — заявленные координаты Globalping `[V]` с подписью «не проверено» (`anchor_kind = probe_declared` — имя задаёт [08](08-network-routing-engine.md) `[U]`; основанием диска `declared` не служит). Этот узел — центр дисков.
- **Диск и `accuracy_radius_m` (S5-67).** Диск рисуется по `hops[].geo.radius_km` вокруг `geo.node`. `accuracy_radius_m` узла — неопределённость позиции якоря (`U_anchor`), диском не рисуется, только подписью. Поэтому `accuracy_radius_m = 100000` при `radius_km = 140` в примере верен.
- **IXP-hop (S6-29).** Hop из LAN IXP — не исключение: диск `rtt_bound` от probe-якоря строится по общим правилам (центр — метро якоря, радиус 100 км × RTT_min + `u_anchor_km` ≤ 300 км) плюс подпись IXP (`ixp`); позиция в городе IXP — никогда. Если радиус > 300 км — `GEO_RADIUS_TOO_LARGE` и только `ixp`. В примере hop 4: RTT_min = 1,6 мс → 100 × 1,6 + 100 = 260 км, диск есть. Узлы IXP (`g2`) — `anchor_kind = ixp_fabric`, мультиточка площадок (`sites[]`, `pos: null`), `geo_precision = metro`; это подпись, а не позиция роутера.
- **Узел B (S5-66).** По правилу конечных точек: `anchor_kind = endpoint_geoip`, город DB-IP Lite, подпись «по geo-IP, не проверено»; для ASN или geo-IP уровня страны узла нет.
- **`geo_projection.segments`** в MVP — схематичные пунктирные `geometry_kind: "schematic"` в порядке прохождения (probe → IXP → B); межконтинентальный участок — `sea_abstract` (D-30). Областей нет (`geometry_kind = area` — только Phase 1.5).
- **Перечни.** `geo_precision` ∈ {`none`, `radius`, `city`, `metro`} (общий с [06](06-database-design.md) §10.1; для OpenAPI и БД). `position_basis` ∈ {`cloud_region`, `declared`}; `landmark` — Phase 1.5 (ADF §5.1). `anchor_kind` — `probe_anchor`, `probe_declared` `[U]`, `ixp_fabric`, `endpoint_geoip`. `geo.method` — `rtt_proximity` (узлы-hop'ы несут `radius_km` и `method`, ADF §5.1). **Числового confidence у узла в MVP нет** (S6-41): точность позиции показывается основанием (`radius_basis`) и радиусом.
- **Фактор G (S5-03).** G = 1/(1 + r/50 км) входит только в confidence узла `geo_projection` (позиции hop'а; числовой индекс узла — Phase 2). В `confidence` маршрута G не входит: верная грубая позиция не понижает достоверность наблюдения. `basis[]` маршрута G не показывает ([08](08-network-routing-engine.md) §10.4, §20 п. 2).
- **`hop_class` в MVP** ∈ {`ixp_lan`, `access`, `backbone`} и на диски профиля MVP не влияет (S5-10). `dc_cloud` появляется с Phase 1.5 по диапазонам E3 после SP-01; правило «`dc_cloud` по списку AS облака» не утверждено.
- **rDNS (S5-19).** Сырой PTR берётся из результата Globalping (`hops[].resolvedHostname` `[V]`) и отдаётся в `rdns_ptr` без разбора и позиции; источник — `rdns_source = globalping` (также в `source_set` и `basis[]`). Собственных DNS-запросов `worker-measure` не делает.
- **DB-IP — только страна текстом.** Поле `geo_country_text`: `{"value": "DE", "source": "dbip_lite"}` либо `null` + `SOURCE_NOT_DISPLAYABLE`. Wire-имя — `geo_country_text` (владелец контракта — этот документ; `country_hint` в 08 — имя псевдокода). Значение закреплено на версии DB-IP момента нормализации ([06](06-database-design.md) §9.2).
- Ключ hop'а — (`measurement_id`, `result_index`, `hop_idx`) (S5-61); `result_index` присутствует в hop'ах и в `route_id` (`m.<measurement_id>.<result_index>`).
- Радиус диска у hop 1 в примере: 100 км × 0,4 мс + 100 км = 140 км; у hop 6 `distance_bound_km` = 100 км × 11,8 мс ≈ 1180. Hop 5: RTT_min = 3,1 мс → 100 × 3,1 + 100 = 410 км > 300 км — `GEO_RADIUS_TOO_LARGE`, `distance_bound_km` = 310.
- У каждого значения (`geo`, `ip_asn_source`, `ixp`, `node`) есть `source_set`; для краткости в примерах опущен. В ответе поле публикуется (17 §4, D-29; раздел 8.1); при недопустимом наборе вместо значения — `null` + `SOURCE_NOT_DISPLAYABLE`.
- **`UNCONFIRMED_HOP_AS` (S5-05, S5-09).** Флаг в `confidence.basis[]` и уровень элемента `low` получают **все** неподтверждённые hop'ы по правилу [08](08-network-routing-engine.md) §8.5 (R2-2, R3-6; ADF §5.5 R3-6); эффект флага — `element_low` (08 §3.5; условие У-7 п. 5). Из AS-выравнивания в `compare` исключаются только hop'ы шаблона A–X–B (`exclude_from_alignment`). Граничные случаи решены консервативно: если хотя бы с одной стороны нет hop'а с известной AS (начало или конец трассы), правило к hop'у не применяется; соседство и непрерывность отрезка считаются по ответившим hop'ам с известной AS — `*` и hop'ы без AS пропускаются и отрезок не разрывают. AS probe и origin AS цели не помечаются.
- Флаг понижает **элемент**, не маршрут (S6-41); `weakest` указывает позицию и уровень элемента ≤ Low.

### 9.5. `RouteSet` (1a)

Ответ `GET /v1/routes`. **Ответ одинаков для всех пользователей и кешируется** (S5-48): персональных данных в нём нет.

```json
{
  "data": {
    "source_endpoint": { },
    "destination_endpoint": { },
    "dataset_version": 412,
    "items": [
      {"route_id": "r1.eyJhIjoiQVM2NDUwMCIsImIiOiIxOTguNTEuMTAwLjciLCJrIjoibG8iLCJhdCI6ImxhdGVzdCIsInYiOiJhdXRvIiwiZSI6InA0MTIifQ.412", "kind": "logical_observed", "status": "ready", "rank": 1, "route": { }},
      {"route_id": "r1.eyJhIjoiQVM2NDUwMCIsImIiOiIxOTguNTEuMTAwLjciLCJrIjoibG8iLCJhdCI6ImxhdGVzdCIsInYiOiJhdXRvIiwiZSI6InAzNzcifQ.412", "kind": "logical_observed", "status": "ready", "rank": 2, "route": { }},
      {"route_id": null, "kind": "measured", "status": "unavailable", "reason_code": "MEASUREMENT_NOT_REQUESTED", "route": null,
       "links": {"measure": "/v1/measurements"}},
      {"route_id": null, "kind": "logical_observed", "status": "unavailable", "reason_code": "NO_VANTAGE_FOR_SUBSTITUTION", "route": null}
    ],
    "n_alt_paths": 0
  },
  "meta": { },
  "links": {"self": "/v1/routes?a=AS64500&b=198.51.100.7&kinds=logical_observed,measured",
            "measure": "/v1/measurements"}
}
```

Статусы элемента (D-18): `ready`, `pending(measurement_id)`, `unavailable(reason_code)`. Новых статусов нет (S5-48). Правила:
- Один элемент — один путь `logical_observed` или `measured`. Порядок — `rank` (правило ранжирования — [08](08-network-routing-engine.md) §3.5, нормативно). При S2 с несколькими U отдаётся набор путей всех U без выбора (ADF §5.4).
- `n_alt_paths` — только если включена ступень отступления D-26 (переход на (peer, origin AS)).
- **Элемент `measured` (S5-48).** `ready` — только для измерения **курируемой цели** (S5-57); иначе `unavailable` + `MEASUREMENT_NOT_REQUESTED` + `links.measure`. `GET` безопасен и не создаёт измерение. «Анонимам недоступно» — решение клиента, а не статус сервера: по состоянию входа (`GET /v1/me`) клиент показывает «Войти, чтобы измерить» или «Измерить». Личные измерения приходят только из `GET /v1/measurements/{id}` (`private, no-store`). `pending(measurement_id)` используется только в ответах с личными элементами (`compare` с `m.`-id, ресурс измерения).
- Тот же `kind` не смешивается в одном элементе; контрактный тест проверяет, что каждый ответ маршрута содержит `kind`, `provenance`, `confidence`, `representativeness`, `dataset_version` (= `release_id`) и что в сегменте нет смешанных `kind`.

### 9.6. `compare`

```json
{
  "data": {
    "routes": [
      {"route_id": "r1.eyJhIjoiQVM2NDUwMCIsImIiOiIxOTguNTEuMTAwLjciLCJrIjoibG8iLCJhdCI6ImxhdGVzdCIsInYiOiJhdXRvIiwiZSI6InA0MTIifQ.412", "kind": "logical_observed", "observed_at": "2026-12-15T08:00:00Z", "label_index": 1},
      {"route_id": "m.msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM.0", "kind": "measured", "observed_at": "2026-12-15T10:20:11Z", "label_index": 2}
    ],
    "granularity": "as",
    "projections": [
      {"source_kind": "measured", "source_id": "m.msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM.0", "method": "as_sequence", "lossy": true}
    ],
    "metrics": [
      {"route_id": "r1.eyJh…", "as_count": 3, "hop_count": null, "hop_count_reason_code": "KIND_NOT_APPLICABLE",
       "rtt_ms": {"min": null, "p50": null, "reason_code": "KIND_NOT_APPLICABLE"},
       "rtt_lb_ms": null, "rtt_lb_reason_code": "ENDPOINT_NOT_POSITIONED",
       "reached_share": null, "reached_share_reason_code": "KIND_NOT_APPLICABLE"},
      {"route_id": "m.msr_2J8H…", "as_count": 3, "hop_count": 6,
       "rtt_ms": {"min": 11.8, "p50": 12.1, "reason_code": null}, "rtt_lb_ms": null, "rtt_lb_reason_code": "KIND_NOT_APPLICABLE",
       "reached_share": 1.0}
    ],
    "shared": {"as": [64500, 64505], "ixp": null, "city": null, "ixp_city_reason_code": "KIND_NOT_APPLICABLE"},
    "similarity": {"jaccard": 0.67},
    "alignment": {"method": "lcs", "length": 2, "ops": [["match", 64500], ["gap_a", 64501], ["gap_b", 64510], ["match", 64505]]},
    "observed_window": {"from": "2026-12-15T08:00:00Z", "to": "2026-12-15T10:20:11Z"},
    "warnings": []
  },
  "meta": { },
  "links": {"self": "/v1/routes/compare?ids=r1.eyJh…,m.msr_2J8H…"}
}
```

В примере `rtt_lb_ms` у логического пути `null` + `ENDPOINT_NOT_POSITIONED`: A — ASN, позиции нет (S5-66). Для пары с позицией у обоих концов поле содержит число.

Правила (ADF §5.8, D-10):
- Сравнение разных `kind` — **только** через `projection` на общей гранулярности. Между логическим и измеренным путём надёжна только гранулярность AS (`granularity: "as"`). IXP и город для логического пути — гипотеза с потолком Low и в MVP не сравниваются; общие IXP и города — только между `measured` (фаза 1b).
- `projections[]`: `source_kind`, `source_id`, `method`, `lossy: true`. Это представление внутри `compare`, а не `kind` маршрута; на карте отдельно не рисуется. Значения `method` — нормативный перечень [08](08-network-routing-engine.md) §3.5: `as_chain_dedup` (логический), `as_sequence` (измеренный), `ixp_label_sequence`, `city_elements_mvp`.
- Метрики: число AS и hop'ов; RTT min/p50 — для измеренных; RTT_lb (нижняя граница по расстоянию) — для логических при наличии позиции обоих концов, иначе `ENDPOINT_NOT_POSITIONED`; **`reached_share`** — доступность для `measured` (доля результатов, у которых последний hop — цель; S6-18); общие AS/IXP/города; Jaccard; LCS-выравнивание (Myers) без prepending, AS_SET, route server'ов, со свёрткой siblings по группе opaque-id — **считает backend**.
- Неприменимая метрика — `null` + `reason_code` (`KIND_NOT_APPLICABLE`; для отсутствующей позиции конечной точки — `ENDPOINT_NOT_POSITIONED`).
- **Гранулярность «город» между `measured` (S5-01, ADF 10.15).** Элементы города образуют только источники с явным основанием, и у каждого элемента есть поле `basis` (значения `anchor_metro`, `ixp_city`, `endpoint_geoip`; эквивалент в `basis[]` проекции): (1) метро probe-якоря (`position_basis = cloud_region`) — `anchor_metro`; (2) город площадки одноплощадочного IXP из IX-F (один `switch[].city`) — `ixp_city`, подпись «город IXP, не позиция роутера»; у многоплощадочного IXP элемент — только сам IXP; (3) город точки B по DB-IP — `endpoint_geoip`, подпись «по geo-IP». Город hop'а по DB-IP, rDNS или заявленной позиции probe не используется никогда; это проверяет контрактный тест профиля (в `shared.city` и `projection` нет города hop'а). Город логического пути в MVP не сравнивается. Пример элемента: `{"city": "Frankfurt am Main", "basis": "anchor_metro"}`.
- **Окно `observed_window` и `TIME_WINDOW_MISMATCH` (S5-12).** Окно `observed_at` всегда отдаётся. Порог зависит от пары маршрутов: для маршрутов одного `kind` — разница `observed_at` > 6 ч `[E]`; для пары `logical_observed` ↔ `measured` — > 16 ч `[E]` (цикл RIB-вида 8 ч + допуск staleness 2 ч + 6 ч). Предупреждение: `warnings: [{"reason_code": "TIME_WINDOW_MISMATCH", "span_hours": 8.1}]`; ответ `200`. Калибровка — SP-08.
- IP-уровень — только «измеренный против измеренного», после 2–3 повторов (ECMP) и со штрафом confidence (IR-9).
- Hop'ы шаблона A–X–B (`UNCONFIRMED_HOP_AS` с эффектом `exclude_from_alignment`) из выравнивания исключены; прочие неподтверждённые hop'ы остаются в выравнивании с пониженным M (08 §8.5, §3.5; S5-09). Граничные случаи правила (нет hop'а с известной AS с одной стороны — правило не применяется; `*` и hop'ы без AS непрерывность не разрывают) — S5-05.
- Лимит: ≤ 8 маршрутов (desktop), ≤ 5 на mobile (клиентский лимит; сервер не различает устройство и принимает ≤ 8); по умолчанию 3. Лимит отрисовки считается по линиям (`route_id`): измерение с 3 probes занимает до 3 линий (S5-67, раздел 11.11).
- На 1a — только уровень AS; на 1b добавляются IXP, город (для измеренных) и RTT. Если ступень 2 лестницы сокращений снята, эти поля — `null` + `KIND_NOT_APPLICABLE`. Ступень 2: «сравнение по IXP и городу (город — метро якоря, одноплощадочный IXP, точка B)» ([12](12-mvp-roadmap.md) §7.1).
- `compare` с `m.`-идентификаторами доступен только вошедшим (иначе `401 AUTH_REQUIRED`) и отдаётся `private, no-store` (S5-48).

---

## 10. Каталог эндпоинтов (обзор)

Все пути — под `/v1`, кроме `/auth/*` и служебных. `Auth`: `—` аноним; `S` — сессия. Кеш — раздел 6 (CDN-срок — в `Cloudflare-CDN-Cache-Control`, `s-maxage` не используется). Вес — раздел 7.2.

| № | Метод и путь | Назначение | Auth | Кеш | Вес | Фаза |
|---|---|---|---|---|---|---|
| 1 | `GET /v1/search` | Омнипоиск | — | CDN 60 | 1 | 1a |
| 2 | `GET /v1/endpoints/resolve` | Разрешение ввода в effective endpoint | — | CDN 60 | 2–5 | 1a |
| 3 | `GET /v1/asns/{asn}` | Карточка AS | — | CDN 300 | 1 | 1a |
| 4 | `GET /v1/asns/{asn}/neighbors` | Соседи, `position_stats`, upstream-кандидаты | — | CDN 300 | 2 | 1a |
| 5 | `GET /v1/asns/{asn}/prefixes` | Анонсируемые префиксы | — | CDN 300 | 2 | 1a |
| 6 | `GET /v1/asns/{asn}/org-group` | Группа организаций (opaque-id RIR) | — | CDN 300 | 1 | 1a |
| 7 | `GET /v1/prefixes/{network}/{length}` | LPM, origin, видимость, ROV, гео (CIDR двумя сегментами пути) | — | CDN 60 | 1 | 1a |
| 8 | `GET /v1/ips/{ip}` | IP: префикс, origin, гео, метка IXP | — | CDN 60 | 1 | 1a |
| 9 | `GET /v1/ixps/{id}`, `/facilities/{id}`, `/cables/{id}` | Карточки объектов каталога | — | `private, max-age=60` (B/C) | 1 | 1a; кабели — при G0-6; IXP и facility — только IX-F до grant (G0-9) |
| 10 | `GET /v1/map/layers` | Манифест слоёв (та же запись, что `current.json`; SPA не вызывает) | — | как публичные GET | 1 | 1a |
| 11 | `GET /v1/routes` | `RouteSet` | — | CDN 60 + ETag | 5 | 1a (`logical_observed`), 1b (`measured`) |
| 12 | `GET /v1/routes/{route_id}` | Один маршрут | — | CDN 60 + ETag (`m.`-id — `private, no-store`) | 2 | 1a |
| 13 | `GET /v1/routes/compare?ids=` | Сравнение по id | — (с `m.`-id — S) | CDN 60 + ETag; с `m.`-id — `private, no-store` | 3 + 2n | 1a / 1b |
| 14 | `POST /v1/routes/compare` | Сравнение по спецификациям | — (с `m.`-id — S) | `no-store` | 3 + 2n | 1a / 1b |
| 15 | `POST /v1/snapshots` | Создать snapshot | — | `no-store` | 10 | 1a |
| 16 | `GET /v1/snapshots/{snap_id}` | Читать snapshot | — | иммутабельный (public; `private, no-store` с measured некурируемых целей) | 1 | 1a |
| 16а | `POST /v1/snapshots/{snap_id}/hide` | Скрыть snapshot (только автор) | S | `no-store` | 2 | 1b |
| 17 | `POST /v1/measurements` | Создать измерение (202) | S | `no-store` | 20 | 1b |
| 18 | `GET /v1/measurements/{id}` | Статус и результат | S, владелец (курируемые — раздел 11.11) | `no-store` | 1 | 1b |
| 19 | `GET /v1/measurements/{id}/events` | SSE | S, владелец | `no-store` | 1 | 1b |
| 20 | `POST /v1/measurements/{id}/hide` | Скрыть у нас | S, владелец | `no-store` | 2 | 1b |
| 21 | `GET /v1/me`, `GET /v1/me/quota` | Профиль, CSRF-токен (только при сессии), сессии, квоты | `me` — аноним; `quota` — S | `no-store` | 1 | 1b |
| 21а | `GET /v1/me/measurements` | «Мои измерения» (курсор, за срок связи S5-74; DSAR) | S | `private, no-store` | 1 | 1b |
| 21б | `DELETE /v1/me` | Удалить аккаунт | S (свежий вход) | `no-store` | 2 | 1b |
| 22 | `GET /auth/login`, `/auth/callback`, `POST /auth/logout` | OIDC + PKCE (Google), OAuth 2.0 + PKCE (GitHub) | — | `no-store` | — | 1b |
| 23 | `GET /v1/sources`, `/v1/sources/{id}` | Источники, версии, лицензии | — | CDN 300 | 1 | 1a |
| 24 | `POST /v1/opt-out-requests` | Заявка владельца цели | — + Turnstile | `no-store` | 20 | 1b |
| 25 | `/readyz`, `/health/data` (наружу); `/healthz`, `/metrics`, admin kill-switch (не наружу) | Эксплуатация | вне схемы | — | — | 1a |
| 26 | `GET /v1/asns/{asn}/history`, `/v1/prefixes/{network}/{length}/history`, `/v1/events/stream` | История, события | — | — | — | 2 |
| 27 | `GET /v1/map/objects?bbox=&z=` | Объекты области | — | — | — | 2 |
| 28 | `GET /v1/network/topology`, `GET /v1/routes/alternatives` | Анализ (`logical_inferred` top-k) | — | — | — | 2 |
| 29 | `/v1/projects`, `/v1/shares`, `/v1/api-keys`, `/v1/usage`, `POST /v1/analysis/dependency` | Платформа | S / ключ | — | — | 3 |

Фазы эндпоинтов по порядку релизов (S6-37): анонимный периметр (№ 1–16, 23, 25) публичен с конца 1a; № 16а, 17–22, 24 включаются в 1b (`measured` — по инвайтам после G0-2, публично после G0-1b).

---

## 11. Карточки эндпоинтов

В карточках: назначение, запрос, ответ, источник данных, кеш, лимиты, ошибки, фаза. Общие ошибки всех эндпоинтов (`429 RATE_LIMITED`, `500`, `503 SERVICE_UNAVAILABLE`) в карточках не повторяются, если не специфичны.

### 11.1. `GET /v1/search`

| | |
|---|---|
| Назначение | Омнипоиск: AS, IP, prefix, город, страна, IXP (по `display_scope`), имя AS или группа организаций |
| Параметры | `q` (обязателен, 2–128 символов `[E]`), `types` (список: `asn`, `ip`, `prefix`, `city`, `country`, `ixp`, `org`, `facility`, `cable`; перечень сверен с `search.search_entry.entity_type`, [06](06-database-design.md); `facility` и `cable` — по `display_scope` и гейтам G0-9, G0-6; по умолчанию все допустимые), `limit` (≤ 10 на тип `[E]`) |
| Источник | `pg_trgm` + префиксные индексы, GeoNames (cities5000 — автокомплит; cities500/1000 — привязка), LPM по RIB, `iptoasn` (имя AS). IXP и facility до grant — только IX-F (D-23) |
| Кеш | публичный GET, CDN 60 с |
| Лимиты | Вес 1; p95 ≤ 100 мс (NFR) |
| Ошибки | `422 VALIDATION_ERROR` |
| Фаза | 1a |

Hostname в поиске **не резолвится** (DNS только в `resolve`).

> **Реализовано 2026-12-16:** типы `asn` (номер — точное совпадение; имя — `ILIKE` и `similarity`, индекс `pg_trgm` по `routing.autonomous_system.as_name`), `ip` и `prefix` (покрывающий префикс RIB-вида и его origin). `city`, `country`, `ixp`, `org`, `facility`, `cable` принимаются, но результатов не дают, пока нет каталога (BC2). *Дополнено 2026-12-17:* `city` — города GeoNames `c5000` (без частей городов): сначала по началу имени (латиница, `asciiname`, `name_ru`; крупнее — выше), затем по близости триграмм; `id` — `gn_<geonameid>`, `sublabel` — русское имя и страна, новое поле `pos` `{lon, lat}` (у сетей — `null`), источник — `geonames` в `meta.sources`. Текстовый запрос возвращает сначала сети (AS), затем города: оценки разных типов несравнимы. `links.resolve` у города — с `endpoints/resolve`; до него клиент по выбору города перемещает карту и объясняет, что город — не сеть. `links` пусты до карточек §11.3–11.4. Запрос короче 3 символов ищет только по началу имени и слова (trigram-индекс работает с 3 символов).

Тип `country`: результат `{type: "country", id: "DE", label, links: {}}`; выбор приближает карту к границе страны (`catalog.country.geom_display`). Как A или B страна даёт `ENDPOINT_NEEDS_NETWORK_CHOICE`, как и город.

```json
{
  "data": {
    "results": [
      {"type": "asn", "id": "64500", "label": "AS64500", "sublabel": "Example Access", "score": 0.98, "links": {"self": "/v1/asns/64500"}},
      {"type": "prefix", "id": "198.51.100.0/24", "label": "198.51.100.0/24", "sublabel": "origin AS64505", "score": 0.75, "links": {"self": "/v1/prefixes/198.51.100.0/24"}},
      {"type": "city", "id": "gn_2925533", "label": "Frankfurt am Main", "sublabel": "DE", "score": 0.6, "links": {"resolve": "/v1/endpoints/resolve?q=Frankfurt%20am%20Main"}}
    ]
  },
  "meta": { }, "links": {"self": "/v1/search?q=64500"}
}
```

**Кабели (2026-12-20).** Тип `cable` отдаёт подводные кабели каталога NetScope по названию: без учёта регистра, пробелов, дефисов и диакритики, с допуском на опечатку (от трёх символов). `id` — `cable_id` для `GET /v1/cables/{cable_id}`, `sublabel` — год ввода и до трёх владельцев. Порядок групп: сети, кабели, города.

### 11.2. `GET /v1/endpoints/resolve`

| | |
|---|---|
| Назначение | Привести ввод пользователя к effective endpoint (AS, prefix, IP); для города и объекта карты вернуть подсказки выбора сети (D-27). Эндпоинт — единственное место, где API резолвит hostname |
| Параметры | `q` (обязателен), `role` ∈ {`a`, `b`}, `purpose` ∈ {`logical`, `measured`} (по умолчанию `logical`) |
| Источник | LPM по `rib_prefix_v{N}`, `iptoasn`, GeoNames; DNS — раздел ниже |
| Кеш | CDN 60 с без hostname; ответы с DNS — CDN-срок не больше min(TTL записи, 60) `[E]` |
| Лимиты | Вес 2, +3 при DNS; лимит на пользователя и IP |
| Ошибки | `422` + `ENDPOINT_AMBIGUOUS`, `ENDPOINT_NEEDS_NETWORK_CHOICE` (в `resolve` — как статус, раздел ниже), `ENDPOINT_UNRESOLVABLE`; `403 POLICY_DENIED` при deny-list; `503 DATA_REBUILDING` не возникает (LPM по `prefix_origin` и iptoasn), кроме `prefix_origin` старше 24 ч (fail-closed, S5-62) |
| Фаза | 1a |

**Поведение.**
- `status` ∈ `resolved`, `ambiguous`, `needs_network_choice`. Статус `resolve` — это `200`: пользователь уточняет ввод. Ошибка `422` — когда тот же ввод пришёл в `routes` или `measurements`.
- Правила по типу ввода:
  - **IP или prefix** → `effective`: IP, covering prefix, origin AS по LPM.
  - **ASN** (`AS64500`) → `effective: asn`; для B в `logical_observed` — origin-AS префиксы: возвращается наиболее крупный покрывающий префикс и список `candidates[]` (с пометкой выбора по умолчанию).
  - **Hostname** → серверный резолв с проверкой **всех** A/AAAA (SECURITY-10): фиксированный рекурсивный резолвер или DoH через egress-proxy, таймаут 2 с `[E]`, кеш min(TTL, 5 мин) `[E]`, лимиты на пользователя и IP (FR-7). Если origin AS у адресов разные → `ENDPOINT_AMBIGUOUS`. Если любой адрес в deny-list IANA → `POLICY_DENIED`. Отказ DNS (hostname не резолвится или резолвер недоступен) — `ENDPOINT_UNRESOLVABLE` (`422`, раздел 4.3).
  - **Город или объект карты** → `needs_network_choice` + подсказки (`candidates[]` сетей, к которым привязан город; источник подсказок — [08](08-network-routing-engine.md) `[U]`). Для A при `purpose=measured` город допустим, но уровень будет L4 (раздел 11.10).
  - `purpose=measured`, B = prefix или ASN → сервер **предлагает** один адрес по правилу TargetPolicy (SP-09) и возвращает `effective.ip` (`resolution_method = target_policy_pick`); пользователь подтверждает. `POST /v1/measurements` принимает только IP-литерал и перепроверяет TargetPolicy (TOCTOU). Модуль TargetPolicy — один на оба пути (S5-55).

```json
{
  "data": {
    "status": "resolved",
    "endpoint": {
      "requested": "AS64505",
      "effective": {"type": "asn", "asn": 64505, "prefix": "198.51.100.0/24", "ip": null},
      "resolution_method": "asn_origin_prefix",
      "substitution": null
    },
    "candidates": [
      {"prefix": "198.51.100.0/24", "default": true, "note": "largest_covering"},
      {"prefix": "203.0.113.0/24", "default": false, "note": null}
    ]
  },
  "meta": { }, "links": {"self": "/v1/endpoints/resolve?q=AS64505&role=b"}
}
```

### 11.3. ASN: `GET /v1/asns/{asn}`, `/neighbors`, `/prefixes`, `/org-group`

| | |
|---|---|
| Назначение | Карточка AS; соседи с `position_stats` и upstream-кандидатами; префиксы; группа организаций. **Без `rel_type` и cone** (Phase 2) |
| Параметры | `{asn}` — целое 1…4 294 967 295; для списков — `limit`, `cursor` |
| Источник | `as_adjacency`, `prefix_origin`, `vantage_peer`; имя — iptoasn (ключ — `asn`, D-28); `org_group` — opaque-id RIR внутри одного RIR, имя группы — RDAP только после SP-01 (иначе `null`); transit degree — граф CSR |
| Кеш | публичный GET, CDN 300 с |
| Лимиты | Вес 1–2; p95 карточки ≤ 200 мс; операция графа ≤ 100 мс (≤ 300 МБ на процесс) |
| Ошибки | `404 NOT_FOUND` (AS не наблюдается), `422` |
| Фаза | 1a |

```json
{
  "data": {
    "asn": 64500,
    "name": {"value": "Example Access", "source_id": "iptoasn"},
    "country": "DE",
    "org_group": {"id": "rir_ripe_org_8f3a", "name": null, "name_reason_code": "SOURCE_NOT_DISPLAYABLE", "member_count": 2},
    "observed_role": {"is_stub": false, "transit_degree": 14},
    "visibility": {"peers_seen": 87, "peers_total": 100},
    "counts": {"neighbors": 21, "prefixes_v4": 38, "prefixes_v6": 11},
    "rel_type": null
  },
  "meta": { }, "links": {"neighbors": "/v1/asns/64500/neighbors", "prefixes": "/v1/asns/64500/prefixes"}
}
```

> **Дополнено 2026-12-17:** в карточке IP `ixp` — IXP из экспортов IX-F allowlist, чей LAN-префикс покрывает адрес: `id` (`ixf_<ixf_id>`), `name`, `lan_prefix`, `member_asn` (участник с этим адресом по экспорту; `null` — адреса нет), `is_route_server`. Если адрес — участник, `ip_asn_source = ixf` (IX-F точнее RIB для LAN IXP, 03 §6.2). ETag карточки IP — по выпуску и IXP: экспорты обновляются отдельно от RIB-вида. В карточке префикса `ixp` — `null`.

> **Реализовано 2026-12-16:** `GET /v1/asns/{asn}`, `/neighbors`, `/prefixes` (курсор `c1.…`, `limit` ≤ 100; списки — по §3.3: `data` — массив, `meta.page`, `links.next`), `GET /v1/prefixes/{network}/{length}`, `GET /v1/ips/{ip}`. `org_group` — `null`, пока не подключены данные RIR; `rov` — `null`, пока нет RPKI; `ixp` — `null` до IX-F. `visibility.peers_seen` — наибольшее число сессий набора путей, видящих префикс (для AS — любой её префикс), `peers_total` — сессий в текущей версии RIB-вида. `upstream_candidate` — сосед хоть раз стоял ближе к точке наблюдения (то же правило, что у S2). `/org-group` пока не реализован.

- `rel_type` в MVP не публикуется (`null`, поле зарезервировано): Phase 2 при согласии c2p ≥ ≈ 90% (C-03).
- `neighbors[]` — `{asn, name, position_stats, upstream_candidate: bool, seen_at_peers}`; состав `position_stats` — нормативный, [08](08-network-routing-engine.md) §3.5 (S5-58); сортировка по умолчанию — по `seen_at_peers` убыв.
- Название AS и группа организаций получены из источников `pipeline` с публичным `display_scope`; иначе `null` + `SOURCE_NOT_DISPLAYABLE`. CAIDA AS2Org в prod не участвует (QA only).

### 11.4. Prefix и IP: `GET /v1/prefixes/{network}/{length}`, `GET /v1/ips/{ip}`

| | |
|---|---|
| Назначение | LPM, origin AS (возможно несколько, MOAS), видимость у peer'ов, ROV-статус (informational), гео конечной точки с `geo_precision` |
| Параметры | `{network}/{length}` — CIDR двумя сегментами пути; `{ip}` |
| Источник | `rib_prefix_v{N}`, `prefix_origin`; RPKI для ROV (уровень A с оговоркой ARIN RPA `[U]`, 11.2 №5); гео — DB-IP Lite (город, ежемесячно); IP→AS для IP — по правилу IX-F → `prefix_origin` → iptoasn |
| Кеш | публичный GET, CDN 60 с `[E]` |
| Лимиты | Вес 1. IP в логах маскируется (IPv4 до /24, IPv6 до /48 или HMAC) |
| Ошибки | `422` (не IP/CIDR), `404` (адрес не покрыт RIB: поле `matched_prefix: null`, статус `200`; `404` только для неверного формата объекта `[E]`) |
| Фаза | 1a |

**CIDR в пути (S5-59).** Канонический путь — CIDR двумя сегментами: `/v1/prefixes/203.0.113.0/24`, для IPv6 — `/v1/prefixes/2001:db8::/32` (длина — второй сегмент). `%2F` не используется, поэтому факт U-05 снят ([15](15-risks-and-limitations.md) §5.2) и запасной `?cidr=` не нужен.

Поведение при `DATA_REBUILDING` (**уточнение Stage 5**): карточка отвечает `200`; поля из `prefix_origin` (persistent) отдаются, поля из RIB-вида (`visibility`, `peers_seen`, `n_alt_paths`) — `null` + `reason_code: DATA_REBUILDING`. «Остальные функции работают» (FR-13). Какие поля persistent — решение [06](06-database-design.md).

```json
{
  "data": {
    "query": "198.51.100.7",
    "matched_prefix": "198.51.100.0/24",
    "match_type": "covering",
    "origin_asns": [{"asn": 64505, "name": "Example Content", "peers_seen": 92}],
    "visibility": {"peers_seen": 92, "peers_total": 100, "reason_code": null},
    "rov": {"status": "valid", "source_id": "rpki", "as_of": "2026-12-15T07:00:00Z", "informational": true},
    "ip_asn_source": "rib",
    "geo": {"country": "NL", "city": "Amsterdam", "geo_precision": "city", "source_id": "dbip_lite_city", "note": "geo_ip_not_verified"},
    "ixp": null
  },
  "meta": { }, "links": {"route_from_here": "/v1/routes?b=198.51.100.7"}
}
```

### 11.5. Catalog: `GET /v1/ixps/{id}`, `/facilities/{id}`, `/cables/{id}`

| | |
|---|---|
| Назначение | Карточки IXP, facility, кабеля |
| Источник | IXP, facility — IX-F allowlist до `license_grant` PeeringDB (C-07′, G0-9); кабели — собственный каталог NetScope (решение владельца 2026-12-20) |
| Кеш | `Cache-Control: private, max-age=60` + ETag; CDN не кеширует (S5-49) |
| Лимиты | Потолок уникальных объектов B/C в сутки для анонима и детектор перебора `id` считаются на **origin** (слой L2, GCRA в PG); счёт на edge-Worker для MVP отклонён: это новый компонент; без контактов. Запросы карточек B/C учитываются на origin в профиле нагрузки ([16](16-performance-and-capacity.md)) |
| Ошибки | `404` (нет объекта **или** скрыт лицензией, раздел 8.2) |
| Фаза | 1a |

В ответе: `completeness: "partial"` для IXP, если покрытие allowlist неполное («неполно», G0-9); `attribution` — в `meta`.

**Реализация `GET /v1/cables/{cable_id}` (2026-12-20).** `cable_id` — латинский slug, свойство `id` в тайлах слоя `cables`. Поля: `name`, `status` (`active`, `planned`), `rfs_year`, `length_km`, `owners`, `landings[]` (`name`, `country`, `lon`, `lat`), `landings_confirmed` (`false` — часть городов источники не подтверждают, карточка это подписывает; с 2026-12-22), `geometry_kind: "schematic"`, `references[]` (страницы, по которым проверены факты), `source_set`. Это свои данные, поэтому кеш — обычный публичный GET (CDN 300 с), ETag — по версии каталога. `404` — кабеля нет или отозван GeoNames.

### 11.6. `GET /v1/map/layers`

| | |
|---|---|
| Назначение | Манифест слоёв карты в конверте API: PMTiles-классы, версии, атрибуция, `available`, «неполные данные», `data_as_of`. **Каноническая запись — `current.json` в R2** (указатель; версии — `manifest/<version>.json`); их пишет один шаг публикации BC8. SPA читает только `current.json` через CDN и этот эндпоинт **не вызывает**; эндпоинт отдаёт ту же запись для API-клиентов и тестов (S5-32). Отличие от предложения 05 (канонический `/v1/map/layers` и резерв в R2): клиенту не нужна логика переключения, а origin не несёт нагрузку манифеста |
| Параметры | нет |
| Источник | Запись манифеста BC8 (`tiles`); генерируется по эффективной политике (сборщик PMTiles отказывается собирать недопустимый класс). Отзыв: runbook перезаписывает `current.json` и делает purge его URL ([10](10-infrastructure-devops.md)) |
| Кеш | как у публичных GET (CDN 60 с) + ETag; `current.json` — `Cache-Control: public, max-age=60, stale-while-revalidate=60, stale-if-error=14400` |
| Лимиты | Вес 1 |
| Фаза | 1a |

```json
{
  "data": {
    "layers": [
      {"id": "base", "class": "base", "kind": "pmtiles", "url": "/tiles/base-20261201.pmtiles", "version": "20261201",
       "available": true, "incomplete": false, "data_as_of": "2026-12-01T00:00:00Z",
       "tile_distribution": "static", "min_zoom": 0, "max_zoom": 12,
       "attribution": [{"source_id": "osm", "text": "© OpenStreetMap contributors", "url": "https://www.openstreetmap.org/copyright"}]},
      {"id": "ixp", "class": "ixf", "kind": "pmtiles", "url": "/tiles/ixf-20261214.pmtiles", "version": "20261214",
       "available": true, "incomplete": true, "data_as_of": "2026-12-14T00:00:00Z", "tile_distribution": "static"},
      {"id": "cables", "class": "cables-tg", "available": false, "reason_code": "SOURCE_NOT_DISPLAYABLE"}
    ],
    "retained_versions_days": 7
  },
  "meta": { }, "links": {"self": "/v1/map/layers"}
}
```

- *Реализация (шаг 1, 2026-12-17):* запись дополнена полями `manifest_version` (номер версии в `tiles.tile_manifest`, `null` — манифест не публиковался, тогда `layers` пуст) и `published_at`. В `current.json` у слоя только его поля; в ответе API отсутствующие поля — `null`. `reason_code` недоступного слоя: `SOURCE_NOT_DISPLAYABLE` или `DATA_REBUILDING` (файл ещё не собран). Локально URL — `/tiles/<класс>-<версия>.pmtiles` (`NETSCOPE_TILES_URL_PREFIX`).
- Классы PMTiles: `base-*`, `open-*`, `ixf-*`, `pdb-*` (только при `bulk`), `cables-<src>-*`, `agg-*` (Phase 2). URL тайлов и пути в примере иллюстративные (раздел зоны тайлов — [10](10-infrastructure-devops.md)).
- Старые версии хранятся ≥ 7 суток (D-08), чтобы клиенты с кешированным манифестом дочитали тайлы.
- Слой, снятый по лицензии, получает `available: false`; тайлы удаляются из R2 ≤ 4 ч.
- Атрибуция генерируется по видимым слоям.

### 11.7. `GET /v1/routes`

| | |
|---|---|
| Назначение | Канонический расчёт `RouteSet` для пары A→B; детерминированный `route_id` |
| Параметры | `a` (обязателен), `b` (обязателен) — IP, CIDR, `AS<n>`, hostname (резолв сервером, раздел 11.2). `kinds` — список, по умолчанию `logical_observed`; допустимо `measured` (1b), `logical_inferred` (за флагом), иначе `422`. `at` — `latest` (раздел 3.5). `vantage` — грамматика нормативна, [08](08-network-routing-engine.md) §3.5 (S5-58): `auto` (по умолчанию: S0–S4 и подбор до L3), `asn:<n>`, `level:L4`, `level:L5`; неизвестное значение — `400`. `limit` — число путей `logical_observed`, по умолчанию 3, максимум 8 `[E]` |
| Источник | `rib_prefix_v{N}`, `rib_view_v{N}`, `as_path_v{N}` (D-26); `as_adjacency`; граф CSR. Внешних вызовов в синхронном пути нет |
| Кеш | публичный GET: `Cloudflare-CDN-Cache-Control: max-age=60, stale-while-revalidate=60, stale-if-error=14400` + `Cache-Control: public, max-age=0` + `ETag`; нормализация query (раздел 6.1). Ответ одинаков для всех пользователей (S5-48) |
| Лимиты | Вес 5; p95 ≤ 500 мс (БД-часть RIB-вида ≤ 50 мс); доступно анонимам |
| Ошибки | `422` (`VALIDATION_ERROR`, `ENDPOINT_AMBIGUOUS`, `ENDPOINT_NEEDS_NETWORK_CHOICE`), `503 DATA_REBUILDING` (+ `Retry-After: 30` `[E]`), `404` (нет такого AS или IP не маршрутизируется — как элемент `unavailable` + `TARGET_NOT_IN_RIB`, статус `200`); элемент `unavailable` + `NO_VANTAGE_FOR_SUBSTITUTION`, `MEASUREMENT_NOT_REQUESTED` (статус `200`) |
| Фаза | 1a (`logical_observed`); 1b (`measured` в `RouteSet`) |

Алгоритм ответа (ADF §5.4): фиксация `release_id` на время запроса → LPM → выбор S-уровня → чтение `rib_view_v{N}` по нужным peer'ам → сборка `RouteSet`. Если `a` — город или нет сети, `ENDPOINT_NEEDS_NETWORK_CHOICE`.

**Детерминизм и обратимость (S5-47).** `route_id` логического элемента = `r1.<base64url(канонический spec + ключ элемента — peer или U)>.<release_id>`; канонический spec — `kind`, effective A и B (после канонизации), `vantage`, `at` ([08](08-network-routing-engine.md): нормализация `a`, `b`, `kinds`, `at`, `vantage`, ключа элемента). Измеренный — `m.<measurement_id>.<result_index>`. Одна и та же пара при том же выпуске даёт тот же id, поэтому `compare?ids=` стабилен. Хранилища спецификаций нет.

Пример ответа — раздел 9.5. Успешный элемент включает `route` (раздел 9.3). Элемент `measured` — `ready` только для курируемой цели, иначе `unavailable(MEASUREMENT_NOT_REQUESTED)` + `links.measure`.

### 11.8. `GET /v1/routes/{route_id}`

| | |
|---|---|
| Назначение | Один маршрут по `route_id` (из `RouteSet`) |
| Источник | Декодирование `route_id` → spec → пересчёт (кеш слоя L1/L2); для `measured` — `measurement`, `measurement_hop` (ключ — `measurement_id`, `result_index`, `hop_idx`) |
| Кеш | публичный GET (CDN 60 с) + ETag; для `m.`-id — `private, no-store` (S5-48) |
| Ошибки | `404 NOT_FOUND` (в том числе чужое недоступное измерение); `401 AUTH_REQUIRED` для `m.`-id без сессии |
| Фаза | 1a |

**Правило `superseded`.** Если выпуск `release_id` из идентификатора уже удалён, расчёт идёт на текущем выпуске, а ответ возвращает новый `route_id` и `meta.superseded_route_id` со старым значением (`410 ROUTE_VERSION_RETIRED` для `r1.`-id не возвращается; код остаётся в словаре для отказа при невозможности пересчёта, например при снятом источнике). Долгоживущая ссылка — только snapshot (раздел 11.12): он закрепляет версию данных. Роут объявляется до `/{route_id}` в приложении, чтобы литерал `compare` не перехватывался параметром.

### 11.9. Compare: `GET /v1/routes/compare`, `POST /v1/routes/compare`

| | |
|---|---|
| Назначение | Метрики на общей гранулярности, `projections[]`, `shared`, `alignment`, окно `observed_at` (раздел 9.6) |
| Запрос GET | `ids` — список `route_id`, 2…8 через запятую; id декодируются и пересчитываются (раздел 11.8). Длина URL при 8 id проверяется контрактным тестом: превышение 2 КБ — `414 URI_TOO_LONG`, клиент использует POST `[E]` |
| Запрос POST | `{"routes": [<spec или {"route_id": "…"}>, …], "granularity": "as"}` — 2…8 элементов; `spec` = `{a, b, kind, vantage?}`; для `measured` — `{"measurement_id": "…"}` (только свои измерения) |
| Источник | Backend вычисляет (LCS/Myers). Данные — те же, что у маршрутов |
| Кеш | GET без `m.`-id: публичный (CDN 60 с) + ETag; с `m.`-id и POST — `private, no-store` / `no-store` |
| Доступ | `compare` с `m.`-идентификаторами — только вошедшим, иначе `401 AUTH_REQUIRED`; личные элементы — `pending(measurement_id)` или `ready` (S5-48) |
| Лимиты | ≤ 8 маршрутов; потолок тела 16 КБ `[E]`; вес 3 + 2n; класс приоритета и учёт как n маршрутов — [16](16-performance-and-capacity.md) §7; `Idempotency-Key` не требуется (раздел 7.4) |
| Ошибки | `422` (число маршрутов, `kind` смешанные неприемлемо для запрошенной гранулярности), `401 AUTH_REQUIRED` (`m.`-id без сессии), `414 URI_TOO_LONG`, `503 DATA_REBUILDING`, `404 NOT_FOUND` (чужое или неизвестное измерение — одинаковый ответ, S5-57) |
| Фаза | 1a (уровень AS); 1b (IXP, город, RTT для измеренных) |

Если в `ids` есть маршруты разных `release_id` — сервер сравнивает как есть и добавляет в `warnings` информацию о версиях (логические пути должны быть из одной версии, иначе результат неоднозначен; рекомендация клиенту — пересчитать через POST по спецификациям) `[E]`.

**Реализация (шаг 1.2, срез 5, 2026-12-16).** Только `logical_observed` и гранулярность `as`; поля 1b (`hop_count`, `rtt_ms`, `reached_share`, `shared.ixp`, `shared.city`) — `null` с `KIND_NOT_APPLICABLE`. Уточнения к §9.6 — аддитивно:

- Все маршруты запроса считаются на **одной закреплённой версии** RIB-вида (`routes.find_logical_routes`), поэтому разных `release_id` в ответе не бывает: идентификатор старого выпуска пересчитывается, а у маршрута в `data.routes[]` — `superseded_route_id` (правило §11.8 на каждый маршрут).
- `alignment` и `similarity` — для пары маршрутов 1 и 2 (как в примере §9.6); `alignment` дополнен полями `a` и `b`. Все пары (i < j) — в `pairs[]` (предложение 08 §11.6 для трёх и более маршрутов). `shared.as_partial` — AS, общие для части маршрутов.
- `projections[]` — по одной на маршрут, `method: as_chain_dedup`, `lossy: true`, с полем `sequence` (08 §11.6).
- `rtt_lb_ms` считается уже в 1a: позиции концов по DB-IP есть со среза 1, формула — 08 §11.2. Нет позиции у A или B — `null` с `ENDPOINT_NOT_POSITIONED`.
- `POST`: элемент — `{a, b, kind?, vantage?}` (первый по rank путь, как в `GET /v1/routes`) или `{route_id}`; лишние поля — `422`. Защита анонимного `POST` (§5.3): заголовок `Origin` не из `NETSCOPE_APP_ORIGINS` или `Sec-Fetch-Site: cross-site` — `403 CSRF_FAILED`; без `Origin` (не браузер) запрос принимается. Ответ `Cache-Control: no-store`.
- `m.`-идентификаторы — `401 AUTH_REQUIRED` (сессий в 1a нет). URL длиннее 2 КБ — `414 URI_TOO_LONG`; на dev-данных `route_id` — 124–134 символа, 8 идентификаторов ≈ 1,1 КБ.
- Роутер `compare` подключается раньше `/v1/routes/{route_id}`: иначе путь `compare` совпал бы с `route_id`.

### 11.10. `POST /v1/measurements`

| | |
|---|---|
| Назначение | Асинхронное измерение MTR через Globalping; ответ `202` + `Location` |
| Заголовки | `Idempotency-Key` (обязателен, S5-54), `X-CSRF-Token` (сессия), `Content-Type: application/json` |
| Тело | см. ниже |
| Источник | Платформа сама пакеты не шлёт. `worker-measure` через egress-proxy вызывает Globalping API v1; ключи провайдера только в этой роли |
| Кеш | `no-store` |
| Лимиты | Вес 20; квоты Free (раздел 7.3); лимиты на цель; бюджет провайдера; p95 приёма ≤ 300 мс — включает вызов Turnstile `siteverify` (внешний, через egress-proxy); разбивку бюджета ведёт [16](16-performance-and-capacity.md) §3.1. PTR в синхронном приёме не запрашивается (S6-20) |
| Ошибки | `401 AUTH_REQUIRED`, `403 CSRF_FAILED/TURNSTILE_FAILED/POLICY_DENIED/TARGET_OPTED_OUT` (`TURNSTILE_FAILED` — только при отрицательном ответе `siteverify`), `422` (`TARGET_NOT_IN_RIB`, `NO_PROBE_WITHIN_LEVEL`, `LEVEL_REQUIRES_EXPLICIT_CHOICE`, `ENDPOINT_NEEDS_NETWORK_CHOICE`, `VALIDATION_ERROR`, `IDEMPOTENCY_KEY_REUSED`), `429 QUOTA_EXHAUSTED/RATE_LIMITED/TARGET_RATE_LIMITED`, `503 PROVIDER_BUDGET_EXHAUSTED/PROVIDER_UNAVAILABLE`, `503 SERVICE_UNAVAILABLE` + `Retry-After` (если `siteverify` недоступен или не ответил за таймаут — fail-closed, [11](11-security.md) §6.4), `503 SERVICE_READ_ONLY`, `503 DATA_REBUILDING` (при `prefix_origin` старше 24 ч) |
| Фаза | 1b |

```json
{
  "source": {"type": "asn", "asn": 64500},
  "destination": {"ip": "198.51.100.7"},
  "preset": "mtr_default",
  "probes": {"count": 3, "max_level": "L3", "explicit_regional_sample": false},
  "consent": {
    "text_version": "2026-12-01",
    "public_at_provider": true,
    "visible_to_netscope_users": true
  },
  "turnstile_token": "0.AbC…"
}
```

Поля:
- `source` — `{"type": "asn"|"ip"|"prefix", …}` или `{"type": "city", "city_id": "gn_…", "network": {"asn": …}?}`. Город без сети допустим только как A для измерения: уровень L4, потолок Low, нужен `probes.explicit_regional_sample: true`, иначе `422 LEVEL_REQUIRES_EXPLICIT_CHOICE` (FR-5). Для L4–L5 клиент показывает подпись «региональная выборка».
- `destination.ip` — **только IP-литерал** (D-11). Hostname, prefix, ASN, город — отклоняются `422 VALIDATION_ERROR` с `links.resolve`: клиент сначала зовёт `GET /v1/endpoints/resolve?purpose=measured&role=b` (раздел 11.2) и передаёт полученный `effective.ip`. Это снимает расхождение между ADF §4.2 («IP-литерал») и §5.3 («если B — prefix или ASN, сервер сам выбирает один адрес») — раздел 16 №9.
- `preset` — единственное значение `mtr_default` (MTR, `packets` 5–10); отдельный ping — только внутри политики провайдера, если последний hop недостижим. Типы `http`, `dns` и произвольные параметры не принимаются.
- `probes.count` ≤ 3 (клиент не может поднять). `max_level` по умолчанию `L3`; L4–L5 — только с `explicit_regional_sample: true`.
- `consent` — **обязательно** (явное согласие, пишется в audit и `consent_record`): запрос и результат публичны у провайдера и не могут быть удалены нами; результат виден другим пользователям NetScope (FR-12; формулировка — [11](11-security.md)). Нет `true` в обоих полях → `422 VALIDATION_ERROR`. `text_version` связывает согласие с редакцией текста.
- `turnstile_token` — обязателен; ошибка → `403 TURNSTILE_FAILED` (Turnstile на запуске, ADF §8.3).

**Порядок ворот TargetPolicy (S6-21, ADF §5.5; все в enforce).** 0 допуск → 1 канонизация → 2 deny-list IANA (не `is_private`, CVE-2024-4032 `[V]`; allowlist IPv6 `2000::/3`) → 3 цель в RIB (по logical `prefix_origin`, работает при `DATA_REBUILDING`; `prefix_origin` старше 24 ч — fail-closed, `503 DATA_REBUILDING`; S5-62) → 4 opt-out → 5 «похожий на абонентский» (только для непроверенных; `403 POLICY_DENIED`) → 6 квоты → 7 sweep-эвристики (shadow 2–4 недели; в enforce — `403 POLICY_DENIED` без `Retry-After`) → 8 кеш → 9 лимиты на цель (`429 TARGET_RATE_LIMITED` + `Retry-After`) → 10 бюджет и admission. Кеш стоит до лимитов цели: попадание не вызывает провайдера и не расходует глобальный лимит цели (но считается в уникальных целях пользователя). Лимиты цели считают только обращения к провайдеру. `worker-measure` повторяет ворота 1–5.

**Ворота 5 (S6-20, S5-76).** «Непроверенный пользователь» — аккаунт в карантине (24–72 ч). «Похожий на абонентский» без PTR (DNS в синхронном приёме нет): origin AS — stub по `as_adjacency` (в `as_adjacency` нет downstream) **и** префикс вне инфраструктурных диапазонов (LAN IXP из IX-F, курируемые цели, E3 — если SP-01 разрешит) → `403 POLICY_DENIED`. Два индексных запроса, бюджет приёма 16 не меняется. Признак stub-AS — [06](06-database-design.md). Калибровка — shadow в закрытой бете `measured`. Модуль TargetPolicy один для `resolve` и POST.

Отказ при приёме — синхронный Problem (403/422/429); никакого ресурса не создаётся, `audit_event` пишется всегда. Статус `rejected` ставится только после приёма (раздел 11.11).

В **одной транзакции** psycopg: резерв MC (`reserve`), запись `measurement`, defer задачи procrastinate (FR-8: проверка в SP-03). Затем `202`.

```
HTTP/1.1 202 Accepted
Location: /v1/measurements/msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM
Cache-Control: private, no-store
Retry-After: 2
```

```json
{
  "data": {
    "id": "msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM",
    "status": "queued",
    "created_at": "2026-12-15T10:19:02Z",
    "queue": {"position": 3, "estimated_wait_s": 40, "ttl_s": 90},
    "preset": "mtr_default",
    "probes_requested": 3,
    "served_from_cache": false
  },
  "meta": { },
  "links": {"self": "/v1/measurements/msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM",
            "events": "/v1/measurements/msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM/events",
            "hide": "/v1/measurements/msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM/hide"}
}
```

- **SLO и очередь (S6-27).** p95 от `202` до терминального статуса ≤ 2 мин: очередь ≤ 60 с (гистограмма `measurement_queue_wait_seconds`), тест ≤ 40 с, обработка ≤ 20 с. Лимитер — сглаживающий GCRA 350 тестов/ч, пачка ≤ 30 `[E]`. `estimated_wait_s` — оценка по очереди; при оценке ожидания > 60 с admission control отвечает `503 PROVIDER_BUDGET_EXHAUSTED` + `Retry-After`; `ttl_s` — TTL в очереди 90 с.
- **Кеш результата.** Ключ — точный каноничный IP + пресет + селектор probes; TTL 15–60 мин; старше 30 мин — показывается с возрастом. Для opt-out не отдаётся. Если есть свежий результат, **для которого есть согласие «видно другим пользователям»**, то ответ — `200 OK` с `status: finished`, `served_from_cache: true`, `result_age_s` и без вызова провайдера и без MC. Попадание в кеш не вызывает провайдера и не тратит MC, но считается в лимите «≤ 5 уникальных целей в сутки» (S5-57). Списание суточного лимита измерений (≤ 10) при попадании в кеш в ADF не определено (раздел 15 №6).
- Квоты и ledger: двухфазный `reserve → settle/refund`, идемпотентный по `Idempotency-Key` и `measurement_id`.
- Только аутентифицированные; анонимы получают `401`.
- Сообщение пользователю о публичности: результат Globalping публичен у провайдера (ToS §3), ссылка живёт ≈ 6 мес. `[V]` — `links.provider_result` в результате, подпись «первоисточник, хранится ограниченно».

### 11.11. `GET /v1/measurements/{id}`, `GET …/events`, `POST …/hide`

**`GET /v1/measurements/{id}`** (polling-fallback и итоговый результат)

| | |
|---|---|
| Назначение | Статус, прогресс и результат |
| Источник | `measurements.measurement`, `measurement_event`, `measurement_hop`, `geo.hop_geo` ([06](06-database-design.md) §9–10) |
| Доступ | Результаты `measured` видят вошедшие пользователи. Чужое измерение, недоступное по правилам видимости, и неизвестный id дают одинаковый `404 NOT_FOUND` (SEC-15). Анонимам — `401 AUTH_REQUIRED`, кроме измерений курируемых целей (≈ 20–50 общеизвестных целей `[E]`, список ведёт product; запускают вошедшие с согласием, системных измерений в MVP нет; S5-57) |
| Кеш | `private, no-store` |
| Лимиты | Вес 1. Рекомендованный интервал polling — 2–3 с `[E]`, `Retry-After` в ответе; на mobile по умолчанию polling |
| Фаза | 1b |

Статусы: `queued → running → partial → finished | failed | expired | rejected` (рис. ниже).

- `rejected` ставится только **после** приёма: повторная проверка перед отправкой (opt-out добавлен, абонентская цель, лимит на цель), kill-switch или отказ провайдера. Отказ при приёме (политика целей, opt-out, квота, лимит на цель) — синхронный Problem без ресурса (403/422/429) (S5-56).
- `expired` — TTL в очереди 90 с истёк, MC возвращены.
- `failed` — ошибка провайдера или таймаут; `reason_code` (`PROVIDER_UNAVAILABLE`, `PROVIDER_BUDGET_EXHAUSTED`), MC возвращены (`refund`).
- `partial` — часть probes ответила; `data.route` содержит готовые пути.

```mermaid
stateDiagram-v2
    [*] --> queued: POST 202
    queued --> running: provider accepted
    queued --> expired: TTL 90 s
    queued --> rejected: recheck at dispatch
    queued --> failed: provider unavailable
    running --> partial: part of probes done
    running --> finished: all probes done
    running --> failed: provider error
    partial --> finished: rest done
    partial --> failed: timeout
    finished --> [*]
    failed --> [*]
    expired --> [*]
    rejected --> [*]
```

Диаграмма сохранена в [`diagrams/api-measurement-lifecycle.mmd`](diagrams/api-measurement-lifecycle.mmd). Каждый переход пишется в `measurement_event` и сопровождается `NOTIFY` (D-04).

```json
{
  "data": {
    "id": "msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM",
    "status": "finished",
    "created_at": "2026-12-15T10:19:02Z",
    "finished_at": "2026-12-15T10:20:11Z",
    "served_from_cache": false,
    "result_age_s": 0,
    "reason_code": null,
    "routes": [ { "kind": "measured", "route_id": "m.msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM.0" } ],
    "links_provider": {"label": "primary_source_stored_about_6_months", "url": "https://www.globalping.io/…"}
  },
  "meta": { },
  "links": {"self": "/v1/measurements/msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM"}
}
```

`data.routes[]` — полные объекты `measured` (раздел 9.4) для каждого probe (до 3); `route_id` = `m.<measurement_id>.<result_index>`; в примере сокращены. Лимит отрисовки 8/5 считается по нарисованным линиям (`route_id`): измерение с 3 probes занимает до 3 линий; результаты сверх лимита остаются свёрнутыми в панели (S5-67). `ui_state` snapshot'а ≤ 8 КБ `[E]`. Ссылка на первоисточник Globalping — в `links_provider` (URL иллюстративный).

**`GET /v1/measurements/{id}/events`** — SSE

| | |
|---|---|
| Заголовки ответа | `Content-Type: text/event-stream`, `Cache-Control: no-store`, `X-Accel-Buffering: no` |
| События | `status` (каждый переход: `{status, position?, probes_done}`), `progress` (число готовых probes), `result` (`{"links": {"self": …}}` — полный результат читается `GET`'ом, не в SSE), `end` (терминальный статус; клиент не переподключается), комментарий-heartbeat `: ping` |
| `id:` | монотонный `measurement_event.id`; `retry: 3000` |
| Возобновление | `Last-Event-ID` — replay из `measurement_event` по `id > Last-Event-ID`. Источник истины — БД; `NOTIFY` лишь будит `[V]` (FastAPI читает заголовок как параметр, а replay пишется самостоятельно: https://fastapi.tiangolo.com/tutorial/server-sent-events/) |
| Параметры потока | heartbeat 15–20 с; максимальная жизнь 5 мин, затем reconnect по `Last-Event-ID`; ≤ 3 потока на пользователя, лимит на IP; один listener на процесс; на mobile — polling |
| Фаза | 1b (ступень 3 лестницы сокращений может снять SSE — останется polling) |

Реализация: `fastapi.sse.EventSourceResponse` с FastAPI 0.135.0 (keep-alive ping 15 с) `[V]`.

```
id: 1041
event: status
data: {"status":"running","probes_done":0}

id: 1042
event: progress
data: {"probes_done":2,"probes_total":3}

: ping

id: 1044
event: end
data: {"status":"finished"}
```

**`POST /v1/measurements/{id}/hide`**

| | |
|---|---|
| Назначение | «Скрыть у нас» вместо `DELETE` (SECURITY-2): убирает результат из показа и кеша NetScope |
| Тело | пустое (`{}`); `X-CSRF-Token`; `Idempotency-Key` не требуется (S5-54) |
| Ответ | `200` `{"data": {"id": …, "hidden_at": …, "note": "provider_copy_not_deleted"}}`; повтор — тот же ответ |
| Ограничение | Копия у провайдера не удаляется и публична (ToS Globalping §3 `[V]`); в OpenAPI и в UI это написано явно |
| Ошибки | `404 NOT_FOUND` (чужое или неизвестное измерение; `hide` как отзыв согласия «виден другим» — S6-23), `409 STATE_CONFLICT` (измерение ещё не завершено — сначала дождаться или дождаться `expired`) `[E]`. `Idempotency-Key` не требуется |
| Фаза | 1b |

После `hide`: результат не отдаётся из кеша другим пользователям; snapshot'ы с этим измерением помечаются; запись в audit.

### 11.12. Snapshots

**`POST /v1/snapshots`**

| | |
|---|---|
| Назначение | Permalink: самодостаточный иммутабельный снимок маршрутов, `compare` и состояния отображения; OG-карточка (текстовая — в 1a) |
| Тело | `{"routes": [<spec или {"route_id"}>…] , "compare": true\|false, "ui_state": {…}}`. `ui_state` — **строгая схема** (не непрозрачный объект клиента): ключи URL-состояния [09](09-frontend-map-architecture.md) §4.2 (`a…a8`, `b…b8`, `kinds…`, `vantage…`, `m2…`, `c`, `off`, `sel`, `l`, `f`, камера), типы и длины как в Zod-схеме 09, `additionalProperties: false`; без URL, HTML и свободных строк; ≤ 8 КБ `[E]` (S5-67). Сервер валидирует при записи (`422 VALIDATION_ERROR`), SPA — при чтении. Схема публикуется в OpenAPI (`components.schemas.UiState`). Измерения — только свои (`{"measurement_id": …}`) |
| Ответ | `201 Created` + `Location: /v1/snapshots/{snap_id}`; тело: `{"data": {"snap_id", "created_at", "dataset_version", "url": "/s/{snap_id}"}}`; `url` — маршрут SPA. Дедупликация: тот же канонический набор маршрутов, `release_id` и `ui_state` → `200` с существующим `snap_id` |
| Источник | Сервер вычисляет и **сохраняет сериализованный снимок** на момент создания: закрепляет `release_id`; пишет `artifact_lineage` и `source_set` значений. `route_snapshot.author_user_id` (nullable) заполняется для вошедших (1b, S6-22) |
| Лимиты | Вес 10; **аноним ≤ 20 snapshot'ов в сутки на HMAC-псевдоним IP, вошедший ≤ 100 в сутки `[E]`** (калибровка в shadow); превышение — `429 RATE_LIMITED` + `Retry-After`; алерт на рост `route_snapshot` выше ≈ 1 ГБ в сутки `[E]`; потолок тела 32 КБ `[E]`; `snap_id` ≥ 128 бит; неиспользуемые живут 12 мес. `[E]`; `Idempotency-Key` необязателен (S6-17) |
| Ошибки | `422`, `404 NOT_FOUND` (чужое или недоступное измерение), `429 RATE_LIMITED` |
| Фаза | 1a |

Snapshot с `measured` **некурируемой цели** создаёт только вошедший пользователь (S6-22). Анонимные snapshot'ы содержат только публичные данные.

**`GET /v1/snapshots/{snap_id}`**

| | |
|---|---|
| Ответ | Сохранённый `RouteSet` или `compare` + `ui_state` + `og: {title, description}` (текст OG-карточки, лицензионно проверенный) + `snapshot: {created_at, dataset_version, current_dataset_version, stale: bool}`. Если у анонима часть `measured` некурируемой цели скрыта — на её месте заглушка («видно после входа»); поле `data.omitted: [{"kind": "measured", "reason": "login_required"}]` (аддитивно, имя `[E]`) |
| Кеш | **Snapshot без measured некурируемых целей:** `Cache-Control: public, max-age=300` + `Cloudflare-CDN-Cache-Control: max-age=3600, stale-if-error=14400` + ETag (`snap_id`, `policy_epoch`) (S5-51). **Snapshot с measured некурируемых целей** (их видят только вошедшие, S5-57, S6-22): `Cache-Control: private, no-store`, без CDN-заголовков (T-07-01), иначе CDN отдал бы анониму измерение, закешированное по запросу вошедшего |
| Лимиты | Вес 1 |
| Ошибки | `404` (нет id, скрыт автором или все данные скрыты лицензией) |
| Фаза | 1a |

- Иммутабельно **содержимое** (закреплённый `release_id`), а не срок жизни в CDN. **Политика применяется при каждом чтении:** поля отозванных источников → `null` + `SOURCE_NOT_DISPLAYABLE`. При отзыве — purge URL по `artifact_lineage` ([06](06-database-design.md): `artifact_lineage` snapshot'ов — источник списка URL).
- При создании и чтении `measured` проверяется согласие `visible_to_netscope_users`. Видимость (S5-57): результаты `measured` видят вошедшие; анонимы — только измерения курируемых целей; в snapshot с некурируемой целью аноним видит маршрут без `measured`-части.
- OG-миниатюры — Phase 1.5; в 1a — текстовая OG-карточка (`og.title`, `og.description` строит сервер по снимку). Атрибуция впечатывается в изображение по `source_set` снимка (включая OSM, RIS, DB-IP) и не отключается — по правилу PNG-экспорта (раздел 8.3, INFRA-8).

**`POST /v1/snapshots/{snap_id}/hide`** (1b, S6-22)

| | |
|---|---|
| Назначение | Скрыть свой snapshot |
| Доступ | Только автор (`route_snapshot.author_user_id`); скрытый snapshot → `404`. Скрытие по жалобе — администратор через `abuse@` |
| Тело, ключ | пустое `{}`; `X-CSRF-Token`; `Idempotency-Key` не требуется |
| Ошибки | `401 AUTH_REQUIRED`, `404 NOT_FOUND` (не автор или нет id), `403 FORBIDDEN` не используется для неавтора: существование не раскрывается |

Удаление аккаунта удаляет его snapshot'ы (раздел 11.13).

### 11.13. Me и Auth

| | |
|---|---|
| Источник | `identity.app_user`, `session`, `consent_record`, `quota` ([06](06-database-design.md) §12) |

| Эндпоинт | Ответ |
|---|---|
| `GET /v1/me` | `{"authenticated": bool, "user": {id, display_name, provider, created_at, state: "active"\|"quarantine", quarantine_until}\|null, "csrf_token": "…"\|null, "consents": [{text_version, accepted_at}], "sessions": [{id, created_at, last_seen_at, current: bool}]}`; для анонима — `authenticated: false`, `user: null`, `csrf_token: null` (токен нужен только запросам с сессионной cookie, раздел 5.3). `sessions[]` — без IP |
| `GET /v1/me/quota` | `{"data": {"limits": [{"name": "measurements_active", "limit": 2, "used": 0}, {"name": "measurements_per_day", "limit": 10, "used": 3, "reset_at": "…"}, {"name": "unique_targets_per_day", "limit": 5, "used": 2, "reset_at": "…"}, {"name": "probes_per_measurement", "limit": 3}], "quarantine": null}}`; значения — старт `[E]` |
| `GET /v1/me/measurements` | «Мои измерения» (1b, S5-57): курсорный список, `private, no-store`; за срок связи «пользователь — измерение» (≤ 12 мес. `[E]`, S5-74); нужен и для DSAR. Элементы — `{id, status, created_at, target, probes_requested, hidden}` без идентификаторов аккаунта |
| `DELETE /v1/me` | Удаление аккаунта (S6-23): требует свежего входа (≤ 10 мин `[E]`, иначе `403 REAUTH_REQUIRED`); каскад — 11 §12.2 п. 4: удаляются snapshot'ы автора (S6-22), связь с измерениями обнуляется сразу (скрытые измерения остаются скрытыми); `204` |
| `/auth/login`, `/auth/callback`, `/auth/logout` | раздел 5.2; `POST /auth/logout` с `scope=all` завершает все сессии |

Самообслуживание 1b — минимум (S6-23): `sessions[]`, выход везде, `DELETE /v1/me`, `GET /v1/me/measurements`, `hide` как отзыв согласия «виден другим». Экспорт данных и прочие запросы — вручную через `privacy@` ≤ 30 сут. `[E]`. Отклонены для MVP: `/v1/me/export`, API отзыва согласий, отзыв отдельной сессии. Бессрочная сводка измерения не содержит `user_id` и других идентификаторов аккаунта; в публичных ответах `user_id` нет.

`GET /v1/me` для анонима возвращает `200`, а не `401` (**уточнение Stage 5**): SPA вызывает его при загрузке (1b), `401` засоряет консоль и мониторинг. Клиент по `authenticated` выбирает «Войти, чтобы измерить» или «Измерить» (S5-48). `Cache-Control: private, no-store`. Фаза 1b.

### 11.14. Sources: `GET /v1/sources`, `GET /v1/sources/{id}`

| | |
|---|---|
| Назначение | Версии, свежесть, лицензии, атрибуция источников (страница «Источники и атрибуция») |
| Источник | `data_source`, `dataset_version` (версия одного источника), `license_profile` ([06](06-database-design.md)) |
| Кеш | публичный GET, CDN 300 с + ETag |
| Лимиты | Вес 1; курсорная пагинация |
| Фаза | 1a |

```json
{
  "data": [
    {"id": "ris", "name": "RIPE RIS", "status": "active", "dataset_version": "dv_2026121508",
     "data_as_of": "2026-12-15T08:00:00Z", "update_cadence": "8h",
     "license": {"code": "RIPE-NCC-TOS", "url": "https://www.ripe.net/…", "share_alike": false, "cite_required": true},
     "attribution": {"text": "Data: RIPE NCC RIS", "url": "https://ris.ripe.net/"}},
    {"id": "peeringdb", "status": "not_displayed"}
  ],
  "meta": { }, "links": {"next": null}
}
```

Источник `none`/`internal` отдаётся **только** со статусом `not_displayed` без деталей (R2-6). `status` ∈ `active`, `degraded` (свежесть хуже порога), `revoked`, `not_displayed`. Значения `update_cadence` в примере — частоты NetScope (RIB-вид не реже 8 ч).

**Реализация (шаг 1.2, срез 4, 2026-12-16).** Отличия от примера выше — уточнения, контракт не сужается:

- `id` — коды реестра `sources.data_source`: `ripe_ris`, `routeviews`, `iptoasn`, `dbip_lite`, `natural_earth` (подложка до конвейера тайлов), производные `netscope_rib` и `netscope_topology`. Порядок — порядок реестра в коде.
- Дополнительные поля: `kind` (`external` | `derived`), `used_for` (для чего набор используется, английский), `collectors[]` (коллекторы, чьи дампы входят в текущий выпуск), `derived_from[]` (предки производного набора), `license.name`.
- `dataset_version` — метка версии набора в работе (строка, не `release_id`): у дампов коллекторов — файл самого старого дампа текущего выпуска (`bview.20261215.1600.gz`), у справочников — последняя опубликованная версия; `null` — версии нет или набор статичен. `data_as_of` производного набора — самый старый из его входов, а не время сборки.
- `update_cadence` — `<число>h` или `<число>mo`; `null` — набор статичен. Пороги `degraded` `[E]`: RIS, RouteViews, RIB-вид — 10 ч (staleness ≤ 10 ч, 08 §5.1); топология — 30 ч при цикле 24 ч; iptoasn — 48 ч при цикле 24 ч; DB-IP Lite — 45 сут при ежемесячном выпуске. Набор без загруженной версии — `degraded`. `revoked` — `data_source.status` ∈ {`suspended`, `withdrawn`}. Частоты справочников — целевые: пока worker обновлений не включён (шаг 1), они честно показываются как `degraded`.
- Список — по §3.3: `data` — массив, `meta.page`, `links.next`. `meta.sources[]` и `meta.attribution[]` пусты: атрибуция — в самих элементах.
- `ETag` считается по содержимому ответа, а не по `release_id` (§6.1): справочники подменяются без нового выпуска данных, статус свежести зависит от времени.

### 11.15. `POST /v1/opt-out-requests`

| | |
|---|---|
| Назначение | Заявка владельца цели на исключение из измерений (opt-out) |
| Источник | `measurements.opt_out_request`, `opt_out` ([06](06-database-design.md) §9.5); ручная проверка |
| Тело | `{"target": {"type": "ip"\|"prefix"\|"asn", "value": "…"}, "contact_email": "…", "message": "…", "turnstile_token": "…"}` |
| Ответ | `202 Accepted`, `{"data": {"id": "opt_…", "status": "received"}}`; ручная проверка (подтверждение владения — процесс [11](11-security.md)) |
| Лимиты | Вес 20; Turnstile обязателен; лимит на IP; `Idempotency-Key` обязателен (S5-54) |
| Кеш | `no-store` |
| Ошибки | `422`, `403 TURNSTILE_FAILED` |
| Фаза | 1b |

После одобрения цель попадает в opt-out: `POST /v1/measurements` → `403 TARGET_OPTED_OUT`; кеш результата для неё не отдаётся. Статус заявки публично не запрашивается (контакт — `abuse@`).

### 11.16. Служебные

| Путь | Назначение | Правила |
|---|---|---|
| `GET /healthz` | Liveness процесса | Без зависимостей; **наружу не маршрутизируется** |
| `GET /readyz` | Готовность: **БД**. Не проверяет RIB-вид (R2-4, FR-13) | `200`/`503`; минимальный JSON без внутренних деталей; наружу через Cloudflare; ограничен слоем L0 |
| `GET /health/data` | Свежесть данных: возраст текущего RIB-вида (порог staleness ≤ 10 ч в 95% времени), наличие версии | Для внешнего пробника и алертов; минимальный JSON `{"status": "ok"\|"stale"\|"rebuilding"}` без внутренних деталей (возраст и версии — в метриках); наружу через Cloudflare; ограничен слоем L0 |
| `GET /metrics` | Prometheus/OTel; **внутренний**, в лейблах нет `user_id`, IP, `asn`, `prefix` | Только сеть `internal`; наружу не маршрутизируется |
| Admin kill-switch, флаг read-only | Включить/выключить провайдера, лимиты; режим read-only (изменяющие запросы — `503 SERVICE_READ_ONLY`) | Внутренний; Cloudflare Access или сеть `internal`; пишет `audit_event`; наружу не маршрутизируется |

Эти пути не входят в публичную схему OpenAPI (`include_in_schema=False`); `/readyz` и `/health/data` доступны внешнему uptime-пробнику (D-16) — правило маршрутизации раздела 5.4 (ровно четыре пути на origin; S5-52).

### 11.17. Phase 2 и 3 (зарезервированы, в `/v1` не активны)

| Путь | Метод и параметры | Источник | Кеш | Ограничения (ADF §4.2) |
|---|---|---|---|---|
| `GET /v1/asns/{asn}/history`, `/v1/prefixes/{network}/{length}/history`, `/v1/events/stream` | `at`/окно, курсор; SSE | BC7: `prefix_origin`, `as_adjacency`, `path_epoch` | CDN 300 (SSE — `no-store`) | История, time slider, SSE событий; Phase 2 |
| `GET /v1/map/objects?bbox=&z=` | `bbox`, `z`, курсор | PostGIS, слои A | CDN 60 | `z ≥ 5`; площадь bbox; ≤ 500 mobile / ≤ 2 000 desktop с курсором; без слоёв B/C |
| `GET /v1/network/topology`, `GET /v1/routes/alternatives` | `a`, `b`, `k` | граф CSR, `logical_inferred` | CDN 60 | `logical_inferred` top-k; потолок Low |
| `/v1/projects`, `/v1/shares`, `/v1/api-keys`, `/v1/usage`, `POST /v1/analysis/dependency` | CRUD, ключ | таблицы Phase 3 | `private, no-store` | Phase 3; после лицензионного гейта и ADR (план, подписка, платёжный провайдер — S5-72); зависимость — «наблюдаемая зависимость и концентрация путей», не «точки отказа» |

**История и ТЗ §1 E.** Появление новых AS — по `routing.autonomous_system.first_seen`; сравнение инфраструктуры за разные периоды — запрос двух моментов `at` по интервалам `prefix_origin`, `as_adjacency` ([06](06-database-design.md) §13.2). «История доступности узлов» в `/v1` не обещается: покрытие или отклонение от ТЗ фиксируют [08](08-network-routing-engine.md) и [12](12-mvp-roadmap.md).

До включения возвращают `404`; в публичной схеме отсутствуют.

---

## 12. Сценарии end-to-end

### 12.1. Поиск → объект → маршрут A→B → измерение → сравнение

Диаграмма: [`diagrams/api-scenario-search-to-compare.mmd`](diagrams/api-scenario-search-to-compare.mmd).

```mermaid
sequenceDiagram
    participant U as Браузер (SPA)
    participant E as Cloudflare (CDN, WAF)
    participant A as api (FastAPI)
    participant P as PostgreSQL
    participant W as worker-measure
    participant G as Globalping

    Note over U,A: все вызовы идут через Cloudflare (E) и Tunnel
    U->>E: GET /v1/search?q=AS64500
    E->>A: cache MISS
    A->>P: pg_trgm, LPM
    A-->>E: 200 results, CDN-TTL 60, ETag
    E-->>U: 200 results
    U->>E: GET /v1/asns/64500
    E-->>U: 200 card, HIT
    U->>E: GET /v1/endpoints/resolve?q=AS64500&role=a
    E->>A: MISS
    A-->>E: 200 resolved
    E-->>U: 200 resolved
    U->>E: GET /v1/routes?a=AS64500&b=198.51.100.7&kinds=logical_observed
    E->>A: MISS
    A->>P: pin release_id, LPM, rib_view_vN
    A-->>E: 200 RouteSet, route_id, ETag
    E-->>U: 200 RouteSet
    U->>E: POST /v1/measurements, Idempotency-Key, consent
    E->>A: no cache
    A->>P: TargetPolicy, reserve MC, measurement, defer in one tx
    A-->>E: 202 Accepted, Location
    E-->>U: 202 Accepted
    U->>E: GET /v1/measurements/id/events
    E->>A: SSE, no cache
    W->>G: create MTR via egress-proxy
    G-->>W: results
    W->>P: measurement_event, NOTIFY
    A-->>U: SSE status finished
    U->>E: GET /v1/measurements/id
    E->>A: private, no-store
    A-->>U: 200 measured route, geo_projection
    U->>E: GET /v1/routes/compare?ids=r1.x,m.msr_y.0
    E->>A: private, no-store because of m.-id
    A-->>U: 200 compare, projections, shared, alignment
    U->>E: POST /v1/snapshots
    E->>A: no cache
    A-->>U: 201 snap_id
```

| № | Вызов | Что происходит | Что видит пользователь |
|---|---|---|---|
| 1 | `GET /v1/search?q=AS64500` | Триграммы, LPM; CDN-кеш | Подсказки «AS64500 Example Access» |
| 2 | `GET /v1/asns/64500` | Карточка из `as_adjacency`, iptoasn | Карточка AS; ссылка «маршрут отсюда» |
| 3 | `GET /v1/endpoints/resolve?q=AS64500&role=a` и для B (`198.51.100.7`) | LPM; hostname — DNS через egress-proxy | A и B подтверждены; для города — выбор сети |
| 4 | `GET /v1/routes?a=AS64500&b=198.51.100.7` | Один `release_id` на запрос; S0–S4; ≤ 500 мс p95 | Логический путь «схема, не география»; уровни, баннер подстановки при S2–S4; цель — первый маршрут ≤ 60 с (продуктовая метрика) |
| 5 | `GET /v1/routes` с `kinds=logical_observed,measured` | `measured` — `unavailable(MEASUREMENT_NOT_REQUESTED)` + `links.measure` (ответ одинаков для всех; `ready` — только для курируемых целей) | По состоянию входа (`GET /v1/me`): «Измерить» или «Войти, чтобы измерить» |
| 6 | `POST /v1/measurements` | Ворота TargetPolicy, квоты, резерв и defer в одной транзакции; `202` | Очередь, позиция; согласие подтверждено |
| 7 | `GET …/events` (SSE; mobile — polling `GET …/{id}`) | `worker-measure` → Globalping через egress-proxy; события → `NOTIFY` | Статус и прогресс |
| 8 | `GET /v1/measurements/{id}` | Нормализация: IP→AS (IX-F → `prefix_origin` → iptoasn), `geo_projection` по профилю MVP | Измеренный путь; диски `rtt_bound`, подписи IXP |
| 9 | `GET /v1/routes/compare?ids=…` или `POST` (с `m.`-id — только вошедшим, `private, no-store`) | Проекция на AS; выравнивание; `observed_window` | Таблица и карта; предупреждение `TIME_WINDOW_MISMATCH`, если окно > 6 ч (одного `kind`) или > 16 ч (логический ↔ измеренный) |
| 10 | `POST /v1/snapshots` | Сохранение снимка, закрепление версии | Ссылка `/s/{snap_id}`; OG |

Особые случаи сценария:
- анонимный пользователь доходит до шага 4 без входа (первый успех без аккаунта: кешированные измерения курируемых целей); на шаге 5 клиент показывает «Войти, чтобы измерить» (вход — OIDC/OAuth, возврат по `state`);
- при `DATA_REBUILDING` на шаге 4 — `503` с `Retry-After`; интерфейс показывает «данные обновляются», карточки и поиск работают;
- `POLICY_DENIED`, `QUOTA_EXHAUSTED`, `TARGET_RATE_LIMITED`, `NO_PROBE_WITHIN_LEVEL` на шаге 6 приходят синхронно как Problem; клиент выбирает текст по `code`;
- сеть A неизвестна (город) → `ENDPOINT_NEEDS_NETWORK_CHOICE` на шаге 3; для измерения — явный выбор L4 с подписью «региональная выборка».

### 12.2. Обновление данных

Диаграмма: [`diagrams/api-scenario-data-update.mmd`](diagrams/api-scenario-data-update.mmd).

```mermaid
sequenceDiagram
    participant I as worker-ingest
    participant P as PostgreSQL
    participant A as api (N процессов)
    participant T as Tiles pipeline, R2
    participant C as Cloudflare
    participant U as Клиент

    I->>P: COPY into rib_view_v(N+1)
    I->>P: indexes, ANALYZE, validation
    I->>P: switch current_rib_version, write data_release
    P-->>A: NOTIFY
    A->>A: reload CSR graph only if graph_version changed
    Note over A: old release lives at least 10 min
    I->>T: build changed PMTiles classes
    T->>T: write manifest/version.json, overwrite current.json
    U->>C: GET current.json (every 60 s)
    C->>T: revalidate, If-None-Match
    T-->>U: 200 new manifest or 304
    U->>C: GET /v1/routes/old r1-id
    C->>A: MISS
    A-->>U: 200 recomputed, new route_id, meta.superseded_route_id
    U->>C: GET /v1/routes?a=..&b=..
    C->>A: MISS
    A-->>U: 200 new route_id, new meta.dataset_version
```

Что меняется для клиента:
1. RIB-вид обновляется не реже раза в 8 ч (RIS `bview` — 8 ч); свежесть ≤ 10 ч в 95% времени; процесс `api` реагирует на `NOTIFY` или таймер 30 с (BACKEND-11). Публикация создаёт выпуск `data_release` (S5-33); граф в `api` перезагружается только при смене `graph_version`.
2. **Внутри запроса версия не меняется:** сервер фиксирует `release_id` при входе. Предыдущий выпуск живёт ≥ 10 мин.
3. Новый `release_id` меняет `meta.dataset_version`, ETag и `route_id` логических элементов. CDN-копии устаревают за `max-age` + SWR (≤ 360 с).
4. `GET /v1/routes/{old_id}` после удаления выпуска: расчёт идёт на текущем выпуске, ответ возвращает новый `route_id` и `meta.superseded_route_id` (S5-47). Долгоживущая ссылка — snapshot.
5. Манифест слоёв обновляется связанно с новыми PMTiles (D-08): шаг публикации BC8 пишет `manifest/<version>.json` и перезаписывает `current.json`; SPA читает `current.json` через CDN раз в 60 с и пересоздаёт source только при смене `version`; `/v1/map/layers` SPA не вызывает.
6. Если версии нет (после сбоя или restore UNLOGGED-таблиц; `current_rib_version` — UNLOGGED-singleton) — `DATA_REBUILDING`; `/readyz` остаётся `200`, `/health/data` — `rebuilding`; пересборка из MRT-кеша (≤ 72 ч) или свежей загрузки. `worker-ingest` при старте и раз в 10 мин сверяет реестр `rib_version` (`published` без данных → `lost` + пересборка). TargetPolicy и IP→AS hop'ов работают по `prefix_origin` и при `DATA_REBUILDING`; при `prefix_origin` старше 24 ч — fail-closed `503 DATA_REBUILDING` (S5-62).
7. Публичных push-событий о смене данных в MVP нет (`events/stream` — Phase 2).

### 12.3. Отзыв источника

Диаграмма: [`diagrams/api-scenario-source-revocation.mmd`](diagrams/api-scenario-source-revocation.mmd).

```mermaid
sequenceDiagram
    participant O as Оператор или license watch
    participant P as PostgreSQL (license_grant)
    participant A as api (сериализаторы)
    participant T as Tiles pipeline
    participant C as Cloudflare, R2
    participant U as Клиент

    O->>P: revoke license_grant or terms changed
    P->>P: recompute effective policy, policy_epoch + 1
    P-->>A: NOTIFY policy_epoch, reset L1
    A->>A: source_set check, fail-closed
    T->>P: find artifacts by artifact_lineage
    T->>C: overwrite current.json, purge its URL, delete from R2, purge tiles
    A->>C: purge snapshot URLs by artifact_lineage
    A->>P: audit_event, mark snapshots
    U->>C: GET /v1/ixps/id
    C->>A: private, goes to origin, new ETag
    A-->>U: 200 field null + SOURCE_NOT_DISPLAYABLE, or 404
    Note over C,T: tiles at most 4 h, whole source at most 1 working day
```

Последовательность для API:
1. Отзыв `license_grant` или изменение условий (license watch) → пересчёт эффективной политики; `policy_epoch` растёт.
2. Сериализаторы мгновенно (после `NOTIFY`) считают значения с предком-источником недопустимыми: `null` + `SOURCE_NOT_DISPLAYABLE` либо `404`; `api` сбрасывает слой L1. Каждый такой случай пишется в audit.
3. Runbook отзыва перезаписывает `current.json` (слой с `available: false`; он же отдаётся `GET /v1/map/layers`) и делает purge его URL; файлы удаляются из R2, делается purge тайлов (≤ 4 ч).
4. `GET /v1/sources` показывает источник со статусом `revoked`/`not_displayed`.
5. По `artifact_lineage` и lineage значений находятся snapshot'ы и измерения с затронутыми значениями; при чтении snapshot применяется политика заново; URL snapshot'ов — purge.
6. Кешированные CDN-копии меняются сразу после смены ETag (`policy_epoch`) и естественно истекают за ≤ 360 с `[E]`; для срочных — purge по URL. При недоступном origin закешированные публичные ответы отдаются до 4 ч (`stale-if-error`, не дольше SLA снятия тайлов), поэтому purge API-ответов не требуется.
7. Полное отключение источника — ≤ 1 рабочий день; бэкапы с данными отозванного источника — отдельный срок ротации (D-29).
8. Тест отзыва в CI имитирует шаги 1–5 и проверяет путь доставки (IR15-3): растёт `policy_epoch`, меняется ETag, запрос с `If-None-Match` получает `200` без отозванного значения, меняется ключ L1; контрактный тест — нет `s-maxage`. Учения через edge на staging — перед выходом 1a и раз в квартал ([10](10-infrastructure-devops.md)).

---

## 13. Требования к OpenAPI-документации реализации

Стандарт заказчика для FastAPI-проектов (глобальный `CLAUDE.md`), применённый к NetScope. Реализация обязана выполнить **все** пункты; выполнение проверяется в CI (п. 13.8).

### 13.1. Метаданные приложения

Параметры `FastAPI(...)` `[V]` https://fastapi.tiangolo.com/tutorial/metadata/ (Context7, 2026-12-15): `title`, `summary` (OpenAPI 3.1), `description` (Markdown), `version`, `terms_of_service`, `contact`, `license_info` (`name`, `identifier` или `url`; взаимоисключающие `identifier` и `url`), `openapi_tags`. Описание — **на русском**; названия API, полей и технологий — на английском.

Фрагмент выходной схемы (OpenAPI 3.1):

```yaml
openapi: 3.1.0
info:
  title: NetScope API
  summary: Наблюдаемые пути, измерения и сравнение маршрутов между сетями
  description: |
    API NetScope показывает, как трафик идёт из A в B, почему именно так
    и насколько этому можно доверять.

    **Три типа маршрута не смешиваются:** `logical_observed`, `measured`,
    `physical_inferred` (резерв). Сравнение — только через `projection`.

    **Формат ответа:** `{data, meta, links}`; ошибки — RFC 9457.
    **Лицензии:** значения несут `source_set`; недопустимое значение — `null`
    + `SOURCE_NOT_DISPLAYABLE`.
  version: 1.0.0
  termsOfService: https://netscope.example/terms
  contact: {name: NetScope, url: https://netscope.example/contact, email: abuse@netscope.example}
  license: {name: Proprietary, url: https://netscope.example/license}
servers:
  - url: /v1
```

- Адреса, `termsOfService`, `license` — после G0-1 `[U]`; домен — заглушка.
- Схема и UI публикуются по путям под `/v1` (чтобы пройти единый origin): `openapi_url=/v1/openapi.json`, `docs_url=/v1/docs`, `redoc_url=/v1/redoc` `[V]` (параметры FastAPI). Включение в проде — решение 11 (статическая документация для публики; интерактивный Swagger не должен вызывать измерения без CSRF) `[U]`.

### 13.2. `openapi_tags`

| Тег | Описание (RU) |
|---|---|
| `search` | Омнипоиск и разрешение конечных точек |
| `asn` | Карточки и связи автономных систем (без `rel_type` в MVP) |
| `prefixes-ips` | Префиксы и IP-адреса: LPM, origin, видимость, ROV |
| `catalog` | IXP, площадки, кабели — по лицензии (`display_scope`) |
| `map` | Манифест слоёв карты |
| `routes` | Маршруты A→B (`RouteSet`), `route_id`, сравнение |
| `snapshots` | Иммутабельные снимки для ссылок |
| `measurements` | Асинхронные измерения MTR, SSE, `hide` |
| `me-auth` | Профиль, сессии, квоты, «мои измерения», удаление аккаунта, вход (OIDC для Google, OAuth 2.0 для GitHub) |
| `sources` | Источники, версии, лицензии, атрибуция |
| `opt-out` | Заявки владельцев целей |

Служебные пути и Phase 2–3 в схему не входят. Каждый тег — с `description` и `externalDocs` на раздел документации.

### 13.3. Требования к каждому эндпоинту

Для каждого эндпоинта обязательны:

1. `summary` (коротко, RU) и docstring (RU): назначение, источники данных, особенности, фаза.
2. `response_model` — Pydantic-схема конверта; успешные ответы — `Envelope[T]`.
3. `response_description`.
4. `responses={…}` для **каждого** возможного кода ошибки (раздел 4) с `model=Problem` и примерами тела, минимум по одному примеру на `code`, включая `reason_code`, возможные на этом эндпоинте.
5. `tags`, `operation_id` (стабильный: `routes_get_route_set`) — на нём генерируются типы SPA.
6. `deprecated=True` и `Deprecation`/`Sunset` — при депрекации.
7. Параметры — `Query(..., description=…, examples=[…])`, `Path(...)`.
8. Расширения `x-netscope-phase` (`1a`/`1b`/…), `x-netscope-cost` (вес стоимости), `x-netscope-cache` (класс кеша) — для генерации документации и CI.
9. Заголовки ответов — `headers:` в `responses` (`ETag`, `Cache-Control`, `Cloudflare-CDN-Cache-Control`, `Retry-After`, `Location`, `Deprecation`). Заголовок запроса `Idempotency-Key` — `required: true` только у `POST /v1/measurements` и `POST /v1/opt-out-requests`; у `POST /v1/snapshots` — необязательный; у `compare`, `hide`, `/auth/*` его нет (S5-54, S6-17).
10. Для SSE — `response_class=EventSourceResponse`, описание событий в `description` и в `x-netscope-sse-events`.

### 13.4. Pydantic-схемы

- `Field(description=…, examples=[…])` у **каждого** поля; описания на русском.
- Показательный пример модели: `model_config = ConfigDict(json_schema_extra={"examples": […]})`.
- Discriminated union маршрутов: `Annotated[Union[LogicalObserved, Measured, …], Field(discriminator="kind")]` → `oneOf` + `discriminator` в OpenAPI.
- Enum — с таблицей соответствия внутренних и wire-имён (BACKEND-6); `reason_code` — отдельный enum с описанием каждого значения (22 кода, раздел 4.3); транспортные коды — отдельный enum (раздел 4.4).
- Обязательные общие схемы: `Envelope`, `Meta`, `Links`, `Problem`, `ProblemError`, `Quota`, `ReasonCode`, `TransportCode`, `PathObservation` (+ подтипы), `RouteSet`, `CompareResult`, `Measurement`, `Snapshot`, `UiState` (строгая схема, `additionalProperties: false`), `Endpoint`. Поле `Problem.code` — объединение `ReasonCode` и `TransportCode` (раздел 4.2).
- Примеры в схемах и `responses` — те же фикстуры, что в контрактных тестах (единый источник).

### 13.5. Схемы безопасности

```yaml
components:
  securitySchemes:
    cookieAuth:
      type: apiKey
      in: cookie
      name: __Host-ns_session
      description: Серверная сессия (вход через Google OIDC или GitHub OAuth 2.0). Для POST с сессией нужны X-CSRF-Token и Origin.
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: API key
      description: Ключ API (Phase 3). В MVP не выдаётся; схема описана заранее.
    csrfToken:
      type: apiKey
      in: header
      name: X-CSRF-Token
      description: Токен из GET /v1/me; нужен только запросам с сессионной cookie (анонимные POST его не требуют).
security: []
```

Для защищённых операций — `security: [{cookieAuth: []}, {bearerAuth: []}]` + `csrfToken` на небезопасных методах. Допустимое поведение анонима описывается явно (пустой `security` у публичных).

### 13.6. Конверт и ошибки в компонентах

- `components.schemas.Envelope`, `Meta`, `Links`, `Problem` — с описанием, примером и ссылкой на RFC 9457.
- `components.responses` — типовые Problem (`Unauthorized`, `Forbidden`, `NotFound`, `ValidationError`, `RateLimited`, `QuotaExhausted`, `ServiceUnavailable`, `DataRebuilding`) для переиспользования через `$ref`.
- `components.headers` — `ETag`, `Retry-After`, `Deprecation`, `Sunset`, `Idempotent-Replayed`.
- Раздел `description` приложения описывает три вещи, которые заказчик требует задокументировать: конверт ответа, формат ошибок, схему авторизации.

### 13.7. README и документация

Русскоязычный `README.md` реализации (обзор, роль сервиса, область, архитектура, требования, запуск нативно и в Docker, таблица переменных окружения, ссылки на Swagger, список эндпоинтов, формат ответа, тесты, структура проекта) — требование заказчика; эта документация лишь указывает на него. Комментарии и docstring кода — на русском.

### 13.8. Проверки в CI (контрактные)

1. Каждая операция имеет `summary`, `tags`, `operation_id`, `response_model` и описание всех кодов ошибок раздела 4 с примерами.
2. Каждое поле схемы имеет `description` и `examples`.
3. Каждый ответ маршрута содержит `kind`, `provenance`, `confidence`, `representativeness`, `dataset_version`; нет смешанных `kind` в одном сегменте.
4. Сравнение с предыдущей опубликованной схемой: ломающее изменение в `/v1` — провал.
5. Тесты лицензий на уровне значений и невмешательства (раздел 8), включая `/v1/sources` по правилу R2-6.
6. Примеры в схеме валидны по схеме (фикстуры).
7. Служебные пути отсутствуют в публичной схеме.
8. Проверка OpenAPI-валидатором 3.1 (`[U]` инструмент — выбор при реализации).
9. Ни один ответ не содержит `s-maxage` (S5-30, IR15-3); CDN-срок — только в `Cloudflare-CDN-Cache-Control`.
10. Заголовок `Idempotency-Key` обязателен в схеме только у `POST /v1/measurements` и `POST /v1/opt-out-requests`.
11. `UiState` — `additionalProperties: false`, ≤ 8 КБ; в `shared.city` и проекции города нет города hop'а (контрактный тест профиля, S5-01).
12. `GET /v1/routes` не содержит персональных данных; snapshot с measured некурируемых целей и `compare` с `m.`-id — `private, no-store` (T-07-01).
13. Фитнес-тест отзыва (раздел 8.4): `policy_epoch`, ETag, `If-None-Match`, ключ L1.

---

## 14. Соответствие ТЗ §5.5

ТЗ требует для каждого endpoint: назначение, HTTP method, request, response, источник данных, возможность кеширования, ограничения. Раздел 11 даёт всё это плюс фазу, лимиты и коды ошибок.

| Пример ТЗ | Решение NetScope | Где |
|---|---|---|
| `GET /api/v1/map/objects` | Phase 2: `GET /v1/map/objects?bbox=&z=` с ограничениями. В MVP — манифест `GET /v1/map/layers` + PMTiles | 10 №10, №27 |
| `GET /api/v1/as/{asn}` | `GET /v1/asns/{asn}` (+ `/neighbors`, `/prefixes`, `/org-group`) | 11.3 |
| `GET /api/v1/prefixes/{prefix}` | `GET /v1/prefixes/{network}/{length}`, `GET /v1/ips/{ip}` | 11.4 |
| `GET /api/v1/routes` | `GET /v1/routes` (канонический, детерминированный `route_id`) | 11.7 |
| `POST /api/v1/routes/trace` | `POST /v1/measurements` (202 + SSE/polling) | 11.10 |
| `POST /api/v1/routes/compare` | `POST /v1/routes/compare` и `GET /v1/routes/compare?ids=` | 11.9 |
| `GET /api/v1/network/topology` | Phase 2 | 11.17 |
| `GET /api/v1/network/history` | Phase 2: `/v1/asns/{asn}/history`, `/prefixes/{cidr}/history` | 11.17 |

«Полноценная структура API» (ТЗ: «Это только примеры. Предложи полноценную структуру API») — разделы 10 и 11: поиск, разрешение конечных точек, объекты, карта, маршруты, сравнение, snapshots, измерения, квоты и аутентификация, источники, opt-out, служебные.

Префикс `/api/v1` из ТЗ заменён на `/v1`: Cloudflare маршрутизирует `/v1/*` на origin; отдельный префикс `/api` избыточен (ADF §4.1). Принципы ТЗ о типах маршрута отражены в п. 13 раздела 2 и в разделе 9.

---

## 15. Открытые вопросы

Статус на Stage 6 (ревизия 4): закрытые вопросы остаются в таблице с итогом; открытые перенесены в [15](15-risks-and-limitations.md).

| № | Вопрос | Кто решает, где | Итог |
|---|---|---|---|
| 1 | Период параллельной поддержки `/v1` после выхода `/v2`; срок депрекации публичного API Phase 3 | Архитектор, ADR при выпуске `/v2` | Остаётся открытым → [15](15-risks-and-limitations.md); [14](14-architecture-decisions.md) |
| 2 | Домен продукта и URL `type` ошибок; публичность Swagger UI в проде | G0-1, [11](11-security.md), [10](10-infrastructure-devops.md) | Остаётся открытым → [15](15-risks-and-limitations.md) |
| 3 | DSAR-процесс (есть ли API); политика повторного входа | [11](11-security.md) | Решено в ревизии 4: S6-23 — минимум самообслуживания 1b (`sessions[]`, `scope=all`, `DELETE /v1/me`, `GET /v1/me/measurements`), прочее — вручную через `privacy@` ≤ 30 сут. Срок сессии из вопроса убран: простой 30 сут., абсолютный 90 сут. `[E]` ([11](11-security.md) §6.3) |
| 4 | Нужен ли пользователю список своих измерений | [09](09-frontend-map-architecture.md), [12](12-mvp-roadmap.md) | Решено в ревизии 4: S5-57 — `GET /v1/me/measurements` (1b) |
| 5 | Валидность `%2F` в пути CIDR | SP-04, SP-11 | Решено в ревизии 4: S5-59 — CIDR двумя сегментами, `%2F` не используется, U-05 снят |
| 6 | Списание суточного лимита измерений (≤ 10) при попадании в кеш результата; соотношение MC и тестов провайдера | [11](11-security.md), [06](06-database-design.md) | Частично решено: S5-57 — попадание в кеш не тратит MC, считается в «≤ 5 уникальных целей в сутки»; остальное остаётся открытым → [15](15-risks-and-limitations.md) |
| 7 | Курируемые измерения для анонимов (FR-12); видимость snapshot с `measured` | [11](11-security.md), [12](12-mvp-roadmap.md) | Решено в ревизии 4: S5-57, S6-22 — анонимы видят только курируемые цели (≈ 20–50 `[E]`, список ведёт product); snapshot с некурируемой целью — без `measured`-части |
| 8 | Все числа `[E]` раздела 7 (веса, GCRA, потолки тела), `limit` по умолчанию, потолок уникальных объектов B/C | SP-04, shadow-режим | Остаётся открытым → калибровка в SP-04; [16](16-performance-and-capacity.md) |
| 9 | Поведение SSE через Cloudflare Tunnel (обрыв ~100 с простоя); поведение при Tunnel down и сохранение ETag при сжатии | SP-04 | Остаётся открытым → проверка SP-04 (11.2 №11, №34); [15](15-risks-and-limitations.md) |
| 10 | Точные имена: `resolution_method`, `evidence_class`, `basis[].code`, `projection.method`, состав `position_stats`, грамматика `vantage` | [08](08-network-routing-engine.md) | Решено в ревизии 4: S5-58 — перечни нормативны в 08 §3.5 |
| 11 | Какие поля карточки Prefix/IP лежат в persistent-данных и переживают `DATA_REBUILDING` | [06](06-database-design.md) | Остаётся открытым → [06](06-database-design.md); карточка использует `prefix_origin` (S5-62) |
| 12 | Является ли `GET /v1/me` без сессии допустимым отклонением от `401` (раздел 11.13) | Архитектор | Остаётся открытым → [15](15-risks-and-limitations.md) |
| 13 | Подтверждение формата `Idempotent-Replayed` (в черновике draft не закреплён) | Реализация | Остаётся открытым `[U]` |
| 14 | Инструмент проверки схемы и совместимости (`openapi-diff` и др.) | Реализация Phase 0 | Остаётся открытым `[U]` |

---

## 16. Замечания к утверждённым решениям

Решения ADF не изменены. Ниже — места, где ADF был неполон или внутренне противоречив. В Stage 6 архитектор закрыл их ревизией 4 (реестры 10.15, 10.16); у каждого пункта указан итог.

1. **(major) Нет способа получить спецификацию по `route_id`.** ADF D-18: `route_id = hash(канонический spec, dataset_version)`, при этом есть `GET /v1/routes/{route_id}` и `compare?ids=`. **Решено в ревизии 4: S5-47 — `route_id` обратим** (`r1.<base64url(spec + ключ элемента)>.<release_id>`, `m.<measurement_id>.<result_index>`); хранилища спецификаций нет, таблица `route_spec` не вводится; при удалённом выпуске — пересчёт на текущем и `meta.superseded_route_id` (разделы 3.2, 11.8). Отличие от предложения 07 (таблица `route_spec` в слое L2): не нужны таблица, TTL и очистка.
2. **(major) Нет статуса для не запрошенного измерения в `RouteSet`.** **Решено в ревизии 4: S5-48** — `GET /v1/routes` одинаков для всех; `measured` — `ready` только для курируемых целей, иначе `unavailable(MEASUREMENT_NOT_REQUESTED)` + `links.measure`; новых статусов нет; «анонимам недоступно» — решение клиента по `GET /v1/me` (раздел 9.5).
3. **(major) Потолок B/C на анонима против CDN-кеша карточек.** **Решено в ревизии 4: S5-49** — карточки B/C: `private, max-age=60` + ETag, CDN не кеширует; потолок и детектор считаются на origin (L2, GCRA в PG); счёт на edge-Worker отклонён (новый компонент).
4. **(major) ETag «по `dataset_version`» не учитывает отзыв.** **Решено в ревизии 4: S5-50, S5-33** — ETag = хеш(`release_id`, `policy_epoch`, нормализованный запрос); `policy_epoch` утверждён; хранится в BC1 (`license_policy_state`).
5. **(minor) «Snapshot иммутабелен» против отзыва и против CDN.** **Решено в ревизии 4: S5-51** — иммутабельно содержимое; политика при каждом чтении; `Cache-Control: public, max-age=300` + `Cloudflare-CDN-Cache-Control: max-age=3600, stale-if-error=14400` + ETag(`snap_id`, `policy_epoch`); purge по `artifact_lineage`. Исправлено в документе (T-07-01): snapshot с measured некурируемых целей — `private, no-store`.
6. **(minor) «Единый origin» описан как `/v1/*`.** **Решено в ревизии 4: S5-52** — на origin ровно `/v1/*`, `/auth/*`, `/readyz`, `/health/data` (раздел 5.4).
7. **(minor) Нет имени `reason_code` для сбоя DNS-резолва (FR-7); транспортные коды.** **Решено в ревизии 4: S5-53** — `ENDPOINT_UNRESOLVABLE` (`422`) и `TARGET_RATE_LIMITED` (`429`) включены в каталог (22 кода); транспортные коды раздела 4.4 утверждены как отдельный словарь; `Problem.code` — объединение двух словарей.
8. **(minor) `Idempotency-Key` «на всех POST».** **Решено в ревизии 4: S5-54, S6-17** — обязателен на `POST /v1/measurements` и `/v1/opt-out-requests`; на `POST /v1/snapshots` необязателен; на `compare`, `hide`, `/auth/*` не требуется.
9. **(minor) `§4.2` («B — IP-литерал») и `§5.3` («сервер сам выбирает адрес»).** **Решено в ревизии 4: S5-55** — `GET /v1/endpoints/resolve?purpose=measured` предлагает адрес, пользователь подтверждает; `POST` принимает только литерал и перепроверяет TargetPolicy; модуль один на оба пути.
10. **(minor) `rejected`.** **Решено в ревизии 4: S5-56** — отказ при приёме — синхронный Problem без ресурса; `rejected` — только после приёма.
11. **(minor) Неполный перечень полей ответа в ADF.** **Решено в ревизии 4: S5-58** — перечни и грамматики нормативны в [08](08-network-routing-engine.md) §3.5; пометки «иллюстративно» сняты.
12. **(nit) Примеры Stage 2** (`PROVIDER_RATE_LIMITED`, `POST /routes/query`, `DELETE /measurements`) устарели; применены решения ADF (`hide`, канонический GET). Исправлено в документе.

---

## 17. Источники

**Документы проекта**
- `docs/architecture/research/stage4/architecture-decisions-final.md` — §3.5, §4 (4.1–4.4), §5.1–5.8, §8.3, D-05, D-10, D-11, D-18, D-21, D-26, D-27, D-29, FR-5, FR-7, FR-12, FR-13, R2-2, R2-4, R2-6, R3-6…R3-8; «Ревизия 4», реестры 10.15 и 10.16 (S5-xx, S6-xx, IR15-3)
- `docs/architecture/research/stage4/handoff-digest.md` — глоссарий, ключевые числа §5.1–5.4, каталог `reason_code`, ловушки
- `docs/architecture/research/00-master-prompt.md` §5.5 (ТЗ)
- `docs/architecture/research/stage2/backend.md` §3.9–3.12 (SSE, ошибки, идемпотентность, пагинация, перечень групп)
- `docs/architecture/research/stage2/routing.md` §A (лимиты Globalping)
- `docs/architecture/research/verification/backend.md` (исправления фактов)

**Внешние**
- RFC 9457 Problem Details for HTTP APIs `[V]` — https://www.rfc-editor.org/rfc/rfc9457
- RFC 9745 The Deprecation HTTP Response Header Field (Proposed Standard, март 2025) `[V]` — https://www.rfc-editor.org/rfc/rfc9745
- RFC 8594 The Sunset HTTP Header Field `[S]` — https://www.rfc-editor.org/rfc/rfc8594
- draft-ietf-httpapi-idempotency-key-header `[V]` — https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/
- FastAPI: метаданные `[V]` — https://fastapi.tiangolo.com/tutorial/metadata/ ; SSE и `Last-Event-ID` `[V]` — https://fastapi.tiangolo.com/tutorial/server-sent-events/
- Globalping API (`/v1/spec.yaml`) `[V]` — https://api.globalping.io/v1/spec.yaml
- RFC 9700 OAuth 2.0 Security Best Current Practice `[V]` — https://www.rfc-editor.org/rfc/rfc9700
- RFC 5398 (ASN документации) и RFC 5737 (адреса документации) `[S]` — https://www.rfc-editor.org/rfc/rfc5398 , https://www.rfc-editor.org/rfc/rfc5737

**Диаграммы** (`docs/architecture/diagrams/`): `api-scenario-search-to-compare.mmd`, `api-measurement-lifecycle.mmd`, `api-scenario-data-update.mmd`, `api-scenario-source-revocation.mmd`.
