# 03. Источники данных: API, ограничения, лицензии

| Документ | Владелец (агент) | Модель | Дата | Статус | Основание |
|---|---|---|---|---|---|
| `03-data-sources.md` | `netscope-infra-researcher` (Network Infrastructure Researcher); источники маршрутизации и измерений — по отчёту `netscope-routing-engineer` | Claude Opus | 2026-12-15 | Stage 6 — финальная редакция (2026-12-15) | D-12, D-13, D-14, D-22, D-23, D-28, D-29; ADF §3.4, §3.5, §6.1–6.3, §7.1 (SP-01, gates, чек-лист дня 0), §7.2, 10.3 (INFRA-1…13), 10.12 (FR-1, FR-14), 10.13 (R2-3, R2-5), 10.14 (R3-7); ревизия 4 (10.15, 10.16): S5-04, S5-14…S5-23, S5-31, S5-39, IR15-2, IR15-8, S6-02, S6-08, S6-11, S6-40; 11.1 №1, 7–10, 28, 36, 37, 43; 11.2 №4–8, 16, 19, 21, 23, 24, 30, 31, 33, 37, 41 |

> Это не юридическое заключение. Выводы о лицензиях — инженерное прочтение официальных текстов. Перед публичным запуском условия подтверждает юрист (G0-1a, G0-1b, G0-7).

## 0. Как читать документ

- **Источник истины** — `research/stage4/architecture-decisions-final.md` (далее ADF), ревизия 4 (части 1 и 2). Реестры ADF 10.12–10.16 и разделы «Ревизия 1–4» важнее текста разделов 1–9 ADF; из ревизий действует более поздняя. Замечания Stage 5 нумеруются **S5-xx** (реестр ADF 10.15; номера совпадают с 15 §7, где они ошибочно названы D-xx), замечания финального аудита — **S6-xx** (реестр ADF 10.16).
- **Маркировка:** `[V]` — первоисточник (URL в тексте или в разделе 18); `[S]` — вторичный источник; `[U]` — не подтверждено, проверить до реализации; `[E]` — инженерная оценка. Метки перенесены из `research/stage2/infra.md` и `research/stage2/routing.md` с учётом их разделов «Исправления по итогам проверки фактов» и вердиктов `research/verification/infra.md`, `research/verification/routing.md`. Факты, перепроверенные 2026-12-15 при написании документа, помечены «перепроверено 2026-12-15».
- **«Уточнение Stage 5»** — детализация в зоне infra, согласованная с утверждёнными решениями. Действует, если не противоречит ADF: тексту, реестрам 10.12–10.16 и разделам «Ревизия N» (правило S6-12). Новых архитектурных решений документ не вводит. Найденные расхождения и их итоги — в разделе 16.
- **Stage 6 (2026-12-15)** — документ приведён к ревизии 4 ADF (S5-04, S5-14…S5-23, S5-31, S5-39, IR15-2, IR15-8, S6-02, S6-08, S6-11, S6-40) и к замечаниям финального аудита в зоне источников.
- **«Уровень A/B/C»** здесь — всегда лицензионный уровень источника, а не точка A/B маршрута и не фактор B confidence.
- **Связанные документы:** архитектура — [05-system-architecture.md](05-system-architecture.md); схема `data_source`, `license_profile`, `license_grant`, `artifact_lineage` — [06-database-design.md](06-database-design.md); `meta.sources[]`, `meta.attribution`, `/v1/sources` — [07-api-design.md](07-api-design.md); использование данных в маршрутах и геопроекции — [08-network-routing-engine.md](08-network-routing-engine.md); слои и атрибуция на карте — [09-frontend-map-architecture.md](09-frontend-map-architecture.md); egress, R2, runbook — [10-infrastructure-devops.md](10-infrastructure-devops.md); приватность, TargetPolicy — [11-security.md](11-security.md); сроки Phase 0 — [12-mvp-roadmap.md](12-mvp-roadmap.md); монетизация — [13-business-model.md](13-business-model.md); ADR — [14-architecture-decisions.md](14-architecture-decisions.md); риски — [15-risks-and-limitations.md](15-risks-and-limitations.md).

## 1. Резюме

1. **Главный архитектурный драйвер — лицензии, а не технологии.** Ни один «очевидный» глобальный источник референса map.kmcd.dev (TeleGeography, PeeringDB, Cloudflare Radar) не даёт открытой лицензии для коммерческого продукта `[V]`. Поэтому дисциплина источников коммерческая с первого дня, в том числе для производных значений (D-14, C-02 = синтез, FR-1).
2. **Ядро MVP работает на переносимом наборе:**
   - RIPE RIS и RouteViews MRT — уровень A, атрибуция, разрешение отзывное `[V]`;
   - iptoasn (PDDL), GeoNames (CC BY 4.0), Natural Earth (PD), DB-IP Lite (CC BY 4.0), подложка Protomaps (ODbL Produced Work) `[V]`;
   - OSM `telecom=data_center` (≈ 4,9 тыс.) и станции высадки кабелей (≈ 62) — отдельный класс PMTiles `open-osm-*`, ODbL, «OSM, неполно», с 1a при любом исходе G0-6 и G0-9 (S6-02);
   - RPKI — уровень A с оговоркой ARIN RPA; VRP — суточный снимок архива RIPE NCC, роли `rpki-rp` нет (S5-31); RIR extended stats и RDAP — «A после проверки SP-01» (FR-14);
   - IX-F export — только по allowlist IXP (≤ 35% IXP `[E]`);
   - Globalping — уровень B, по письму (G0-2).
3. **Real-time источников в MVP нет — это осознанный выбор.** RIB-вид строится из MRT не реже раза в 8 ч, staleness ≤ 10 ч в 95% времени. MRT updates — Phase 1.5, RIS Live — Phase 2 (C-09). Измерение Globalping занимает секунды, но это запуск по запросу, а не поток данных.
4. **PeeringDB — C-07′.** До `license_grant` PeeringDB не участвует ни в одном публичном значении. Хранение даже в изолированной `qa_pdb` допустимо только при положительном заключении юриста или после письма: AUP вне одобренных целей запрещает «stored in a retrieval system» `[V]`, перепроверено 2026-12-15. Позиция infra по R2-5 — согласие с оговорками (раздел 14).
5. **Подводные кабели легально берутся только из TeleGeography Geocoded Data** по годовой лицензии (уровень C, G0-6 — неделя 6 Phase 0, в лимите G0-7). Кабели — в 1a, если G0-6 пройден и лицензия подписана до заморозки 1a (контрольная точка «середина 1a»); иначе в 1b (ADF §7.2). Открытые альтернативы не покрывают тему: в OSM 62 landing stations, в Wikidata 226 кабелей, из них 126 с координатами, местом или страной, против 715 систем и 1 930 landing points у TeleGeography `[V]`. Без лицензии — C-04 = C, MVP без кабелей; станции высадки из OSM при этом остаются точками слоя `open-osm-*` без привязки к кабельным системам.
6. **Исключены в любом режиме:**
   - NC и NC-SA: данные Cloudflare Radar API, PCH, старые GitHub-копии TeleGeography;
   - публичные JSON submarinecablemap.com, Infrapedia, ITU BBmaps, IP2Location LITE вне CC-перечня;
   - скрейпинг HTML Hurricane Electric и bgp.tools.

   IPinfo Lite и CC BY-SA-базы IP2Location LITE (DB1, DB11, ASN) исключены из MVP (share-alike производной базы; S5-22). MaxMind GeoLite и AfTerFibre отложены.
7. **По письму (уровень B):** RIPEstat — только dev; RIPE Atlas — Phase 2; RIPE IPmap, CAIDA (в MVP только QA), Euro-IX IXPDB.
8. **Phase 0, SP-01:** 16 адресатов писем и проверок (раздел 11). Письма подписывает оператор: G0-1a (оператор и юрисдикция) — предусловие T0 (чек-лист дня 0, S6-08). Gate'ы, зависящие от ответов: G0-1b (заказчик, неделя 8), G0-2 (Globalping, до старта 1b), G0-6 (TeleGeography, неделя 6), G0-7 (юрист, неделя 2), G0-9 (PeeringDB, неделя 8). Письма PeeringDB и Globalping уходят в день 1.
9. **Механизм D-29** делает лицензии исполнимыми:
   - `license_profile` и `license_grant`;
   - эффективная политика — пересечение профиля, grants, режима и статуса оператора;
   - lineage значений (`source_set`) и fail-closed `SOURCE_NOT_DISPLAYABLE`;
   - PMTiles по лицензионным классам;
   - отзыв: тайлы ≤ 4 ч, источник целиком ≤ 1 рабочий день.
10. **Перепроверка Stage 5 (2026-12-15)** закрыла часть `[U]`:
    - RouteViews: текст обеих страниц — CC BY 4.0, только одна гиперссылка главной страницы ведёт на BY-SA `[V]`;
    - Protomaps: сборки — ODbL Produced Work, хотлинк не рекомендован, копировать в своё хранилище `[V]`, условий fair use на странице нет;
    - `asns.csv` bgp.tools: лицензии нет, есть только просьба об атрибуции `[V]`;
    - Globalping отдаёт PTR каждого hop'а (`resolvedHostname`) и хранит измерения до шести месяцев `[V]`.

    Страница default permission RIPE Atlas по-прежнему отвечает 404, условия HE не опубликованы.
11. **Stage 6 (ревизия 4 ADF):** `display_scope` — множество классов вывода (S5-15); BGPKIT Broker — инструмент с профилем «метаданные» (S5-16); VRP — из архива RIPE NCC (S5-31); ветка Protomaps — собственная квартальная сборка (S5-18); письмо Globalping дополнено пунктами (г)–(з) (S5-20, уточнение Stage 6). Перепроверено 2026-12-15: глифы `protomaps/basemaps-assets` — Noto Sans под SIL OFL, спрайты — производные MIT-лицензированных tangrams/icons `[V]`.

## 2. Область и метод

**Область.** Все источники списка ТЗ §3 и все дополнительные, которые используются или рассматривались в Stage 2–4. По каждому — 10 вопросов ТЗ, real-time или задержка и решение NetScope.

| Пункт ТЗ §3 | Где в документе |
|---|---|
| RIPE NCC | 5.1 (общие условия, RIPE Database), 7 (RIR stats, RDAP), 8.1 (IPmap) |
| RIPE RIS | 5.2 (MRT), 5.3 (RIS Live) |
| RIPEstat | 5.4 |
| RIPE Atlas | 5.5 |
| RouteViews | 5.6 |
| CAIDA | 6.3 (AS-rel, AS2Org, AS Rank, ITDK, Hoiho, IXPs, архив PeeringDB); 5.11 (BGPStream) |
| PeeringDB | 6.1, раздел 14 |
| bgp.tools | 5.8 |
| Hurricane Electric BGP Toolkit | 5.9 |
| MaxMind GeoLite2 | 8.1 |
| OpenStreetMap | 6.5, 6.6 (telecom-объекты), 8.2 (Nominatim), 8.3 (подложка) |
| GeoNames | 8.2 |
| Submarine Cable Map и другие кабельные источники | 6.5 |
| Другие открытые и коммерческие источники | 5.7 (Globalping), 5.10 (RPKI), 5.11–5.12, 6.2 (IX-F, IXPDB), 6.4 (PCH), 6.6–6.7, 7 (iptoasn), 8 (DB-IP, IPinfo, IP2Location, geofeeds, Natural Earth, Wikidata, Overture, Protomaps, OpenFreeMap) |
| 10 вопросов по каждому источнику | карточки разделов 5–8 |
| Real-time или задержка | строка RT в карточках; сводно — раздел 9 |
| Таблица `Source / Data / API / Update Frequency / Cost / License / Usage` | раздел 10 |

**Метод.**
- Основа — отчёты Stage 2 infra (части B–D) и routing (часть A) после исправлений по проверке фактов, вердикты `verification/infra.md` (26 утверждений: 16 CONFIRMED, 7 PARTIALLY, 3 UNVERIFIABLE, 0 REFUTED) и `verification/routing.md` (24 утверждения), рецензия `stage3/review-infra.md`, протокол `stage3/discussion-log.md` (C-02, C-04, C-07) и решения ADF.
- **Перепроверка Stage 5 (2026-12-15):**
  - WebFetch: страницы лицензий RouteViews (`/licenses/` и главная), загрузки Protomaps, `bgp.tools/kb/api` и `bgp.tools/kb/terms-of-service`, AUP PeeringDB, `atlas.ripe.net/docs/commercial-use` (404);
  - WebSearch: условия Hurricane Electric BGP Toolkit (не найдены);
  - Context7, OpenAPI Globalping (`/openapi/api_globalping_io_v1_spec_yaml`): поля hop'а MTR, хранение измерений, теги probes.
- **Перепроверка Stage 6 (2026-12-15):** WebFetch README `github.com/protomaps/basemaps-assets` — лицензии шрифтов и спрайтов стиля basemap (раздел 12). Факты об архиве RPKI RIPE NCC и Routinator (`--rrdp-proxy`, `--disable-rsync`) взяты из проверки ADF («Метод», п. 9) `[V]`.
- **Serena не применялась:** документ — Markdown, кода нет. Это исключение глобального правила для не-кода, а не его обход.
- **Не удалось проверить:** текст ARIN RPA (PDF 2023-02-13 не извлекается), T&C Euro-IX IXPDB, цены TeleGeography и CAIDA OIC, условия default permission RIPE Atlas (404), условия HE, лицензию AfTerFibre на сайте проекта. Соответствующие утверждения помечены `[U]` или `[S]`.

## 3. Лицензионная модель

### 3.1. Уровни источников (D-13; ADF §6.1)

| Уровень | Определение | Источники |
|---|---|---|
| **A** | Брать сразу; условия выполняются атрибуцией | RIS MRT, RouteViews MRT, RIS Live (Phase 2), iptoasn, GeoNames, Natural Earth, DB-IP Lite, OSM / Protomaps (подложка), OSM `telecom=data_center` и станции высадки (`open-osm-*`, ODbL, S6-02), Nominatim (backend, разово), Wikidata (справочно) |
| **A с оговоркой** | A, но есть внешний договор или проверка | RPKI VRP — суточный архив RIPE NCC (ARIN RPA принимает юрлицо; условия архива — SP-01, S5-31); RIR extended stats и RDAP — «A после проверки SP-01» (FR-14) |
| **Инструмент** | Индекс или разбор MRT; данные остаются под условиями RIS и RouteViews | BGPKIT Broker (публичный API; `license_profile` «метаданные», `display_scope = none`; S5-16), bgpkit-parser, CAIDA BGPStream (раздел 5.11) |
| **B** | Нужно письменное разрешение | Globalping (в обоих режимах), PeeringDB (C-07′), IX-F (allowlist по IXP), Euro-IX IXPDB, CAIDA, RIPE Atlas, RIPE IPmap, RIPEstat |
| **C** | Платные | TeleGeography Geocoded Data; платные MaxMind и IPinfo — по бюджету, не планируются |
| **Исключить** | Нельзя в любом режиме | Cloudflare Radar API (NC), PCH (NC-SA), публичные JSON submarinecablemap.com и GitHub-копии, Infrapedia, ITU BBmaps, IP2Location LITE вне CC-перечня, скрейпинг HTML HE и bgp.tools; исключены из MVP: IPinfo Lite и CC BY-SA-базы IP2Location LITE (DB1, DB11, ASN; S5-22), возврат — только через пересмотр |
| **Отложить** | До юридической оценки или ответа владельца | MaxMind GeoLite (публичный показ), AfTerFibre |

Нормативный реестр условий — infra §C и §D.3 плюс таблица ADF §6.1 (INFRA-12). Этот документ сводит их в один текст. Итоговая таблица — раздел 10.

### 3.2. Режим продукта (D-14, C-02 = синтез; ADF §6.2)

1. **Форма запуска — без монетизации.** Нет платных тарифов, рекламы, страницы тарифов и листа ожидания платного плана. Лендинг раннего доступа к бесплатной бете допустим. Это продуктовый выбор, а не правовое основание.
2. **Дисциплина источников — коммерческая с первого дня**, и для производных значений тоже (FR-1). Источник с `internal_use_allowed ≠ pipeline` или с непубличным `display_scope` не может быть предком публичного значения: позиции hop'а, ASN hop'а, группы организаций, калибровочного коэффициента.
3. **Режимы `community` и `commercial` — конфигурация, а не форк.** В MVP набор источников в обоих режимах одинаков: NC и NC-SA исключены в любом режиме (INFRA-10). Community-толкования (RIPE Atlas ст. 3.1, «Internet research and analysis» PeeringDB) допустимы, только если оператор — НКО или исследовательский проект и юрист это подтверждает (G0-1a, условие пересмотра ADF 11.1 №1).
4. **Лицензионный гейт к платным функциям:** коммерческий grant у каждого источника платной функции, юридическое заключение, обновлённые ToS и политика приватности. Платные функции строятся на собственной ценности (сохранённые сценарии, история, шаринг, API-квоты), а не на перепродаже данных источников. Квоты измерений через API — только при письменном разрешении Globalping (вопрос (з) письма G0-2, раздел 11.1, строка 2). Подробно — [13-business-model.md](13-business-model.md).
5. С MVP хранятся `license_regime_at_collection` в каждой `dataset_version`, lineage и `purge_on_termination`.

**Почему так (из дебатов C-02, `stage3/discussion-log.md` §3).** AUP PeeringDB оценивает цель использования и bulk, а не наличие тарифов `[V]`. CAIDA Public AUA о коммерции молчит `[V]`. Globalping ToS §4 требует письма в любом режиме `[V]`. TeleGeography требует лицензии в любом режиме `[V]`. Режим запуска на условия влияет только у RIPE Atlas (ст. 4.5; «commercial use» не определено `[V]`).

### 3.3. Механизм D-29: как лицензия становится кодом

**`license_profile`** (ADF §3.5) — по одному на источник, а для IX-F и RPKI — на каждый IXP и каждый TAL:
- `license_code`, URL условий, редакция или дата, checksum текста (вход license watch, раздел 13);
- `commercial_use`, `api_redistribution`, `share_alike`, `cite_required`, `attribution_template_id`;
- `terminable`, `valid_until`, `purge_on_termination`, `retention_max_days`;
- по режиму: `internal_use_allowed` ∈ {`none`, `qa_only`, `pipeline`} и `display_scope` — **множество** классов вывода ⊆ {`per_object`, `aggregate`, `bulk`} (jsonb-массив) либо одно исключающее значение `none` или `internal` (ADF §3.5, ревизия 4, S5-15);
- `tile_distribution` ∈ {`static`, `api_only`, `none`}; `export_allowed`.

**`license_grant`** — письменное разрешение: источник, кто выдал, оператор-получатель, ссылка на документ и его хеш, дата, область (режимы, классы показа, API, экспорт), срок или условие отзыва, `review_at`.

**Эффективная политика** = профиль ∩ действующие grants ∩ режим ∩ статус оператора. Её проверяют ETL, сборщик PMTiles, сериализаторы API, экспорт, рендер snapshot'ов и тесты CI.

**Классы вывода:** `per_object` — карточки и маршруты; `aggregate` — агрегаты; `bulk` — PMTiles, списки, экспорт. Классы **не вложены** и перечисляются явно: частичный grant «карточки — да, агрегаты — нет» записывается как {`per_object`}; отдельная таблица классов не нужна (S5-15).

**Lineage значений (FR-1).** Публичное значение несёт `source_set` — множество `data_source_id` всех предков: `hop_geo.source_set`, `measurement_hop.ip_asn_source` ∈ {`ixf`, `rib`, `iptoasn`; `pdb` — только после grant}, `org_group.source_set`, метки IXP на hop'ах, `geo_source` узлов. Правило: класс вывода ∈ ∩ множеств `display_scope` **всех** предков. Предок с `display_scope` ∈ {`none`, `internal`} даёт пустое пересечение и запрещает публикацию. Проверка двойная:
1. при вычислении: каскады IP→AS, геолокации и группировки организаций запускаются только на источниках с `pipeline` и публичным `display_scope`;
2. при сериализации: значение с недопустимым `source_set` заменяется на `null` + `SOURCE_NOT_DISPLAYABLE` (fail-closed), событие пишется в audit.

**PMTiles по лицензионным классам (D-08):** `base-*` (Protomaps), `open-*` (Natural Earth, GeoNames), `open-osm-*` (OSM `telecom=data_center` и станции высадки, ODbL, отдельный класс без предков PeeringDB, TeleGeography и IX-F; S6-02), `ixf-*` (предки — IX-F allowlist и GeoNames: позиции площадок IXP сопоставляются с городами GeoNames, раздел 4), `pdb-*` (только при `bulk` ∈ `display_scope` grant PeeringDB), `cables-<src>-*` (по лицензии), `agg-*` (Phase 2). Сборщик **отказывается** собирать класс, если эффективная политика не допускает источник. Канонический манифест — `current.json` в R2, `/v1/map/layers` — та же запись в конверте API (S5-32); манифест несёт `license_profile_id` и атрибуцию каждого файла.

**Тесты CI (ADF §2.6):** реестр лицензий на уровне значений; тест невмешательства — публичные выходы побайтно совпадают с непубличными источниками в фикстуре и без них, после нормализации `snap_id`, `measurement_id` и временных меток (R2-6); фикстура — синтетические записи с `data_source = peeringdb` (R2-3); тест отзыва. Тесты реестра и невмешательства — критерий выхода 1a.

```mermaid
flowchart LR
    subgraph sg_terms ["Условия источника"]
        lp["license_profile<br/>internal_use_allowed, display_scope,<br/>tile_distribution, export_allowed,<br/>retention_max_days, terminable"]
        lg["license_grant<br/>письменное разрешение: область,<br/>оператор, срок, review_at"]
        prodmode["Режим продукта<br/>community или commercial"]
        operator["Статус оператора<br/>gate G0-1"]
    end
    watch["license watch<br/>URL, редакция, checksum"]
    revoke["Отзыв или истечение grant"]
    eff{"Эффективная политика<br/>профиль ∩ grants ∩ режим ∩ оператор"}
    lp --> eff
    lg --> eff
    prodmode --> eff
    operator --> eff
    watch -->|"условия изменились"| eff
    revoke --> eff
    eff -->|"none"| etlBlock["ETL не загружает источник"]
    eff -->|"qa_only"| qaZone["Только qa_pdb или qa_caida<br/>наружу — агрегаты качества"]
    eff -->|"pipeline"| calc["Вычисления prod<br/>значение несёт source_set"]
    calc --> check{"Класс вывода входит<br/>в display_scope всех предков?"}
    check -->|"да"| pub["Публичный вывод<br/>per_object: карточки, маршруты<br/>aggregate<br/>bulk: PMTiles, списки, экспорт"]
    check -->|"нет"| deny["null + SOURCE_NOT_DISPLAYABLE<br/>запись в audit"]
    eff -->|"источник снят"| runbook["Runbook отзыва<br/>тайлы ≤ 4 ч<br/>источник целиком ≤ 1 рабочий день"]
```

Исходник: `diagrams/data-source-license-policy.mmd`.

### 3.4. Стартовый реестр `license_profile` (уточнение Stage 5)

