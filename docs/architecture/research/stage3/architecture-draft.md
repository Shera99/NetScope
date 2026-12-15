# NetScope — Stage 3: черновик архитектуры (architecture draft)

| Поле | Значение |
|---|---|
| Автор | netscope-principal-architect |
| Дата | 2026-12-14 |
| Статус документа | **draft**: все решения в статусе `proposed`, спорные вопросы вынесены на перекрёстное рецензирование |
| Вход | отчёты Stage 2 (`stage2/*.md`), вердикты проверки (`verification/*.md`), сводка `stage2/_summaries.json` |
| Выход | реестр противоречий, решения D-01…D-24, спорные вопросы C-01…C-10, диаграмма верхнего уровня |

**Маркировка:** `[V]` первоисточник; `[S]` вторичный источник; `[U]` не подтверждено; `[E]` инженерная оценка. Ссылки вида `routing §A.6` указывают на раздел отчёта `stage2/routing.md`, ссылки вида `verif/data #13c` — на пункт `verification/data.md`.

**Метод Stage 3.** Прочитаны резюме, рекомендации, риски и исправления всех 11 отчётов, затем выборочно основные разделы. Пять фактов, по которым отчёты расходятся, я перепроверил по первоисточникам через WebFetch (14.12.2026):
- какое соглашение CAIDA действует для AS Relationships;
- текст Public AUA;
- ToS Globalping;
- дата выпуска PostGIS 3.7 и поддерживаемые версии PostgreSQL;
- AUP PeeringDB.

Context7 не применялся: новых утверждений об API библиотек в черновике нет, версии библиотек взяты из отчётов, прошедших fact-check. Serena не применялась: работа касается только Markdown.

---

## 1. Сводка ключевых выводов по ролям и главные ограничения

### 1.1. Ключевые выводы по ролям (сжато)

| Роль | Главный вывод | На что влияет |
|---|---|---|
| **architect** | Главные драйверы — достоверность и лицензии, а не масштаб. Рекомендован гибрид: modular monolith с runtime-ролями (4,25/5 против 3,75 у монолита) `[E]`. Модель `PathObservation` с обязательными `kind`, `vantage_point`, `observed_at`, `provenance`, `confidence`. Нужен Phase 0 из 9 spikes, go/no-go по SP-01, SP-02, SP-04 (architect §3.6, §3.9.2) | D-01, D-10, D-19 |
| **infra** | Главный риск — лицензии данных. Политика уровней: A — открытые, B — нужно письменное разрешение (PeeringDB, CAIDA, IPmap), C — платные (TeleGeography). Плюс категория «отложить». Открытой глобальной наземной оптики нет (infra §D.1) | D-13, C-04, C-07 |
| **routing** | «Путь между двумя произвольными IP» без probe рядом с A не получить. AS path наблюдается напрямую лишь у ~1,1% AS `[E]`. Точное совпадение инферированного пути — 3–35% (RouteScope, данные 2003–2004) `[V]`. Globalping — основной on-demand провайдер; результаты публичны (ToS §3) `[V]` (routing §1, §A.6, §4) | D-10, D-11, D-21, C-01, C-10 |
| **geospatial** | PostGIS — единое геохранилище (рекомендована 3.7). Статические слои: Tippecanoe → PMTiles → R2/CDN; Martin — в Phase 2. Подложка: OpenFreeMap → собственный Protomaps. Поля точности обязательны у каждой геометрии (geospatial §4) | D-06, D-08 |
| **backend** | Python + FastAPI, modular monolith. Rust подключается как зависимость (bgpkit-parser). Очередь — procrastinate на PostgreSQL. Кеш: in-process + PG, Valkey по триггерам; Redis 8 и Dragonfly не брать из-за лицензий. API: REST, OpenAPI 3.1, RFC 9457, 202 → SSE + polling (backend §4) | D-03, D-04, D-05, D-18 |
| **frontend** | React 19 + TS strict + Vite 8 SPA, MapLibre GL JS 6.x. Маршруты — нативные слои MapLibre (`updateData`); deck.gl 9.4 — ленивая загрузка для массовых слоёв. По умолчанию Mercator, globe — опция на desktop (frontend §6, §12) | D-09, C-08 |
| **data** | Одна СУБД: PostgreSQL 18 + PostGIS. Объём за 5 лет — 25–45 ГБ `[E]`. Граф — в памяти backend. Сырые BGP updates не хранить. История: SCD2/интервалы + снимки в object storage. Оркестрация: cron/APScheduler + идемпотентные CLI (data §4) | D-06, D-07, D-12 |
| **devops** | Docker Compose на 2 VM Hetzner + Kamal 2. Self-hosted PG + pgBackRest, R2 + Cloudflare CDN, Grafana Cloud Free + Sentry, SOPS+age. MVP ≈ 140–170 USD/мес `[E]`. Hetzner CPX на 2026-12-14 помечены «unavailable» (devops §4) | D-15, D-16, D-20 |
| **security** | Платформа сама пакеты не шлёт. Анти-сканерное ядро: канонизация, deny-list по IANA, «цель в RIB», квоты, sweep-детектор, opt-out. OIDC+PKCE, серверные сессии. Нужно письмо в RIPE NCC до платных тарифов (security §15) | D-11, D-17, C-01 |
| **product** | Позиционирование — «три слоя маршрута + confidence + provenance». MVP бесплатный/некоммерческий, монетизация — после письменных разрешений. Ниша $20–200/мес почти пуста `[E]` (product §10) | D-14, D-19, C-02 |
| **performance** | Данные интернета малы по меркам ГИС, но сырой граф нерисуем. Лимиты линий: soft/hard 2 000/5 000 на desktop и 500/1 500 на mobile `[E]`. Сырые updates не хранить. 5–9 PoC на реальных устройствах обязательны (performance §4) | D-08, D-09, D-24 |

### 1.2. Главные ограничения

**Лицензии** — главный архитектурный драйвер (architect §3.4.3; infra §D.3):

| Источник | Статус для продукта | Метка |
|---|---|---|
| RIPE RIS (MRT, RIS Live) | Коммерция разрешена по умолчанию: принять ToS, атрибуция (логотип, ссылка, boilerplate). Разрешение **отзывное**, в том числе для всех сразу | `[V]` |
| RouteViews | CC BY 4.0 + Commercial Terms: атрибуция, логотип, boilerplate, без платы; отзывно. Ссылка BY и BY-SA на странице расходится — `[U]` | `[V]` |
| RIPEstat | Коммерция, перераспространение и **комбинирование** с другими источниками — только с письменного разрешения (ToS ст. 3.3) | `[V]` |
| RIPE Atlas | Коммерческое использование **данных** — только с предварительного разрешения (T&C v3.5, ст. 4.5). Применимость к SaaS-обёртке — `[U]` | `[V]` |
| PeeringDB | AUP: воспроизведение и хранение — только для «Internet operational purposes approved by PeeringDB» (включая «Internet research and analysis»); «any other commercial application» исключено; bulk-передача — только с одобрения | `[V]` (проверено 14.12) |
| CAIDA AS-rel / AS2Org | Действует **Public AUA**: ограниченная непередаваемая лицензия, «No license is granted for any other purpose», явного коммерческого разрешения нет (см. реестр, п. 12) | `[V]` (проверено 14.12) |
| TeleGeography | Данные — только по платной годовой лицензии. Публичные JSON и GitHub-копии использовать нельзя | `[V]` |
| Cloudflare Radar API | CC BY-NC 4.0 | `[V]` |
| MaxMind GeoLite | «internal business purposes»; соотношение §6.1 и CC BY-SA — вопрос к юристу | `[V]`/`[U]` |
| IPinfo Lite | CC BY-SA 4.0: производная база под ShareAlike при включении существенной части | `[V]` |

**Измерения** (routing §B.1, §5; security §4; devops §4):
- Traceroute возможен только с vantage point, которым мы управляем или который арендуем. Для произвольной точки A — только подстановка probe по уровням L0–L5 `[V]/[E]`.
- Покрытие: Atlas — ~4,3 тыс. AS `[S]`, Globalping — 1 640+ ASN `[V]`.
- Квоты: Globalping — 500 тестов/ч на аккаунт `[V]`; Atlas — ≤ 1 млн кредитов/сутки как предел расхода, при этом кредиты нужно заработать `[V]`.
- Результаты у обоих провайдеров публичны `[V]`.
- ToS Hetzner запрещает «scanning of foreign networks» и не отличает его от traceroute. Поэтому собственные probes на наших VM исключены `[V]`.

**Точность** (routing §5; architect §3.4.4):
- Инференс AS-пути: точное совпадение 3–35% `[V]`, современная точность не измерена.
- Видимость AS-связей коллекторами: ≤ 57% (RIS+RV) и 72,3% (пять проектов), данные 2019 года `[S]`.
- Geo-IP для роутеров ненадёжен `[S]`. Geohint в rDNS есть лишь у 8,8% роутеров `[V]`.
- Nautilus top-1 ≈ 77% — на отобранной выборке `[S]`.
- MPLS-невидимость, ECMP, ICMP rate limiting.
- **Физический путь — всегда реконструкция с confidence.**

---

## 2. Реестр противоречий между отчётами

Статусы:
- **закрыто фактом** — расхождение снято первоисточником;
- **→ D-xx** — предложено решение (`proposed`);
- **→ C-xx** — вынесено как спорное.

