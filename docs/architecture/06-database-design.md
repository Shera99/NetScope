# 06. Database Design — сущности, связи, ER, хранилища, история, провенанс

| Поле | Значение |
|---|---|
| Документ | 06-database-design.md |
| Владелец (агент) | netscope-data-engineer |
| Модель | Sonnet 5.5 (`claude-sonnet-5-5`) |
| Дата | 2026-12-15 |
| Статус | Stage 6 — финальная редакция (2026-12-15) |
| Основание | ADF §3 (3.1–3.6; ER — §3.3), §2.2 (владение схемами; BC5 — по ревизии 3), §5.6 (поля калибровки, Phase 1.5), §8.2 (RPO/RTO); ревизия 4 (10.15, 10.16); D-06, D-26, D-28, D-29, D-25, D-12, D-23; FR-1, FR-4, FR-10, FR-11, FR-13, FR-15(а), R2-1, R2-3, R2-6, R3-1, R3-2 |

**Приоритет источников.** Реестры ADF 10.12–10.16 и разделы «Ревизия 1/2/3/4» > текст разделов 1–9 ADF > отчёты Stage 2/3 (`research/stage4/handoff-digest.md` §0). Новых архитектурных решений в документе нет. Всё, что ADF оставляет на усмотрение 06 (секционирование `measurement_hop`, типы интервалов, роли БД, DDL), помечено **«уточнение Stage 5»**. Найденные расхождения — в разделе «Замечания к утверждённым решениям».

**Stage 6 (ревизия 4).** Замечания Stage 5 нумеруются **S5-01…S5-73** (в `15-risks-and-limitations.md` §7 они значатся как D-01…D-73 — это не реестр решений D-01…D-31); замечания финального аудита Stage 6 — S6-01…S6-43. Решения, отражённые в этой редакции: S5-08, S5-15, S5-26, S5-31, S5-33, S5-34, S5-37, S5-40, S5-47, S5-50, S5-51, S5-60…S5-65, S5-68, S5-69, S5-72, S5-74; S6-02, S6-09, S6-20, S6-22, S6-26, S6-31, S6-40. Принято и «уточнение Stage 5», подтверждённое ревизией 4, больше не помечено как предложение.

**Связанные документы:** [05-system-architecture.md](05-system-architecture.md) (роли, потоки, fitness-функции), [07-api-design.md](07-api-design.md) (поля ответов, `idempotency_key`, `measurement`), [08-network-routing-engine.md](08-network-routing-engine.md) (методы геолокации, `position_stats`, профили геопроекции), [03-data-sources.md](03-data-sources.md) (источники и письма), [10-infrastructure-devops.md](10-infrastructure-devops.md) (VM, pgBackRest, миграции в CI), [11-security.md](11-security.md) (роли, audit, приватность), [14-architecture-decisions.md](14-architecture-decisions.md) (ADR), [15-risks-and-limitations.md](15-risks-and-limitations.md), [16-performance-and-capacity.md](16-performance-and-capacity.md). Диаграммы: [database-er.mmd](diagrams/database-er.mmd), [database-er-provenance.mmd](diagrams/database-er-provenance.mmd).

**Маркировка.** `[V]` — проверено по первичному источнику; `[S]` — вторичный источник; `[U]` — не проверено; `[E]` — инженерная оценка, калибруется в Phase 0 и не является гарантией. Числа — из `handoff-digest.md` §5; недостающие помечены `[E]` с расчётом.

**Аудитория.** Команда, которая начинает Phase 0: backend/data, routing, devops. Код приложения здесь не пишется; эскизы DDL — ориентир для первой миграции Alembic, а не готовая миграция.

---

## Содержание

1. Назначение, охват, соглашения
2. Покрытие ТЗ §5.3: сущность за сущностью
3. Хранилища по классам данных (D-06)
4. ER-диаграммы
5. Реестр источников и версии данных (BC1)
6. Лицензии и lineage: `license_profile`, `license_grant`, `artifact_lineage`, `source_set` (D-29)
7. Каталог инфраструктуры (BC2)
8. Маршрутизация: AS, префиксы, RIB-вид (BC3)
9. Измерения (BC4)
10. Геолокация и калибровка: итоговый вид после ревизии 3 (BC5)
11. Маршруты, история, карта, поиск (BC6–BC9)
12. Платформа: идентичность и edge (BC10, BC11)
13. История: интервалы, снимки, `path_epoch`
14. Индексы: сводка
15. Объёмы и retention: сводка
16. Изоляция `qa_caida` и `qa_pdb`; роли БД
17. Миграции expand/contract
18. Бэкапы и восстановление с учётом UNLOGGED
19. Что создаётся в какой фазе
20. Проверки на уровне БД (CI)
21. Замечания к утверждённым решениям
22. Открытые вопросы
23. Источники

---

## 1. Назначение, охват, соглашения

**Назначение.** Документ фиксирует физическую модель хранения NetScope: таблицы, ключи, связи, индексы, объёмы, retention, изоляцию и порядок изменения схемы. Он отвечает на вопросы: что где лежит, кто владеет, что переживает сбой, что нужно удалить при отзыве источника.

**Что хранит PostgreSQL, а что нет** (D-06): PG 18 + PostGIS 3.7.x (запасной — 3.6.x) + `pg_trgm` + `btree_gist` (contrib; входит в кастомный образ PG и разрешён только для `bigint`/`int` и диапазонов — `prefix_id`, `tstzrange`, `daterange` — в `EXCLUDE`, **никогда** по `inet`/`cidr`: блокер `pg_upgrade` `[V]`, S5-26). Графовой БД нет, ClickHouse, TimescaleDB, pg_partman, h3-pg и ip4r не используются `[V]` (D-06, D-07). Граф AS в памяти каждого процесса `api` — rustworkx (≈ 20–80 МБ `[E]`) или компактный CSR на массивах; выбор по RSS в SP-03 (PoC-3), бюджет — 300 МБ; граф строится из `as_adjacency`, наблюдаемые пути не собирает (D-07, D-26, S5-69).

### 1.1. Схемы по bounded context

Модуль владеет своей схемой (D-01). Имя схемы совпадает с именем основного пакета.

| BC | Схема | Таблицы (итоговый перечень) | Фаза |
|---|---|---|---|
| BC1 | `sources` | `license_profile`, `data_source`, `license_grant`, `dataset_version`, `dataset_version_input`, `ingest_run`, `artifact`, `artifact_lineage`, `attribution_template`, `license_regime`, `license_policy_state`, `data_release` | 1a |
| BC2 | `catalog` | `country`, `city`, `ixp`, `ixp_lan_prefix`, `ixp_lan_member`, `facility`, `osm_telecom_object` (слой OSM, S6-02), `cable`, `landing_point`, `cable_landing`, `external_id`, `entity_claim`, `*_hist` | 1a |
| BC3 | `routing` | `autonomous_system`, `org_group`, `ip_prefix` (ключ `prefix_id`), `prefix_origin` (интервалы — BC3, S5-34), `vantage_peer`, `rib_version`, `current_rib_version`, `rib_view_v{N}`, `as_path_v{N}`, `rib_prefix_v{N}`, `as_adjacency`, `as_rel`, `rpki_vrp` | 1a |
| BC4 | `measurements` | `measurement`, `measurement_event`, `measurement_hop`, `measurement_raw`, `provider_account`, `credit_ledger`, `target_policy`, `target_policy_range`, `target_rate_limit`, `opt_out`, `opt_out_request` | 1b |
| BC5 | `geo` | 1a: `ip_geo_dbip` (гео конечных точек карточек prefix/IP и концов логической дуги, S5-37); 1b: `hop_geo`, `cloud_region_metro`, `cloud_provider_asn`; Phase 1.5: `geo_reference`, `geo_method_calibration`, `ixp_member_locality`, `probe_position_check`; `calibration_pair` — 1b (тип `path`), `geo` — 1.5 | 1b / 1.5 |
| BC6 | `routes` | `route_snapshot` (`route_spec` не создаётся: `route_id` обратим, S5-47) | 1a |
| BC7 | `history` | `watchlist`, `prefix_b_log` (журнал агрегированных префиксов B, без `user_id`), `path_epoch` (Phase 2). Интервалы `as_adjacency` и `prefix_origin` принадлежат BC3; BC7 владеет `watchlist`, `path_epoch` и логикой диффа и читает данные BC3 через его интерфейс (S5-34) | журнал — 1a; `path_epoch` — Phase 2 (S6-40) |
| BC8 | `tiles` | `tile_manifest` (артефакты PMTiles — в `sources.artifact`) | 1a |
| BC9 | `search` | `search_entry`, `geocode_cache` | 1a |
| BC10 | `identity` | `app_user`, `session`, `oauth_state`, `consent_record`, `quota` (`api_key` — Phase 3, см. раздел 22; сущностей плана, подписки и биллинга в MVP нет — S5-72) | 1b |
| BC11 | `edge` | `rate_limit_gcra` (UNLOGGED, только окна секунд и минут), `idempotency_key`, `audit_event` (секции по месяцу), `counter_daily` | 1a |
| QA | `qa_caida`, `qa_pdb` | изолированные схемы, раздел 16; данные идут только prod → QA (S5-64) | `qa_caida` — Phase 1.5; `qa_pdb` — по условию C-07′ |
| — | `procrastinate` | служебные таблицы очереди (создаёт библиотека, D-04) | 1a |

`calibration_pair` относится к BC5 «совместно с BC3» (ADF §2.2); физически лежит в схеме `geo`, пишет её BC3-модуль для типа `path`.

**Выпуск данных и версия источника.** `data_release` (BC1) — выпуск данных для API; `dataset_version` — версия **одного** источника (BC1, раздел 5.2). Различие и правила записи — раздел 5.4.

### 1.2. Соглашения DDL (уточнение Stage 5)

