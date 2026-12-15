# NetScope — Stage 3: рецензия Backend Architect на черновик архитектуры

| Поле | Значение |
|---|---|
| Роль | netscope-backend-architect |
| Дата | 2026-12-14 |
| Объект | `stage3/architecture-draft.md` (D-01…D-24, C-01…C-10, реестр п. 1–28) |
| Источники | `stage2/backend.md`, `stage2/frontend.md` §7.2, `stage2/data.md`, `stage2/devops.md`, `stage2/security.md`; Context7: procrastinate, Kamal, Globalping API spec (14.12.2026) |

Метки: `[V]` первоисточник; `[S]` вторичный; `[U]` не подтверждено; `[E]` инженерная оценка.

## 1. Общая оценка

Черновик в целом верен по backend-части: Python + FastAPI, modular monolith, Rust как зависимость, procrastinate, REST + RFC 9457, 202 + SSE + polling совпадают с моим Stage 2. Реестр противоречий п. 2, 3, 19, 26 разрешён корректно. Но на стыках нашлись дефекты: два из них делают заявленную механику нереализуемой в том виде, как она записана (транзакционная постановка задач, хранилище наблюдаемых путей).

## 2. Проверенные факты (перепроверка при рецензии)

- **Kamal zero-downtime не требует двух реплик.** `kamal deploy` поднимает новый контейнер, ждёт `200 OK` на `GET /up`, переключает трафик через kamal-proxy и только затем останавливает старый `[V]` (Context7 `/websites/kamal-deploy`, kamal-deploy.org/docs/commands/deploy). Довод «api ≥ 2 реплик для zero-downtime» из C-06 и D-02 неверен.
- **Transactional defer в procrastinate** поддержан только через `PsycopgConnector` (psycopg3 `AsyncConnection`) и `SQLAlchemyPsycopg2Connector` (синхронный) `[V]` (docs «external connection»). Через соединение SQLAlchemy + **asyncpg**, выбранное в D-03, задачу в одной транзакции с бизнес-записью поставить нельзя.
- **Периодические задачи procrastinate** дедуплицируются между воркерами (`defer_periodic_job`: «no other worker will defer a job for the same timestamp») `[V]`. Отдельная роль `scheduler` не нужна.
- **Globalping API**: у `POST /v1/measurements` нет поля для произвольной метки измерения. `tags` относится к выбору probe (`locations[].tags`) `[V]` (api.globalping.io/v1/spec.yaml). Метка `netscope:<hash(user_id)>` из D-11 для Globalping нереализуема. Есть `GET /v1/limits` (`rateLimit.measurements.create.{limit, remaining, reset}`, `credits.remaining`) `[V]` и `inProgressUpdates` (частичные результаты, обновляются в реальном времени только первые 5 тестов) `[V]`. Push-механизма нет, поэтому прогресс получается опросом.

## 3. Возражения

### BACKEND-1 (major) — D-04, D-11, D-01: «запись и задача в одной транзакции» несовместима с asyncpg
- **Суть.** D-04 и поток №3 диаграммы опираются на атомарную постановку задачи вместе с записью `measurement`. D-03 при этом фиксирует SQLAlchemy 2.x + asyncpg.
- **Доказательство.** См. п. 2: procrastinate умеет defer на внешнем соединении только для psycopg3 и sync-psycopg2 `[V]`.
- **Предложение.** Выбрать одно из двух, решение — в ADR на Stage 4:
  1. **Outbox.** `measurement` и строка `outbox` пишутся одной транзакцией через SQLAlchemy/asyncpg, затем короткий relay-job (или `LISTEN` на outbox) делает `defer` в procrastinate. Это уже заложено в D-01 («очередь и outbox»). Предпочтительно: не привязывает API к драйверу очереди `[E]`.
  2. **psycopg3 везде** (`postgresql+psycopg` в SQLAlchemy async) и defer на том же соединении. Плюс: проще; минус: отказ от asyncpg, его производительность на горячем пути надо замерить (SP-03).
- Так или иначе psycopg (LGPL) уже присутствует из-за procrastinate. Реестр лицензий D-03 это учитывает.