Значения выведены из ADF §3.5, §6.1, D-08, D-13, D-22, D-28, D-29 и условий источников. Схему полей фиксирует [06-database-design.md](06-database-design.md). `display_scope` — множество (jsonb-массив по режиму) ⊆ {`per_object`, `aggregate`, `bulk`} либо исключающее `none` / `internal` (ADF §3.5, ревизия 4, S5-15; замечание З-3 закрыто); частичный grant выражается подмножеством. Значения одинаковы для `community` и `commercial`: NC-источников нет, дисциплина коммерческая.

| Источник | `internal_use_allowed` | `display_scope` | `tile_distribution` | `export_allowed` | SA / цитирование | `terminable`; хранение |
|---|---|---|---|---|---|---|
| RIS MRT | `pipeline` | {`per_object`, `aggregate`, `bulk`} | `static` (`agg-*` — Phase 2) | да, с атрибуцией | нет / да (шаблон RIS) | да (отзывное разрешение); сырые MRT ≤ 72 ч |
| RouteViews MRT | `pipeline` | {`per_object`, `aggregate`, `bulk`} | `static` | да, с атрибуцией | нет (`share_alike = false`: текст и футер — CC BY 4.0 `[V]`; ссылка главной на BY-SA — SP-01; S5-23) / да | да; сырые MRT ≤ 72 ч |
| BGPKIT Broker (публичный API) | `pipeline` — только как индекс файлов MRT | `none` (`license_profile` «метаданные»; значений не порождает, данные — под условиями RIS и RouteViews) | `none` | нет | — / `[U]` | условия `api.bgpkit.com` `[U]` — SP-01 (ADF 11.2 №37); запасной путь — self-host Broker (MIT) |
| iptoasn | `pipeline` | {`per_object`, `aggregate`, `bulk`} | `static` | да | нет / нет `[E]` | нет (PDDL) |
| RIR extended stats | до SP-01 `none`; после положительного SP-01 — `pipeline` | {`per_object`, `aggregate`} | `none` | по итогам SP-01 | — / по итогам SP-01 | `[U]` |
| RDAP | до SP-01 `none`; после — `pipeline` | {`per_object`} (кеш имён, без bulk) | `none` | нет | — / `[U]` | `[U]`; срок кеша — 06 |
| RPKI VRP (на каждый из 5 TAL) | `pipeline` (суточный снимок архива RIPE NCC → `routing.rpki_vrp`, S5-31) | {`per_object`} (ROV-статус — informational) | `none` | нет до заключения юриста | — / по ARIN RPA `[U]` | да (ARIN RPA; условия архива RIPE NCC — SP-01 `[U]`, ADF 11.2 №33) |
| GeoNames | `pipeline` | {`per_object`, `aggregate`, `bulk`} | `static` (`open-*`) | да | нет / да | нет |
| Natural Earth | `pipeline` | {`per_object`, `aggregate`, `bulk`} | `static` (`open-*`) | да | нет / нет | нет |
| DB-IP Lite | `pipeline` | {`per_object`, `aggregate`, `bulk`} | `static` | да | нет / да (ссылка на страницах с результатами) | нет; ежемесячная замена |
| Protomaps / OSM | `pipeline` | {`bulk`} (`base-*`) | `static` | да; PNG — с атрибуцией в изображении | ODbL (Produced Work) / да | нет |
| OSM `telecom=data_center` и станции высадки (`open-osm-*`, S6-02) | `pipeline` | {`per_object`, `bulk`}; подпись «OSM, неполно» | `static` (`open-osm-*`) | выборка OSM или способ её получения — на странице «Источники» `[S]` | ODbL: share-alike — только на производную выборку OSM (collective database, без слияния с PeeringDB, TeleGeography, IX-F) / да | нет; обязательства ODbL подтверждает юрист в SP-01 (ADF 11.2 №41, условие №43) |
| Nominatim (результаты) | `pipeline` (backend, разово) | `internal`: для позиций публичных слоёв не используется | `none` | нет | ODbL / да | нет; отдельная таблица без join к PeeringDB и TeleGeography |
| Globalping | `pipeline` | до G0-2 — `internal`; после — в объёме письма: для 1b достаточно {`per_object`}; калиброванному профилю Phase 1.5 нужен ещё `aggregate` (публичные `k_m` и отчёт калибровки — предки публичных значений, раздел 3.2 п. 2, FR-1); агрегатам по результатам Globalping в Phase 2 нужны `aggregate` и `bulk` | `none` | по письму | — / по письму, вопрос (д) `[U]` | да; сырой `jsonb` 90 дней, сводка без `user_id` — бессрочно (S5-74) |
| IX-F (на каждый IXP allowlist) | `pipeline` | по условиям IXP; для `ixf-*` нужен `bulk` | `static` — только если IXP допускает `bulk` | по условиям IXP | по условиям IXP | по условиям IXP |
| PeeringDB | `none`; `qa_only` — только при положительном заключении юриста или после письма (R2-3); `pipeline` — после grant | до grant — `none`; после — классы grant (подмножество, S5-15) | `static` (`pdb-*`) — только при `bulk` ∈ `display_scope` | никогда целиком (D-29) | — / рекомендуется `[E]` | да; `retention_max_days` (раздел 13); `poc` не хранится |
| CAIDA (AS-rel, AS2Org) | `qa_only` (`qa_caida`) | `internal`; `aggregate` — только метрики согласия с цитированием (§5.9 ADF) | `none` | нет | — / да (цитирование и отчёт о публикациях) | да (Public AUA terminable) |
| TeleGeography Geocoded Data | по лицензии | по лицензии (ожидаемо {`per_object`, `bulk`}) | `static` — только если лицензия покрывает публичные векторные тайлы | никогда целиком (D-29) | — / по договору | да; `valid_until`, `purge_on_termination` |
| Исключённые и отложенные (Radar, PCH, IPinfo Lite, MaxMind, IP2Location LITE — все базы, включая CC BY-SA DB1, DB11, ASN (S5-22), RIPEstat в prod, Atlas, IPmap, IXPDB, Infrapedia, ITU, JSON TeleGeography, AfTerFibre, `asns.csv` до SP-01) | `none` | `none` | `none` | нет | — | ETL блокирует загрузку |

### 3.5. Пример записи (уточнение Stage 5, иллюстрация)

Значения идентификаторов условные. `retention_max_days` для RIS — срок сырого MRT-кеша (≤ 72 ч → 3 дня).

```json
[
  {
    "data_source": "ripe_ris_mrt",
    "license_code": "RIPE-NCC-RIS-DEFAULT-PERMISSION",
    "terms_url": "https://www.ripe.net/analyse/internet-measurements/routing-information-service-ris/commercial-use",
    "terms_checksum": "sha256:<при загрузке>",
    "commercial_use": true,
    "api_redistribution": true,
    "share_alike": false,
    "cite_required": true,
    "attribution_template_id": "ris",
    "terminable": true,
    "purge_on_termination": true,
    "retention_max_days": 3,
    "internal_use_allowed": {"community": "pipeline", "commercial": "pipeline"},
    "display_scope": {"community": ["per_object", "aggregate", "bulk"], "commercial": ["per_object", "aggregate", "bulk"]},
    "tile_distribution": "static",
    "export_allowed": true
  },
  {
    "data_source": "peeringdb",
    "license_code": "PEERINGDB-AUP",
    "terms_url": "https://www.peeringdb.com/aup",
    "terms_checksum": "sha256:<при загрузке>",
    "commercial_use": false,
    "api_redistribution": false,
    "share_alike": false,
    "cite_required": false,
    "attribution_template_id": "peeringdb",
    "terminable": true,
    "purge_on_termination": true,
    "retention_max_days": 30,
    "internal_use_allowed": {"community": "none", "commercial": "none"},
    "display_scope": {"community": ["none"], "commercial": ["none"]},
    "tile_distribution": "none",
    "export_allowed": false
  }
]
```

Профиль PeeringDB меняется только через `license_grant` или заключение юриста: на `qa_only` — по R2-3, на `pipeline` с классами grant — после письма. Частичный grant записывается подмножеством классов, например {`per_object`} (S5-15). Форму записи исключающих значений `none` / `internal` в jsonb задаёт DDL [06-database-design.md](06-database-design.md); здесь они показаны одноэлементным массивом.

### 3.6. Подключение нового источника (уточнение Stage 5)

1. Карточку по 10 вопросам ТЗ и строку RT по образцу разделов 5–8 готовит роль infra AI-команды (автор содержания); каждое утверждение — с меткой и URL. Исполнитель подключения и переписки с владельцем источника — техлид (архитектор, [12-mvp-roadmap.md](12-mvp-roadmap.md) §5.2); подпись запросов — оператор (юрлицо); юридическая часть — юрист. Распределение по людям — 12 §5.
2. Создаётся `license_profile` с URL, редакцией и checksum условий; источник регистрируется в `data_source`.
3. Определяется уровень (A/B/C, «Исключить», «Отложить»). Для B и C, а также для ShareAlike и ODbL — заключение юриста или письмо до загрузки в prod.
4. Готовится шаблон атрибуции (раздел 12).
5. Тесты реестра, невмешательства и отзыва проходят с новым источником.
6. Источник появляется в `/v1/sources` и на странице «Источники и атрибуция».
7. Если меняется таблица «функция → источник → запасной путь» (раздел 4), нужен ADR в [14-architecture-decisions.md](14-architecture-decisions.md): эта таблица — часть D-13.

## 4. Функции MVP → источник → запасной путь (ADF §6.1, INFRA-3)

| Функция | Фаза | Источник | Запасной путь | Свежесть |
|---|---|---|---|---|
| Логический путь (`logical_observed`, S0–S4) | 1a | RIS + RouteViews MRT (A) | Отзыв одного — работа на втором | RIB-вид ≤ 8 ч, staleness ≤ 10 ч в 95% |
| Смежность и соседи AS, якоря LOD (опорные AS для ранжирования связей по уровню детализации, PERFORMANCE-10; не probe-якоря профиля MVP) | 1a | `as_adjacency`, `position_stats`, transit degree из топологического набора RIS + RouteViews | — | Раз в сутки |
| Имя AS | 1a | iptoasn (PDDL) | — | Ежечасно у источника |
| Организация | 1a | Группа opaque-id RIR + имя из RDAP (после SP-01) | Имя AS из iptoasn; PeeringDB `org` — только после grant | Ежедневно (RIR stats) |
| Siblings для уровня L3 (подстановка) и сравнения | 1b / 1a | Группа opaque-id внутри одного RIR | Без группировки между RIR | Ежедневно |
| ROV-статус | 1a | RPKI VRP (5 TAL): суточный снимок архива RIPE NCC через egress-proxy (S5-31) | Ветка условия №36: свой RP только по RRDP через egress-proxy | Раз в сутки; ROV «по снимку VRP на дату D» |
| Слой IXP | 1a | IX-F allowlist, пометка «неполно». Позиция IXP — мультиточка площадок: `ixp_list[].switch[].city` из IX-F, сопоставленный с GeoNames (cities500/1000; metro по GeoNames ID, D-23), точность `metro` (GEOSPATIAL-5). `source_set` позиции = {IX-F этого IXP, GeoNames}. Nominatim для позиций публичных слоёв не используется (`display_scope = internal`, раздел 3.4); город без совпадения в GeoNames автоматически не позиционируется | PeeringDB после grant; при отказе — продуктовое решение на контрольной точке №1 (G0-9, неделя 8) | Ежедневно `[E]`, уточнение Stage 5 |
| Слой OSM: ЦОД и станции высадки (`open-osm-*`) | 1a, при любом исходе G0-6 и G0-9 | OSM `telecom=data_center` (≈ 4,9 тыс.) и `telecom=cable_landing_station` (≈ 62), ODbL, подпись «OSM, неполно» (S6-02) | Слой снимается по условию №43 → функция A — по ветвям G0-6 и G0-9 с явной оговоркой | По пересборке слоя `[E]` |
| Слой facility | после grant | PeeringDB | TeleGeography Data Center при лицензии; иначе — только слой OSM `open-osm-*` | — |
| Кабели и landing points | 1a, если G0-6 пройден и лицензия подписана до заморозки 1a (контрольная точка «середина 1a»); иначе в 1b | TeleGeography Geocoded Data (C-04 = A) | Нет (C-04 = C); станции высадки — только точками слоя OSM | По поставке в S3 |
| Страны, города, поиск городов | 1a | Natural Earth; GeoNames (cities5000 — автокомплит, cities500/1000 — привязка, `name_ru`) | — | Ежедневно у источника |
| Гео конечных точек | 1a | DB-IP Lite (город) + своя RIB (ASN) | — | Ежемесячно |
| `measured` | 1b: по инвайтам после G0-2, публично — после G0-1b (S5-14, S6-37) | Globalping (MTR, 3 probes) | «BGP-атлас»: `measured` выключен; G0-1b нет к старту 1b — `measured` закрыто по инвайтам, публичным остаётся атлас | По запросу |
| IP→AS hop'ов | 1b | IX-F allowlist (IXP LAN) → RIB той же `dataset_version` → iptoasn | PeeringDB `netixlan` после grant | Вместе с RIB-видом |
| Гео hop'ов (профиль MVP) | 1b | Probe-якорь по системному тегу облачного региона Globalping + таблица «регион → метро» + список AS провайдеров; подпись IXP из IX-F; сырой PTR — `hops[].resolvedHostname` Globalping, своих DNS-запросов нет (S5-19); DB-IP — страна текстом | Режим «список» (G0-5) | По измерению |
| Гео hop'ов (калиброванный профиль) | Phase 1.5 (G1.5-geo) | RTT + IX-F (только `local`) + rDNS с допуском правил + DB-IP prior | IPmap, Hoiho — после писем; PeeringDB — после grant | — |
| Подложка | 1a | Protomaps z0–10 (+z11–12 для регионов), maxZoom 12 | План Б тайлов (G0-4); Protomaps не подтверждает условия — собственная квартальная сборка из OSM (условие №37, S5-18) | По пересборке `[E]` |

Источники `logical_inferred`, `rel_type`, cone (Phase 2) — собственный инференс по RIS и RouteViews. CAIDA остаётся QA в `qa_caida` (C-03 = B+, ADF §5.9).

**Состав карты MVP при провале G0-6 и G0-9** (ADF §7.2, S6-02, S6-19): basemap, страны, города, IXP из IX-F (≤ 35% IXP `[E]`), слой OSM `open-osm-*`, маршруты. Комбинированный сценарий G0-6 ∧ G0-9 (∧ G0-2) — решение go / pivot product и заказчика на контрольной точке №1; вопрос о карте без площадок PeeringDB и кабелей входит в интервью G0-8.

## 5. Маршрутизация и измерения

Формат карточки: строки 1–10 — вопросы ТЗ §3; «RT» — real-time или задержка; «NetScope» — утверждённое решение.

### 5.1. RIPE NCC: общие условия и RIPE Database

| Вопрос | Ответ |
|---|---|
| 1. Данные | Сервисы с разными условиями: RIS (5.2–5.3), RIPEstat (5.4), RIPE Atlas (5.5), RIPE IPmap (8.1), RIPE Database (WHOIS/RDAP), RIR delegated stats на `ftp.ripe.net` (раздел 7) |
| 2. API | Зависит от сервиса; RIPE Database — whois, RDAP, REST |
| 3. Ограничения | **ToS «RIPE NCC Website and Publicly Available RIPE NCC Services»:** ст. 3.5 — нельзя «re-package, download, compile, re-distribute or re-Use» данные, «unless this is permitted as part of» использования сервиса; ст. 2.2 — условия конкретного сервиса важнее общих; ст. 3.4 — реклама и маркетинг только с письменного разрешения `[V]`. **RIPE Database AUP:** 1 000 запросов к персональным данным за 24 ч на IP или аккаунт, 20 000 — на proxy IP; копировать значительную часть БД — только с согласия RIPE NCC; обход лимитов ведёт к блокировке `[V]` |
| 4. Регистрация | Для большинства чтений не нужна; Atlas — API key |
| 5. Платные тарифы | Нет; кредиты Atlas (5.5) |
| 6. Обновление | По сервису |
| 7. Коммерция | По сервису: RIS — разрешено по умолчанию, отзывно `[V]`; RIPEstat и Atlas — по письму `[V]`; IPmap — явного права нет `[V]`; RIPE Data Repository — коммерция запрещена `[S]` |
| 8. Лицензия | ToS RIPE NCC и условия сервиса |
| 9. Хранение | RIPE Database — без копии значительной части `[V]` |
| 10. Production | Да — для RIS; остальное — после писем |
| RT | По сервису |
| NetScope | Письмо RIPE NCC в SP-01: Atlas ст. 4.5 для этого оператора, IPmap ст. 3.5, при необходимости RIPEstat в prod. MVP не блокирует. Отдельная проверка — условия архива RPKI `ftp.ripe.net/rpki` (раздел 5.10, строка 15 раздела 11.1) |

### 5.2. RIPE RIS (MRT)