| Правило | Содержание |
|---|---|
| Имена | `snake_case`, таблицы в единственном числе; суффикс `_hist` — история SCD2; `_v{N}` — таблицы версии RIB-вида |
| Время | `timestamptz`, UTC. Интервалы: `tstzrange` там, где разрешение < суток (`prefix_origin`, 8 ч); `daterange` — где сутки (`as_adjacency`, 24 ч) (S5-60). Интервальные таблицы ключуются суррогатным `prefix_id bigint`, а не `cidr` (S5-26) |
| ASN | `bigint` везде, кроме `as_path_v{N}.asns` и `as_set` — `int[]` (D-26, S5-08): см. замечание 1 |
| Перечисления | `text` + `CHECK (… IN (…))`, а не `CREATE TYPE … AS ENUM`: добавление значения в `CHECK` — обычная expand-миграция без блокировок типа (раздел 17) |
| Идентификаторы | Внутренние — `bigint GENERATED ALWAYS AS IDENTITY`. Наружу — непрозрачные: `measurement.public_id` и `route_snapshot.snap_id` = `bytea` 16 байт из CSPRNG (≥ 128 бит, ADF §4.2); формат `msr_…`/`snp_…` из 07 строится в API |
| Ссылки между BC | FK разрешены только на реестр BC1 (`sources.*`) и `identity.app_user`. Остальные межмодульные ссылки — по значению, без FK; целостность проверяют тесты (раздел 20). Внутри схемы FK обычные |
| Provenance строки | Каталожные таблицы: `source_id`, `first_run_id`, `last_run_id`. Высоконагруженные (RIB-вид, hop'ы) — только `dataset_version_id` |
| Lineage значения | `source_set smallint[]` — множество `data_source.source_id` всех **листовых** внешних источников-предков (раздел 6.3) |
| Гео | `geometry(…,4326)`; метры — через явный каст в `geography`; у каждого гео-объекта `geo_precision`, `accuracy_radius_m`, `geo_source`, `geo_confidence`; `geom_display` строится при ingest с разрезом по 180° (D-30, DATA-12) |
| `jsonb` | Только для сырья, снапшотов и слабо структурированных сводок. Поля, по которым фильтруют, — отдельные колонки |

---

## 2. Покрытие ТЗ §5.3: сущность за сущностью

ТЗ §5.3 требует основные сущности и связи; список предварительный и скорректирован исследованием (ADF §3.2; `stage2/data.md` §3.9.1).

| Сущность ТЗ | В модели | Таблицы / представление | Решение и причина |
|---|---|---|---|
| AutonomousSystem | Есть | `routing.autonomous_system`, `routing.org_group` | Ключ — `asn`. `as_name` из iptoasn; `org_group` — opaque-id RIR внутри одного RIR (D-28). Страна регистрации — справочное поле, не якорь на карте (IR-4) |
| IPPrefix | Есть | `routing.ip_prefix`, `routing.prefix_origin`; копия для LPM — `rib_prefix_v{N}` | Origin — интервал; MOAS — несколько строк |
| NetworkNode | **Исключена** как обобщённая сущность | Заменена: `catalog.facility` (площадка), `catalog.ixp_lan_member` (адрес участника IXP → ASN), IP-адреса hop'ов — в `measurements.measurement_hop` | Открытых данных об «узлах сети» нет; обобщение смешало бы факты разной достоверности (`stage2/data.md` §3.9.1). Hop не является долговечным узлом: он часть результата измерения |
| InternetExchange | Есть | `catalog.ixp`, `ixp_lan_prefix`, `ixp_lan_member` | До `license_grant` PeeringDB источник — только IX-F allowlist (FR-1); площадки — мультиточка с `geo_precision = metro` |
| InternetProvider | **Объединена** | Нет отдельной таблицы: `autonomous_system` + `org_group` | ISP — тип сети, а не сущность. Тип сети (`info_type` PeeringDB) — только после grant |
| DataCenter | Объединена с `facility` | `catalog.facility` | Один источник; PeeringDB — по `display_scope`, при лицензии — TeleGeography. До grant таблица заполняется только данными IX-F `[U]` (есть ли у IX-F площадки, проверяет 03) |
| SubmarineCable | Есть, **только по лицензии** | `catalog.cable` | C-04: лицензия TeleGeography при G0-6, иначе таблица остаётся пустой (вариант C). `valid_until` — срок лицензии |
| CableLandingPoint | Есть, только по лицензии | `catalog.landing_point`, `catalog.cable_landing` | M:N через `cable_landing`. Связь точки с городом и facility — «обслуживает метро», не «подключён к ЦОД» |
| NetworkConnection | **VIEW** | `catalog.network_connection` (VIEW над `as_adjacency`, `ixp_lan_member`, `cable_landing`) | Слои не смешиваются: колонка `layer` ∈ {`logical`, `ixp_lan`, `cable`}. Агрегаты страна↔страна и город↔город — Phase 2 (MV → `agg-*.pmtiles`) |
| BGPRelationship | Разделена на два факта | `routing.as_adjacency` (наблюдение, MVP), `routing.as_rel` (вывод, Phase 2, пуста) | `rel_type` ∈ {`p2p`, `a_provider_of_b`, `b_provider_of_a`, `s2s`, `unknown`}; в MVP типов отношений нет (C-03 = B+) |
| BGPRoute | **Не хранится отдельно** | Строка `rib_view_v{N}` + `as_path_v{N}` | Наблюдаемый путь — свойство RIB-вида версии; для истории — `history.path_epoch` только для watchlist (Phase 2, S6-40) |
| TracerouteResult | Есть | `measurements.measurement` (итог), `measurement_hop` (hop'ы), `measurement_raw` (сырой `jsonb`, 90 дней) | Единая модель MTR/traceroute; `hop_geo` — часть результата измерения, не атрибут IP (FR-1, FR-2) |
| NetworkMeasurement | Есть | `measurements.measurement`, `measurement_event`, `provider_account`, `credit_ledger` | Провайдер — поле; Globalping в MVP, Atlas — Phase 2 |
| RouteComparison | **Не хранится** | Вычисляется в `compare`; сохраняется только внутри `routes.route_snapshot.payload` | `RouteSet` и `projection` — представления ответа, не таблицы (D-10, FR-4). Таблица `route_spec` **не создаётся**: `route_id` обратим (`r1.<base64url(spec)>.<release_id>`, `m.<measurement_id>.<result_index>`), хранилища спецификаций нет (S5-47; формат — [07](07-api-design.md)) |

**Новые сущности относительно ТЗ:** `data_source`, `dataset_version`, `ingest_run`, `license_profile`, `license_grant`, `artifact`, `artifact_lineage` (провенанс, D-29); `data_release`, `license_policy_state` (S5-33, S5-50); `vantage_peer`, `rib_version`, RIB-таблицы (D-26); `org_group`; `route_snapshot`; `hop_geo` и калибровочные таблицы (BC5); `watchlist`, `prefix_b_log`, `path_epoch` (Phase 2); `external_id`, `entity_claim` (пустые, DATA-4); платформенные таблицы (BC10, BC11); `rpki_vrp`, `cloud_region_metro`, `cloud_provider_asn`, `ip_geo_dbip`, `osm_telecom_object`, `target_policy_range`, `target_rate_limit`, `opt_out_request` (уточнение Stage 5 и ревизия 4, раздел 21). Сущностей плана, подписки и биллинга в MVP нет (S5-72: Phase 3, через ADR).

---

## 3. Хранилища по классам данных (D-06)

Полная таблица — ADF §3.1. Ниже она дополнена физикой (таблицы, индексы) и триггером пересмотра.

| Класс данных | Хранилище | Физика и ключевые правила | Триггер пересмотра |
|---|---|---|---|
| Геообъекты (IXP, facility, город, страна, кабель, landing point) | PostGIS `geometry(…,4326)` | GiST по `geom`; `geom_display` с разрезом по 180°; `pg_trgm` по названиям; `geo_precision`, `accuracy_radius_m`, `geo_source`, `geo_confidence` обязательны | Нет |
| AS, префиксы, origin | PG | `asn bigint`; `ip_prefix(prefix_id bigint, prefix cidr)` + GiST **`inet_ops` (указывать явно, не default ни в одной версии `[V]`)**; интервалы `prefix_origin` ключуются `prefix_id`; LPM: `prefix >>= $ip ORDER BY masklen(prefix) DESC LIMIT 1`; для батчей — `pytricia` в процессе | LPM > сотен тысяч IP/с → compiled trie |
| **Наблюдаемые пути (RIB-вид)** | **UNLOGGED-таблицы на версию** (D-26); указатель `current_rib_version` — UNLOGGED-singleton рядом с ними (S5-62) | Не в WAL и не в бэкапе `[V]`; после сбоя пустые вместе с указателем; пересборка из MRT-кеша ≤ 72 ч или свежей загрузки; пока версии нет — `DATA_REBUILDING` | SP-03 (G0-10, ADF §7.1): > 10 ГБ на версию, сборка > 30 мин → ступени отступления |
| Смежность AS | PG: `as_adjacency` | Интервалы по суткам (`daterange`), `position_stats`; граф в памяти `api` строится из открытых интервалов | Граф > 10 млн рёбер по многим датам |
| Отношения AS | PG: `as_rel` | Пуста до Phase 2 | — |
| Сетевые связи | VIEW над типизированными таблицами | Без смешения слоёв | Агрегаты — Phase 2 |
| История | PG: интервалы, `dataset_version`, `ingest_run`, SCD2; `path_epoch` — Phase 2 backfill; в 1a — журнал префиксов B | Раздел 13 | ClickHouse: > 10⁹ строк/мес, > 300–500 ГБ или p95 аналитики > 2 с (условие №21) |
| Измерения | PG: `measurement` (бессрочно), `measurement_hop` и `measurement_raw` (90 дней), `hop_geo` | Секции по месяцу (раздел 9.3, FR-10) | > 10⁷ строк → секции (уже заложены) |
| Результаты маршрутов | `route_snapshot` в PG; `RouteSet` не хранится | Самодостаточный `jsonb`, закреплённый `release_id`; `route_id` обратим (`route_spec` не создаётся), кеш HTTP/CDN | — |
| Калибровка | PG: `calibration_pair`, `geo_reference`, `geo_method_calibration`, кеши | Эталон и коэффициенты — Phase 1.5 (R3) | Пара ниже порога → пересчёт `k_m` или отключение |
| Сырые загрузки | Hetzner Object Storage | Последние 1–2 цикла набора путей + последний топологический набор, ≤ 72 ч; загрузка и выгрузка — через egress-proxy (S5-31) | — |
| Тайлы | Cloudflare R2: PMTiles по лицензионным классам; манифест — `tiles.tile_manifest` | `base-*`, `open-*`, `open-osm-*` (OSM, ODbL, отдельно; S6-02), `ixf-*`, `pdb-*` (только при `bulk` ∈ `display_scope`), `cables-<src>-*`, `agg-*` (Phase 2); старые версии манифеста ≥ 7 суток | Региональные файлы < 512 МБ или Bunny (G0-4) |
| Невосстановимые объекты | Второй провайдер (B2 или R2, repo2) | Снимки справочников (PeeringDB без `poc` — только после grant), архив сводок измерений, эталонный набор геолокации, ключи шифрования; ключи без права удаления | — |
| Реестр источников и лицензий | PG, схема `sources` | Эффективная политика проверяется в ETL, тайлах, API, экспорте, snapshot'ах; `policy_epoch` — в `license_policy_state` | — |
| Платформенные | PG; GCRA — UNLOGGED | Сессии и квоты только в PG | Valkey по триггерам D-05 (p95 лимита > 5 мс, CPU PG > 60% и др.) |
| QA | Схемы `qa_caida`, `qa_pdb` | Раздел 16 | `license_grant` PeeringDB → `catalog` с политикой `pipeline` |

**Отклонено (D-06):** Neo4j CE, Memgraph, Apache AGE (запасной путь, не используется), TimescaleDB, ClickHouse в MVP, PG 19 сейчас, ip4r, отдельная гео-БД. `poc` PeeringDB не хранится ни в каком виде.

---

## 4. ER-диаграммы

Основная диаграмма — ключевые сущности и связи (исходник [database-er.mmd](diagrams/database-er.mmd)). Контуры SCD2, платформы (`session`, `quota`, `idempotency_key`, `audit_event`) и кешей Phase 1.5 (`probe_position_check`) не нарисованы — они описаны в таблицах разделов 11–12. Таблицы `rib_view_vN`, `as_path_vN` на схеме обозначают «таблицу текущей версии». Связи таблиц Phase 1.5 (`geo_reference`, `geo_method_calibration`, `ixp_member_locality`) и Phase 2 (`as_rel`, `path_epoch`) подписаны фазой. Ключ интервальных таблиц — `prefix_id` (S5-26); `asn_a`/`asn_b` в `as_adjacency` не образуют PK — интервалы защищает `EXCLUDE`.

```mermaid
erDiagram
  org_group |o--o{ autonomous_system : "groups"
  autonomous_system ||--o{ prefix_origin : "originates"
  ip_prefix ||--o{ prefix_origin : "announced as"
  rib_version ||--o{ data_release : "pinned in"
  autonomous_system ||--o{ as_adjacency : "side a or b"
  autonomous_system ||--o{ as_rel : "Phase 2"
  autonomous_system ||--o{ rpki_vrp : "authorized origin"
  vantage_peer }o--|| autonomous_system : "peer asn"
  dataset_version ||--o| rib_version : "is a"
  rib_version ||--o{ rib_view_vN : "contains"
  vantage_peer ||--o{ rib_view_vN : "observes"
  as_path_vN ||--o{ rib_view_vN : "path_id"
  watchlist ||--o{ path_epoch : "tracks, Phase 2"
  vantage_peer ||--o{ path_epoch : "seen by, Phase 2"

  ixp ||--o{ ixp_lan_prefix : "has"
  ixp ||--o{ ixp_lan_member : "has"
  autonomous_system ||--o{ ixp_lan_member : "member asn"
  ixp }o--o{ facility : "present at"
  facility }o--|| city : "located in"
  city }o--|| country : "part of"
  cable ||--o{ cable_landing : "lands via"
  landing_point ||--o{ cable_landing : "serves"
  landing_point }o--|| city : "near"

  app_user ||--o{ consent_record : "gives"
  app_user ||--o{ measurement : "requests"
  provider_account ||--o{ measurement : "runs under"
  measurement ||--o{ measurement_event : "emits"
  measurement ||--o{ measurement_hop : "contains"
  measurement_hop ||--o| hop_geo : "geolocated"
  measurement ||--o{ credit_ledger : "reserve and settle"
  measurement ||--o{ calibration_pair : "ground truth"
  route_snapshot }o--o{ measurement : "embeds"
  cloud_region_metro ||--o{ hop_geo : "anchor region"
  cloud_region_metro }o--o{ cloud_provider_asn : "provider"
  geo_method_calibration ||--o{ hop_geo : "calibration_version, Phase 1.5"
  geo_method_calibration ||--o{ calibration_pair : "checked by, Phase 1.5"
  geo_reference ||--o{ calibration_pair : "reference, Phase 1.5"
  ixp ||--o{ ixp_member_locality : "classifies, Phase 1.5"

  autonomous_system {
    bigint asn PK
    text as_name "iptoasn"
    bigint org_group_id FK
    text registration_cc "reference only"
    int transit_degree
    boolean is_stub
  }
  ip_prefix {
    bigint prefix_id PK
    cidr prefix UK
  }
  prefix_origin {
    bigint prefix_id FK
    bigint origin_asn FK
    tstzrange valid "open interval"
    smallint source_id
  }
  as_adjacency {
    bigint asn_a
    bigint asn_b
    daterange valid "EXCLUDE with asn_a, asn_b"
    int n_peers
    jsonb position_stats
  }
  vantage_peer {
    smallint peer_id PK
    text collector
    bigint peer_asn FK
    inet peer_ip
    text feed_set "path or topology"
  }
  rib_version {
    bigint dataset_version_id PK
    text status
    int table_suffix
    bigint row_count
  }
  rib_view_vN {
    smallint peer_id FK
    cidr prefix
    int path_id FK
    timestamptz originated_at
    smallint flags
  }
  as_path_vN {
    int path_id PK
    array asns "AS_SEQUENCE with prepending"
    array as_set "AS_SET members, nullable"
  }
  data_release {
    bigint release_id PK
    bigint rib_version
    bigint graph_version
    jsonb source_versions
    timestamptz published_at
  }
  path_epoch {
    smallint peer_id FK
    cidr prefix FK
    array asns
    timestamptz first_seen
    timestamptz last_seen
  }
  ixp {
    bigint ixp_id PK
    text name
    geometry geom "multipoint"
    text geo_precision "metro"
  }
  ixp_lan_member {
    inet address
    bigint ixp_id FK
    bigint asn FK
    boolean is_route_server
  }
  measurement {
    bigint measurement_id PK
    bytea public_id UK
    bigint user_id FK "nullable, cleared after 12 months"
    text provider
    inet target_ip
    text status
    jsonb summary
  }
  measurement_hop {
    bigint measurement_id PK
    smallint result_index PK
    smallint hop_idx PK
    timestamptz created_at PK
    inet ip
    bigint asn
    text ip_asn_source
    array source_set
  }
  hop_geo {
    bigint measurement_id PK
    smallint result_index PK
    smallint hop_idx PK
    timestamptz created_at PK
    text position_basis
    text method "nullable"
    text hop_class
    text radius_basis
    real radius_km
    array source_set
  }
  route_snapshot {
    bytea snap_id PK
    bigint release_id
    bigint author_user_id FK "nullable"
    jsonb payload
    array source_set
    timestamptz hidden_at
  }
  geo_method_calibration {
    int calibration_version PK
    text method PK
    text hop_class PK
    text check_kind PK
    real k_m
    text status
  }
  calibration_pair {
    bigint pair_id PK
    text pair_kind "path or geo"
    bigint measurement_id FK
    text check_kind
  }
  cloud_region_metro {
    text provider PK
    text region_code PK
    geometry metro_geom
    real u_anchor_km
  }
  cloud_provider_asn {
    text provider PK
    bigint asn PK
    date verified_at
  }
```

Вторая диаграмма — провенанс и лицензии (исходник [database-er-provenance.mmd](diagrams/database-er-provenance.mmd)). Связи `source_set` — логические (массивы `smallint[]`), не FK.

```mermaid
erDiagram
  license_profile ||--o{ data_source : "governs"
  license_profile ||--o| license_profile : "supersedes"
  data_source ||--o{ license_grant : "written grants"
  data_source ||--o{ dataset_version : "publishes"
  data_source ||--o{ data_source : "parent of"
  dataset_version ||--o{ ingest_run : "produced by"
  dataset_version ||--o{ dataset_version_input : "derived from"
  artifact ||--o{ artifact_lineage : "built from"
  dataset_version ||--o{ artifact_lineage : "used in"
  tile_manifest ||--o{ artifact : "lists pmtiles"
  route_snapshot ||--|| artifact : "registered as"
  data_source }o--o{ hop_geo : "source_set"
  data_source }o--o{ measurement_hop : "source_set"
  data_source }o--o{ org_group : "source_set"
  data_source }o--o{ route_snapshot : "source_set"
  data_source }o--o{ search_entry : "source_set"
  dataset_version ||--o{ hop_geo : "geo_dataset_version"
  dataset_version ||--o{ measurement : "normalized with"
  dataset_version }o--o{ data_release : "source_versions"

  license_profile {
    int license_profile_id PK
    text license_code
    text terms_revision
    bytea terms_sha256
    text commercial_use
    jsonb display_scope_community "set of classes or none or internal"
    jsonb display_scope_commercial "set of classes or none or internal"
    text internal_use_community
    text internal_use_commercial
    text tile_distribution
    boolean export_allowed
    boolean purge_on_termination
    int retention_max_days
  }
  data_source {
    smallint source_id PK
    text code UK
    smallint parent_source_id FK
    text kind "external or derived"
    text license_tier "A B C"
    int license_profile_id FK
    text status
  }
  license_grant {
    bigint grant_id PK
    smallint source_id FK
    text issued_by
    text doc_ref
    bytea doc_sha256
    jsonb scope
    date valid_until
    timestamptz revoked_at
    date review_at
  }
  dataset_version {
    bigint dataset_version_id PK
    smallint source_id FK
    text version_label
    timestamptz data_as_of
    bytea checksum_sha256
    jsonb license_regime_at_collection
    text status
  }
  dataset_version_input {
    bigint dataset_version_id PK
    bigint input_dataset_version_id PK
  }
  ingest_run {
    bigint run_id PK
    bigint dataset_version_id FK
    text status
    text code_version
  }
  artifact {
    bigint artifact_id PK
    text artifact_type "pmtiles or mv or snapshot"
    text output_class "per_object aggregate bulk"
    timestamptz withdrawn_at
  }
  artifact_lineage {
    bigint artifact_id PK
    bigint dataset_version_id PK
  }
  tile_manifest {
    int manifest_version PK
    text status
    timestamptz keep_until
  }
  hop_geo {
    bigint measurement_id PK
    smallint result_index PK
    smallint hop_idx PK
    timestamptz created_at PK
    array source_set
  }
  measurement_hop {
    bigint measurement_id PK
    smallint result_index PK
    smallint hop_idx PK
    timestamptz created_at PK
    text ip_asn_source
    text dbip_country
    array source_set
  }
  org_group {
    bigint org_group_id PK
    array source_set
  }
  route_snapshot {
    bytea snap_id PK
    array source_set
  }
  search_entry {
    bigint entry_id PK
    array source_set
  }
  measurement {
    bigint measurement_id PK
  }
  data_release {
    bigint release_id PK
    bigint rib_version
    bigint graph_version
    jsonb source_versions
  }
```

---

## 5. Реестр источников и версии данных (BC1)

### 5.1. `license_profile` и `data_source`

Состав `license_profile` — ADF §3.5 (финальный, INFRA-2, DATA-3, DATA-11, IR-14). Профиль **иммутабелен**: изменение условий источника создаёт новую строку со ссылкой `supersedes_id`; `data_source` переключается на новую. Так сохраняется, по какому профилю собраны старые `dataset_version`.

**`display_scope` по режиму (S5-15, ревизия 4).** Значение — либо **множество классов вывода** ⊆ {`per_object`, `aggregate`, `bulk`}, либо одно исключающее значение `none` или `internal`. Классы **не вложены** и перечисляются явно: частичный grant «карточки — да, агрегаты — нет» — это {`per_object`}. Физически — две колонки на режим `community` / `commercial` типа `jsonb` (массив строк либо строка `none`/`internal`); отдельной таблицы `display_scope_class` нет. Правила проверки — раздел 6.1.

```sql
-- эскиз, схема sources
CREATE TABLE sources.license_profile (
  license_profile_id      int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  license_code            text   NOT NULL,                 -- 'CC-BY-4.0', 'RIS-terms', ...
  terms_url               text   NOT NULL,
  terms_revision          text   NOT NULL,                 -- редакция или дата условий
  terms_sha256            bytea  NOT NULL,                 -- checksum текста условий
  supersedes_id           int    REFERENCES sources.license_profile,
  commercial_use          text   NOT NULL CHECK (commercial_use     IN ('allowed','by_permission','forbidden','unknown')),
  api_redistribution      text   NOT NULL CHECK (api_redistribution IN ('allowed','by_permission','forbidden','unknown')),
  share_alike             boolean NOT NULL,
  cite_required           boolean NOT NULL,
  attribution_template_id int    REFERENCES sources.attribution_template,
  terminable              boolean NOT NULL,
  valid_until             date,
  purge_on_termination    boolean NOT NULL,
  retention_max_days      int,
  internal_use_community  text NOT NULL CHECK (internal_use_community  IN ('none','qa_only','pipeline')),
  internal_use_commercial text NOT NULL CHECK (internal_use_commercial IN ('none','qa_only','pipeline')),
  -- множество классов вывода ⊆ {per_object, aggregate, bulk} (jsonb-массив) либо "none" / "internal" (S5-15)
  display_scope_community  jsonb NOT NULL CHECK (display_scope_community  IN ('"none"','"internal"') OR (
      jsonb_typeof(display_scope_community) = 'array' AND jsonb_array_length(display_scope_community) BETWEEN 1 AND 3
      AND display_scope_community <@ '["per_object","aggregate","bulk"]')),
  display_scope_commercial jsonb NOT NULL CHECK (display_scope_commercial IN ('"none"','"internal"') OR (
      jsonb_typeof(display_scope_commercial) = 'array' AND jsonb_array_length(display_scope_commercial) BETWEEN 1 AND 3
      AND display_scope_commercial <@ '["per_object","aggregate","bulk"]')),
  tile_distribution       text   NOT NULL CHECK (tile_distribution IN ('static','api_only','none')),
  export_allowed          boolean NOT NULL
);

CREATE TABLE sources.data_source (
  source_id          smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  code               text UNIQUE NOT NULL,       -- 'ris','routeviews','iptoasn','ixf','ixf:<ixp>','pdb','netscope_rib', ...
  parent_source_id   smallint REFERENCES sources.data_source,  -- семейство: 'ixf' → 'ixf:<ixp>'
  name               text NOT NULL,
  url                text,
  kind               text NOT NULL CHECK (kind IN ('external','derived')),
  license_tier       text NOT NULL CHECK (license_tier IN ('A','B','C','excluded','deferred')),
  license_profile_id int  NOT NULL REFERENCES sources.license_profile,
  status             text NOT NULL CHECK (status IN ('planned','active','suspended','withdrawn')),
  refresh_expected   interval,
  reliability_prior  real CHECK (reliability_prior BETWEEN 0 AND 1)
);
```

Пояснения.

- **`kind = derived`** — собственные производные наборы (RIB-вид `netscope_rib`, группы `org_group`). Их предки — внешние источники; связь через `dataset_version_input` (5.2). В `source_set` значений попадают только листовые внешние источники.
- **`parent_source_id` (уточнение Stage 5).** IX-F берётся «только по allowlist» с условиями каждого IXP; чтобы отозвать один IXP за ≤ 4 ч, ему нужен собственный `data_source` (`ixf:<ixp>`) под семейством `ixf`. Состав allowlist ведёт [03-data-sources.md](03-data-sources.md).
- `license_tier` A/B/C — уровни источников (ADF §6.1); NC и NC-SA исключены в любом режиме, такие источники в реестр попадают только со статусом `excluded` — чтобы тест и страница «Источники» их видели как «не используется».
- PeeringDB в реестре — `code = 'pdb'`: в `commercial` до `license_grant` профиль даёт `internal_use = qa_only` (или `none` без заключения юриста / письма, R2-3); `display_scope = none`. Класс PMTiles `pdb-*` собирается только при `bulk` ∈ `display_scope` (S5-15).
- OSM telecom — `code = 'osm_telecom'`, профиль ODbL (`share_alike = true`, `cite_required = true`), `display_scope` = {`per_object`, `bulk`} в обоих режимах, `internal_use = pipeline`; подробности — раздел 7.1 (S6-02).

### 5.2. Версии данных и запуски

```sql
CREATE TABLE sources.dataset_version (
  dataset_version_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  source_id           smallint NOT NULL REFERENCES sources.data_source,
  version_label       text   NOT NULL,           -- дата файла, etag, имя дампа
  data_as_of          timestamptz NOT NULL,      -- момент, на который верны данные
  collected_at        timestamptz NOT NULL,
  checksum_sha256     bytea,
  row_counts          jsonb,
  status              text NOT NULL CHECK (status IN ('building','validating','published','retired','failed')),
  license_profile_id  int  NOT NULL REFERENCES sources.license_profile,   -- профиль на момент сбора
  license_regime_at_collection jsonb NOT NULL,   -- {"mode":"community|commercial","operator_status":"..."}
  UNIQUE (source_id, version_label)
);

CREATE TABLE sources.dataset_version_input (      -- уточнение Stage 5: из чего собрана производная версия
  dataset_version_id       bigint NOT NULL REFERENCES sources.dataset_version,
  input_dataset_version_id bigint NOT NULL REFERENCES sources.dataset_version,
  PRIMARY KEY (dataset_version_id, input_dataset_version_id)
);

CREATE TABLE sources.ingest_run (
  run_id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  dataset_version_id  bigint NOT NULL REFERENCES sources.dataset_version,
  job_id              bigint,                    -- procrastinate_jobs.id (без FK: чужая схема)
  started_at          timestamptz NOT NULL,
  finished_at         timestamptz,
  status              text NOT NULL,
  code_version        text NOT NULL,             -- git sha образа
  stats               jsonb,
  error               text
);
```

- Запуск идемпотентен: повтор того же `(source_id, version_label)` обновляет существующую `dataset_version`, а не создаёт новую; `ingest_run` — по записи на попытку (ER: `INGEST_RUN }o--|| DATASET_VERSION`).
- Нормализация измерения фиксируется по `dataset_version` на момент завершения (ADF §3.1): `measurement.dataset_version_id` — версия RIB-вида, `measurement.release_id` — выпуск данных (5.4); IP→AS hop'ов разрешается по логируемому `prefix_origin` (S5-62), порядок IX-F → `prefix_origin` → iptoasn (D-10, D-11).
- Bitemporal не нужен (`stage2/data.md` §3.6.1): *valid time* — по `data_as_of` и интервалам, *transaction time* — по `ingest_run.started_at` и `first_run_id`/`last_run_id`.

### 5.3. Атрибуция и режим

- `sources.attribution_template(attribution_template_id, text_md, url, logo_ref, required_on)` — шаблоны атрибуции (RIS: логотип, ссылка, boilerplate; OSM: ©; DB-IP: ссылка на страницах с результатами; CAIDA: цитирование и отчёт). Нормативный перечень — [03-data-sources.md](03-data-sources.md); `meta.attribution` в ответах генерируется по видимым слоям манифеста.
- `sources.license_regime(regime_id, mode, operator_status, effective_from, set_by)` — append-only журнал смен режима (`community` / `commercial`) и статуса оператора (G0-1). Текущая строка — последняя по `effective_from`. Режимы — конфигурация, не форк (D-14); таблица нужна, чтобы `license_regime_at_collection` и тесты имели опору.

### 5.4. Выпуск данных `data_release` и состояние политики `license_policy_state` (S5-33, S5-50)

**`data_release`** — то, что API называет «версией данных». `meta.dataset_version` в ответах = `release_id` (целое); `route_id`, `ETag` и `snapshot` привязаны к `release_id` ([07](07-api-design.md)). Это **не** `dataset_version`: `sources.dataset_version` по-прежнему версия одного источника (BC1, 5.2), а выпуск связывает версии разных источников.

```sql
CREATE TABLE sources.data_release (
  release_id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  rib_version      bigint NOT NULL,         -- routing.rib_version.dataset_version_id (без FK: чужая схема)
  graph_version    bigint NOT NULL,         -- dataset_version_id топологического набора (as_adjacency)
  source_versions  jsonb  NOT NULL,         -- {"ixf": 311, "dbip": 77, "iptoasn": 205, "org_group": 31, "rpki_vrp": "2026-12-14", "iana_asn": "..."}
  published_at     timestamptz NOT NULL DEFAULT now()
);
```

Правило записи:

1. Выпуск создаётся **при публикации RIB-вида или графа** — в той же транзакции, что смена указателя `current_rib_version` (8.4) или публикация топологического набора. Недостающая компонента берётся из предыдущего выпуска.
2. Версии справочников (IX-F, DB-IP, iptoasn, `org_group`, VRP, реестр IANA AS Numbers) **закрепляются в ближайшем выпуске** (`source_versions`) и отдельного выпуска не создают.
3. Граф в процессах `api` перезагружается **только при смене `graph_version`**, а не при каждом новом `release_id`.
4. Если выпуск `release_id` удалён (RIB-вид снят), `route_id` по нему декодируется, расчёт идёт на текущем выпуске, ответ несёт новый `route_id` и `meta.superseded_route_id` (S5-47, [07](07-api-design.md)). Строки `data_release` — малые, хранятся бессрочно.

**`license_policy_state`** — единственная строка с `policy_epoch` (S5-50, утверждено): целое число, которое растёт при **каждом** пересчёте эффективной политики (grant, отзыв, смена режима, license watch).

```sql
CREATE TABLE sources.license_policy_state (        -- logged singleton
  singleton    boolean PRIMARY KEY DEFAULT true CHECK (singleton),
  policy_epoch bigint  NOT NULL,
  computed_at  timestamptz NOT NULL
);
```

`policy_epoch` входит в `ETag` = хеш(`release_id`, `policy_epoch`, нормализованный запрос), в `meta.policy_epoch` и в ключ слоя кеша L1; в `route_id` **не входит**. Изменение рассылается через `NOTIFY`; процессы `api` подписаны и сбрасывают L1 (05; тест отзыва IR15-3 — 11).

---

## 6. Лицензии и lineage (D-29)

### 6.1. `license_grant` и эффективная политика

```sql
CREATE TABLE sources.license_grant (
  grant_id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  source_id       smallint NOT NULL REFERENCES sources.data_source,
  issued_by       text   NOT NULL,                  -- кто выдал
  recipient       text   NOT NULL,                  -- оператор-получатель (G0-1)
  doc_ref         text   NOT NULL,                  -- ссылка на документ
  doc_sha256      bytea  NOT NULL,
  issued_at       date   NOT NULL,
  scope           jsonb  NOT NULL,                  -- режимы, классы показа, API, экспорт, тайлы
  valid_until     date,
  revocation_condition text,
  review_at       date NOT NULL,
  revoked_at      timestamptz
);
```

**Эффективная политика** = профиль ∩ действующие grants ∩ режим ∩ статус оператора (C-02). Вычисляется в модуле `sources` (Python) по данным таблиц выше; результат кешируется в процессе по ключу `policy_epoch` (`sources.license_policy_state`, 5.4), который растёт при любом изменении `license_profile`, `license_grant`, `data_source.status`, `license_regime` (и при пересчёте license watch) и по `NOTIFY` доходит до всех процессов. В 07 `policy_epoch` входит в `ETag` и `meta.policy_epoch`. Эффективную политику проверяют ETL, сборщик PMTiles, сериализаторы API, экспорт, рендер snapshot'ов и тест CI.

**Допустимые классы вывода (S5-15, ревизия 4).** `display_scope` по режиму — множество классов вывода ⊆ {`per_object`, `aggregate`, `bulk`} (jsonb-массив) либо одно исключающее значение `none` или `internal`. Классы **не вложены** и перечисляются явно: `bulk` не подразумевает `per_object`; частичный grant «карточки — да, агрегаты — нет» = {`per_object`}. Отдельная таблица `display_scope_class` не нужна. Правила:

1. `none` и `internal` — публиковать нельзя: пересечение с ними даёт пустое множество, значение не публикуется (`null` + `SOURCE_NOT_DISPLAYABLE`).
2. **Правило lineage:** класс вывода значения ∈ **∩ множеств `display_scope` всех листовых предков** (по текущему режиму). Пустое пересечение — значение не публикуется.
3. Класс `pdb-*` PMTiles собирается при `bulk` ∈ `display_scope`; `open-osm-*` — при {`per_object`, `bulk`} источника `osm_telecom` (7.1).
4. Проверка — по множеству во всех точках применения: ETL, сборщик тайлов, сериализаторы API, тест реестра (11, раздел 20 п. 1).

### 6.2. `artifact` и `artifact_lineage`

```sql
CREATE TABLE sources.artifact (
  artifact_id    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  artifact_type  text NOT NULL CHECK (artifact_type IN ('pmtiles','mv','snapshot')),
  ref            text NOT NULL,                      -- ключ в R2, имя MV или snap_id (hex)
  output_class   text NOT NULL CHECK (output_class IN ('per_object','aggregate','bulk')),
  built_at       timestamptz NOT NULL,
  withdrawn_at   timestamptz,
  withdraw_reason text,
  UNIQUE (artifact_type, ref)
);

CREATE TABLE sources.artifact_lineage (
  artifact_id        bigint NOT NULL REFERENCES sources.artifact,
  dataset_version_id bigint NOT NULL REFERENCES sources.dataset_version,
  PRIMARY KEY (artifact_id, dataset_version_id)
);
CREATE INDEX ON sources.artifact_lineage (dataset_version_id);   -- «что построено из этой версии»
```

*Реализация (шаг 1, 2026-12-17):* `sources.artifact` и `artifact_lineage` — миграция 0008, как здесь; PMTiles регистрирует публикация манифеста (`tiles.publish_manifest`). `tiles.tile_manifest` в той же миграции: `manifest_version` (identity), `status` ∈ {`published`, `superseded`, `withdrawn`} (опубликована одна — частичный уникальный индекс), `body jsonb` — запись `current.json`, `artifact_ids bigint[]` (без FK — чужая схема), `published_at`, `keep_until` = +7 суток у прежней версии.

Тип артефакта в ADF — `artifact_type` ∈ PMTiles, MV, snapshot; `artifact_lineage` — ровно три поля (ADF §3.5). Snapshot регистрируется как артефакт в той же транзакции, что и `route_snapshot`: при ≈ 10⁵ snapshot'ов и ≤ 10 версиях на snapshot это ≤ 10⁶ строк `[E]`.

**Purge CDN по lineage (S5-51).** У snapshot неизменно содержимое (закреплённый `release_id`), а не срок жизни в CDN: политика применяется при каждом чтении. При отзыве источника `artifact_lineage` snapshot'ов (6.4) — источник списка URL для purge (`/v1/snapshots/{snap_id}`, `ref` = `snap_id` в hex). Заголовки ответа — `Cache-Control: public, max-age=300`, `Cloudflare-CDN-Cache-Control: max-age=3600, stale-if-error=14400`, `ETag(snap_id, policy_epoch)` (07, 11.1).

### 6.3. Lineage значений: `source_set`

Производное значение, попадающее в публичный ответ, несёт `source_set smallint[]` — множество `source_id` листовых внешних источников-предков.

| Значение | Где хранится `source_set` | Что входит |
|---|---|---|
| Позиция и радиус hop'а | `geo.hop_geo.source_set` | Шаг геолокации; в MVP — `cloud_regions` (таблица «регион → метро»), RIB (через `ris`, `routeviews`) для ASN провайдера. В Phase 1.5 — также эталон и prior калибровки |
| ASN hop'а | `measurements.measurement_hop.ip_asn_source` + `source_set` | `ixf` → `ixf:<ixp>`; `rib` → `ris`, `routeviews`; `iptoasn`; `pdb` — только после grant |
| Метки IXP на hop'ах | `measurement_hop.source_set` | `ixf:<ixp>` |
| Страна hop'а (DB-IP) | `measurement_hop.dbip_country` + `source_set` | DB-IP Lite (`dbip`) — только если страна заполнена (9.2) |
| Позиция IXP и facility | `catalog.ixp.source_set`, `catalog.facility.source_set` | `ixf:<ixp>`, GeoNames (7.2); Nominatim не используется |
| Объекты слоя OSM | `catalog.osm_telecom_object.source_id` | `osm_telecom` (ODbL), отдельный класс `open-osm-*`, в `source_set` других значений не входит (7.1) |
| Группа организаций | `routing.org_group.source_set` | Файлы RIR (`rir_stats`), RDAP после SP-01; PeeringDB `org` — только после grant |
| Узлы геометрии | поле `geo_source` у объекта каталога | Источник координат |
| Snapshot | `routes.route_snapshot.source_set` | Объединение предков всех значений payload |
| Запись поиска | `search.search_entry.source_set` | Источник названия и координат |

**Проверка двойная** (ADF §3.5): (1) при вычислении — каскады IP→AS, геолокации и группировки организаций запускаются только на источниках с `pipeline` и публичным `display_scope` в текущем режиме, поэтому результат не зависит от непубличных источников; (2) при сериализации — значение с недопустимым `source_set` заменяется на `null` + `SOURCE_NOT_DISPLAYABLE` (fail-closed), событие пишется в `edge.audit_event`.

**Ограничения (уточнение Stage 5).** `source_set` — массив малых целых: ссылки на `data_source` без FK. Тест CI проверяет, что каждый `source_id` существует. GIN-индекс — только там, где нужен быстрый поиск затронутых строк (`route_snapshot`, `search_entry`); по `hop_geo` и `measurement_hop` при отзыве достаточно последовательного прохода по ≤ 5 секциям (≈ 10⁷ строк `[E]`), индекс замедлил бы вставку.

### 6.4. Отзыв источника: запросы

Сценарий (ADF §2.4 п. 5): `license_grant` истёк или отозван, либо изменились условия → пересчёт `policy_epoch` → поиск затронутого.

```sql
-- артефакты: тайлы снимаются ≤ 4 ч (манифест → удаление из R2 → purge по URL → проверка)
SELECT a.artifact_id, a.artifact_type, a.ref
FROM sources.artifact a
JOIN sources.artifact_lineage l USING (artifact_id)
JOIN sources.dataset_version v USING (dataset_version_id)
WHERE v.source_id = ANY (:withdrawn_source_ids) AND a.withdrawn_at IS NULL;

-- значения: измерения и snapshot'ы
SELECT measurement_id FROM geo.hop_geo               WHERE source_set && :withdrawn_source_ids;
SELECT measurement_id FROM measurements.measurement_hop WHERE source_set && :withdrawn_source_ids;
SELECT snap_id        FROM routes.route_snapshot     WHERE source_set && :withdrawn_source_ids;
```

Дальше: `artifact.withdrawn_at` и `reason`, сериализаторы скрывают поля, snapshot'ы помечаются (`route_snapshot.withdrawn_at`, payload очищается от затронутых значений при `purge_on_termination`), purge URL snapshot'ов по `artifact_lineage` (6.2), запись в `audit_event`. Полное отключение источника — ≤ 1 рабочий день (D-29). Данные отозванного источника остаются в бэкапах не дольше 14 дней `[E]` (S5-65; раздел 18). Тест отзыва (D-29, ADF §2.6): имитация отзыва → артефакты пересобраны без источника, манифест обновлён.

---

## 7. Каталог инфраструктуры (BC2)

Данные источников: GeoNames (`cities5000` — автокомплит, `cities500`/`cities1000` — привязка, `name_ru` из `alternateNamesV2`), Natural Earth, IX-F allowlist; PeeringDB — после grant; TeleGeography — по лицензии (C-04).

```sql
-- эскиз, схема catalog
CREATE TABLE catalog.country (
  country_code  char(2) PRIMARY KEY, name text NOT NULL, name_ru text,
  geom_display  geometry(MultiPolygon,4326) NOT NULL,   -- разрез по 180° при ingest
  source_id smallint NOT NULL
);

CREATE TABLE catalog.city (
  geonameid     bigint PRIMARY KEY,
  name text NOT NULL, asciiname text NOT NULL, name_ru text,
  country_code  char(2) NOT NULL REFERENCES catalog.country,
  admin1 text, population int, feature_code text, timezone text,
  tier          text NOT NULL CHECK (tier IN ('c5000','c1000','c500')),   -- автокомплит / привязка
  geom          geometry(Point,4326) NOT NULL,
  geo_precision text NOT NULL DEFAULT 'city', geo_source smallint NOT NULL
);

CREATE TABLE catalog.ixp (
  ixp_id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name text NOT NULL, long_name text, country_code char(2) REFERENCES catalog.country,
  city_id       bigint REFERENCES catalog.city,
  geom          geometry(MultiPoint,4326),             -- мультиточка площадок
  geo_precision text NOT NULL DEFAULT 'metro',         -- IXP позиционируется по метро (GEOSPATIAL-5)
  accuracy_radius_m int, geo_source smallint, geo_confidence real,
  ixf_ixp_id    int,                                    -- ключ IX-F
  source_set    smallint[] NOT NULL,                    -- lineage позиции: {ixf:<ixp>, GeoNames} (7.2)
  source_id     smallint NOT NULL REFERENCES sources.data_source,
  first_run_id  bigint, last_run_id bigint
);

CREATE TABLE catalog.ixp_lan_prefix (
  prefix cidr NOT NULL, ixp_id bigint NOT NULL REFERENCES catalog.ixp,
  vlan_id int, source_id smallint NOT NULL REFERENCES sources.data_source,
  valid tstzrange NOT NULL DEFAULT tstzrange(now(), NULL),
  EXCLUDE USING gist (prefix inet_ops WITH =, ixp_id WITH =, valid WITH &&)
);

CREATE TABLE catalog.ixp_lan_member (          -- адрес участника → ASN (для разметки hop'ов и IP→AS)
  address inet NOT NULL, ixp_id bigint NOT NULL REFERENCES catalog.ixp,
  asn bigint NOT NULL, is_route_server boolean NOT NULL DEFAULT false,
  source_id smallint NOT NULL REFERENCES sources.data_source,
  valid tstzrange NOT NULL DEFAULT tstzrange(now(), NULL),
  EXCLUDE USING gist (address inet_ops WITH =, ixp_id WITH =, valid WITH &&)
);
CREATE INDEX ON catalog.ixp_lan_prefix USING gist (prefix inet_ops);
```

`EXCLUDE` в `ixp_lan_*` использует встроенный GiST `inet_ops` для `inet`/`cidr` и `btree_gist` только для `ixp_id bigint` и диапазона `valid` — запрет `btree_gist` по `inet`/`cidr` (S5-26) не нарушен: адрес и префикс сравниваются классом `inet_ops` ядра PG.

Источники полей IX-F `[V]`: `vlan[].ipv4/ipv6.prefix` → `ixp_lan_prefix`; `connection_list[].vlan_list[].ipv4/ipv6.address` → `asnum` → `ixp_lan_member`; route server — `services[].type = ixrouteserver` → `is_route_server`. Ростер IXP для PeeringDB (`ixpfx`, `netixlan`) — после grant: те же таблицы, другой `source_id` (FR-1).

Остальные таблицы схемы:

| Таблица | Назначение, ключевые поля | Примечание |
|---|---|---|
| `facility` | `facility_id`, `name`, `city_id`, `geom Point`, `geo_precision`, `source_id`, `source_set smallint[] NOT NULL`, `external ids` | Заполняется по `display_scope` источника; PeeringDB — после grant; M:N с `ixp` через `ixp_facility` |
| `cable` | `cable_id` (slug), `name`, `rfs_year`, `owners text[]`, `geom MultiLineString`, `geom_display`, `valid_until`, `source_id` | Только по лицензии; `geometry_kind` в ответах — `cable_candidate`, потолок confidence Low. Таблица создаётся миграцией всегда, но заполняется только при C-04 = A |
| `landing_point` | `landing_point_id`, `name`, `geom Point`, `city_id`, `match_method`, `match_score`, `status` ∈ {`matched`,`review`,`unmatched`} | Двухшаговое сопоставление «landing → город (GeoNames)» из `stage2/data.md` §3.3.3: score ≥ 0,75 принимается, 0,5–0,75 — `review`, ниже — `unmatched` `[E]` |
| `cable_landing` | `(cable_id, landing_point_id)`, `is_tbd` | Связка M:N |
| `external_id` | `(entity_type, entity_id, system, external_key)` | В MVP пустая (DATA-4); кластеризация организаций — Phase 2 |
| `entity_claim` | `(entity_type, entity_id, attribute, value jsonb, source_id, run_id, valid_from, valid_to, confidence)` | В MVP пустая; только для реально конфликтующих атрибутов |
| `*_hist` (`ixp_hist`, `facility_hist`, `city_hist`) | SCD2: копия строки + `valid_from`, `valid_to`, `row_hash` | Пишется при изменении `row_hash` в ingest; текущая таблица хранит последнюю версию |

*Реализация (шаг 1, 2026-12-17), миграция 0009:* `catalog.country` — код, имя, `name_ru`, `geonameid`, континент; `geom_display` нет: границы на карте даёт подложка, страна появится со слоем стран. `catalog.city` — как в эскизе, но вместо `geo_source` — `dataset_version_id` (версия GeoNames), `population bigint`. Тиры: `c5000` — города из `cities5000.zip`, `c1000`/`c500` — остальные из `cities1000/500.zip` (70 тыс., 102 тыс., 65 тыс. на выгрузке 2026-12-16). `name_ru` — предпочтительное русское имя без разговорных и исторических (у 33,7 тыс. городов `c5000`). Индексы поиска — частичные (`tier = 'c5000'`): B-tree `lower(...) text_pattern_ops` и GIN `gin_trgm_ops` по `name`, `asciiname`, `name_ru`. Части городов (`PPLX`) и исторические, заброшенные, разрушенные поселения (`PPLH`, `PPLQ`, `PPLW`) в каталоге есть, но в поиск и слой карты не идут.

### 7.1. Слой OSM: `osm_telecom_object` (S6-02)

Минимальный слой A задан заранее: класс PMTiles `open-osm-*` — OSM `telecom=data_center` (≈ 4,9 тыс.) и станции высадки кабелей (≈ 62), **ODbL**, `display_scope` = {`per_object`, `bulk`}, подпись «OSM, неполно», с 1a при любом исходе G0-6/G0-9 (≈ 0,25–0,5 ИМ).

```sql
CREATE TABLE catalog.osm_telecom_object (       -- отдельная таблица: слияния с facility нет
  osm_type      text   NOT NULL CHECK (osm_type IN ('node','way','relation')),
  osm_id        bigint NOT NULL,
  kind          text   NOT NULL CHECK (kind IN ('data_center','cable_landing_station')),
  name          text,
  geom          geometry(Point,4326) NOT NULL,   -- центроид для way/relation
  geo_precision text   NOT NULL DEFAULT 'point', geo_source smallint NOT NULL,
  source_id     smallint NOT NULL REFERENCES sources.data_source,    -- 'osm_telecom', профиль ODbL
  dataset_version_id bigint NOT NULL REFERENCES sources.dataset_version,
  PRIMARY KEY (osm_type, osm_id)
);
CREATE INDEX ON catalog.osm_telecom_object USING gist (geom);
```

*Реализация (шаг 1, 2026-12-17), миграция 0011:* как в эскизе, но вместо `source_id` и `geo_source` — `dataset_version_id` (версия выборки `osm@<момент данных OSM>`, без FK — чужая схема); добавлен `operator` для подсказки на карте. Точка — узел или `center` way/relation из ответа Overpass (`out center`). Выборка подменяет таблицу целиком в одной транзакции (`replace_osm_telecom`). Выборка 2026-12-16: 4 935 ЦОД и 62 станции высадки. Класс тайлов `open-osm` (source-layer `telecom`: `kind`, `name`, `operator`; id = `osm_id`·10 + тип).

**Collective database:** объекты OSM **не сливаются** с PeeringDB, TeleGeography и IX-F — ни в таблицах (`facility`, `landing_point`), ни в тайлах (отдельный класс `open-osm-*`), ни в `source_set` других значений. Share-alike действует только на выборку OSM; она или способ её получения публикуются на странице «Источники» `[S]`. Обязательства ODbL подтверждает юрист в SP-01 (11.2 №41, условие №43).

**Подводные кабели (решение владельца 2026-12-20), миграция 0013:** вместо эскиза `cable` / `landing_point` под TeleGeography — `catalog.cable` (`cable_id` — латинский slug, `feature_id` — целый id в тайлах, `status`, `rfs_year`, `length_km`, `owners`, `source_urls`, `geom` MultiLineString) и `catalog.cable_landing` (точка по порядку, город GeoNames). Каталог подменяется целиком из файлов пакета (`netscope ingest cables`; воркер проверяет версию при старте). Миграция 0014 — `landings_confirmed`: подтверждены ли города высадки.

### 7.2. Позиция IXP в MVP (до grant PeeringDB; T-06-09)

*Реализация (шаг 1, 2026-12-17), миграция 0010:* `catalog.ixp` с ключом `ixf_id` (глобальный ключ IX-F; суррогатного `ixp_id` нет), `export_key` (запись allowlist), `member_count`, `unmatched_cities`, `dataset_version_id` (версия экспорта) вместо `source_id`/`source_set`; `city_id` — geonameid без FK (каталог городов подменяется `TRUNCATE`). `ixp_lan_prefix` и `ixp_lan_member` — снимок последней загрузки экспорта: ключи `(prefix, ixf_id)` и `(address, ixf_id)`, без интервалов `valid` — история членства появится вместе с потребностью в ней (шаг 3: hop'ы). Сопоставление города: точное имя или `asciiname`, затем «имя начинается с названия площадки и пробела» («Frankfurt» → «Frankfurt am Main»), крупнее — выше; страна — у площадки, иначе у IXP.

Цепочка позиции `catalog.ixp` в MVP: `ixp_list[].switch[].city` из IX-F → сопоставление с `catalog.city` (GeoNames `cities500`/`cities1000`, имя + страна) → `geom` = точки найденных городов, `geo_precision = 'metro'`, `geo_source` = GeoNames. IXP без сопоставления остаются **без геометрии** и попадают в отчёт ingest. `source_set` позиции IXP = {`ixf:<ixp>`, GeoNames}; то же правило для `facility`. Nominatim для позиций IXP, facility и любых публичных значений не используется (`search.geocode_cache`, 11.3). Значения `catalog.ixp` входят в тест реестра (раздел 20 п. 1).

**VIEW `catalog.network_connection`.** Объединённое представление связей; слой — явная колонка, геометрии нет:

```sql
CREATE VIEW catalog.network_connection AS
  SELECT 'logical'  AS layer, a.asn_a::text AS end_a, a.asn_b::text AS end_b,
         'observed_adjacency' AS evidence, 'routing.as_adjacency' AS origin
  FROM routing.as_adjacency a WHERE upper_inf(a.valid)
  UNION ALL
  SELECT 'ixp_lan', m.asn::text, m.ixp_id::text, 'ixp_membership', 'catalog.ixp_lan_member'
  FROM catalog.ixp_lan_member m WHERE upper_inf(m.valid)
  UNION ALL
  SELECT 'cable', cl.cable_id::text, cl.landing_point_id::text, 'cable_landing', 'catalog.cable_landing'
  FROM catalog.cable_landing cl;
```

Географическая дуга связи — только через общий IXP или facility: `link_geo_hint` с `geometry_kind = schematic`, `evidence` ∈ {`shared_ixp`, `shared_facility`}, confidence ≤ Low (FR-4, IR-4). Это **Phase 2**: материализованное представление `agg_link_geo_hint` → `agg-*.pmtiles`; в MVP его нет. **Никогда** — по стране регистрации AS. `projection` — представление `compare` и в БД не хранится.

---

## 8. Маршрутизация: AS, префиксы, RIB-вид (BC3)

### 8.1. AS, организации, префиксы

```sql
-- эскиз, схема routing
CREATE TABLE routing.org_group (
  org_group_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  rir           text NOT NULL,                -- группа только внутри одного RIR
  opaque_id     text NOT NULL,                -- из extended delegated stats
  name          text NOT NULL,
  name_source   text NOT NULL CHECK (name_source IN ('iptoasn','rdap')),   -- до SP-01 всегда 'iptoasn'
  source_set    smallint[] NOT NULL,          -- без PeeringDB и CAIDA до grant
  dataset_version_id bigint NOT NULL REFERENCES sources.dataset_version,
  UNIQUE (rir, opaque_id)
);

CREATE TABLE routing.autonomous_system (
  asn           bigint PRIMARY KEY,
  as_name       text,                         -- iptoasn
  as_name_source smallint NOT NULL REFERENCES sources.data_source,
  registration_cc char(2),                    -- справочно; НЕ якорь на карте (IR-4)
  org_group_id  bigint REFERENCES routing.org_group,
  transit_degree int,
  is_stub       boolean NOT NULL DEFAULT false,  -- stub-AS: признак для ворот 5 TargetPolicy (S6-20, 11 §4.10); пересчёт при публикации топологического набора
  first_seen    date, last_seen date,
  first_run_id  bigint, last_run_id bigint
);

CREATE TABLE routing.ip_prefix (
  prefix_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,   -- ключ интервальных таблиц (S5-26)
  prefix cidr NOT NULL UNIQUE,
  family smallint GENERATED ALWAYS AS (family(prefix)) STORED
);
CREATE INDEX ip_prefix_gist ON routing.ip_prefix USING gist (prefix inet_ops);  -- явно!
```

- **`org_group`.** Группировка пересчитывается по каждому файлу RIR, потому что opaque-id не обязан сохраняться между версиями `[S]` (D-28; 11.2 №18). Поэтому `org_group` — текущее состояние (пересчитывается целиком в транзакции), а не история; `org_group_id` — суррогат, не стабильный между пересчётами и в публичные URL не выносится. Имя группы — из RDAP после SP-01, до того — имя AS из iptoasn (FR-14).
- **`ip_prefix`** — реестр ≈ 1,3 млн префиксов (1,05 млн IPv4 + 0,24 млн IPv6, APNIC янв. 2026 `[V]`). Суррогатный `prefix_id` нужен, чтобы `EXCLUDE` интервальных таблиц шёл по `bigint`, а не по `cidr` (S5-26).
- **`is_stub`** — признак «похожий на абонентский» для ворот 5 TargetPolicy (S6-20): origin AS — stub по `as_adjacency` (определение — [11](11-security.md) §4.10), и префикс вне инфраструктурных диапазонов (LAN IXP из IX-F, курируемые цели, E3 — если SP-01 разрешит) → 403 `POLICY_DENIED`. Два индексных запроса: `autonomous_system` по `asn` и `ixp_lan_prefix`/`target_policy_range` по GiST; PTR не используется (DNS в синхронном приёме нет, S5-19).

### 8.2. `prefix_origin`: интервалы origin (history, 8 ч)

```sql
CREATE TABLE routing.prefix_origin (
  prefix_id     bigint NOT NULL REFERENCES routing.ip_prefix,   -- суррогат: EXCLUDE по bigint, не по cidr (S5-26)
  origin_asn    bigint NOT NULL,
  valid         tstzrange NOT NULL,          -- открытый интервал [first_seen, NULL) = «сейчас»; разрешение 8 ч (S5-60)
  n_collectors  smallint, n_peers int,       -- на момент последнего изменения
  source_id     smallint NOT NULL REFERENCES sources.data_source,   -- 'netscope_rib'
  open_run_id   bigint NOT NULL, close_run_id bigint,
  EXCLUDE USING gist (prefix_id WITH =, origin_asn WITH =, valid WITH &&)   -- btree_gist: bigint и tstzrange
);
CREATE INDEX prefix_origin_cur ON routing.prefix_origin (prefix_id) WHERE upper_inf(valid);
CREATE INDEX ON routing.prefix_origin (origin_asn) WHERE upper_inf(valid);
```

- **Реализовано 2026-12-16 (миграция 0006):** вместо `open_run_id`/`close_run_id` — `open_version`/`close_version` (`sources.dataset_version`), как у `as_adjacency`: журнала `ingest_run` пока нет. Дифф пишет `routing` в конце сборки версии RIB-вида (`refresh_prefix_origin`), момент интервала — последний дамп версии; на 60 сессиях — 1,51 млн пар, ≈ 3 мин. Догрузка по текущей версии — `netscope ingest build-origins`.
- **Владение (S5-34).** Таблица принадлежит BC3 (её пишет диф ingest). BC7 владеет `watchlist`, `path_epoch` и логикой диффа и читает интервалы через интерфейс BC3.
- **Тип `tstzrange`, а не `daterange` (S5-60, утверждено):** разрешение `prefix_origin` — 8 ч (набор путей, D-12, FR-11), сутки его не передают. Для `as_adjacency` (24 ч) — `daterange`.
- **`btree_gist` — только по `prefix_id bigint` и `tstzrange` (S5-26).** Запрет по `inet`/`cidr` сохраняется (блокер `pg_upgrade` `[V]`); расширение входит в кастомный образ PG ([10](10-infrastructure-devops.md)).
- **Диф-запись (уточнение Stage 5).** Каждые ≤ 8 ч `worker-ingest` сравнивает множество (префикс, origin) нового RIB-вида с открытыми интервалами и пишет только разницу: новые — `INSERT`, исчезнувшие — закрытие интервала. Неизменные строки не трогаются. Ожидаемо ≈ 3–8 тыс. изменений в сутки `[E]` (`stage2/data.md` §3.2) против 1,3 млн строк при «продлении» каждой строки. Закрытые интервалы — побочный результат диффа; в MVP это logged текущее состояние (ворота «цель в RIB», IP→AS, карточки, граф), история как продукт — Phase 2 (S6-40).
- **Прирост:** 1,3 млн + 1,1–2,9 млн/год → за 5 лет ≈ 7–16 млн строк × ≈ 150 Б ≈ 1–2,5 ГБ `[E]` (`stage2/data.md` §3.6.3).
- **LPM по `prefix_origin` — основной путь для «цель в RIB» и IP→AS hop'ов (S5-62).** `SELECT … FROM routing.ip_prefix p JOIN routing.prefix_origin o USING (prefix_id) WHERE p.prefix >>= $ip AND upper_inf(o.valid) ORDER BY masklen(p.prefix) DESC LIMIT 1` (GiST `inet_ops` по `ip_prefix`). `RibView.in_rib` и `TargetPolicy` («цель в RIB») берут данные отсюда, а не из UNLOGGED RIB-вида, поэтому измерения и разметка hop'ов работают при `DATA_REBUILDING`. `rib_prefix_v{N}` остаётся LPM внутри RIB-вида при запросах путей к B. **Fail-closed:** если последний успешный диф `prefix_origin` старше 24 ч (по `ingest_run.finished_at`), ворота отказывают, API отвечает 503 `DATA_REBUILDING` ([07](07-api-design.md)).

### 8.3. `vantage_peer`, `rib_version`, указатель версии

```sql
CREATE TABLE routing.vantage_peer (
  peer_id        smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,   -- ≤ 32 767 `[E]`
  collector      text   NOT NULL,                 -- 'rrc00', 'route-views2', ...
  peer_asn       bigint NOT NULL,
  peer_ip        inet   NOT NULL,
  afi            smallint NOT NULL CHECK (afi IN (4,6)),
  full_feed      boolean NOT NULL,
  feed_set       text NOT NULL CHECK (feed_set IN ('path','topology')),   -- набор путей / топологический
  peer_country   char(2),                         -- по коллектору или гео peer_ip (FR-6)
  active         boolean NOT NULL DEFAULT true,
  first_seen     timestamptz NOT NULL, last_seen timestamptz NOT NULL,
  UNIQUE (collector, peer_ip)
);

CREATE TABLE routing.rib_version (
  dataset_version_id bigint PRIMARY KEY REFERENCES sources.dataset_version,   -- «is a»
  table_suffix   int    NOT NULL UNIQUE,          -- N в rib_view_v{N}
  status         text   NOT NULL CHECK (status IN ('building','published','lost','dropped')),   -- S5-62
  row_count      bigint, peer_count int, prefix_count int, path_count int,
  checksum       bytea,
  collector_dump_times jsonb,                     -- время дампа по коллектору
  published_at   timestamptz
);

CREATE UNLOGGED TABLE routing.current_rib_version (   -- singleton рядом с таблицами RIB-вида: делит их судьбу
  singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
  dataset_version_id bigint NOT NULL, table_suffix int NOT NULL, switched_at timestamptz NOT NULL
);
```

- Номер версии `N` = `rib_version.table_suffix` (≠ `dataset_version_id`, чтобы имена таблиц были короткими и без пробелов в нумерации).
- **Указатель `current_rib_version` — UNLOGGED-singleton (S5-62, утверждено).** После краха или restore он очищается вместе с таблицами RIB-вида, и API без дополнительных проверок отвечает `DATA_REBUILDING`. Логируемый указатель после краха указывал бы на очищенные таблицы, и маршруты вернули бы пустой результат.
- **Реестр `rib_version` (logged)** хранит историю и статусы: `building` → `published` → `dropped` (таблицы удалены штатно) или `lost` (данные пропали).
- **Процедура сверки.** При старте `worker-ingest` и затем раз в 10 мин: (а) версия `published`, у которой нет данных (нет строки указателя или таблицы пусты) → `lost` + задача пересборки из MRT-кеша; (б) незавершённая сборка (`building`, нет живой задачи) — таблицы удаляются, статус `dropped`. Runbook restore — [10](10-infrastructure-devops.md) (замечание №4).
- **Что работает при `DATA_REBUILDING`.** «Цель в RIB» (TargetPolicy) и IP→AS hop'ов берутся из logged `prefix_origin` (открытые интервалы последнего снимка, 8.2), а не из UNLOGGED RIB-вида, поэтому измерения продолжаются. Если `prefix_origin` старше 24 ч — fail-closed, 503 `DATA_REBUILDING`.
- `/readyz` проверяет только БД (FR-13, R2-4); `/health/data` — свежесть и наличие версии.

### 8.4. RIB-вид версии N (D-26)

Таблицы, а не партиции: PG 18 запрещает UNLOGGED для секционированных таблиц `[V]` (проверено по документации PG 18: «Disallow unlogged partitioned tables»; `ALTER TABLE … SET UNLOGGED` для секционированных не поддерживается). Создаются **кодом ingest**, не Alembic (раздел 17).

```sql
-- шаблон; N = rib_version.table_suffix; создаёт worker-ingest
CREATE UNLOGGED TABLE routing.as_path_v{N} (
  path_id int PRIMARY KEY,
  asns    int[] NOT NULL,              -- AS_SEQUENCE с prepending; route server'ы и спецASN удалены (08 §5.3); int[] — S5-08
  as_set  int[]                        -- члены AS_SET (08 §5.3); NULL — AS_SET в пути нет
);
CREATE UNLOGGED TABLE routing.rib_view_v{N} (
  peer_id       smallint    NOT NULL,   -- routing.vantage_peer
  prefix        cidr        NOT NULL,
  path_id       int         NOT NULL,   -- as_path_v{N}
  originated_at timestamptz,
  flags         smallint                -- биты — ниже
);
CREATE UNLOGGED TABLE routing.rib_prefix_v{N} (prefix cidr NOT NULL);

-- индексы строятся ПОСЛЕ COPY (шаг 2 публикации)
CREATE INDEX ON routing.rib_view_v{N} (prefix, peer_id);                  -- пути к B по набору peer'ов
CREATE INDEX ON routing.rib_prefix_v{N} USING gist (prefix inet_ops);     -- LPM; inet_ops явно
```

- **`asns int[]` подтверждён (S5-08, принято).** Тип `int[]` остаётся: так экономится память data-VM (≈ +0,3–0,4 ГБ на версию при `bigint[]`, S5-68). Санитизация (D-12) дополнена **фильтром нераспределённых IANA ASN** (bogon ASN по реестру IANA AS Numbers); реестр обновляется вместе со справочниками и закрепляется в `data_release.source_versions` (5.4). На 2026-12-15 старший распределённый RIR-диапазон — 403357–404380, все ASN ≥ 2³¹ нераспределены или private `[V]`. Переход на `bigint[]` — условие пересмотра №39.
- **`flags` (T-06-01).** Бит 0 — `prepending_removed`, бит 1 — `as_set_present`, бит 2 — `rs_removed`, бит 3 — `poisoning_suspect`, бит 4 — `leak_suspect` (08 §5.3); остальные биты зарезервированы. В API это `flags` конверта `PathObservation` (`flow_stable` относится к измерениям). Колонка `as_set` хранит члены AS_SET; признак «AS_SET есть» — бит 1.
- **Загрузка:** файл `COPY` предварительно отсортирован по `(prefix, peer_id)` — локальность чтений, меньше случайного I/O для индекса `(prefix, peer_id)` `[E]`.
- **Размер (пересчёт, T-06-08).** 76,4 млн строк = 60 × 1,094 млн (IPv4) + 40 × 0,270 млн (IPv6). Строка с учётом ItemId 4 Б и ширины адреса: IPv4 — кортеж ≈ 56 Б + 4 ≈ 60 Б; IPv6 — ≈ 72 + 4 ≈ 76 Б; средневзвешенно (65,6 млн IPv4 + 10,8 млн IPv6) ≈ 62 Б → куча ≈ 4,7–4,8 ГБ (вместо 4,3). Btree `(prefix, peer_id)` ≈ 36 Б на запись → ≈ 2,8 ГБ; `rib_prefix` + GiST и `as_path` — остальное. Итого ≈ 7,5–8,5 ГБ на версию `[E]`, две версии ≈ 15–17 ГБ — учитывать в диске data-VM ([10](10-infrastructure-devops.md)). Порог предупреждения 9 ГБ и предел 10 ГБ не меняются; окончательный замер — SP-03.
- **Критерии G0-10 — единственный текст в ADF §7.1** (S6-09; см. [12](12-mvp-roadmap.md)): ≤ 10 ГБ на версию (предупреждение 9); сборка ≤ 30 мин (цель 25); p95 БД-части логического маршрута ≤ 50 мс в окне сборки (две версии одновременно, нагрузка по профилю SP-04, стенд — prod-хосты AX42); p95 `GET /v1/routes` ≤ 500 мс при S-burst+ingest (200 RPS на origin). Здесь собственной редакции нет. Меряет критерий SP-03; RAM data-VM подтверждается в SP-11.
- **«Сборка» (S6-26)** — от начала скачивания набора путей до смены UNLOGGED-указателя. Порог 30 мин, цель и предупреждение 25 мин; бюджет `[E]`: скачивание ≤ 5, разбор + `COPY` конвейером ≤ 13, индексы ≤ 5 мин (`max_parallel_maintenance_workers ≤ 2`), `ANALYZE` + валидация + указатель ≤ 2 мин. RTO (раздел 18) использует то же определение.
- **Лестница отступления (D-26), если G0-10 не пройден (S5-68):** (0) настройка `shared_buffers` и окна сборки вне пика; (1) 40–60 сессий; (2) гранулярность (peer, origin AS) + исключения для префиксов с расходящимися путями и `n_alt_paths`; (3) горячий индекс в памяти. Ветка «data-VM следующего класса с 32 ГБ» (≈ +$30–60/мес `[E]`, цена `[U]`, условие №38) при 64 ГБ AX42 не нужна и остаётся только в ветке «всё на DO» (№16, S6-01). Схема таблиц не меняется, меняется содержимое `rib_view_v{N}`.
- **Публикация** (D-26, S5-69): `COPY` → индексы → **`ANALYZE`** по всем таблицам версии (шаг публикации D-26) → валидация (объём относительно предыдущей версии, число peer'ов, checksum, **0 ASN ≥ 2³¹ в `as_path_v{N}`**, `as_set`; иначе версия отклоняется — замечание 1) → в одной транзакции `UPDATE current_rib_version` + `rib_version.status = 'published'` + `INSERT sources.data_release` (5.4) → `NOTIFY`. Предыдущая версия живёт, пока на неё есть закреплённые запросы (≥ 10 мин `[E]`), затем `DROP TABLE` (`rib_version.status = 'dropped'`).
- **Запросы:** `api` фиксирует `dataset_version` на время запроса; читает `rib_view_v{N}` для pfx(B) по нужным peer'ам; `JOIN as_path_v{N}`. Имя таблицы подставляется приложением из указателя (не из пользовательского ввода), SQL строится через `psycopg.sql.Identifier`.
- **Права:** `worker-ingest` создаёт таблицы; `ALTER DEFAULT PRIVILEGES FOR ROLE ns_ingest IN SCHEMA routing GRANT SELECT ON TABLES TO ns_api` даёт `api` чтение новых версий без отдельных grant'ов (раздел 16).

### 8.5. `as_adjacency`, `as_rel`, `rpki_vrp`

```sql
CREATE TABLE routing.as_adjacency (
  asn_a bigint NOT NULL, asn_b bigint NOT NULL, CHECK (asn_a < asn_b),   -- каноническая пара
  valid        daterange NOT NULL,                  -- разрешение 24 ч (топологический набор, раз в сутки; S5-60)
  n_collectors smallint NOT NULL, n_peers int NOT NULL,
  first_seen date NOT NULL, last_seen date NOT NULL,
  position_stats jsonb NOT NULL,                    -- left/right: с какой стороны от vantage стоит asn_a; состав — 08
  open_run_id bigint, close_run_id bigint,
  EXCLUDE USING gist (asn_a WITH =, asn_b WITH =, valid WITH &&)   -- btree_gist по bigint и daterange (S5-26); PK нет
) WITH (fillfactor = 85);
CREATE INDEX ON routing.as_adjacency (asn_a) WHERE upper_inf(valid);
CREATE INDEX ON routing.as_adjacency (asn_b) WHERE upper_inf(valid);

CREATE TABLE routing.as_rel (                       -- Phase 2; в MVP создаётся пустой
  asn_a bigint NOT NULL, asn_b bigint NOT NULL, CHECK (asn_a < asn_b),
  rel_type text NOT NULL CHECK (rel_type IN ('p2p','a_provider_of_b','b_provider_of_a','s2s','unknown')),
  algorithm_version text NOT NULL, confidence real NOT NULL,
  valid daterange NOT NULL,
  EXCLUDE USING gist (asn_a WITH =, asn_b WITH =, algorithm_version WITH =, valid WITH &&)
);

CREATE TABLE routing.rpki_vrp (                     -- S5-63: текущий суточный снимок по каждому TAL
  prefix cidr NOT NULL, max_length smallint NOT NULL, asn bigint NOT NULL,
  tal text NOT NULL CHECK (tal IN ('afrinic','apnic','arin','lacnic','ripe')),   -- 5 TAL; license_profile на каждый TAL
  source_date date NOT NULL,                        -- дата снимка в архиве RIPE NCC: «ROV по снимку VRP на дату D»
  snapshot_slot text NOT NULL CHECK (snapshot_slot IN ('current','previous')),   -- хранятся текущий и предыдущий снимки
  source_id smallint NOT NULL REFERENCES sources.data_source,
  dataset_version_id bigint NOT NULL REFERENCES sources.dataset_version
);
CREATE INDEX ON routing.rpki_vrp USING gist (prefix inet_ops) WHERE snapshot_slot = 'current';
```

- **Санитизация до записи** (D-12, ROUTING-5, DATA-7, S5-08): `as_adjacency` не получает пары с AS_SET, private и спецASN IANA, **нераспределёнными IANA ASN (bogon-фильтр по реестру IANA AS Numbers)**, AS_TRANS, route server'ами IX-F; prepending сведён к одному вхождению. Это условие качества графа, а не оптимизация. Тот же фильтр применяется к `as_path_v{N}` (8.4).
- Строки `as_adjacency` с открытым интервалом обновляются раз в сутки (`last_seen`, `n_peers`, `position_stats`): ≈ 0,6 млн строк × 1 раз/сутки `[E]`. `fillfactor = 85` и отсутствие индексации обновляемых колонок позволяют HOP-обновления без раздувания индексов; автовакуум этой таблицы настраивается агрессивнее (параметры — [10](10-infrastructure-devops.md)). Динамика `n_peers` по суткам **не** хранится — только интервал существования связи (история разрешением 24 ч, ADF §3.4).
- **Граф AS** (D-07, S5-69): `SELECT asn_a, asn_b, n_peers FROM routing.as_adjacency WHERE upper_inf(valid)` → граф AS в памяти каждого процесса `api` — rustworkx (≈ 20–80 МБ `[E]`) или компактный CSR на массивах (≈ 6–25 МБ); выбор по RSS в SP-03 (PoC-3). `graph_version` = `dataset_version_id` топологического набора и входит в `data_release` (5.4); граф перезагружается **только при смене `graph_version`**. Бюджет ≤ 300 МБ на процесс, p95 ≤ 100 мс (условие №22).
- **`rpki_vrp` (S5-63, S5-31).** Роли `rpki-rp` в MVP нет. `worker-ingest` раз в сутки через egress-proxy скачивает снимок VRP всех 5 TAL из архива RIPE NCC (`ftp.ripe.net/rpki/<tal>.tal/YYYY/MM/DD/roas.csv.xz` или `output.json.xz`, проверка `.sha256` `[V]`) и записывает в `routing.rpki_vrp`; в таблице — текущий (`current`) и предыдущий (`previous`) снимки, смена слота — в одной транзакции (старый `previous` удаляется). ROV в API показывается «по снимку VRP на дату D» (`source_date`). Объём — порядка 10⁶ строк на снимок `[E]`. Условия архива и применимость ARIN RPA — SP-01 `[U]`. API-выгрузка VRP — только после заключения юриста (ADF §6.1). Ветка (условие №36) — Routinator только по RRDP через egress-proxy: схема `rpki_vrp` не меняется.

### 8.6. Что переживает `DATA_REBUILDING` (ответ на 07 №11, FR-13)

| Данные | Хранилище | Пока нет RIB-вида |
|---|---|---|
| Origin префикса (текущие интервалы), история origin, MOAS | `prefix_origin` (logged) | **Доступно** |
| Разрешение IP→префикс→AS, «цель в RIB» (`RibView.in_rib`, TargetPolicy), IP→AS hop'ов | `ip_prefix` + `prefix_origin` (открытые интервалы), S5-62 | **Доступно**; если `prefix_origin` старше 24 ч — fail-closed, 503 `DATA_REBUILDING` |
| AS: имя, группа, соседи, `position_stats`, транзитная степень | `autonomous_system`, `as_adjacency`, `org_group` | **Доступно**; граф AS в памяти процессов `api` продолжает работать (перезагрузка только при смене `graph_version`) |
| ROV-статус | `rpki_vrp` (по снимку на дату D) | **Доступно** |
| IXP, метки, IX-F | `catalog` | **Доступно** |
| Видимость префикса (`peers_seen`), `n_alt_paths`, любые AS-пути, `logical_observed` | RIB-вид | **Недоступно**: `null` + `reason_code: DATA_REBUILDING` |

Решено в ревизии 4 (S5-62): «цель в RIB» и IP→AS hop'ов берутся из `prefix_origin`, а не из RIB-вида, поэтому измерения работают при `DATA_REBUILDING`; формулировки ответов — [07](07-api-design.md) и [08](08-network-routing-engine.md).

---

## 9. Измерения (BC4, фаза 1b)

### 9.1. `measurement`, события, провайдер

```sql
-- эскиз, схема measurements
CREATE TABLE measurements.provider_account (
  provider_account_id smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  provider text NOT NULL CHECK (provider IN ('globalping','atlas')),
  environment text NOT NULL CHECK (environment IN ('prod','staging')),   -- Phase 2: + 'byo'
  label text NOT NULL, status text NOT NULL, hourly_limit int            -- ключи API в PG НЕ хранятся
);

CREATE TABLE measurements.measurement (
  measurement_id    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  public_id         bytea  NOT NULL UNIQUE CHECK (octet_length(public_id) = 16),
  user_id           bigint REFERENCES identity.app_user,   -- NULL после ≤ 12 мес. [E] или при удалении аккаунта (S5-74)
  provider          text   NOT NULL,
  provider_account_id smallint REFERENCES measurements.provider_account,
  provider_measurement_id text,               -- в Atlas — nonce; в Globalping метки нет `[V]`
  target_ip         inet   NOT NULL,          -- IP-литерал (D-11)
  target_asn        bigint,
  preset            text   NOT NULL,          -- MTR, packets 5–10
  probe_selector_hash bytea NOT NULL,
  vantage_point     jsonb  NOT NULL,          -- без probe_id: level L0–L5, position_basis, location, asn, network, tags
  status            text   NOT NULL CHECK (status IN ('queued','running','partial','finished','failed','expired','rejected')),
  reason_code       text,
  credits_cost      int,
  consent_id        bigint,                   -- identity.consent_record (согласие «виден другим»)
  requested_at      timestamptz NOT NULL DEFAULT now(),
  started_at timestamptz, finished_at timestamptz,
  dataset_version_id bigint REFERENCES sources.dataset_version,   -- версия RIB-вида, по которой нормализовано
  release_id        bigint REFERENCES sources.data_release,       -- выпуск данных (5.4); IP→AS — по prefix_origin (S5-62)
  summary           jsonb,                    -- бессрочно, БЕЗ user_id и иных идентификаторов аккаунта (см. 9.4)
  source_set        smallint[],
  hidden_at         timestamptz               -- opt-out, «hide»
);
CREATE INDEX ON measurements.measurement (user_id, requested_at DESC) WHERE user_id IS NOT NULL;
CREATE INDEX ON measurements.measurement (requested_at) WHERE user_id IS NOT NULL;   -- задача обнуления связи (9.4)
CREATE INDEX ON measurements.measurement (target_ip, preset, probe_selector_hash, finished_at DESC)
  WHERE status = 'finished';                  -- кеш результата: точный IP + пресет + селектор (TTL 15–60 мин)
CREATE INDEX ON measurements.measurement (status, requested_at) WHERE status IN ('queued','running','partial');

CREATE TABLE measurements.measurement_event (
  event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  measurement_id bigint NOT NULL REFERENCES measurements.measurement,
  at timestamptz NOT NULL DEFAULT now(), kind text NOT NULL, payload jsonb
);
CREATE INDEX ON measurements.measurement_event (measurement_id, event_id);
```

- Запрос приёма (D-04): резерв квоты, запись `measurement` и defer задачи — **одна транзакция** psycopg → 202. Соединение psycopg из пула передаётся в procrastinate напрямую (ADF R5); совместимость с `SET LOCAL ROLE` — FR-8, 11.2 №27, SP-03.
- `measurement_event` + `NOTIFY` → SSE или polling; один listener на процесс (D-04).
- Кеш результата: ключ — точный IP + пресет + селектор probes; старше 30 мин — с возрастом; для opt-out не отдаётся (проверка при выдаче — по `opt_out`, не по сохранённому результату).
- `public_id` — 16 байт из CSPRNG (`msr_…` в API); `measurement_id` наружу не выдаётся. В измерении измеренного маршрута `route_id` = `m.<measurement_id>.<result_index>` (S5-47; публичный вид `measurement_id` строит API).
- **Связь «пользователь — измерение» (S5-74).** `measurement.user_id` и ссылки `credit_ledger` на пользователя хранятся ≤ 12 мес. `[E]` после измерения; затем её обнуляет задача очереди `compute` (9.4). Удаление аккаунта обнуляет связь сразу; скрытые измерения (`hidden_at`) остаются скрытыми. `GET /v1/me/measurements` работает в пределах срока связи ([07](07-api-design.md)).

### 9.2. `measurement_hop`, `measurement_raw`

Измерение — MTR до 3 probes; каждая probe даёт цепочку hop'ов. Расчёт `[E]`: ≈ 0,3 млн измерений за 90 дней × 3 probes × ≈ 11 hop'ов ≈ 10⁷ строк (FR-10) — совпадает с ADF. **0,3 млн — верхняя граница хранения, а не прогноз;** ожидается ≈ 13,5–27 тыс. измерений за 90 дней (S5-69), то есть ≈ 0,5–0,9 млн hop-строк; секционирование и retention рассчитаны на верхнюю границу.

```sql
CREATE TABLE measurements.measurement_hop (
  measurement_id bigint   NOT NULL,
  result_index   smallint NOT NULL,           -- номер результата (probe) в измерении; 0..2
  hop_idx        smallint NOT NULL,
  created_at     timestamptz NOT NULL,        -- = measurement.requested_at; ключ секции
  ip             inet,
  asn            bigint,
  ip_asn_source  text CHECK (ip_asn_source IN ('ixf','rib','iptoasn','pdb')),   -- 'pdb' — только после grant
  basis          text[],                      -- например 'UNCONFIRMED_HOP_AS' (флаг, не reason_code)
  ixp_id         bigint,                      -- метка «адрес из LAN IXP X»
  rtt_min real, rtt_avg real, rtt_max real, loss real,
  rdns           text,                        -- сырой PTR
  dbip_country  char(2),                      -- страна DB-IP: пишется при нормализации, закреплена на версии момента завершения
  dbip_dataset_version_id bigint,             -- версия ip_geo_dbip (10.3), по которой взята страна
  source_set     smallint[] NOT NULL,         -- включает DB-IP, если dbip_country заполнена
  PRIMARY KEY (measurement_id, result_index, hop_idx, created_at)   -- ключ hop'а — S5-61
) PARTITION BY RANGE (created_at);

CREATE TABLE measurements.measurement_raw (
  measurement_id bigint NOT NULL, created_at timestamptz NOT NULL, raw jsonb NOT NULL,
  PRIMARY KEY (measurement_id, created_at)
) PARTITION BY RANGE (created_at);
```

**Страна DB-IP (T-06-04).** `dbip_country` пишется при нормализации и закрепляется на версии момента завершения измерения (5.2), как IP→AS. При чтении по текущей `ip_geo_dbip` страна **не вычисляется**: версия DB-IP меняется ежемесячно, предыдущая хранится один цикл (10.3), и ответ изменился бы задним числом. Snapshot хранит сериализованное значение (11.1).

Ссылка `measurement_hop.measurement_id → measurement` — без FK (секционированная дочерняя таблица, экономия на каждой вставке); целостность проверяет тест и задача очистки.

### 9.3. Секционирование `measurement_hop` (FR-10; уточнение Stage 5)

**Выбор: секции по месяцу** (`measurement_hop`, `measurement_raw`, `hop_geo`), а не агрегация. Основание:

- ≈ 10⁷ строк за 90 дней для PG немного: аргумент — не скорость запросов, а **retention без bloat**. Удаление сырья через `DROP` секции дешевле `DELETE` + vacuum по 10⁷ строк;
- hop-уровень нужен для snapshot'ов, калибровки и отладки в течение 90 дней; агрегат потерял бы его раньше, чем истечёт срок;
- триггер ADF — «> 10⁷ строк → секции по месяцу» — уже достигается за окно хранения.

Механика:

1. Секции создаёт периодическая задача procrastinate (`worker-ingest`) на два месяца вперёд; pg_partman не используется (D-06);
2. месячная секция — на верхней границе ≈ 3,3 млн hop'ов × ≈ 120 Б ≈ 0,4 ГБ + индексы `[E]` (при ожидаемой нагрузке на порядок меньше); одновременно 4–5 секций;
3. **Retention ровно 90 дней:** ежедневно пакетный `DELETE … WHERE created_at < now() - interval '90 days'` в граничной секции, `DROP` секций, целиком старше окна. Секция месяца — лишь способ дешёвой уборки; сроком управляет `DELETE`, поэтому «90 дней» не превращается в 90–120;
4. PK содержит ключ секции (`created_at`) — ограничение PG для секционированных таблиц;
5. при росте > 10× от оценки — перенос окна на недельные секции (смена шага секционирования — expand-миграция, раздел 17).

### 9.4. Что остаётся навсегда

После 90 дней `measurement_hop`, `measurement_raw` и `hop_geo` по измерению исчезают; в `measurement.summary` остаётся **бессрочная сводка** (уточнение Stage 5; состав — [07](07-api-design.md), [08](08-network-routing-engine.md) вправе расширить). **Сводка не содержит `user_id` и других идентификаторов аккаунта** (S5-74):

```json
{
  "results": [
    {"result_index": 0, "level": "L2", "vantage": {"asn": 16509, "country": "DE", "tags": ["aws-eu-central-1"]},
     "as_path": [16509, 1299, 64500], "hop_count": 11, "reached": true,
     "rtt_ms": {"min": 24.1, "med": 25.0, "max": 27.3}}
  ],
  "source_set": [3, 5, 8],
  "normalized_with": 1042
}
```

Сводка — вход для `calibration_pair` типа `path` (раздел 10.5) и для «сводки навсегда» из ADF §3.1.

**Сроки хранения (S5-74).**

| Что | Срок |
|---|---|
| Сырой `jsonb` (`measurement_raw`), `measurement_hop`, `hop_geo` | 90 дней |
| Связь «пользователь — измерение»: `measurement.user_id`, ссылки `credit_ledger` на пользователя | ≤ 12 мес. `[E]` после измерения; затем её обнуляет задача очереди `compute` (`UPDATE … SET user_id = NULL WHERE user_id IS NOT NULL AND requested_at < now() - interval '12 months'`, батчами) |
| Связь при удалении аккаунта | обнуляется сразу; скрытые измерения остаются скрытыми |
| Сводка (`measurement.summary`), `target_ip`, `target_asn` | бессрочно, без идентификаторов аккаунта |
| Аудит согласия | псевдоним HMAC; срок — по классу событий ([11](11-security.md), §9.3) |

Допустимость сроков (в том числе бессрочного `target_ip`) подтверждает юрист в SP-09 (DPIA), порядок DSAR и сроков — [11](11-security.md) Z-4.

### 9.5. Квоты, ledger, политика целей, opt-out

```sql
CREATE TABLE measurements.credit_ledger (          -- двухфазный: reserve → settle | refund
  entry_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id bigint,                                  -- обнуляется вместе с measurement.user_id (≤ 12 мес., S5-74)
  measurement_id bigint NOT NULL REFERENCES measurements.measurement,
  phase text NOT NULL CHECK (phase IN ('reserve','settle','refund')),
  mc_amount int NOT NULL,                          -- внутренняя единица квоты MC (ADF §3.2)
  provider_credits int,                            -- credits_cost провайдера (учёт бюджета, не пользователя)
  at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (measurement_id, phase)                   -- идемпотентность settle/refund
);

CREATE TABLE measurements.target_policy (          -- операторские правила TargetPolicy; режим enforce для измерений, shadow для sweep
  rule_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  rule_kind text NOT NULL CHECK (rule_kind IN ('deny_prefix','deny_asn','limit_override')),
  prefix cidr, asn bigint, mode text NOT NULL CHECK (mode IN ('enforce','shadow')),
  reason_code text NOT NULL DEFAULT 'POLICY_DENIED', note text, created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE measurements.target_policy_range (     -- реестры IANA и внутренние диапазоны; DDL передан из 11 §4.4
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  rule_kind   text NOT NULL CHECK (rule_kind IN ('deny','allow')),
  cidr        cidr NOT NULL,
  source      text NOT NULL CHECK (source IN ('iana_v4','iana_v6','netscope_internal')),
  rfc         text,
  updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX target_policy_range_gist ON measurements.target_policy_range USING gist (cidr inet_ops);

CREATE TABLE measurements.opt_out (                -- реестр отказов целей (11 §4.11)
  opt_out_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  scope text NOT NULL CHECK (scope IN ('ip','prefix','asn')),
  prefix cidr, asn bigint,
  CHECK ((scope = 'asn' AND asn IS NOT NULL AND prefix IS NULL)
      OR (scope = 'prefix' AND prefix IS NOT NULL AND asn IS NULL)
      OR (scope = 'ip' AND prefix IS NOT NULL AND asn IS NULL AND masklen(prefix) IN (32,128))),   -- для scope = 'ip' только /32 и /128
  proof jsonb, case_id text,
  verified_by text, verified_at timestamptz, expires_at timestamptz,        -- expires_at NULL — бессрочно
  status text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON measurements.opt_out USING gist (prefix inet_ops) WHERE prefix IS NOT NULL;

CREATE TABLE measurements.opt_out_request (        -- заявки POST /v1/opt-out-requests (07 §11.15)
  request_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  public_id bytea NOT NULL UNIQUE CHECK (octet_length(public_id) = 16),
  target text NOT NULL,                            -- IP, префикс или ASN в канонической форме
  contact_email text,                              -- срок хранения — с юристом (SP-09); после обработки обнуляется
  message text,
  status text NOT NULL CHECK (status IN ('new','verifying','applied','rejected')),
  case_id text, created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE measurements.target_rate_limit (      -- ЛОГИРУЕМАЯ: лимиты на цель переживают крах и восстанавливаются PITR
  key text PRIMARY KEY,                            -- 'ip:<адрес>' | 'net:<сеть /24 или /48>' | 'asn:<номер>'
  tat timestamptz NOT NULL                         -- GCRA: theoretical arrival time
);
```

- **Лимиты на цель** (S6-16, S6-21): ≤ 6/ч на IP, ≤ 30/ч на /24, на ASN — ≤ 30% часовой ёмкости (≈ 35/ч) `[E]`. Считаются тем же GCRA, что в `edge.rate_limit_gcra`, но **не в UNLOGGED**: при нештатном стопе PG или restore UNLOGGED-таблица обнуляется (fail-open), а [11](11-security.md) §8.3 требует fail-closed для запуска измерений. Атомарный `INSERT … ON CONFLICT (key) DO UPDATE` по `tat`. Запись — **только при обращении к провайдеру**, кеш-попадание лимит не расходует; ≤ ≈ 350 строк/ч; строки с `tat` в прошлом удаляет периодическая задача. /24 — единица лимита, а не ключ кеша (D-11).
- **Ворота TargetPolicy** (S6-20): после opt-out (ворота 4) — ворота 5 «похожий на абонентский» (только непроверенные пользователи): `autonomous_system.is_stub` и префикс вне инфраструктурных диапазонов (8.1). `worker-measure` повторяет ворота 1–5.
- **`opt_out`.** Для `scope = 'ip'` допустимы только `/32` и `/128` (CHECK). Изменение пишет `audit_event` и сбрасывает кеш (11 §4.11).
- Полный профиль политики целей — [11-security.md](11-security.md).

---

## 10. Геолокация и калибровка: итоговый вид после ревизии 3 (BC5)

После ревизии 3 в БД два профиля. **В MVP** — физический профиль без калибровки: `hop_geo` с `radius_basis = rtt_bound` (1b), таблица `cloud_region_metro` (1b), `ip_geo_dbip` для конечных точек (с **1a**: гео концов карточек prefix/IP и логической дуги, S5-37). **В Phase 1.5** — таблицы пакета «Геокалибровка» (≈ 2–2,6 ИМ `[E]`): эталон, коэффициенты, классификация участников IXP, проверка probe, поток пар типа `geo`. Схема `hop_geo` в ревизии 3 **не менялась**: в MVP используется только `rtt_bound`, остальные значения заполняются с Phase 1.5.

### 10.1. `hop_geo` (1b)

`hop_geo` — часть результата измерения, не атрибут IP (FR-1, FR-2). Стоит рядом с hop'ом, живёт 90 дней вместе с ним.

```sql
CREATE TABLE geo.hop_geo (
  measurement_id bigint   NOT NULL,
  result_index   smallint NOT NULL,           -- ключ (measurement_id, result_index, hop_idx): у измерения до 3 probes (S5-61)
  hop_idx        smallint NOT NULL,
  created_at     timestamptz NOT NULL,
  method         text,                        -- NULL = hop без диска; при диске — имя из 08 §9.2 ('rtt_proximity' в MVP)
  hop_class      text NOT NULL CHECK (hop_class IN ('ixp_lan','backbone','access','dc_cloud')),
  position_basis text NOT NULL CHECK (position_basis IN ('cloud_region','declared','landmark')),   -- ADF §5.1; по probe у каждой строки; landmark — с Phase 1.5
  anchor_provider    text,                    -- позиция probe-якоря: облачный регион
  anchor_region_code text,                    -- (опора контрактного теста S6-31: центр = metro_geom региона)
  center         geometry(Point,4326),        -- центр диска: probe-якорь; NULL — hop без диска
  radius_raw_km  real,
  radius_km      real,
  radius_basis   text CHECK (radius_basis IN ('calibrated','rtt_bound','gross_floor')),   -- в MVP только 'rtt_bound'
  reason_code    text,                        -- 'GEO_PROBE_POSITION_UNVERIFIED' и др., если диска нет
  anchor_kind    text,
  geo_precision  text CHECK (geo_precision IN ('none','radius','city','metro')),   -- единый перечень с 07
  accuracy_radius_m int,
  calibration_version int,                    -- NULL в MVP; FK добавляется в Phase 1.5
  geo_dataset_version_id bigint,
  source_set     smallint[] NOT NULL,
  confidence     real,                        -- в MVP NULL (S6-41)
  PRIMARY KEY (measurement_id, result_index, hop_idx, created_at),
  CONSTRAINT hop_geo_center_method CHECK ((center IS NULL) = (method IS NULL)),
  CONSTRAINT hop_geo_anchor_region CHECK (position_basis <> 'cloud_region'
      OR (anchor_provider IS NOT NULL AND anchor_region_code IS NOT NULL)),
  CONSTRAINT hop_geo_radius_mvp CHECK (radius_km IS NULL OR radius_km <= 300),            -- MVP: диск только при ≤ 300 км
  CONSTRAINT hop_geo_mvp_profile CHECK (center IS NULL OR (                               -- комбинированный CHECK профиля MVP (S6-31)
      position_basis = 'cloud_region' AND radius_basis = 'rtt_bound'
      AND calibration_version IS NULL AND radius_km IS NOT NULL AND radius_km <= 300)),
  FOREIGN KEY (anchor_provider, anchor_region_code) REFERENCES geo.cloud_region_metro (provider, region_code)
) PARTITION BY RANGE (created_at);
```

- **Профиль MVP в данных (R3-1, R3-2, S6-31):** `position_basis = cloud_region`, `radius_basis = rtt_bound`; центр = `cloud_region_metro[anchor_provider, anchor_region_code].metro_geom`; `radius_km` = 100 × RTT_min + `u_anchor_km` (± 1 км), RTT_min — из того же MTR (`measurement_hop.rtt_min`); `u_anchor_km` по умолчанию 100 км: зоны доступности региона AWS лежат в пределах 100 км друг от друга `[V]`; как граница «метро региона — AZ» это `[E]`, проверка — SP-05; для GCP, Azure, OCI — `[E]`. Диск рисуется только при ≤ 300 км. Именованные `CHECK` — защита на уровне БД, контрактный тест 08 §9.2 (п. 1–6, золотой набор записанных MTR: якорь, не-якорь, IXP-hop, граница 2 мс) остаётся основным. `radius_basis = gross_floor`, позиции по rDNS, DB-IP и заявленной позиции и позиция в городе IXP в MVP не пишутся (контрактный тест профиля, ADF §2.6).
- **Hop без диска хранится строкой** с `center IS NULL`, `method IS NULL` и `reason_code` (напр. `GEO_PROBE_POSITION_UNVERIFIED`): так считается отчёт о покрытии профиля MVP (11.2 №32: доля hop'ов с диском, доля probes-якорей). `position_basis` заполнен у всех строк по probe. Hop из LAN IXP получает подпись, позиции нет.
- **`distance_bound_km` не хранится:** API считает его из `measurement_hop.rtt_min`. `confidence` в MVP — `NULL`.
- **Имена методов.** В MVP диск строит только `rtt_proximity`. Шаг IXP LAN (`ixp_lan_ixf`, `ixp_lan_pdb` после grant) относится к калиброванному профилю Phase 1.5 (digest §6.7); остальные имена — 08.

### 10.2. `cloud_region_metro` и `cloud_provider_asn` (1b; уточнение Stage 5, S5-63)

G0-5 требует, чтобы теги облачного региона приходили в результатах MTR, а таблица «регион → метро» была сверена. ADF называет таблицу (≈ 100–150 строк вместе со списком AS провайдеров `[E]`; ADF §3.2, сущность `CloudRegionMetro`). **Фаза — 1b** (с `hop_geo`); `ip_geo_dbip` — 1a (10.3).

```sql
CREATE TABLE geo.cloud_region_metro (
  provider      text NOT NULL,                -- 'aws','gcp','azure','oci'
  region_code   text NOT NULL,                -- 'eu-central-1'
  metro_name    text NOT NULL,
  metro_geom    geometry(Point,4326) NOT NULL,
  country_code  char(2) NOT NULL,
  u_anchor_km   real NOT NULL DEFAULT 100,    -- 100 км: AZ региона AWS в пределах 100 км [V]; граница «метро региона — AZ» [E], SP-05; GCP, Azure, OCI — [E]
  verified_at   date NOT NULL, source_id smallint NOT NULL REFERENCES sources.data_source,
  PRIMARY KEY (provider, region_code)
);

CREATE TABLE geo.cloud_provider_asn (         -- AS провайдеров для probes-якорей (условие 2 якоря, 08 §9.2, provider_asns)
  provider    text   NOT NULL,
  asn         bigint NOT NULL,
  source_id   smallint NOT NULL REFERENCES sources.data_source,
  verified_at date   NOT NULL,
  PRIMARY KEY (provider, asn)
);
```

Обе таблицы загружаются из версионируемого файла репозитория (seed-миграция); источник — документация провайдеров; `data_source` `cloud_regions` с профилем `pipeline` / `per_object`: условия использования справочных таблиц регионов проверяются в SP-01 `[U]` (раздел 22, №6).

**Сверка `cloud_provider_asn` с RIB.** Каждая `asn` — origin хотя бы одного открытого интервала `routing.prefix_origin`. Проверка — при seed и ежемесячно `[E]`; несовпадение → алерт и исключение этой `asn` из условия якоря (условие 2 в 08 §9.2 читает таблицу, а не константу). `u_anchor_km` участвует в радиусе (10.1) и в контрактном тесте S6-31.

### 10.3. `ip_geo_dbip`

Конечные точки: город — DB-IP Lite, ASN — своя RIB (D-22). **Нужна уже в 1a** (S5-37): гео конечных точек карточек prefix/IP и концов логической дуги (`geo_source = dbip_lite`, `anchor_kind = endpoint_geoip`). MaxMind GeoLite в публичном контуре не используется. Для hop'ов DB-IP даёт только страну текстом; она закрепляется в `measurement_hop.dbip_country` на версии момента завершения (9.2).

```sql
CREATE TYPE geo.inetrange AS RANGE (subtype = inet);       -- ядро PG; ip4r не нужен
CREATE TABLE geo.ip_geo_dbip (
  ip_range geo.inetrange NOT NULL, country_code char(2), city text,
  lat real, lon real, dataset_version_id bigint NOT NULL
);
CREATE INDEX ON geo.ip_geo_dbip USING gist (ip_range);
```

Обновляется ежемесячно; загрузка в новую таблицу и `RENAME` в одной транзакции; предыдущая версия хранится до следующего цикла. Объём — миллионы диапазонов `[U]` (замер при первой загрузке, SP-05). Атрибуция DB-IP — ссылка на страницах с результатами.

### 10.4. Таблицы Phase 1.5 «Геокалибровка»

Создаются expand-миграцией в начале Phase 1.5; в MVP отсутствуют (кроме `calibration_pair`).

```sql
CREATE TABLE geo.geo_reference (                 -- эталон E1–E5
  ref_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  ref_class text NOT NULL CHECK (ref_class IN ('E1','E2','E3','E4','E5')),
  hop_class text NOT NULL, ref_key text NOT NULL,          -- адрес, правило rDNS, probe — зависит от класса
  ref_position geometry(Point,4326), r_ref_km real NOT NULL,
  split text NOT NULL CHECK (split IN ('fit','holdout')), split_group text NOT NULL,   -- групповое разбиение 50/50
  source_set smallint[] NOT NULL, created_version int NOT NULL
);

CREATE TABLE geo.geo_method_calibration (        -- на пару (method, hop_class) и версию
  calibration_version int NOT NULL, method text NOT NULL, hop_class text NOT NULL,
  check_kind text NOT NULL CHECK (check_kind IN ('radius','gross')),
  k_m real NOT NULL CHECK (k_m BETWEEN 1 AND 3),
  n_holdout int NOT NULL, hit_share real, wilson_lo real, wilson_hi real,
  undetermined_share real,                         -- E5; предел 25% не применяется к ixp_lan_ixf
  validity jsonb,                                  -- область валидности (GEO_METHOD_NOT_VALIDATED)
  status text NOT NULL CHECK (status IN ('draft','admitted','disabled')),
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (calibration_version, method, hop_class, check_kind)
);

CREATE TABLE geo.ixp_member_locality (           -- кеш на 30 дней
  ixp_id bigint NOT NULL, address inet NOT NULL,
  class text NOT NULL CHECK (class IN ('local','remote','undetermined')),
  hit_city_id bigint, rtt_min_ms real, n_probes smallint,
  method text NOT NULL CHECK (method IN ('ping','mtr','passive')),
  checked_at timestamptz NOT NULL, valid_until timestamptz NOT NULL,   -- checked_at + 30 дней
  PRIMARY KEY (ixp_id, address)
);

CREATE TABLE geo.probe_position_check (          -- кеш на 30 дней; ключ — кортеж метаданных, без IP probe
  probe_key bytea PRIMARY KEY,                   -- sha256(city, asn, network, lat, lon, tags): ID у probes нет [V]
  result text NOT NULL, landmark_rtts jsonb, u_probe_km real,
  checked_at timestamptz NOT NULL, valid_until timestamptz NOT NULL
);
```

- Параметры (`k_m` ∈ [max(1; 2·`r_ref`/`radius_raw`); 3], τ_hit ≈ 1 мс, `r_gross` ≈ 150–200 км, пороги ≥ 90% / ≥ 95%, n ≥ 100) — digest §6.7 и ADF 11.2 №25; значения хранятся в данных, не в схеме.
- **Эталон строится только из источников, допустимых для публичного вывода**: коэффициент `k_m` — производное значение, его предки проверяет тест lineage (`geo_reference.source_set` → `hop_geo.source_set`). Кеши обновляются раз в месяц.
- Пара ниже порога → пересчёт `k_m` или отключение (`status = 'disabled'`); n < 100 за 90 дней → пара не рисуется (условие №25).

### 10.5. `calibration_pair`

```sql
CREATE TABLE geo.calibration_pair (
  pair_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  pair_kind text NOT NULL CHECK (pair_kind IN ('path','geo')),
  measurement_id bigint NOT NULL,
  -- pair_kind = 'path': утверждение (S/L-уровень) ↔ наблюдение (traceroute) — 1b
  claim_level text, claim_method text, claim_path int[], observed_path int[], path_match real,
  -- pair_kind = 'geo': hop ↔ независимый эталон — Phase 1.5
  result_index smallint, hop_idx smallint, method text, hop_class text,
  radius_raw_km real, radius_km real, calibration_version int,
  ref_class text, check_kind text CHECK (check_kind IN ('radius','gross')),
  r_ref_km real, distance_km real, outcome text, hit boolean,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((pair_kind = 'path' AND claim_level IS NOT NULL)
      OR (pair_kind = 'geo'  AND method IS NOT NULL AND check_kind IS NOT NULL))
);
```

В MVP пишется только тип `path` — «не снимается никогда» (digest §7). `geo` — с калиброванным профилем (R3). Для каждого `pair_kind` отдельный набор колонок на одной таблице, чтобы не плодить сущности; вход типа `geo` — сводки измерений с тегами probes (раздел 9.4).

---

## 11. Маршруты, история, карта, поиск (BC6–BC9)

### 11.1. `route_snapshot` (BC6)

Самодостаточный permalink (DATA-2): не ссылается на удалённые версии RIB-вида.

```sql
CREATE TABLE routes.route_snapshot (
  snap_id        bytea PRIMARY KEY CHECK (octet_length(snap_id) >= 16),    -- ≥ 128 бит
  created_at     timestamptz NOT NULL DEFAULT now(),
  author_user_id bigint REFERENCES identity.app_user,   -- вошедший автор (1b); NULL — анонимный snapshot (S6-22)
  release_id     bigint NOT NULL,                       -- закреплённый выпуск данных (sources.data_release, 5.4): иммутабельно содержимое
  has_user_measured boolean NOT NULL DEFAULT false,     -- в payload есть measured некурируемых целей: видят только вошедшие (S5-57)
  payload        jsonb NOT NULL,                        -- RouteResult, упрощённая геометрия, provenance[], ui_state ≤ 8 КБ; dbip_country — сериализованным значением
  license_profiles jsonb NOT NULL,                      -- license_profile на момент создания
  dataset_versions bigint[] NOT NULL,
  source_set     smallint[] NOT NULL,
  last_accessed_at timestamptz NOT NULL DEFAULT now(),
  expires_at     timestamptz NOT NULL,                  -- last_accessed_at + 12 мес. [E]
  hidden_at      timestamptz,                           -- «hide» вместо DELETE
  withdrawn_at   timestamptz,                           -- отзыв источника
  CHECK (NOT has_user_measured OR author_user_id IS NOT NULL)   -- snapshot с measured некурируемых целей создаёт только вошедший
);
CREATE INDEX ON routes.route_snapshot (author_user_id) WHERE author_user_id IS NOT NULL;   -- «мои snapshot'ы», каскад при удалении аккаунта
CREATE INDEX ON routes.route_snapshot USING gin (source_set);
CREATE INDEX ON routes.route_snapshot (expires_at) WHERE hidden_at IS NULL;
```

≈ 20–50 КБ на snapshot (TOAST, сжатие); 10⁵ шт. → ≈ 2–5 ГБ. Неиспользуемые — 12 мес.; `last_accessed_at` обновляется не чаще раза в сутки (иначе запись на каждое чтение). **Иммутабельно содержимое** (закреплённый `release_id`), а не срок жизни в CDN (S5-51): политика применяется при каждом чтении — поля отозванных источников → `null` + `SOURCE_NOT_DISPLAYABLE` (повторная проверка `source_set` по текущей эффективной политике). Заголовки: `Cache-Control: public, max-age=300`, `Cloudflare-CDN-Cache-Control: max-age=3600, stale-if-error=14400`, `ETag(snap_id, policy_epoch)` ([07](07-api-design.md) §11.12). При отзыве purge URL — по `artifact_lineage` snapshot'ов (6.2). `RouteSet` и `compare` в БД не хранятся.

**Автор и скрытие (S6-22).** `author_user_id` — связь с ПДн ([11](11-security.md) §12.1). `POST /v1/snapshots/{snap_id}/hide` — только автор; скрытый (`hidden_at`) отвечает 404. Анонимные snapshot'ы содержат только публичные данные; `measured` некурируемых целей в snapshot создаёт и видит только вошедший. **Удаление аккаунта удаляет его snapshot'ы** (задача удаления: удаление строк, `artifact.withdrawn_at`, purge URL); скрытие по жалобе — админ через `abuse@`.

### 11.2. История (BC7) и карта (BC8)

- **BC7**: `watchlist(prefix cidr PK, reason ∈ {user_b, popular, top_k_as}, added_at, removed_at)`; журнал агрегированных префиксов B `prefix_b_log` (1a) и `path_epoch` (Phase 2) — раздел 13.3. Интервалы `as_adjacency` и `prefix_origin` **принадлежат BC3** (физически лежат в `routing`, их пишет ingest, S5-34); BC7 владеет `watchlist`, `path_epoch` и логикой диффа, а данные BC3 читает через его интерфейс.
- **BC8**: `tiles.tile_manifest(manifest_version int PK, layers jsonb, status ∈ {current,retained,withdrawn}, created_at, keep_until)`. Манифест `/v1/map/layers` генерируется из `current` и ограничивается эффективной политикой; `retained` — предыдущие версии ≥ 7 суток. Каждый файл PMTiles (в том числе `open-osm-*`) — строка `sources.artifact` (`artifact_type = pmtiles`) со связями `artifact_lineage`; сборщик **отказывается** собирать класс, если источник недопустим.

### 11.3. Поиск (BC9)

Омнипоиск (D-23): `pg_trgm` + префиксные индексы + GeoNames + LPM; p95 ≤ 100 мс (D-24). Единая таблица:

```sql
CREATE TABLE search.search_entry (
  entry_id    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  entity_type text NOT NULL CHECK (entity_type IN ('asn','org_group','city','country','ixp','facility','cable')),
  entity_id   text NOT NULL,
  label       text NOT NULL, label_norm text NOT NULL,       -- casefold + unaccent
  label_ru    text, country_code char(2), rank real NOT NULL DEFAULT 0,
  source_set  smallint[] NOT NULL,                           -- IXP и facility до grant — только из IX-F
  UNIQUE (entity_type, entity_id)
);
CREATE INDEX ON search.search_entry USING gin (label_norm gin_trgm_ops);
CREATE INDEX ON search.search_entry (label_norm text_pattern_ops);     -- префикс
CREATE INDEX ON search.search_entry USING gin (source_set);

CREATE TABLE search.geocode_cache (                          -- Nominatim: только backend, ≤ 1 запрос/с
  query_norm text PRIMARY KEY, result jsonb, fetched_at timestamptz NOT NULL, expires_at timestamptz NOT NULL
);
```

**Nominatim** (`display_scope = internal`, [03](03-data-sources.md) §3.4) для позиций IXP, facility и любых публичных значений **не используется**: результат `geocode_cache` не попадает в `source_set` публичных значений (T-06-09).

IP и префиксы ищутся не по триграммам, а по LPM (`routing.ip_prefix`, `prefix_origin`). Автокомплит городов — `tier = c5000`; привязка — `c500`/`c1000`. Строки ≈ 78 тыс. AS + десятки–сотни тысяч населённых пунктов `[E]`. Таблица пересобирается инкрементно ingest'ом; до grant IXP и facility входят только из IX-F.

---

## 12. Платформа: идентичность и edge (BC10, BC11)

Сессии и квоты — только в PG (SECURITY-8, D-17). Таблицы — эскиз полей; поведение — [11-security.md](11-security.md) и [07-api-design.md](07-api-design.md).

| Таблица | Ключевые поля | Примечание |
|---|---|---|
| `identity.app_user` | `user_id`, `oidc_provider`, `oidc_sub` (UNIQUE), `email` (NULL допустим), `status`, `created_at`, `deleted_at`, признаки антисибил (возраст и активность GitHub, класс домена) | Минимизация данных (D-31); пароли не хранятся |
| `identity.session` | `session_id_hash` (PK; в cookie `__Host-…` — сам токен), `user_id`, `created_at`, `expires_at`, `last_seen_at`, `ua_hash` | Серверные сессии; PKCE-состояние — отдельная короткоживущая запись `identity.oauth_state` (ниже) |
| `identity.oauth_state` | `state_hash` (PK), `code_verifier` (зашифрован), `return_to`, `browser_binding_hash` (хеш значения короткоживущей cookie `__Host-` из `/auth/login`), `provider`, `expires_at` (≤ 10 мин `[E]`), `used_at` (одноразовость) | PKCE-состояние входа (OIDC и GitHub OAuth 2.0 + PKCE); сверка cookie на `/auth/callback` — [07](07-api-design.md) §5.2 и [11](11-security.md) §6.2; просроченные строки удаляет периодическая задача |
| `identity.consent_record` | `consent_id`, `user_id`, `kind` ∈ {`measurement_public`, `tos`, `privacy`, …}, `doc_version`, `given_at`, `revoked_at` | Согласие «результат виден другим пользователям NetScope» (FR-12); append-only |
| `identity.quota` | `(user_id, period_start, kind)`, `used`, `limit` | Free: 2 активных, ≤ 10/сутки, ≤ 5 целей/сутки, ≤ 3 probes (digest §5.4); значения — в конфигурации, не в схеме |
| `edge.rate_limit_gcra` | `key text PK`, `tat timestamptz` — **UNLOGGED** | Только слой L2; окно — секунды и минуты. p95 проверки ≤ 5 мс `[E]`; превышение — триггер Valkey (D-05). Потеря состояния после сбоя = сброс лимитов; допустима. **Лимиты на цель — в логируемой `measurements.target_rate_limit`** (9.5): переживают крах и восстанавливаются PITR |
| `edge.idempotency_key` | `(key, user_id)`, `request_hash`, `response`, `expires_at` (TTL 24 ч `[E]`) | Логируемая: потеря ключа ломает идемпотентность измерений |
| `edge.audit_event` | DDL — ниже (по [11](11-security.md) §9.2) | Append-only: у ролей нет `UPDATE`/`DELETE`, триггер запрещает изменение; секции по месяцу; суточная WORM-выгрузка во второго провайдера (D-17, 11) |
| `edge.counter_daily` | `(day, metric, dim)`, `value` | Обезличенные продуктовые счётчики; в измерениях нет `user_id`, IP, `asn`, `prefix` |

```sql
CREATE TABLE edge.audit_event (                    -- DDL передан из 11 §9.2; сроки по классам — 11 §9.3
  id            bigint GENERATED ALWAYS AS IDENTITY,
  ts            timestamptz NOT NULL DEFAULT now(),
  actor_type    text NOT NULL,                     -- user | api_key | admin | system
  actor_id      text,                              -- внутренний id; не email
  action        text NOT NULL,                     -- measurement.request, auth.login, killswitch.on ...
  decision      text,                              -- allow | deny
  rule_id       text,                              -- canon | deny_range | not_in_rib | opt_out | target_limit | quota | sweep ...
  resource_type text, resource_id text,
  payload       jsonb NOT NULL,                    -- канонизированная цель, provider id, consent_id
  ip_hmac       bytea,                             -- HMAC(ip, ключ_audit, ротация 30 сут.)
  ip_prefix     inet,                              -- /24 или /48
  PRIMARY KEY (ts, id)
) PARTITION BY RANGE (ts);                         -- помесячно; секции создаёт периодическая задача (как в 9.3)
```

*Реализация шага 2 (2026-12-17, миграция 0012; 17 §4):* `actor_type` допускает `anonymous`; append-only держит триггер (`UPDATE`/`DELETE` строк и `TRUNCATE` родителя и каждой секции отклоняются), пока роль БД одна; секции создаёт `edge.ensure_audit_partitions(months_ahead)` — миграция и суточная задача воркера (текущий и два следующих месяца); `ip_hmac`/`ip_prefix` не заполняются; WORM-выгрузки нет. `rate_limit_gcra`, `idempotency_key` и `counter_daily` не созданы.

`ns_api` получает на `audit_event` только `INSERT`; чтение — отдельная роль `ns_audit_reader` (раздел 16.2; [11](11-security.md) §9.3, §7.4). Запуск измерения и запись audit — одна транзакция (fail-closed).

`api_key` в ADF упомянут как «механизм»; публичный API с ключами — Phase 3. Таблица в MVP не создаётся (вопрос №7 в разделе 22). **Сущностей плана, подписки и биллинга в MVP нет** (S5-72): они — Phase 3, через ADR до лицензионного гейта; платёжный провайдер вносится в реестр субпроцессоров ([11](11-security.md)).

---

## 13. История: интервалы, снимки, `path_epoch`

Что собирается с MVP (ADF §3.4; сбор в 1a, интерфейс — Phase 2; ревизия 4, S6-40):

| № | Что | Где | Разрешение / срок |
|---|---|---|---|
| 1 | Интервалы origin | `routing.prefix_origin` (BC3) | 8 ч (набор путей); открытые интервалы, диф-запись (8.2). Это logged текущее состояние MVP (ворота «цель в RIB», IP→AS, карточки); закрытые интервалы — побочный результат диффа |
| 2 | Интервалы смежности | `routing.as_adjacency` (BC3) | 24 ч (топологический набор раз в сутки, D-12); FR-11; питает граф |
| 3 | Версии и запуски | `sources.dataset_version`, `ingest_run` | бессрочно (малые) |
| 4 | Собственные измерения | `measurement.summary` | сводка навсегда, сырьё 90 дней |
| 5 | SCD2 справочников | `catalog.*_hist` | бессрочно; сырые снимки PeeringDB — без `poc`, с `retention_max_days`; до grant — только `qa_pdb`, в историю prod не входят |
| 6 | Журнал агрегированных префиксов B | `history.prefix_b_log` | 1a; без `user_id`; задним числом не восстановить |
| 6а | `path_epoch` | `history.path_epoch` | **Phase 2:** backfill из RIB-архивов RIS и RouteViews, только watchlist, 8 ч; доступность архивов — SP-07 |
| 7 | `calibration_pair` типа `path` | `geo.calibration_pair` | с 1b |

**Не собирается в MVP:** события уровня updates и сам `path_epoch`; архивы updates RIS (5 мин) и RouteViews (15 мин), а также RIB-архивы остаются у источников `[V]`, догружаются backfill'ом в Phase 2. Пакетная обработка MRT updates по watchlist и RIS Live при алертах — после backfill, по решению ADF §3.4. Отказ от updates теряет разрешение, а не данные.

### 13.1. Модель интервалов и «снимок против дифа»

Выбрано (ADF §3.4, `stage2/data.md` §3.6.1): **диф в БД + сырые снимки в объектном хранилище**. Дневной gzip-JSON PeeringDB (≈ 11–14 МБ/сутки `[E]`) — только после grant; до него снимки лежат в `qa_pdb` и перезагружаемы. Архив CAIDA PeeringDB для backfill **не используется**: лицензия UCSD на 1 год, удаление копий по окончании, не для коммерции без отдельной лицензии — условия Master AUA `[S]`; какой AUA применим к архиву, проверяется в SP-01.

### 13.2. Запрос «что было на момент T»

`prefix_origin` и `as_adjacency` отвечают на «кто был origin / соседом в момент T» запросом `valid @> T`. Время знания системы (`transaction time`) — через `open_run_id`/`close_run_id` → `ingest_run.started_at`. UI истории — Phase 2.

### 13.3. `prefix_b_log` (1a) и `path_epoch` (Phase 2; BC7)

BC7 владеет `watchlist`, журналом, `path_epoch` и логикой диффа; интервалы `as_adjacency` и `prefix_origin` принадлежат BC3 и читаются через его интерфейс (S5-34).

```sql
CREATE TABLE history.watchlist (
  prefix cidr PRIMARY KEY,
  reason text NOT NULL CHECK (reason IN ('user_b','popular','top_k_as')),
  added_at timestamptz NOT NULL DEFAULT now(), removed_at timestamptz
);

CREATE TABLE history.prefix_b_log (               -- 1a: журнал агрегированных префиксов B из запросов, БЕЗ user_id (S6-40)
  prefix cidr NOT NULL,                            -- префикс из RIB (результат LPM), а не введённый IP
  day    date NOT NULL,
  hits   int  NOT NULL DEFAULT 1,
  PRIMARY KEY (prefix, day)
);

-- Phase 2: создаётся expand-миграцией
CREATE TABLE history.path_epoch (
  peer_id    smallint NOT NULL,                  -- routing.vantage_peer
  prefix     cidr     NOT NULL,                  -- ∈ watchlist
  asns       int[]    NOT NULL,                  -- сам путь, а не path_id (замечание 5, S5-63)
  path_hash  bytea    NOT NULL,                  -- hash(asns) для сравнения без развёртки
  first_seen timestamptz NOT NULL, last_seen timestamptz NOT NULL,
  PRIMARY KEY (peer_id, prefix, first_seen)
);
CREATE INDEX ON history.path_epoch (prefix, first_seen);
```

**Журнал** — то, что нельзя восстановить задним числом: в 1a пишется только он (дневной счётчик, `INSERT … ON CONFLICT DO UPDATE`); `ns_api` пишет в него, `user_id`, IP и сырой ввод не сохраняются. **`path_epoch` — Phase 2:** строится backfill'ом из RIB-архивов RIS и RouteViews с тем же разрешением 8 ч; доступность архивов за нужный период проверяет SP-07. Экономия ≈ 0,25–0,5 ИМ (S6-40).

Эпоха ≠ строка RIB-вида: `as_path_v{N}.path_id` живёт, пока жива версия, а эпохи — годы, поэтому хранится сам путь (`asns`). Watchlist: агрегированные префиксы B из запросов + top-N популярных + префиксы top-K AS (ADF §3.4). Оценка `[E]`: 10⁴ префиксов × ≈ 100 peer'ов × 3–5 смен/год ≈ 3–5 млн эпох/год × ≈ 100–150 Б ≈ 0,3–0,7 ГБ/год — в порядке ≈ 1 ГБ за 5 лет по `stage2/data.md` (≈ 0,2 → 1,0 ГБ). Это нижняя оценка: при 10⁵ префиксах — ×10, пересмотреть размер watchlist (условие — замер в SP-07).

---

## 14. Индексы: сводка

| Таблица | Индекс | Тип | Зачем |
|---|---|---|---|
| `rib_prefix_v{N}` | `(prefix)` | GiST `inet_ops` | LPM по IP: `prefix >>= $ip` |
| `rib_view_v{N}` | `(prefix, peer_id)` | btree | пути к B по набору peer'ов; p95 БД-части ≤ 50 мс |
| `as_path_v{N}` | `path_id` | PK | JOIN путей |
| `ip_prefix` | `(prefix)`; `prefix_id` — PK | GiST `inet_ops`; btree | LPM, `>>=`, `<<=`; основной LPM для «цель в RIB» и IP→AS (через JOIN с открытыми интервалами) |
| `prefix_origin` | `(prefix_id)` WHERE `upper_inf(valid)` | btree | текущий origin префикса |
| `prefix_origin` | `EXCLUDE (prefix_id =, origin_asn =, valid &&)` | GiST (`btree_gist`: bigint, tstzrange) | нет пересекающихся интервалов |
| `prefix_origin` | `(origin_asn)` WHERE `upper_inf(valid)` | btree | «префиксы AS» |
| `as_adjacency` | `EXCLUDE (asn_a, asn_b, valid)`; `(asn_a)`, `(asn_b)` WHERE `upper_inf(valid)` | GiST / btree | соседи AS; сборка графа |
| `rpki_vrp` | `(prefix)` WHERE `snapshot_slot = 'current'` | GiST `inet_ops` | ROV |
| `ixp_lan_prefix`, `ixp_lan_member` | `(prefix)` / `(address)` | GiST `inet_ops` + EXCLUDE | IP → IXP / участник |
| `city`, `ixp`, `facility`, `cable`, `landing_point` | `(geom)` | GiST | `ST_DWithin`, bbox |
| `search_entry` | `(label_norm gin_trgm_ops)`, `(label_norm text_pattern_ops)` | GIN / btree | автокомплит ≤ 100 мс |
| `measurement` | `(target_ip, preset, probe_selector_hash, finished_at DESC)` WHERE `status = 'finished'` | btree (частичный) | кеш результата |
| `measurement` | `(user_id, requested_at DESC)` WHERE `user_id IS NOT NULL`; `(requested_at)` WHERE `user_id IS NOT NULL` | btree (частичные) | список измерений пользователя; задача обнуления связи (9.4) |
| `target_rate_limit` | PK `(key)` | btree | GCRA лимитов на цель (UPSERT) |
| `target_policy_range` | `(cidr)` | GiST `inet_ops` | deny/allow диапазонов |
| `audit_event` | PK `(ts, id)` | btree, по секциям | append-only журнал |
| `measurement_hop`, `hop_geo` | PK `(measurement_id, result_index, hop_idx, created_at)` | btree, по секциям | выборка hop'ов измерения |
| `route_snapshot` | `(source_set)`; `(expires_at)` WHERE `hidden_at IS NULL`; `(author_user_id)` WHERE `author_user_id IS NOT NULL` | GIN / btree | отзыв, уборка, удаление аккаунта |
| `opt_out` | `(prefix)` WHERE `prefix IS NOT NULL` | GiST `inet_ops` | проверка цели |
| `artifact_lineage` | `(dataset_version_id)` | btree | «что построено из версии» |
| `ip_geo_dbip` | `(ip_range)` | GiST range | точка в диапазоне |

**Правила.** (1) `inet_ops` указывается явно в каждом GiST по `inet`/`cidr`; (2) индексы `btree_gist` по `inet`/`cidr` не создаются: в PG 19 для них изменены классы по умолчанию, `pg_upgrade` блокирует такие кластеры `[V]`; `btree_gist` входит в кастомный образ PG и допустим для `bigint`/`int`, `tstzrange`/`daterange` в `EXCLUDE` (интервальные таблицы ключуются `prefix_id bigint`, S5-26); (3) индексы RIB-вида строятся после `COPY`; (4) `CREATE INDEX CONCURRENTLY` — в миграциях таблиц с живой нагрузкой (раздел 17).

---

## 15. Объёмы и retention: сводка

| Что | Объём `[E]` | Retention | Расчёт / источник |
|---|---|---|---|
| Постоянные данные PG за 5 лет | ≈ 20–35 ГБ | — | ADF §3.6 |
| RIB-вид (UNLOGGED) | ≈ 7,5–8,5 ГБ на версию; ≤ 2 версий одновременно ≈ 15–17 ГБ | предыдущая ≥ 10 мин, затем `DROP`; не в бэкапе | 76,4 млн строк × ≈ 62 Б (куча ≈ 4,7–4,8 ГБ) + индексы (8.4); окончательный замер — SP-03 |
| `prefix_origin` | ≈ 1–2,5 ГБ за 5 лет | бессрочно | 8.2 |
| `as_adjacency` | ≈ 1,1 ГБ за 5 лет | бессрочно | 0,6 млн + 0,4–1,1 млн/год × ≈ 120 Б |
| `path_epoch` | ≈ 1 ГБ за 5 лет (с Phase 2) | бессрочно (watchlist); `prefix_b_log` — малый, 1a | 13.3 |
| `measurement` (+ summary) | верхняя граница: ≈ 1,2 млн строк/год × ≈ 1 КБ ≈ 1,2 ГБ/год → ≈ 6 ГБ за 5 лет; ожидание на порядок меньше (≈ 13,5–27 тыс. за 90 дней, S5-69) | сводка бессрочно; связь с пользователем ≤ 12 мес. (S5-74) | 0,3 млн/90 дн. — верхняя граница × 4 |
| `measurement_hop`, `hop_geo`, `measurement_raw` | верхняя граница: ≈ 10⁷ hop-строк в окне; raw ≈ 0,3 млн × 5–15 КБ ≈ 1,5–4,5 ГБ; плато ≈ 3–6 ГБ. Ожидаемо — на порядок меньше (0,3 млн — верхняя граница хранения, не прогноз) | 90 дней | 9.2–9.3 |
| `route_snapshot` | ≈ 20–50 КБ/шт.; 10⁵ → 2–5 ГБ | 12 мес. без обращений; удаление аккаунта удаляет snapshot'ы автора | ADF §3.6 |
| `rpki_vrp` | ≈ 10⁶ строк на снимок × 2 слота `[E]` | текущий и предыдущий суточные снимки | 8.5 |
| Справочники и гео (`catalog`, GeoNames, DB-IP) | < 1 ГБ (+ DB-IP `[U]`) | — | `stage2/data.md` §3.6.3 |
| PeeringDB SCD2 (после grant) | ≈ 0,2 → 1,0 ГБ за 5 лет | `retention_max_days`; без `poc` | `stage2/data.md` §3.6.3 |
| MRT-кеш (Object Storage) | ≈ 20–90 ГБ | ≤ 72 ч | DATA-6 |
| PMTiles (R2) | классы по D-08 | манифесты ≥ 7 суток | — |
| WAL | без RIB-вида: порядок постоянных изменений; logged-вариант дал бы ≥ 20 ГБ WAL/сутки | `archive_timeout = 60s`; PITR-бэкапы (repo1, repo2) — 14 дней `[E]` (S5-65) | ROUTING-1 |
| Кеши Phase 1.5 | малые | 30 дней | ADF §3.1 |

**Сверка с ADF.** Сумма компонентов: справочники < 1 + `prefix_origin` ≈ 2,5 + `as_adjacency` ≈ 1,1 + `path_epoch` ≈ 1 + `measurement` ≈ 6 + окно 90 дней ≈ 3–6 + `route_snapshot` 2–5 + SCD2 ≈ 1 ≈ 17–23 ГБ; с индексами и запасом на bloat (+30% `[E]`) ≈ 22–30 ГБ — внутри диапазона ADF ≈ 20–35 ГБ. ClickHouse остаётся вне плана до условий №21.

---

## 16. Изоляция `qa_caida` и `qa_pdb`; роли БД

### 16.1. QA-схемы

| Схема | Наполнение | Условие |
|---|---|---|
| `qa_caida` | CAIDA AS Rank / serial-2 и AS2Org — только QA охвата; shadow-инференс `as_rel` (Phase 1.5, C-03) | Phase 1.5; AS Rank, serial-2, AS2Org — CAIDA Public AUA: лицензия terminable, срока и обязанности удалять копии нет, цитирование и сообщение о публикациях обязательны; коммерческое использование не урегулировано — `[U]`, заключение юриста ([03](03-data-sources.md) §6.3) `[V]` https://www.caida.org/about/legal/aua/public_aua/; правила публикации агрегатов — ADF §5.9 |
| `qa_pdb` | Зеркало PeeringDB (`org`, `net`, `ix`, `ixlan`, `ixpfx`, `netixlan`, `fac`, `netfac`); **без `poc`** | Только при **положительном** заключении юриста (SP-01) о QA-использовании или после письма PeeringDB (R2-3). Нет заключения и письма → схема не наполняется. Отказ → схема удаляется, остаётся IX-F. Если юрист требует «без хранения в бэкапах» — в prod-кластере `qa_pdb` не создаётся, только в локальном dev (S5-65, раздел 18) |

Правила (ADF §2.2, §3.1; FR-1):

- **Направление передачи: только prod → QA (S5-64).** `REVOKE ALL ON SCHEMA qa_caida, qa_pdb FROM PUBLIC`; `USAGE` только у `ns_qa`. Роли prod (`ns_api`, `ns_ingest`, `ns_measure`) **не имеют доступа к `qa_*`** и не видят схем; в `search_path` они не входят. Роль `ns_qa` получает **`SELECT` на перечисленные prod-таблицы** — `routing.as_adjacency`, `routing.prefix_origin`, `routing.org_group` (с `USAGE` на схему `routing`; для расшифровки `prefix_id` — также `routing.ip_prefix`, справочник ключа); прочих привилегий на prod нет. Правило «join с prod запрещён» заменено правилом направления (замечание 8).
- **Наружу — только агрегированные метрики.** QA-задача (one-off контейнер с учётными данными `ns_qa`, вне runtime-ролей prod; уточнение Stage 5) пишет метрики в Markdown/отчёт и Grafana; значения строк не покидают схему. Агрегаты по PeeringDB до grant — только для внутренних решений, **не публикуются**, в том числе на странице «Как мы измеряем» (R2-3). Единственное допустимое использование — цена отказа: доля IXP-hop'ов вне IX-F allowlist (11.2 №24).
- **Входы QA** (например, shadow-инференс на prod-смежности, QA охвата группировки): читаются напрямую `SELECT`'ом роли `ns_qa` из перечисленных prod-таблиц; файловая передача через object storage не нужна — это проще (S5-64). Из QA наружу выходят только агрегированные метрики.
- **Фикстуры CI — синтетические**: реальных записей PeeringDB в репозитории нет; синтетические строки с `data_source = peeringdb` в тесте невмешательства выигрывают каскад и коррекцию IP→AS, а публичный ответ не должен измениться побайтно (R2-3, R2-6).
- `license_grant` PeeringDB → данные переходят в `catalog` с политикой `pipeline` в объёме grant; `qa_pdb` очищается.

### 16.2. Роли БД

Роль БД — одна на runtime-роль (D-01). **Таблица ниже — нормативный перечень имён БД-ролей** (`ns_migrator`, `ns_api`, `ns_ingest`, `ns_measure`, `ns_qa`, `ns_monitor`, `ns_audit_reader`, NOLOGIN `m_<module>`): [05](05-system-architecture.md) §4.4/§5.1 и [10](10-infrastructure-devops.md) §6.1 используют эти имена. Внутри `api` для границ модулей — `SET LOCAL ROLE`, а не множество пулов: пул `api` ≤ 20 соединений на процесс (digest §5.4), N процессов uvicorn. Окончательный выбор «`SET LOCAL ROLE` или пулы» (FR-15 а) закрепляет [05](05-system-architecture.md); здесь описана модель прав, работающая в обоих вариантах.

| Роль (login) | Кто | Права |
|---|---|---|
| `ns_migrator` | one-off контейнер миграций | Владелец схем и таблиц (DDL); `lock_timeout`; в runtime-контейнерах отсутствует |
| `ns_api` | `api` | `SELECT` на `sources`, `catalog`, `routing`, `geo`, `routes`, `tiles`, `search`; DML на `identity`, `edge` (кроме `audit_event`), `routes.route_snapshot`, `history.prefix_b_log`; `SELECT` на `measurements.target_policy`, `target_policy_range`, `target_rate_limit`, `opt_out`; `INSERT` в `measurements.measurement`, `measurement_event`, `credit_ledger`, `opt_out_request`; на **`edge.audit_event` — только `INSERT`**; процедуры procrastinate (defer). Нет DDL. Нет доступа к `qa_*` |
| `ns_ingest` | `worker-ingest` | DML на `sources` (в том числе `data_release`, `license_policy_state`), `catalog`, `routing` (в том числе `rpki_vrp`), `history`, `tiles`, `search`, `geo.ip_geo_dbip`, `geo.cloud_region_metro`, `geo.cloud_provider_asn`, `measurements.target_policy_range`; задачи очереди `compute` (обнуление связи «пользователь — измерение» через `UPDATE measurements.measurement`/`credit_ledger` только колонки `user_id`); **`CREATE` в схеме `routing`** (таблицы RIB-вида); `DROP` только собственных `*_v{N}`. Нет доступа к `identity`, `qa_*`; к `measurements` — только перечисленное выше |
| `ns_measure` | `worker-measure` | DML на `measurements` (в том числе `target_rate_limit`), `geo.hop_geo`, `geo.calibration_pair`; `SELECT` на `routing`, `catalog`, `geo.cloud_region_metro`, `geo.cloud_provider_asn`. Нет доступа к `identity` (кроме `quota` через интерфейс), `qa_*`. Ключи провайдеров в БД не лежат |
| `ns_qa` | QA-задача | Владелец `qa_caida`, `qa_pdb`; `SELECT` только на `routing.as_adjacency`, `routing.prefix_origin`, `routing.org_group` (+ `routing.ip_prefix` как справочник `prefix_id`), больше ничего в prod (S5-64) |
| `ns_monitor` | Alloy | Встроенная роль `pg_monitor` |
| `ns_audit_reader` | Внутренний интерфейс администратора, задача WORM-выгрузки | `SELECT` на `edge.audit_event`; чтение per-user данных — с записью обращения в audit ([11](11-security.md) §9.3, §7.4) |
| `postgres` | pgBackRest, администратор | Вне приложений; суперпользовательские операции — только SSH через WireGuard |

Дополнительно: `edge.audit_event` — у `ns_api` только `INSERT`; `SELECT` — только у `ns_audit_reader`; `UPDATE`/`DELETE`/`TRUNCATE` отозваны и закрыты триггером. Права по умолчанию (`ALTER DEFAULT PRIVILEGES`) настраиваются на каждую пару «владелец → читатель», в том числе для динамических таблиц RIB. Row-Level Security не применяется: изоляция — на уровне схем и ролей.

**Модульные роли внутри `api`** (при `SET LOCAL ROLE`): NOLOGIN-роли `m_routes`, `m_catalog`, `m_identity`, `m_measurements`, `m_edge` — предоставляются `ns_api`; репозиторий модуля делает `SET LOCAL ROLE m_x` в начале транзакции. Архитектурный тест CI (D-01) проверяет, что модуль не читает чужую схему. Разделение модулей пулами или `SET LOCAL ROLE` — **граница кода, а не безопасности** (FR-15(а), S5-35); граница безопасности — роль БД на runtime-роль.

---

## 17. Миграции expand/contract

**Инструмент и порядок (D-25).** Alembic, отдельный one-off контейнер в Kamal-деплое, под ролью `ns_migrator`; сначала миграция (expand), затем выкат кода; откат кода без отката схемы; contract — в одном из следующих релизов. Перед миграцией берётся advisory lock (`pg_advisory_lock`, одна миграция одновременно); на DDL выставляется `lock_timeout` (стартово 3–5 с `[E]`) и `statement_timeout` для долгих операций; повторная попытка — следующим запуском. Smoke-тест миграции — на восстановленной копии из еженедельного restore-test (D-25).

**Таблица шаблонов.**

| Изменение | Expand | Contract |
|---|---|---|
| Новая колонка | `ADD COLUMN … NULL` без default (или с константой) | `NOT NULL` через `CHECK … NOT VALID` → `VALIDATE` → `SET NOT NULL` позже |
| Переименование колонки | Добавить новую, писать в обе, фоновый backfill батчами | Код читает новую → удалить старую в следующем релизе |
| Новое значение перечисления | Расширить `CHECK` (`NOT VALID` → `VALIDATE`) — поэтому `text + CHECK` | — |
| Индекс | `CREATE INDEX CONCURRENTLY` (в Alembic — `autocommit_block`) | `DROP INDEX CONCURRENTLY` |
| FK | `ADD CONSTRAINT … NOT VALID` → `VALIDATE CONSTRAINT` | — |
| Смена шага секционирования | Новые секции с новым шагом на будущее; старые доживают до retention | Удаление старых после 90 дней |
| Таблицы Phase 1.5 | `CREATE TABLE` новых — без блокировки; FK `hop_geo.calibration_version` — `NOT VALID` → `VALIDATE`. `CHECK radius_km <= 300` (`hop_geo_radius_mvp`) и комбинированный `CHECK` профиля MVP (`hop_geo_mvp_profile`, S6-31) заменяются условным: `≤ 300` только при `radius_basis = 'rtt_bound' AND calibration_version IS NULL`; калиброванные радиусы — по ADF §5.6 (пара с медианным радиусом > 500 км не позиционирует). Порядок: `ADD CONSTRAINT … NOT VALID` → `VALIDATE` → `DROP` старых | — |
| Расширения PostGIS/PG | Расширения кластера — PostGIS, `pg_trgm`, `btree_gist` (contrib в кастомном образе). Апгрейд — процедура accessory (кастомный образ с пином по digest), `ALTER EXTENSION … UPDATE` отдельным шагом | PG 19 — не сейчас (D-06) |

**Особенности этой схемы.**

1. **Динамические таблицы RIB-вида** `rib_view_v{N}`, `as_path_v{N}`, `rib_prefix_v{N}` создаются и удаляются кодом `worker-ingest`; Alembic их не видит. В `env.py` — `include_object`, исключающий `routing.*_v[0-9]*`. Изменение **формы** RIB-таблиц (новая колонка) делается так: правка шаблона в коде ingest → следующая версия создаётся уже с новой формой → код `api` читает обе формы по `rib_version.schema_rev` (колонка добавляется в `rib_version` expand-миграцией) → старая версия отмирает за ≤ сутки.
2. **UNLOGGED и миграции.** Миграции не должны делать `ALTER TABLE … SET LOGGED` на RIB-таблицах (перепишет таблицу и WAL ≥ 20 ГБ).
3. **Секционированные таблицы:** `PRIMARY KEY` включает ключ секции; индексы создаются на родителе (`CREATE INDEX` без `CONCURRENTLY` для родителя + `CONCURRENTLY` на секциях и `ATTACH`) — порядок описывается в миграции.
4. **Данные-как-код:** справочники (`cloud_region_metro`, `cloud_provider_asn`, начальные `license_profile` с `display_scope` по режимам, стартовые `target_policy_range`) — seed-миграции с идемпотентным `INSERT … ON CONFLICT`. Таблицы `display_scope_class` и `route_spec` не создаются (S5-15, S5-47).
5. **QA-схемы** живут вне Alembic prod-цепочки: отдельная ветка (`branch_labels = qa`) и отдельный запуск `ns_qa`.
6. **procrastinate**: схему и её миграции ведёт сама библиотека; запуск — тем же контейнером миграций, до выката кода.
   - *Реализация (шаг 1, 2026-12-17):* миграция Alembic `0007_procrastinate_queue` применяет закреплённую копию `procrastinate/sql/schema.sql` версии 3.12.0 (`backend/migrations/sql/procrastinate-3.12.0.sql`) в схеме `procrastinate`. Библиотека обращается к своим объектам без схемы, поэтому `search_path = procrastinate` закреплён на всех функциях схемы (триггеры работают в любом соединении), а соединения воркера открываются с тем же `search_path`. Обновление procrastinate — новая миграция с SQL-миграциями библиотеки между версиями и повтором закрепления `search_path` (`CREATE OR REPLACE FUNCTION` его сбрасывает).

---

## 18. Бэкапы и восстановление с учётом UNLOGGED

**Цели (D-15, digest §5.6):** RPO ≤ 15 мин (WAL, `archive_timeout = 60s`), предел ≤ 24 ч; RTO ≤ 4 ч, предел ≤ 8 ч; restore-test еженедельно (он же репетиция DR, DigitalOcean — [10](10-infrastructure-devops.md)). pgBackRest 2.60.x, repo1 (Hetzner Object Storage) и repo2 (второй провайдер). **PITR-бэкапы (repo1, repo2) хранятся 14 дней `[E]`** (S5-65): полный еженедельно + diff ежедневно + WAL; срок задаётся здесь и в [10](10-infrastructure-devops.md).

**Что UNLOGGED меняет.**

| Объект | Бэкап | После краха PG или `restore` |
|---|---|---|
| `rib_view_v{N}`, `as_path_v{N}`, `rib_prefix_v{N}` | Не попадает: pgBackRest убирает данные unlogged-отношений из манифеста, сохраняя init-fork `[V]` (проверено по исходникам pgBackRest через Context7) | Таблицы существуют, пусты `[V]` (PG: «automatically truncated after a crash or unclean shutdown»; восстановление из init-fork) |
| `current_rib_version` | Не попадает (UNLOGGED-singleton) | Пуст вместе с таблицами → `DATA_REBUILDING` до пересборки без дополнительных проверок (8.3, S5-62) |
| `edge.rate_limit_gcra` | Не попадает | Пуст: лимиты начинаются с нуля. Допустимо только для слоя L2 (окно — секунды и минуты `[E]`); **лимиты на цель** — в логируемой `measurements.target_rate_limit`, переживают крах и восстанавливаются PITR (9.5) |
| `prefix_origin`, `as_adjacency`, `data_release`, `rib_version`, остальное | Попадает (WAL) | Восстанавливается PITR |

**Следствия и правила.**

1. **RPO не распространяется на RIB-вид** — он производный. **RTO** включает его пересборку: из MRT-кеша (≤ 72 ч) или свежей загрузки; «сборка» — от начала скачивания набора путей до смены UNLOGGED-указателя, порог 30 мин, цель 25 мин (G0-10, S6-26; бюджет — 8.4) `[E]`. Пока она идёт, работают карточки, поиск, карта и справочники, а маршруты отвечают `DATA_REBUILDING`.
2. **Штатные остановки без «unclean shutdown».** Любой нештатный стоп PG (OOM-kill, `docker stop` по тайм-ауту, перезапуск VM) очищает все UNLOGGED-таблицы (PG docs `[V]`). Поэтому у accessory `postgres` в Kamal/Compose нужен достаточный `stop_grace_period`, а `oom_score_adj` для PG — защищённый (D-02). Параметры — [10](10-infrastructure-devops.md). Корректный `stop` и перезапуск данные UNLOGGED сохраняют, а `restore` из бэкапа — нет; поэтому RIB-вид всегда считается эфемерным.
3. **Пересборка после рестарта автоматическая:** при старте `worker-ingest` и затем раз в 10 мин сверяет `rib_version` и `current_rib_version` (8.3): `published` без данных → `lost`, незавершённая `building` удаляется; ставит задачу `rebuild_rib` (цепочка: найти последние файлы в MRT-кеше → `COPY` → индексы → публикация). Ответ `DATA_REBUILDING` к этому моменту уже отдаёт API.
4. **Restore-test** (D-15, D-25) проверяет: (а) восстановление и запуск; (б) RIB-таблицы пусты, маршруты отвечают `DATA_REBUILDING`; (в) пересборка из кеша проходит; (г) миграции применяются на копии; (д) повторная обработка отзывов, удалений аккаунтов и `opt_out` (п. 5; шаг `reapply_withdrawals` проверяется на восстановленной копии, в том числе по записям `audit_event` из WORM-выгрузки); (е) наличие и checksum невосстановимых объектов во втором провайдере.
5. **Отозванные источники, удаления и бэкапы (S5-65, T-06-14).** Данные отозванного источника удаляются из живой БД не позже чем за 1 рабочий день и остаются в бэкапах **не дольше 14 дней `[E]`**. После любого restore, **до открытия трафика**, выполняется шаг `reapply_withdrawals`: (а) повторное удаление по реестру отозванных источников — `data_source.status = 'withdrawn'`, `license_grant.revoked_at`, `artifact.withdrawn_at`; (б) повторное применение **удалений аккаунтов** (обнуление связи «пользователь — измерение», S5-74; удаление snapshot'ов автора, S6-22; сессии) и **записей `opt_out`**, включая K4. Источник для (б) — события `audit_event` из WORM-выгрузки во втором провайдере за период после точки восстановления. Допустимость такого хранения проверяет юрист в SP-01. Подтверждение — тест отзыва на восстановленной копии.
6. **QA-схемы и бэкапы.** pgBackRest копирует весь кластер, в том числе `qa_pdb`: PeeringDB AUP регулирует хранение (R2-3) — удаление `qa_pdb` при отказе не стирает данные из бэкапов до ротации (≤ 14 дней). Если юрист в SP-01 требует «без хранения в бэкапах», `qa_pdb` в prod-кластере не создаётся — только в локальном dev. `qa_caida` — CAIDA Public AUA: лицензия terminable, обязанности удалять копии нет; коммерческое использование — `[U]`, заключение юриста (16.1).
7. **Невосстановимые объекты** (снимки справочников, архив сводок измерений, эталон геолокации, ключи шифрования) дополнительно реплицируются во второго провайдера с ключами без права удаления (D-06, DEVOPS-7).

---

## 19. Что создаётся в какой фазе

| Фаза | Схемы и таблицы |
|---|---|
| Phase 0 (SP-03, SP-04, SP-05 — walking skeleton) | `sources.*` (минимум: источники RIS/RouteViews, `dataset_version`), `routing`: `vantage_peer`, `rib_version`, RIB-таблицы, `as_adjacency`, `prefix_origin`; замеры G0-10; код пишется по стандартам prod. Остальные spike'и — одноразовый код |
| 1a | Все `sources` (включая `data_release`, `license_policy_state`), `catalog` (без `cable`, наполнение — по G0-6; `osm_telecom_object` — слой OSM, при любом исходе G0-6/G0-9), `routing` (включая `rpki_vrp`, пустые `as_rel`, `org_group`), `geo.ip_geo_dbip` (S5-37), `routes.route_snapshot`, `history` (`watchlist`, `prefix_b_log`), `tiles`, `search`, `edge` (`rate_limit_gcra`, `idempotency_key`, `audit_event`, `counter_daily`); `qa_pdb` — по условию C-07′ |
| 1b | `identity.*` (включая `oauth_state`), `measurements.*` (включая `target_policy_range`, `target_rate_limit`, `opt_out_request`), `geo.cloud_region_metro` и `geo.cloud_provider_asn` (до `hop_geo`: на них FK), `geo.hop_geo`, `geo.calibration_pair` (тип `path`), секции `measurement_hop` и др.; `route_snapshot.author_user_id` заполняется для вошедших |
| Phase 1.5 | `geo.geo_reference`, `geo_method_calibration`, `ixp_member_locality`, `probe_position_check`; `calibration_pair` типа `geo`; `qa_caida`; `as_rel` наполняется shadow-инференсом (только в `qa_caida`); кабельные кандидаты |
| Phase 2 | `history.path_epoch` (backfill из RIB-архивов RIS и RouteViews; S6-40); публичные `as_rel`; `agg_link_geo_hint`, `agg-*` MV; интерфейс истории |
| Phase 3 | `api_key`; сущности плана, подписки и биллинга — через ADR до лицензионного гейта (S5-72); ClickHouse — только по условию №21 |

---

## 20. Проверки на уровне БД (CI)

Вклад в fitness-функции ADF §2.6 (владелец — [05](05-system-architecture.md)); здесь — что должна обеспечивать схема.

1. **Реестр на уровне значений.** Для каждого публичного значения (`hop_geo`, `measurement_hop.ip_asn_source`, `measurement_hop.dbip_country`, `org_group`, `catalog.ixp` и `facility` (позиция), `route_snapshot`, `search_entry`) `source_set` непуст, содержит существующие `source_id`, и класс вывода принадлежит **пересечению множеств `display_scope` всех листовых предков** (проверка по множеству классов, S5-15; `none`/`internal` → пустое множество). Позиция IXP — `source_set` = {`ixf:<ixp>`, GeoNames} (7.2).
2. **Невосстановимость непубличных.** Источники `none`/`internal` не входят в `source_set` ни одного публичного значения.
3. **Тест невмешательства.** Публичные результаты побайтно совпадают с непубличными источниками в фикстуре и без них — после нормализации `snap_id`, `measurement_id`, временных меток (R2-6). Реестр `/v1/sources` — по отдельному правилу.
4. **Изоляция QA.** Роли `ns_api`, `ns_ingest`, `ns_measure` не имеют `USAGE` на `qa_*`; `ns_qa` имеет в prod только `SELECT` на `routing.as_adjacency`, `routing.prefix_origin`, `routing.org_group` (и `ip_prefix` как справочник ключа) и никаких иных привилегий; направление — только prod → QA (S5-64).
5. **Тест отзыва.** Имитация отзыва → артефакты пересобраны, `artifact.withdrawn_at` проставлен, значения скрыты, запись в audit.
6. **Контракт профиля.** *Профиль MVP:* `hop_geo`: `position_basis = cloud_region`, `radius_basis = rtt_bound`; центр = `cloud_region_metro[anchor_provider, anchor_region_code].metro_geom`; `radius_km` = 100 × RTT_min + `u_anchor_km` (± 1 км), RTT_min — из того же MTR; `radius_km ≤ 300`; нет `radius_basis = gross_floor`; нет `method` по rDNS/DB-IP с `center`, нет позиций по заявленной позиции и в городе IXP; `CHECK`'и `hop_geo_center_method`, `hop_geo_anchor_region`, `hop_geo_mvp_profile` на месте; золотой набор записанных MTR (08 §9.2). *Калиброванный профиль (Phase 1.5):* условный `CHECK` (≤ 300 только при `rtt_bound` и `calibration_version IS NULL`); калиброванные радиусы — по ADF §5.6, пара с медианным радиусом > 500 км не позиционирует.
7. **UNLOGGED.** RIB-таблицы, `current_rib_version`, `rate_limit_gcra` — `relpersistence = 'u'`; всё остальное — `'p'` (в том числе `measurements.target_rate_limit`, `data_release`, `license_policy_state`, `rib_version`). Падение PG в тесте → `DATA_REBUILDING`, не пустой ответ; лимиты на цель после restore сохранены.
8. **Миграции.** `alembic check` без дрейфа; forward-only цепочка на копии из restore-test; все `CREATE INDEX` на таблицах, не создаваемых в этой же миграции, — `CONCURRENTLY`.
9. **Ссылочная целостность без FK.** `measurement_hop` → `measurement`, `source_set` → `data_source`: ежедневная проверка осиротевших строк.
10. **Роли и конфигурация.** Множество ролей кластера (`pg_roles`) и имена в `DATABASE_URL` конфигурации Kamal совпадают с нормативным перечнем 16.2 (`ns_migrator`, `ns_api`, `ns_ingest`, `ns_measure`, `ns_qa`, `ns_monitor`, `ns_audit_reader`, `m_<module>`); лишние и недостающие роли — ошибка CI.
11. **Публикация RIB-вида и расширения.** Валидация: 0 ASN ≥ 2³¹ в `as_path_v{N}`; есть `ANALYZE`; `btree_gist`-индексов по `inet`/`cidr` нет (`pg_index`/`pg_opclass`); `rpki_vrp` содержит не более двух снимков на TAL.
12. **Связь «пользователь — измерение».** Нет `measurement.user_id` старше 12 мес.; сводка `summary` не содержит `user_id`; после удаления аккаунта — нет строк `measurement` и `route_snapshot` с его идентификатором.

---

## 21. Замечания к утверждённым решениям

Решения не изменены; замечания сообщены архитектору (источник — ADF, digest, соседние документы).

| № | Серьёзность | Где | Замечание | Предложение | Итог |
|---|---|---|---|---|---|
| 1 | minor | D-26, `as_path_v{N}.asns int[]` | ASN — 32-бит без знака; `int` вмещает до 2³¹−1. Публичные ASN сейчас ниже этого значения `[E]`, а спецдиапазоны (в том числе 4 200 000 000+) вырезает санитизация (D-12), поэтому на практике безопасно. Но гарантия — только правило ingest | В валидации публикации (шаг 3 D-26) проверять `max(asn) < 2³¹`; при срабатывании — отклонить версию. Запасной вариант — `bigint[]` (рост размера `as_path_v{N}`, замер SP-03) | **Решено в ревизии 4: S5-08.** `int[]` подтверждён (экономия памяти data-VM, S5-68); санитизация D-12 дополнена bogon-фильтром по реестру IANA AS Numbers; валидация публикации — 0 ASN ≥ 2³¹, иначе версия отклоняется (8.4); `bigint[]` (≈ +0,3–0,4 ГБ на версию) — условие пересмотра №39. Исправлено в документе. |
| 2 | minor | ADF §3.1–3.4: `prefix_origin` «интервалы», разрешение 8 ч; `stage2/data.md`: `valid daterange` | `daterange` хранит сутки и не передаёт разрешение 8 ч. Для `as_adjacency` (24 ч) тип подходит | `prefix_origin.valid` — `tstzrange` (8.2). Код и API читают с этим разрешением | **Решено в ревизии 4: S5-60.** `prefix_origin.valid` — `tstzrange` (8 ч), `as_adjacency.valid` — `daterange` (24 ч); интервальные таблицы ключуются `prefix_id bigint`, `EXCLUDE` через `btree_gist` по `bigint` и диапазонам (S5-26). Исправлено в документе (8.2, 8.5). Закрыто. |
| 3 | minor | ADF §3.3 ER: `HOP_GEO(measurement_id, hop_idx, …)` | У измерения до 3 probes, `hop_idx` повторяется — ключ неоднозначен | Добавлен `result_index` (в API `vantage_point` уже есть «индекс результата», 07). Отразить в ER ADF | **Решено в ревизии 4: S5-61.** Ключ `measurement_hop` и `hop_geo` — `(measurement_id, result_index, hop_idx[, created_at])`; ER (основная и provenance) и DDL приведены (9.2, 10.1, раздел 4). `result_index` — в ответах hop'ов и в `route_id` measured (07). Закрыто. |
| 4 | minor | D-26, FR-13 | Не сказано, где лежит `current_rib_version`. В логируемой таблице указатель переживает крах, а таблицы RIB-вида — нет, и API вернул бы пустой результат вместо `DATA_REBUILDING` | Указатель — UNLOGGED (8.3) + сверка `rib_version` при старте `worker-ingest` | **Решено в ревизии 4: S5-62.** `current_rib_version` — UNLOGGED-singleton; реестр `rib_version` (logged) со статусами `building`/`published`/`lost`/`dropped` и сверкой при старте `worker-ingest` и раз в 10 мин (8.3); «цель в RIB» и IP→AS — по logged `prefix_origin`, при его возрасте > 24 ч — 503 `DATA_REBUILDING`. Закрыто. |
| 5 | minor | ADF §3.4 п. 5, `path_epoch` | `path_id` из `as_path_v{N}` живёт, пока жива версия (≥ 10 мин после смены), а эпохи — годы. Хранить `path_id` в `path_epoch` нельзя | `path_epoch.asns int[]` + `path_hash` (13.3) | **Решено в ревизии 4: S5-63.** `path_epoch` хранит `asns int[]` и `path_hash`; с S6-40 — Phase 2 backfill, в 1a — журнал `prefix_b_log` (13.3). Закрыто. |
| 6 | minor | ADF §4.2 (ROV в карточке Prefix), §6.1 (RPKI VRP), §3.2 | Источник RPKI и ROV есть, сущности для VRP в §3.2 нет | Добавлена `routing.rpki_vrp` (8.5), профиль на каждый TAL | **Решено в ревизии 4: S5-63, S5-31.** `routing.rpki_vrp` (BC3): `prefix`, `max_length`, `asn`, `tal`, `source_date`; хранятся текущий и предыдущий снимки; источник — архив RIPE NCC через egress-proxy (8.5). Условия архива и ARIN RPA — SP-01 `[U]`. Закрыто. |
| 7 | nit | ADF §2.2: BC5 включает `ip_geo_dbip`; §3.2 и digest § 3 её не называют; `cloud_region_metro` (G0-5) нигде не названа как сущность | Обе таблицы добавлены в BC5 (10.2–10.3) | **Решено в ревизии 4: S5-63, S5-37.** `geo.ip_geo_dbip` — BC5, 1a; `geo.cloud_region_metro` — BC5, 1b (≈ 100–150 строк вместе со списком AS провайдеров — `cloud_provider_asn`, T-06-05). Закрыто. |
| 8 | minor | ADF §3.1 «QA»: «join с prod запрещён на уровне ролей; наружу — только агрегированные метрики» | Сверка shadow-инференса с CAIDA (C-03) и QA охвата группировки требуют prod-данных и QA-данных рядом. Как входы попадают в QA, не определено | Передача через файлы в object storage; `ns_qa` без прав на prod (16.1). Альтернатива — `SELECT` у `ns_qa` на `routing.as_adjacency` (чтение prod → QA), если архитектор считает «join» допустимым в этом направлении | **Решено в ревизии 4: S5-64.** Данные передаются только prod → QA: `ns_qa` получает `SELECT` на `as_adjacency`, `prefix_origin`, `org_group`; роли prod к `qa_*` доступа не имеют; наружу — агрегированные метрики; файловая передача не нужна (16.1). Закрыто. |
| 9 | minor | ADF §3.1 «QA» и D-29: «бэкапы с данными отозванного источника — отдельный срок ротации» | Срок не указан; `qa_pdb` в кластере попадает в бэкап pgBackRest целиком. AUP PeeringDB ограничивает хранение (R2-3) | Согласовать срок ротации с юристом и [10](10-infrastructure-devops.md); если юрист требует «нет хранения», `qa_pdb` — на отдельном эфемерном инстансе вне бэкапа (это не новое решение, а условие SP-01) | **Решено в ревизии 4: S5-65.** PITR-бэкапы 14 дней `[E]`; отозванные данные из живой БД — ≤ 1 рабочий день, из бэкапов уходят ≤ 14 дней; после restore повторное удаление до открытия трафика; ветка `qa_pdb` — только в dev, если юрист (SP-01) требует «без хранения в бэкапах» (раздел 18). Допустимость проверяет юрист. Закрыто решением; проверка — SP-01 → 15 §9 вопрос 12. |
| 10 | minor | D-29, ADF §2.6: «класс вывода ∈ ∩ разрешённых классов» | Не определено, вложены ли классы `per_object` ⊂ `aggregate` ⊂ `bulk` или независимы | Таблица `display_scope_class` как данные (6.1); значения — к согласованию с security и infra | **Решено в ревизии 4: S5-15.** `display_scope` по режиму — множество классов ⊆ {`per_object`, `aggregate`, `bulk`} либо `none`/`internal`; вложенности нет; правило lineage — пересечение множеств предков; таблица `display_scope_class` не нужна, `[U]` снят (6.1). Закрыто. |
| 11 | minor | 16.1, S5-64: `ns_qa` — `SELECT` на `as_adjacency`, `prefix_origin`, `org_group` | `prefix_origin` ключуется `prefix_id`: без справочника `ip_prefix` у QA нет самого префикса | В 16.1 и 16.2 добавлен `SELECT` на `routing.ip_prefix` как справочник ключа (расширение перечня S5-64) | Исправлено в документе; прошу архитектора подтвердить расширение перечня. Остаётся открытым → [15-risks-and-limitations.md](15-risks-and-limitations.md) |
| 12 | minor | S6-20: «признак stub-AS (флаг или индекс)» | Выбор между флагом и индексом оставлен открытым | `autonomous_system.is_stub boolean`, пересчёт при публикации топологического набора; определение stub — 11 §4.10 | Исправлено в документе (8.1); определение — 11 |

---

## 22. Открытые вопросы

| № | Вопрос | Кто решает | Ссылка |
|---|---|---|---|
| 1 | Какие поля карточки Prefix/IP отдаются при `DATA_REBUILDING` (таблица 8.6) и используется ли запасной LPM по `prefix_origin` для `TARGET_NOT_IN_RIB`. **Решено в ревизии 4 (S5-62):** «цель в RIB» и IP→AS — по `prefix_origin`; при его возрасте > 24 ч — 503 `DATA_REBUILDING` | 07, 08 | FR-13; 07 №11 |
| 2 | Подтверждение `SET LOCAL ROLE` или пулов; роль БД на процесс (S5-35: разделение модулей — граница кода, не безопасности) | 05, 10 | FR-15 (а) |
| 3 | Вложенность классов вывода (6.1, замечание 10). **Решено в ревизии 4 (S5-15):** классы не вложены, `display_scope` — множество классов | — | D-29, D-08 |
| 4 | Срок ротации бэкапов для отозванных источников и допустимость `qa_pdb` в бэкапе (замечание 9). **Решено в ревизии 4 (S5-65):** 14 дней `[E]`; допустимость проверяет юрист в SP-01, при отказе `qa_pdb` — только в dev | юрист (SP-01), devops (10) | R2-3; 11.2 №21 |
| 5 | Нужно ли обезличивать `measurement.target_ip` и `user_id` после 90 дней (минимизация, DSAR «у провайдера не удаляется»). **Решено в ревизии 4 (S5-74):** `user_id` и связь в `credit_ledger` обнуляются через ≤ 12 мес. `[E]`, сводка без идентификаторов аккаунта; `target_ip` — бессрочно, подтверждение юристом в SP-09 (DPIA) | security (11), юрист (SP-09) | D-31 |
| 6 | Условия использования таблицы регионов облачных провайдеров (источник `cloud_regions`); `data_source` с профилем | infra (03), SP-01 | 11.2 №23 (по смыслу) `[U]` |
| 7 | Создание `api_key` в MVP или только в Phase 3 (по умолчанию — Phase 3; сущностей биллинга в MVP нет, S5-72) | backend (07), 12 | BC10; D-19 |
| 8 | Размер DB-IP Lite после загрузки, число диапазонов | SP-05, первая загрузка | `[U]` |
| 9 | Число различных `as_path` на версию, фактический размер RIB-вида и индекса `(prefix, peer_id)`; нужен ли INCLUDE `path_id` | SP-03 (G0-10) | 11.1 №6 |
| 10 | Размер watchlist: нижняя оценка `path_epoch` ≈ 1 ГБ за 5 лет при 10⁴ префиксах | SP-07 | 11.2 (история) |
| 11 | Подтверждение формата `provider_measurement_id` и nonce для Atlas; возможность Globalping хранить метку | routing (08), SP-02 | 11.2 №1 |
| 12 | Совместимость PG 18 + PostGIS 3.7 + кастомный образ; `btree_gist` (только `bigint`/`int` и диапазоны) и `pg_trgm` в нём | SP-11, devops | 11.2 №15; 11.1 №14 |
| 13 | Число `peer_id` (topology + path) укладывается в `smallint` ≤ 32 767 | SP-03 | `[E]` |
| 14 | Транзакционный defer procrastinate на соединении psycopg 3 из пула (ADF R5) | SP-03 | FR-8; 11.2 №27; [05](05-system-architecture.md), [15](15-risks-and-limitations.md) |
| 15 | Числовая цель доступности (%) в ADF не утверждена; влияет на допустимое окно пересборки RIB-вида. **Решено в ревизии 4 (IR15-4):** SLA в MVP нет; внутренний SLO origin API 99,0% за 30 дней `[E]` | архитектор / Stage 6 | digest §5.6; [10](10-infrastructure-devops.md), [15](15-risks-and-limitations.md) |
| 16 | Условия архива VRP RIPE NCC и применимость ARIN RPA (`rpki_vrp`, 8.5) | юрист, SP-01 | S5-31 `[U]` |
| 17 | Какой CAIDA AUA применим к архиву PeeringDB; коммерческое использование CAIDA Public AUA (16.1, 13.1) | юрист, SP-01 | 03 §6.3 `[U]` |
| 18 | Доступность RIB-архивов RIS и RouteViews за нужный период для backfill `path_epoch` (13.3) | SP-07 | S6-40 |
| 19 | Допустимость хранения `contact_email` в `opt_out_request` и срока (9.5) | юрист, SP-09 | 11 §4.11 |

---

## 23. Источники

**Файлы research.**

- `research/stage4/architecture-decisions-final.md`: §2.2, §2.4, §2.6, §3.1–3.6, §4.2, §5.6, §6.1, §7.1; D-06, D-07, D-12, D-22, D-25, D-26, D-28, D-29; реестр 10.5 (DATA-1…DATA-12), 10.12–10.16, 11.1, 11.2; «Ревизия 1/2/3/4» (S5-xx, S6-xx).
- `research/stage4/handoff-digest.md` — числа, термины, ловушки согласованности.
- `research/stage2/data.md` §3.2–3.9 (объёмы, ключи, модель provenance, интервалы, retention).
- `research/stage3/review-data.md`; `research/verification/data.md`; `research/stage3/discussion-log.md` (C-02, C-03, C-07′).
- `research/00-master-prompt.md` §5.3 (сущности ТЗ).

**Первичные источники.**

- PostgreSQL 18, `CREATE TABLE` (UNLOGGED): https://www.postgresql.org/docs/18/sql-createtable.html `[V]`
- PostgreSQL 18, Release Notes («Disallow unlogged partitioned tables»): https://www.postgresql.org/docs/18/release-18.html `[V]`
- PostgreSQL 18, Initialization Fork: https://www.postgresql.org/docs/18/storage-init.html `[V]`
- PostgreSQL 19, GiST (`inet_ops` не default): https://www.postgresql.org/docs/19/gist.html `[V]` (по `verification/data.md`)
- PostgreSQL 19, Release Notes (`btree_gist`, `pg_upgrade`): https://www.postgresql.org/docs/19/release-19.html `[V]` (по `verification/data.md`)
- pgBackRest, исключение unlogged-отношений из манифеста (`src/info/manifest/manifest.c`): https://github.com/pgbackrest/pgbackrest/blob/main/src/info/manifest/manifest.c `[V]` (Context7)
- CAIDA AUA: https://www.caida.org/about/legal/aua/ `[V]` (по `verification/data.md`); CAIDA Public AUA: https://www.caida.org/about/legal/aua/public_aua/ `[V]`
- PeeringDB AUP: https://www.peeringdb.com/aup `[V]` (по `verification/data.md`)

**Stage 6.** Факты ревизии 4 (диапазон распределённых ASN на 2026-12-15, архив VRP RIPE NCC, блокер `pg_upgrade` для `btree_gist` по `inet`) перенесены из ADF и `handoff-digest.md` с их маркировкой; в веб повторно не проверялись.

**Проверка фактов в этом документе.** Context7 использован для двух фактов (PG 18 UNLOGGED и partitioned; pgBackRest и unlogged). `[V]` остальных фактов перенесены из ADF и `verification/data.md`; повторно в веб не проверялись. Соглашения по DDL (разделы 1–2, 5–13, 16–17) — уточнения Stage 5 и инженерные оценки `[E]`.