### BACKEND-2 (major) — D-06, D-07, D-10, D-12: нет хранилища наблюдаемых путей для `LOGICAL_OBSERVED`
- **Суть.** D-06 описывает `as_link` (смежность) и «path epochs» для истории, но не таблицу, из которой за p95 ≤ 500 мс собирается путь «peer vantage → origin AS/prefix B» (D-24). Граф в D-07 строится из `as_link` и пути по нему не восстанавливает: это путь из конкретного peer, а не кратчайший путь на графе. Сырые RIB и updates не хранятся (D-06, D-12).
- **Доказательство.** В data §3 есть `bgp_as_path` (дедуплицированные пути, `path_hash`) и `bgp_path_epoch (vantage_asn, prefix, path_hash, first_seen, last_seen)`, но по тексту data «эпохи для watchlist» `[S]`, то есть полного текущего слоя нет. Оценка полного слоя «100 vantage × ~1,4 млн префиксов» ≈ 10⁸ строк на снимок `[E]`, что для MVP избыточно.
- **Предложение.** Добавить в D-06 таблицу `observed_route(dataset_version, vantage_peer, origin_asn, path_id)` на гранулярности **(peer, origin AS)** с дедупликацией путей через `bgp_as_path`. Оценка ≈ 100 × 80 тыс. = 8 млн строк `[E]`. Выбор ключа (peer, origin AS) вместо префикса фиксируется как допущение с исключениями для префиксов с расходящимися путями. Префикс цели → origin AS остаётся через LPM. Проверка размера и p95 — в SP-03. Историю (epochs) вести только по изменениям этой таблицы.

### BACKEND-3 (major) — D-11, D-17: бюджет и квоты считаются в сутках, а упираются в час
- **Суть.** Серверный токен Globalping — 500 тестов/ч (24 × 500 = 12 000 в сутки). D-11 и D-16 оперируют суточным бюджетом. При 6 тестах на запрос (routing §D) потолок — ≈ 83 запроса/ч на **всю платформу** `[E]`, то есть дневной пик быстро упирается в часовое окно, а не в суточное.
- **Предложение.**
  - Общий токен-бакет на часовое окно в `worker-measure`, синхронизированный с `GET /v1/limits` (`remaining`, `reset`) `[V]`, плюс обработка 429.
  - Справедливое распределение: доля одного пользователя в часовом пуле (например, ≤ 10–20%, `[E]`, калибровать в SP-02) поверх MC-квот security.
  - **Admission control:** если пул исчерпан, `POST /v1/measurements` отвечает `429/503 problem+json` с `retry_after` и `provider`, а не ставит измерение в бесконечную очередь. Задачи в очереди имеют TTL (≈ 2–5 мин `[E]`), после истечения — статус `expired` и возврат MC.
  - **Ledger — двухфазный:** `reserve → settle/refund`, идемпотентный по `Idempotency-Key` и `measurement_id`; резерв создаётся в той же транзакции, что и запись измерения (см. BACKEND-1).
  - Fail-closed для измерений при недоступности KV (согласуется с security §546–547): быстрый путь счётчика в Valkey, источник истины — PG-ledger.

### BACKEND-4 (minor) — D-11: метка `netscope:<hash(user_id)>` в измерении нереализуема для Globalping
- **Доказательство.** п. 2: нет поля метки измерения `[V]`. У Atlas есть `description`/`tags`, но Atlas — fallback.
- **Предложение.** Связь «измерение ↔ пользователь» хранить только у нас (`measurement.user_id`, `provider_measurement_id`). Публичность результата и цели остаётся (Globalping ToS §3) и закрывается предупреждением в UI. Метку ввести как опцию адаптера Atlas.

### BACKEND-5 (major) — D-04 против D-05 / C-06: два механизма fan-out для SSE и неточное обоснование Valkey
- **Суть.**
  1. D-04: прогресс = `measurement_event` + `LISTEN/NOTIFY`. D-05: «fan-out SSE между репликами» в Valkey. Это дубль: `NOTIFY` уже доставляет событие всем репликам `api`, каждая держит одно listener-соединение и раздаёт события своим SSE-клиентам из памяти.
  2. В C-06 довод «≥ 2 реплик нужно для zero-downtime Kamal» неверен (п. 2). Две реплики на одной app-VM не дают HA при отказе VM (D-15), только живучесть при падении процесса.
  3. Для GCRA security предлагает `redis-cell` (§528). Это модуль Redis; на Valkey его наличие `[U]`. Нужна Lua-реализация.