| Вопрос | Ответ |
|---|---|
| 1. Данные | RIB-снимки (`bview`) и BGP updates от peer'ов 23 активных коллекторов RRC (3 multihop: RRC00, RRC24, RRC25; остальные — на IXP) `[V]`. ≈ 1 400 peer-сессий, ≈ 320 из них близки к full-table `[E]` (ручной подсчёт по `ris-peers`, 2026-12-14) |
| 2. API | HTTPS-архив `data.ris.ripe.net/rrcXX/YYYY.MM/{bview,update}.YYYYMMDD.HHmm.gz`, формат MRT (RFC 6396) `[V]`. Индекс файлов — BGPKIT Broker (5.11) |
| 3. Ограничения | Опубликованных лимитов не найдено |
| 4. Регистрация | Нет |
| 5. Платные тарифы | Нет |
| 6. Обновление | `bview` — каждые 8 ч, updates — каждые 5 мин `[V]` |
| 7. Коммерция | **Да.** RIPE NCC «grants by default a revocable permission» организациям, в том числе для платных сервисов, продуктов, отчётов, производных и комбинирования с другими данными `[V]` |
| 8. Лицензия | ToS RIPE NCC + условия RIS: принять ToS и дать атрибуцию (логотип RIPE NCC, ссылка на https://www.ripe.net/ris, boilerplate). Разрешение **отзывное**, в том числе для всех сразу, если RIPE NCC прекратит default permission `[V]` |
| 9. Хранение | Да `[E]`. NetScope: MRT-кеш ≤ 72 ч; архивы остаются у RIS |
| 10. Production | **Да** — ядро BGP-данных |
| RT | С задержкой: снимок раз в 8 ч, updates — до 5 мин плюс публикация `[V]`. Real-time — только RIS Live (5.3) |
| NetScope | 1a, уровень A. Набор путей (60 IPv4 + 40 IPv6 full-feed сессий) → RIB-вид не реже раза в 8 ч; топологический набор (все peer'ы) → `as_adjacency` раз в сутки (D-12). Updates по watchlist — Phase 1.5. Запасной путь при отзыве — RouteViews. **История (S6-40):** `path_epoch` — Phase 2, backfill из RIB-архивов RIS и RouteViews с разрешением 8 ч; в 1a пишется только журнал агрегированных префиксов B без `user_id`; доступность архивов за нужный период проверяет SP-07 |

### 5.3. RIS Live

| Вопрос | Ответ |
|---|---|
| 1. Данные | UPDATE, OPEN, NOTIFICATION, KEEPALIVE, RIS_PEER_STATE в JSON; фильтры по host, peer, path, prefix `[V]` |
| 2. API | WebSocket `wss://ris-live.ripe.net/v1/ws/`; firehose `/v1/stream/?format=json` или `sse`; рекомендован параметр `client=` `[V]` |
| 3. Ограничения | Медленного клиента отключают с финальной ошибкой; числовых лимитов нет `[V]` |
| 4. Регистрация | Нет; аутентификация «may change at a later stage» `[V]` |
| 5. Платные тарифы | Нет |
| 6. Обновление | Поток |
| 7–8. Коммерция, лицензия | Как у RIS `[V]` |
| 9. Хранение | Да `[E]` |
| 10. Production | Да, но без SLA `[V]` |
| RT | **Real-time**; цифр задержки нет `[V]` |
| NetScope | Phase 2 и только при требовании алертов < 15 мин (C-09). `?client=` и поле токена в конфигурации закладываются сразу (D-12) |

### 5.4. RIPEstat Data API

| Вопрос | Ответ |
|---|---|
| 1. Данные | 58 data calls: `looking-glass`, `bgp-state`, `routing-history`, `asn-neighbours`, `prefix-overview`, `rpki-validation`, `ris-peers` и др. `[V]` |
| 2. API | REST JSON `stat.ripe.net/data/<call>/data.json` `[V]` |
| 3. Ограничения | 8 одновременных запросов с IP; общего лимита нет; параметр `sourceapp` рекомендован (страница Data API, не ToS) `[V]` |
| 4. Регистрация | При регулярных запросах > 1 000 в сутки `[V]` |
| 5. Платные тарифы | Нет |
| 6. Обновление | От near-real-time (`looking-glass`) до 8 ч + updates (`bgp-state`) `[V]` |
| 7. Коммерция | **Только с письменного разрешения** (ToS ст. 3.3, stat@ripe.net) `[V]` |
| 8. Лицензия | ToS ст. 3.3: запрет «re-package, compile, re-distribute»; запрет распространяется и на комбинацию с другими источниками в коммерческом продукте `[V]` |
| 9. Хранение | Серая зона `[U]` |
| 10. Production | Нет без разрешения |
| RT | `looking-glass` — near-real-time `[V]` |
| NetScope | Уровень B. **Только dev и прототип**; данные RIPEstat не попадают в prod-хранилище (D-12). Противоречие «RIS commercial-use называет RIPEstat способом доступа к RIS» ↔ «ToS RIPEstat ст. 3.3» снимается письмом RIPE NCC, если RIPEstat понадобится в prod |

### 5.5. RIPE Atlas

| Вопрос | Ответ |
|---|---|
| 1. Данные | ping, traceroute (ICMP, UDP, TCP, Paris), DNS, TLS, HTTP (только к anchors), NTP `[V]`; 13 421 probes и 974 anchors на 02.2026 `[S]`. Built-in traceroute к root-серверам каждые 30 мин `[V]` |
| 2. API | REST API v2; выбор probes по `area`, `country`, `asn`, `prefix`, ID, повтору `msm` `[V]` |
| 3. Ограничения | Квоты UDM: ≤ 1 000 000 кредитов и ≤ 100 000 результатов в сутки; ≤ 100 одновременных измерений; ≤ 1 000 probes на измерение; ≤ 50 результатов/с на измерение; ≤ 25 периодических и ≤ 25 one-off одного типа к одной цели `[V]`. Фактический лимит аккаунта — `max_daily_credits` в `/api/v2/credits/` `[V]`: квоты читаются из API, а не зашиваются константами |
| 4. Регистрация | Да (API key) |
| 5. Платные тарифы | Нет; кредиты: traceroute — 30 за результат, one-off ×2 = 60 `[V]`. Источники кредитов — членство, спонсорство, перевод, ваучер (INFRA-11); хост probe получает 15 кредитов в минуту ≈ 21 600 в сутки `[V]` |
| 6. Обновление | One-off — результат через 8–10 с `[V]` |
| 7. Коммерция | ToS v3.5 (действует с 04.11.2025), ст. 4.5: «any commercial use of the RIPE Atlas Data is subject to prior permission by the RIPE NCC» `[V]`. Default permission при публичности всех измерений организации — только по поисковой выдаче; страница `atlas.ripe.net/docs/commercial-use` отвечает 404 (перепроверено 2026-12-15) `[S]`/`[U]`. «Commercial use» не определено (11.2 №14) `[U]` |
| 8. Лицензия | ToS v3.5: ст. 3.1 — цели (research, monitoring, debugging, alerting); ст. 4.2 — непубличные данные видны хостам probes и публичны в агрегате; ст. 4.6 — права RIPE NCC на Atlas Data `[V]` |
| 9. Хранение | `[U]` |
| 10. Production | Технически да; юридически — после письма |
| RT | По запросу: 8–10 с `[V]` |
| NetScope | Уровень B, **Phase 2** по письму и при названном источнике кредитов (D-11). В MVP — только интерфейс `MeasurementProvider` и контрактные тесты. В Atlas — случайный nonce на измерение. Собственные probes на наших VM — только через отдельный ADR. L0 (тот же /24 или /48) доступен только в Atlas: Globalping не отдаёт IP probe `[V]` |

### 5.6. RouteViews

| Вопрос | Ответ |
|---|---|
| 1. Данные | RIB и updates в MRT, BMP-поток (Kafka), REST API `[V]`/`[S]`; 883 full-route сессии от 277 ASN (2025) `[S]`; архив вырос с 11,1 до 67 ТБ за 2025 год `[S]` |
| 2. API | `archive.routeviews.org`, `api.routeviews.org`, `stream.routeviews.org` `[S]` |
| 3. Ограничения | Опубликованных лимитов нет |
| 4. Регистрация | Нет |
| 5. Платные тарифы | Нет |
| 6. Обновление | RIB — каждые 2 ч, updates — каждые 15 мин (FRR-коллекторы; интервал отсчитывается от старта демона) `[V]` |
| 7. Коммерция | **Да**, по Commercial Terms при продаже сервисов, продуктов, отчётов и производных `[V]` |
| 8. Лицензия | CC BY 4.0. Атрибуция: строка «This [Product/Report] utilizes data provided by RouteViews» со ссылкой на www.routeviews.org и фразой «Use of this data is subject to the CC BY 4.0 license»; логотип RouteViews; boilerplate о сборе данных с упоминанием archive.routeviews.org, lg.routeviews.org, api.routeviews.org. Лицензию могут отозвать «at any time» при отсутствии атрибуции или злоупотреблении `[V]`, перепроверено 2026-12-15. **BY или BY-SA:** текст страницы лицензий и главной — CC BY 4.0, футер ведёт на by/4.0, но одна гиперссылка в абзаце главной — на by-sa/4.0 `[V]`. Вероятна опечатка ссылки `[E]`; письменное подтверждение — SP-01 (ADF 11.2 №4). Профиль — `share_alike = false` (ADF §6.1, ревизия 4, S5-23) |
| 9. Хранение | Да |
| 10. Production | **Да** |
| RT | MRT — с задержкой (2 ч / 15 мин); Kafka (BMP) — real-time `[S]` |
| NetScope | 1a, уровень A, второй источник RIB-вида и смежности; `license_profile` с `share_alike = false` (S5-23). Запасной путь при отзыве RIS — и наоборот. RIB-архив — вход backfill `path_epoch` в Phase 2 (S6-40, SP-07) |

### 5.7. Globalping

| Вопрос | Ответ |
|---|---|
| 1. Данные | ping, traceroute (ICMP, TCP, UDP), MTR, DNS, HTTP `[V]`. Probes: 5 719+, 1 640+ ASN, 122+ стран (счётчик сайта на 2026-12-14) `[V]`. Объект `probe` в результате: `city`, `asn`, `network`, координаты, `tags`; probes в AWS, Google Cloud, Azure, Oracle Cloud автоматически получают тег региона (`aws-eu-west-1` и т. п.) и тег провайдера; всем probes назначаются `datacenter-network` или `eyeball-network` `[V]`. Hop MTR: `resolvedAddress`, `resolvedHostname` (PTR), `asn[]`, `stats` (RTT min/avg/max, loss) `[V]`, перепроверено 2026-12-15 через Context7 |
| 2. API | REST `api.globalping.io/v1/measurements` (POST — создание, GET — результат); `GET /v1/probes` — все probes онлайн с позицией и тегами, без лимита; `GET /v1/limits` — остаток `[V]`. Тот же набор probes повторяется передачей `id` прошлого измерения в `locations`; уникальных ID у probes нет `[V]` |
| 3. Ограничения | Без входа — 250 тестов/ч, ≤ 50 probes; с входом — 500 тестов/ч (≈ 12 000 в сутки), ≤ 500 probes; 1 probe = 1 тест; GET результата — ≤ 2 запросов/с на измерение `[V]`. Обход лимитов дополнительными аккаунтами, IP или probes запрещён (ToS §5) `[V]`. IPv6-цели — «experimental» `[V]` |
| 4. Регистрация | Токен аккаунта — для лимита 500 тестов/ч. NetScope: серверные аккаунты prod и staging на юрлицо оператора (чек-лист дня 0, S6-08); staging — только тесты и минимальный трафик, открыто раскрывается в письме G0-2 (вопрос (е)), чтобы это не читалось как обход лимитов по §5 (S5-20) |
| 5. Платные тарифы | Сверх лимита 1 тест = 1 кредит, $1 = 4 000 кредитов; хост probe — +150 тестов в сутки; бонус спонсорам 5% за каждые $100 за 12 мес. (кап 1 500%) `[V]` |
| 6. Обновление | По запросу; таймаут теста ≤ 30 с + ≈ 10 с на финализацию `[V]`. Измерения доступны в API до шести месяцев `[V]` |
| 7. Коммерция | ToS (Globalping Limited, Англия и Уэльс, действует с 2026-11-06): запрет коммерции касается только consumer-использования «for domestic and private use» (§9); для business-пользователей запрета нет; FAQ — «we support commercial use» `[V]`. **§4:** копировать или переиспользовать части сайта и платформы — только с письменного разрешения → письмо G0-2 в любом режиме `[V]` |
| 8. Лицензия | ToS; §3 — параметры и результаты измерений **публичны**, доступны любому, кто знает ID; §6.8 — security-тестирование запрещено, диагностика routing и latency разрешена `[V]`. Явной лицензии на перераспространение результатов нет `[U]`. Код — open source |
| 9. Хранение | Право хранить и показывать результаты в продукте — вопрос (г) письма G0-2 `[U]`. NetScope: сырой `jsonb` 90 дней, сводка без `user_id` — бессрочно; связь «пользователь — измерение» ≤ 12 мес. `[E]` (S5-74) |
| 10. Production | Технически да; юридически — после G0-2 |
| RT | По запросу, секунды; это не поток. SLO NetScope — p95 ожидания ≤ 2 мин с очередью (G0-3) |
| NetScope | Уровень B в обоих режимах (D-11, D-13). 1b: по инвайтам после G0-2, публично — после G0-1b и юридических артефактов измерений (S5-14, S6-37). До G0-2 — только внутренние R&D-измерения SP-02 и SP-05 в первой половине 1a (S6-37; для SP-05 — ≈ 2–5 тыс. целевых тестов): вопрос (ж) задаётся в письме дня 1, результаты до G0-2 не публикуются, при возражении Globalping тесты останавливаются (IR15-8). Пресет MTR, 3 probes, только для вошедших пользователей, точка B — IP-литерал. Ёмкость ≤ 70% лимита ≈ 350 тестов/ч. `asn` hop'а из Globalping не используется: IP→AS — IX-F → RIB → iptoasn. Сырой PTR — из `hops[].resolvedHostname` результата `[V]`; собственных DNS-запросов `worker-measure` не делает; источник `globalping` указывается в `source_set` и `basis[]` (ADF §5.6 п. 4, S5-19). Программный доступ третьих лиц к измерениям через API NetScope — только при письменном разрешении (вопрос (з)). Без письма — «BGP-атлас» |

### 5.8. bgp.tools

| Вопрос | Ответ |
|---|---|
| 1. Данные | `table.jsonl` (prefix → origin, видимость), `asns.csv` (с ручными правками имён bgp.tools), whois, теги `[V]`. Платный Customer API: prefix, prefix-realtime, ASN, as-cone, super-lg, bgp-rel-dump `[V]` |
| 2. API | HTTP с обязательным идентифицирующим User-Agent (формат «acmeco bgp.tools - contact@acme.co»), whois TCP/43 `[V]` |
| 3. Ограничения | `table.jsonl` — не чаще раза в 30 мин, кеш ≈ 2 ч; `asns.csv` — кеш 24 ч; скрейпинг HTML ведёт к бану без предупреждения `[V]`, перепроверено 2026-12-15 |
| 4. Регистрация | Для free-дампов нет; для платного API — договор |
| 5. Платные тарифы | Customer API по договору с Port 179 Ltd `[V]`; тарифы мониторинга £25–£500+ в мес. — проверкой фактов не подтверждены `[U]` |
| 6. Обновление | Дампы — ≈ 30 мин; `asns.csv` — сутки `[V]` |
| 7. Коммерция | Free API «free at use»; при публичном или коммерческом использовании — «credit bgp.tools on the page where the data is used» `[V]`. Premium-функции нельзя переуступать третьим лицам (ToS 3.5) `[V]` |
| 8. Лицензия | Явной лицензии на `asns.csv` и `table.jsonl` нет — только просьба об атрибуции `[V]`; права на использование в продукте — `[U]` (11.2 №19) |
| 9. Хранение | Кеширование предписано; длительное хранение — `[U]` |
| 10. Production | Ограниченно: SLA нет `[V]` |
| RT | Дампы ≈ 30 мин; платный prefix-realtime — по договору |
| NetScope | Не используется в MVP. `asns.csv` — кандидат после проверки условий в SP-01 (D-28; строка 14 раздела 11.1, утверждена в ADF §6.3, S5-21). bgp.tools как основа отклонён (D-12). Скрейпинг HTML — «Исключить» |

### 5.9. Hurricane Electric BGP Toolkit

| Вопрос | Ответ |
|---|---|
| 1. Данные | Веб-страницы AS, префиксов, IX, peer'ов |
| 2. API | Публичного API нет; при превышении лимита сайт предлагает «commercial API access» по контакту `[S]` |
| 3. Ограничения | Лимит запросов к сайту, числа не опубликованы `[S]` |
| 4–5. Регистрация, платные тарифы | Коммерческий доступ — индивидуально `[S]` |
| 6. Обновление | `[U]` |
| 7–8. Коммерция, лицензия | Условия использования не опубликованы `[U]`, перепроверено 2026-12-15 (не найдены) |
| 9–10. Хранение, production | Нет |
| RT | Веб по запросу |
| NetScope | Скрейпинг — «Исключить» (ADF §6.1). Не автоматизируется; только UX-референс. Как основа отклонён (D-12) |

### 5.10. RPKI (VRP)

| Вопрос | Ответ |
|---|---|
| 1. Данные | ROA → VRP; ASPA `[S]` |
| 2. API | **Архив RIPE NCC** `https://ftp.ripe.net/rpki/<tal>.tal/YYYY/MM/DD/` — каталоги всех 5 TAL (`afrinic`, `apnic`, `arin`, `lacnic`, `ripencc`), в дневном каталоге `roas.csv.xz` и `output.json.xz` (вывод Routinator) с контрольными суммами `.sha256` `[V]` (проверка ADF, ревизия 4). Локальный relying party — Routinator (BSD-3) или rpki-client (ISC) `[S]` с выдачей JSON, CSV, RTR — только в ветке условия №36 |
| 3. Ограничения | Лимитов архива не найдено; условия использования архива на странице не указаны `[U]` (ADF 11.2 №33) |
| 4. Регистрация | Нет; для TAL ARIN — принятие ARIN Relying Party Agreement: загрузка TAL означает согласие с RPA `[V]` (объявление ARIN 2019) |
| 5. Платные тарифы | Нет |
| 6. Обновление | Архив — ежедневный снимок `[V]`; цикл собственного RP 10–60 мин `[E]` — только в ветке №36 |
| 7. Коммерция | Да. Показ информации ARIN RPKI третьим лицам «for informational purposes» разрешён `[V]`. Условия архива RIPE NCC в публичном продукте и применимость ARIN RPA к VRP ARIN, валидированным третьей стороной, — SP-01 `[U]` (ADF 11.2 №33) |
| 8. Лицензия | По каждому из 5 TAL RIR; действующий текст ARIN RPA (PDF 2023-02-13) не извлечён `[U]` (ADF 11.2 №5); раздел 9 RPA о машиночитаемой передаче `[S]` |
| 9. Хранение | Да |
| 10. Production | **Да** |
| RT | Суточная задержка (снимок архива); в ветке №36 — почти real-time (цикл RP) |
| NetScope | 1a, уровень A с оговоркой. **Роли `rpki-rp` в MVP нет (S5-31):** `worker-ingest` раз в сутки скачивает через egress-proxy снимок VRP всех 5 TAL из архива RIPE NCC (домен `ftp.ripe.net` — в allowlist роли), проверяет `.sha256` и пишет в `routing.rpki_vrp`; ROV показывается «по снимку VRP на дату D», informational. API-выгрузка VRP — только после заключения юриста. `license_profile` на каждый TAL. RPA принимает юрлицо оператора до публичной беты (письмо ARIN, раздел 11); в ветке условия №36 (собственный RP с TAL ARIN, в том числе в dev и staging) — до первого запуска RP с TAL ARIN, потому что загрузка TAL означает согласие с RPA `[V]`; до принятия RPA TAL ARIN не загружается. Юрлицо оператора есть с T0 (S6-08). **Ветка (ADF 11.1 №36):** условия архива или ARIN RPA не допускают его использование либо суточной свежести мало → Routinator только по RRDP (`--disable-rsync`) и через egress-proxy (`--rrdp-proxy` `[V]`) с ACL роли «CONNECT :443 к любому домену с журналом», +0,75 ГБ RAM `[E]`; прямого выхода в интернет нет и в ветке |

### 5.11. Инструменты доступа к MRT: BGPKIT и BGPStream

Это не источники данных: они индексируют и разбирают архивы RIS и RouteViews. Данные остаются под лицензиями RIS и RouteViews.

| Инструмент | Что делает | Доступ | Свежесть | Лицензия | NetScope |
|---|---|---|---|---|---|
| BGPKIT Broker | Индекс MRT-файлов RIS и RouteViews | Публичный `api.bgpkit.com/v3/broker` или self-host (SQLite, Postgres) `[V]` | Индексация < 2–5 мин `[V]` | Код MIT `[V]`; условия публичного API Broker не проверены `[U]` — SP-01 (ADF 11.2 №37) | Используется как индекс метаданных MRT (D-12); в реестре ADF §6.1 — инструмент (S5-16): `license_profile` «метаданные», `display_scope = none`, данные остаются под условиями RIS и RouteViews. Вызовы — из `worker-ingest` через egress-proxy. Запасной путь — self-host Broker (MIT) или листинги архивов RIS и RouteViews |
| bgpkit-parser 0.25.1 | Разбор MRT (Rust; Python-обёртка) | Библиотека, CLI | — | MIT `[V]` | Используется (D-12) |
| CAIDA BGPStream | Единый доступ к RIS, RouteViews, RIS Live, BMP RouteViews `[V]` | libBGPStream, PyBGPStream, broker | Исторические данные и live | Код BSD-2 `[V]` | Запасной путь (D-12) |

### 5.12. Прочие источники маршрутизации и измерений

| Источник | Данные; API | Ограничения, регистрация, цена | Обновление; RT | Коммерция и лицензия | Хранение; production | NetScope |
|---|---|---|---|---|---|---|
| M-Lab | NDT, traceroute (scamper) к клиентам, reverse traceroute; BigQuery и GCS `[V]` | Квоты и оплата BigQuery — у пользователя | Continuous `[V]`; задержка часы–сутки `[U]` | CC0 1.0 `[V]`; IP клиентов в данных — вопрос приватности | Да; да | Не используется в MVP (рассматривался для валидации) |
| Team Cymru IP-to-ASN | IP → origin AS, префикс, страна, RIR; whois и DNS `[V]` | Злоупотребляющих null-route'ят `[V]`; бесплатно | Каждые 4 ч, > 50 BGP-peer'ов `[V]` | Коммерческие условия не указаны `[U]` | `[U]` | Не используется: IP→AS — IX-F → RIB → iptoasn |
| IODA | Сигналы отключений: BGP-видимость, активное зондирование, телескоп; dashboard и API `[S]` | Бесплатно | Near-real-time `[U]` | Код: использование вне академических целей — по разрешению `[S]`; данные `[U]` | `[U]` | Не используется (рассматривался) |
| IHR (IIJ) | AS hegemony, аномалии задержки; API, ежедневные дампы `[S]` | Бесплатно | Ежедневно `[S]` | `[U]` | `[U]` | Не используется |
| IRR (RADb, RIPE DB) | route/route6, aut-num, as-set; whois, RDAP | RADb — регистрация $595 в год, запросы бесплатно с лимитами `[S]`; RIPE DB AUP `[V]` | Постоянно | AUP; персональные данные | Без bulk | Не используется в MVP |
| PCH route collectors | MRT updates раз в минуту, суточный `show ip bgp` на > 225 IXP `[S]` | Бесплатно | 1 мин / сутки `[S]` | `[U]` | `[U]` | Не используется (PCH — «Исключить») |
| NLNOG RING | Shell-доступ к узлам операторов `[V]` | Только операторы с ASN; взнос — свой узел `[V]` | — | Модель доверия, «zero tolerance» к злоупотреблениям `[V]` | — | Не для продукта |
| Cloudflare Radar | Трафик, outages, BGP-аномалии (hijack, leak), связи AS `[S]`; REST, токен Account → Radar → Read `[V]` | 1 200 запросов за 5 мин на пользователя `[V]`; бесплатно | Почти real-time; события — 10–30 мин `[S]` | **Данные API — CC BY-NC 4.0** `[V]`; прямые загрузки — NC, графики — CC BY 4.0 `[S]`. Чужие слои Radar (RouteViews, CAIDA, PeeringDB, APNIC) брать у первоисточников | Нет | **Исключён** в любом режиме (NC) |

## 6. Инфраструктура: IXP, площадки, кабели, оптика

### 6.1. PeeringDB

| Вопрос | Ответ |
|---|---|
| 1. Данные | `org`, `net` (ASN, `info_type`, политики, `irr_as_set`), `ix`, `ixlan` (`rs_asn`), `ixpfx`, `netixlan`, `fac` (адрес, координаты, `campus_id`), `netfac`, `ixfac`, `carrier`, `campus`, `poc` `[V]`. На 2026-12-14: 36 155 networks, 1 335 IX, 5 911 facilities, 292 carriers, 76 campuses `[V]` |
| 2. API | REST/JSON `https://www.peeringdb.com/api/<obj>`; `since=<unix ts>` — инкремент, удалённые — `status=deleted`; `depth` 0–2 для списков `[V]`. Публичные дампы `public.peeringdb.com` — «you agree to adhere to our AUP» `[V]`. Клиент `peeringdb-py` (Django ORM, `PDB_SYNC_ONLY`) `[V]`; SQL-схему зеркала PeeringDB не гарантирует `[V]` |
| 3. Ограничения | Анонимно — 20 запросов/мин на IP; повторяющиеся одинаковые — 2/мин; одинаковые с ответом > 100 КБ — 1/ч. Аутентифицированно — 40/мин «per user or organization (when an organizational API key is used)» `[V]`. Рекомендации: пауза ≥ 2 с, батчи до 150 ASN в `asn__in`, свой User-Agent `[V]` |
| 4. Регистрация | Анонимный доступ есть; API-ключ (user или org) — для полной синхронизации `[V]` |
| 5. Платные тарифы | Нет; финансируется спонсорами `[S]` |
| 6. Обновление | Самодекларация сетей, IXP и операторов ЦОД; в API видна сразу; импорт IX-F JSON `[V]` |
| 7. Коммерция | **Только «Internet operational purposes approved by PeeringDB»** (troubleshooting, abuse reporting, «Internet research and analysis»); «compiling marketing lists, demographic mapping, or any other commercial application» исключены; передача «in bulk» — только с одобрения `[V]`, перепроверено 2026-12-15 |
| 8. Лицензия | All Rights Reserved + AUP; открытой лицензии нет. Код (peeringdb, peeringdb-py) — BSD-2-Clause, данные он не покрывает `[V]`/`[S]` |
| 9. Хранение | Вне одобренных целей без разрешения данные нельзя «reproduced, stored in a retrieval system, or transmitted» `[V]`, перепроверено 2026-12-15. `poc` — персональные данные (GDPR) |
| 10. Production | Технически — да (стабильный API, инкремент). Юридически — только по письму |
| RT | В API — почти real-time; на практике задержка равна интервалу синхронизации, 1–24 ч `[E]` |
| NetScope | **C-07′** (D-13; ADF §6.1, §3.1; R2-3):<br>• до `license_grant` — `internal_use_allowed = none`;<br>• `qa_only` в изолированной `qa_pdb` (dev, закрытый staging, QA) — только при положительном заключении юриста о QA-использовании или после письма;<br>• производные (гео hop'а `ixp_lan_pdb`, коррекция IP→AS по `netixlan`, группы `org`, ASN route server'ов) в публичных ответах не участвуют;<br>• QA-агрегаты по PeeringDB не публикуются, в том числе на странице «Как мы измеряем»;<br>• в фикстурах — синтетические записи;<br>• после grant — `pipeline` и классы grant; `pdb-*` — только при `bulk`;<br>• `poc` не синхронизируется и не хранится; координаты facility — как есть, без join с Nominatim (INFRA-9); экспорт — никогда целиком.<br>Позиция infra по R2-5 — раздел 14 |

**История.** У CAIDA есть архив ежедневных снимков PeeringDB с 2010-07-29, доступ через форму, условия — Public AUA CAIDA `[V]`. AUP PeeringDB к этим данным тоже применяется `[E]`. Архив не обходит C-07′.

### 6.2. IX-F Member Export и Euro-IX IXPDB

> **Проверка условий 2026-12-17** ([research/ixf-allowlist.md](research/ixf-allowlist.md)): из 37 крупных IXP экспорт IX-F есть у 27; явно разрешено публичное повторное использование — у **0**, условия не указаны — у 21, ограничивают — у 5 (MSK-IX, NAPAfrica, VIX, Megaport, SGIX). Ожидание «≤ 35% IXP» ниже до ответов на письма фактически **0%**: allowlist пуст, слой IXP выключен (fail-closed), письма — [docs/letters/ixf.md](../letters/ixf.md). Условия DE-CIX API адресованы клиентам («API Partners»), а не публичному экспорту `[V]`. Записи route server'ов есть лишь у 7 экспортов, городов площадок нет у 9. **Отступление:** кандидатов искали по `api.ixpdb.net/v1/provider/list` (один запрос, только как указатель) — до письма Euro-IX; в allowlist адрес экспорта берётся только с сайта самой IXP.

| Вопрос | Ответ |
|---|---|
| 1. Данные | **IX-F Member Export JSON 1.0:** LAN-префиксы `ixp_list[].vlan[].ipv4/ipv6.prefix`; адреса участников `member_list[].connection_list[].vlan_list[].ipv4/ipv6.address` с `member_list[].asnum`; признак route server `services[].type = ixrouteserver`; площадки `ixp_list[].switch[].city/colo` `[V]`. **IXPDB** — «live public source» данных IXP из IX-F (архитектура, участники, ёмкость) `[V]`; записи содержат `pdb_id` `[V]` |
| 2. API | IX-F — JSON по URL у каждого IXP `[V]`. IXPDB — «free API» `api.ixpdb.net` (Swagger) `[V]`; состав эндпоинтов не прочитан (SPA) `[U]` |
| 3. Ограничения | Лимиты `[U]`. Покрытие: в IXPDB 1 148 провайдеров, URL IX-F export есть у 407 (≈ 35%), участники — у 522 `[V]` (подсчёт по `api.ixpdb.net/v1/provider/list`, 2026-12-14) |
| 4–5. Регистрация, платные тарифы | Для чтения, по-видимому, не нужна; бесплатно `[U]` |
| 6. Обновление | Регулярный автоматический сбор у IXP `[S]` |
| 7. Коммерция | **Условия у каждого IXP свои** (например, «API Terms of Use» у DE-CIX `[S]`); полей лицензии в схеме IX-F нет `[V]`. IXPDB: «© IXPDB. All Rights Reserved», текст T&C не найден `[U]`; насколько данные IXPDB производны от PeeringDB — `[U]` (11.2 №6) |
| 8. Лицензия | По IXP; IXPDB — `[U]` |
| 9. Хранение | По условиям IXP `[U]` |
| 10. Production | IX-F — да, для IXP из allowlist; IXPDB — после письма |
| RT | Близко к real-time у IXP с автоматическим экспортом `[S]` |
| NetScope | **1a, уровень B / allowlist** (D-13). IX-F — единственный источник публичной разметки IXP-hop'ов, коррекции IP→AS (`ip_asn_source = ixf`) и ASN route server'ов (санитизация D-12) до grant PeeringDB. `license_profile` — на каждый IXP; ожидаемое покрытие ≤ 35% IXP `[E]` (11.2 №16). Слой `ixf-*` с пометкой «неполно». **Позиция IXP** — мультиточка площадок: `ixp_list[].switch[].city` из IX-F, сопоставленный с GeoNames (cities500/1000; metro по GeoNames ID, D-23), точность `metro` (GEOSPATIAL-5). `source_set` позиции = {IX-F этого IXP, GeoNames}. Nominatim для позиций публичных слоёв не используется (`display_scope = internal`, раздел 3.4); город без совпадения в GeoNames автоматически не позиционируется. Условия каждого IXP проверяются до 1a. IXPDB — по письму, только как индекс IX-F. OSM как источник IXP не используется: `telecom=internet_exchange` — 25 объектов `[V]` |

### 6.3. CAIDA

**Общие условия.**
- **Public AUA** (редакция 2022-08-11): «limited, non-exclusive, non-transferable, non-assignable, and terminable license»; «No license is granted for any other purpose and there are no implied licenses»; цитирование датасета и сообщение CAIDA о публикациях обязательны. О коммерческом использовании текст **молчит**: не разрешает и не запрещает `[V]`. Вывод «коммерция без разрешения недопустима» — инженерная интерпретация `[E]`.
- **Master AUA** (непубличные наборы): non-profit research, non-profit education, «commercial internal testing and evaluation of the data»; коммерция — через «full Commercial License» UC San Diego Office of Innovation & Commercialization `[V]`. Цена не опубликована `[U]`.

| Набор | Данные | Доступ | Обновление; RT | Объём | NetScope |
|---|---|---|---|---|---|
| AS Relationships (serial-1, serial-2) | p2c и p2p связи; serial-2 добавляет вывод по traceroute и multilateral peering `[V]` | `publicdata.caida.org`, листинг открыт без формы `[V]` | Ежемесячно; последний файл `20261201.as-rel2.txt.bz2` (2026-12-05) `[V]`; задержка — месяц | ≈ 2,2 МБ bz2 `[V]` | QA в `qa_caida` (shadow-инференс Phase 1.5); публикация метрик согласия — с цитированием и отчётом CAIDA |
| AS Organizations (AS2Org) | AS → `org_id`, имя, `opaque_id`; org → имя, страна `[V]` | publicdata + API `api.data.caida.org/as2org/v1` `[V]` | Каталог — «quarterly», листинг — ежемесячно `[V]` | txt.gz 3,9 МБ, jsonl.gz 4,4 МБ `[V]` | Только QA охвата группировки (D-28) |
| AS Rank | Ранг, customer cone, степени, связи, история `[V]` | GraphQL `api.asrank.caida.org/v2/graphql` + REST `[V]`; лимиты `[U]` | Топология ежемесячно, org и страна ≈ раз в 3 мес. `[V]` | JSON | Не используется; геолокация в AS Rank — от NetAcuity `[V]`, это добавляет неопределённость |
| ITDK | Router-level топология, алиасы, node → AS, геолокация узлов `[V]` | Старше года — по Public AUA; свежий год — по запросу (академия, госорганы США, корпоративные члены), обработка 2–3 рабочих дня `[V]` | ≈ 2 раза в год; публично с задержкой ≥ 1 года `[V]` | `[U]` | Не используется в MVP |
| Hoiho | Geohints из rDNS роутеров; 94,0% верно на хостнеймах **с geohint** для 13 суффиксов, regex которых подтвердили операторы; geohint есть у 8,8% из 2,56 млн роутеров (08.2020) `[V]` | `api.hoiho.caida.org` `[S]` | — | — | Каскад калиброванного профиля Phase 1.5 — после письма (D-22) |
| IXPs; архив PeeringDB | Слияние PeeringDB, PCH и HE `[V]`; ежедневные снимки PeeringDB `[V]` | publicdata; форма | Регулярно `[U]`; ежедневно | JSONL; SQL/JSON | Не используется: наследует AUP PeeringDB и NC-SA PCH `[E]` |

**Вопросы ТЗ, общие для CAIDA:** регистрация — форма для части наборов, листинги publicdata открыты `[V]`; платные тарифы — членство или лицензия UCSD OIC, цены не опубликованы `[U]`; локальное хранение — да в рамках лицензии, передача третьим лицам — нет (non-transferable) `[E]`; production — технически да, лицензионно — после письма `data-info@caida.org`; RT — нет, задержка от месяца до года.

**NetScope (C-03 = B+, ADF §5.9).** Уровень B. В MVP CAIDA не участвует в публичных значениях. Phase 1.5 — изолированный QA в `qa_caida`: без обучающей разметки, без join с prod, наружу только агрегаты. Оверлей CAIDA — только в карточке одной AS по письменному разрешению для этого оператора; никогда в PMTiles и bulk; в `commercial` выключен до лицензии UC San Diego OIC.

### 6.4. PCH IXP Directory

| Вопрос | Ответ |
|---|---|
| 1. Данные | Каталог IXP (статусы), подсети peering LAN, участники подсетей `[V]` |
| 2. API | `https://www.pch.net/api/ixp/directory/(STATUS)`, `/api/ixp/subnets/IXP_ID` (JSON, CSV), `/api/ixp/subnet_details/IXP_ID?subnet=` (JSON) `[V]` |
| 3–5. Ограничения, регистрация, платные тарифы | Лимиты `[U]`; регистрация не нужна `[V]`; бесплатно |
| 6. Обновление | Сводка обновлена 2026-12-14 `[V]`; частота набора `[U]` |
| 7–8. Коммерция, лицензия | **CC BY-NC-SA**: страница наборов — 3.0 Unported, футер сайта — 4.0; обе версии NonCommercial + ShareAlike `[V]` |
| 9–10. Хранение, production | Только некоммерчески; для NetScope — нет |
| RT | Нет |
| NetScope | **Исключён** в любом режиме (INFRA-10). Именно поэтому без PeeringDB адрес из LAN IXP вне allowlist не распознаётся (R2-2): других публичных источников LAN-префиксов в MVP нет |

### 6.5. Подводные кабели и landing points

**TeleGeography — публичная карта.**

| Вопрос | Ответ |
|---|---|
| 1. Данные | Кабельные системы (длина, landing points, владельцы, RFS, `is_planned`); геометрия — `MultiLineString`; landing points — `Point` с точностью до города `[V]`. Объём зависит от снимка: печатная карта 2026 (2026-03-02) — 694 системы и 1 893 landing stations `[V]`; JSON сайта на 2026-12-14 — 715 систем (736 features) и 1 930 landing points, у 1 928 положение известно `[V]` |
| 2. API | Официального публичного API нет. JSON-эндпоинты сайта (`/api/v3/cable/cable-geo.json` и др.) — внутренний бэкенд, не документированы `[E]` |
| 3. Ограничения | Карта «not an embeddable resource» `[V]` |
| 4–5. Регистрация, платные тарифы | Для просмотра нет |
| 6. Обновление | «Often» `[V]`; печатная карта — раз в год `[S]` |
| 7–8. Коммерция, лицензия | Ссылки, URL и скриншоты карты — CC BY-SA 4.0 с обязательным указанием TeleGeography `[V]`. Данные: «Access to the underlying databases remains restricted to paying subscribers» `[V]`. GitHub-репозиторий больше не поддерживается `[V]`; его старые копии распространялись по CC BY-NC-SA 3.0 `[S]` |
| 9–10. Хранение, production | Права на публичные JSON не предоставлены `[E]`; для production — нет |
| RT | Нет: задержка — дни–недели после анонсов `[E]` |
| NetScope | Публичные JSON и GitHub-копии — **«Исключить»** (запрещено и в ETL-политике). Ссылка на карту или скриншот с атрибуцией допустимы |

**TeleGeography Geocoded Data (платная).**

| Вопрос | Ответ |
|---|---|
| 1. Данные | Submarine Cable Map dataset; Data Center и Internet Exchange на уровне здания; Cloud Infrastructure `[V]` |
| 2. API | «JSON API» (GeoJSON, JSON) с поставкой в S3 клиента или по SFTP при каждом обновлении карты `[V]` |
| 3. Ограничения | Объём права на публичную раздачу геометрии, число продуктов, лимит MAU — не описаны `[U]` (INFRA-5) |
| 4. Регистрация | Договор |
| 5. Платные тарифы | **Годовая лицензия**, цена не публикуется — запрос через форму `[V]`; размер цены `[U]` (11.2 №7). Transport Networks (long-haul, ёмкость, цены) — подписка, цена по запросу `[V]`/`[U]` |
| 6. Обновление | При каждом обновлении карты `[V]` |
| 7–8. Коммерция, лицензия | «Use these data sets for interactive maps, data visualizations, and more» `[V]`; остальное — договор |
| 9. Хранение | По договору |
| 10. Production | **Да** — де-факто отраслевой стандарт |
| RT | Нет (дни–недели) |
| NetScope | **C-04 = A с гейтом, иначе C** (ADF §6.1, DL §5). Уровень C. Вопросы письма — раздел 11. G0-6 — неделя 6, оценивается в лимите G0-7 (S6-11). Лицензия подписана в лимите заказчика → отдельный `cables-<src>-*` с `valid_until` и purge; кабели — в 1a, если G0-6 пройден и лицензия подписана до заморозки 1a (контрольная точка «середина 1a»), иначе в 1b (ADF §7.2). Отказ, молчание, цена вне лимита или «только внутреннее использование» → C-04 = C: MVP без кабелей. Морские участки без лицензии — абстрактная дуга, landing points не синтезируются (INFRA-13, D-30). **Кабельные кандидаты** (`physical_inferred`) — не раньше включения калиброванного профиля: C-04 = лицензия, пройден G1.5-geo, top-1 ≥ 60–70% `[E]` на эталоне Phase 1.5 (`geo_reference`, hold-out) с латентной проверкой и пройдена UX-проверка (условие ADF 11.1 №7 в редакции ревизии 4, S5-04). SP-05 эталон не строит |

**Собственный каталог NetScope (решение владельца 2026-12-20, 17 §4).** Главные системы, факты собраны вручную: название, год, длина, владельцы, точки высадки. Файл — `backend/netscope/catalog/data/cables.json`.
- Источники фактов — сайты операторов и поставщиков, пресс-релизы, регуляторы, новости; у каждого кабеля ссылки, они же в карточке. TeleGeography, submarinecablemap.com, Infrapedia, submarinenetworks.com, map.kmcd.dev, Wikipedia и их копии запрещены (тест `test_package_sources_are_allowed`).
- Координаты точек высадки — города GeoNames (CC BY 4.0). Линии считает `tools/build_cables.py`: путь по сетке моря 0,25° в обход суши Natural Earth. Это схема, а не трасса.
- Источник в реестре — `netscope_cables`; класс тайлов `cables`, «неполные данные». Слой и карточка держатся на двух наборах — `netscope_cables` и `geonames`: отзыв любого снимает их (fail-closed). Natural Earth (общественное достояние) — только маска суши для построения линий: в `derived_from` указан, атрибуция не требуется.
- **Решение владельца 2026-12-22:** список map.kmcd.dev — только подсказка, какие кабели и расхождения проверить: у 619 из 728 его записей — формат и данные TeleGeography, лицензии у файлов нет. Из него не берутся ни значения, ни линии, ни тексты; в `sources` он запрещён тестом. Файлы в репозиторий не кладутся.
- Ревью 2026-12-22: длины из Wikipedia, сосланные там на TeleGeography (FASTER, Curie), убраны, MAREA — по Telxius. **Решение владельца 2026-12-22:** Wikipedia — не источник фактов каталога, только указатель на первоисточник; кабели, державшиеся на ней, перепроверены, неподтверждённое убрано (research/step2-review.md, «Кабели»). Тест `test_package_sources_are_allowed` запрещает ссылки на Wikipedia в `sources`.
- Партия 2 (2026-12-22): проверено 64 кабеля, добавлено 50, в каталоге 270 (20 планируемых; у 69 города высадки подтверждены не полностью — пометка в карточке). Не взяты: без открытых источников о городах или о самом кабеле — `baltica`, `globalconnect-aurora`, `h2he`, `pencan-9`, `jakasusi`, `scip-philippines`, `ndtn-philippines`, `csn-thailand`; не построены и без срока — `csn-2`, `nzadi`; дубль `norsea-com-1` — `tampnet`; схема вводила бы в заблуждение — `poseidon` (кольцо в море), `tlssc` (одна высадка, дальше соединение в море); последний признак работы — 2007 год — `sub-surabaya-banjarmasin`. Название, которого нет в открытых источниках, не ставится: берётся то, что пишут владелец или пресса.

**Открытые альтернативы** (на 2026-12-14):

| Источник | Покрытие | Лицензия | NetScope |
|---|---|---|---|
| OSM | 62 `telecom=cable_landing_station`; 8 764 линии `seamark:type=cable_submarine` и 7 272 `submarine=yes` — фрагменты у берегов без привязки к системе `[V]`/`[E]` | ODbL `[V]` | Линии — только проверка SP-06 (2–3 дня). Вариант B C-04 — лишь при ≥ 80% покрытия топ-50 систем, с меткой «community-mapped, incomplete — показано N из ≈ 715 систем», confidence ≤ Low и запретом в кабельных гипотезах. Ожидаемый исход — порог не достигается `[E]`. Станции высадки (62) — точками слоя `open-osm-*` с 1a, «OSM, неполно», без привязки к кабельным системам (S6-02, раздел 6.6) |
| Wikidata | 226 элементов «submarine communications cable», 126 из них с координатами, местом или страной (≈ 32% от 715) `[V]`/`[E]` | CC0 `[V]` | Справочно; кабели — только в варианте B C-04 |
| Infrapedia | Subsea, terrestrial, ЦОД; данные не скачиваются `[S]` | ToS: «not for resale», личное использование `[S]` | **Исключить** |
| ITU Interactive Transmission Maps / BBmaps | Национальные backbone; кабели в ITM — данные TeleGeography `[S]` | Общие условия ITU — некоммерческое по умолчанию `[V]`; условия подсайта `[U]` | **Исключить** |

### 6.6. ЦОД и площадки (facility)

| Источник | Что даёт | Условия | NetScope |
|---|---|---|---|
| PeeringDB `fac`, `netfac`, `ixfac` | 5 911 площадок с адресом и координатами, присутствие сетей `[V]` | AUP (6.1) | Слой facility — только после grant |
| TeleGeography Data Center (Geocoded Data) | Площадки на уровне здания `[V]` | Годовая лицензия | Запасной путь слоя facility при лицензии; цена пакета — в письме G0-6 |
| OSM `telecom=data_center` | 4 926 объектов, без связей «сеть ↔ площадка» `[V]` | ODbL; не сливать построчно с PeeringDB и TeleGeography (Collective Database Guideline) `[V]` | **Используется с 1a** — класс PMTiles `open-osm-*` (вместе со станциями высадки), уровень A, ODbL, отдельно: collective database без слияния с PeeringDB, TeleGeography и IX-F; `display_scope` {`per_object`, `bulk`}; подпись «OSM, неполно»; при любом исходе G0-6 и G0-9 (S6-02). Share-alike — только на выборку OSM; она или способ её получения публикуются на странице «Источники» `[S]`; обязательства подтверждает юрист в SP-01 (ADF 11.2 №41). Слой снимается по условию ADF 11.1 №43: юрист признаёт обязательства ODbL несовместимыми с режимом продукта или выборка покрывает < 50% `[E]` известных площадок топ-50 метро по проверке QA |
| Data Center Map | Data Explorer, экспорт KMZ/SHP/GeoJSON; API «later» `[S]` | Проприетарная, цена не опубликована `[U]` | Не используется |
| DC Hub | Платформа ЦОД; Pro $1 188 в год, Enterprise $5 990 в год `[S]` | Права на реэкспорт `[U]` | Не используется |
| ATLAS (Global-Data-Center-Map) | 18 110 ЦОД, источники — «open sources» без перечня `[V]` | Провенанс `[U]` | Не использовать (риск чужих прав) |

### 6.7. Наземная оптика

Глобального открытого набора для коммерческого использования нет `[E]`. Слой terrestrial fiber в MVP не обещается (D-19, Won't). Слой OSM `open-osm-*` (S6-02) включает только ЦОД и станции высадки; линии `telecom:medium=fibre` и `communication=line` в него не входят.

| Источник | Покрытие | Лицензия | Статус |
|---|---|---|---|
| OSM `telecom:medium=fibre`, `communication=line` | 36 263 и 15 784 объекта, фрагментарно `[V]` | ODbL | Не в MVP |
| AfTerFibre (NSRC) | Африка, ≈ 70% полноты по оценке 2019 г. `[S]`; сайт переехал на afterfibre.opentelecomdata.org `[V]` | CC BY 4.0 — только по вторичному источнику `[S]`; на сайте проекта не видна `[U]` | **Отложить** до подтверждения лицензии |
| ITU BBmaps | Национальные backbone `[S]` | Некоммерческое по умолчанию `[V]` | **Исключить** |
| Open Fibre Data Standard | Стандарт формата; реестра наборов нет `[S]` | — | Кандидат будущего импорта |
| Internet Atlas (UW-Madison) | Long-haul США, данные 2014–2017 `[S]` | Академический доступ `[U]` | Не для коммерции |
| TeleGeography Transport Networks | Long-haul и подводные сети, ёмкость `[V]` | Подписка `[U]` | Не используется |
| OpenInfraMap | Визуализация OSM-инфраструктуры `[V]` | Данные ODbL, аналитика CC BY, код BSD-3 `[V]`; политики для тайлов нет `[U]` | Не используется; образец конвейера OSM → тайлы |

### 6.8. Снимок Земли: NASA Blue Marble

**Решение владельца 2026-12-22 (17 §4).** Фон карты — Blue Marble: Next Generation, композит за июль 2004 года с рельефом суши и дна океана, 21600×10800.
- Условия: правила NASA для изображений — материалы NASA в США обычно не защищены авторским правом, NASA указывается как источник, одобрение NASA не подразумевается, логотип не используется (https://www.nasa.gov/nasa-brand-center/images-and-media/, проверено 2026-12-22).
- Источник в реестре — `nasa_blue_marble`, класс тайлов `imagery`, атрибуция «Imagery: NASA Blue Marble» — пока снимок на карте.
- Набор не обновляется: `netscope ingest imagery` выполняется один раз, адрес и SHA-256 файла закреплены в `ingest/_internal/imagery.py`.

## 7. Реестры, имена AS и организации

| Вопрос | RIR delegated stats (extended) | RDAP / WHOIS | iptoasn |
|---|---|---|---|
| 1. Данные | Распределение ASN, IPv4, IPv6 по RIR и странам; в extended-формате — `opaque-id` держателя `[V]` | Регистрационные данные IP, ASN, организаций, контактов | IP-диапазон → ASN, страна, описание AS (v4, v6, combined) `[V]` |
| 2. API | Файлы формата RIR Statistics Exchange (поля registry, cc, type, start, value, date, status, opaque-id) у каждого RIR; сводный NRO-файл `[V]` | RDAP (JSON) у каждого RIR, bootstrap IANA (RFC 9224) `[V]`; whois | Загрузка; публичный API закрыт 2020-12-31, есть self-host `iptoasn-webservice` `[V]` |
| 3. Ограничения | Нет | rdap.org — «10 requests in 10 seconds», затем 429; для production — свой клиент с bootstrap `[V]`. RIPE DB AUP (5.1) `[V]`. Лимиты ARIN не опубликованы `[U]`. ARIN Bulk Whois — только для «Internet operational or technical research purposes», редистрибуция запрещена `[S]` | Нет |
| 4. Регистрация | Нет | Нет | Нет |
| 5. Платные тарифы | Нет | Нет | Нет |
| 6. Обновление | Ежедневно; выкладка в течение 3 рабочих дней `[V]` | Real-time по запросу | Ежечасно `[V]` |
| 7. Коммерция | Вероятно да `[E]` | По запросу — да; массовая выгрузка — нет | Да |
| 8. Лицензия | На странице NRO условия не указаны `[V]`; формальная лицензия `[U]` | Отдельные ToS каждого RIR `[U]`; персональные данные — GDPR `[E]` | PDDL 1.0 (public domain) `[V]` |
| 9. Хранение | Да | Кеш не-персональных полей; без bulk | Да |
| 10. Production | Да | Да — запросы по требованию с кешем | Да |
| RT | Нет (сутки) | Да | Почти (час) |
| NetScope | **A после проверки SP-01** (FR-14, D-28). Группы держателей — opaque-id внутри одного RIR; группировка пересчитывается по каждому файлу: стабильность значения между версиями не гарантирована `[S]` (11.2 №18). Страна регистрации — только справочно, никогда как якорь на карте | **A после проверки SP-01.** Имя группы — из RDAP (кеш, rate limits). До проверки или при отказе — имя AS из iptoasn, без группировки | **1a, A.** `as_name` с provenance; fallback IP→AS (`ip_asn_source = iptoasn`) |

**Не используются:** ASdb (Stanford; классификация AS, «for research use», лицензия `[U]`) и APNIC aspop (пользователи на AS, лицензия `[U]`) `[S]`. `asns.csv` bgp.tools — кандидат после SP-01 (5.8). CAIDA AS2Org — только QA (6.3). PeeringDB `org` — только после grant.

## 8. Геоданные и подложка

### 8.1. IP-геолокация

| Вопрос | DB-IP Lite | MaxMind GeoLite2 | IPinfo Lite | IP2Location LITE |
|---|---|---|---|---|
| 1. Данные | IP → страна; город (регион, город, координаты); ASN Lite `[V]` | City, Country, ASN `[V]`; радиус «от нескольких км до 1 000 км» `[V]` | ASN, имя AS, домен AS, страна, континент `[V]` | DB1 (страна) … DB11 (город, координаты), IP2Proxy PX1/PX10, ASN LITE `[V]` |
| 2. API | Только загрузка CSV и MMDB (City Lite: CSV 635,3 МБ, MMDB 119,5 МБ, gz) `[V]` | `.mmdb`/CSV — 30 загрузок в сутки; web service — 1 000 запросов в сутки `[V]` | API `api.ipinfo.io/lite/<ip>` «without usage limits»; загрузки CSV, MMDB, JSON, Parquet `[V]` | Загрузка `[V]` |
| 3. Ограничения | Точность и покрытие города ниже коммерческих баз `[V]` | Нельзя определять адрес или домохозяйство `[V]` | — | Проприетарные LITE-базы: §5(b) — CSV не распространять никогда; §5(c) — запрет сервиса, «whose primary … purpose is to provide IP geolocation, proxy/VPN detection, or ASN data» третьим лицам `[V]` |
| 4. Регистрация | Нет, только согласие с лицензией `[V]` | Аккаунт и license key обязательны `[V]` | Токен `[V]` | Бесплатный аккаунт `[V]` |
| 5. Платные тарифы | Есть (платные базы DB-IP) | Commercial GeoLite: City $10 000, Country $5 000, ASN $5 000 в год на продукт «where you will not share the GeoLite Data»; показ пар «IP → местоположение» третьим лицам — отдельная котировка `[V]` | Core $26/мес … Max $212/мес; скачивание баз — от $1 000/мес `[V]` | Платные IP2Location DB |
| 6. Обновление | Ежемесячно (текущий релиз — декабрь 2026) `[V]` | Дважды в неделю `[S]` | Ежедневно `[V]` | Ежемесячно `[S]` |
| 7. Коммерция | Да `[V]` | Показ третьим лицам — юридически неясно: EULA §6.1 запрещает раскрытие «except as explicitly permitted by the Creative Commons License» `[V]`; граница CC ↔ §6.1 — `[U]` | Да, «into commercial and non-commercial applications» `[V]` | CC-базы — да; прочие — с ограничениями §5 `[V]` |
| 8. Лицензия | CC BY 4.0; ссылка на DB-IP.com на страницах, где используются результаты `[V]` | EULA (12.02.2026): копирайтные элементы — CC BY-SA 4.0 + лицензия «for internal business purposes»; удалять старые версии в течение 30 дней (§6.3); бесплатную раздачу могут прекратить (§9) `[V]` | CC BY-SA 4.0; «IP address data is powered by IPinfo» `[V]` | DB1, DB11, PX1, PX10, ASN LITE — «governed exclusively by» CC BY-SA 4.0; прочие — проприетарная Version 1.1 `[V]` |
| 9. Хранение | Да | Да, с удалением старых версий за 30 дней `[V]` | Да | Да |
| 10. Production | Да | Для публичного показа — рискованно `[E]` | Да (страна и ASN) | CC-базы — да |
| RT | Нет (месяц) | Нет | ≤ 24 ч | Нет |
| NetScope | **1a, A.** Город конечных точек (с ASN из своей RIB). Для hop'ов в профиле MVP — только текстовая подпись страны «по geo-IP, не проверено», без точки. В Phase 1.5 — только prior каскада | **Отложить.** Не в публичном контуре (D-22); в MVP не загружается | **Исключён из MVP** (D-13, DATA-9: CC BY-SA → риск производной базы). Возврат — по замеру | Базы вне CC-перечня — **«Исключить»**. CC BY-SA-базы (DB1, DB11, ASN LITE) **исключены из MVP** по тому же основанию, что IPinfo Lite: share-alike производной базы (ADF §6.1, ревизия 4, S5-22). Возврат — только через пересмотр |

| Источник | Данные; API | Обновление | Условия | NetScope |
|---|---|---|---|---|
| RIPE IPmap | Геолокация инфраструктурных IP: движки `single-radius`/`latency`, `reverse-dns`, `crowdsourced`, `ixp` (PeeringDB), `worlds`; `ipmap-api.ripe.net/v1/locate/{ip}/best`, `/partials`, `/all`; ежедневные полные дампы `ftp.ripe.net/ripe/ipmap/` `[V]`; лимиты не опубликованы `[U]`; score — «NOT an accuracy factor» `[V]`; регистрации нет, просят `client` `[V]` | Дампы ежедневно; API по запросу `[V]` | RIPE NCC ToS ст. 3.5: явного права на перераспространение нет; отдельных условий IPmap не найдено `[V]`/`[U]` | **B, по письму** RIPE NCC; каскад калиброванного профиля Phase 1.5. Движок `ixp` опирается на PeeringDB — ещё одна причина не брать IPmap без письма `[E]` |
| Geofeeds (RFC 8805 / RFC 9632) | CSV геолокации префиксов от операторов; ссылка — `geofeed:` в `inetnum`; возможна RPKI-подпись `[V]` | Забирать не чаще раза в неделю, если `Expires` не говорит иное `[V]` | Лицензии на файлы обычно не указаны `[U]` | Кандидат эталона E3 в Phase 1.5 после SP-01 (ADF §6.3) |
| Публичные списки IP-диапазонов облаков и хостеров | Диапазоны с регионом ДЦ | `[U]` | Условия использования файлов `[U]` (11.2 №23) | Эталон E3 и ориентиры — Phase 1.5 после SP-01. **MVP не блокирует** (R3-1) |
| Документация регионов облаков (AWS, GCP, Azure, OCI) | Коды регионов и города; зоны доступности AWS одного региона — в пределах 100 км `[V]` | По мере открытия регионов `[E]` | Факты, таблица ведётся вручную `[E]` | 1b: таблица «регион → метро» (≈ 100–150 строк) и список AS каждого провайдера (ведётся вручную вместе с таблицей и сверяется с origin-AS префиксов провайдера в своей RIB — ADF §5.6 п. 1) для probe-якорей профиля MVP. U_anchor = 100 км `[E]` для всех провайдеров; основание для AWS — зоны доступности региона в пределах 100 км друг от друга `[V]`; расстояние от метро-точки таблицы до AZ не опубликовано — проверка в SP-05. Local Zones и Wavelength — ADF 11.2 №31 `[U]` |

### 8.2. Gazetteer, базовые слои, геокодинг

| Вопрос | GeoNames | Natural Earth | Wikidata | Overture Maps | Nominatim (публичный) |
|---|---|---|---|---|---|
| 1. Данные | > 32 млн названий, > 13 млн объектов; `cities500/1000/5000/15000` ≈ 185/130/50/25 тыс.; `alternateNamesV2` `[V]` | Границы, береговые линии, населённые пункты 1:10m/50m/110m `[V]` | Структурированные атрибуты кабелей, IXP, ЦОД, городов `[V]` | Divisions, Places, Buildings, Transportation `[V]` | Адресный геокодинг OSM `[V]` |
| 2. API | Дампы; web services (search, reverse geocoding) `[V]` | Файлы | SPARQL, дампы | Файлы | REST |
| 3. Ограничения | Web services — 10 000 кредитов в сутки и 1 000 в час на `username` `[V]` | Нет | Нет | Нет | ≤ 1 запроса/с суммарно; автокомплит запрещён; идентифицирующий User-Agent; кеш обязателен; bulk — только однопоточно и разово `[V]` |
| 4. Регистрация | `username` для web services `[V]` | Нет | Нет | Нет | Нет |
| 5. Платные тарифы | Premium: от 40 € за 100 тыс. до 500 € за 5 млн кредитов `[V]` | Нет | Нет | Нет | Нет (self-host — ≥ 1 ТБ диска, 128 ГБ+ RAM `[V]`) |
| 6. Обновление | Дампы — ежедневно, плюс `modifications-<date>.txt` `[V]` | Редко | Непрерывно | `[U]` | По запросу |
| 7–8. Коммерция, лицензия | CC BY 4.0, коммерция разрешена `[V]` (about.html; `/export/` пишет «cc-by») | Public domain, атрибуция «unnecessary» `[V]` | CC0 `[V]` | Divisions, Buildings, Transportation, Base — ODbL; Places — CDLA-Permissive-2.0 / Apache-2.0 / CC0 `[V]` | ODbL `[V]` |
| 9–10. Хранение, production | Да; для production — локальные дампы, не web service `[E]` | Да | Да | Да | Только разово |
| RT | Неприменимо | Неприменимо | Почти | — | По запросу |
| NetScope | **1a, A.** cities5000 — автокомплит; cities500/1000 — привязка, в том числе позиций площадок слоя IXP (`ixf-*`, раздел 4); `name_ru`; нормализация metro по GeoNames ID (D-23); `open-*` | **1a, A.** Страны; `open-*` | Справочно; кабели — только в варианте B C-04 | Не используется | **A**, только backend, разово, ≤ 1 запроса/с; отдельная ODbL-таблица без join к PeeringDB и TeleGeography (INFRA-9, D-23); `display_scope = internal` — для позиций публичных слоёв не используется |

### 8.3. Подложка карты

**Общее правило ODbL** `[V]` (OSMF Licence FAQ, Collective Database Guideline):
- публично используемая Derivative Database остаётся под ODbL;
- Collective Database не распространяет share-alike на независимые наборы. «Reference» включает ключ БД и любой join;
- Produced Work (карта, тайлы) можно лицензировать как угодно, но получатель вправе запросить использованные данные и Derivative Database. Если данные OSM не менялись, достаточно указать на openstreetmap.org;
- атрибуция «© OpenStreetMap contributors» со ссылкой на /copyright обязательна всегда.

Следствие для NetScope `[E]`: OSM-производные данные хранятся отдельными слоями и таблицами. Записи PeeringDB и TeleGeography не обогащаются координатами из OSM, если результат уходит наружу. Слой `open-osm-*` (S6-02) — именно такая отдельная выборка: тест lineage запрещает предков PeeringDB и TeleGeography в его значениях (D-29, R4.2).

| Вопрос | Protomaps basemaps | OpenFreeMap | Тайл-сервер OSMF | MapTiler / Stadia / CARTO |
|---|---|---|---|---|
| 1. Данные | Векторная подложка OSM, z0–15 `[V]` | Векторные тайлы OSM, схема OpenMapTiles `[V]` | Растровые тайлы OSM | Коммерческие подложки |
| 2. API | Загрузка PMTiles; хотлинк «discouraged», URL могут меняться; рекомендовано копировать в своё облачное хранилище; BLAKE3-хеши сборок `[V]`, перепроверено 2026-12-15 | Публичные тайлы без ключей `[V]` | `tile.openstreetmap.org` | API-ключ |
| 3. Ограничения | Условий fair use и лимитов на странице загрузок нет `[V]`, 2026-12-15 | Без SLA `[V]` | Запрещены bulk, scraping, предзагрузка, offline; best-effort `[V]` | Free-тарифы MapTiler и Stadia — некоммерческие `[V]` |
| 4–5. Регистрация, цена | Нет; бесплатно. Хранение z0–10 ≈ 4 ГБ `[E]` в R2 ($0,0185/ГБ·мес с 2027-01-01 `[V]`) | Нет; бесплатно | Нет | MapTiler Flex — $30/мес; CARTO Commercial — $500/мес `[V]`/`[S]` |
| 6. Обновление | Ежедневные сборки v4; планета ≈ 120 ГБ `[V]` | Еженедельные дампы `[V]` | — | — |
| 7–8. Коммерция, лицензия | ODbL Produced Work; атрибуция OSM обязательна `[V]` | Коммерция — да; атрибуция OpenFreeMap, OpenMapTiles, OSM `[V]` | «Not intended for commercial use» `[V]` | По тарифу |
| 9–10. Хранение, production | Да; да | Да; без SLA | Нет | Да, дорого при росте `[E]` |
| NetScope | **1a, A** (D-08): выборка z0–10 (+z11–12 для регионов), maxZoom 12, класс `base-*`, Cloudflare Worker (pmtiles + Cache API), свои глифы и спрайты (набор `protomaps/basemaps-assets`: шрифты Noto Sans — SIL OFL, спрайты — производные MIT-лицензированных tangrams/icons `[V]`, 2026-12-15; окончательный набор — SP-04). Письмо Protomaps — проверка к G0-4, gate не блокирует. **Ветка «Protomaps не подтверждает условия»** (ADF 11.1 №37, S5-18): собственная сборка basemap раз в квартал — z0–10 (+ z11–12 по регионам) из OSM (ODbL) открытым профилем Protomaps basemap на эфемерной почасовой VM, ≈ $5–20 за сборку `[E]`; формат PMTiles и стиль не меняются | Только dev (D-08); в ветке №37 — тоже только dev | Не используется | Отклонены (D-08) |

## 9. Real-time или задержка

**Вывод.** Из источников NetScope в реальном времени доступны только:
- поток BGP: RIS Live и BMP/Kafka RouteViews `[S]`;
- живые справочники: API PeeringDB, RDAP, IX-F у IXP с автоматическим экспортом `[S]`;
- измерения по запросу: Globalping, RIPE Atlas — но только из точек, где есть probe.

Всё остальное приходит с задержкой от минут до года. В MVP потоковых источников нет — это решение C-09 и D-12, а не ограничение данных.

| Источник | Характер у источника | Задержка у источника | Что берёт NetScope | Свежесть в NetScope |
|---|---|---|---|---|
| RIS MRT | Пакет | `bview` 8 ч; updates 5 мин `[V]` | `bview` набора путей и топологического набора | RIB-вид ≤ 8 ч, staleness ≤ 10 ч в 95% времени; `as_adjacency` — 24 ч |
| RouteViews MRT | Пакет | RIB 2 ч; updates 15 мин `[V]` | RIB | То же |
| RIS Live; RouteViews BMP | Поток | Секунды `[V]`/`[S]` | Не берёт в MVP | Phase 2 (RIS Live) |
| MRT updates RIS и RouteViews | Пакет | 5 / 15 мин `[V]` | Не берёт в MVP | Phase 1.5, по watchlist каждые 15–60 мин |
| RIPEstat `looking-glass` | По запросу | Near-real-time `[V]` | Только dev | — |
| Globalping | По запросу | Секунды; таймаут ≤ 30 с + ≈ 10 с `[V]` | MTR | p95 ожидания ≤ 2 мин (SLO, G0-3); кеш результата 15–60 мин |
| RIPE Atlas | По запросу; built-in — периодически | One-off 8–10 с; built-in 30 мин `[V]` | Не берёт в MVP | Phase 2 |
| PeeringDB | Живой API | Сразу; синхронизация 1–24 ч `[E]` | Только после grant (или `qa_pdb`) | — |
| IX-F export | Живой файл у IXP | Близко к real-time `[S]` | Allowlist | Ежедневная загрузка `[E]`, уточнение Stage 5 |
| RPKI VRP | Суточный снимок архива RIPE NCC; цикл RP — только в ветке №36 | Сутки `[V]`; RP — 10–60 мин `[E]` | Снимок VRP 5 TAL → `routing.rpki_vrp` (S5-31) | Раз в сутки; ROV «по снимку VRP на дату D» |
| RDAP | По запросу | Real-time | Имена групп (кеш) | Срок кеша — 06 |
| iptoasn | Файл | Ежечасно `[V]` | Полный файл | Ежедневная загрузка достаточна `[E]` (infra §D.5) |
| RIR stats | Файл | Ежедневно, до 3 рабочих дней `[V]` | extended-файлы | Ежедневно |
| GeoNames | Дамп | Ежедневно `[V]` | cities, `alternateNamesV2` | Частоту задаёт 06 `[E]` |
| DB-IP Lite | Файл | Ежемесячно `[V]` | City Lite | Ежемесячно |
| Protomaps | Сборка | Ежедневно `[V]` | Выборка z0–10 (+z11–12) | Пересборку задаёт 10 `[E]` |
| CAIDA | Файлы | Месяц; ITDK ≥ 1 года `[V]` | AS-rel, AS2Org в `qa_caida` | Phase 1.5, ежемесячно |
| TeleGeography Geocoded Data | Поставка | Дни–недели `[E]` | При лицензии | По поставке |
| OSM | Planet и diff | Неделя; diff — минуты–сутки `[V]`/`[S]` | Выборка `telecom=data_center` и станций высадки → `open-osm-*` с 1a (S6-02); линии кабелей — только SP-06 | По пересборке слоя `[E]`. *Шаг 1 (2026-12-17):* вручную, `netscope ingest osm-telecom` — один запрос к публичному Overpass (`nwr["telecom"~"^(data_center\|cable_landing_station)$"]; out center tags;`), раз в месяц или реже; текст запроса — у источника на странице «Источники» |
| Cloudflare Radar | API | 10–30 мин `[S]` | Исключён | — |

## 10. Итоговая таблица (ТЗ §3)

Колонка Usage: фаза · лицензионный уровень · `display_scope` (стартовый профиль, раздел 3.4) · решение.

| Source | Data | API | Update Frequency | Cost | License | Usage |
|---|---|---|---|---|---|---|
| RIPE NCC (общие ToS, RIPE Database) | Сервисы RIS, RIPEstat, Atlas, IPmap; RIPE DB; RIR stats | whois, RDAP, REST, FTP — по сервису | По сервису | Бесплатно | ToS ст. 2.2, 3.4, 3.5; RIPE DB AUP `[V]` | Зонтик: решения — по строкам сервисов; письмо RIPE NCC в SP-01 |
| RIPE RIS MRT | RIB (`bview`) и updates peer'ов 23 RRC `[V]` | HTTPS-архив MRT `[V]` | `bview` 8 ч; updates 5 мин `[V]` | Бесплатно | Отзывное разрешение на коммерцию с атрибуцией `[V]` | 1a · A · {`per_object`, `aggregate`, `bulk`} · используется: RIB-вид, `as_adjacency`, `prefix_origin` |
| RIS Live | BGP UPDATE и состояния peer'ов, JSON `[V]` | WebSocket, SSE; без аутентификации («may change») `[V]` | Real-time, без SLA `[V]` | Бесплатно | Как RIS `[V]` | Phase 2 · A · {`per_object`} · не в MVP; при алертах < 15 мин (C-09) |
| RIPEstat Data API | 58 data calls `[V]` | REST JSON; 8 одновременных запросов с IP `[V]` | От near-real-time до 8 ч `[V]` | Бесплатно | ToS ст. 3.3: коммерция и комбинирование — по письму `[V]` | dev · B · `none` · только dev и прототип |
| RIPE Atlas | ping, traceroute (Paris), DNS, TLS, HTTP; 13 421 probes `[S]` | REST API v2 с ключом; квоты UDM `[V]` | One-off 8–10 с; built-in 30 мин `[V]` | Кредиты; one-off traceroute — 60 за результат `[V]` | ToS v3.5 ст. 4.5 — по разрешению `[V]` | Phase 2 · B · `none` · по письму; в MVP только интерфейс |
| RouteViews MRT | RIB и updates; BMP через Kafka `[V]`/`[S]` | Архив, REST API, stream `[S]` | RIB 2 ч; updates 15 мин (FRR) `[V]` | Бесплатно | CC BY 4.0 + Commercial Terms, отзывно `[V]`; `share_alike = false` (S5-23) | 1a · A · {`per_object`, `aggregate`, `bulk`} · используется: второй источник RIB-вида |
| Globalping | ping, traceroute, MTR, DNS, HTTP; метаданные и теги probes `[V]` | REST `/v1/measurements`, `/v1/probes` `[V]` | По запросу, секунды `[V]` | 250 / 500 тестов в час бесплатно; $1 = 4 000 кредитов `[V]` | ToS: §4 — reuse по письму, §3 — результаты публичны `[V]` | 1b (по инвайтам после G0-2, публично после G0-1b) · B · `internal` до письма, далее в объёме письма: 1b — {`per_object`}, Phase 1.5 — + `aggregate`, Phase 2 — + `bulk` · по письму (MTR, 3 probes) |
| bgp.tools | `table.jsonl`, `asns.csv`, whois; платный API `[V]` | HTTP с идентифицирующим User-Agent; whois `[V]` | Дампы ≥ 30 мин; `asns.csv` — сутки `[V]` | Free без SLA; Customer API — договор `[V]` | Атрибуция; лицензии на дампы нет `[V]` | — · не назначен · `none` · не используется; `asns.csv` — после SP-01; скрейпинг исключён |
| Hurricane Electric BGP Toolkit | Веб: AS, префиксы, IX, peers | Нет; коммерческий API по контакту `[S]` | — | По запросу `[S]` | Не опубликована `[U]` | — · Исключить (скрейпинг) · `none` · исключён |
| RPKI VRP (5 TAL) | ROA → VRP, ASPA `[S]` | Суточный архив RIPE NCC `ftp.ripe.net/rpki` (`roas.csv.xz` / `output.json.xz`, `.sha256`) `[V]`; свой RP (JSON, CSV, RTR) — только ветка №36 | Сутки `[V]`; RP — 10–60 мин `[E]` | Бесплатно | ARIN RPA `[V]`/`[U]`; условия архива RIPE NCC `[U]`; RP — BSD-3 / ISC `[S]` | 1a · A с оговоркой · {`per_object`} · используется (снимок VRP через `worker-ingest`, S5-31); выгрузка VRP — после юриста |
| BGPKIT Broker и parser | Индекс и разбор MRT RIS и RouteViews `[V]` | `api.bgpkit.com/v3/broker` или self-host `[V]` | Индекс < 2–5 мин `[V]` | Бесплатно | Код MIT `[V]`; условия публичного Broker `[U]` — SP-01 | 1a · инструмент · `none` (Broker: `license_profile` «метаданные», S5-16) · используется (D-12); запасной путь — self-host Broker или листинги архивов |
| CAIDA BGPStream | Доступ к RIS, RouteViews, RIS Live `[V]` | libBGPStream, PyBGPStream `[V]` | Исторические и live `[V]` | Бесплатно | Код BSD-2 `[V]` | — · инструмент · — · запасной путь D-12 |
| M-Lab | NDT, traceroute к клиентам `[V]` | BigQuery, GCS `[V]` | Continuous `[V]` | Оплата BigQuery пользователем | CC0 1.0 `[V]` | — · — · — · не используется (рассматривался) |
| Team Cymru IP-to-ASN | IP → origin AS, префикс, страна `[V]` | whois, DNS `[V]` | Каждые 4 ч `[V]` | Бесплатно | Коммерческие условия `[U]` | — · — · `none` · не используется |
| IODA | Сигналы отключений `[S]` | Dashboard, API `[S]` | Near-real-time `[U]` | Бесплатно | `[U]` | — · — · `none` · не используется (рассматривался) |
| IHR | AS hegemony, аномалии `[S]` | API, дампы `[S]` | Ежедневно `[S]` | Бесплатно | `[U]` | — · — · `none` · не используется |
| IRR (RADb, RIPE DB) | route, aut-num, as-set | whois, RDAP | Постоянно | RADb — $595 в год за регистрацию `[S]` | AUP `[S]`/`[V]` | — · — · `none` · не используется в MVP |
| PCH route collectors | MRT updates, `show ip bgp` на > 225 IXP `[S]` | HTTP `[S]` | 1 мин / сутки `[S]` | Бесплатно | `[U]` | — · Исключить (PCH) · `none` · исключён |
| NLNOG RING | Shell на узлах операторов `[V]` | ssh `[V]` | — | Свой узел `[V]` | Модель доверия `[V]` | — · — · `none` · не для продукта |
| Cloudflare Radar | Трафик, outages, BGP-аномалии `[S]` | REST, токен; 1 200 запросов / 5 мин `[V]` | Почти real-time `[S]` | Бесплатно | API — CC BY-NC 4.0 `[V]` | — · Исключить (NC) · `none` · исключён в любом режиме |
| PeeringDB | IX, LAN-префиксы, участники, facilities, `org` `[V]` | REST, `since`; 20 / 40 запросов в мин `[V]` | Непрерывно `[V]` | Бесплатно | All Rights Reserved + AUP `[V]` | после grant · B · до grant `none` (`qa_only` по R2-3), после — классы grant · по письму (C-07′, G0-9) |
| IX-F Member Export | LAN-префиксы, адреса → ASN, route server, площадки `[V]` | JSON у каждого IXP `[V]` | Почти real-time `[S]` | Бесплатно | По условиям IXP; в схеме полей лицензии нет `[V]` | 1a · B / allowlist · по профилю IXP · используется по allowlist (≤ 35% IXP `[E]`) |
| Euro-IX IXPDB | Каталог IXP из IX-F; `pdb_id` `[V]` | REST `api.ixpdb.net` `[V]` | Регулярно `[S]` | Бесплатно `[U]` | All Rights Reserved; T&C `[U]` | — · B · `none` · по письму (индекс IX-F) |
| CAIDA AS Relationships, AS2Org | p2c/p2p; AS → организация `[V]` | Файлы publicdata; API AS2Org `[V]` | Ежемесячно `[V]` | Бесплатно | Public AUA `[V]` | Phase 1.5 · B · `internal` (метрики согласия — `aggregate` с цитированием) · только QA |
| CAIDA AS Rank | Ранг, cone, связи `[V]` | GraphQL, REST `[V]` | Ежемесячно / ≈ квартал `[V]` | Бесплатно | Public AUA; лимиты `[U]` | — · B · `none` · не используется |
| CAIDA ITDK, Hoiho | Router-level топология; geohints rDNS `[V]`/`[S]` | Файлы; API Hoiho `[S]` | ITDK публично ≥ 1 года спустя `[V]` | Бесплатно / членство | Public AUA / restricted `[V]`; Hoiho `[U]` | Phase 1.5 · B · `none` · по письму (Hoiho) |
| CAIDA IXPs, архив PeeringDB | Слияние PeeringDB, PCH, HE; снимки PeeringDB `[V]` | publicdata, форма `[V]` | Регулярно / ежедневно `[V]`/`[U]` | Бесплатно | Public AUA + AUP PeeringDB + NC-SA PCH `[E]` | — · B · `none` · не используется |
| PCH IXP Directory | IXP, подсети, участники `[V]` | REST JSON/CSV `[V]` | `[U]` | Бесплатно | CC BY-NC-SA 3.0 / 4.0 `[V]` | — · Исключить · `none` · исключён |
| TeleGeography SCM (публичный сайт) | Кабели, landing points (город) `[V]` | Недокументированные JSON сайта `[E]` | «Often» `[V]` | Просмотр бесплатно | Карты — CC BY-SA 4.0; данные — только подписчикам `[V]` | — · Исключить (JSON, GitHub-копии) · `none` · исключён |
| TeleGeography Geocoded Data | Кабели, landing points; ЦОД и IX (здание); облака `[V]` | JSON/GeoJSON в S3 или SFTP `[V]` | При каждом обновлении карты `[V]` | Годовая лицензия, цена по запросу `[V]`/`[U]` | Проприетарная (договор) | 1a, если G0-6 пройден и лицензия подписана до заморозки 1a (контрольная точка «середина 1a»), иначе 1b · C · по лицензии (`cables-<src>-*`) · по лицензии, иначе C-04 = C |
| TeleGeography Transport Networks | Long-haul, ёмкость, цены `[V]` | Подписка | `[U]` | По запросу `[U]` | Проприетарная | — · C · `none` · не используется |
| OpenStreetMap (telecom) | ЦОД 4 926, landing stations 62, IXP 25, линии `[V]` | Planet, экстракты, Overpass `[V]`/`[S]` | Planet еженедельно; diff `[V]` | Бесплатно | ODbL 1.0 `[V]` | 1a · A · {`per_object`, `bulk`} · используется: класс `open-osm-*` — ЦОД и станции высадки, ODbL, отдельно, «OSM, неполно» (S6-02); линии кабелей — только проверка SP-06; не источник IXP |
| Wikidata | Атрибуты кабелей, IXP, ЦОД `[V]` | SPARQL, дампы | Непрерывно | Бесплатно | CC0 `[V]` | — · A · `internal` · справочно |
| Infrapedia | Subsea, ЦОД `[S]` | Нет `[S]` | `[U]` | `[U]` | «Not for resale» `[S]` | — · Исключить · `none` · исключён |
| ITU BBmaps | Национальные backbone `[S]` | Веб, WMS `[S]` | `[U]` | Бесплатно | Некоммерческое по умолчанию `[V]` | — · Исключить · `none` · исключён |
| AfTerFibre | Наземная оптика Африки `[S]` | Файлы `[S]` | Нерегулярно `[S]` | Бесплатно | CC BY 4.0 `[S]`; на сайте `[U]` | — · Отложить · `none` · отложен |
| Data Center Map, DC Hub, ATLAS | Каталоги ЦОД `[S]` | Экспорт; API «later» `[S]` | `[U]` | DC Hub $1 188–5 990 в год `[S]` | Проприетарные; ATLAS — провенанс `[U]` | — · — · `none` · не используется |
| OpenInfraMap | Визуализация OSM-инфраструктуры `[V]` | Тайлы без политики `[U]` | `[U]` | Бесплатно | ODbL, CC BY `[V]` | — · — · — · не используется |
| RIR delegated stats (extended) | ASN и IP → RIR, страна, opaque-id `[V]` | Файлы; сводный NRO `[V]` | Ежедневно, до 3 рабочих дней `[V]` | Бесплатно | Условия не указаны `[V]`; лицензия `[U]` | 1a · A после SP-01 · после SP-01 {`per_object`, `aggregate`} · используется после SP-01 |
| RDAP / WHOIS | Регистрационные данные | RDAP JSON, bootstrap IANA `[V]` | Real-time | Бесплатно | ToS RIR, RIPE DB AUP `[V]`; ARIN `[U]` | 1a · A после SP-01 · {`per_object`} · имена групп после SP-01, иначе iptoasn |
| iptoasn | IP → ASN, страна, имя AS `[V]` | Загрузка; self-host webservice `[V]` | Ежечасно `[V]` | Бесплатно | PDDL 1.0 `[V]` | 1a · A · {`per_object`, `aggregate`, `bulk`} · используется: имя AS, fallback IP→AS |
| ASdb, APNIC aspop | Классификация AS; пользователи на AS `[S]` | Загрузка, веб `[S]` | Год / ежедневно `[S]` | Бесплатно | `[U]` | — · — · `none` · не используется |
| DB-IP Lite | IP → страна, город, координаты; ASN `[V]` | CSV, MMDB `[V]` | Ежемесячно `[V]` | Бесплатно | CC BY 4.0; ссылка на страницах с результатами `[V]` | 1a · A · {`per_object`, `aggregate`, `bulk`} · используется: город конечных точек; страна hop'а текстом |
| MaxMind GeoLite2 | IP → город, страна, ASN `[V]` | `.mmdb`/CSV; web service 1 000 в сутки `[V]` | Дважды в неделю `[S]` | Бесплатно; Commercial $5–10 тыс. в год `[V]` | EULA: CC BY-SA 4.0 + internal use; §6.1 `[V]` | — · Отложить · `none` · не в публичном контуре |
| IPinfo Lite | IP → страна, ASN `[V]` | API без лимита; загрузки `[V]` | Ежедневно `[V]` | Бесплатно; платно $26–212/мес `[V]` | CC BY-SA 4.0 `[V]` | — · исключён из MVP · `none` · исключён; возврат по замеру |
| IP2Location LITE | Страна, город, proxy, ASN `[V]` | Загрузка `[V]` | Ежемесячно `[S]` | Бесплатно | CC-базы — CC BY-SA 4.0; прочие — v1.1 с §5(b), §5(c) `[V]` | — · вне CC — Исключить; CC BY-SA-базы — исключены из MVP (S5-22) · `none` · не используется; возврат — только через пересмотр |
| RIPE IPmap | Геолокация инфраструктурных IP `[V]` | REST; ежедневные дампы `[V]` | Дампы ежедневно `[V]` | Бесплатно | ToS ст. 3.5: явного права нет `[V]` | Phase 1.5 · B · `none` · по письму |
| Geofeeds (RFC 8805/9632) | Геолокация префиксов от операторов `[V]` | CSV по ссылке из `inetnum` `[V]` | Не чаще раза в неделю `[V]` | Бесплатно | Обычно не указана `[U]` | Phase 1.5 · кандидат E3 · `none` · после SP-01 |
| Списки IP-диапазонов облаков и хостеров | Диапазоны с регионом ДЦ | Файлы провайдеров | `[U]` | Бесплатно | `[U]` | Phase 1.5 · E3 · `none` · после SP-01 |
| Документация регионов облаков | Коды регионов, города; AWS AZ ≤ 100 км `[V]` | Веб-документация | По мере открытия регионов `[E]` | Бесплатно | Факты `[E]` | 1b · A `[E]` · {`per_object`} · таблица «регион → метро» и список AS каждого провайдера (ведётся вручную вместе с таблицей и сверяется с origin-AS префиксов провайдера в своей RIB — ADF §5.6 п. 1); U_anchor = 100 км `[E]` для всех провайдеров, основание для AWS — AZ региона в пределах 100 км друг от друга `[V]`, расстояние от метро-точки до AZ не опубликовано — проверка в SP-05 |
| GeoNames | Города, альтернативные имена `[V]` | Дампы; web services 10 000 кредитов в сутки `[V]` | Ежедневно `[V]` | Бесплатно; premium 40–500 € `[V]` | CC BY 4.0 `[V]` | 1a · A · {`per_object`, `aggregate`, `bulk`} · используется: города, поиск, `open-*` |
| Natural Earth | Страны, границы `[V]` | Файлы | Редко | Бесплатно | Public domain `[V]` | 1a · A · {`per_object`, `aggregate`, `bulk`} · используется: страны, `open-*` |
| Overture Maps | Divisions, Places, Buildings `[V]` | Файлы | `[U]` | Бесплатно | ODbL / CDLA / Apache / CC0 `[V]` | — · — · — · не используется |
| Nominatim (публичный) | Адресный геокодинг OSM `[V]` | REST; ≤ 1 запроса/с `[V]` | По запросу | Бесплатно | ODbL `[V]` | 1a · A · `internal` · только backend, разово, отдельная таблица |
| Protomaps basemaps | Векторная подложка OSM, z0–15 `[V]` | Загрузка PMTiles, копия в своём хранилище `[V]` | Ежедневные сборки `[V]` | Бесплатно; хранение в R2 `[E]` | ODbL Produced Work, атрибуция OSM `[V]` | 1a · A · {`bulk`} (`base-*`) · используется; ветка №37 — собственная квартальная сборка ≈ $5–20 `[E]` |
| Глифы и спрайты стиля basemap (свои, D-08) | Шрифты (глифы) и спрайты стиля | Файлы репозитория `protomaps/basemaps-assets` `[V]` | По релизам репозитория `[E]` | Бесплатно | При наборе `protomaps/basemaps-assets`: шрифты Noto Sans — SIL OFL, спрайты — производные MIT-лицензированных tangrams/icons `[V]` (2026-12-15); окончательный набор — SP-04 | 1a · A · {`bulk`} (вместе с `base-*`) · используется; тексты OFL и MIT — на странице «Источники» `[E]` |
| OpenFreeMap | Векторные тайлы OSM `[V]` | Публичные тайлы `[V]` | Еженедельно `[V]` | Бесплатно, без SLA `[V]` | ODbL, OpenMapTiles `[V]` | dev · A · — · только dev |
| Тайл-сервер OSMF | Растровые тайлы OSM `[V]` | `tile.openstreetmap.org` `[V]` | — | Бесплатно | Не для коммерческого и интенсивного использования `[V]` | — · — · — · не используется |
| MapTiler, Stadia, CARTO | Коммерческие подложки | API-ключ | — | MapTiler Flex $30/мес; CARTO $500/мес `[V]`/`[S]` | Free-тарифы MapTiler и Stadia — некоммерческие `[V]` | — · — · — · отклонены (D-08) |

## 11. Письма и проверки Phase 0 (SP-01; ADF §6.3, §7.1)

### 11.1. Адресаты, вопросы, gate'ы

Полный текст вопросов — ADF §6.3. Колонка «Готовит» — роли AI-команды, авторы содержания вопросов (уточнение Stage 5). Исполнитель SP-01 (отправка, учёт ответов и молчания) — техлид (архитектор, [12-mvp-roadmap.md](12-mvp-roadmap.md) §5.2, строка «техлид и письма»); подпись — оператор (юрлицо, G0-1a — предусловие T0, S6-08); юридическая часть — юрист. Распределение по людям — 12 §5.

**Письма — от оператора.** G0-1a (оператор и юрисдикция) выполнен до T0, поэтому письма дня 1 (PeeringDB, Globalping) и недели 1 уходят от имени подтверждённого оператора, без пометки «оператор будет подтверждён»: этот путь S5-14 отменён решением S6-08. Поле `operator` в `license_grant` — юрлицо оператора; grant публикационно действителен, только когда `operator` совпадает с подтверждённым оператором (S5-14).

| № | Адресат | Что спросить | Что блокирует | Gate, срок | «Да» | «Нет» или молчание | Готовит |
|---|---|---|---|---|---|---|---|
| 1 | **PeeringDB** | (1) QA- и dev-использование в изолированной схеме; (2) обработка в prod для этого оператора, **включая производные в публичных ответах**: метка IXP на hop'е, позиция hop'а по `ixpfx`/`ixfac`, коррекция IP→AS по `netixlan`, группы `org`, ASN route server'ов; (3) классы `per_object`, `aggregate`, `bulk` (PMTiles); (4) гипотезы точек стыка | Любое использование PeeringDB вне `qa_pdb`; слои IXP и facility; метки и гео hop'ов вне IX-F | **G0-9** — неделя 8 (контрольная точка №1). Письмо — в день 1. Без ответа — продуктовое решение о слое IXP на контрольной точке №1; M3 > 10% `[E]` → эскалация grant (S5-13) | `license_grant` → `pipeline` в объёме grant; `pdb-*` — при `bulk` ∈ `display_scope` | Слой IXP, метки и IP→AS IXP-hop'ов только из IX-F («неполно») или без слоя; PeeringDB — в `qa_pdb`, только если её наполнение разрешено (R2-3), иначе не хранится (S5-17). «Хранение не одобрено» → `qa_pdb` удаляется (ADF 11.1 №9). Слой A не пуст: `open-osm-*` (S6-02) | infra, юрист |
| 2 | **Globalping Limited** (legal@globalping.io; OAuth — d@globalping.io) | Показ результатов в продукте, в том числе будущем платном; раскрытие модели «пользователи запускают измерения через наш аккаунт»; custom limits и кредиты на юрлицо; реализация traceroute (Paris или flow-id); контакт для инцидентов и порядок блокировки; OAuth для Phase 2.<br>**R3:** (а) метаданные probes — основание позиции на публичной карте с 1b; (б) системные измерения с Phase 1.5 (ping и MTR к ориентирам, адресам hop'ов и интерфейсам участников IXP): объём — не больше **потолка ≤ 5% ёмкости ≈ 12,6 тыс. тестов в месяц**; ≈ 3–11 тыс. (ADF) и ≈ 4–13 тыс. (рецензент R3) — оценки `[E]`, а не обещание; превышение потолка — условие ADF 11.1 №28 (S5-39). Запрашиваемые классы вывода: `per_object` (1b); `aggregate` — Phase 1.5 (публичные `k_m` и отчёт калибровки); `bulk` — только если понадобятся агрегатные тайлы; (в) как назначается тег облачного региона и может ли владелец probe его менять.<br>**Ревизия 4 (S5-20, IR15-8):** (г) хранение результатов в NetScope: сырьё 90 дней, сводка без `user_id` — бессрочно; показ результатов другим пользователям NetScope; (д) форма атрибуции; (е) два серверных аккаунта — prod и staging (staging — только тесты и минимальный трафик), чтобы это не читалось как обход лимитов по ToS §5; (ж) допустимость R&D-измерений SP-05 (≈ 2–5 тыс. тестов) до разрешения; результаты внутренние и до G0-2 не публикуются.<br>**Уточнение Stage 6; основание — ToS §4 `[V]`:** (з) программный доступ третьих лиц к запуску измерений и к их результатам через публичный API NetScope, в том числе платный тариф с ценой за измерение сверх квоты ([13-business-model.md](13-business-model.md) §6.6, Phase 3), — допустим ли и на каких условиях.<br>Копия ToS с датой и хешем сохраняется в SP-01 | `measured`; (а) — диски профиля MVP; (б) — калиброванный профиль Phase 1.5; (ж) — SP-05 до G0-2; (з) — квоты измерений через API | **G0-2** — до старта 1b; письмо — день 1 | `measured` в 1b: по инвайтам после G0-2, публично — после G0-1b и юридических артефактов измерений (S6-37) | «BGP-атлас»: `measured` и геопроекция выключены флагом. Возражение против (ж) — тесты SP-05 останавливаются (IR15-8) | routing, infra, юрист |
| 3 | **TeleGeography** | Цена в год и пакет с Data Center и IX; публичная раздача геометрии векторными тайлами клиенту; карточки через API без bulk; режимы `community` и `commercial`; атрибуция; лимит MAU; срок; право строить граф кандидатов (сами кабельные кандидаты — только по условию ADF 11.1 №7, S5-04, раздел 6.5) | Кабели | **G0-6** — неделя 6, в лимите G0-7 (S6-11) | Кабели в 1a, если лицензия подписана до заморозки 1a (контрольная точка «середина 1a»), иначе в 1b (`cables-<src>-*`; ADF §7.2) | C-04 = C: MVP без кабелей, лендинг кабелей не обещает | infra, product |
| 4 | **IXP из allowlist** (IX-F) | Условия использования export: публичный показ, PMTiles (`bulk`), атрибуция | Слой `ixf-*`, метки, IP→AS IXP-hop'ов | До 1a | IXP входит в allowlist со своим `license_profile` | IXP не используется | infra |
| 5 | **Юрист** | Заключение: оператор, режим C-02, ToS NetScope, политика приватности, DPIA, 152-ФЗ и GDPR, ARIN RPA и архив VRP; смета. Договор и график — до T0 (чек-лист дня 0); очерёдность заключений: оператор (G0-1a) → Globalping, PeeringDB и допустимость R&D SP-05 → ToS, приватность, DPIA, сроки хранения → ARIN RPA и архив VRP → пожертвования; заключения для 1b — к середине 1a (IR15-7). Отдельно: QA-использование PeeringDB (R2-3); обязательства ODbL слоя `open-osm-*` (ADF 11.2 №41); граница ODbL и CC BY-SA для канонической модели; MaxMind EULA §6.1 ↔ CC BY-SA (не блокирует) | Публичный запуск; наполнение `qa_pdb` | **G0-1a** (предусловие T0), **G0-1b** (неделя 8), **G0-7** (неделя 2) | Лицензионные функции планируются; `qa_pdb` наполняется | Лицензионные функции не планируются; без утверждённой сметы любой публичный запуск (атлас и `measured`) заблокирован, закрытая бета продолжается (S6-11); `qa_pdb` пуст | product, юрист |
| 6 | **Euro-IX / IXPDB** (ixpdb-admin@euro-ix.net) | Условия API; происхождение данных и связь с PeeringDB | Запасной путь для IXP | G0-9 | IXPDB — индекс IX-F | Только прямые IX-F export | infra |
| 7 | **RIPE NCC** | Atlas: коммерческое использование (ст. 4.5) для этого оператора; IPmap (ст. 3.5); при необходимости RIPEstat в prod | Atlas (Phase 2), IPmap в каскаде | Не блокирует MVP | Atlas — Phase 2; IPmap — Phase 1.5 | Без Atlas и IPmap | routing, infra |
| 8 | **CAIDA** (data-info@caida.org) | AS-rel, AS2Org, Hoiho, ITDK: (а) показ по одной AS с цитированием; (б) bulk, API, тайлы; (в) путь в `commercial` (OIC) | Оверлей CAIDA, Hoiho | Не блокирует MVP | Оверлей в карточке AS | Только QA; юрист против QA → C (ADF 11.1 №10) | routing, infra |
| 9 | **ARIN** (routing.security@arin.net) | RPA: публичный показ ROV-статуса в продукте, в том числе платном; применимость RPA к VRP ARIN из архива RIPE NCC (ревизия 4) | ROV-статус в публичном продукте | До публичной беты | RPA принимает юрлицо до публичной беты; в ветке условия №36 (собственный RP с TAL ARIN, в том числе в dev и staging) — до первого запуска RP с TAL ARIN, потому что загрузка TAL означает согласие с RPA `[V]`; до принятия RPA TAL ARIN не загружается. Юрлицо оператора есть с T0 (S6-08) | ROV-статус в публичный продукт не выходит (ADF §6.3); вариант «без TAL ARIN» — на решение архитектора `[E]` | infra, юрист |
| 10 | **RouteViews** | Подтвердить BY (текст BY `[V]`, расходится одна ссылка) | Атрибуция | Не блокирует. Перепроверка Stage 5: текст обеих страниц — BY 4.0 | Профиль `share_alike = false` подтверждён (действует с ревизии 4, S5-23) | Профиль SA: ShareAlike-поля с указанием лицензии | infra |
| 11 | **Protomaps** | Условия получения сборки и fair use | Подложка | Проверка к G0-4; G0-4 письмом не блокируется (S5-18). Перепроверка Stage 5: страница загрузок требует атрибуции OSM и копии в своём хранилище, fair use не упоминает | Подтверждение | Собственная сборка basemap раз в квартал — z0–10 (+ z11–12 по регионам) из OSM (ODbL) открытым профилем Protomaps basemap на эфемерной почасовой VM, ≈ $5–20 за сборку `[E]` (ADF 11.1 №37); формат PMTiles и стиль не меняются; OpenFreeMap — только dev | geospatial, infra |
| 12 | **Публичные списки IP-диапазонов облаков и хостеров** | Допустимость использования как эталона E3 и ориентиров | Калиброванный профиль | G1.5-geo; MVP не блокирует | E3 в Phase 1.5 | Парк ориентиров по условию №29 или профиль только на облачных якорях | geospatial, infra |
| 13 | **RIR** (проверка условий, не письмо; FR-14; утверждено в ADF §6.3, S5-21) | Условия extended stats (opaque-id) и RDAP, rate limits | Группы организаций | SP-01, до 1a | Группы opaque-id + имена из RDAP | Имя AS из iptoasn, без группировки | infra |
| 14 | **bgp.tools** (проверка, D-28; утверждено в ADF §6.3, S5-21) | Условия `asns.csv`: допустимо ли использование в продукте с атрибуцией | Ничего (кандидат) | SP-01, не блокирует | Кандидат для имён AS | Не используется | infra |
| 15 | **RIPE NCC (архив RPKI)** (ревизия 4, S5-21, S5-31) | Условия использования суточного архива VRP `ftp.ripe.net/rpki` в публичном продукте | ROV-статус | До публичной беты (ADF 11.2 №33) | VRP из архива; ROV «по снимку VRP на дату D» | Собственный RP только по RRDP через egress-proxy (ADF 11.1 №36) | infra, юрист |
| 16 | **BGPKIT** (ревизия 4, S5-16, S5-21) | Условия публичного API Broker `api.bgpkit.com` | Индекс MRT | До 1a (ADF 11.2 №37) | Публичный Broker — индекс метаданных MRT | Self-host Broker (MIT) или листинги архивов RIS и RouteViews | infra |

**Не отправляются в Phase 0** (источники исключены или отложены, на MVP не влияют): MaxMind, NSRC (AfTerFibre), ITU BDT, APNIC Labs (aspop). Возврат — при пересмотре статуса источника.

### 11.2. Обязательно до публичной беты (ADF §6.3)

Без каждого пункта соответствующая функция не выходит:
- письмо Globalping (иначе нет `measured`);
- заключение юриста; опубликованы ToS, политика приватности, opt-out, `abuse@`, `security.txt`;
- ARIN RPA принят юрлицом; в ветке условия №36 (собственный RP с TAL ARIN, в том числе в dev и staging) — до первого запуска RP с TAL ARIN, потому что загрузка TAL означает согласие с RPA `[V]`; до принятия RPA TAL ARIN не загружается. Юрлицо оператора есть с T0 (S6-08);
- лицензия TeleGeography — если показываются кабели;
- `license_grant` PeeringDB — если показываются слои PeeringDB **или производные из него значения** (FR-1);
- условия каждого IXP — для IX-F-слоя.

С «атласом сначала» (S6-37) первый публичный релиз — атлас в конце 1a. По правилу ADF §6.3 («без этого соответствующая функция не выходит») пункты, которые относятся к функциям атласа (ARIN RPA и условия архива VRP — для ROV-статуса; условия IXP; лицензия TeleGeography — если кабели входят в 1a; атрибуция ODbL слоя OSM), по этому правилу нужны к публичному атласу, а письмо Globalping — к публичному `measured`. Это прочтение правила, а не новое решение: формулировка «до публичной беты» в ADF §6.3 эту привязку явно не называет, срок подтверждает архитектор — замечание З-11 (раздел 16).

### 11.3. Порядок и принципы писем (уточнение Stage 5)

**Порядок** (сроки ADF §7.1, ревизия 4, ч. 2; IR15-7, S5-71, S6-11):
- день 0 (T0) — G0-1a (оператор и юрисдикция) и договор с юристом (чек-лист дня 0, S6-08);
- день 1 — письма PeeringDB и Globalping (G0-2);
- неделя 1 — остальные письма и бриф юристу;
- неделя 2 — G0-7 (смета юриста и лимит на лицензии; вход G0-6);
- неделя 4 — напоминания тем, кто не ответил `[E]`;
- неделя 6 — G0-6 (в лимите G0-7);
- неделя 8 (контрольная точка №1) — итог SP-01, G0-9 (при молчании PeeringDB — продуктовое решение о слое IXP), G0-1b;
- G0-2 — до старта 1b, не до конца Phase 0.

**Содержание каждого письма:**
1. Реальный оператор (G0-1a, выполнен до T0) и **честно описанный будущий коммерческий путь**. Иначе разрешение можно оспорить, а для коммерческого оператора community-толкования недостаточны (DL §3).
2. Перечень классов вывода (`per_object`, `aggregate`, `bulk`), раздача тайлов клиенту, экспорт, API.
3. Что мы не делаем: не храним `poc` и персональные контакты, не перепродаём данные целиком, даём атрибуцию.
4. Просьба ответить письменно с областью разрешения и сроком.

Ответ хранится как `license_grant`: документ и хеш, область, оператор-получатель (`operator`), `review_at`. Частичный ответ («карточки — да, bulk — нет») записывается подмножеством классов, например {`per_object`} (S5-15).

```mermaid
flowchart TB
    day0["День 0: чек-лист T0<br/>оператор и юрисдикция (G0-1a), аккаунты<br/>на юрлицо, DPA, договор с юристом, команда"]
    sp01["SP-01, неделя 1 Phase 0<br/>письма от оператора в день 1"]
    customer["Заказчик: рынок РФ<br/>и горизонт монетизации"]
    day0 --> g01a{"G0-1a<br/>предусловие T0"}
    day0 --> sp01
    g01a -->|"нет"| g01ano["T0 сдвигается,<br/>Phase 0 не стартует"]
    sp01 --> pdbLetter["PeeringDB<br/>письмо в день 1"]
    sp01 --> gpLetter["Globalping Limited<br/>пункты (а)–(ж)"]
    sp01 --> tgLetter["TeleGeography"]
    sp01 --> ixfCheck["IXP из allowlist<br/>условия IX-F export"]
    sp01 --> lawyer["Юрист: заключения и смета"]
    sp01 --> tmCheck["Юрист: поиск по товарным<br/>знакам до лендинга"]
    sp01 --> otherLetters["RIPE NCC (Atlas, IPmap, архив RPKI),<br/>CAIDA, ARIN, Euro-IX, RouteViews,<br/>Protomaps, RIR, bgp.tools, BGPKIT"]
    customer --> g01b{"G0-1b<br/>неделя 8"}
    lawyer --> g07{"G0-7<br/>неделя 2"}
    pdbLetter --> g09{"G0-9<br/>неделя 8"}
    gpLetter --> g02{"G0-2<br/>до старта 1b"}
    tgLetter --> g06{"G0-6<br/>неделя 6"}
    g07 -->|"лимит на лицензии"| g06
    g01b -->|"не принят к старту 1b"| g01bno["BGP-атлас публично, measured по инвайтам;<br/>регистрация закрыта, RU не включается"]
    g07 -->|"не утверждено"| g07no["Публичный запуск заблокирован,<br/>лицензионные функции не планируются"]
    g09 -->|"license_grant"| g09yes["PeeringDB: pipeline в объёме grant"]
    g09 -->|"нет grant"| g09no["IXP только из IX-F, неполно,<br/>или без слоя; слой OSM остаётся"]
    ixfCheck -->|"источник слоя до grant"| g09no
    g02 -->|"разрешение есть"| g02yes["measured по инвайтам,<br/>публично после G0-1b"]
    g02 -->|"нет"| g02no["BGP-атлас: measured выключен"]
    g06 -->|"котировка и права в лимите"| g06yes["Кабели в 1a, если лицензия подписана<br/>до заморозки 1a, иначе в 1b"]
    g06 -->|"нет, молчание или только внутреннее"| g06no["C-04 = C: без кабелей"]
```

Исходник: `diagrams/phase0-letters-gates.mmd`.

## 12. Требования атрибуции

**Правила показа (D-29, ADF §3.5; INFRA-8):**
- атрибуция генерируется по **видимым** слоям из манифеста (канонический — `current.json` в R2; `/v1/map/layers` — та же запись, S5-32) — в углу карты;
- каждый ответ API несёт `meta.sources[]`, `data_as_of` по источнику, `dataset_version` (= `release_id` выпуска `data_release`, S5-33), `meta.attribution`;
- страница «Источники и атрибуция» и `GET /v1/sources` (1a) перечисляют все источники, включая непубличные со статусом «не показывается» (правило R2-6);
- в PNG-экспорте (Phase 1.5) атрибуция впечатывается в изображение;
- OG-миниатюры (Phase 1.5), PNG-экспорт, любые растровые рендеры карты, embed и брендированная рамка (13, Phase 3) несут ту же атрибуцию, что экран: набор — по видимым слоям и `source_set` показанных значений, включая DB-IP, если на изображении есть позиции или страны по geo-IP; рамка и брендинг атрибуцию не скрывают и не отключают. Основание — условия ODbL, CC BY, RIS и DB-IP из таблицы ниже;
- snapshot хранит `license_profile` на момент создания.

**Уточнение Stage 5.** Атрибуция DB-IP выводится в панели маршрута и в списке hop'ов, если там видны значения с DB-IP в `source_set`: условие DB-IP — ссылка на страницах, где используются результаты. На странице атрибуции — ответ на право ODbL запросить данные: для подложки — «данные OSM не изменялись, см. openstreetmap.org»; для слоя `open-osm-*` — выборка OSM или способ её получения (ODbL п. 4.6, ADF 11.2 №41, S6-02) `[S]`.

| Источник | Требование | Где показывать | Метка |
|---|---|---|---|
| RIPE RIS | Принять ToS RIPE NCC; логотип RIPE NCC, ссылка на https://www.ripe.net/ris, boilerplate «The RIPE Routing Information Service (RIS) is a RIPE NCC service…» | Маршруты, карточки AS и prefix, страница источников, отчёты, экспорт | `[V]` |
| RouteViews | «This [Product/Report] utilizes data provided by RouteViews» со ссылкой на www.routeviews.org и «Use of this data is subject to the CC BY 4.0 license»; логотип RouteViews; boilerplate о сборе данных с упоминанием archive, lg и api.routeviews.org | То же | `[V]`, перепроверено 2026-12-15 |
| OpenStreetMap (Protomaps, `open-osm-*`, Nominatim) | «© OpenStreetMap contributors» со ссылкой на openstreetmap.org/copyright; указать ODbL. Для `open-osm-*` — подпись «OSM, неполно» и выборка (или способ её получения) на странице «Источники» `[S]` | Угол карты при видимом `base-*` или `open-osm-*`; PNG и другие растровые рендеры; страница источников | `[V]` |
| Глифы и спрайты стиля basemap (свои, D-08) | При наборе `protomaps/basemaps-assets`: шрифты Noto Sans — SIL OFL, спрайты — производные MIT-лицензированных tangrams/icons `[V]` (2026-12-15); окончательный набор — SP-04 | Тексты OFL и MIT — на странице «Источники» `[E]` | `[V]`/`[E]` |
| GeoNames | Ссылка или упоминание GeoNames, CC BY 4.0 | Страница источников; поиск городов; слой IXP (позиции площадок) | `[V]` |
| Natural Earth | Не требуется; «Made with Natural Earth» — по желанию | Страница источников | `[V]` |
| DB-IP Lite | «IP Geolocation by DB-IP» со ссылкой на DB-IP.com на страницах с результатами | Панель маршрута, список hop'ов, карточка IP | `[V]` |
| iptoasn | PDDL — не требуется `[E]`; указывается в реестре источников как практика | Страница источников | `[V]`/`[E]` |
| RIR stats, RDAP | По условиям RIR | По итогам SP-01 | `[U]` |
| RPKI (ARIN TAL; архив VRP RIPE NCC) | По ARIN RPA; условия архива RIPE NCC — SP-01 (ADF 11.2 №33) | По итогам заключения юриста | `[U]` |
| IX-F (каждый IXP) | По условиям IXP; пометка «неполно» | Слой IXP, подпись hop'а | `[U]` |
| Globalping | В ToS требования атрибуции не найдено | Вопрос (д) письма G0-2 | `[U]` |
| BGPKIT Broker | Значения не показываются (`display_scope = none`); требования публичного API — SP-01 | Страница источников (статус «не показывается») | `[U]` |
| TeleGeography | Данные — по договору; карты и скриншоты — «TeleGeography must be properly credited», CC BY-SA 4.0 | Слой кабелей, карточка кабеля | `[V]` |
| CAIDA | Цитирование «The CAIDA UCSD [Dataset] – [dates]» + URL; сообщать CAIDA о публикациях | Метрики QA, оверлей по письму | `[V]` |
| PeeringDB | В AUP требования нет; указывать источник — рекомендация | После grant | `[V]`/`[E]` |
| bgp.tools | «Credit bgp.tools on the page where the data is used» | Только если `asns.csv` будет допущен | `[V]` |
| Wikidata | Не требуется (CC0) | — | `[V]` |
| Не используются (справочно) | MaxMind — «This product includes GeoLite Data created by MaxMind, available from maxmind.com»; IPinfo — «IP address data is powered by IPinfo»; IP2Location — по CC BY-SA 4.0; Overture — «Overture Maps Foundation» + OSM | — | `[V]` |

*Реализация (2026-12-17):* у источника в реестре — обязательное описание дословно (`notice`) и путь логотипа (`logo_path`); `/v1/sources` отдаёт их в `attribution.notice` и `attribution.logo_url`, страница «Источники» показывает логотип и описание. RouteViews: фраза атрибуции целиком (со ссылкой и «Use of this data is subject to the CC BY 4.0 license.»), описание, логотип `web/public/logos/routeviews.svg` со страницы логотипов RouteViews. RIS: ссылка https://www.ripe.net/ris и описание дословно; логотипа RIPE NCC нет — страница логотипов RIPE NCC просит согласовать главный логотип на сайте с comms@ripe.net (`docs/letters/ripe-ncc.md`), до публичного адреса нужен ответ.

## 13. License watch, хранение и отзыв источника

### 13.1. License watch (уточнение Stage 5)

- **Что отслеживается:** у каждого `license_profile` — URL условий, редакция или дата, checksum нормализованного текста (ADF §3.5). Для IX-F — страница условий каждого IXP из allowlist; для RPKI — RPA и условия каждого TAL.
- **Как часто:** раз в неделю `[E]`. Основание: IP2Location объявляет, что изменения условий вступают через 30 дней после публикации `[V]`. Недельный цикл оставляет ≥ 3 недели на реакцию. Для источников с `terminable = true` и отзывным разрешением (RIS, RouteViews, Globalping) неделя — верхняя граница обнаружения смены политики `[E]`.
- **Что происходит при изменении:** алерт → техлид (исполнитель, [12-mvp-roadmap.md](12-mvp-roadmap.md) §5) сравнивает тексты; оценку существенности готовит роль infra AI-команды, юридическую — юрист → если изменение существенно, обновляется `license_profile` → эффективная политика пересчитывается автоматически, растёт `policy_epoch` → при сужении прав запускается отзыв (13.3).
- **`review_at` grant'ов** — те же еженедельные проверки плюс напоминание за 30 дней до `valid_until` `[E]`.

### 13.2. Хранение по источникам

| Источник | Что хранится | Срок | Основание |
|---|---|---|---|
| RIS, RouteViews MRT | Последние 1–2 цикла набора путей + последний топологический набор | ≤ 72 ч; архивы остаются у источников | ADF §3.1, D-12 |
| RIB-вид | UNLOGGED-таблицы на версию | Предыдущая версия ≥ 10 мин, затем `DROP` | D-26 |
| Globalping | Сырой `jsonb` / сводка измерений без `user_id`; связь «пользователь — измерение» | 90 дней / бессрочно / ≤ 12 мес. `[E]`, при удалении аккаунта — сразу | ADF §3.1, §3.4, S5-74; вопрос (г) письма G0-2 |
| RPKI VRP | Суточные снимки архива RIPE NCC в `routing.rpki_vrp` | Политику версий задаёт 06 | S5-31; условия архива — SP-01 |
| PeeringDB | До grant — только снимки в `qa_pdb` (если наполнение разрешено), без `poc` | `retention_max_days` = 30 `[E]`, уточнение Stage 5: QA-циклы и отчёт SP-05 ежемесячные; снимок перезагружаем, а меньший срок — меньшая экспозиция по AUP. Подтверждает юрист | ADF §3.1, R2-3, INFRA-7 |
| TeleGeography | Поставки S3 | `valid_until` лицензии; `purge_on_termination` | D-29 |
| DB-IP, iptoasn, GeoNames, RIR stats | Текущая версия + версии для `dataset_version` | Политику версий задаёт 06 | — |
| Манифест PMTiles | Старые версии | ≥ 7 суток, кроме снятых | D-08 |
| Бэкапы | Данные отозванного источника | ≤ 14 дней `[E]`; после любого restore удаление повторяется до открытия трафика | ADF §3.5, S5-65 |
| MaxMind (если вернётся) | Базы | Старые версии удаляются ≤ 30 дней после релиза | EULA §6.3 `[V]` |

### 13.3. Отзыв источника (ADF §2.4 п. 5, §3.5, D-29)

**Триггеры:** истёк или отозван `license_grant`; license watch обнаружил сужение условий; отзыв default permission RIS или лицензии RouteViews (например, за отсутствие атрибуции); IXP вышел из allowlist.

**Runbook:**
1. Пересчёт эффективной политики, рост `policy_epoch` (ETag, `meta.policy_epoch`, ключ слоя L1 — S5-50) → по `artifact_lineage` и lineage значений находятся затронутые PMTiles, MV, snapshot'ы и измерения.
2. Тайлы — ≤ 4 ч: исключение файла из манифеста → удаление из R2 → purge по URL → проверка.
3. Сериализаторы API скрывают поля: значение → `null` + `SOURCE_NOT_DISPLAYABLE`. Snapshot'ы помечаются. Запись в audit.
4. Полное отключение источника — ≤ 1 рабочий день; ETL блокирует загрузку.
5. Бэкапы — ≤ 14 дней `[E]`; после restore удаление повторяется по реестру отозванных источников (ADF §3.5, S5-65).

Тест отзыва в CI имитирует отзыв: артефакты пересобираются без источника, манифест обновляется. Тест проходит и путь доставки: CI (`policy_epoch`, ETag, `If-None-Match`, ключ L1) + учения через edge перед выходом 1a и раз в квартал (IR15-3).

**Запасные пути при отзыве:** RIS ↔ RouteViews (каждый — запасной для другого); Globalping → «BGP-атлас»; IXP из allowlist → его слой и метки снимаются; TeleGeography → C-04 = C; архив VRP RIPE NCC → собственный RP (условие №36); слой OSM → снимается по условию №43.

## 14. Open item R2-5: позиция infra по C-07′

**Решение C-07′** (ADF §6.1, D-13, R2-3). До `license_grant` PeeringDB (или заключения юриста по G0-1 для оператора-НКО или исследовательского проекта):
- `internal_use_allowed = qa_only` — dev, закрытый staging и QA в изолированной `qa_pdb`;
- наполнение `qa_pdb` — только при положительном заключении юриста о QA-использовании или после письма PeeringDB;
- производные PeeringDB в публичных ответах не участвуют, QA-агрегаты не публикуются, фикстуры синтетические;
- публичная разметка IXP-hop'ов, коррекция IP→AS и ASN route server'ов — только из IX-F allowlist.

**Позиция infra: согласие с C-07′.** Особого мнения нет.

Обоснование:
1. C-07′ следует из фактов, которые infra сама установила в дебатах C-02: AUP PeeringDB оценивает **цель** использования, а не наличие тарифов, и вне одобренных целей запрещает воспроизведение, хранение в retrieval system и передачу `[V]` (перепроверено 2026-12-15). Для коммерческого оператора «Internet research and analysis» — толкование, а не разрешение. Синтез C-02 такие толкования отверг.
2. Исходная позиция infra в C-07 (Stage 3) уже требовала того же для публичного показа: `per_object` до ответа — только если оператор и юрист это допускают. C-07′ лишь распространяет правило на производные значения (FR-1). Это корректно: метка IXP на hop'е или ASN hop'а из `netixlan` — публичное использование данных PeeringDB, даже если поле PeeringDB не показывается.
3. Цена принимается осознанно. Метки, гео и IP→AS IXP-hop'ов есть только для IX-F allowlist (≤ 35% IXP `[E]`). Для ≈ 65%+ IXP `[E]` hop получает ASN IXP-префикса или iptoasn и, если его AS не подтверждена смежностью, флаг `UNCONFIRMED_HOP_AS` с пониженным M (R2-2, R3-6). Это честная потеря покрытия, а не ложная разметка.

**Оговорки infra:**
1. **Хранение до письма.** Пока нет положительного заключения юриста, прямо покрывающего хранение («stored in a retrieval system») для QA, или письма PeeringDB, `qa_pdb` **пуста**. В том числе:
   - в окружениях разработчиков нет реальных записей PeeringDB — ни через API, ни из `public.peeringdb.com`;
   - CAIDA-архив снимков PeeringDB и набор CAIDA IXPs не служат обходом: к ним применяется AUP PeeringDB `[E]`;
   - IXPDB не используется как замена до выяснения связи с PeeringDB (11.2 №6).
2. **Последствие для SP-05.** Если `qa_pdb` пуста, внутренний агрегат «доля IXP-hop'ов вне allowlist» (11.2 №24) посчитать нельзя. Цена C-07′ тогда отчитывается только публичной метрикой — долей hop'ов с `UNCONFIRMED_HOP_AS`. Это допустимо по R2-5, но в отчёте SP-05 должно быть явно сказано, какая из двух метрик доступна.
3. **Заключение юриста** должно отдельно назвать: хранение, срок (`retention_max_days`), круг лиц с доступом к `qa_pdb`, запрет `poc`. Общей формулировки «QA допустимо» недостаточно `[E]`.
4. **Ответ «хранение для этой цели не одобрено»** → `qa_pdb` удаляется вместе с бэкапами по их сроку ротации (≤ 14 дней `[E]`, S5-65); остаётся только IX-F (ADF 11.1 №9).

Согласие или особое мнение routing записывается в [08-network-routing-engine.md](08-network-routing-engine.md).

## 15. Риски источников данных

Полный реестр — [15-risks-and-limitations.md](15-risks-and-limitations.md) (ADF 11.3 №1, №2, №7; infra §5).

| Риск | Вероятность / влияние | Митигация |
|---|---|---|
| Отзыв разрешения RIS или лицензии RouteViews | Низкая / высокое | Два независимых BGP-источника; атрибуция по шаблону; MRT-кеш ≤ 72 ч; license watch |
| Отказ или молчание PeeringDB | Средняя / высокое для слоя IXP | Письмо в день 1; IX-F allowlist; IXPDB; G0-9; пометка «неполно» |
| Цена или права TeleGeography вне лимита | Средняя / высокое для кабелей | G0-6 на неделе 6 в лимите G0-7; C-04 = C без переделки архитектуры; станции высадки — в слое OSM |
| Отказ Globalping | Низкая–средняя / высокое | G0-2; «BGP-атлас»; интерфейс Atlas на Phase 2 |
| Изменение условий (MaxMind §9, политики IXP, RIPE, PeeringDB) | Средняя / среднее | License watch; `license_grant` с `review_at`; отзыв ≤ 1 рабочий день |
| Неверное прочтение share-alike (ODbL, CC BY-SA) | Средняя / высокое к Phase 3 | Раздельные слои и таблицы; IPinfo Lite исключён; юрист до публичного API |
| Персональные данные (`poc`, RDAP, WHOIS) | Средняя / среднее | `poc` не синхронизируется; кеш только не-персональных полей |
| Законы о картах критической инфраструктуры (11.2 №13) | Низкая–средняя / высокое | Только опубликованные данные; оценка юриста |
| Устаревание (ITDK ≥ 1 года, схематичная геометрия кабелей) | Высокая / низкое–среднее | `data_as_of` у каждого слоя и в каждом ответе |
| Качество самодекларации (PeeringDB, IX-F, OSM) | Высокая / среднее | Confidence, provenance, пометки «неполно» |
| Неполнота OSM и обязательства ODbL для слоя `open-osm-*` (ADF 11.2 №41) | Средняя / среднее | Подпись «OSM, неполно»; collective database без слияния; выборка на странице «Источники»; юрист в SP-01; условие №43 — слой снимается при < 50% `[E]` покрытия площадок топ-50 метро или при отрицательном заключении |
| Условия архива VRP RIPE NCC и ARIN RPA не допускают использование (ADF 11.2 №33) | Низкая–средняя / среднее | Проверка в SP-01; ветка №36 — собственный RP только по RRDP через egress-proxy; до принятия RPA TAL ARIN не загружается |
| Protomaps не подтверждает условия получения сборки (ADF 11.2 №8) | Низкая / низкое | Ветка №37: собственная квартальная сборка ≈ $5–20 `[E]` |

## 16. Замечания к утверждённым решениям

Решения ADF не меняются. Ниже — расхождения и пробелы, найденные при написании документа; адресаты указаны. Пункты не удаляются; столбец «Итог (Stage 6)» фиксирует, чем закрыт каждый: решением ревизии 4 (реестры ADF 10.15 и 10.16; в 15 §7 замечания З-1…З-10 сведены под номерами S5-14…S5-23, там ошибочно названными D-xx), правкой документа или переносом в [15-risks-and-limitations.md](15-risks-and-limitations.md).

| № | Severity | Замечание | Предложение | Кому | Итог (Stage 6) |
|---|---|---|---|---|---|
| З-1 | minor | **Письма SP-01 зависят от G0-1, а у G0-1 нет срока внутри Phase 0.** Письмо PeeringDB уходит в день 1, TeleGeography — до недели 6. Grant должен описывать реального оператора и его коммерческий путь (ADF §6.2 п. 2; DL §12 прямо указывает, что вопрос об операторе блокирует письма SP-01). Неизвестно, кто подписывает письмо в день 1 | Зафиксировать оператора до старта Phase 0 или в неделю 1. Иначе письма описывают проект и честный коммерческий путь с пометкой «оператор будет подтверждён», а grant подтверждается для оператора после G0-1 (поле `operator` в `license_grant`) | 12, 14, 15 | **Решено в ревизии 4: S5-14 / S6-08** — G0-1a (оператор и юрисдикция) стал предусловием T0 (чек-лист дня 0), G0-1b (рынок РФ, монетизация) — неделя 8; путь «оператор будет подтверждён» из S5-14 отменён S6-08: письма дня 1 уходят от подтверждённого оператора без пометки; grant действителен, только когда `operator` совпадает с подтверждённым оператором. Исправлено в документе: §11.1 (абзац перед таблицей), §11.3, §1 п. 8 |
| З-2 | nit | ADF §7.1, G0-9, «при невыполнении»: «PeeringDB остаётся в `qa_pdb`». По R2-3 `qa_pdb` наполняется только при положительном заключении юриста или после письма, то есть без grant она может быть пустой | Формулировка: «PeeringDB — в `qa_pdb`, только если наполнение разрешено (R2-3); иначе не хранится» | 12, 14 | **Решено в ревизии 4: S5-17** — ADF §7.1, G0-9 исправлен: «PeeringDB — в `qa_pdb`, только если её наполнение разрешено (R2-3), иначе не хранится». Исправлено в документе: §11.1, строка 1 |
| З-3 | minor | **Тип `display_scope` не определён.** ADF §3.5 задаёт одно значение ∈ {`none`, `internal`, `per_object`, `aggregate`, `bulk`}, D-08 пишет «`display_scope = bulk`». Но правило lineage (§2.6) и `license_grant` оперируют **множеством** разрешённых классов. Ответ вида «карточки — да, агрегаты — нет» одним значением не выражается, а иерархии `per_object` ⊂ `aggregate` ⊂ `bulk` нет | Хранить `display_scope` как множество классов по режиму; `none` и `internal` — исключающие значения. В этом документе — нотация множества (раздел 3.4) | 06, 07 | **Решено в ревизии 4: S5-15** — `display_scope` по режиму — множество ⊆ {`per_object`, `aggregate`, `bulk`} (jsonb-массив) либо исключающее `none` / `internal`; классы не вложены; правило lineage — пересечение множеств всех предков; `pdb-*` — при `bulk` ∈ `display_scope`. Исправлено в документе: §3.3, §3.4, §3.5, §11.3 |
| З-4 | minor | **BGPKIT Broker** — индекс MRT в D-12, но его нет в реестре ADF §6.1 и в SP-01. Условия публичного API `api.bgpkit.com` не проверены `[U]`. Данные Broker — только метаданные о файлах RIS и RouteViews, лицензионный риск низкий `[E]`, но внешняя зависимость без профиля | Завести `license_profile` для Broker (метаданные); проверить условия в SP-01 или SP-03; запасной путь — self-host Broker или BGPStream (уже запасной по D-12) | 05, 08, 10 | **Решено в ревизии 4: S5-16** — BGPKIT Broker внесён в реестр ADF §6.1 как инструмент: `license_profile` «метаданные», `display_scope = none`; условия `api.bgpkit.com` — SP-01 (ADF 11.2 №37); запасной путь — self-host Broker (MIT) или листинги архивов RIS и RouteViews. Исправлено в документе: §3.1, §3.4, §5.11, §10, §11.1 (строка 16) |
| З-5 | nit | Статус **CC-баз IP2Location LITE** (DB1, DB11, ASN LITE) в ADF §6.1 не назван явно: исключены только базы «вне CC». Stage 2 infra предлагал DB11 как резерв городского уровня | В этом документе: в MVP не используются (их нет в реестре §6.1). Возврат — только через пересмотр, как для IPinfo Lite: тот же риск производной базы CC BY-SA `[E]` | 14 | **Решено в ревизии 4: S5-22** — CC BY-SA-базы IP2Location LITE (DB1, DB11, ASN) в MVP не используются по тому же основанию, что IPinfo Lite; возврат — только через пересмотр. Исправлено в документе: §1, §3.1, §3.4, §8.1, §10 |
| З-6 | nit | **RouteViews BY или BY-SA** (ADF §6.1, 11.2 №4). Перепроверка 2026-12-15: текст страницы лицензий и главной — CC BY 4.0, футер — by/4.0; только одна гиперссылка в абзаце главной ведёт на by-sa/4.0 `[V]` | Риск снижен; статус 11.2 №4 — «`[V]` текст BY, расхождение ссылки — подтвердить в SP-01». Профиль стартует с `share_alike = false` | 15 | **Решено в ревизии 4: S5-23** — профиль RouteViews `share_alike = false`; ADF 11.2 №4: текст BY `[V]`, расхождение ссылки — SP-01. Исправлено в документе: §3.4, §5.6, §10, §11.1 (строка 10) |
| З-7 | nit | **Protomaps** (11.2 №8). Страница загрузок: ODbL Produced Work, атрибуция OSM обязательна, хотлинк не рекомендован, копировать в своё хранилище `[V]`; условий fair use нет. D-08 и так копирует выборку в R2 | Письмо Protomaps остаётся подтверждающим и G0-4 не блокирует. Исход «Protomaps не подтверждает» в ADF не определён: OpenFreeMap разрешён только в dev (D-08), другой коммерчески пригодной OSM-подложки в реестре нет. Нужна ветка на решение архитектора, например собственная сборка OSM → PMTiles `[E]` | 10, 14, 15 | **Решено в ревизии 4: S5-18** — ветка «Protomaps не подтверждает условия»: собственная квартальная сборка basemap из OSM на эфемерной почасовой VM, ≈ $5–20 за сборку `[E]` (ADF 11.1 №37); письмо G0-4 не блокирует; OpenFreeMap — только dev. Исправлено в документе: §4, §8.3, §10, §11.1 (строка 11) |
| З-8 | nit | **Источник сырого PTR в профиле MVP не назван** (ADF §5.6 п. 4). Globalping возвращает `hops[].resolvedHostname` в результате MTR `[V]`; разрешает ли его резолвер probe — `[U]` | Брать PTR из результата Globalping, без собственных DNS-запросов из `worker-measure`; в `basis[]` — источник `globalping`. Уточнение Stage 5 | 08, 07, 11 | **Решено в ревизии 4: S5-19** — сырой PTR — `hops[].resolvedHostname` Globalping `[V]`; собственных DNS-запросов `worker-measure` не делает; источник — в `source_set` и `basis[]`. Исправлено в документе: §4, §5.7 |
| З-9 | nit | В пункты письма Globalping (ADF §6.3) не входят **срок хранения результатов в NetScope** и **форма атрибуции**. Хранение (сырьё 90 дней, сводка бессрочно) и показ другим пользователям (FR-12) — тоже reuse по ToS §4 | Добавить оба вопроса в письмо G0-2 (раздел 11, строка 2) | 11, 12 | **Решено в ревизии 4: S5-20** (и S5-39, IR15-8) — в письмо G0-2 добавлены пункты (г)–(ж), копия ToS с датой и хешем — в SP-01; потолок системных тестов ≈ 12,6 тыс./мес. Исправлено в документе: §11.1, строка 2 (там же уточнение Stage 6 — вопрос (з)) |
| З-10 | nit | В таблице писем ADF §6.3 нет строк для **проверки условий RIR (FR-14)** и **`asns.csv` bgp.tools (D-28)**, хотя оба закрываются в SP-01 | Добавлены в раздел 11 строками 13 и 14; внести в чек-лист SP-01 | 12 | **Решено в ревизии 4: S5-21** — строки RIR и bgp.tools утверждены в ADF §6.3; добавлены RIPE NCC (архив RPKI) и BGPKIT. Исправлено в документе: §11.1, строки 13–16 |
| З-11 | minor | **«До публичной беты» после «атласа сначала».** ADF §6.3 и строки 9 и 15 раздела 11.1 называют срок «до публичной беты», а первый публичный релиз теперь — атлас в конце 1a (S6-37), и ROV-статус входит в атлас. Правило ADF §6.3 «без этого соответствующая функция не выходит» требует ARIN RPA и условий архива VRP к публичному атласу, но срок словами не назван (Stage 6) | Записать в ADF §6.3 и 12: пункты для функций атласа (ARIN RPA и архив VRP, условия IXP, лицензия TeleGeography при кабелях в 1a, ODbL слоя OSM) — до публичного атласа; письмо Globalping — до публичного `measured` | Архитектор (ADF), 12 | **Остаётся открытым → [15-risks-and-limitations.md](15-risks-and-limitations.md).** В документе — прочтение правила ADF §6.3 в разделе 11.2 |
| З-12 | nit | **Нужно ли заключение юриста для наполнения `qa_caida`** (остаток LIC-07 аудита Stage 6). Public AUA CAIDA о коммерции молчит `[V]`; для `qa_pdb` правило R2-3 требует положительного заключения, для `qa_caida` такого правила нет. Ветка «юрист против QA → C» (ADF 11.1 №10) есть, а предусловия нет | Решить, наполняется ли `qa_caida` до заключения юриста или по аналогии с R2-3 | Архитектор (ADF), 06, 14 | **Остаётся открытым → [15-risks-and-limitations.md](15-risks-and-limitations.md).** Требует решения, в триаж Stage 6 не входит |

## 17. Открытые вопросы

| # | Вопрос | Статус | Где закрывается | Ссылка |
|---|---|---|---|---|
| 1 | Допускает ли PeeringDB QA-, dev-использование и производные в публичных ответах для этого оператора | `[U]` | Письмо PeeringDB, юрист (SP-01, G0-9) | ADF 11.2 №21; раздел 14 |
| 2 | Цена и права лицензии TeleGeography, включая публичные векторные тайлы | `[U]` | SP-01, G0-6 | 11.2 №7; 15 |
| 3 | Разрешение Globalping: показ, хранение (г), атрибуция (д), аккаунты prod и staging (е), R&D SP-05 до разрешения (ж), программный доступ третьих лиц через API NetScope (з), системные измерения, теги облачных регионов (Local Zones) | `[U]` | G0-2 (письмо — день 1) | ADF 11.2 №1, №31; S5-20; З-9 |
| 4 | Текст действующей ARIN RPA | `[U]` | SP-01, юрист | 11.2 №5 |
| 5 | Условия IXPDB и связь её данных с PeeringDB | `[U]` | SP-01 | 11.2 №6 |
| 6 | Покрытие IX-F allowlist после проверки условий каждого IXP (ожидание ≤ 35%) | `[E]` | SP-01, G0-9 | 11.2 №16 |
| 7 | Условия RIR для opaque-id и RDAP; стабильность opaque-id между версиями | `[U]` / `[S]` | SP-01; SP-03 | FR-14; 11.2 №18 |
| 8 | Условия `asns.csv` bgp.tools | `[U]`; лицензии нет, только просьба об атрибуции `[V]` | SP-01 | 11.2 №19 |
| 9 | RouteViews: BY или BY-SA | Текст — BY `[V]`; профиль `share_alike = false` (S5-23); ссылка расходится — подтвердить | SP-01 | ADF 11.2 №4; З-6 |
| 10 | Условия Protomaps (fair use) | Частично `[V]`; ветка — собственная сборка (условие №37, S5-18) | SP-01, SP-04 | ADF 11.2 №8; З-7 |
| 11 | Применимость ст. 4.5 RIPE Atlas к SaaS; условия default permission (страница 404) | `[U]` | Письмо RIPE NCC, юрист | 11.2 №14 |
| 12 | Условия списков IP-диапазонов облаков и хостеров как эталона E3 | `[U]` | SP-01 (для Phase 1.5) | 11.2 №23 |
| 13 | Доля IXP-hop'ов вне allowlist (цена C-07′) — доступна ли внутренняя метрика | `[E]` | SP-05 | 11.2 №24; раздел 14, оговорка 2 |
| 14 | Законы о публикации карт критической инфраструктуры | `[U]` | Юрист | 11.2 №13; 15 |
| 15 | Условия публичного API BGPKIT Broker | `[U]`; запасной путь — self-host Broker | SP-01 | ADF 11.2 №37; S5-16; З-4 |
| 16 | `retention_max_days` для `qa_pdb` (предложено 30 дней `[E]`) и срок кеша RDAP | `[E]` | Юрист; 06 | Раздел 13.2 |
| 17 | MaxMind GeoLite: допускает ли CC BY-SA 4.0 в EULA §6.1 публичный показ без Commercial License | `[U]` | Юрист (не блокирует; источник отложен) | infra §6 |
| 18 | Кто подписывает письма SP-01 в день 1, если G0-1 ещё не пройден | **Закрыт (S5-14, S6-08):** оператор; G0-1a — предусловие T0, письма уходят от оператора без пометки | — | З-1; 12 |
| 19 | Условия архива VRP RIPE NCC в публичном продукте; применимость ARIN RPA к VRP ARIN, валидированным третьей стороной | `[U]` | SP-01, юрист; ветка — условие №36 | ADF 11.2 №33; S5-31 |
| 20 | Обязательства ODbL для отдельного публичного слоя `open-osm-*` (публикация выборки или способа её получения) | `[S]` / `[U]` | SP-01, юрист; условие №43 | ADF 11.2 №41; S6-02 |
| 21 | Допускает ли Globalping программный доступ третьих лиц к измерениям через API NetScope, в том числе платный (вопрос (з)) | `[U]` | Письмо G0-2 | ToS §4 `[V]`; 13 §6.6 |
| 22 | Срок «до публичной беты» после «атласа сначала» для ARIN RPA и архива VRP | Открыт | Архитектор (ADF §6.3), 12 | З-11 |

## 18. Источники

**Файлы исследования:**
- `research/stage4/architecture-decisions-final.md` — §3.4, §3.5, §5.6, §6.1–6.3, §7.1, §7.2, D-08, D-11–D-14, D-22, D-23, D-28, D-29, 10.3, 10.12–10.16, 11.1–11.3, «Ревизия 1/2/3/4» (части 1 и 2);
- `research/stage4/handoff-digest.md`, раздел «Изменения ревизии 4»; `stage5/stage5-writer-issues.json`; [15-risks-and-limitations.md](15-risks-and-limitations.md) §7 (S5-01…S5-73);
- `research/stage4/handoff-digest.md`; `research/stage4/independent-review-final.md`, `-r2.md` (R2-3, R2-5), `-r3.md` (§6);
- `research/stage2/infra.md` (части B–D, раздел 8); `research/stage2/routing.md` (часть A, исправления); `research/stage2/geospatial.md` (§3.6–3.7); `research/stage2/product.md` (§8.3);
- `research/verification/infra.md`, `research/verification/routing.md`;
- `research/stage3/review-infra.md` (INFRA-1…13, позиции); `research/stage3/discussion-log.md` (§3 C-02, §5 C-04, §8 C-07, §12).

**Первоисточники (ключевые):**
- PeeringDB AUP — https://www.peeringdb.com/aup (перепроверено 2026-12-15); query limits — https://docs.peeringdb.com/howto/work_within_peeringdbs_query_limits/; API keys — https://docs.peeringdb.com/howto/api_keys/; public dumps — https://public.peeringdb.com/
- RIPE RIS commercial use — https://www.ripe.net/analyse/internet-measurements/routing-information-service-ris/commercial-use; RIS MRT — https://ris.ripe.net/docs/mrt/; RIS Live — https://ris-live.ripe.net/manual/
- RIPE NCC Terms of Service — https://www.ripe.net/about-us/legal/terms-of-service; RIPEstat Terms — https://www.ripe.net/about-us/legal/ripestat-service-terms-and-conditions; RIPEstat Data API — https://stat.ripe.net/docs/02.data-api/; RIPE Database AUP — https://docs.db.ripe.net/RIPE-Database-Acceptable-Use-Policy/
- RIPE Atlas Terms v3.5 — https://www.ripe.net/about-us/legal/ripe-atlas-service-terms-and-conditions/; quotas — https://atlas.ripe.net/docs/getting-started/user-defined-measurements.html; credits — https://atlas.ripe.net/docs/getting-started/credits.html; commercial use (404, 2026-12-15) — https://atlas.ripe.net/docs/commercial-use
- RouteViews licenses — https://www.routeviews.org/routeviews/index.php/licenses/ (перепроверено 2026-12-15); главная — https://www.routeviews.org/routeviews/; archive — https://www.routeviews.org/routeviews/index.php/archive/
- Globalping API spec — https://api.globalping.io/v1/spec.yaml (Context7, 2026-12-15); credits — https://globalping.io/credits; ToS — https://github.com/jsdelivr/globalping/blob/master/docs/terms/Terms%20of%20Use.md; about — https://globalping.io/about-us
- bgp.tools API — https://bgp.tools/kb/api; ToS — https://bgp.tools/kb/terms-of-service (обе перепроверены 2026-12-15)
- Hurricane Electric — https://bgp.he.net/ (условия не найдены, 2026-12-15)
- ARIN RPA (2019) — https://www.arin.net/announcements/20191021/; текущая RPA — https://www.arin.net/resources/manage/rpki/rpa.pdf (`[U]`)
- Архив RPKI RIPE NCC — https://ftp.ripe.net/rpki/ (проверка ADF, ревизия 4); Routinator manual (`--rrdp-proxy`, `--disable-rsync`) — https://routinator.docs.nlnetlabs.nl/en/stable/manual-page.html
- BGPKIT — https://bgpkit.com/, https://github.com/bgpkit/bgpkit-broker; BGPStream — https://bgpstream.caida.org/data
- CAIDA Public AUA — https://www.caida.org/about/legal/aua/public_aua/; Master AUA — https://www.caida.org/about/legal/aua/; AS-rel — https://publicdata.caida.org/datasets/as-relationships/serial-2/; AS2Org — https://publicdata.caida.org/datasets/as-organizations/; ITDK — https://www.caida.org/catalog/datasets/internet-topology-data-kit/; Hoiho (CoNEXT 2021) — https://users.caida.org/~mjl/conext-geo.pdf
- IX-F JSON schema — https://github.com/euro-ix/json-schemas; IXPDB — https://ixpdb.euro-ix.net/en/, https://api.ixpdb.net/v1/provider/list
- PCH IXP data — https://www.pch.net/ixp/data
- TeleGeography map license — https://www2.telegeography.com/license-telegeography-map; Geocoded Data — https://www2.telegeography.com/license-geocoded-map-data; FAQ — https://www2.telegeography.com/submarine-cable-faqs-frequently-asked-questions; 2026 map — https://resources.telegeography.com/2026-submarine-cable-map; JSON сайта — https://www.submarinecablemap.com/api/v3/cable/all.json
- OSMF Licence FAQ — https://osmfoundation.org/wiki/Licence/Licence_and_Legal_FAQ; Collective Database Guideline — https://osmfoundation.org/wiki/Licence/Community_Guidelines/Collective_Database_Guideline_Guideline; Produced Work Guideline — https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline; OSM copyright — https://www.openstreetmap.org/copyright; taginfo — https://taginfo.openstreetmap.org/
- Protomaps downloads — https://docs.protomaps.com/basemaps/downloads (перепроверено 2026-12-15); basemaps-assets (глифы Noto Sans — SIL OFL, спрайты — производные tangrams/icons, MIT) — https://github.com/protomaps/basemaps-assets (проверено 2026-12-15)
- GeoNames — https://www.geonames.org/about.html, https://www.geonames.org/export/; Natural Earth — https://www.naturalearthdata.com/about/terms-of-use/; Wikidata — https://www.wikidata.org/wiki/Wikidata:Licensing; Overture — https://docs.overturemaps.org/attribution/
- DB-IP Lite — https://db-ip.com/db/download/ip-to-city-lite; iptoasn — https://iptoasn.com/; MaxMind EULA — https://www.maxmind.com/en/geolite2/eula; Commercial GeoLite — https://www.maxmind.com/en/commercial-geolite-license; IPinfo Lite — https://ipinfo.io/lite; IPinfo pricing — https://ipinfo.io/pricing; IP2Location LITE terms — https://lite.ip2location.com/terms-of-use
- RIPE IPmap — https://ipmap.ripe.net/docs/02.api-reference; RFC 9632 — https://www.rfc-editor.org/rfc/rfc9632.html; rdap.org — https://about.rdap.org/; RIR Statistics Exchange Format — https://ftp.ripe.net/pub/stats/ripencc/RIR-Statistics-Exchange-Format.txt
- Cloudflare Radar — https://developers.cloudflare.com/radar/; API limits — https://developers.cloudflare.com/fundamentals/api/reference/limits/
- ITU Terms of Use — https://www.itu.int/en/about/Pages/terms-of-use.aspx; AWS regions — https://aws.amazon.com/about-aws/global-infrastructure/regions_az/
- M-Lab — https://www.measurementlab.net/data/; Team Cymru — https://www.team-cymru.com/ip-asn-mapping; NLNOG RING — https://ring.nlnog.net/