| # | Тема | Позиции (роль → позиция) | Доказательства | Статус |
|---|---|---|---|---|
| 1 | Основной провайдер on-demand измерений | routing → Globalping основной, Atlas — fallback после письменного разрешения RIPE NCC (R4). architect → абстракция Atlas + Globalping, Globalping в `commercial` — после ToS (R5). security → в основном **чтение** существующих публичных измерений Atlas, on-demand ограничен; Globalping через OAuth per-user / BYO-token (§4.2, §13). data → Globalping и/или собственные, Atlas — после разрешения (R14) | Atlas T&C ст. 4.5 `[V]`. ToS Globalping от 2026-11-06 прочитан (см. п. 13). Серверный токен — 500 тестов/ч на всю платформу `[V]`. Модель MVP: 500 запросов/сутки × 6 тестов = 3 000 из 12 000 бесплатных `[E]` (routing §D) | **→ C-01** (провайдер и модель квот); политика — D-11 |
| 2 | RIS Live в MVP | routing → RIS Live в prod-стеке (R2). data → MVP: RIS Live для watchlist + догрузка MRT (§3.7.2). architect → стриминг с Phase 2 (R6). backend → stream-consumer в Phase 2 (§3.11) | Цель свежести MVP ≤ 10 ч достижима пакетно: RouteViews RIB — 2 ч, RIS bview — 8 ч `[V]`. Детектор изменений сам routing относит к Phase 2 (R13, §D). RIS Live без SLA, медленных клиентов отключает, аутентификация «may change» `[V]` | **→ C-09**; решение по загрузке — D-12 |
| 3 | Кеш и очередь | backend → in-process + PG-кеш, Valkey по триггерам, очередь procrastinate (R7, R9). performance → Redis для результатов API в MVP (R7, R11). devops → Redis на app-VM как «кеш/очередь» (§3.1, §3.11). security → GCRA rate limiting на Redis (§9, §14 п. 18) | Redis 8 — RSALv2/SSPLv1/AGPLv3; Valkey 9.2 — BSD-3 `[V]` (backend §3.8). Распределённый rate limiting backend сам называет триггером для Valkey | **→ C-06**; очередь — D-04, кеш — D-05 |
| 4 | Локальная копия PeeringDB | backend → «только локальное зеркало», без runtime-запросов (R11). infra → peeringdb-py как staging + ETL, письменный запрос до старта (§B.1, §D.1). product → «без массовой локальной копии без разрешения» (R3). geospatial → письменное разрешение до загрузки в PostGIS/PMTiles (§5) | AUP: хранение — только для одобренных операционных целей, в том числе «Internet research and analysis»; «any other commercial application» исключено; bulk-передача — с одобрения `[V]` (проверено 14.12). Лимит API — 20–40 запросов/мин `[V]`, поэтому точечные runtime-запросы для карты нереализуемы | **→ C-07** |
| 5 | AS relationships | infra → CAIDA AS-rel в MVP после письменного подтверждения, свой вывод — Phase 2. routing → собственный инференс AS-Rank на своих RIB, CAIDA только для QA (R7). data → CAIDA `commercial_use=blocked` до лицензии UCSD, срок 1 год, purge (R9a) | Позиция data опирается на **Master AUA**. Каталог AS Relationships ссылается на **Public AUA** (п. 12) | **→ C-03** |
| 6 | Лицензионный режим и монетизация | product → старт бесплатный/некоммерческий, платные функции — после разрешений (R4). architect → режимы `community`/`commercial` конфигурацией (R3). data/infra → вопрос к заказчику | infra `[E]`: бесплатный тариф коммерческого продукта, рассчитанный на апсейл, по смыслу NC, вероятно, тоже коммерческий (§D.3) | **→ C-02**; механизм — D-14 |
| 7 | Версия PostGIS / PostgreSQL | data → PG 18 + PostGIS 3.6 (R1). geospatial → PostGIS 3.7.x, 3.6.4 допустим (R1). devops → PG 18 (или 19) + PostGIS 3.7 (R3) | PostGIS 3.7.0 от 2026-10-30 требует «GEOS 3.10+, PostgreSQL 14-19, Proj 6.1+» `[V]` https://postgis.net/news/. PG 18 поддерживается до 2030-11-14 `[V]` (data). Совместимость h3-pg с 3.7 — `[U]` | **Закрыто фактом** → D-06: PG 18 + PostGIS 3.7.x (пин минорной версии) |
| 8 | Развёртывание | devops → 2 VM + Compose + Kamal (R1). performance → «один API-пул + PG + Redis + CDN» (R11). architect → runtime-роли api/ingest/measure/tiles (R1) | Противоречия по сути нет: роли — это процессы и контейнеры из одного образа, их можно разложить по 2 VM. Риск: Hetzner CPX22/32/42 «unavailable» на 2026-12-14 `[V]` (devops) | → **D-02, D-15** |
| 9 | Слой подводных кабелей | infra → лицензия TeleGeography; без бюджета — без слоя или OSM «incomplete» (§D.1). product → кабели — Must в MVP, «открытый набор» (§8.1, R3). geospatial → слой за feature-flag до лицензии (§4) | В OSM ≈ 62 landing stations из ≈ 1 900–1 930 (≈ 3%) `[E]` (infra §B.7). Публичные JSON submarinecablemap.com не лицензированы `[V]` | **→ C-04** |
| 10 | Физический путь в MVP | architect → базовая форма (hop'ы с геолокацией), кабели — Phase 2 (R4). routing → только для measured, top-3 кабеля (R9), но в §D «кабельные гипотезы — Phase 1.5–2». frontend → физические маршруты — Phase 2 (§15). product → Should | Nautilus top-1 ≈ 77% на 328 отобранных линках `[S]`. Без кабельных данных (п. 9) кандидатов нет | **→ C-05** |
| 11 | Роль deck.gl | geospatial → нативные слои MapLibre, deck.gl «только по необходимости» (R5). frontend → deck.gl 9.4 lazy для массовых слоёв (R3), но в этапности deck.gl-слои связей — Phase 2 (§15). performance → MapLibre + deck.gl (lazy) (R1). Маршруты — нативные слои MapLibre (все согласны) | GlobeView deck.gl экспериментален `[V]`; в 9.4.2 на WebGPU нет интерливинга `[V]` (frontend). Связи в MVP по LOD — top-N ≤ 150–300 (performance §3.3.1) | **→ C-08** |
| 12 | Какое соглашение CAIDA действует | data → Master AUA: лицензия на 1 год, только некоммерческое использование и «commercial internal testing», удаление копий (по verif/data #13c, REFUTED). infra/routing → Public AUA молчит о коммерции, «No license is granted for any other purpose» (verif/infra #10) | Страница каталога AS Relationships велит изучить «CAIDA Acceptable Use Agreement (AUA) for Publicly Accessible Datasets», о Master AUA на ней не говорится `[V]` https://www.caida.org/catalog/datasets/as-relationships/. В Public AUA (обновлена 2022-08-11): лицензия «limited, non-exclusive, non-transferable, non-assignable, and terminable … in accordance with this Public Agreement»; «No license is granted for any other purpose and there are no implied licenses»; цитирование и отчёт о публикациях обязательны. Срока, обязанности удаления и явной коммерческой оговорки **нет** `[V]` https://www.caida.org/about/legal/aua/public_aua/ | **Закрыто фактом.** Для публичных наборов (AS-rel, AS2Org) действует Public AUA. Довод data о сроке 1 год и purge относится к непубличным наборам. Общий вывод не меняется: явного коммерческого гранта нет → C-03. AS Rank API и архив PeeringDB у CAIDA — `[U]` |
| 13 | Прочитан ли ToS Globalping | architect, security → ToS не прочитан, `[U]`, блокер для платных тарифов. routing → прочитан в репозитории оператора, effective 2026-11-06 `[V]` | Перепроверено 14.12 `[V]` https://github.com/jsdelivr/globalping/blob/master/docs/terms/Terms%20of%20Use.md:<br>§3 — Measurement Data публичны;<br>§5 и §6.3 — запрет обхода лимитов «additional accounts, IP addresses, probes, or any other means»;<br>§6.8 — запрет security-тестирования, диагностика разрешена;<br>§9 — запрет коммерции только для consumer;<br>явной лицензии на перераспространение результатов **нет**;<br>§6.3 — custom limits «for legitimate projects»; контакт legal@globalping.io | **Закрыто фактом.** Коммерция для business-пользователя не запрещена. Письменное подтверждение показа результатов в платном продукте остаётся задачей SP-01 |
| 14 | Commercial Terms RouteViews | product → «содержание не прочитано» `[U]` (§8.3). data → условия `[U]` (§3.1.2). architect, routing → прочитаны: атрибуция, логотип, boilerplate, без платы и регистрации, отзывно `[V]` | architect §3.4.3, §8; routing §A.1 | **Закрыто фактом** в пользу `[V]`. Расхождение ссылок BY и BY-SA на странице остаётся `[U]` (SP-01) |
| 15 | Модель квот Globalping | routing → серверный аккаунт + credits + договорённость о лимитах; оркестрация браузеров пользователей ради суммарной квоты — риск по §5. security → OAuth2 per-user (scope `measurements`) или BYO-token предпочтительны, серверный токен — fallback | OAuth per-user — официальный механизм spec `[V]` (security §4.2), это не обход лимитов. Минус — трение: у пользователя должен быть аккаунт Globalping `[E]` | **→ C-01** |
| 16 | Модель нагрузки | architect → DAU 1 500, всплеск 1 000 сессий / 200 API RPS / 3 000 тайлов/с (§3.3.1). performance → DAU 2 000, пик 15 API RPS / 94 тайла/с (§3.5). devops → 150–300 DAU, 1–5 RPS (§3.1) | Все цифры `[E]`. Расхождение — в проектной точке: всплеск против обычного пика | → **D-24** |
| 17 | Лимиты линий и объектов на клиенте | architect → ≤ 50 тыс. линий desktop / ≤ 10 тыс. mobile (§3.3.3). geospatial → ≤ 10 тыс. / 2 тыс. видимых линейных фич (§3.4.3). performance → soft/hard 2 000/5 000 и 500/1 500 (§3.6) | Всё `[E]`, на реальных устройствах не замерено. Метрики разные: «все отрисованные линии, включая тайлы» против «связей» | → **D-24**; калибровка в SP-04 |
| 18 | Аккаунты в MVP | backend → «Account/keys — Phase 3, MVP — анонимный доступ» (§3.12). architect → минимальный аккаунт для измерений (R11). security → измерения только подтверждённым пользователям (§14 п. 2). product → аккаунты — Should | Квоты на пользователя — основная защита от злоупотреблений (architect S-09; security §5.3) | → **D-17** (минимальный аккаунт в MVP) |
| 19 | Оркестрация пакетной загрузки | data → cron/APScheduler + идемпотентные CLI + `ingest_run`, позже Dagster (R12). backend → периодические задачи procrastinate (§3.7) | procrastinate поддерживает периодические задачи и locks `[V]` (backend §3.7). Второй планировщик не нужен | → **D-04** |
| 20 | Статические PMTiles со слоем PeeringDB = bulk-раздача (новая находка) | geospatial, devops → IXP и facilities статикой PMTiles на CDN. infra, data → не отдавать данные PeeringDB «массово» и не реэкспортировать bulk | Файл PMTiles скачивается целиком любым клиентом по HTTP Range. По сути это публичная выгрузка всего набора, а AUP запрещает «passed on in bulk … unless approved» `[V]`. До одобрения PeeringDB это противоречит обеим позициям сразу `[E]` | **→ C-07** (публичный показ — после ответа PeeringDB) |
| 21 | Инферированный AS-путь A→B в MVP (новая находка) | routing → в MVP «Да (с confidence)», нужна лицензионно чистая as2rel (§D). architect → `LOGICAL_INFERRED` — Phase 2 (R4). product → Must «логический маршрут из RIS/RouteViews» без уточнения | Без инференса путь «из A» есть только для AS, которые видны коллекторам (~1,1% AS) `[E]`; иначе — путь от ближайшего vantage. Инференс требует отношений AS (п. 5) | **→ C-10** |
| 22 | Агрегирование confidence по маршруту | frontend → агрегированный confidence = минимум (R6). routing → взвешенное геометрическое среднее + `weakest` + `coverage`; уровень понижается, если `weakest < 0,2` (§C) | Обе модели — `[E]`, калибровка в Phase 2 | → **D-21**: API отдаёт `score`, `level`, `weakest`, `coverage`, `basis`; UI показывает `level` и слабейшее звено |
| 23 | Число маршрутов в MVP | frontend → «один–три маршрута» (§15). product → Free: 1–3 маршрута, Compare для двух (§8.2.2). architect → ≤ 10 одновременно (§3.3.1). ТЗ → «несколько независимых маршрутов», Phase 1 | ТЗ §8 Phase 1 включает multi-route и сравнение | → **D-19**: техническая ёмкость ≤ 10 (desktop) / ≤ 5 (mobile) `[E]`; тарифные лимиты — отдельно |
| 24 | Каскад геолокации hop'ов | routing → IXP LAN → Hoiho → RTT → **IPmap** → geo-IP (R8). infra → geofeed → IXP-префикс → **IPmap после письменного разрешения** → hostname → DB-IP → страна RIR (§D.1). data → geo-IP для hop'ов не использовать (R11) | IPmap — уровень B: явного права на перераспространение нет (ToS RIPE ст. 3.5) `[V]`. Лицензия Hoiho — `[U]` (routing §5) | → **D-22** |
| 25 | Частота загрузки RIB | data → RIS bview / RV RIB раз в сутки (§3.7.2). architect → staleness MVP ≤ 10 ч (§3.3.4) | Суточная загрузка нарушает цель ≤ 10 ч | → **D-12**: не реже раза в 8 ч |
| 26 | Граф AS в памяти | backend → NetworkX для прототипа, rustworkx для горячих путей (R5). performance → не networkx на горячем пути, CSR; при 4 воркерах networkx ×4 по 0,2–0,4 ГБ `[E]` (§3.4.2). data → граф в памяти backend (R3) | Порядок rustworkx > NetworkX по скорости подтверждён `[S]` (backend) | → **D-07** |
| 27 | Бюджет | architect → потолок ≤ €1 500/мес, диапазон 250–1 450 (§3.3.6). devops → MVP ≈ 140–170 USD/мес, рост 650–760 (§3.10) | Не противоречие: потолок против оценки. Лицензии данных не оценены `[U]` | → **D-20** |
| 28 | Подложка карты в MVP | geospatial → OpenFreeMap в MVP, Protomaps self-host до публичного запуска (R9). devops → Protomaps PMTiles в R2 с самого начала (§3.1, R5) | OpenFreeMap — без SLA `[V]`; Protomaps рекомендует копировать сборку в свой бакет `[V]` | → **D-08** |

---

## 3. Предлагаемые решения (все — `proposed`)

Формат: **решение → обоснование (ссылки) → отклонённые альтернативы → связи**. Решения, зависящие от спорных вопросов, ссылаются на C-xx и опираются на мою текущую склонность. Её можно пересмотреть на Stage 4.

### D-01. Архитектурный стиль и декомпозиция на модули

- **Решение.** Modular monolith на одной кодовой базе с bounded contexts BC1–BC11 из architect §3.8.1. Модули — Python-пакеты:

  | Bounded context | Пакеты |
  |---|---|
  | BC1 Source Registry & Ingestion | `sources`, `ingest` |
  | BC2 Infrastructure Catalog | `catalog` |
  | BC3 Routing Intelligence | `routing` |
  | BC4 Measurement | `measurements`, `integrations` |
  | BC5 Geolocation & Path Inference | `geo`, `physical` |
  | BC6 Route Analysis & Comparison | `routes` |
  | BC7 Temporal History | `history` |
  | BC8 Map Delivery | `tiles` |
  | BC9 Search | `search` |
  | BC10 Identity & Workspace | `identity` |
  | BC11 Platform Edge | `edge` |

  Правила границ:
  - модуль владеет своими таблицами (схема БД на модуль);
  - чужие данные читаются только через публичный интерфейс модуля или read-модель;
  - между ролями — только очередь задач и outbox, без синхронных RPC;
  - во внешний мир ходит только `integrations` (architect §3.6.3; backend §3.11).

  Границы проверяют архитектурные тесты в CI (fitness functions из architect §3.6.4).
- **Обоснование.** Гибрид получил лучшую оценку: C 4,25 против A 3,75, D 3,50, B 3,40 `[E]` (architect §3.6.2). Модули совпадают у architect (BC) и backend (§3.11), различаются только имена. Ядро продукта — BC5 и BC6.
- **Отклонено.**
  - Микросервисы: непосильная эксплуатация для 2–5 инженеров; ТЗ §12 п. 2.
  - Serverless: модель FaaS без состояния не подходит для стриминга и графа в памяти (architect §3.6.1).
  - «Чистый» монолит в одном процессе: тяжёлая загрузка конкурирует с API за ресурсы, ключи провайдеров лежат рядом с публичным API.
- **Связи:** D-02, D-15.

### D-02. Runtime-роли

- **Решение.** Один Docker-образ, несколько команд запуска:

  | Роль | Назначение | Фаза |
  |---|---|---|
  | `api` | FastAPI, stateless, ≥ 2 реплики для zero-downtime деплоя | MVP |
  | `worker-ingest` | Пакетная загрузка, нормализация, публикация `DatasetVersion`, сборка PMTiles (роль `tiles` из architect объединена с ingest в MVP) | MVP |
  | `worker-measure` | Изолированная очередь; **единственная** роль с ключами Globalping/Atlas; egress-allowlist | MVP |
  | `scheduler` | Периодические задачи procrastinate | MVP |
  | `stream` | RIS Live | Phase 2 (C-09) |
  | `martin` | Динамические тайлы | Phase 2 |

- **Обоснование.**
  - Изоляция тяжёлых нагрузок и секретов (architect S-05, S-09; security §11.1, §14 п. 21).
  - Отдельный `tiles` в MVP не нужен: все слои статические и малые — < 300 тыс. объектов, overlay 5–30 МБ `[E]` (geospatial §3.8).
  - Позиция performance «один API-пул» совместима: это одна роль `api` с N репликами.
- **Отклонено.** Отдельный сервис на каждый контекст. Один процесс «всё в одном»: ключи провайдеров оказались бы в процессе публичного API.
- **Связи:** D-04, D-15, D-17.

### D-03. Backend: язык, фреймворк, гибрид

- **Решение.**
  - Стек: Python (3.12–3.14, минорная версия пинится в образе; выбор — Stage 4 по наличию wheels для pybgpkit-parser и rustworkx `[U]`), FastAPI, Pydantic v2, SQLAlchemy 2.x + asyncpg, httpx.
  - Rust — только как зависимость: `bgpkit-parser` (MIT) через `pybgpkit-parser` или CLI. Собственного нативного сервиса в MVP нет.
  - Тонкие собственные httpx-клиенты провайдеров. `cousteau`, `sagan`, `igraph` (GPL) не используются. LGPL-зависимости (`pytricia`, `psycopg`) фиксируются в реестре лицензий.
- **Обоснование.**
  - Профиль нагрузки I/O-bound, у Python сильная экосистема домена и GIS (backend §3.2, R1).
  - Парсинг RIB в Rust-библиотеке быстрый: 55,8 млн элементов за ~2 с по бенчмарку авторов. End-to-end на порядок медленнее `[E]`, замер — в SP-03 (backend R2, R3).
  - Требования CLAUDE.md заказчика к FastAPI-проектам (документация на русском, OpenAPI-метаданные) учитываются в D-18.
- **Отклонено.**
  - Go или Rust для всего backend: дорогая разработка доменной логики, графов и GIS.
  - Отдельный Rust/Go ingest-сервис с MVP. Вводится по триггерам backend §3.6: цикл RIB > 15 мин, firehose > 5 тыс. сообщений/с, near-real-time детекция.
  - Node/TS.
- **Связи:** D-07, D-12.

### D-04. Фоновые задачи и очереди

- **Решение.**
  - Очередь: **procrastinate** на PostgreSQL. Очереди: `ingest`, `tiles`, `measure-globalping`, `measure-atlas`, `compute`, `default`; параллелизм ограничивается на уровне воркеров.
  - Запись измерения и постановка задачи — в одной транзакции.
  - Периодические задачи — тоже procrastinate (APScheduler и cron не нужны). Каждая загрузка — идемпотентная функция `run(source, partition_key)`, доступная и как CLI. Состояние — `ingest_run` + `pg_advisory_lock` (data §3.7.2, §3.8.2).
  - Прогресс измерений: `measurement_event` + `LISTEN/NOTIFY` (в NOTIFY только id).
  - Брокеров нет: ни Kafka, ни RabbitMQ, ни NATS в MVP. Dagster — по триггерам data §3.7.2 (> 10 партиционированных пайплайнов, годовые backfill, ≥ 2 data-инженера). Temporal — не раньше Phase 3.
- **Обоснование.** БД уже есть. Нагрузка — сотни задач в минуту `[E]` (architect ADR-013; backend §3.7). arq — в режиме maintenance-only `[V]`. Один планировщик вместо двух снимает противоречие из п. 19 реестра.
- **Отклонено.** Celery + брокер в MVP (лишняя инфраструктура; это fallback). Kafka (оправдан только для многопотребительской ретенции firehose). APScheduler параллельно с очередью.
- **Связи:** C-06 (очередь не зависит от выбора KV).

### D-05. Кеширование

- **Решение.** Четыре уровня, порт `Cache` в коде с первого дня:

  | Уровень | Что | Как |
  |---|---|---|
  | L0 — CDN/HTTP | Тайлы, статика, публичные GET | Тайлы иммутабельны, версия в имени файла; манифест `current.json` с коротким TTL. Публичные GET: `s-maxage` 60–300 с + `stale-while-revalidate` + ETag. Персональные и измерительные ответы — `private, no-store` |
  | L1 — in-process | Справочники, карточки, LPM | LRU/TTL 1–60 с |
  | L2 — Valkey (C-06) | Результаты route/compare, счётчики rate limit (GCRA), fan-out SSE между репликами | Ключ `(type, params, dataset_version)`, TTL 5–60 мин |
  | PG-таблица `external_response_cache` | Ответы внешних API | single-flight, stale-if-error |

  Инвалидация — сменой `dataset_version` или `graph_version`, а не purge. Результаты измерений: дедуп по (уровень probe, AS источника, /24 цели), TTL 15–60 мин; результат старше 30 мин всегда показывается с возрастом.
- **Обоснование.**
  - Цель hit ratio тайлов ≥ 90–95% `[E]` (performance §3.4.3; architect S-05).
  - Кеш вычислений по версии данных (backend §3.8).
  - TTL измерений (security §5.6; routing §D).
- **Отклонено.** Redis 8: RSAL/SSPL/AGPL требуют юридической оценки. Dragonfly: DSAL. Redis для тайлов. Purge-инвалидация CDN.
- **Связи:** C-06.

### D-06. Хранилище по классам данных

- **Решение.** Одна СУБД на MVP: **PostgreSQL 18 + PostGIS 3.7.x** (пин минорной версии; 3.6.x — запасной вариант, если не подтвердится совместимость h3-pg). Плюс S3-совместимое object storage. Совместимость PG 18 / PostGIS 3.7 / h3-pg / pg_partman проверяется на целевом образе в Phase 0.

| Класс данных | Хранилище и структура в MVP | Обоснование | Пересмотр (триггер) |
|---|---|---|---|
| **Геообъекты** (facility, IXP, город, landing point, кабель, страны) | PostGIS `geometry(…,4326)` + явные касты к `geography` для метров; GiST; `pg_trgm` по названиям. Обязательные `geo_precision`, `accuracy_radius_m`, `geo_source`, `geo_confidence`. Публикация — производные PMTiles (D-08) | < 300 тыс. объектов `[E]` (geospatial §3.8.1, R1, R2) | Нет |
| **AS и IP-префиксы** | `asn bigint`, `prefix cidr` + **GiST `inet_ops` (указывать явно)**. LPM — `prefix >>= $ip ORDER BY masklen DESC LIMIT 1`. In-process trie (`pytricia`, LGPL) — для батчей. Индексы `btree_gist` по `inet/cidr` не создавать | ~1,4 млн префиксов `[V]`; `inet_ops` не является default ни в одной версии `[V]`; в PG 19 `btree_gist` по inet/cidr блокирует `pg_upgrade` `[V]` (data §3.4.2) | LPM > сотен тысяч IP/с → compiled trie (performance PoC 4) |
| **BGP relationships / смежность AS** | `as_link(asn_a < asn_b, rel_type, rel_source, valid daterange, n_collectors, source_id, confidence)` + exclusion constraint. В MVP `rel_source` = `bgp_observed` (смежность); типы отношений — по C-03 | data §3.4.1 | Граф > 10 млн рёбер по многим датам |
| **Network connections** (логические, IXP-членство, кабельные, агрегированные) | Типизированные таблицы + VIEW `network_connection`. Агрегаты страна↔страна и город↔город — materialized views (обновляются после ETL) → PMTiles | data §3.4.1; performance §3.4.3 | — |
| **История** | SCD2 / интервалы присутствия (`valid_from/valid_to`, `daterange`, `first_run_id/last_run_id`), path epochs, суточные агрегаты. Сырые снимки PeeringDB и других — gzip в object storage. **Сырые BGP updates не хранить.** Сбор — с MVP, интерфейс — Phase 2 | 0,3–1 млрд сообщений/сутки `[E]`; PG за 5 лет — 25–45 ГБ `[E]` (data §3.6, R4, R5); свои измерения задним числом не восстановить (architect R10) | ClickHouse — по порогам data §3.5 (> 10⁹ строк/мес, > 300–500 ГБ, p95 > 2 с) |
| **Измерения** | `measurement`, `measurement_event`, нормализованные hop'ы + сырой `jsonb`. Секции по месяцу (pg_partman). Сырьё хранится 90 дней, затем остаётся сводка (AS-path, RTT, число hop'ов) | data §3.6.2; backend §3.10 | > 300–500 ГБ/год |
| **Результаты маршрутов** | Вычисленные `RouteResult` — кеш L2 с TTL. Сохранённые и разделяемые — PG (`route_snapshot` со ссылками на версии наблюдений, `snap_id` для permalink) | performance §3.5; frontend R9 | — |
| **Сырые загрузки** (MRT, дампы) | Object storage, 7–14 суток транзитом. Архивы RIS и RV остаются у источников и при необходимости перезагружаются (backfill) | data §3.6.2 | — |
| **Реестр источников и лицензий** | `data_source`, `dataset_version`, `license_profile` (`license_code`, `commercial_use`, `api_redistribution`, `share_alike`, `attribution_text`, URL и checksum условий) | infra §D.5; architect R3 | — |

- **Отклонено.**
  - Neo4j CE (GPLv3, без HA), Memgraph (BSL).
  - TimescaleDB в MVP: ключевые функции под TSL, ограничение «as a service» `[V]`.
  - ClickHouse в MVP.
  - PG 19 сейчас: AGE поддерживает только PG ≤ 18 `[V]`; совместимость расширений — `[U]`.
  - ip4r.
  - Отдельная гео-БД.
- **Связи:** D-07, D-08, D-12.

### D-07. Работа с графом

- **Решение.**
  - Графовой БД нет. Граф AS (~80 тыс. узлов, 10⁵–10⁶ рёбер `[E]`) строится из `as_link` для текущей `dataset_version` в CSR-представлении через **rustworkx**. NetworkX — только для офлайн-аналитики и прототипов.
  - Граф загружается в процесс, которому нужен, — `api` или `worker-compute` — с ключом `graph_version`. Результаты кешируются по `(src, dst, graph_version)`.
  - Если RSS графа × число реплик выходит за бюджет (performance PoC 3: ≤ 300 МБ, p95 пути ≤ 100 мс), граф выносится в отдельный процесс-роль.
  - Ad-hoc запросы глубиной ≤ 3 — рекурсивные CTE. Apache AGE — запас.
  - В MVP граф нужен для соседей, cone и сборки наблюдаемых путей. Valley-free инференс и k-альтернативы — Phase 2 (C-10). Failure impact — Phase 3, асинхронно, с меткой «нижняя граница связности» (routing R14).
- **Обоснование.**
  - CSR ≈ 6–25 МБ против 0,2–0,4 ГБ у networkx на процесс `[E]` (performance §3.4.2).
  - Запросы алгоритмические, над всем графом, а не «глубокие по свойствам» (data §3.4.3).
- **Отклонено.** Neo4j/Memgraph. NetworkX на горячем пути. `igraph` (GPL). All-pairs предрасчёт (6,4·10⁹ пар).

### D-08. Тайловый конвейер и базовая карта

- **Решение.**
  - **Статические слои** (IXP, facilities, кабели, landing points, страны, города cities15000, агрегаты связей):
    1. `worker-ingest` выгружает слой из PostGIS в GeoJSONSeq;
    2. Tippecanoe собирает версионированный `overlay-YYYYMMDD.pmtiles`;
    3. файл публикуется в Cloudflare R2 за Cloudflare CDN;
    4. короткоживущий манифест `current.json` переключает версию атомарно.

    В тайлах — минимум свойств: id, тип, precision и 2–3 метки. Детали объекта — отдельным запросом к API по id.
  - **Динамические слои** (история, измерения, фильтры по времени) — Martin 2.x поверх PostGIS function sources, Phase 2.
  - **Маршруты пользователя** — GeoJSON из API, не тайлы.
  - **Базовая карта:** собственная выборка Protomaps basemap (z0–10, для выбранных регионов +z11–12) в R2 до публичной беты. OpenFreeMap — только в dev и на раннем этапе через конфигурируемый `BASEMAP_STYLE_URL`. Тайловый сервер OSM не используется. Глифы и спрайты хостятся у себя (`[U]`: состав и кириллица — в spike).
- **Обоснование.**
  - Слои малы и меняются не чаще раза в сутки, поэтому сервер тайлов в MVP не нужен (geospatial §3.3.1, R3).
  - PMTiles требует только HTTP Range; в CORS нужно отдавать `ETag` `[V]` (geospatial §3.3.3).
  - R2: egress $0, хранение $0,0185/ГБ·мес с 2027-01-01 `[V]` (performance §3.4.3).
  - OpenFreeMap без SLA `[V]`.
  - Кеш Cloudflare для range-запросов PMTiles — `[U]`, проверяется в PoC (devops R5).
- **Отклонено.** Martin для всего (лишний компонент в MVP). pg_tileserv и Tegola (активность `[U]`). MapTiler, Stadia, CARTO (дорого при росте или ограничения free-тарифа `[V]`). Тайлы OSMF (политика `[V]`). GeoJSON по viewport для больших слоёв.
- **Связи:** C-04, C-07 (публикация слоёв PeeringDB и кабелей), D-13.

### D-09. Frontend-фреймворк и рендеринг карты

- **Решение.**
  - **Каркас:** React 19 + TypeScript strict + Vite 8, SPA на CDN.
  - **Состояние:** TanStack Query (сервер) + Router (URL как источник состояния) + Zustand vanilla (UI).
  - **Карта:** MapLibre GL JS 6.x с пином минорной версии.
  - **Маршруты:** нативные слои MapLibre — один GeoJSON-source + фиксированный набор слоёв, `updateData` diff, `feature-state` для hover.
  - **Визуальная грамматика:** цвет = маршрут (выбирает пользователь), паттерн линии = `kind`, прозрачность и ореол = confidence.
  - **Проекция:** Mercator по умолчанию; globe — опция только на desktop.
  - **deck.gl:** в MVP не подключается, ленивый чанк с Phase 2 (C-08).
  - **i18n и a11y:** RU/EN (Lingui), WCAG 2.2 AA для панелей, табличная альтернатива карте.
  - **Mobile:** уровни деградации A–D, DPR ≤ 2, один WebGL-контекст.
  - **SEO-оболочка** для `/as/{asn}` и `/ix/{id}` — Phase 1.5.
- **Обоснование.**
  - Ядро продукта — клиентский WebGL, SSR ему ничего не даёт (frontend §4, R1).
  - Маршруты — малые данные (≤ 10 × ~500 вершин `[E]`), а нативные слои работают с globe без экспериментальных путей (frontend §6.1; geospatial R5).
  - Бюджеты первой загрузки: initial JS ≤ 500 КБ gz на mobile (performance §3.6; architect §3.3.3).
- **Отклонено.**
  - Next.js или TanStack Start — пока SEO не KPI №1.
  - Mapbox GL JS: проприетарная лицензия v2+, биллинг за map loads.
  - Cesium (1,78 МБ gz), Leaflet и OpenLayers на объёмах ≥ 50 тыс., globe.gl, kepler.gl (latest — alpha), кастомный Three.js.
  - Отдельный source на каждый маршрут.
- **Связи:** C-08, D-24.

### D-10. Каноническая модель маршрута и типы маршрутов в MVP

- **Решение.**
  - **Конверт.** Общий конверт `PathObservation`: `kind`, `granularity` (IP | router | AS | IXP | city | facility), `vantage_point` (provider, probe_id, `level` L0–L5, `substitution`), `observed_at` / `valid_as_of`, `provenance[]` (source, `dataset_version`, license_profile), `confidence {score, level, weakest, coverage, basis}`.
  - **Payload.** Свой для каждого `kind`, в своих таблицах и схемах. Это объединяет позиции architect (единая модель с дискриминатором) и routing (отдельные сущности с `method`).
  - **Значения `kind`:**

    | `kind` | Смысл |
    |---|---|
    | `LOGICAL_OBSERVED` | BGP-путь, наблюдаемый у peer коллектора |
    | `LOGICAL_INFERRED` | Инферированный путь (набор top-k кандидатов) |
    | `MEASURED` | Traceroute |
    | `PHYSICAL_INFERRED` | Гипотеза физического пути |
    | `PROJECTION` | Проекция на общий уровень детализации для сравнения |

  - **Правило сравнения.** Маршруты разных `kind` сравниваются только через `PROJECTION` на общий `granularity` (AS / IXP / город). Гибридных линий без пометки нет.
  - **В API** это discriminated union (OpenAPI `oneOf` + `discriminator: kind`).
  - **MVP:**
    - `LOGICAL_OBSERVED` — с явной подстановкой ближайшего vantage и уровнем;
    - `MEASURED` — асинхронно, только при наличии probe уровня ≤ L5, иначе «измеренного пути нет»;
    - `PHYSICAL_INFERRED` в базовой форме (C-05);
    - `PROJECTION`.
  - **Phase 2:** `LOGICAL_INFERRED` (C-10).
- **Обоснование.**
  - Ключевое доменное правило ТЗ становится проверяемым: контрактные тесты и визуальная регрессия, S-01 (architect §3.1, R2; routing R1, R5, B.7).
  - Frontend и backend уже разделяют типы: frontend §7.2; backend §3.12 — «разные типы ресурсов».
- **Отклонено.** Единый `Route` без типа (нарушает ТЗ). Полностью несвязанные модели без общего конверта (сравнивать трудно).
- **Связи:** C-05, C-10, D-21.

### D-11. Провайдеры и политика измерений

- **Решение.**
  - **Принцип.** Платформа **сама пакетов в чужие сети не шлёт**: ни с VM Hetzner, ни собственными probes в MVP.
  - **Провайдеры.** Единый адаптер `MeasurementProvider`. Квоты он читает из API провайдера (`GET /v1/limits`, `max_daily_credits`); отказ в создании измерения — штатная ветка.
    - Основной провайдер — **Globalping** через серверный аккаунт NetScope: токен, докупка кредитов ($1 = 4 000 тестов `[V]`), запрос custom limits (C-01).
    - Адаптер **RIPE Atlas** реализуется, но в `commercial` включается только после письменного разрешения RIPE NCC (ст. 4.5). В `community` — на собственных кредитах.
  - **Политика:**
    - только ping и traceroute, фиксированные пресеты, одна цель на запрос;
    - только зарегистрированные пользователи;
    - анти-сканерный конвейер «ворот» security §5.1: канонизация, deny-list IANA, allowlist v6 `2000::/3`, «цель покрыта префиксом из нашей RIB», opt-out, глобальные и per-user квоты во внутренней валюте MC, sweep-детектор в shadow-режиме;
    - кеш и single-flight;
    - post-check результата;
    - kill-switch на провайдера;
    - суточный бюджет кредитов с алертами;
    - credit ledger.
  - **Прозрачность.** Подбор probe по L0–L5 с уровнем в UI. Предупреждение «цель и результат станут публичными» (Globalping ToS §3; Atlas `is_public=true` по умолчанию `[V]`). Метка `netscope:<hash(user_id)>` в измерении.
- **Обоснование.**
  - Ёмкость: 12 000 бесплатных тестов/сутки на аккаунт `[V]` против оценки MVP 3 000 тестов/сутки `[E]` (routing §D) и 750–2 000 результатов/сутки `[E]` (architect §3.3.1).
  - ToS Hetzner о сканировании `[V]` (devops §4 R11). Защита — security §5, §14.
- **Отклонено.** Синхронные измерения. Собственные probes в MVP. Измерения из браузеров пользователей ради суммарной квоты (риск по ToS Globalping §5, routing §A.6). Анонимные измерения. Типы `http`, `dns` и произвольные параметры.
- **Связи:** C-01, D-17.

### D-12. Загрузка BGP-данных: пакетно или стримом

- **Решение.**
  - **MVP — пакетно.** MRT из RIS и RouteViews парсится через bgpkit-parser (broker BGPKIT — для индекса файлов; BGPStream — запасной вариант).
  - **Vantage points.** Отбирается 50–100 разнесённых по миру full-feed peer'ов (ADR-015 / SP-03).
  - **Ритм.** RIB/bview — не реже раза в 8 ч (выравнивание по RIS bview; у RouteViews доступен 2-часовой шаг). Цель staleness MVP — ≤ 10 ч (architect §3.3.4).
  - **Публикация** новой `dataset_version` атомарна, с валидацией объёма и целостности (architect S-02, S-06; data §3.8).
  - **RIS Live** — Phase 2, роль `stream`: буфер, переподключение, досинхронизация из MRT updates, `?client=`, поле под токен (C-09).
  - **RIPEstat** — только в dev и прототипе. Данные RIPEstat не попадают в prod-хранилище и не комбинируются с другими источниками без письменного разрешения.
  - **Атрибуция** RIS и RouteViews генерируется для UI, API, экспорта и отчётов.
- **Обоснование.**
  - Интервалы: RIS bview — 8 ч, updates — 5 мин; RouteViews RIB — 2 ч, updates — 15 мин `[V]`.
  - Два независимых источника и локальная обработка страхуют от отзыва одного разрешения (routing R2, R3; data R8).
  - Суточная загрузка из data §3.7.2 нарушила бы цель свежести (реестр, п. 25).
- **Отклонено.** RIPEstat как основной backend (ToS ст. 3.3). bgp.tools и HE как основа. Стриминг с первого дня. Хранение сырых updates.
- **Связи:** C-09, D-06.

### D-13. Источники данных MVP по лицензионным уровням

- **Решение.** Политика уровней из infra §D.1 + реестр `data_source` + блокировка в ETL (источник с `commercial_use='no'` не грузится в prod в режиме `commercial`):

| Уровень | Источники | Использование в MVP |
|---|---|---|
| **A — брать сразу** | RIS MRT, RouteViews MRT (атрибуция, отзывно); RIR delegated stats; iptoasn (PDDL); IPinfo Lite (CC BY-SA, **отдельная таблица**, без массовой выгрузки); DB-IP Lite (CC BY); GeoNames (CC BY 4.0); Natural Earth (PD); Wikidata (CC0); OSM (ODbL, отдельные слои без построчного слияния); Protomaps basemap (ODbL Produced Work); RPKI VRP (Routinator/rpki-client); Globalping (ToS; business-использование) | Ядро BGP, IP→ASN/страна/город (только конечные точки, low confidence), города, страны, подложка, измерения |
| **B — нужно письменное разрешение (письма — в Phase 0, SP-01)** | PeeringDB (публичный показ и коммерция, C-07); CAIDA AS-rel / AS2Org (C-03); RIPE IPmap; RIPE Atlas (коммерция); RIPEstat (prod); Globalping (подтверждение показа результатов в платном продукте); Hoiho `[U]`; IX-F/IXPDB `[U]` | До ответа — разработка, внутренняя обработка и QA; публичный показ — по C-07 / C-03 |
| **C — платные** | TeleGeography Geocoded Data (C-04); MaxMind Commercial; IPinfo paid | Только по бюджету (D-20) |
| **Исключить** | Cloudflare Radar API (NC) — разве что внутренний бенчмарк; PCH (NC-SA); публичные JSON submarinecablemap.com и GitHub-копии; Infrapedia; ITU BBmaps; IP2Location LITE вне CC-перечня; скрейпинг HE и bgp.tools HTML | — |
| **Отложить** | AfTerFibre; MaxMind GeoLite в публичном контуре | До юридической оценки |

- **Обоснование.** infra §D.1–D.3; data §3.1.2; architect §3.4.3; product §8.3. Перепроверка CAIDA, Globalping и PeeringDB — реестр, п. 12, 13, 4.
- **Отклонено.**
  - Стратегия референса map.kmcd.dev один в один: Radar, TeleGeography, PeeringDB, CAIDA — почти все с ограничениями (architect §3.4.3).
  - Единая слитая БД без провенанса.
- **Связи:** C-03, C-04, C-07, D-14.

### D-14. Лицензионный режим продукта

- **Решение.**
  - **License-aware архитектура с MVP:**
    - реестр источников и `license_profile`;
    - провенанс на уровне набора и записи;
    - генератор атрибуции (логотип, ссылка, шаблонный текст) для UI, API, экспорта и отчётов;
    - **license watch**: URL условий, редакция или дата, checksum текста, плановая проверка с алертом;
    - флаги `commercial_use`, `api_redistribution`, `share_alike`.
  - **Два режима развёртывания:** `community` и `commercial`. Режим — конфигурация и feature gating, не форк. Источник отключается без изменения кода ядра за ≤ 1 рабочий день (architect S-12).
  - **Стартовый режим** — по C-02 (склонность: некоммерческий публичный запуск).
  - **Ограничения:** через публичный API не отдаются массовые выгрузки наборов уровня B/C и ShareAlike-наборов. Rate limit и пагинация не должны позволять выкачать набор.
  - **Юридический аудит** — до любых платных тарифов и до публичного API (Phase 3).
- **Обоснование.** Подавляющая часть ключевых источников ограничивает коммерцию. Даже разрешённые RIS и RouteViews отзывны. MaxMind меняет EULA в одностороннем порядке (редакция 2026-02-12) `[V]` (architect R3; infra §D.3; product R4, R11).
- **Отклонено.** «Сначала сделать, потом разбираться». Жёстко вшитая логика источников.
- **Связи:** C-02, D-13.

### D-15. Развёртывание и хостинг

- **Решение.**
  - **Оркестрация:** Docker Compose + Kamal 2.x, без Kubernetes и PaaS для ядра.
  - **Площадка:** Hetzner Cloud (HEL или FSN):
    - app-VM (класс CPX32: `api` ×2, `worker-ingest`, `worker-measure`, `scheduler`, Valkey, kamal-proxy, Alloy);
    - data-VM (класс CPX42: PG 18 + PostGIS 3.7, pgBackRest);
    - staging на почасовой VM.
  - **Края:** frontend — Cloudflare Pages/R2; тайлы — R2 + Cloudflare CDN.
  - **Бэкапы:** pgBackRest → Hetzner Object Storage + второй репозиторий у другого провайдера (R2 или B2); еженедельный автоматический restore-test; WAL-G — план Б.
  - **Сеть:** Cloud Firewall пропускает только IP Cloudflare на 443; SSH через WireGuard.
  - **HA** — ступени 0→3 (devops §3.8). В MVP — переживаемость за счёт CDN и read-only деградация, RTO ≤ 8 ч, RPO ≤ 24 ч (architect §3.3.5).
  - **Hetzner availability.** До закупки подтвердить доступность CPX22/32/42. Запасные варианты: AX42 (dedicated), OVH, DO.
- **Обоснование.** Стоимость в 3–4 раза ниже PaaS. k8s не окупается на 2–4 сервисах; критерии перехода — devops §3.3 (devops R1–R4, §3.10).
- **Отклонено.** Kubernetes и ArgoCD (≥ 3 из 6 критериев не выполнены). PaaS для ядра. AWS/GCP (×2–2,5 по цене `[E]`). Managed PG для MVP (дороже, поддержка PostGIS `[U]`). Одна VM «на всё» — только для закрытой беты.
- **Связи:** D-02, D-20.

### D-16. Наблюдаемость

- **Решение.**
  - **Сбор и хранение:** OpenTelemetry SDK + Grafana Alloy → Grafana Cloud Free (метрики, логи, трейсы). Ошибки — Sentry. Heartbeat'ы задач — Healthchecks.
  - **Логи:** структурные, с `request_id`.
  - **Метрики продукта с первого спринта:**
    - `data_age_seconds` по каждому источнику и SLO свежести (95% времени в пределах цели);
    - состояние очередей;
    - на провайдера: rate-limit hits, breaker state, остаток кредитов и расход по ledger;
    - доля попаданий в CDN.
  - **RUM на клиенте:** LCP/INP/CLS, FPS-сэмплинг, потеря WebGL-контекста.
  - **Self-host LGTM** — при росте.
- **Обоснование.** Данные — основной продукт, и тихая деградация пайплайна — главный операционный риск (devops R6, R7; architect §3.3.4; backend R12; performance R10).
- **Отклонено.** SigNoz (ещё один ClickHouse-стек). Self-host Sentry. Наблюдаемость «потом».

### D-17. Базовая безопасность

- **Решение.** Чек-лист MVP из security §14, п. 1–26. Ключевое:
  - **Аутентификация:** серверные сессии (cookie `__Host-`, SameSite, CSRF), OIDC Authorization Code + PKCE (GitHub, Google), опционально magic link. **Минимальный аккаунт обязателен для запуска измерений**; анонимам — чтение карты и кешированных результатов.
  - **API keys:** SHA-256, scopes, префикс. Механизм есть с MVP, публичный API — Phase 3.
  - **Авторизация:** RBAC и entitlements, тесты авторизации на уровне объектов.
  - **Rate limiting L0–L3:** Cloudflare (DDoS и грубые правила) + GCRA в Valkey + квоты в PG.
  - **Измерения:** анти-сканерное ядро (D-11).
  - **Аудит:** append-only audit log, HMAC-псевдоним IP + префикс; IP не хранится в бизнес-таблицах.
  - **Изоляция:** секреты провайдеров только в `worker-measure`; контейнеры non-root и read-only, egress-allowlist.
  - **Секреты и цепочка поставок:** SOPS+age, gitleaks, Renovate, OSV/Trivy в CI, SBOM.
  - **Приватность и юрисдикция:** GDPR-минимизация, сроки хранения, DSAR; аудитория глобальная, без таргетинга РФ.
- **Обоснование.**
  - RFC 9700: PKCE MUST, implicit SHOULD NOT, ROPC MUST NOT `[V]`.
  - Квоты на пользователя — главная защита от злоупотреблений (architect R11; security §5.3).
  - CVE-2024-4032 → проверка по диапазонам IANA, а не по `is_private` `[V]` (security §15).
- **Отклонено.** JWT в localStorage. Пароли. Анонимные измерения с лимитом по IP (легко обходится). Единый общий воркер с ключами.
- **Связи:** D-11, реестр п. 18.

### D-18. Стиль API и группы эндпоинтов

- **Решение.**
  - **Стиль:** REST `/v1`, OpenAPI 3.1, контракт первым, frontend — первый клиент. Публичный API в Phase 3 использует тот же контракт.
  - **Конверт** успешного ответа `{data, meta, links}`; в `meta`: `data_as_of` по источникам, `sources[]`, `attribution`. Ошибки — RFC 9457 `application/problem+json` с расширениями `code`, `request_id`, `retry_after`, `provider`.
  - **Механика:**
    - cursor-пагинация;
    - `Idempotency-Key` на `POST`;
    - асинхронные операции — `202 Accepted` + `Location`, затем SSE (`/events`, replay по `Last-Event-ID` из `measurement_event`) с обязательным polling-fallback;
    - ETag и `Cache-Control` по классам ответов.
  - **Документация** — по стандарту заказчика для FastAPI-проектов:
    - метаданные (`title`, RU-`description`, `version`, `openapi_tags`, `contact`, `license_info`);
    - у каждого эндпоинта `summary`, docstring, `response_model`, задокументированные коды ошибок с примерами;
    - `Field(description, examples)`;
    - схемы безопасности (cookie-сессия, `bearerAuth` / `apiKeyAuth`) в компонентах;
    - README на русском.
  - **Группы эндпоинтов:**

| Группа | Примеры | Фаза |
|---|---|---|
| Search | `GET /v1/search?q=` (AS, IP, prefix, город, IXP, организация) | MVP |
| ASN | `GET /v1/asns/{asn}`, `/neighbors`, `/prefixes`, `/presence` | MVP |
| Prefixes / IP | `GET /v1/prefixes/{cidr}`, `GET /v1/ips/{ip}` (LPM, origin, RPKI, гео с precision) | MVP |
| IXPs / Facilities / Cables | `GET /v1/ixps/{id}`, `/facilities/{id}`, `/cables/{id}` (по C-04, C-07) | MVP |
| Map | `GET /v1/map/layers` (манифест PMTiles-версий и атрибуции), `GET /v1/map/objects?bbox=&z=` (≤ 5 000) | MVP |
| Routes | `POST /v1/routes/query` (A, B, требуемые `kind`), `GET /v1/routes/{id}`, `POST /v1/routes/compare` | MVP |
| Measurements | `POST /v1/measurements`, `GET /v1/measurements/{id}`, `GET …/events` (SSE), `DELETE …/{id}` | MVP |
| Sources | `GET /v1/sources` (версии, свежесть, лицензии, атрибуция) | MVP |
| Auth / Me | `GET /v1/me`, вход OIDC, выход | MVP |
| Admin / Health | `GET /healthz`, `/readyz`, `/health/data`, `/metrics` (внутренний) | MVP |
| History / Events | `GET /v1/asns/{asn}/history`, `/prefixes/{cidr}/history`, `GET /v1/events/stream` | Phase 2 |
| Topology / Analysis | `GET /v1/network/topology`, `POST /v1/analysis/impact` (асинхронно) | Phase 2–3 |
| Projects / Shares / API keys / Usage | `POST /v1/shares`, `/projects`, `/api-keys`, `/usage` | permalink — MVP (`snap_id`), остальное — Phase 3 |

- **Обоснование.**
  - Кешируемость на CDN, простота, нативные средства FastAPI (SSE с 0.135) `[V]`; replay по `Last-Event-ID` нужно делать самим `[V]` (backend §3.9, R10).
  - Пример групп эндпоинтов — ТЗ §5.5.
- **Отклонено.** GraphQL в MVP. WebSocket-only. Отдельный «внутренний» API для frontend.

### D-19. Состав MVP и фазы

- **Решение:**

| Фаза | Содержание | Критерий выхода |
|---|---|---|
| **Phase 0** (4–6 недель `[E]`) | SP-01 (письма: RIPE NCC, PeeringDB, CAIDA, TeleGeography, Globalping, RouteViews BY/BY-SA, IPmap); SP-02 (экономика и время измерений, Globalping против Atlas); SP-03 (объём и скорость BGP-загрузки, отбор vantage); SP-04 (mobile-рендер, объединён с performance PoC 1 и frontend S1–S5); SP-05 (геолокация hop'ов); SP-06 (кабели без TeleGeography); SP-07 (история); SP-08 (семантика «общих узлов»); SP-09 (TargetPolicy); performance PoC 2–4 (тайлы, граф, LPM); доступность Hetzner; кеш range-запросов на Cloudflare | Go/no-go по SP-01, SP-02, SP-04 (architect §3.9.2) |
| **Phase 1 — MVP** (≈ 5–6 мес., 3–4 инженера `[E]`, architect §3.3.6) | Карта (Mercator, слои IXP/facility по C-07, кабели по C-04, страны и города, агрегированные связи top-N); омни-поиск (AS, IP, prefix, город, IXP, организация); выбор A→B; `LOGICAL_OBSERVED` с подстановкой vantage; `MEASURED` через Globalping для зарегистрированных; базовый `PHYSICAL_INFERRED` (C-05); до 10 маршрутов одновременно (desktop) и 5 (mobile) `[E]` с цветом и видимостью; сравнение (число AS и hop'ов, RTT min/p50, общие AS/IXP/города, Jaccard + LCS по уровням); панели объектов с provenance, confidence и `data_as_of`; фильтры; страница «Источники и атрибуция»; permalink; RU/EN; mobile-деградация; **сбор истории без интерфейса** | NFR D-24 выполнены; 100% маршрутов с `kind`, provenance, confidence |
| **Phase 1.5** | SEO-оболочка `/as/{asn}` и `/ix/{id}`; экспорт GeoJSON/CSV/PNG; кабельные кандидаты для measured-путей (если C-04 = лицензия и SP-05 успешен) | — |
| **Phase 2 — Advanced Analysis** | RIS Live (роль `stream`) + детектор изменений; интерфейс истории маршрутов и time slider; `LOGICAL_INFERRED` (собственный инференс отношений, C-03 и C-10); k-альтернативы; latency-сравнение и periodic-измерения для сохранённых маршрутов; Atlas (после разрешения); deck.gl-слои и globe; Martin для динамических слоёв; аккаунты с сохранёнными проектами | — |
| **Phase 3 — Platform** | Failure impact («нижняя граница»); граф зависимостей; публичный API с ключами, тарифами и учётом использования; расширенная историческая аналитика; ClickHouse по порогам; собственные probes — только после отдельного ADR | — |

- **Обоснование.**
  - ТЗ §8.
  - Мнения сходятся: Must из product §8.1; этапность frontend §15; «Да/Phase» в routing §D; architect R4, R9, R10.
  - Мониторинг и алерты, собственные probes, глобальная наземная оптика — Won't (product §8.1).
- **Отклонено.** Сразу в разработку без Phase 0. Только BGP в MVP (слабое отличие). Полная физическая реконструкция в MVP. История с Phase 2 (данные потеряны).

### D-20. Бюджет

- **Решение.** Проектные бюджеты `[E]`:

| Статья | MVP | Рост (50–100k MAU) | Основание |
|---|---|---|---|
| Инфраструктура (Hetzner + R2/CDN + SaaS-наблюдаемость) | **≈ 140–220 USD/мес** (оценка devops 140–170 + 30% на волатильность цен Hetzner) | **≈ 650–1 000 USD/мес** | devops §3.10; architect §3.3.6 |
| Измерения | ≈ 0–50 USD/мес (Globalping в бесплатной квоте 12 000 тестов/сутки; сверх — $1 за 4 000 тестов `[V]`) | по SP-02 | routing §D |
| Лицензии данных | вне потолка: TeleGeography — `[U]` (цена по запросу); CAIDA OIC — `[U]`; MaxMind Commercial — $5–10 тыс./год `[V]` (infra §D.2) | — | — |
| Юридический аудит | `[U]` | — | product R11 |
| **Потолок инфраструктуры** | **≤ €1 500/мес, ≤ €0,075 на MAU** (architect) | — | Сигнал пересмотра архитектуры: превышение 2× от оценки |
| Команда | 3–4 инженера × 5–6 мес. — доминирующая статья `[E]` | — | architect §3.3.6 |

- **Отклонено.** Managed-облака на MVP. Бюджет без отдельной строки под лицензии.

### D-21. Confidence Score (контракт)

- **Решение.**
  - **Значение:** score ∈ [0, 1] — это **не вероятность**.
  - **Элемент:** взвешенное геометрическое среднее факторов B, F, A, G, M с **потолком по типу** (`LOGICAL_INFERRED`, гео-гипотезы и кабельные кандидаты — не выше Low) (routing §C).
  - **Маршрут:** `score`, `weakest` (значение и позиция), `coverage`, `level` (High / Medium / Low / Speculative) с понижением по слабейшему звену; `basis[]` — разложение «почему такой score».
  - **UI:** показывается `level` и слабейшее звено; «Speculative» скрыт по умолчанию.
  - **Калибровка:** Phase 2, isotonic regression на собственном ground truth. Литературные цифры как вероятности не используются.
- **Обоснование.** Без потолка инференс получает ~0,66 (Medium) при опубликованной точности 3–35% (routing §C). Реестр п. 22.
- **Отклонено.** Бинарный флаг. ML-модель в MVP. «Минимум» как единственная агрегация: теряет информацию о покрытии.

### D-22. Геолокация hop'ов и IP

- **Решение.**
  - **Каскад для hop'ов:**
    1. IXP LAN (`ixpfx` / `netixlan`; при C-07 — после ответа PeeringDB; в остальных случаях — IX-F JSON);
    2. rDNS-хинты (собственные regex; Hoiho — после подтверждения лицензии);
    3. RTT feasibility (≤ 100 км на 1 мс RTT) как отсечение;
    4. RIPE IPmap — после письменного ответа RIPE NCC;
    5. DB-IP Lite как слабый prior.

    Всегда хранятся `method`, `radius_km`, `confidence`.
  - **Конечные точки:** DB-IP Lite (город, CC BY) + IPinfo Lite (ASN и страна, CC BY-SA, отдельная таблица).
  - **MaxMind GeoLite** — не в публичном контуре.
- **Обоснование.** routing §B.4, R8; infra §D.1; data R11. Geo-IP для роутеров ненадёжен `[S]`. Реестр п. 24.
- **Отклонено.** GeoLite City как основной. IPmap и Hoiho в prod без подтверждения условий.

### D-23. Поиск

- **Решение.** Средствами PostgreSQL:
  - `pg_trgm` + префиксные индексы по названиям AS, организаций, IXP и facility;
  - GeoNames: cities15000 для автокомплита, cities1000/500 для привязки;
  - IP и prefix — отдельной веткой через LPM;
  - классификация ввода на клиенте, квалификаторы `asn:` и т. п.

  Рантайм-геокодера нет: публичный Nominatim — только backend, разово, ≤ 1 запрос/с.
- **Обоснование.** p95 ≤ 100 мс на 10⁵–10⁶ документов `[E]` (architect ADR-020; geospatial R8; frontend R8).
- **Отклонено.** Elasticsearch/OpenSearch. Self-host Photon (95 ГБ, 64 ГБ RAM `[V]`), Pelias, Nominatim self-host.

### D-24. NFR и fitness functions (согласование чисел)

- **Решение.**
  - **Нагрузка.** Две проектные точки `[E]`:
    - обычный пик — по модели performance (≈ 15 API RPS, ≈ 94 тайла/с на CDN, ≈ 9 на origin);
    - всплеск — по модели architect (1 000 сессий, 200 API RPS, 3 000 тайлов/с, ≥ 95% из CDN, без ручного масштабирования).
  - **Задержки** — по таблице architect §3.3.2 (p95 карточки ≤ 200 мс, наблюдаемого логического маршрута ≤ 500 мс, приёма измерения ≤ 300 мс).
  - **Клиент:** LCP p75 ≤ 2,5 с на mobile, INP ≤ 200 мс, initial JS ≤ 500 КБ gz на mobile.
  - **Лимиты линий:** связи — soft/hard 2 000/5 000 на desktop и 500/1 500 на mobile (performance) с top-N на сервере. Цифры architect (≤ 50 тыс. / 10 тыс. линий) считаются **верхней границей стресс-теста SP-04**, а не целевым бюджетом.
  - **Закрепление в CI:** Lighthouse CI, size-limit, регрессия p95 на эталонном наборе запросов, тест полноты provenance, тест реестра лицензий, архитектурные тесты зависимостей.
- **Обоснование.** Реестр п. 16 и 17. Все числа `[E]`, калибруются в SP-04 и PoC 6 (performance §3.7).
- **Отклонено.** Цели «как можно быстрее». Единый лимит без разделения на «связи» и «прочие линии».

---

## 4. Спорные вопросы (для перекрёстного рецензирования)

| ID | Тема | Варианты | Роли | Склонность архитектора | Почему спорно |
|---|---|---|---|---|---|
| **C-01** | Основной провайдер on-demand измерений и модель квот | **A.** Globalping — основной через серверный аккаунт NetScope (токен + кредиты + запрос custom limits); адаптер Atlas готов, в `commercial` — только после письменного разрешения RIPE NCC, в `community` — на своих кредитах. **B.** Globalping через OAuth2 per-user / BYO-token (квоты пользователя), серверный токен — fallback. **C.** Преимущественно чтение существующих публичных измерений Atlas (built-in, anchoring) + ограниченный on-demand | routing, security, backend, product, data | **A** (B — опция Phase 2 для «тяжёлых» пользователей) | Серверный токен — 500 тестов/ч на всю платформу; OAuth снимает потолок, но добавляет трение и зависимость от аккаунта Globalping. Чтение публичных данных Atlas тоже подпадает под ст. 4.5 в коммерции; бесплатность чтения — `[E/U]`; маршрута из произвольной A оно не даёт. Явной лицензии на перераспространение результатов Globalping нет `[V]` |
| **C-02** | Лицензионный режим запуска и момент монетизации | **A.** Некоммерческий публичный запуск (`community`) без платных тарифов, рекламы и апсейла; платные функции — только после письменных разрешений и юридического аудита. **B.** Коммерческий запуск сразу (`commercial`) только на «расчищенных» источниках (RIS, RouteViews, уровень A, Globalping), без PeeringDB, CAIDA, TeleGeography и Atlas до разрешений. **C.** Два контура: некоммерческий публичный сайт + отдельный коммерческий продукт (Business/API) на подмножестве источников | product, security, infra, data | **A** (архитектура готова к B через D-14) | Решение заказчика. infra `[E]`: free-тариф с апсейлом может считаться коммерческим использованием NC-данных. При B карта без IXP и facility и без кабелей теряет baseline референса. При C — двойная эксплуатация |
| **C-03** | Источник отношений AS (p2c/p2p) | **A.** CAIDA AS-rel / AS2Org в prod с MVP после письменного подтверждения CAIDA. **B.** Собственный инференс (AS-Rank-подобный) на своих RIB — единственный prod-источник; в MVP — только наблюдаемая смежность без типов; CAIDA — внутренний QA-бенчмарк под Public AUA с цитированием. **C.** CAIDA полностью исключена (включая QA) до лицензии UCSD OIC | routing, infra, data, performance | **B** | Каталог AS Relationships подчиняется Public AUA (проверено) — без срока и purge, но и без явного коммерческого гранта («no implied licenses»). Собственный инференс — дополнительная работа routing, точность ниже CAIDA до калибровки. От C-03 зависят C-10 и LOD-«якоря» tier-1 |
| **C-04** | Слой подводных кабелей | **A.** Лицензия TeleGeography Geocoded Data до публичного запуска (цена запрашивается в Phase 0). **B.** OSM-производный слой «community-mapped, incomplete» с low confidence. **C.** Без слоя кабелей в MVP; появляется после лицензии | product, infra, geospatial, data | **A**, при отказе или отсутствии бюджета — **C**; B — только если SP-06 покажет ≥ 80% покрытия топ-50 кабелей | Product считает кабели Must (baseline референса). В OSM ≈ 3% landing stations `[E]`. Цена TeleGeography неизвестна `[U]`. Неполный слой вводит в заблуждение сильнее, чем его отсутствие |
| **C-05** | Физический путь в MVP | **A.** Базовая форма: hop'ы measured-пути с геолокацией и радиусом + «коридоры» (great-circle + буфер), без кабельных кандидатов; кабели — Phase 1.5/2. **B.** Measured-пути + top-3 кабельных кандидата (Nautilus-подобный скоринг + латентная проверка) уже в MVP. **C.** Физического пути в MVP нет (Phase 2) | routing, geospatial, frontend, product | **A** | Главное отличие продукта видно только при наличии физического слоя, но кабельные данные блокированы C-04. Точность кандидатов (top-1 ≈ 77% на отобранной выборке `[S]`) не подтверждена на наших данных до SP-05. Frontend планирует физические маршруты в Phase 2 |
| **C-06** | KV-хранилище (кеш, rate limiting) в MVP | **A.** Без KV в MVP: in-process + PG-кеш; Valkey — по триггерам (≥ 2 реплик, распределённый rate limiter, SSE fan-out). **B.** Valkey (BSD-3) с MVP для GCRA rate limiting, кеша результатов route/compare и SSE fan-out; очередь — procrastinate на PG. **C.** Redis 8 для кеша и очереди (Celery/RQ) | backend, performance, devops, security | **B** | Триггеры варианта A срабатывают с первого дня: `api` ≥ 2 реплик для zero-downtime Kamal, rate limiting L0–L3 по security. Redis 8 — RSAL/SSPL/AGPL `[V]`. Цена Valkey — один контейнер на app-VM |
| **C-07** | PeeringDB до письменного ответа | **A.** Локальное зеркало (peeringdb-py → своя схема) и публичные слои IXP/facility (PMTiles, карточки) сразу, как «Internet research and analysis»; запрос — параллельно. **B.** Без полной локальной копии до разрешения; только точечные запросы. **C.** Локальное зеркало для разработки, внутренней обработки (разметка IXP-hop'ов) и QA сразу; публичный показ (PMTiles, карточки) — только после письменного ответа PeeringDB; fallback — IX-F JSON + OSM | infra, product, geospatial, backend, data | **C** | AUP допускает хранение для «Internet research and analysis», но исключает «any other commercial application» и bulk-передачу без одобрения `[V]`. Статический PMTiles-файл фактически отдаёт набор целиком (реестр п. 20). Вариант B технически нереализуем при лимите 20–40 запросов/мин `[V]`. Без PeeringDB нет ядра инфраструктурного слоя |
| **C-08** | Роль deck.gl в MVP | **A.** MVP только на MapLibre: MVT/GeoJSON-слои, агрегированные связи top-N в пределах лимитов D-24; deck.gl — ленивый чанк с Phase 2 по результатам PoC. **B.** deck.gl 9.4 через `MapLibreOverlay` ленивой загрузкой уже в MVP для массовых слоёв связей. **C.** deck.gl как основной движок оверлеев | frontend, performance, geospatial | **A** | При лимитах MVP (≤ 300 связей в viewport на desktop, ≤ 150 на mobile) нативных line-слоёв MapLibre, вероятно, достаточно `[E]`. deck.gl на globe экспериментален; WebGPU и interleaving ограничены `[V]`. Frontend и performance ставят deck.gl в рекомендации, но frontend сам относит слои связей к Phase 2 |
| **C-09** | RIS Live в MVP | **A.** Phase 2: в MVP пакетная загрузка MRT (RIB/bview не реже раза в 8 ч, staleness ≤ 10 ч); роль `stream` и детектор изменений — Phase 2. **B.** MVP: RIS Live только для watchlist-префиксов + догрузка MRT updates. **C.** MVP: полноценный RIS Live-инжест для «живого» вида путей | routing, data, backend, devops | **A** | Пользы для сценариев MVP мало: история и алерты — Phase 2. Цена — постоянно работающая роль, переподключение, досинхронизация, отключение медленных клиентов, возможная аутентификация `[V]`. Сторонники B и C указывают на ценность живого вида и раннего накопления событий |
| **C-10** | Логический маршрут A→B в MVP | **A.** Только наблюдаемые пути (`LOGICAL_OBSERVED`) от реальных vantage peers с явной подстановкой ближайшего к A vantage и уровнем; без инференса. **B.** Наблюдаемые + инферированные top-k кандидаты (valley-free по собственным отношениям, потолок Low) уже в MVP. **C.** Наблюдаемые + инферированные на основе CAIDA AS-rel только в режиме `community` | routing, product, frontend, performance | **A** | Без инференса путь «из A» есть только для AS, видимых коллекторам (~1,1% AS `[E]`); пользователь видит путь «из соседней точки». Инференс даёт точное совпадение 3–35% `[V]` и зависит от C-03. Routing (§D) включает его в MVP, architect — в Phase 2 |

---

## 5. Черновая high-level диаграмма

```mermaid
flowchart LR
  subgraph Client["Браузер: desktop / mobile"]
    SPA["SPA: React + MapLibre GL JS<br/>карта, маршруты, сравнение"]
  end

  subgraph Edge["Cloudflare"]
    CDN["CDN + WAF + DNS"]
    PAGES[("Pages / R2:<br/>статика SPA")]
    R2[("R2: PMTiles<br/>basemap Protomaps + overlays<br/>манифест current.json")]
  end

  subgraph AppVM["Hetzner app-VM — одна кодовая база, runtime-роли"]
    API["api ×2<br/>FastAPI REST /v1 + SSE"]
    SCH["scheduler<br/>periodic procrastinate"]
    ING["worker-ingest<br/>MRT, PeeringDB, гео, сборка PMTiles"]
    MEAS["worker-measure<br/>изолирован, ключи провайдеров,<br/>TargetPolicy, ledger"]
    VK[("Valkey<br/>rate limit, кеш, SSE fan-out")]
    STR["stream — Phase 2<br/>RIS Live"]
  end

  subgraph DataVM["Hetzner data-VM"]
    PG[("PostgreSQL 18 + PostGIS 3.7<br/>схема на модуль, очередь procrastinate,<br/>история SCD2, измерения, реестр лицензий")]
  end

  OBJ[("Object storage<br/>сырые дампы, снимки, бэкапы pgBackRest")]

  subgraph Sources["Внешние данные: ACL-адаптеры, license_profile"]
    BGP["RIS MRT, RouteViews MRT<br/>атрибуция, отзывно"]
    CAT["PeeringDB — C-07, CAIDA — C-03,<br/>кабели — C-04, GeoNames, NE, OSM,<br/>DB-IP, IPinfo Lite"]
  end

  subgraph Probes["Измерительные сети"]
    GP["Globalping — основной"]
    ATL["RIPE Atlas — после разрешения"]
  end

  subgraph Obs["Наблюдаемость"]
    GC["Grafana Cloud: OTel, Alloy"]
    SEN["Sentry, Healthchecks"]
  end

  SPA --> CDN
  CDN --> PAGES
  CDN --> R2
  CDN -->|HTTPS JSON, SSE| API
  API --> PG
  API --> VK
  API -->|enqueue в той же транзакции| PG
  SCH --> PG
  PG -->|задачи| ING
  PG -->|задачи| MEAS
  ING --> BGP
  ING --> CAT
  ING --> OBJ
  ING --> PG
  ING -->|новая версия PMTiles| R2
  MEAS --> GP
  MEAS -.-> ATL
  MEAS -->|measurement_event + NOTIFY| PG
  STR -.-> BGP
  STR -.-> PG
  PG --> OBJ
  API -.-> GC
  ING -.-> SEN
  MEAS -.-> SEN
```

**Ключевые потоки:**
1. **Чтение карты.** Браузер → CDN → PMTiles в R2 (origin не участвует).
2. **Логический маршрут.** `api` → PG и граф в памяти, без внешних вызовов в синхронном пути.
3. **Измерение.** `POST` → проверка политики и квоты → запись и задача в одной транзакции → `worker-measure` → Globalping → `measurement_event` → SSE / polling.
4. **Обновление данных.** `scheduler` → `worker-ingest` → валидация → атомарная публикация `dataset_version` → новый PMTiles и инвалидация кешей по версии.

---

## 6. Что нужно до Stage 4

1. Рецензии специалистов по реестру (раздел 2) и по C-01…C-10. Особенно:
   - routing — C-01, C-03, C-05, C-09, C-10;
   - product — C-02, C-04, C-07;
   - backend и devops — C-06;
   - frontend и performance — C-08.
2. Решение заказчика по C-02 (режим запуска). Оно определяет допустимость источников уровня B.
3. Отправка писем SP-01 в начале Phase 0. Ответы — вход для C-03, C-04, C-07 и D-11.
4. Подтверждение на целевом образе: PG 18 + PostGIS 3.7 + h3-pg + pg_partman; доступность Hetzner CPX; кеш range-запросов PMTiles на Cloudflare.