- **Предложение (если C-06 = B).** Зафиксировать узкую роль Valkey: GCRA-счётчики L2, быстрый путь квот, кеш `route/compare` и единый single-flight lock. SSE fan-out — только `LISTEN/NOTIFY` (Valkey не участвует). Valkey — не источник истины: квоты и идемпотентность — в PG. GCRA — Lua-скрипт (`EVAL`), без внешних модулей. Отдельный instance или `maxmemory-policy volatile-lru` при том, что **все** ключи имеют TTL, чтобы вытеснение кеша не стирало счётчики лимитов `[E]`. Fail-open для чтения, fail-closed для измерений.

### BACKEND-6 (major) — D-18, D-10, D-19: контракт маршрутов недоопределён и расходится с frontend
- **Суть.**
  1. `POST /v1/routes/query` некэшируем на CDN, тогда как обоснование D-18 — «кешируемость на CDN». Для детерминированных результатов (`dataset_version` + параметры) нужен `GET /v1/routes?a=&b=&kind=…` (канонизированные параметры) либо `POST` → `303/Location` на кешируемый `GET /v1/routes/{id}` с `id` = хеш от `(spec, dataset_version)`.
  2. Семантика `id` не определена: D-06 говорит, что вычисленный `RouteResult` — кеш L2 с TTL. Тогда `GET /v1/routes/{id}` и `compare` ломаются после истечения TTL. `id` должен быть детерминированным и воспроизводимым (пересчёт по спецификации), а сохранённая копия — только для permalink (`snap_id`).
  3. Один запрос с несколькими `kind` смешивает синхронную и асинхронную части. Нужен `RouteSet` с элементами `status: ready | pending(measurement_id) | unavailable(reason_code)`; `MEASURED` приходит по ресурсу измерений. Иначе frontend не отличит «нет данных» от «ещё считается».
  4. `compare` принимает спецификации или детерминированные `id`, возвращает метрики по общему уровню (PROJECTION) с `null + reason_code` для неприменимого — как в frontend §7.2.
  5. Значения `kind` расходятся: frontend `bgp_logical | traceroute_measured | physical_inferred` (§7.2) против `LOGICAL_OBSERVED | MEASURED | PHYSICAL_INFERRED | …` в D-10. Единый словарь — в OpenAPI (рекомендую `snake_case` в wire-формате; `LOGICAL_OBSERVED` как внутреннее имя) с явной таблицей соответствия.
  6. `Idempotency-Key`: хранилище не указано. Предлагаю PG-таблицу `idempotency_key (key, user_id, request_hash, response, expires_at)`; Valkey — только ускоритель.
- Форма `confidence` в D-21 (`score, level, weakest, coverage, basis`) расширяет frontend `{score, level, basis}` аддитивно, это совместимо.

### BACKEND-7 (major) — D-15, D-17: cookie `__Host-` и разные origin SPA и API
- **Суть.** SPA на Cloudflare Pages/R2, API на Hetzner (D-15). Cookie `__Host-` host-only и без `Domain`; кросс-origin запросы потребуют CORS с credentials, preflight на каждый `POST` с `Idempotency-Key`, `EventSource` с `withCredentials` и отдельную защиту CSRF `[E]`.
- **Предложение.** Единый origin: `/v1/*` и `/healthz` маршрутизируются Cloudflare (origin/route rules) на Hetzner, остальное — статика. Тогда нет CORS и preflight, сессия `__Host-` + `SameSite=Lax`, CSRF — токен + проверка `Origin`. Если нужен отдельный `api.` — зафиксировать same-site схему и CORS-allowlist. Решение — в ADR Stage 4 совместно с devops/security. Кеш Cloudflare для SSE отключить (`Cache-Control: no-store`, keep-alive 15 с против таймаута 100 с `[E]`).

### BACKEND-8 (major) — D-02, D-15: нагрузка ingest/tiles на одной app-VM с API
- **Суть.** На CPX32 (4 vCPU / 8 ГБ) работают `api ×2`, `worker-ingest`, `worker-measure`, `scheduler`, Valkey, kamal-proxy, Alloy; `worker-ingest` ещё и собирает PMTiles (Tippecanoe) и парсит RIB/bview нескольких коллекторов каждые ≤ 8 ч. Замерено только ядро парсера (≈ 2 с на несжатый RIB в page cache `[S]`), end-to-end «минуты» `[E]`. Пики памяти и I/O ingest на одной VM с API — риск для p95 (D-24).
- **Предложение.**
  - Лимиты контейнеров (`cpus`, `mem_limit`), `concurrency=1` для `ingest` и `tiles`, раздельные очереди с приоритетами.
  - Окна запуска вне пикового трафика; публикация `dataset_version` атомарна, загрузка в PG пакетная (`COPY`).
  - Заранее заданный триггер переноса ingest на эфемерную почасовую VM (devops уже предполагает staging на почасовой VM). Входит в SP-03 вместе с замером размера и времени.
  - Загрузка графа в двух репликах `api` при смене версии: двойной RSS на время подмены (см. BACKEND-11).

### BACKEND-9 (minor) — D-02, D-04: лишняя роль `scheduler`, очистка очереди
- Периодические задачи procrastinate дедуплицируются между воркерами `[V]`, поэтому отдельный процесс `scheduler` не нужен: периодика регистрируется в `worker-ingest` (и при необходимости в `worker-measure`). В MVP получается 3 роли (`api`, `worker-ingest`, `worker-measure`), меньше контейнеров и мониторинга.
- Добавить регулярную очистку завершённых задач procrastinate и метрику возраста самой старой задачи по очереди (D-16), чтобы таблица заданий не росла `[E]`.

### BACKEND-10 (minor) — D-14, D-18, C-07: массовая выдача через обычные эндпоинты
- **Суть.** Ограничение «через API не отдаются массовые выгрузки наборов B/C» не подкреплено механикой. `GET /v1/map/objects?bbox=&z=` (≤ 5 000), `/search`, `/ixps/{id}` при обходе по bbox выкачивают набор целиком (тот же довод, что реестр п. 20 для PMTiles).
- **Предложение.**
  - Флаг `display_allowed` (или `public_display`) на уровне `data_source`/`license_profile`: при C-07 = C ответы по PeeringDB-объектам скрываются в публичном контуре до письменного ответа, без смены схемы.
  - Верхний предел на объекты и поля Tier-B для анонимов, per-user лимит на `bbox` и агрегаты вместо листингов; детектор обхода тайловой сеткой в shadow-режиме.
  - Тест в CI: для источника с `api_redistribution=false` ни один публичный эндпоинт не возвращает его поля.

### BACKEND-11 (minor) — D-05, D-07, D-08: протокол смены `dataset_version`
- Не описано, как `api` переключается на новую версию. Предложение: версия фиксируется в начале запроса (pin), реплика загружает новый граф в фоне и атомарно подменяет ссылку, ключи кеша содержат версию (D-05 это учитывает). `current_dataset_version` читается из PG по `NOTIFY` или таймеру 30 с. В `meta` каждого ответа возвращаются `dataset_version` и `data_as_of`. Версия PMTiles-манифеста и версия данных API публикуются связанно, чтобы карта и панели не расходились надолго `[E]`.

### BACKEND-12 (minor) — D-04, D-15: пулер соединений и `LISTEN/NOTIFY`
- devops на ступени 3 предполагает PgBouncer (§3.8). В transaction-pooling режиме `LISTEN/NOTIFY` не работает, а prepared statements asyncpg требуют отдельной настройки `[E]`. Слушатели (procrastinate-воркеры и listener SSE) подключаются **напрямую** к PG либо через пул в session-режиме. Бюджет соединений: пулы `api ×2` + процессы воркеров + listener'ы, с учётом двух драйверов (asyncpg и psycopg), если BACKEND-1 решается outbox'ом.

### BACKEND-13 (minor) — D-11: модель получения результатов у провайдера
- У Globalping нет push, результаты забираются `GET /v1/measurements/{id}`; `inProgressUpdates=true` отдаёт частичные результаты (реалтайм только для первых 5 тестов) `[V]`. Опрос реализуется как цепочка коротких задач с `schedule_in` (а не блокирующий `sleep` в воркере), с таймаутом задачи ≥ таймаута probe + 10 с (рекомендация спеки `[V]`). События `measurement_event` пишутся при каждом изменении статуса. Нормализация hop → ASN делается по `dataset_version` на момент завершения и сохраняется вместе с результатом, чтобы результат не менялся задним числом.

## 4. Позиции по спорным вопросам

| ID | Вариант | Обоснование (кратко) |
|---|---|---|
| **C-01** | **A** | Для MVP серверный токен: у B пользователь обязан иметь аккаунт Globalping, это ломает основной сценарий «ввёл A и B, нажал Измерить». Условия: часовой бюджет и справедливые доли (BACKEND-3), запрос custom limits в SP-01, адаптер принимает `credentials_provider`, чтобы BYO-token/OAuth добавить в Phase 2 без переделки. Вариант C не даёт пути из произвольной A и тоже подпадает под ст. 4.5 |
| **C-02** | **A** | Для backend наименее затратный и обратимый путь: режим — конфигурация (D-14), перенос в `commercial` сводится к списку источников. Окончательное решение за заказчиком |
| **C-03** | **B** | В MVP хранится только наблюдаемая смежность без типов. Тип связи в `as_link.rel_type` nullable, источник — `rel_source`. Это не блокирует схему при позднем включении CAIDA |
| **C-04** | **ABSTAIN** | Вне компетенции. Для API требование: слой кабелей за feature flag, схема `cables` существует всегда, пустой слой не ломает контракт `/v1/cables` |
| **C-05** | **A** | Контракт `PHYSICAL_INFERRED` в MVP: hop'ы с радиусом и коридоры, без кандидатов; поле `candidates[]` остаётся пустым и расширяется без смены версии API |
| **C-06** | **B** | Пересматриваю свою позицию Stage 2 (R9: «Valkey по триггерам»), но по другой причине, чем в черновике: не Kamal (п. 2), а распределённый GCRA L2 между репликами `api` и процессом `worker-measure`, общий single-flight и кеш route/compare с первого дня, плюс согласованность с предпосылками security/performance/devops. Цена — один контейнер. Условия — BACKEND-5: узкая роль, не источник истины, Lua вместо `redis-cell`, SSE через NOTIFY, очередь только в PG. Если Stage 4 покажет, что GCRA нужен лишь на `api` в одном процессе, вернуться к A допустимо |
| **C-07** | **C** | Реализация: полный ETL-зеркало и внутренняя разметка IXP-hop'ов сразу; публичная выдача переключается флагом (BACKEND-10); fallback IX-F JSON + OSM. Точечные запросы (B) нереализуемы при 20–40 запросах/мин `[V]`; вариант A требует отдавать набор целиком через PMTiles |
| **C-08** | **ABSTAIN** | Клиентский рендеринг вне зоны backend. Требование к API: `GET /v1/map/layers` и контракт top-N не зависят от выбора движка |
| **C-09** | **A** | Цель staleness ≤ 10 ч достижима пакетно (RIS bview 8 ч, RouteViews RIB 2 ч `[V]`). Роль `stream` — постоянное соединение, переподключение, досинхронизация, отключение медленных клиентов `[V]`; без детектора изменений польза в MVP минимальна. Накопление истории с MVP достигается сравнением снимков (BACKEND-2). Схему `ingest_run` и поле токена в конфиге закладываем сразу |
| **C-10** | **A** | В MVP инференса нет; `LOGICAL_INFERRED` — отдельный `kind` и отдельная очередь `compute` в Phase 2 с потолком Low (D-21). Зависимость от C-03 снимается. Из BACKEND-2: подстановка ближайшего vantage делается по таблице `observed_route` с явным `substitution` в ответе |

## 5. С чем согласен

- D-01, D-03: modular monolith, Python/FastAPI, Rust как зависимость; ограничения на `cousteau`, `sagan`, `igraph`; реестр LGPL-зависимостей.
- D-04: procrastinate вместо брокера, Dagster/Temporal — по триггерам; снятие дубля планировщика (реестр п. 19).
- D-05: порт `Cache`, инвалидация версией данных, `private, no-store` для измерений.
- D-07: граф как CSR в памяти (rustworkx), без графовой СУБД.
- D-10: общий конверт `PathObservation` с payload по `kind`, сравнение только через `PROJECTION`.
- D-12: пакетная загрузка MVP с интервалом ≤ 8 ч, RIPEstat не в prod-хранилище, RIS Live — Phase 2.
- D-18: REST `/v1`, OpenAPI 3.1, RFC 9457, 202 + SSE с polling-fallback, cursor-пагинация, `Idempotency-Key`; документация по стандарту заказчика.
- D-11: принцип «платформа сама пакеты не шлёт», фиксированные пресеты, ворота TargetPolicy, kill-switch.
- Реестр п. 12, 13, 14: закрытие расхождений фактами.
