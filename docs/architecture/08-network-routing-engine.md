# 08. Network Routing Engine: BGP, traceroute, анализ и сравнение маршрутов, алгоритмы

| Документ | Владелец (агент) | Модель | Дата | Статус | Основание |
|---|---|---|---|---|---|
| `08-network-routing-engine.md` | `netscope-routing-engineer` | Claude Opus | 2026-12-15 | Stage 6 — финальная редакция (2026-12-15) | D-07, D-10, D-11, D-12, D-21, D-22, D-26, D-27, D-30; C-01, C-03, C-05, C-07′, C-09, C-10; ADF §3.4, §4.4, §5.1–5.10, §2.6, §6.1, §6.3, §7.1, §7.6; реестр 10.2 ROUTING; FR-4…FR-6; R2-1, R2-2, R2-5; R3-1…R3-6; «Ревизия 3»; ревизия 4 (10.15, 10.16) |

## 0. Как читать этот документ

- **Аудитория** — команда, которая начинает Phase 0. Документ описывает, *что* считает движок маршрутов и *по каким правилам*. Схемы таблиц — в [06-database-design.md](06-database-design.md), контракт API — в [07-api-design.md](07-api-design.md), отрисовка — в [09-frontend-map-architecture.md](09-frontend-map-architecture.md).
- **Источник истины** — [research/stage4/architecture-decisions-final.md](research/stage4/architecture-decisions-final.md) (далее ADF), ревизии 3 и 4. Реестры 10.12–10.16 и разделы «Ревизия 1/2/3/4» имеют приоритет над текстом разделов 1–9 ADF; из ревизий действует более поздняя. Решения ревизии 4 (реестры 10.15 и 10.16) в документ внесены в Stage 6; ссылки вида «S5-xx» и «S6-xx» — номера этих реестров.
- **Маркировка:** `[V]` — первоисточник; `[S]` — вторичный источник; `[U]` — не подтверждено, проверить до реализации; `[E]` — инженерная оценка. Метки перенесены из источников. Числа `[E]` калибруются в Phase 0 и не являются гарантиями.
- **«Уточнение Stage 5»** — детализация в зоне routing, согласованная с утверждёнными решениями, но в ADF явно не записанная. Действует, если не противоречит ADF: тексту, реестрам 10.12–10.16 и разделам «Ревизия N» (правило S6-12). Не действует, в частности, численный confidence в MVP (S6-41, раздел 10). Перечни раздела 3.5 нормативны: их задаёт этот документ, [07-api-design.md](07-api-design.md) ссылается на них (S5-58). Ошибки и противоречия утверждённых решений собраны в разделе 20, а не исправлены молча; в Stage 6 у каждого пункта записан итог.
- **Обозначения** — по глоссарию [research/stage4/handoff-digest.md](research/stage4/handoff-digest.md) §6. Совпадающие буквы уточняются: «точка A», «точка B» (конечные точки); «фактор B» (confidence); «уровень B (лицензия)»; «уровень L3 (подстановка)».
- **Probe-якорь** — probe с проверенной позицией по системному тегу облачного региона (`position_basis = cloud_region`, `anchor_kind = probe_anchor`; раздел 9.2). Не путать с RIPE Atlas anchors (Phase 2), с запрещёнными географическими якорями D-30 (раздел 2.1 п. 3) и с якорями LOD (PERFORMANCE-10).
- **Метод.** Прочитаны `handoff-digest.md`, разделы ADF по карте §8 выжимки (§3.4, §5 целиком, D-07, D-10…D-12, D-21, D-22, D-26, D-27, D-30, 10.2, 10.12–10.14, «Ревизия 1–3»), `stage2/routing.md` вместе с исправлениями, `verification/routing.md`, `stage3/review-routing.md`, протокол `stage3/discussion-log.md` (C-03, C-05, C-07, C-09, C-10), `stage2/geospatial.md` §3.4 и три проверки `stage4/independent-review-final*.md`. **Context7** — сверка OpenAPI Globalping (`api.globalping.io/v1/spec.yaml`): опция MTR `packets`; статистика hop'а `min/avg/max/stDev/jMin/jAvg/jMax/loss` и массив `timings[]`; у hop'а есть собственная разметка `asn[]`; повтор тех же probes через `id` измерения в `locations`; автоматические системные теги облачного региона и провайдера; результаты хранятся до ≈ 6 мес.; опрос результата — не чаще раза в 500 мс; в реальном времени обновляются только первые 5 тестов `[V]`. **WebSearch и WebFetch не понадобились**: новых внешних фактов сверх проверенных fact-checker'ом и рецензентами документ не вводит. **Serena не применялась**: работа идёт только с Markdown, кода нет.
- **Метод Stage 6 (2026-12-15).** Сверка с ADF «Ревизия 4» (части 1 и 2), реестрами 10.15 и 10.16, разделом «Изменения ревизии 4» выжимки и замечаниями аудита Stage 6 (`research/stage6/triage-routing-sources.md`, RS-08-01…RS-08-10). **WebFetch** `[V]`: страница RouteViews «Commercial Terms of Use for RouteViews BGP Data Services» — CC BY 4.0, упоминания BY-SA на странице нет; отчёты potaroo AS 2.0 на 2026-12-14 — IPv4: 298 100 уникальных путей с prepending, 80 167 AS, 1 094 157 активных записей; IPv6: 159 686, 38 334, 270 362. Факты о реестре IANA AS Numbers взяты из проверки ADF «Ревизия 4» `[V]`. **Context7** не применялся: фактов об API библиотек правки не вводят. **Serena** не применялась: правится только Markdown.

## 1. Резюме

1. **«Маршрут между двумя произвольными IP» из открытых данных получить нельзя.** Открыто наблюдаем только логический путь (BGP AS path) у peer'ов коллекторов RIS и RouteViews. Измеренный путь существует только из точки измерения рядом с A. Физический путь — всегда реконструкция.
2. **Три типа маршрута не смешиваются:** `logical_observed` (1a), `measured` с полем `geo_projection` (1b), `physical_inferred` (зарезервирован, Phase 1.5). `logical_inferred` — Phase 2. Сравнение разных `kind` идёт только через `projection`, и надёжная общая гранулярность у логического и измеренного путей — только AS.
3. **Ядро 1a — собственный RIB-вид** (D-26): 60 IPv4 + 40 IPv6 full-feed сессий, UNLOGGED-таблицы на версию, обновление не реже раза в 8 ч. Путь из A — это наблюдение у peer'а, а при его отсутствии — честная подстановка S0–S4 с потолком итогового уровня.
4. **Измерение 1b** — MTR через Globalping, 3 probes, подбор по умолчанию до уровня L3 (подстановка); при равном уровне L предпочитается probe-якорь (IR15-1). IP→AS для hop'ов: IX-F allowlist → `prefix_origin` выпуска данных → iptoasn. Ложные транзитные AS ловит правило `UNCONFIRMED_HOP_AS` в редакции R3-6 с граничными случаями ревизии 4 (S5-05).
5. **Геопроекция MVP — физический профиль** (R3): диск hop'а только как RTT-граница от probe-якоря с системным тегом облачного региона, ≤ 300 км. Hop из LAN IXP получает такой же диск на общих основаниях и подпись IXP; позиции в городе IXP нет никогда (S6-29). rDNS — сырой PTR из результата Globalping, DB-IP — страна текстом, остальное — список. В 1b «путь на карте» не обещается: «список hop'ов с подсказками; диски — где есть облачный якорь» (IR15-1). Калиброванный профиль с эталоном E1–E5 — пакет Phase 1.5 «Геокалибровка» с gate G1.5-geo.
6. **Confidence в MVP — порядковая шкала по таблице правил**, без численного `score` (S6-41): база по классу доказательства, флаги маршрута, элементные флаги, потолок репрезентативности. Репрезентативность — потолок итогового уровня, а не слагаемое. Числовой индекс (факторы B, F, A, M; G — только в confidence узла геопроекции) — Phase 2 после калибровки (условие №41).
7. **Сравнение** на backend: нормализация последовательностей (без prepending, AS_SET, route server'ов; свёртка siblings; исключение hop'ов A–X–B), Jaccard и LCS/Myers, общие элементы с уровнем совпадения, окно `observed_at`. В 1a — уровень AS, в 1b для измеренных путей — IXP, город (метро якоря, одноплощадочный IXP, точка B по geo-IP; S5-01), RTT и доступность; физическая длина — Phase 1.5, стабильность — Phase 2 (S6-18).
8. **Отношения AS** (C-03 = B+): в MVP — только наблюдаемая смежность и `position_stats`. Shadow-инференс AS-Rank — Phase 1.5, публичные `rel_type`, cone и `logical_inferred` — Phase 2.
9. **История** копится с 1a без интерфейса. Пакетные updates по watchlist — Phase 1.5, детектор изменений и RIS Live — Phase 2. «Точки отказа» переименованы в «наблюдаемую зависимость и концентрацию путей» (Phase 3) с меткой «нижняя граница связности».
10. **R2-5:** routing согласен с C-07′ без особого мнения; цену измеряют в SP-05 две обязательные метрики и две вспомогательные (раздел 18). M3 > 10% — утверждённый вход продуктового решения G0-9 (S5-13).

## 2. Что можно получить: типы маршрутов (ТЗ §1 B)

| Тип по ТЗ | `kind` / представление | Из открытых данных | Нужны собственные измерения | Только приблизительно | Фаза |
|---|---|---|---|---|---|
| BGP Route / AS Path | `logical_observed` | Да: наблюдаемые пути к pfx(B) у peer'ов RIS и RouteViews `[V]`. «Путь из A» — только если AS(A) сама peer (S0) или стоит транзитом в чужом пути (S1) | Нет | Если AS(A) не видна коллекторам: путь upstream-кандидата (S2), соседнего peer'а (S3), общий хвост (S4) — с потолком итогового уровня | 1a |
| То же, инференс | `logical_inferred` | Нет: строится по инферированным отношениям | Нет | Всегда; top-k кандидатов, потолок Low. Точное совпадение единственного выведенного пути — 3–35% (RouteScope, данные 2003–2004) `[V]` | Phase 2 (Phase 1.5 — за флагом, условие №11) |
| IP Traceroute | `measured` | Нет для произвольной пары: публичные архивы (Atlas built-in, M-Lab) покрывают только свои пары `[V]` | Да: MTR из probe рядом с A, уровни L1–L5 | AS-путь из traceroute (ошибки IP→AS на IXP и границах), география hop'ов | 1b |
| Network Latency Path | RTT в `measured`; RTT_lb в метриках | Нет | Да: RTT_min и p50 по hop'ам из MTR | Для логического пути — только нижняя граница RTT_lb по расстоянию | 1b (RTT и RTT_lb, ADF §5.8) |
| Physical Infrastructure Path | `geo_projection` у `measured`; `physical_inferred` | Нет: есть только каталоги кабелей и площадок | Помогают, но истины не дают | Всегда. MVP — диски `rtt_bound` у probe-якоря и подписи IXP; кабельные кандидаты — Phase 1.5 не раньше G1.5-geo (раздел 9.5), потолок Low | 1b (геопроекция); Phase 1.5 (кабели) |
| Обратный путь B→A | `direction = b_to_a` | Нет | Отдельное измерение из probe рядом с B | Reverse traceroute без probe у B (revtr 2.0) доступен только внутри M-Lab `[S]` | Вне MVP; в MVP `direction = a_to_b` |
| Альтернативные пути | Набор `PathObservation` в `RouteSet` | Наблюдаемые: разные пути разных peer'ов, несколько U в S2 | Несколько probes одного уровня | Инферированные top-k valley-free, потолок Low | Наблюдаемые — 1a/1b; инферированные — Phase 2 |

**Фундаментальные ограничения** — их скрыть нельзя, их можно только показать:
- traceroute меряет путь от точки измерения; около 47% маршрутов асимметричны на уровне AS (revtr 2.0, выборка M-Lab) `[S]`;
- маршруты коллекторам отдают ≈ 1,1% из ~75 тыс. AS, среди транзитных — 5,9% `[S]`;
- один снимок публичных BGP-данных пропускает 10–20% связей Tier-1/2 и ≥ 85% связей крупных контент-сетей, до 90% их peer-связей (Oliveira et al., ToN 2010; данные 2007–2008) `[V]`;
- невидимые MPLS-туннели — ≈ 16,5% туннелей по репликации 2025 г. `[S]`; geo-IP для роутеров ненадёжен (данные 2017 г.) `[S]`;
- Globalping не отдаёт IP и ID probes, а опции Paris у него нет — уровень L0 (подстановка) и стабильный flow-id недоступны `[V]`, 11.2 №1 `[U]`.

### 2.1. Правило несмешивания

1. У каждого `PathObservation` ровно один `kind`. Гибридных линий без пометки нет.
2. Сегмент маршрута принадлежит одному `kind`. Смешанный `kind` в сегменте ловит контрактный тест (ADF §2.6).
3. Логический путь не получает географию ни от геопроекции `measured`, ни от подписей IXP, ни от тегов облачного региона. На карте он рисуется схематичной дугой «схема, не география». Запрещённые якоря: штаб-квартира, страна регистрации, центроид присутствия AS (D-30).
4. Разные `kind` сравниваются только через `projection` (раздел 11). IXP и город на логическом пути — гипотеза с потолком Low, в MVP не сравниваются.
5. Агрегированные связи Phase 2 рисуются только как `link_geo_hint` (`geometry_kind = schematic`, `evidence` ∈ {`shared_ixp`, `shared_facility`}, ≤ Low), а не как `projection` (FR-4).
6. Визуальные семьи (логическая, измеренная, физическая, модификатор `inferred`) задаёт [09-frontend-map-architecture.md](09-frontend-map-architecture.md). Клиент уровень не пересчитывает.

## 3. Каноническая модель `PathObservation` (D-10)

### 3.1. Поля конверта

Нормативная схема — в [07-api-design.md](07-api-design.md) (discriminated union по `kind`, `snake_case`). Здесь — смысл полей и кто их заполняет.

| Поле | Смысл | Заполняет |
|---|---|---|
| `kind` | `logical_observed`, `measured`; `logical_inferred` (Phase 2); `physical_inferred` (резерв) | `routes` |
| `granularity` | IP / router / AS / IXP / city / facility | `routes` |
| `source_endpoint`, `destination_endpoint` | `{requested, effective, resolution_method, substitution}` (раздел 6) | `routes` (D-27) |
| `vantage_point` | BGP: `peer_id`, коллектор. Globalping: `measurement_id` + индекс результата + location, `asn`, `network`, `tags`, без `probe_id`. Для всех: `position_basis` ∈ {`cloud_region`, `declared`; `landmark` — Phase 1.5}, `level` (S0–S4 или L0–L5), `method` | `routes`, `measurements` |
| `observed_at`, `valid_as_of` | У каждого peer — время дампа своего коллектора; у измерения — время результата | ingest, `measurements` |
| `direction`, `dst_prefix_matched` | Направление: `a_to_b`; `b_to_a` — вне MVP; какой префикс B виден у данного peer | `routes` |
| `provenance[]` | Источник, его версия (`dataset_version` источника, BC1), `license_profile`, атрибуция. Версия выпуска данных — в `meta.dataset_version` = `release_id` (раздел 3.3) | все |
| `confidence` | MVP (S6-41): `{level, observation_level, weakest, coverage, basis[]}` — **без `score`**; числовой индекс — Phase 2, аддитивно | `routes` (раздел 10) |
| `representativeness` | MVP: `{level, substituted_from, cap}`; `score` — Phase 2 | `routes` |
| `final_level`, `evidence_class` | min(уровень наблюдения, потолок репрезентативности, потолок по типу) = `confidence.level`; «измерено из X», «наблюдалось у peer Y», «гипотеза» | `routes` |
| `geo_projection` | Только у `measured`: узлы — hop'ы, probe, объекты IXP, точка B (`pos`, `radius_km`, `radius_basis`, `method`, `anchor_kind`, confidence узла) и сегменты с `geometry_kind`, которые ссылаются только на узлы из `nodes` (раздел 9.2) | `geo` (раздел 9) |
| `metrics` | Только у `measured` (1b, S6-18): `reached` — последний ответивший hop совпал с целью; `dst_loss_pct` — loss последнего hop'а из MTR. `distance_lb_km` — Phase 1.5; стабильность и `originated_at` — Phase 2; новые поля добавляются аддитивно | `measurements` |
| `flags` | `flow_stable`, `prepending_removed`, `as_set_present` и т. п. | `routes`, `measurements` |

Геометрию API отдаёт узлами (`pos`, `geo_precision`, `accuracy_radius_m`, `geo_source`, `anchor_kind` — перечень в разделе 3.5) и сегментами с `geometry_kind` ∈ {`schematic`, `great_circle`, `area`, `sea_abstract`, `cable_candidate`}. Densify, разрез по антимеридиану и упрощение по zoom делает клиентский worker (D-30).

### 3.2. `kind` и представления

| `kind` / представление | Фаза | Потолок уровня по типу | Визуальная семья |
|---|---|---|---|
| `logical_observed` | 1a | нет (действует потолок репрезентативности S0–S4) | логическая, схематичная дуга |
| `measured` | 1b | нет (потолок L0–L5) | измеренная |
| `logical_inferred` | Phase 2; Phase 1.5 за флагом | ≤ Low | логическая + модификатор `inferred` (бейдж «?») |
| `physical_inferred` | Phase 1.5 при условиях раздела 9.5 | ≤ Low | физическая |
| `projection` | 1a, только внутри `compare` | наследует источник | на карте не рисуется |

### 3.3. `RouteSet`

- `GET /v1/routes?a=&b=&kinds=&at=&vantage=` возвращает `RouteSet`. Он вычисляется и не хранится. Ответ одинаков для всех и кешируется CDN: TTL 60–300 с только в `Cloudflare-CDN-Cache-Control`, браузеру — `public, max-age=0` + ETag; `s-maxage` не используется (S5-30).
- Статус элемента: `ready`, `pending(measurement_id)`, `unavailable(reason_code)`. Элемент `measured` в `GET /v1/routes` — `ready` только для курируемых целей; иначе `unavailable(MEASUREMENT_NOT_REQUESTED)` + `links.measure` (S5-48, S5-57). Личные измерения читаются через `GET /v1/measurements/{id}`.
- Внешних вызовов в синхронном пути нет. Измерение запускается отдельным `POST /v1/measurements` и приходит асинхронно (раздел 8.4).
- **Версия данных** (ревизия 4, S5-33): `meta.dataset_version` = `release_id` (целое) выпуска `data_release(release_id, rib_version, graph_version, source_versions jsonb, published_at)`. Выпуск создаётся при публикации RIB-вида (`rib_version`, ≤ 8 ч) или графа (`graph_version`, `as_adjacency`, сутки: stub, upstream-кандидаты, уровни L3 и L4). Версии справочников (IX-F, DB-IP, iptoasn, `org_group`, VRP) закрепляются в ближайшем выпуске и отдельного выпуска не создают. `dataset_version` в `provenance[]` остаётся версией одного источника (BC1). Схема — [06-database-design.md](06-database-design.md). ETag = хеш(`release_id`, `policy_epoch`, нормализованный запрос); `policy_epoch` в `route_id` не входит (S5-50).
- **`route_id` обратим, хранилища спецификаций нет** (ревизия 4, S5-47). Логический элемент — `r1.<base64url(канонический spec + ключ элемента)>.<release_id>`; измеренный — `m.<measurement_id>.<result_index>`. `GET /v1/routes/{route_id}` и `compare?ids=` декодируют spec и пересчитывают маршрут на выпуске `release_id`. Если этот выпуск уже удалён, расчёт идёт на текущем, а ответ несёт новый `route_id` и `meta.superseded_route_id`. Долговременная ссылка — только snapshot. Таблица `route_spec`, TTL и очистка не нужны.
- **Канонизация spec** (уточнение Stage 6 в рамках S5-47; routing — владелец перечней раздела 3.5). `a` и `b` — запрошенные значения в канонической форме: IPv4 — десятичная запись без ведущих нулей, IPv6 — RFC 5952, prefix — с обнулёнными битами хоста, ASN — целое; hostname заменяется IP-литералом, выбранным при разрешении, потому что повторный резолв не воспроизводим. `kinds` — отсортированное множество; `at` — UTC с точностью до секунды или отсутствует; `vantage` — значение по грамматике раздела 3.5, по умолчанию явно `auto`. Ключ элемента — `peer_id` для S0 и S3; для S1 — наименьший `peer_id` группы peer'ов с этим суффиксом; ASN U для S2; `tail` для S4. Spec сериализуется как JSON с отсортированными ключами без пробелов и кодируется base64url без выравнивания `=`. Допустимую длину URL `compare?ids=` при 8 id проверяет [07-api-design.md](07-api-design.md).

### 3.4. Пример элемента `logical_observed` (S2)

Пример иллюстративный и следует wire-форме [07-api-design.md](07-api-design.md) §9.3. Документационные ASN (RFC 5398) и адреса (RFC 5737) взяты для наглядности; в реальных данных такие ASN удаляет санитизация (раздел 5.3).

```json
{
  "kind": "logical_observed",
  "route_id": "r1.eyJhIjoiMjAzLjAuMTEzLjEwIiwi….1042",
  "granularity": "as",
  "source_endpoint": {
    "requested": "203.0.113.10",
    "effective": {"type": "ip", "asn": 64500, "prefix": "203.0.113.0/24", "ip": "203.0.113.10"},
    "resolution_method": "lpm",
    "substitution": {"level": "S2", "method": "NEIGHBOR_VIEW", "vantage": {"type": "asn", "asn": 64496}, "banner": null}
  },
  "destination_endpoint": {
    "requested": "198.51.100.7",
    "effective": {"type": "ip", "asn": 64511, "prefix": "198.51.100.0/24", "ip": "198.51.100.7"},
    "resolution_method": "lpm",
    "substitution": null
  },
  "vantage_point": {"provider": "bgp", "collector": "rrc00", "peer_id": 117, "level": "S2", "method": "NEIGHBOR_VIEW"},
  "observed_at": "2026-12-15T08:00:00Z",
  "valid_as_of": "2026-12-15T08:00:00Z",
  "direction": "a_to_b",
  "dst_prefix_matched": "198.51.100.0/24",
  "path": {
    "nodes": [
      {"index": 0, "asn": 64500, "pos": {"lon": 37.62, "lat": 55.76}, "geo_precision": "city",
       "geo_source": "dbip_lite", "anchor_kind": "endpoint_geoip", "role": "source"},
      {"index": 1, "asn": 64496, "pos": null, "geo_precision": "none", "role": "vantage"},
      {"index": 2, "asn": 64499, "pos": null, "geo_precision": "none", "role": "transit"},
      {"index": 3, "asn": 64511, "pos": {"lon": 8.68, "lat": 50.11}, "geo_precision": "city",
       "geo_source": "dbip_lite", "anchor_kind": "endpoint_geoip", "role": "origin"}
    ],
    "segments": [
      {"from": 0, "to": 1, "geometry_kind": "schematic", "role": "attachment",
       "status": "observed_adjacency_choice_not_observed"},
      {"from": 1, "to": 2, "geometry_kind": "schematic"},
      {"from": 2, "to": 3, "geometry_kind": "schematic"}
    ]
  },
  "confidence": {"level": "medium", "observation_level": "medium", "weakest": null, "coverage": 1.0,
                 "basis": [{"code": "CAVEAT_HOT_POTATO", "effect": "info"},
                           {"code": "CAVEAT_REGIONAL_POLICY", "effect": "info"}]},
  "representativeness": {"level": "S2", "substituted_from": {"type": "asn", "asn": 64500}, "cap": "medium"},
  "final_level": "medium",
  "evidence_class": "observed_at_peer",
  "flags": {"flow_stable": null, "prepending_removed": true, "as_set_present": false},
  "provenance": [{"source_id": "ris", "dataset_version": "dv_2026121508", "license_code": "RIPE-NCC-TOS"},
                 {"source_id": "dbip_lite", "dataset_version": "dv_2026120100", "license_code": "CC-BY-4.0"}]
}
```

AS(A) в AS-цепочку U не вписывается: ребро A–U — отдельный сегмент с `role = attachment` и статусом «наблюдаемая смежность; выбор A не наблюдался» (IR-6). В метрики сравнения (число AS, выравнивание) узел `source` при S2–S4 и сегмент-присоединение не входят; при S0 и S1 AS(A) — часть наблюдаемой цепочки.

Позиции `nodes[0]` и `nodes[last]` — позиции конечных точек по правилу S5-66 (раздел 6.4): IP — город DB-IP Lite с подписью «по geo-IP, не проверено»; промежуточные AS позиции не получают никогда (D-30). `confidence` — по таблице правил MVP (раздел 10): S2 → Medium, элементных флагов нет, поэтому `weakest = null`; потолок S2 = Medium. `route_id` сокращён; `1042` — `release_id` выпуска данных.

### 3.5. Перечни для контракта API

**Перечни этого раздела нормативны** (ревизия 4, S5-58): `resolution_method`, `evidence_class`, `basis[].code` и `effect`, `projection.method`, `position_basis`, `anchor_kind`, `city_basis`, состав `position_stats`, грамматику `vantage` и правило `rank` задаёт 08; [07-api-design.md](07-api-design.md) ссылается на них без пометок «иллюстративно `[U]`» и фиксирует wire-форму в OpenAPI. С ADF перечни не расходятся.

**`resolution_method`:**

| Значение | Когда |
|---|---|
| `literal` | IP как есть (точка B у `measured`) |
| `lpm` | IP или prefix → покрывающий префикс и origin по LPM своей RIB |
| `asn` | ввод — ASN (точка A; точка A или B у `measured` — подбор по AS) |
| `asn_origin_prefix` | точка B = ASN у `logical_observed`: выбран префикс origin-AS (с пометкой) |
| `dns` | hostname → все A/AAAA, затем `lpm`; не резолвится или резолвер недоступен → 422 `ENDPOINT_UNRESOLVABLE` (S5-53) |
| `target_policy_pick` | точка B = prefix или ASN у `measured`: адрес предложен сервером (`GET /v1/endpoints/resolve?purpose=measured`, правило TargetPolicy, SP-09) и подтверждён пользователем; `POST /v1/measurements` принимает только литерал и перепроверяет ворота (S5-55) |
| `place_explicit_choice` | точка A = город или страна у `measured` по явному выбору (L4 или L5, FR-5) |

**`evidence_class`:** `observed_at_peer` («наблюдалось у peer Y») — `logical_observed`; `measured_from` («измерено из X») — `measured`; `hypothesis` («гипотеза») — `logical_inferred`, `physical_inferred`, гео-гипотезы.

**`vantage_point.method`:** у логического пути — S-метод (`BGP_SELF`, `OBSERVED_SUFFIX`, `NEIGHBOR_VIEW`, `NEAREST_PEER`, `COMMON_TAIL`); у `measured` — селектор уровня: `asn_city` (L1), `asn` (L2), `sibling_or_single_upstream` (L3), `place_shared_upstream` (L4), `place_only` (L4 по FR-5), `country_eyeball` (L5).

**`projection.method`:** `as_chain_dedup` — логический путь без prepending, AS_SET и route server'ов, со свёрткой siblings; `as_sequence` — измеренный путь, IP→AS `ixf` → `rib` (`prefix_origin` выпуска) → `iptoasn`, без hop'ов шаблона A–X–B и без разрывов; `ixp_label_sequence` — IXP по подписям IX-F; `city_elements_mvp` — элементы «город» только с явным основанием `city_basis` (раздел 11.1, S5-01).

**`position_basis`** (у `vantage_point` и узла probe): `cloud_region` — позиция проверена по системному тегу облачного региона; `declared` — заявленная позиция probe (geo-IP или правка владельца), основанием диска не служит; `landmark` — Phase 1.5 (проверка по ориентирам).

**`anchor_kind`** (у узла с позицией; ADF §5.3, §5.6):

| Значение | Узел | Позиция |
|---|---|---|
| `probe_anchor` | probe-якорь; центр дисков `rtt_bound` | метро региона по `cloud_region_metro` |
| `ixp_fabric` | объект IXP, через LAN которого прошёл путь | мультиточка площадок IXP из IX-F (`geometry_kind = schematic`) |
| `endpoint_geoip` | конечная точка (точка B у `measured`; концы логической дуги) | город DB-IP Lite, подпись «по geo-IP, не проверено» (S5-66) |

У probe с `position_basis = declared` `anchor_kind` не задаётся: узел несёт заявленную позицию с подписью «заявленная позиция, не проверена».

**`city_basis`** (у элемента гранулярности «город» в `compare` 1b; S5-01): `anchor_metro` — метро probe-якоря; `ixp_city` — город площадки одноплощадочного IXP из IX-F, подпись «город IXP, не позиция роутера»; `endpoint_geoip` — город точки B по DB-IP, подпись «по geo-IP». Других оснований нет; город hop'а элементом не бывает.

**`confidence.basis[]`** — объекты `{code, effect, position?}`. `effect` в MVP (таблица правил, S6-41) ∈ {`info`, `cap` — потолок уровня маршрута, `step_down` — уровень маршрута на ступень ниже, `element_low` — элемент ≤ Low и указан в `weakest`, уровень маршрута не меняется, `exclude_from_alignment`}. Числовой индекс Phase 2 добавляет `downgrade_B`, `downgrade_F`, `downgrade_A`, `downgrade_M`; фактор G и `no_G` — только в confidence узла `geo_projection` (S5-03).

| `code` | Когда | `effect` в MVP | `effect` в Phase 2 (числовой индекс) |
|---|---|---|---|
| `CAVEAT_REGIONAL_POLICY` | любой S-уровень; у S1 — несколько разных суффиксов | `info` | `info` |
| `CAVEAT_HOT_POTATO` | S0–S2: показан выбор одного роутера AS | `info` | `info` |
| `CAVEAT_ADD_PATH_AT_COLLECTOR` | сессия коллектора с add-path | `info` | `info` |
| `CAVEAT_SAME_AS_ENDPOINTS` | точки A и B в одной AS | `info` | `info` |
| `DST_PREFIX_MOAS` | у pfx(B) несколько origin AS | `cap` (≤ Medium) | `cap` |
| `AS_SET_PRESENT` | в пути есть AS_SET | `cap` (≤ Medium) | `cap` |
| `UNCONFIRMED_HOP_AS` | правило раздела 8.5 с граничными случаями S5-05 | `element_low`; при шаблоне A–X–B ещё `exclude_from_alignment` | `downgrade_M` (+ `exclude_from_alignment`) |
| `FLOW_UNSTABLE` | подозрение на ECMP для рёбер hop→hop | `element_low` | `downgrade_B`, `downgrade_M` |
| `IP_ASN_MOAS` | `rib`, несколько origin у адреса hop'а | `info` | `downgrade_M` |
| `IP_ASN_FALLBACK` | `iptoasn` | `info` | `downgrade_M` |
| `IP_ASN_SOURCES_DISAGREE` | источники IP→AS дают разные ASN | `info` | `downgrade_A` |
| `DATA_AGE` | RIB-вид старше 10 ч — `step_down`; `measured` старше 30 мин — `info` (подпись возраста) | `step_down` или `info` | `downgrade_F` при F < 0,8 |
| `GEO_PROBE_POSITION_UNVERIFIED`, `GEO_RADIUS_TOO_LARGE` | hop без диска; это `reason_code` узла и запись в `basis[]` узла `geo_projection` | `info`; на уровень маршрута не влияет | `no_G` — только у узла |
| `POISONING_SUSPECT`, `LEAK_SUSPECT` | флаги санитизации (раздел 5.3) | `info` | `info` |
| `WEAKEST_LINK_CAP` | `weakest` < 0,2 → уровень не выше Medium | — (нет в MVP) | `cap` |
| `TYPE_CAP` | `logical_inferred`, гипотезы, кабели, морские участки | `cap` (≤ Low) | `cap` |

Потолок репрезентативности виден в `representativeness.cap` и в `basis[]` не дублируется. Коды `DST_PREFIX_MOAS` и `AS_SET_PRESENT` добавлены в Stage 6: они нужны правилу «MOAS/AS_SET → ≤ Medium» таблицы ADF §5.7.

**`position_stats`:**
- для ребра `as_adjacency` (a, b) за окно топологического набора: `a_left_of_b` и `b_left_of_a` — число наблюдений пары в путях, где a (соответственно b) стоит ближе к peer; `n_peers`; `n_collectors`;
- для AS (карточка, граф): `n_transit` — наблюдения на транзитной позиции; `n_origin`; `transit_degree` — число различных соседей по обе стороны AS в путях, где она транзит (определение AS-Rank, Luckie et al., IMC 2013); `is_observed_stub` = (`n_transit` = 0); `upstream_candidates[]` — соседи слева.

**Грамматика `vantage`** (параметр `GET /v1/routes`):
- `auto` — по умолчанию: лестница S0–S4 и подбор до L3;
- `asn:<n>` — путь peer-AS n из набора путей. Уровень считается по тем же правилам: n = AS(A) → S0; путь n содержит AS(A) транзитом → S1; AS(A) — stub и n ∈ U → S2; иначе — как S3, с баннером;
- `level:L4`, `level:L5` — явный выбор региональных уровней для `measured`.

Неизвестное значение — `400`.

**`rank` элементов `RouteSet`** — порядок показа, а не предпочтение: S-уровень (меньше — выше) → число peer'ов с тем же путём → свежесть `valid_as_of` → длина пути. Для S2 с несколькими U подпись — «A использует один из них, выбор не наблюдался».

## 4. Сквозной поток A→B

Диаграмма `diagrams/network-routing-flow.mmd`.

```mermaid
flowchart TD
  req["Запрос GET /v1/routes: a, b, kinds, at, vantage"] --> pin["Закрепить выпуск data_release:<br/>release_id, rib_version, graph_version"]
  pin --> ribOk{"Текущая версия RIB-вида есть?"}
  ribOk -->|"нет"| pRebuild["Problem 503 DATA_REBUILDING<br/>и Retry-After"]
  ribOk -->|"да"| resolve["Разрешение конечных точек D-27:<br/>requested, effective, resolution_method, substitution"]
  resolve --> resOk{"Точки разрешены однозначно?"}
  resOk -->|"нет"| pEndpoint["Problem 422: ENDPOINT_AMBIGUOUS,<br/>ENDPOINT_NEEDS_NETWORK_CHOICE,<br/>ENDPOINT_UNRESOLVABLE"]
  resOk -->|"да"| kindSplit{"Запрошенные kinds"}

  subgraph sgLogical["Логический путь logical_observed, 1a"]
    inRib{"pfx(B) есть в RIB-виде?"}
    lpm["LPM по rib_prefix_vN:<br/>покрывающие префиксы B"]
    perPeer["У каждого peer самый специфичный префикс,<br/>join as_path_vN"]
    marks["Флаги prepending и AS_SET,<br/>сравнение без prepending"]
    sLevel{"Подстановка S0–S4 дала путь?<br/>BGP_SELF, OBSERVED_SUFFIX, NEIGHBOR_VIEW,<br/>NEAREST_PEER, COMMON_TAIL"}
    logicalGeo["Геометрия: панель AS-цепочки;<br/>схематичная дуга, только если pos у обоих концов"]
    inRib -->|"да"| lpm
    lpm --> perPeer
    perPeer --> marks
    marks --> sLevel
    sLevel -->|"да"| logicalGeo
  end

  subgraph sgMeasuredGet["Измеренный путь в GET /v1/routes, 1b: ответ одинаков для всех"]
    curated{"Курируемая цель<br/>и есть результат измерения?"}
  end

  kindSplit -->|"logical_observed"| inRib
  kindSplit -->|"measured"| curated
  inRib -->|"нет"| elNotInRib["Элемент unavailable:<br/>TARGET_NOT_IN_RIB"]
  sLevel -->|"нет"| elNoVantage["Элемент unavailable:<br/>NO_VANTAGE_FOR_SUBSTITUTION"]
  curated -->|"нет"| elNotRequested["Элемент unavailable:<br/>MEASUREMENT_NOT_REQUESTED и links.measure"]

  logicalGeo --> conf["Confidence по таблице правил MVP:<br/>level, observation_level, weakest,<br/>coverage, basis; без score"]
  curated -->|"да"| conf
  conf --> repr["Репрезентативность S0–S4 или L0–L5:<br/>final_level = min(уровень, потолок)"]
  repr --> lic["Проверка source_set при сериализации:<br/>иначе null и SOURCE_NOT_DISPLAYABLE"]
  lic --> elReady["Элемент ready, route_id:<br/>r1.base64url(spec).release_id<br/>или m.measurement_id.result_index"]
  elReady --> rs["RouteSet 200: data, meta, links;<br/>meta.dataset_version = release_id,<br/>sources, attribution"]
  elNotInRib --> rs
  elNoVantage --> rs
  elNotRequested --> rs
  pRebuild --> problem["Problem RFC 9457:<br/>code, reason_code, Retry-After при 429 и 503"]
  pEndpoint --> problem

  subgraph sgPost["POST /v1/measurements, 1b: ворота приёма по порядку S6-21"]
    g07["Ворота 0–7: допуск, канонизация,<br/>deny-list IANA, цель в RIB по prefix_origin,<br/>opt-out, абонентские без PTR, квоты, sweep"]
    cacheHit{"Ворота 8, кеш: точный IP, пресет,<br/>селектор probes, TTL 15–60 мин"}
    tlim{"Ворота 9: лимиты на цель в норме?<br/>Считаются только обращения к провайдеру"}
    budget{"Ворота 10: бюджет и admission,<br/>оценка ожидания не больше 60 с?"}
    lsel{"Подбор probes: до L3 по умолчанию,<br/>при равном L — probe-якорь"}
    ledger["Ledger reserve, запись measurement<br/>и defer задачи в одной транзакции, 202"]
    gp["worker-measure повторяет ворота 1–5,<br/>Globalping MTR через egress-proxy,<br/>GCRA 350 тестов в час, TTL очереди 90 с"]
    norm["Нормализация на выпуске данных:<br/>IP→AS ixf, prefix_origin, iptoasn,<br/>UNCONFIRMED_HOP_AS, flow_stable, reached"]
    geoMvp["Геопроекция, профиль MVP:<br/>диск rtt_bound от probe-якоря для любого hop,<br/>подписи IXP, узлы probe и точки B"]
    settle["Confidence по таблице правил,<br/>settle или refund, measurement_event,<br/>NOTIFY, SSE или polling"]
    g07 --> cacheHit
    cacheHit -->|"нет"| tlim
    tlim -->|"да"| budget
    budget -->|"да"| lsel
    lsel -->|"probe есть"| ledger
    ledger --> gp
    gp --> norm
    norm --> geoMvp
    geoMvp --> settle
  end

  postReq["POST /v1/measurements:<br/>B только IP-литерал, согласие"] --> g07
  g07 -->|"отказ"| pIntake["Problem без ресурса: 403 POLICY_DENIED,<br/>TARGET_OPTED_OUT; 422 TARGET_NOT_IN_RIB;<br/>429 QUOTA_EXHAUSTED"]
  tlim -->|"нет"| pTarget["Problem 429 TARGET_RATE_LIMITED<br/>и Retry-After"]
  budget -->|"нет"| pBudget["Problem 503 PROVIDER_BUDGET_EXHAUSTED<br/>и Retry-After"]
  lsel -->|"нет probe"| pProbe["Problem 422: NO_PROBE_WITHIN_LEVEL,<br/>LEVEL_REQUIRES_EXPLICIT_CHOICE"]
  cacheHit -->|"да"| cacheResp["200: результат из кеша с возрастом,<br/>лимит цели не расходуется"]
  gp -->|"отказ после приёма"| rejected["Статус rejected или failed:<br/>перепроверка ворот, kill-switch,<br/>отказ провайдера"]
  pIntake --> problem
  pTarget --> problem
  pBudget --> problem
  pProbe --> problem
  ledger -.->|"202, статус queued"| measRes["Ресурс измерения:<br/>GET /v1/measurements/id"]
  settle --> measRes
  cacheResp --> measRes
  rejected --> measRes
```

**Типы исхода на схеме** (ревизия 4): ошибка запроса целиком — Problem RFC 9457 (`503 DATA_REBUILDING` + `Retry-After`; `422` для неразрешимых конечных точек, [07-api-design.md](07-api-design.md) §11.7, S5-53); недоступность отдельного элемента — `unavailable(reason_code)` внутри `RouteSet` при статусе `200`. Отказ при приёме измерения — синхронный Problem без ресурса; `rejected` бывает только у принятого измерения (S5-56). Порядок ворот приёма — раздел 8.3.

**Бюджеты на пути** (D-24, D-26, D-07, все `[E]`): p95 логического маршрута ≤ 500 мс при всплеске S-burst в окне ingest (200 RPS на origin, G0-10), из них БД-часть RIB-вида ≤ 50 мс и операция графа ≤ 100 мс; p95 приёма измерения ≤ 300 мс; сквозной SLO измерения — p95 от `202` до терминального статуса ≤ 2 мин при плановой нагрузке: очередь ≤ 60 с, тест провайдера ≤ 40 с, обработка ≤ 20 с (S6-27, G0-3). Время до первого маршрута в продукте — ≤ 60 с.

## 5. Загрузка BGP-данных и RIB-вид (D-12, D-26)

### 5.1. Источники и частоты

| Источник | Что берём | Частота источника | Условия | Роль |
|---|---|---|---|---|
| RIPE RIS MRT | `bview` (RIB), updates | `bview` — 8 ч, updates — 5 мин `[V]` | Уровень A (лицензия): коммерция по умолчанию, атрибуция (логотип, ссылка, boilerplate); разрешение отзывное `[V]` | Набор путей, топологический набор |
| RouteViews MRT | RIB, updates | RIB — 2 ч, updates — 15 мин (FRR-коллекторы, отсчёт от старта демона) `[V]` | Уровень A: текст — CC BY 4.0 `[V]` (страница «Commercial Terms of Use for RouteViews BGP Data Services», перепроверено 2026-12-15) + условия атрибуции, отзывно; профиль `share_alike = false`; одна ссылка главной страницы на BY-SA подтверждается в SP-01 (S5-23, 11.2 №4) | То же; второй независимый источник |
| BGPKIT Broker | индекс MRT-файлов RIS и RouteViews (только метаданные файлов) | индексация < 2–5 мин `[V]` | код MIT `[V]`; условия публичного API `api.bgpkit.com` — `[U]` (S5-16: в реестре ADF §6.1 как инструмент, `license_profile` «метаданные», `display_scope = none`; запасной путь — self-host Broker, 11.2 №37) | Поиск файлов; запасной путь — self-host Broker или BGPStream |
| bgpkit-parser 0.25.1 (pybgpkit-parser 0.25.0 или CLI) | парсинг MRT, фильтры на стороне Rust | — | MIT `[V]` | Парсер (D-12); BGPStream — запасной |
| RIS Live | поток updates | real-time, без SLA; аутентификация «may change» `[V]` | Условия RIS | Phase 2, только при алертах < 15 мин; `?client=` и поле токена закладываются сразу |
| RIPEstat Data API | data calls | — | Уровень B (лицензия): коммерция и комбинирование — по письму (ст. 3.3) `[V]` | Только dev и прототип; в prod-хранилище не попадает |
| iptoasn | IP→AS fallback, имена AS | ежечасно | PDDL | Шаг 3 IP→AS, `as_name` |
| IX-F export IXP из allowlist | LAN-префиксы, адреса участников → `asnum`, route server'ы (`services[].type = ixrouteserver`), площадки `[V]` | по IXP | Уровень B / allowlist; ≤ 35% IXP `[E]` | IP→AS и подписи IXP-hop'ов, санитизация route server'ов |

Подробная карточка каждого источника по 10 вопросам ТЗ §3 — в [03-data-sources.md](03-data-sources.md) и `research/stage2/routing.md` §A. Два независимых BGP-источника и локальный MRT-кеш (≤ 72 ч) — страховка на случай отзыва одного из разрешений.

### 5.2. Два набора сессий

| Набор | Состав | Частота | Что даёт | Триггер пересмотра |
|---|---|---|---|---|
| **Набор путей** | 60 IPv4 + 40 IPv6 full-feed сессий (SP-03) | RIB-вид не реже раза в 8 ч; staleness ≤ 10 ч в 95% времени | `rib_view_v{N}`, `prefix_origin` (разрешение истории 8 ч) | G0-10: > 10 ГБ на версию, сборка > 30 мин или p95 > 500 мс → 40–60 сессий или (peer, origin AS) + исключения |
| **Топологический набор** | Все peer'ы всех коллекторов | Раз в сутки | `as_adjacency`, `position_stats`, transit degree (разрешение 24 ч) | Сборка > 2 ч → реже или вынос `worker-ingest` на отдельный хост (условие №18, ADR; эфемерной ingest-VM нет, S6-01) |

**Алгоритм `select_path_sessions`** — отбор набора путей (уточнение Stage 5; окончательные параметры — по SP-03).

```text
function select_path_sessions(sessions, n_v4 = 60, n_v6 = 40):
    # IPv4 и IPv6 отбираются раздельно
    cand = [s for s in sessions if s.full_feed and s.stable_uptime]
           # full-feed: число префиксов не ниже порога полной таблицы (у RIS для IPv4 — 996 419 [V])
    cand = best_session_per_peer_asn(cand)            # вторая сессия той же AS нового вида почти не даёт
    picked = []
    while len(picked) < n and cand:
        s = argmax(cand, key = marginal_gain(picked, s))
        # прирост: новый регион коллектора, новый тип peer'а (транзит / eyeball / контент
        #   по transit degree и position_stats), баланс RIS / RouteViews,
        #   новые AS в транзитных позициях (рост охвата S1)
        picked.append(s); cand.remove(s)
    return picked
```

| Вход | Выход | Сложность | Данные | Ограничения |
|---|---|---|---|---|
| список сессий коллекторов со статистикой | 60 + 40 сессий `vantage_peer` с меткой набора `path` | O(S²) жадно, S ≈ 1 400 сессий RIS `[E]` — офлайн, раз в недели | `vantage_peer`, топологический набор | Вид одной сессии — вид одного роутера AS; региональные политики AS он не покрывает |

### 5.3. Санитизация до записи (D-12)

**Алгоритм `sanitize_path`.**

```text
function sanitize_path(raw_path, rs_asns, special_asns, allocated_asns):
    flags = {}
    seq, as_set = split_segments(raw_path)                                 # AS_SEQUENCE и члены AS_SET
    if as_set:                            flags.as_set_present = true       # AS_SET в asns не пишется, из выравнивания исключён
    p = [a for a in seq if a not in rs_asns]                               # ASN route server'ов IXP из IX-F allowlist
    if p != seq:                          flags.rs_removed = true
    if any(a in special_asns for a in p): return DISCARD                   # спецASN IANA [V]
    if any(a not in allocated_asns for a in p + as_set): return DISCARD    # bogon ASN: нераспределённые по реестру IANA AS Numbers (S5-08)
    d = dedup_consecutive(p)
    if d != p:                            flags.prepending_removed = true  # сырой путь хранится, сравнение — по d
    if has_loop(d):                       flags.poisoning_suspect = true   # повтор ASN не подряд
    if valley_by_degree(d):               flags.leak_suspect = true        # эвристика без типов отношений [E]
    return (p, as_set, flags)
```

- **AS_SET** (уточнение Stage 5): в `asns` пишется только AS_SEQUENCE, члены AS_SET — отдельным полем (схема — 06). Origin такого пути — последняя AS последовательности с флагом `as_set_present`.
- **Специальные ASN** по реестру IANA: 0, 23456, 64496–64511, 65536–65551, 64512–65534, 4200000000–4294967294, 65535, 4294967295. AS112 не исключается `[V]`.
- **Нераспределённые ASN (bogon ASN)** (ревизия 4, S5-08): путь с ASN, не распределённым по реестру IANA AS Numbers, отбрасывается. Реестр обновляется вместе со справочниками и закрепляется в выпуске `data_release`. На 2026-12-15 старший распределённый RIR-диапазон — 403357–404380; все ASN ≥ 2³¹ нераспределены или private `[V]`. Поэтому `asns` остаётся `int[]`, а валидация публикации требует 0 ASN ≥ 2³¹ (раздел 5.4).
- **Route server'ы** — участники IX-F allowlist с `services[].type = ixrouteserver` `[V]`; PeeringDB — только после grant (C-07′).
- **Poisoning и leak** (уточнение Stage 5). Путь с петлёй и путь с «долиной» по transit degree (между двумя AS из верхушки по transit degree стоит AS с малым transit degree) в RIB-виде остаются и помечаются флагом: это реальный анонс, который видел peer. В `as_adjacency` такие пути не идут. Полная проверка valley-free требует `rel_type` — это Phase 2.
- **Порог видимости** для `as_adjacency`: ребро видят ≥ 2 peer'а или оно держится ≥ N суток; N задаёт SP-03.

| Вход | Выход | Сложность | Данные | Ограничения |
|---|---|---|---|---|
| сырой AS path из MRT | путь и флаги или DISCARD | O(L), L — длина пути | реестры IANA (специальные ASN, AS Numbers), IX-F allowlist | Без PeeringDB route server'ы IXP вне allowlist не распознаются; leak-эвристика без типов отношений грубая |

### 5.4. RIB-вид: хранение и публикация (D-26)

Эскиз; нормативная DDL — в [06-database-design.md](06-database-design.md). Каноническая форма столбцов `asns`, `as_set` и `flags` — эта; 06 §8.4 приводится к ней (MODEL-01).

```sql
-- Отдельные UNLOGGED-таблицы на версию N, без партиций:
-- PG 18 запрещает UNLOGGED для секционированных таблиц [V]
CREATE UNLOGGED TABLE routing.rib_view_v42 (
  peer_id       smallint    NOT NULL,          -- vantage_peer.id
  prefix        cidr        NOT NULL,
  path_id       integer     NOT NULL,          -- as_path_v42.path_id
  originated_at timestamptz,                   -- из TABLE_DUMP_V2: с какого момента путь у peer не менялся; в API — Phase 2 (S6-18)
  flags         smallint    NOT NULL DEFAULT 0 -- биты sanitize_path (раздел 5.3): prepending_removed, as_set_present,
                                               --   rs_removed, poisoning_suspect, leak_suspect; биты poisoning и leak
                                               --   обязательны (D-12: «метки poisoning и leak»); нумерация битов — нормативно в 06 §8.4
);
CREATE UNLOGGED TABLE routing.as_path_v42 (
  path_id integer PRIMARY KEY,
  asns    int[]    NOT NULL,                   -- AS_SEQUENCE с prepending (ADF §5.4 п. 4: prepending помечается,
                                               --   сравнение — без него; нужен бейдж ×N в 09 §11.1); ASN ≥ 2³¹ нет (S5-08)
  as_set  int[]                                -- члены AS_SET, если были (уточнение Stage 5)
);
CREATE UNLOGGED TABLE routing.rib_prefix_v42 (prefix cidr PRIMARY KEY);
-- индексы строятся после COPY
CREATE INDEX ON routing.rib_prefix_v42 USING gist (prefix inet_ops);
CREATE INDEX ON routing.rib_view_v42 (prefix, peer_id);  -- уточнение Stage 5; окончательно — SP-03 и 06
```

**Алгоритм `build_rib_version`** (роль `worker-ingest`, очередь `ingest`).

```text
procedure build_rib_version(N):
    sessions = path_set_sessions()
    files = broker.latest_rib_files(collectors(sessions))      # bview RIS, RIB RouteViews
    intern = {}                                                 # сырой путь → path_id, в памяти сборки
    for f in files (concurrency — по лимитам контейнера, D-02):
        for (peer, prefix, raw_path, originated_at) in bgpkit_parse(f, peers = sessions):
            r = sanitize_path(raw_path, rs_asns, special_asns, allocated_asns)   # allocated_asns — реестр IANA AS Numbers (S5-08)
            if r == DISCARD: continue
            path_id = intern.setdefault((r.path, r.as_set), len(intern))
            copy_stream.emit(peer_id(peer), prefix, path_id, originated_at, r.flags)
    COPY → rib_view_vN; COPY intern → as_path_vN; INSERT rib_prefix_vN SELECT DISTINCT prefix
    build indexes; ANALYZE                                                # ANALYZE — шаг публикации D-26 (S5-69)
    validate: объём относительно N-1, число peer'ов, checksum;            # пороги — SP-03
              0 ASN ≥ 2³¹ в as_path_vN, иначе версия отклоняется        # S5-08
    BEGIN; UPDATE current_rib_version = N                                 # UNLOGGED-указатель (S5-62)
           INSERT data_release(rib_version = N, graph_version = текущая,
                               source_versions = версии источников и справочников)   # S5-33
    COMMIT; NOTIFY rib_version
    DROP vN-1, когда на неё нет закреплённых запросов, но не раньше чем через 10 мин
```

| Вход | Выход | Сложность | Данные | Ограничения |
|---|---|---|---|---|
| MRT-файлы набора путей | версия N RIB-вида, указатель и выпуск `data_release` | Парсинг O(R); COPY O(R); индексы O(R log R); R ≈ 76,5 млн строк (60 × 1,094 млн + 40 × 0,270 млн) | RIS, RouteViews через MRT-кеш (≤ 72 ч, ≈ 20–90 ГБ) | ≈ 7–8 ГБ на версию, до 2 версий одновременно. «Сборка» — от начала скачивания до смены указателя: порог 30 мин, цель 25 (S6-26, G0-10). Не в WAL и не в бэкапе `[V]`: после сбоя — `DATA_REBUILDING` до пересборки, RPO к RIB-виду не применяется |

**Запрос путей к B** — БД-часть, p95 ≤ 50 мс `[E]`.

```sql
-- 1. Покрывающие префиксы B (обычно 1–3)
SELECT prefix FROM routing.rib_prefix_v42 WHERE prefix >>= $1 ORDER BY masklen(prefix) DESC;
-- 2–3. Для каждого peer — самый специфичный из присутствующих у него: more-specific виден не всем
SELECT DISTINCT ON (r.peer_id) r.peer_id, r.prefix, r.originated_at, r.flags, p.asns
FROM routing.rib_view_v42 r JOIN routing.as_path_v42 p USING (path_id)
WHERE r.prefix = ANY($2)
ORDER BY r.peer_id, masklen(r.prefix) DESC;
```

Сложность: LPM по GiST — O(log P), P ≈ 1,36 млн префиксов (1 094 374 IPv4 + 270 259 IPv6 на 14.12.2026, potaroo `[V]` по ROUTING-1); строк на префикс — не больше числа сессий (≤ 100). **Лестница отступления по G0-10:** 40–60 сессий → (peer, origin AS) + исключения для префиксов с расходящимися путями и `n_alt_paths` в ответе → горячий индекс в памяти.

### 5.5. Смежность, origin и интервалы истории

**Алгоритм `update_intervals`** — дифф снимков без хранения сырых updates.

```text
procedure update_adjacency(day, topology_paths):
    E = {}
    for p in topology_paths (после sanitize_path; без poisoning и leak):
        for (a, b) in consecutive_pairs(dedup(p)):
            e = E[(min(a,b), max(a,b))]
            e.peers.add(peer(p)); e.collectors.add(collector(p))
            e.position_stats[a left of b] += 1          # ориентация: кто ближе к peer
    E = {e in E : len(e.peers) ≥ 2 or open_for(e) ≥ N days}
    open new intervals for E \ open_edges; close intervals for open_edges \ E; update n_peers, n_collectors, last_seen

procedure update_prefix_origin(version N):              # раз в 8 ч, набор путей
    O = {(prefix, origin(path))}                         # MOAS — несколько строк
    open/close intervals by diff with version N-1

procedure update_path_epochs(version N, watchlist):     # Phase 2 (S6-40): backfill из RIB-архивов
    for (peer, prefix) in watchlist rows: if path(N) != path(N-1): close epoch, open new   # эпоха хранит asns и path_hash (S5-63)
```

| Вход | Выход | Сложность | Данные | Ограничения |
|---|---|---|---|---|
| снимок топологического набора / версия RIB-вида | интервалы `as_adjacency` (24 ч), `prefix_origin` (8 ч) — с 1a; `path_epoch` по watchlist — Phase 2 | O(Σ длин путей) с хеш-таблицей рёбер | RIS и RouteViews | Смены короче разрешения теряются до Phase 1.5 (updates) и восстанавливаются backfill'ом Phase 2 из архивов `[V]` |

Watchlist: в 1a — журнал агрегированных префиксов B из пользовательских запросов без `user_id` (S6-40); с Phase 2 — вход `path_epoch` и детектора вместе с top-N популярных префиксов и префиксами top-K AS (N и K — SP-07). Интервалы `prefix_origin` и `as_adjacency` остаются в 1a: это logged текущее состояние MVP.

### 5.6. Граф AS в памяти (D-07)

- Граф AS в памяти каждого процесса `api` — rustworkx (≈ 20–80 МБ `[E]`) или компактный CSR на массивах (≈ 6–25 МБ `[E]`); выбор по RSS в SP-03 (PoC-3) (S5-69). Граф строится из `as_adjacency`, ключ — `graph_version` выпуска `data_release`. Версия фиксируется в начале запроса; новый граф грузится в фоне, ссылка подменяется атомарно по `NOTIFY` или таймеру 30 с. Граф перезагружается только при смене `graph_version` (суточный топологический набор), а не при каждой смене RIB-вида (S5-33).
- **Назначение в MVP:** соседи и `position_stats`; детекция наблюдаемого stub и upstream-кандидатов; transit degree; подбор уровней L3 и L4 (подстановка); проверка смежности для `UNCONFIRMED_HOP_AS`.
- **Сборкой наблюдаемых путей граф не занимается.** Путь, найденный обходом графа, — инференс.
- Бюджет: ≤ 300 МБ на процесс, p95 операции ≤ 100 мс. Превышение — граф уходит в отдельную роль (условие №22).

### 5.7. Сверка правильности ядра (критерий выхода 1a, S6-42)

С начала 1a QA данных (0,25 FTE) вместе с routing сверяет ядро 1a с независимым публичным видом. Результат — критерий выхода 1a (ADF §7.2; [12-mvp-roadmap.md](12-mvp-roadmap.md) §6.3).

| Что сверяется | Объём | С чем | Правило совпадения |
|---|---|---|---|
| Логический путь A→B эталонных сценариев SP-10 | 3–5 сценариев | публичные looking glass'ы AS(A), U или транзитных AS пути; RIPEstat — только в dev (уровень B, в prod-хранилище не попадает) | AS-путь после снятия prepending и AS_SET совпадает с одним из путей LG или отличается объяснимо: S-уровень, региональная политика, возраст дампа |
| Карточки AS: соседи, upstream-кандидаты, группа организации | ≈ 50 AS (eyeball, транзит, контент) | те же looking glass'ы и публичные описания операторов | соседи и upstream-кандидаты есть в независимом виде; группа организации не объединяет чужие AS |

**Процедура.** Выборка AS и сценариев фиксируется до сверки. Сверка идёт на одном выпуске `data_release`, время снятия вида LG записывается. Каждое расхождение получает класс: ошибка ядра (санитизация, LPM, выбор S-уровня, свёртка siblings); невидимость связи коллекторам; региональная политика или hot-potato; разница во времени. Расхождения записываются в журнал [15-risks-and-limitations.md](15-risks-and-limitations.md). Ошибки ядра исправляются до выхода 1a. Допустимую долю прочих расхождений задают product и routing на контрольной точке «середина 1a».

## 6. Разрешение конечных точек (D-27)

### 6.1. Контракт

`source_endpoint` и `destination_endpoint` = `{requested, effective, resolution_method, substitution}`:
- `requested` — ввод пользователя как есть;
- `effective` — во что он разрешён: AS, prefix или IP (для B у `measured` — всегда IP-литерал);
- `resolution_method` — как разрешён: LPM по RIB, резолв hostname, выбор адреса по TargetPolicy, выбор префикса origin-AS;
- `substitution` — подстановка точки наблюдения: уровень S0–S4 или L0–L5 (подстановка), `method`, откуда и куда.

### 6.2. Правила по типу ввода

| Ввод | Точка A, `logical_observed` | Точка A, `measured` | Точка B, `logical_observed` | Точка B, `measured` |
|---|---|---|---|---|
| IP | AS(A) по LPM своей RIB | AS(A), город по DB-IP Lite → подбор probes L1–L5 | pfx(B) по LPM | IP-литерал как есть |
| Prefix | origin AS(es) префикса | то же | pfx(B) = сам префикс (покрывающие — по LPM) | адрес предлагает `GET /v1/endpoints/resolve?purpose=measured` по правилу TargetPolicy (SP-09), пользователь подтверждает; `POST` принимает только литерал (S5-55) |
| ASN | AS(A) | probes этой AS (L2) | префиксы этой origin-AS: выбранный пользователем или наиболее крупный покрывающий, с пометкой | то же: предложение `resolve?purpose=measured` и подтверждение |
| Hostname | резолв на сервере с проверкой **всех** A/AAAA; разные AS → `ENDPOINT_AMBIGUOUS`; не резолвится → `ENDPOINT_UNRESOLVABLE` (422) | то же | то же | резолв на сервере, провайдеру уходит литерал |
| Город, страна, объект карты | `ENDPOINT_NEEDS_NETWORK_CHOICE` | только явным выбором: город → L4, страна → L5 (FR-5) | `ENDPOINT_NEEDS_NETWORK_CHOICE` (курируемые цели — Phase 1.5) | то же |

Цель вне нашей RIB → `TARGET_NOT_IN_RIB`: у `GET /v1/routes` — элемент `unavailable` при статусе `200`, у `POST /v1/measurements` — `422` (проверка по logged `prefix_origin`, работает и при `DATA_REBUILDING`; S5-62). Правила DNS-резолва (резолвер, таймаут, кеш, лимиты, FR-7) — в [07-api-design.md](07-api-design.md) и [11-security.md](11-security.md).

### 6.3. Алгоритм `resolve_endpoint`

```text
function resolve_endpoint(q, role ∈ {A, B}, kind, v):
    t = classify(q)                                  # ip | prefix | asn | hostname | place
    if t == hostname:
        ips = resolve_all(q)                         # все A/AAAA, через egress-политику (FR-7)
        if not ips: return error(ENDPOINT_UNRESOLVABLE)                      # 422 (S5-53)
        if len({lpm_origin(ip, v) for ip in ips}) > 1: return ambiguous(ENDPOINT_AMBIGUOUS, candidates)
        q, t = ips[0], ip
    if t == place:
        if kind == measured and role == A and explicit_choice: return level_seed(L4 if city else L5)  # FR-5, потолок Low
        return needs_choice(ENDPOINT_NEEDS_NETWORK_CHOICE, suggestions = networks_in(place))
    if role == A:
        origins = origins_of(q, v)                   # LPM; для ASN — сама AS
        if len(origins) > 1: return ambiguous(ENDPOINT_AMBIGUOUS, origins)   # MOAS у точки A
        return effective(asn = origins[0], prefix = covering(q, v))
    if role == B and kind == logical_observed:
        if t == asn: return effective(prefix = choose_prefix(q, v), note = "выбран префикс AS")
        if not covering(q, v): return unavailable(TARGET_NOT_IN_RIB)
        return effective(prefix_set = covering_all(q, v))
    if role == B and kind == measured:
        if t != ip: return proposal(target_policy.pick_address(q, v))  # только в resolve?purpose=measured; подтверждает пользователь (S5-55)
        if not covered_by_prefix_origin(q, v): return unavailable(TARGET_NOT_IN_RIB)   # S5-62
        return effective(ip = q)
```

| Вход | Выход | Сложность | Данные | Ограничения |
|---|---|---|---|---|
| ввод, роль, `kind`, версия | `effective` + `resolution_method` или `reason_code` | O(log P) на LPM; DNS — сетевой вызов с таймаутом | `rib_prefix_v{N}`, `prefix_origin`, DB-IP Lite (город точки A), GeoNames | AS(A) по LPM — origin префикса, а не сеть пользователя за NAT или CGNAT; город по geo-IP приблизителен |

### 6.4. Закрытие FR-5 и FR-6 (уточнение Stage 5 в рамках решений)

- **FR-5.** Точка A = город без сети → уровень L4 (подстановка), потолок Low, подпись «региональная выборка», только явным выбором (иначе `LEVEL_REQUIRES_EXPLICIT_CHOICE`). Критерий подбора — probes города, предпочтительно с тегом `eyeball-network`; «общий upstream» при неизвестной AS(A) не проверяется. Точка A = страна → L5.
- **FR-6.** Конечная точка ASN не получает точки на карте. Для S3 и S4 дуга начинается со схематичного узла vantage с пунктиром. Страна peer'а — по местоположению коллектора или гео `peer_ip`, а не по RIR. Отрисовка — в [09-frontend-map-architecture.md](09-frontend-map-architecture.md).
- **Позиции концов пути** (ревизия 4, S5-66). `path.nodes[0]` и `path.nodes[last]` несут `pos` конечной точки:
  - IP — город DB-IP Lite: `geo_source = dbip_lite`, `geo_precision = city`, `anchor_kind = endpoint_geoip`, подпись «по geo-IP, не проверено»;
  - prefix — только если весь префикс покрыт одной записью DB-IP с одним городом; иначе `pos = null`;
  - ASN и geo-IP уровня страны — `pos = null` (FR-6, запрещённые якоря D-30);
  - для S3 и S4 начальный узел — vantage: город или страна коллектора либо гео `peer_ip` (FR-6).

  Логическая дуга рисуется, только если `pos` есть у обоих концов; иначе — маркеры доступных концов и панель AS-цепочки (раздел 7.4). RTT_lb без позиции конца — `null` + `ENDPOINT_NOT_POSITIONED` (раздел 11.2). Позиция концов по geo-IP — вход дуги и RTT_lb, но как география пути в метрики сравнения не входит; город точки B у `measured` — отдельный подписанный элемент «город» (раздел 11.1, S5-01).

## 7. Логический путь: подстановка S0–S4 (D-27, C-10)

### 7.1. Уровни

| Уровень | `method` | Условие | База уровня наблюдения в MVP (S6-41) | Стартовый B — числовой индекс Phase 2 `[E]` | Потолок итогового уровня | Индекс репрезентативности — Phase 2 `[E]` |
|---|---|---|---|---|---|---|
| S0 | `BGP_SELF` | AS(A) — peer коллектора в наборе путей | High | 0,90 | нет | 0,90 |
| S1 | `OBSERVED_SUFFIX` | AS(A) стоит транзитом в наблюдаемом пути к pfx(B) → суффикс от A до origin | High | 0,85 | High | 0,85 |
| S2 | `NEIGHBOR_VIEW` | AS(A) — наблюдаемый stub; показан наблюдаемый путь upstream-кандидата U (сам на уровне S0 или S1) | Medium | 0,70 при одном U | Medium (при нескольких U — набор путей всех U без выбора) | 0,70 при одном U; 0,55 при нескольких |
| S3 | `NEAREST_PEER` | S0–S2 недоступны → пути peer'ов той же страны или региона; баннер «показан путь из AS X, не из A» | Low | 0,90 — путь peer'а X действительно наблюдался у X (ревизия 4, S5-02) | Low | 0,25 |
| S4 | `COMMON_TAIL` | Только общий для ≥ 50% peer'ов хвост к B | Speculative | 0,85 — общий хвост является наблюдаемым суффиксом, как S1 (ревизия 4, S5-02) | Speculative | 0,10 |

В MVP уровень задаёт таблица правил раздела 10.1, а API отдаёт `representativeness {level, substituted_from, cap}` без `score` (S6-41). Стартовый B и индекс репрезентативности — входы числового индекса Phase 2; итоговый уровень и тогда ограничивают потолки Low (S3) и Speculative (S4). Индекс репрезентативности для S0–S2 повторяет стартовый B; для S3 и S4 — по аналогии с уровнями L4/L5 из `research/stage2/routing.md` §B.1 `[E]`. Маршрут уровня Speculative (в том числе S4) показывается свёрнутой строкой «есть гипотеза уровня Speculative, скрыта» с кнопкой показа (S5-67).

### 7.2. Алгоритм `logical_route`

```text
function logical_route(A_eff, B_eff, v):                 # v — закреплённый выпуск data_release (release_id)
    covering = lpm_all(v.rib_prefix, B_eff)
    if not covering: return unavailable(TARGET_NOT_IN_RIB)
    rows = per_peer_most_specific(v, covering)          # {peer: (prefix, raw_path, originated_at, flags)}
    asA = A_eff.asn
    if asA in origins(covering):                         # A и B в одной AS
        return ready(as_chain = [asA], basis = [CAVEAT_SAME_AS_ENDPOINTS])  # межсетевого пути нет; путь внутри AS — только measured
    s0 = [r for r in rows if r.peer_asn == asA]
    if s0: return build(S0, s0)
    s1 = group_by_suffix([suffix_from(dedup(r.path), asA) for r in rows
                          if asA in dedup(r.path)[1:-1]])  # транзитная позиция
    if s1: return build(S1, s1, support = counts)        # разные суффиксы — разные роутеры AS(A)
    if is_observed_stub(asA, v.graph):                   # в топологическом наборе AS(A) не бывает транзитом
        U = upstream_candidates(asA, v.graph)            # соседи слева по position_stats
        paths_U = {u: level_S0_or_S1(u, rows) for u in U if level_S0_or_S1(u, rows)}
        if paths_U: return build(S2, paths_U, attachments = [(asA, u) for u in paths_U])
    near = peers_same_country(asA, rows) or peers_same_region(asA, rows)   # страна peer'а — FR-6
    if near: return build(S3, top_k(near, k = 3), banner = "Путь из AS X, не из A")
    tail = common_tail(rows, theta = 0.5)
    if tail: return build(S4, tail)
    return unavailable(NO_VANTAGE_FOR_SUBSTITUTION)      # pfx(B) в RIB есть, но S0–S4 пути не дали (ревизия 4, S5-06)
```

| Вход | Выход | Сложность | Данные | Ограничения точности |
|---|---|---|---|---|
| `effective` точек A и B, выпуск | элемент `RouteSet` с S-уровнем, цепочкой AS, `substitution`, флагами | O(R_B · L) + O(deg(A)), R_B ≤ 100 строк | `rib_view_v{N}`, `as_path_v{N}`, граф AS в памяти | Вид одного роутера AS; hot-potato и региональные политики; add-path у коллектора; до 8–10 ч устаревания |

**Детали уровней** (уточнения Stage 5):
- **S1 с несколькими суффиксами.** Разные роутеры AS(A) выбирают разные пути. Показывается набор различных суффиксов с числом peer'ов, у которых он встретился; в `basis[]` — оговорка о региональной политике.
- **S2.** Наблюдаемый stub — AS, которая в топологическом наборе за окно не встречается на транзитной позиции. Upstream-кандидаты — соседи, стоящие в путях слева от AS(A). Без `rel_type` провайдера от peer'а AS(A) не отличить, поэтому это «кандидаты», и при нескольких U показывается набор путей всех U без выбора.
- **S3.** Ранжирование peer'ов: та же страна → тот же субрегион UN M49. Показывается до 3 путей `[E]` (лимит линий — 8 на desktop и 5 на mobile).

**Алгоритм `common_tail`** (S4).

```text
function common_tail(rows, theta):
    paths = [dedup(r.path) for r in rows]
    tail = []
    for k = 1, 2, …:
        c = Counter(tuple(p[-k:]) for p in paths if len(p) ≥ k)
        (t, n) = c.most_common(1)
        if n / len(paths) < theta or (k > 1 and t[1:] != tail): break
        tail = t
    return tail                                          # самый длинный суффикс, общий для ≥ theta peer'ов
```

Сложность O(P · L); точность — только «последние AS перед B», путь из A не утверждается.

### 7.3. Оговорки в `basis[]`

Региональные политики и hot-potato у AS(A); add-path у коллектора; prepending снят для сравнения; AS_SET в пути; возраст дампа; `originated_at` («путь у peer не менялся с …») — в API с Phase 2 (S6-18), колонка пишется с 1a. Коды — в перечне раздела 3.5 (`CAVEAT_REGIONAL_POLICY`, `CAVEAT_HOT_POTATO`, `CAVEAT_ADD_PATH_AT_COLLECTOR`, `CAVEAT_SAME_AS_ENDPOINTS`); wire-форму подтверждает [07-api-design.md](07-api-design.md).

### 7.4. Геометрия логического пути (D-30)

Схематичная приподнятая дуга A–B, промежуточные AS — равномерно, подпись «схема, не география». Дуга рисуется, только если `pos` есть у обоих концов (S5-66, раздел 6.4); иначе на карте — маркеры доступных концов, а путь показывает панель AS-цепочки. Основное представление — панель AS-цепочки. S2 — сегмент-«присоединение». Соединитель A→vantage для S3 и S4 — отдельный слой «подстановка» с заголовком «Путь из <vantage>, не из A»; в метрики он не входит. Гипотезы точек стыка — Phase 1.5 после grant PeeringDB (C-07′), потолок Low.

### 7.5. Метрика SP-03 и условие №11

Доля пар (AS(A), pfx(B)) реалистичной выборки (eyeball-AS × популярные назначения из SP-10), закрытых уровнями S0–S2, — на наборе путей и на всех full-feed peer'ах. Ожидание `[E]`: из 80 187 видимых ASN ≈ 85% — только origin (68 467), поэтому S1 даёт в основном транзитные AS, а основной вклад для eyeball-сетей — S2 `[V]` (potaroo, по ROUTING-2). Если охват < 50% — shadow-инференс поднимается в 1b за счёт ступеней 1–2 лестницы, а `logical_inferred` за флагом возможен в конце Phase 1.5 (условие №11).

## 8. Измеренный путь (D-11, C-01 = A)

### 8.1. Провайдер и пресет

| Параметр | Значение |
|---|---|
| Провайдер | Globalping API v1, серверные аккаунты prod и staging; уровень B (лицензия), письмо — G0-2. Без G0-2 — «BGP-атлас» |
| Пресет | MTR, `packets` 5–10, 3 probes. Отдельный ping — только если последний hop недостижим |
| Кто может | Запуск — только вошедшие пользователи; точка B — IP-литерал. Видимость результата: вошедшим — все, анонимам — только курируемые цели (≈ 20–50 `[E]`, список ведёт product; S5-57) |
| Atlas | Только интерфейс `MeasurementProvider` и контрактные тесты; адаптер — Phase 2 (one-off traceroute — 60 кредитов за результат `[V]`) |
| Квоты Globalping `[V]` | С входом — 500 тестов/ч (≈ 12 000 в сутки), ≤ 500 probes; без входа — 250 тестов/ч, ≤ 50 probes. Сверх лимита 1 тест = 1 кредит, $1 = 4 000 кредитов; собственный probe — +150 тестов в сутки. Обход лимитов доп. аккаунтами запрещён (ToS §5) |
| Реалии API `[V]` | У probes нет ID и IP; повтор тех же probes — через `id` измерения в `locations`; таймаут теста ≤ 30 с + ≈ 10 с; результаты публичны (ToS §3) и хранятся ≈ 6 мес.; опрос — не чаще раза в 500 мс; у MTR по hop'у есть `stats` (min, avg, max, stDev, jitter, loss) и `timings[]`; собственная разметка `asn[]` Globalping **не используется** |
| Не проверено `[U]` | Paris или стабильный flow-id (11.2 №1); MTR укладывается в ≤ 30 с при 30 hop'ах (11.2 №2) — SP-02 |

### 8.2. Уровни L0–L5 и подбор probes

| Уровень | Критерий | Селектор Globalping | Потолок | Индекс репрезентативности — Phase 2 `[E]` |
|---|---|---|---|---|
| L0 | тот же /24 или /48 | **недоступен**: IP probe не отдаётся `[V]`; только Atlas (Phase 2) | нет | 0,95 |
| L1 | та же origin AS + тот же город | `asn` + `city` | High | 0,85 |
| L2 | та же origin AS | `asn` | Medium | 0,70 |
| L3 | sibling (группа opaque-id) или единственный upstream-кандидат | `asn` из списка | Medium | 0,55 |
| L4 | город или страна + общий upstream-кандидат; точка A = город без сети (FR-5) | `city` / `country` + `asn` | Low | 0,40 |
| L5 | страна, eyeball-сеть | `country` + `tags` | Low | 0,25 |

По умолчанию подбор идёт до L3. L4–L5 — только по явному выбору пользователя, с подписью «региональная выборка». **При равном уровне L предпочитается probe-якорь** (тег облачного региона; ревизия 4, IR15-1): репрезентативность от этого не падает, а диски появляются чаще. Значения индекса — `research/stage2/routing.md` §B.1; в API MVP он не отдаётся (S6-41).

**Алгоритм `select_probes`.**

```text
function select_probes(A_eff, level_max = L3, explicit = None, k = 3):
    P = probes_snapshot()          # GET /v1/probes: все онлайн-probes с позицией и тегами, без расхода тестов [V]
    asA, city, cc = A_eff.asn, A_eff.city, A_eff.country
    ladder = [
      (L1, p -> p.asn == asA and p.city == city),
      (L2, p -> p.asn == asA),
      (L3, p -> p.asn in siblings(asA) or p.asn == single_upstream(asA)),   # siblings — группа opaque-id внутри RIR
      (L4, p -> (p.city == city or p.country == cc) and shares_upstream(p.asn, asA)),
                   # если AS(A) неизвестна (FR-5, точка A = город): L4 = p.city == city, предпочтительно eyeball-network
      (L5, p -> p.country == cc and "eyeball-network" in p.tags) ]
    for (lvl, pred) in ladder:
        if lvl > level_max and explicit != lvl:
            return unavailable(LEVEL_REQUIRES_EXPLICIT_CHOICE if lower_level_exists(P) else NO_PROBE_WITHIN_LEVEL)
        C = filter(pred, P)
        if C: return locations_for(prefer_anchors(C), k), lvl   # [{asn, city, tags, limit}], разные AS/города одного уровня
    return unavailable(NO_PROBE_WITHIN_LEVEL)

function prefer_anchors(C):                              # tie-break при равном L (IR15-1)
    # кандидат-якорь: точный системный тег облачного региона + тег провайдера, asn в списке AS провайдера,
    # заявленный город в пределах u_anchor_km от метро региона (раздел 9.2); такие локации идут первыми
    return sort(C, key = p -> not anchor_candidate(p))
```

**Уточнение Stage 5.** Probe выбирает провайдер, а не мы: ID у probes нет. Поэтому итоговый уровень присваивается по **фактическим** метаданным probe в результате (`asn`, `city`, `tags`), а не по запросу. Если probe не прошёл предикат запрошенного уровня, уровень понижается до фактического. Статус якоря тоже определяется по фактическим метаданным результата (раздел 9.2), а не по снимку `GET /v1/probes`. Доля измерений, у которых выбранный по умолчанию probe оказался якорем, — метрика K5 отчёта SP-05 (раздел 9.2).

| Вход | Выход | Сложность | Данные | Ограничения |
|---|---|---|---|---|
| `effective` точки A, уровень, явный выбор | `locations[]` и уровень L | O(N_probes) по снимку (≈ 5,7 тыс. probes на 2026-12-14 `[V]`) | `GET /v1/probes`, граф AS в памяти, `org_group`, `cloud_region_metro` и список AS провайдеров | Город probe — geo-IP или ручная правка владельца в пределах страны `[V]`; siblings — только после SP-01 (FR-14), иначе L3 = единственный upstream-кандидат |

### 8.3. TargetPolicy и приватность (сводка)

Нормативно — [11-security.md](11-security.md) и [07-api-design.md](07-api-design.md). Все ворота работают в режиме enforce с первого дня, кроме sweep-эвристик (shadow 2–4 недели). **Порядок ворот** (ревизия 4, ч. 2; S6-20, S6-21, S6-16) — от дешёвых к дорогим, любой отказ пишется в audit:
0. допуск: сессия, CSRF, Turnstile, `Idempotency-Key`, kill-switch выключен;
1. канонизация (только IP-литерал);
2. deny-list по диапазонам IANA (не `is_private`, CVE-2024-4032 `[V]`), allowlist v6 `2000::/3`;
3. цель покрыта префиксом из нашей RIB — по logged `prefix_origin`; старше 24 ч — fail-closed, 503 `DATA_REBUILDING` (S5-62);
4. opt-out;
5. «похожий на абонентский» — только для непроверенных: origin AS — stub по `as_adjacency` и префикс вне инфраструктурных диапазонов (LAN IXP из IX-F, курируемые цели, E3 — если SP-01 разрешит) → 403 `POLICY_DENIED`; PTR не используется (S5-19);
6. квоты пользователя и антисибил → 429 `QUOTA_EXHAUSTED`;
7. sweep-детектор (shadow, затем enforce) → 403 `POLICY_DENIED`;
8. кеш (раздел 8.4): свежий результат с согласием → `200` без вызова провайдера;
9. лимиты на цель — считают только обращения к провайдеру: ≤ 6/ч на IP, ≤ 30/ч на /24, на ASN цели — ≤ 30% часовой ёмкости ≈ 35 измерений/ч `[E]` (прежние 200/ч превышали саму ёмкость ≈ 116/ч) → 429 `TARGET_RATE_LIMITED` + `Retry-After`;
10. бюджет провайдера и admission control → 503 `PROVIDER_BUDGET_EXHAUSTED` + `Retry-After`.

`worker-measure` перед вызовом провайдера повторяет ворота 1–5 и kill-switch. Отказ при приёме — синхронный Problem без ресурса (S5-56). Free на старте: 2 активных, ≤ 10 в сутки, ≤ 5 уникальных целей в сутки, ≤ 3 probes; карантин нового аккаунта 24–72 ч — ≤ 3 в сутки. Метки в измерении Globalping нет; согласие «запрос и результат публичны у провайдера и не могут быть удалены нами; результат виден другим пользователям NetScope» пишется в audit.

### 8.4. Ёмкость, ledger, жизненный цикл, кеш

- **Ёмкость** (ревизия 4, ч. 2, S6-27): лимитер — **сглаживающий GCRA** 350 тестов/ч (одно измерение из 3 probes ≈ раз в 31 с), пачка ≤ 30 тестов `[E]`, вместо часового бакета; в любом часовом окне ≤ 380 тестов < 500 `[V]`. Синхронизация с `GET /v1/limits` и немедленное снижение по 429 провайдера сохраняются. Платформа ≤ 70% лимита ≈ 252 тыс. тестов/мес; пользователь ≤ ~5% часового лимита. **Admission control:** оценка ожидания = недостающие токены / скорость; > 60 с → 503 `PROVIDER_BUDGET_EXHAUSTED` + `Retry-After`, иначе приём с позицией в очереди; **TTL в очереди — 90 с**. **SLO сквозной:** p95 от `202` до терминального статуса ≤ 2 мин — очередь ≤ 60 с (гистограмма `measurement_queue_wait_seconds`), тест ≤ 40 с, обработка ≤ 20 с. Триггер №3 — доля отказов admission > 5% попыток за 7 суток при плановой нагрузке или p95 очереди > 60 с.
- **Ledger:** `reserve → settle/refund`, идемпотентно по `Idempotency-Key` и `measurement_id`; резерв — в той же транзакции psycopg, что запись `measurement` и defer задачи.
- **Статусы:** `queued → running → partial → finished | failed | expired | rejected`. `partial` — частичные результаты (`inProgressUpdates`; в реальном времени обновляются первые 5 тестов, у нас их 3 `[V]`). Опрос — цепочка задач `schedule_in`, таймаут ≥ таймаута probe + 10 с, интервал не чаще 500 мс. Отказ при приёме — синхронный Problem 403/422/429/503 без ресурса; `rejected` — только после приёма: перепроверка ворот в `worker-measure`, kill-switch, отказ провайдера (S5-56).
- **Кеш результата:** ключ — точный канонический IP + пресет + селектор probes; TTL 15–60 мин; старше 30 мин показывается с возрастом; для целей из opt-out не отдаётся. Попадание не вызывает провайдера, не тратит MC и не расходует лимит цели, но считается в «≤ 5 уникальных целей в сутки» (S5-57, S6-21). /24 — только единица подсчёта лимитов.

### 8.5. Нормализация результата

**Алгоритм `normalize_measurement`** — выполняется один раз при завершении; нормализация фиксируется на выпуске `data_release` этого момента и не пересчитывается.

```text
procedure normalize_measurement(m, v):                      # v — выпуск data_release на момент завершения
    for (result_index, r) in enumerate(m.results):          # по probe; route_id = m.<measurement_id>.<result_index>
        vp = vantage_point(r.probe)                         # city, asn, network, tags; level — по фактическим метаданным
        H = []
        for h in r.hops:
            if h.address is null: H.append(Star(h.ttl)); continue
            (asn, src) = ip_to_as(h.address, v)
            H.append(Hop(ttl, ip, asn, src, rtt_min = h.stats.min, rtt_p50 = median(h.timings),
                         loss = h.stats.loss,
                         ptr_raw = h.resolvedHostname))     # PTR — только от Globalping, своих DNS-запросов нет (S5-19);
                                                            #   источник globalping — в source_set и basis[]
        mark_unconfirmed(H, asA = vp.asn, origins = origins_of(m.target, v), adj = v.graph)
        H.hop_class = classify(H, vp)                       # ixp_lan, access, backbone; dc_cloud — Phase 1.5
        flags.flow_stable = check_flow(r, repeats)          # методика — SP-02 [U]
        metrics.reached = last_responsive(H).ip == m.target # доступность, 1b (S6-18)
        metrics.dst_loss_pct = last_responsive(H).loss
        geo = geoproject_mvp(H, vp, m.target)               # раздел 9.2
        persist(measurement_hop, hop_geo, release_id = v.release_id); NOTIFY
```

**Алгоритм `ip_to_as`** (D-11; FR-1) — первое применимое правило.

```text
function ip_to_as(ip, v):
    if special_or_private(ip): return (null, null)                     # RFC 1918, CGNAT и т. п. — unknown
    if m = ixf_member_by_address(ip): return (m.asnum, "ixf")           # connection_list[].vlan_list[].address → asnum [V]
    if r = lpm(v.prefix_origin, ip): return (origins(r), "rib")         # logged prefix_origin выпуска, работает и при
                                                                        #   DATA_REBUILDING (S5-62); MOAS → несколько ASN, IP_ASN_MOAS
    if t = iptoasn(ip): return (t.asn, "iptoasn")
    return (null, null)
```

PeeringDB `netixlan` (`pdb`) — только после `license_grant` (C-07′). До него адрес из LAN IXP вне allowlist неотличим от обычного: он получает ASN из RIB (часто ASN самого IXP) или из iptoasn. `ip_asn_source` входит в `source_set` значения (FR-1). IPinfo к hop'ам не применяется.

**Алгоритм `mark_unconfirmed`** — правило `UNCONFIRMED_HOP_AS` (R2-2 в редакции R3-6; граничные случаи утверждены ревизией 4, S5-05). Этот раздел — владелец правила; [07-api-design.md](07-api-design.md) §9.4 и §9.6 описывают флаг в `basis[]` той же формулировкой.

```text
procedure mark_unconfirmed(H, asA, origins, adj):
    K = [h for h in H if h.asn known]               # ответившие hop'ы с известной AS, по TTL; * и hop'ы без AS пропускаются
    runs = maximal_runs_of_equal_asn(K)             # соседство и непрерывность — по K: * и hop'ы без AS отрезок не разрывают (S5-05)
    for i, run in enumerate(runs):
        X = run.asn
        if X == asA or X in origins: continue       # AS probe и origin AS цели не помечаются (R3-6)
        if len(run) > 1 or count(runs, asn = X) > 1: continue   # нужен один непрерывный отрезок длиной в один hop
        if i == 0 or i == len(runs) - 1: continue   # нет hop'а с известной AS с одной стороны (начало или конец трассы) —
                                                    #   правило к hop'у не применяется (S5-05)
        P, N = runs[i-1].asn, runs[i+1].asn
        if adj(X, P) or adj(X, N): continue         # смежна хотя бы с одним соседом — подтверждена
        run.hop.basis += UNCONFIRMED_HOP_AS         # MVP: элемент ≤ Low и в weakest (S6-41); Phase 2: M = min(M, 0,6)
        if P == N or adj(P, N): run.hop.exclude_from_alignment = true   # шаблон A–X–B
```

| Вход | Выход | Сложность | Данные | Ограничения |
|---|---|---|---|---|
| hop'ы с ASN, AS probe, origin цели, граф | флаг в `basis[]`, элемент ≤ Low (Phase 2 — пониженный фактор M), исключение из выравнивания по A–X–B | O(H), H ≤ 30; смежность — O(1) по графу AS в памяти | `as_adjacency` того же выпуска | Ловит ASN IXP, анонсирующего LAN, и типичные third-party-адреса. Пропускает ложную AS, смежную с соседом. Может пометить легитимную невидимую p2p-связь: большая часть p2p-связей в публичных BGP-данных не видна `[S]` (Ager et al., SIGCOMM 2012; Giotsas, Zhou, INFOCOM 2013) — поэтому вне шаблона A–X–B hop из выравнивания не исключается |

**Прочие шаги нормализации:**
- **AS-последовательность измеренного пути** — схлопывание подряд идущих одинаковых ASN; `*` и unknown пропускаются и отмечаются как разрывы; hop'ы с `exclude_from_alignment` в AS-проекцию не входят.
- **`flow_stable`** — по повторам. При подозрении на ECMP рёбра hop→hop зоны расхождения получают `FLOW_UNSTABLE`: в MVP элемент ≤ Low и указан в `weakest`, уровень маршрута не меняется (S6-41); в числовом индексе Phase 2 факторы B и M умножаются на 0,8 `[E]`. IP-уровень сравнения для такого пути выключается. Методику обнаружения при отсутствии Paris задаёт SP-02 `[U]`.
- **Доступность** (1b, S6-18): `metrics.reached` — последний ответивший hop совпал с целью; `metrics.dst_loss_pct` — loss последнего hop'а из MTR.
- **`hop_class` в 1b** (уточнение Stage 5): `ixp_lan` — адрес в LAN IXP из allowlist; `access` — hop в AS probe с RTT_min ≤ 5 мс; остальное — `backbone`. Класс `dc_cloud` требует диапазонов E3 (SP-01) и присваивается с Phase 1.5. Классы пишутся уже в 1b: сводки MTR — вход «Геокалибровки».
- **Сырой `jsonb`** хранится 90 дней, сводка — бессрочно и без `user_id` (S5-74); `measurement_hop` ≈ 10⁷ строк за 90 дней — верхняя граница хранения при 0,3 млн измерений, а не прогноз: ожидается ≈ 13,5–27 тыс. измерений (S5-69). Ключ hop'а — (`measurement_id`, `result_index`, `hop_idx`) (S5-61); секционирование — в [06-database-design.md](06-database-design.md).

## 9. Геолокация hop'ов и геопроекция (D-22, D-30; ревизия 3)

### 9.1. Два профиля

| | Профиль MVP (1b) | Калиброванный профиль (Phase 1.5, «Геокалибровка») |
|---|---|---|
| Основание диска | только `rtt_bound` от probe-якоря (`position_basis = cloud_region`) | `calibrated`, `rtt_bound`, `gross_floor` по допущенным парам (`method`, `hop_class`) |
| IXP LAN | подпись и подсветка IXP; диск `rtt_bound` от якоря — на общих основаниях, как у любого hop'а; позиции в городе IXP нет никогда (S6-29) | позиция по шагу IXP LAN — только для участников класса `local` |
| rDNS | сырой PTR из результата Globalping (S5-19) | допущенные правила, внутри области валидности |
| DB-IP | страна текстом | prior для дисков ≥ 200–300 км |
| Области | нет | только для наземных сегментов, радиусы обоих концов ≤ 300 км |
| Gate | G0-5 (середина 1a; порог K5 — для объёма UX дисков) | G1.5-geo |
| Системные тесты | нет | под-бакет ≤ 5% ёмкости (R3-7) |

Если G1.5-geo не пройден, остаётся профиль MVP, а не режим «список».

### 9.2. Профиль MVP

**Probe-якорь** — позиция считается проверенной, только если одновременно:
- в результате измерения у probe есть системный тег облачного региона (`aws-…`, `gcp-…`, `azure-…`, `oci-…`) и тег провайдера; Globalping присваивает их автоматически `[V]`. Принимаются только теги, точно совпадающие с кодом региона из списка провайдера; пользовательские теги содержат имя GitHub и с системными не путаются `[V]`;
- `asn` probe входит в список AS провайдера. Список AS провайдера ведётся вручную вместе с таблицей «регион → метро» (ADF §5.6 п. 1) и сверяется с origin-AS префиксов провайдера в нашей RIB (`prefix_origin`) того же выпуска; хранится рядом с `geo.cloud_region_metro`, схема — в [06-database-design.md](06-database-design.md). В SP-05 список составляется и сверяется вместе с таблицей «регион → метро» и указывается в отчёте о покрытии;
- заявленный город probe лежит не дальше U_anchor от метро региона. Проверка отсекает Local Zones и Wavelength с кодом родительского региона, только если город probe (geo-IP или правка владельца, раздел 8.2) указывает на их фактический город; иначе проверка такой probe пропустит `[U]` (11.2 №31).

Позиция якоря — метро региона по таблице «код региона → город» `cloud_region_metro` (≈ 100–150 строк, ведётся вручную по документации провайдеров). U_anchor = 100 км `[E]` хранится в `cloud_region_metro.u_anchor_km` (по умолчанию 100; S6-31). Основание для AWS — зоны доступности региона лежат в пределах 100 км друг от друга `[V]`; расстояние от метро-точки таблицы до AZ не опубликовано и проверяется в SP-05. Для GCP, Azure и OCI U_anchor — `[E]`, тоже SP-05. Остальные probes — «заявленная позиция» (`position_basis = declared`), основанием диска не служат.

**Сырой PTR** (ревизия 4, S5-19 — решено) берётся только из результата Globalping (`hops[].resolvedHostname` `[V]`). Собственных DNS-запросов `worker-measure` не делает; источник `globalping` указывается в `source_set` и `basis[]`. Замечание З-8 в [03-data-sources.md](03-data-sources.md) закрыто этим решением. rDNS в MVP не позиционирует: PTR показывается в списке hop'ов как факт без разбора.

**Алгоритм `geoproject_mvp`.**

```text
function geoproject_mvp(H, vp, B):
    tag = exact_cloud_region_tag(vp.tags)
    anchor = null
    if tag and provider_tag(vp.tags) and vp.asn in provider_asns[provider(tag)]   # список AS провайдера — рядом с cloud_region_metro
           and dist(geocode(vp.city), cloud_region_metro[tag].pos) ≤ cloud_region_metro[tag].u_anchor_km:   # по умолчанию 100 км
        anchor = cloud_region_metro[tag]; vp.position_basis = cloud_region
    else: vp.position_basis = declared
    nodes = [probe_node(vp, anchor)]      # cloud_region: метро региона, anchor_kind = probe_anchor;
                                          # declared: заявленная позиция из метаданных probe, подпись «заявленная позиция, не проверена»
    for h in H if h.responsive:
        n = {hop_idx, rtt_min, ptr_raw: h.ptr_raw, country_hint: dbip_country(h.ip)}   # страна — только текстом
        if h.ip in ixf_lan:                                     # IXP-hop из расчёта диска не исключается (S6-29)
            n.ixp_label = ixp_of(h.ip)                          # подпись «адрес из LAN IXP X; площадки: …»
            nodes.add_once(ixp_fabric_node(ixp_of(h.ip)))       # мультиточка площадок, anchor_kind = ixp_fabric
        n.distance_bound_km = round(100 * h.rtt_min)            # подпись «≤ N км от probe (по RTT)» верна и без якоря
        if anchor:
            r = 100 * h.rtt_min + anchor.u_anchor_km            # км; RTT в мс; ≈ 2/3 c в волокне
            if r ≤ 300: n.disk = {center: anchor.pos, radius_km: r, radius_basis: rtt_bound, method: rtt_proximity}
                                                                # центр — метро якоря, никогда не город IXP
            else:       n.reason_code = GEO_RADIUS_TOO_LARGE
        else:           n.reason_code = GEO_PROBE_POSITION_UNVERIFIED
        nodes.append(n)
    nodes.append(endpoint_node(B))        # S5-66: город DB-IP, anchor_kind = endpoint_geoip, «по geo-IP, не проверено»;
                                          # без города — pos = null
    segments = schematic_dashed(positioned(nodes) in traversal order)   # probe → диски и IXP → B; «порядок прохождения, не трасса»
    return {nodes, segments}              # сегменты ссылаются только на узлы из nodes; областей нет
```

| Вход | Выход | Сложность | Данные | Ограничения точности |
|---|---|---|---|---|
| hop'ы с RTT_min, метаданные probe, точка B | узлы `geo_projection` — hop'ы (диски, подписи, `reason_code`), probe, объекты IXP, точка B; сегменты | O(H) | теги результата, `cloud_region_metro` и список AS провайдеров, `prefix_origin`, IX-F allowlist, DB-IP Lite | Диск — верхняя граница при допущениях: (а) скорость сигнала ≤ 2/3 c (волокно); на радиорелейных и иных участках сигнал быстрее, и тогда граница занижена `[E]`; (б) якорь лежит в пределах `u_anchor_km` от метро-точки таблицы `[E]`. При этих допущениях обработка ICMP, асимметрия и MPLS только увеличивают RTT. Покрытие низкое: диски только у hop'ов в пределах ≈ 1–2 мс от облачного якоря (r ≤ 300 км ⇔ RTT_min ≤ 2 мс) |

**Отрисовка** (D-30; подробно — [09-frontend-map-architecture.md](09-frontend-map-architecture.md)):
- probe с подписью «позиция проверена по облачному региону» или «заявленная позиция, не проверена»;
- диски `rtt_bound` с подписью «граница по RTT от probe с проверенной позицией (облачный регион)». Диски одного probe концентричны, поэтому области между ними ничего не добавляют и в MVP не рисуются;
- IXP — мультиточка площадок (`anchor_kind = ixp_fabric`, `geometry_kind = schematic`, confidence ≤ Medium: возможны third-party-адреса `[E]`). У крупнейших IXP ≈ 40% участников удалённые `[S]`, поэтому роутер участника в город IXP не ставится. Hop из LAN IXP при якоре получает диск `rtt_bound` по общим правилам (центр — метро якоря) и подпись IXP (S6-29);
- точка B — по правилу конечных точек S5-66 (DB-IP Lite, подпись «по geo-IP, не проверено»);
- позиционированные элементы соединяет схематичная пунктирная линия «порядок прохождения, не трасса»; межконтинентальный участок — абстрактная дуга (`sea_abstract`) «кабель не определён», ≤ Low.

**Обещание UX 1b** (IR15-1, S6-32): в UX и маркетинге 1b «путь на карте» не обещается. Формулировка — «список hop'ов с подсказками; диски — где есть облачный якорь». Диски появляются, только если выбранный probe — якорь; у типичного измерения их может не быть.

**Имена `method` геолокации** (уточнение Stage 5: D-22 делегирует имена шагов этому документу, кроме `ixp_lan_ixf` и `ixp_lan_pdb`).

| `method` | Где | `radius_basis` | Статус |
|---|---|---|---|
| `rtt_proximity` | диск от проверенного probe: MVP (якорь `cloud_region`); Phase 1.5 — также якорь `landmark` (шаг 2) | `rtt_bound` | 1b |
| `ixp_lan_ixf` | шаг 1 каскада, только для класса `local` | `rtt_bound` | Phase 1.5; в MVP — только подпись, позиции в городе IXP нет (диск IXP-hop'а в MVP — `rtt_proximity` от якоря) |
| `ixp_lan_pdb` | то же по PeeringDB | `rtt_bound` | после `license_grant` |
| `rdns_rule` | собственные правила rDNS (домен оператора + шаблон кода города) | `calibrated` или `gross_floor` | Phase 1.5, после допуска правила |
| `rdns_hoiho` | правила Hoiho | `calibrated` или `gross_floor` | после письма CAIDA |
| `ripe_ipmap` | RIPE IPmap | `calibrated` | после письма RIPE NCC |
| `dbip_prior` | DB-IP Lite как prior, никогда не единственный источник точки | `calibrated` (радиусы ≥ 200–300 км) | Phase 1.5 |

**Gate G0-5** (середина 1a, S6-37, S6-13): системные теги облачного региона и провайдера приходят в результатах MTR `[V]`; таблица «регион → метро» составлена и сверена с городами из `GET /v1/probes`; контрактный тест профиля зелёный. Если нет — режим «список»: hop'ы без дисков, на карте — probe, IXP и B. Покрытие условием прохождения не является. **Фальсифицируемая часть G0-5:** K5 ≥ 20% `[E]` на эталонных сценариях SP-10 — вход решения об объёме UX дисков в 1b, а не о профиле. При K5 < 20% UX 1b строится вокруг списка hop'ов, для дисков — только отрисовка и легенда, остаток UX-работ профиля (≈ 0,25 ИМ) уходит в буфер.

**Контрактный тест профиля** (критерий выхода 1b; ADF §2.6 в редакции S6-31, S6-29) проверяет правильность, а не только верхнюю границу. Для каждого диска:
1. `position_basis = cloud_region`, `radius_basis = rtt_bound`;
2. центр равен метро региона `cloud_region_metro[tag]`;
3. `radius_km` = 100 × RTT_min + `u_anchor_km` региона с допуском округления ≤ 1 км; RTT_min — из того же результата MTR;
4. `radius_km` ≤ 300, иначе диска нет и `reason_code = GEO_RADIUS_TOO_LARGE`;
5. нет ни одной позиции по rDNS, DB-IP или заявленной позиции probe и ни одного центра в городе IXP: hop из LAN IXP получает диск по тем же правилам, что любой hop, и подпись IXP. Ни один элемент «город» в `compare` не берётся из города hop'а (S5-01);
6. золотой набор записанных MTR с ожидаемым выходом: probe-якорь, не-якорь, IXP-hop, граница RTT_min = 2 мс.

DDL `hop_geo` держит CHECK (`center IS NULL OR (position_basis = 'cloud_region' AND radius_basis = 'rtt_bound' AND radius_km <= 300)`) для профиля MVP; в Phase 1.5 он расширяется миграцией ([06-database-design.md](06-database-design.md) §10.1).

**Отчёт о покрытии SP-05** (11.2 №32; вход G1.5-geo, раннего старта «Геокалибровки» и условия №29; значения — в [15-risks-and-limitations.md](15-risks-and-limitations.md) §5.5.1):
- доля probes-якорей среди онлайн-probes по странам и метро (K1; по `GET /v1/probes`, без расхода тестов);
- доля hop'ов реальных трасс с диском (K2); доля трасс с подписью IXP (K3); доля трасс без единого диска (K4);
- **K5** (ревизия 4, IR15-1; утверждённая метрика) — доля измерений, у которых probe, выбранный по умолчанию (подбор до L3), является якорем. Считается на эталонных сценариях SP-10 и на выборке реалистичных A (eyeball- и корпоративные сети); K2 и K4 — отдельно на этой выборке. Порог G0-5 — K5 ≥ 20% `[E]` (S6-13). K5 вместе с K2 и K4 входит в критерий выхода 1b и во вход решения о раннем старте «Геокалибровки» (S6-32);
- **K5 по prod-запросам** `measured` за первые 30 дней публичного периода: < 50% `[E]` при том, что SP-01 не разрешил E3, — триггер условия №29 (парк ориентиров; «топ-30 метро» отменено, K6 не вводится; S6-33);
- список AS облачных провайдеров, сверенный с `prefix_origin`, и таблица «регион → метро» — приложением к отчёту.

### 9.3. Калиброванный профиль (Phase 1.5, gate G1.5-geo)

Пакет «Геокалибровка» ≈ 2–2,6 ИМ `[E]`: владелец — geospatial, исполнитель — вместе с routing; первые 2–3 мес. Phase 1.5. Методика ревизий 1–2 сохранена и исправлена по R3-1…R3-5, чтобы Phase 1.5 начинался с корректного текста. Полный текст — ADF §5.6, п. 1–8.

**Каскад** — вычисляется только на источниках, допустимых для публичного вывода; результат несёт `source_set` (FR-1). RTT-фильтр ко всем шагам — не дальше ≈ 100 км × RTT_min от probe **с проверенной позицией**. Шаг применяется, только если пара (`method`, `hop_class`) допущена; иначе hop идёт к следующему шагу или остаётся без позиции (`GEO_METHOD_NOT_VALIDATED`).

```text
function cascade_calibrated(hop, verified_probes):
    for step in [ixp_lan_ixf, rtt_proximity, rdns_rule, ripe_ipmap, dbip_prior]:
        if not admitted(step, hop.hop_class) or outside_validity_area(step, hop): continue
        cand = step.locate(hop)
        if cand and rtt_feasible(cand, hop, verified_probes): return cand
    return none(GEO_METHOD_NOT_VALIDATED)

# Радиусы (R3-5):
#  ixp_lan_ixf (только класс local): max(разнесение площадок; d(probe, ближайшая площадка) + 100 км × RTT_min + U_probe)
#  rtt_proximity:                     100 км × RTT_min + U_probe
#  rdns_rule:                         только после ≥ m ≈ 5–10 определённых исходов E5/E2 без грубых промахов;
#                                     ≥ 2 грубых промаха на эталоне — правило отключается целиком
#  итоговый radius_km: calibrated = k_m · radius_raw_km; gross_floor = max(radius_raw_km, r_gross)
```

**Классы hop'ов:** `ixp_lan`, `dc_cloud` (диапазоны E3), `access` (AS probe, RTT_min ≤ 5 мс), `backbone`.

**Эталон `geo_reference`** — только на коммерчески переносимых источниках (CAIDA, PeeringDB и IPmap эталоном не служат), стратифицирован по `hop_class`, групповой hold-out 50/50 (IXP, /24 или /48, город; для rDNS — группы по правилу).

| Класс | Эталон | `r_ref` | Что проверяет |
|---|---|---|---|
| E1 | LAN одноплощадочного IXP из allowlist, только участники, прошедшие E5 как локальные | max(метро ≈ 25–50 км; 100 км × RTT_min + U_probe) (R3-4) | радиусы ≥ 2 · `r_ref`; шаг IXP LAN не проверяет |
| E2 | hop с RTT_min ≤ 0,5–1 мс от другого проверенного probe | 50–100 км + U_probe → ≈ 100–200 км | радиусом — только ≥ 200–400 км; грубые ошибки — все методы |
| E3 | опубликованные диапазоны облаков и хостеров (условия — SP-01 `[U]`) | ≈ 50 км | `dc_cloud` |
| E4 | rDNS, подтверждённый RTT от ≥ 2 проверенных probes | радиус пересечения дисков | DB-IP prior, RTT-близость, IXP LAN; rDNS не проверяет |
| E5 | согласованность по RTT из ≥ 2 проверенных DC-probes заявленного города | — | только грубые ошибки |

**E5 и промахи (R3-3):** попадание — RTT_min ≤ τ_hit (≈ 1 мс, калибруется по E3, потолок 2 мс) хотя бы от одного probe; промах — RTT_min ≥ τ_miss ≈ 10 мс от всех при ≥ 2 probes из разных AS; между — «не определено», в n не входит. Доказанный промах — нарушение скорости света: 100 км × RTT_min < d(X, Y) − (U_probe + `r_ref`), или попадание ≤ τ_hit у города дальше 500 км от заявленного. Порог считается по доказанным промахам, чувствительность — по подозреваемым.

**Две проверки** на пару (`method`, `hop_class`), n ≥ 100 на hold-out, интервал Wilson:
- **проверка радиуса** (есть пригодный класс E1–E4, `r_ref` ≤ 0,5 · радиуса) — доля эталонов внутри диска ≥ 90%;
- **проверка грубых ошибок** (пригодного класса нет: IXP LAN, rDNS городского уровня) — доля без грубой ошибки ≥ 95% при «не определено» ≤ 25% (кроме `ixp_lan_ixf`). Без грубой ошибки — попадание E5 или расстояние до E2/E4 ≤ `r_gross` + `r_ref` ≈ 300 км (R3-2); 500 км — только метрика отчёта. Итоговый радиус не меньше подтверждённого масштаба: `rtt_bound` для `ixp_lan_ixf`, иначе `r_gross` = 100 км × τ_hit + U_probe ≈ 150–200 км.
- **`k_m`** ∈ [max(1; 2 · `r_ref` / `radius_raw_km`); 3] подбирается только на `fit` и исправляет только систематическое занижение. Пара не позиционирует при n < 100, при недостижимом пороге с `k_m` ≤ 3 или при медианном радиусе > 500 км.
- **Для `ixp_lan_ixf`** (R3-3): условие допуска — проверка позиций probe и E2/E4; воспроизводимость по E5 — мониторинг; предел 25% не применяется.

**Позиция probe** (R3-1): якорь по (а) тегу облачного региона (U_probe = U_anchor = 100 км) или (б) положительному доказательству города — RTT_min ≤ 1 мс до ориентира в заявленном метро. U_probe вычисляется пересечением дисков вокруг ориентиров; probe с U_probe > 100 км не используется. Кортеж метаданных с разными профилями RTT — непроверенный. Проверка по ≥ 6 ориентирам на разных континентах — только фильтр грубых ошибок. Кеш `probe_position_check` — 30 дней. Парк ориентиров (≈ 10–15 VM, ≈ $50–100 в месяц) — только по условию №29.

**`ixp_member_locality`:** `local` (RTT_min ≤ τ_hit от проверенного DC-probe в городе IXP), `remote` (≥ τ_miss от всех, ≥ 2 probes), `undetermined`. Кеш — 30 дней, обновление раз в месяц; новый адрес получает `undetermined` и ставится в очередь под-бакета. Шаг 1 — только для `local`. Условие №27 — при доле `local` < 30% `[E]`.

**Непрерывная проверка:** поток `calibration_pair` типа `geo`, еженедельно по парам на окне 30 дней; при n < 100 — окно 90 дней и целевые эталонные ping'и (≈ 300–600 тестов в месяц); пара рисуется дисками только при n ≥ 100 за ≤ 90 дней. Ниже порога — новая версия `k_m` или отключение (условие №25).

**Режимы G1.5-geo** (доля hop'ов с итоговым `radius_km` ≤ 200 км по допущенным парам; отчитываются также 100 и 300 км):

| Доля | Что показываем |
|---|---|
| ≥ 50% | диски + области «область, не трасса» |
| 30–50% | только диски |
| < 30% или ни одна пара не допущена | калиброванный профиль не включается, остаётся профиль MVP |

**Системные тесты** — под-бакет ≤ 5% платформенной ёмкости ≈ 12,6 тыс. тестов в месяц (350 × 720 × 5%). Ожидаемый расход ≈ 3–11 тыс. в месяц по ADF и ≈ 4–13 тыс. по оценке рецензента R3; потолок ≈ 12,6 тыс. держит условие №28. Стоимость ≈ $1–3 в месяц. Запуск только вне пика, при 429 под-бакет снимается первым; при исчерпании классы остаются `undetermined`. Включается только с профилем системной политики целей (R3-7, владелец — security, [11-security.md](11-security.md)) и пунктом (б) письма Globalping.

### 9.4. Геолокация конечных точек

Город — DB-IP Lite, ASN — своя RIB; IPinfo Lite не используется, MaxMind GeoLite — не в публичном контуре. Для eyeball-адресов geo-IP заметно точнее, чем для роутеров `[S]`. Конечная точка ASN точки на карте не получает (FR-6). Правило позиции концов (ревизия 4, S5-66) — раздел 6.4: IP — город DB-IP (`anchor_kind = endpoint_geoip`, «по geo-IP, не проверено»); prefix — только при одном городе на весь префикс; ASN и geo-IP уровня страны — `pos = null`. Город hop'а по DB-IP не определяется никогда: для hop'ов DB-IP — только страна текстом.

### 9.5. Физический путь вне MVP (ТЗ §6 вопросы 4–5)

- **`physical_inferred` в MVP нет** (C-05). В 1b физический слой — это только геопроекция `measured`. Логический путь кабелей не получает никогда.
- **Кабельные кандидаты — Phase 1.5, не раньше включения калиброванного профиля** (ревизия 4, S5-04; условие №7): C-04 = лицензия TeleGeography (G0-6); пройден G1.5-geo; top-1 ≥ 60–70% `[E]` на эталоне Phase 1.5 (`geo_reference`, hold-out) с латентной проверкой; пройдена UX-проверка. SP-05 эталона не строит. Скорингу нужны позиции обоих концов морского сегмента, а в профиле MVP hop'ы позиционируются только в ≈ 1–2 мс от якоря.
- **Скоринг** — по образцу Nautilus `[S]`: кандидаты — кабели с landing points в радиусе неопределённости обоих концов морского сегмента; фильтр латентной согласованности ΔRTT_min ≥ 2 · L_cable / (200 км/мс) − ε; S = f × [0,5·(C₁ + C₂) + 0,4·(2 − d₁ − d₂) + 0,1·(O₁ + O₂)], f = 0,5 для «точно подводных» и 0,25 для «возможно подводных», плюс множитель латентной согласованности `[E]`. Выдаются top-3 с весами, потолок Low. Опора: у Nautilus top-1 ≈ 77% на 328 линках, отобранных targeted traceroute, — не независимая выборка `[S]`.
- Landing points не синтезируются. Наземные трассы волокна в открытых данных почти отсутствуют: в калиброванном профиле — «область, не трасса», в MVP — ничего.

## 10. Confidence Score (D-21)

**Ревизия 4, ч. 2 (S6-41): в MVP Confidence Score — порядковая шкала по таблице правил, без численного индекса.** Веса `[E]`, T½ и пороги score без калибровки дали бы ложную точность; честность в UI держат класс доказательства и репрезентативность. ТЗ §6 требует Confidence Score «где это технически оправдано» — в MVP оправдан порядковый уровень. API MVP: `confidence {level, observation_level, weakest, coverage, basis[]}` и `representativeness {level, substituted_from, cap}` — **без `score`**. Числовой индекс (раздел 10.4) включается в Phase 2 после калибровки по `calibration_pair` типа `path` (ECE < 0,05, условие №41) аддитивным изменением `/v1`. Значения ревизии 4 для индекса — стартовый B для S3 и S4 (S5-02), G вне элемента маршрута (S5-03), T½ = 24 ч (S5-07) — сохраняются как вход Phase 2.

### 10.1. Таблица правил MVP

| Шаг | Правило MVP (ADF §5.7) | Код в `basis[]` и `effect` |
|---|---|---|
| База уровня наблюдения | S0, S1 и `measured` — High; S2 — Medium; S3 — Low; S4 — Speculative | — (видно из `substitution.level` и `kind`) |
| Флаги маршрута | MOAS у префикса B или AS_SET в пути → ≤ Medium; данные RIB-вида старше 10 ч → на ступень ниже; `measured` старше 30 мин — только подпись возраста | `DST_PREFIX_MOAS`, `AS_SET_PRESENT` — `cap`; `DATA_AGE` — `step_down` (RIB-вид) или `info` (`measured`) |
| Элементные флаги | `UNCONFIRMED_HOP_AS`; подозрение на ECMP для рёбер hop→hop → элемент ≤ Low и указан в `weakest`; уровень маршрута не понижают | `UNCONFIRMED_HOP_AS`, `FLOW_UNSTABLE` — `element_low` |
| Потолок по типу | `logical_inferred`, гео-гипотезы, кабельные кандидаты, морские участки — ≤ Low | `TYPE_CAP` — `cap` |
| Итог | `final_level` = min(уровень наблюдения, потолок репрезентативности из раздела 10.2, потолок по типу) | — |

Поля `confidence` в MVP:
- `observation_level` — уровень наблюдения: база с учётом флагов маршрута; строка UI «Достоверность наблюдения»;
- `level` — итоговый уровень, равен `final_level` конверта; по нему клиент управляет прозрачностью и скрытием Speculative и его не пересчитывает;
- `weakest` — `{position, level, code}` самого слабого элемента с элементным флагом или `null`, если таких элементов нет;
- `coverage` — 1,0 у логического пути; у `measured` — доля ответивших hop'ов с известной AS среди всех TTL;
- `basis[]` — коды и `effect` по перечню раздела 3.5.

**Confidence узла `geo_projection`** в MVP — основание и радиус (`radius_basis = rtt_bound`, `radius_km` ≤ 300, подпись «≤ N км») без числа. Точность позиции показывается подписью радиуса и confidence узла и на уровень маршрута не влияет (S5-03).

### 10.2. Репрезентативность и итоговый уровень

`representativeness` = `{level, substituted_from, cap}` (в MVP без `score`, S6-41); в уровень наблюдения не входит, это потолок итогового уровня (ROUTING-3, IR-3).

| Уровень подстановки | Потолок |
|---|---|
| L0 / S0 | нет |
| L1 / S1 | High |
| L2 / S2 (один U) | Medium |
| L3 / S2 (несколько U) | Medium |
| L4 / L5 / S3 | Low |
| S4 | Speculative |

`final_level` = `confidence.level` = min(`observation_level`, `representativeness.cap`, потолок по типу).

### 10.3. Маршрут

**Алгоритм `route_confidence_mvp`** (ревизия 4, ч. 2, S6-41).

```text
function route_confidence_mvp(route, elements, total_ttl):
    obs = base_level(route)                  # S0, S1, measured → High; S2 → Medium; S3 → Low; S4 → Speculative
    if route.dst_prefix_moas or route.flags.as_set_present:
        obs = min(obs, Medium)               # DST_PREFIX_MOAS, AS_SET_PRESENT (cap)
    if route.kind == logical_observed and age(route.valid_as_of) > 10 h:
        obs = step_down(obs)                 # DATA_AGE (step_down); у measured старше 30 мин — только подпись возраста
    for e in elements:                       # AS-hop логического пути; ответивший hop measured
        e.level = obs
        if e.has(UNCONFIRMED_HOP_AS) or e.has(FLOW_UNSTABLE): e.level = min(e.level, Low)   # уровень маршрута не меняется
    weakest = argmin_level(e for e in elements if e.level < obs) → {position, level, code} or null
    coverage = 1.0 if logical else responsive_hops_with_known_as / total_ttl
    level = min(obs, route.representativeness.cap, type_cap(route))
    return {level, observation_level: obs, weakest, coverage, basis: flags + reason_codes}
```

Доля hop'ов с диском в `coverage` не входит и отчитывается в сводке `geo_projection`: в профиле MVP она низкая по построению.

| Вход | Выход | Сложность | Данные | Ограничения |
|---|---|---|---|---|
| маршрут, элементы с флагами, число TTL | `confidence` маршрута | O(E) | — | Уровень — порядковая шкала, не вероятность; литературные точности (RouteScope, Hoiho, Nautilus) как вероятности не используются |

### 10.4. Числовой индекс Phase 2 и примеры `[E]`

**Примеры MVP (таблица правил).**

| # | Маршрут | База | Флаги маршрута | Элементные флаги | `observation_level` | Потолок | `final_level` |
|---|---|---|---|---|---|---|---|
| 1 | S0, дамп 4 ч | High | — | — | High | нет | High |
| 2 | S0, дамп 11 ч | High | RIB-вид старше 10 ч → ступень ниже | — | Medium | нет | Medium |
| 3 | S1, у pfx(B) MOAS | High | MOAS → ≤ Medium | — | Medium | High | Medium |
| 4 | S2, один U | Medium | — | — | Medium | Medium | Medium |
| 5 | S3, путь peer'а X | Low | — | — | Low | Low | Low |
| 6 | S4, общий хвост | Speculative | — | — | Speculative | Speculative | Speculative: свёрнутая строка (S5-67) |
| 7 | `measured` L1, 12 ответивших hop'ов из 15 TTL, один `UNCONFIRMED_HOP_AS` | High | — | этот hop ≤ Low, он в `weakest` | High | High | High; `coverage` = 0,8 |
| 8 | Тот же путь из probe уровня L4 | High | — | то же | High | Low | Low |
| 9 | `measured` L1, два hop'а с дисками r = 120 и 180 км | High | — | — | High | High | High — как без дисков; точность — подпись радиуса и confidence узла |

**Числовой индекс Phase 2** — включается после калибровки (условие №41). c_e = exp( Σ w_k · ln k / Σ w_k ) по присутствующим факторам k ∈ {B, F, A, M}. **G в c_e элемента маршрута не входит** (ревизия 4, S5-03): верная грубая позиция не должна понижать достоверность наблюдения. Веса элемента маршрута без G перенормированы: w_B 0,41, w_F 0,18, w_A 0,23, w_M 0,18 `[E]`. Отсутствующий фактор в среднее не входит, остальные веса нормируются.

| Фактор | Определение | Стартовые значения `[E]` |
|---|---|---|
| **B** — тип наблюдения | раздел 7.1 для S-уровней; для `measured` — тип hop'а | S0 0,90; S1 0,85; S2 0,70; S3 0,90 (путь peer'а X наблюдался у X); S4 0,85 (общий хвост — наблюдаемый суффикс, как S1) (S5-02); ответивший hop `measured` 0,95; AS-hop в проекции traceroute 0,85; `logical_inferred` 0,45 × 1,0 / 0,8 / 0,6 по рангу; гео-гипотеза 0,35; кабельный кандидат — p(cable) · 0,8 |
| **F** — свежесть | F = max(0,3; 2^(−age/T½)), age — от `valid_as_of` | T½ для RIB-вида и `as_adjacency` — 24 ч (S5-07): F(10 ч) = 2^(−10/24) ≈ 0,75, уровень не «пилит» внутри цикла ingest; `measured` — по `research/stage2/routing.md` §C (24 ч). T½ калибруется в Phase 2 вместе со score |
| **A** — согласованность источников | Beta-среднее (1 + n_agree) / (2 + n_agree + n_disagree) | `logical_observed`: сессии той же peer-AS в RIS и RouteViews с тем же путём. `measured`: источники IP→AS (`ixf`, `rib`, `iptoasn`) с тем же ASN. Один источник — 0,67; два согласны — 0,75; два расходятся — 0,50 |
| **M** — однозначность IP→AS | по `ip_asn_source` | AS-hop логического пути — 1,0; `rib` с единственным origin — 1,0; `rib` MOAS — 0,7; `ixf` — 0,9; `iptoasn` — 0,5; `UNCONFIRMED_HOP_AS` — 0,6 (не выше базового) |
| **G** — точность позиции (**только confidence узла `geo_projection`**) | G = 1 / (1 + r / 50 км), r — итоговый `radius_km` | MVP-профиль: только `rtt_bound` от якоря, r ≈ 100–300 км → G ≈ 0,14–0,33; позиции калиброванного профиля — T½ 90 сут. Заявленный, непроверенный радиус в G не попадает; в `basis[]` G показывается только у узла |

Значения B, A, M и T½ для `measured` — из `research/stage2/routing.md` §C. **Потолок по типу:** `logical_inferred`, гео-гипотезы, кабельные кандидаты и морские участки — не выше Low при любом score.

**Маршрут Phase 2:** `score` = exp(mean(ln c_e)) по элементам (стартовые веса элементов равны `[E]`); `level` — High (≥ 0,80) / Medium (0,50–0,79) / Low (0,20–0,49) / Speculative (< 0,20); при `weakest` < 0,2 — не выше Medium (`WEAKEST_LINK_CAP`); `basis[]` — разложение по факторам. Score — «индекс достоверности (не вероятность)».

**Примеры числового индекса** (веса ревизии 4; F(4 ч) ≈ 0,89, F(10 ч) ≈ 0,75, F(10 мин) ≈ 1,0).

| # | Элемент | B | F | A | M | c_e | Уровень по score | Потолок | `final_level` |
|---|---|---|---|---|---|---|---|---|---|
| 1 | AS-hop S0, дамп 4 ч, одна сессия | 0,90 | 0,89 | 0,67 | 1,0 | 0,855 | High | нет | High |
| 2 | То же, дамп 10 ч | 0,90 | 0,75 | 0,67 | 1,0 | 0,829 | High | нет | High |
| 3 | AS-hop S2, один U, 4 ч | 0,70 | 0,89 | 0,67 | 1,0 | 0,772 | Medium | Medium | Medium |
| 4 | AS-hop S3, путь peer'а X, 4 ч | 0,90 | 0,89 | 0,67 | 1,0 | 0,855 | High | Low | Low |
| 5 | AS-hop S4, общий хвост, 4 ч | 0,85 | 0,89 | 0,67 | 1,0 | 0,836 | High | Speculative | Speculative |
| 6 | Hop `measured` без позиции, `rib` и `iptoasn` согласны, 10 мин | 0,95 | ≈ 1,0 | 0,75 | 1,0 | 0,916 | High | по L | — |
| 7 | Тот же hop с диском, RTT_min 1,2 мс → r = 220 км | 0,95 | ≈ 1,0 | 0,75 | 1,0 | 0,916 | High | по L | — |
| 8 | Hop `ixf` | 0,95 | ≈ 1,0 | 0,67 | 0,9 | 0,875 | High | по L | — |
| 9 | Hop с `UNCONFIRMED_HOP_AS`, один источник | 0,95 | ≈ 1,0 | 0,67 | 0,6 | 0,814 | High + флаг | по L | — |

У hop'а из примера 7 G = 1 / (1 + 220 / 50) ≈ 0,185 входит только в confidence узла `geo_projection`; c_e элемента маршрута тот же, что без диска (0,916). До ревизии 4 те же hop'ы давали 0,914 и 0,720, и маршрут с верными дисками выглядел менее достоверным (раздел 20, п. 2).

**Маршрут `measured`, уровень L1:** 15 TTL, 12 ответивших hop'ов — 10 без элементных флагов (из них 2 с дисками r = 120 и 180 км; c_e 0,916 у всех десяти), 1 `ixf` (0,875), 1 с `UNCONFIRMED_HOP_AS` (0,814). score = 0,903 → High — **одинаково с дисками и без них**; `weakest` = 0,814 (hop с `UNCONFIRMED_HOP_AS`); `coverage` = 12/15 = 0,8; потолок L1 = High → `final_level` High. Тот же путь из probe уровня L4 → `final_level` Low. G узлов с дисками — 0,294 и 0,217 — показывается только у узлов.

### 10.5. UI и калибровка

- Главная подпись — класс доказательства и радиус. Две строки: «Достоверность наблюдения» (`confidence.observation_level`) и «Насколько это путь из A» (`representativeness`). Уровень берётся из API, клиент его не пересчитывает. Speculative скрыт по умолчанию: маршрут уровня Speculative (в том числе S4) — свёрнутая строка «есть гипотеза уровня Speculative, скрыта» с кнопкой показа, на карте — только после раскрытия (S5-67). Числа в MVP нет; с Phase 2 score — только в пояснении как «индекс достоверности (не вероятность)». Методика публикуется на странице «Как мы измеряем».
- `calibration_pair` типа `path` пишется с 1b: утверждение (S- или L-уровень) ↔ наблюдение (traceroute из той же AS). Калибровка числового индекса — Phase 2, isotonic regression, цель ECE < 0,05 (условие №41). В `commercial` калибровать на данных Atlas без разрешения нельзя.

## 11. Сравнение маршрутов (ТЗ §1 C, ТЗ §6 вопросы 7 и 9)

### 11.1. Вход, лимиты, гранулярность

- `GET /v1/routes/compare?ids=` (≤ 8 маршрутов) или `POST /v1/routes/compare` по спецификациям; в UI — до 8 на desktop и до 5 на mobile, по умолчанию 3; лимит считается по нарисованным линиям (`route_id`): измерение с 3 probes — до 3 линий (S5-67). Маршруты независимы: A→B, C→D, E→F.
- `ids` декодируются по правилу раздела 3.3 (S5-47): `r1.` — spec и `release_id`, пересчёт на этом выпуске, а если он удалён — на текущем с `meta.superseded_route_id`; `m.` — результат измерения. `compare` с `m.`-id — только вошедшим, `private, no-store`, иначе 401 `AUTH_REQUIRED` (S5-48).
- Выравнивание и метрики считает **backend**; клиент только рисует, локальный расчёт — лишь для hover.

| Пара `kind` | Общая гранулярность | Фаза |
|---|---|---|
| логический ↔ логический | AS | 1a |
| логический ↔ измеренный | только AS; IXP и город — `null` + `KIND_NOT_APPLICABLE` | 1b |
| измеренный ↔ измеренный | AS, IXP, город (три источника, ниже); RTT; доступность (`reached_share`, S6-18) | 1b (ступень 2 лестницы сокращений может перенести IXP, город и RTT в Phase 1.5) |
| IP-уровень | только измеренный ↔ измеренный после 2–3 повторов, со штрафом confidence | в фазах 1a/1b ADF §5.8 не указан; уточнение Stage 5 — с периодическими измерениями Phase 2 |

**Город для измеренных путей в 1b** (ревизия 4, S5-01 — уточнение Stage 5 утверждено; ADF §5.8, реестр 10.15). В профиле MVP у hop'ов нет города. Элементы гранулярности «город» образуют только элементы с явным основанием, и основание пишется в элемент (`city_basis`, раздел 3.5):
1. `anchor_metro` — метро probe-якоря (`position_basis = cloud_region`); у probe с заявленной позицией такого элемента нет;
2. `ixp_city` — город площадки **одноплощадочного** IXP из IX-F (один `switch[].city`), через LAN которого прошёл путь, с подписью «город IXP, не позиция роутера». У многоплощадочного IXP элемент — только сам IXP (гранулярность IXP), города нет;
3. `endpoint_geoip` — город точки B по DB-IP с подписью «по geo-IP».

Город hop'а по DB-IP, rDNS или заявленной позиции probe не используется никогда; это проверяет контрактный тест профиля (раздел 9.2, п. 5). Город логического пути в MVP не сравнивается.

### 11.2. Метрики

| Метрика (ТЗ §1 C) | Определение | Логический | Измеренный | Фаза |
|---|---|---|---|---|
| Количество AS | длина нормализованной AS-последовательности | да | да (AS-проекция) | 1a / 1b |
| Количество сетевых переходов | ответившие и все hop'ы | — | да | 1b |
| Latency | RTT_min и p50 конца пути (p50 — по `timings[]`) | RTT_lb; без позиции конца — `null` + `ENDPOINT_NOT_POSITIONED` | RTT_min, p50 | 1b |
| Длина физического маршрута | физический путь неизвестен. Только `distance_lb_km` — «длина по большой окружности через позиционированные элементы (нижняя оценка)», `ST_Length(geography)` на сервере; появляется с калиброванным профилем, в 1a/1b не отдаётся (S6-18) | нет | нижняя оценка | Phase 1.5 |
| Доступность | только `measured` (S6-18): `reached` — последний hop совпал с целью; `dst_loss_pct` — loss последнего hop'а из MTR; в `compare.metrics` — `reached_share`. Доля успешных повторов — Phase 2 | — | да | 1b / Phase 2 |
| Стабильность | доля времени без смены AS path, `originated_at` в `PathObservation` и повторные измерения — Phase 2 (история, S6-18). В 1b — только флаг `flow_stable` измерения как признак ECMP | Phase 2 | Phase 2 | Phase 2 |
| Общие узлы и участки; различия | общие элементы, Jaccard, LCS-выравнивание, точки расхождения и схождения | да | да | 1a / 1b |
| Альтернативные варианты | раздел 14 | | | 1a / Phase 2 |

**Алгоритм `rtt_lb`.** RTT_lb = 2 · d_gc / v, v = 200 км/мс (≈ 2/3 c в волокне) `[S]`, то есть 1 мс на каждые 100 км. d_gc — расстояние между городами конечных точек (правило позиции концов S5-66, раздел 6.4); если у точки известен радиус неопределённости, он вычитается (нижняя граница не должна завышаться). Если у точки нет позиции (ASN, prefix без единого города, geo-IP только до страны), метрика — `null` + `ENDPOINT_NOT_POSITIONED` (ревизия 4, S5-06). Сложность O(1). Примеры `[E]` (haversine, R = 6 371 км): Москва–Франкфурт 2 021 км → 20,2 мс; Амстердам–Нью-Йорк 5 863 км → 58,6 мс; Франкфурт–Сингапур 10 258 км → 102,6 мс. Минимальный ping медианно более чем в 3 раза выше c-latency (Bozkurt et al., PAM 2017) `[S]`; one-way delay без синхронизированных часов не измерить, RTT/2 — допущение симметрии. Per-hop RTT в traceroute не аддитивны (ICMP slow path, асимметрия обратного пути), поэтому используются только минимумы и только как ограничения. Inflation (RTT_min / RTT_lb) — в latency-сравнении Phase 2.

### 11.3. Нормализация последовательностей

```text
function normalize_sequence(obs, granularity, v):
    if granularity == AS:
        s = obs.as_chain (logical) or obs.as_projection (measured, без exclude_from_alignment, без разрывов)
        s = dedup_consecutive(s)                       # без prepending
        s = [a for a in s if not as_set(a) and a not in rs_asns]
        s = [org_group(a) if same_rir_group(a) else a for a in s]   # свёртка siblings — только для равенства
    if granularity == IXP:  s = [hop.ixp_label.ixp_id for hop in obs.hops if hop.ixp_label]
    if granularity == city:                            # только measured, 1b (S5-01)
        s = ([anchor_metro(vp)] if vp.position_basis == cloud_region else [])     # city_basis = anchor_metro
          + [ixp.city for ixp in obs.ixps if single_site(ixp)]                     # city_basis = ixp_city; многоплощадочный — не город
          + ([city_dbip(B)] if city_dbip(B) else [])                               # city_basis = endpoint_geoip
        # город hop'а по DB-IP, rDNS или заявленной позиции probe — никогда (контрактный тест, раздел 9.2)
    return s
```

Свёртка siblings — по группе opaque-id внутри одного RIR и только если SP-01 подтвердил условия (FR-14); иначе без свёртки.

### 11.4. Выравнивание и общие элементы

**Алгоритм `align_pair`.**

```text
function align_pair(s1, s2):
    script = myers_diff(s1, s2)                       # O((n+m)·D); LCS = совпадающие участки
    lcs_len = Σ len(equal runs)
    return {
      lcs_similarity: lcs_len / max(len(s1), len(s2)),
      jaccard: |set(s1) ∩ set(s2)| / |set(s1) ∪ set(s2)|,
      common_segments: equal runs длиной ≥ 1 с позициями в обоих маршрутах,
      divergence_point: последний элемент общего префикса (если он есть),
      convergence_point: первый элемент общего суффикса (если он есть) }

function shared_elements(routes, granularity):
    for e in ∪ elements: support(e) = {r : e ∈ r}
    shared_all = {e : |support(e)| == |routes|};  shared_some = {e : |support(e)| ≥ 2}
    conf_match(e) = min(уровень элемента e по маршрутам из support(e))   # MVP — порядковые уровни (S6-41);
                                                                           #   Phase 2 — min(c_e); для города — min по элементам
```

| Вход | Выход | Сложность | Данные | Ограничения |
|---|---|---|---|---|
| 2–8 нормализованных последовательностей | попарные `alignment`, `shared` с уровнем совпадения | ≤ 28 пар × O((n+m)·D), n, m ≈ 3–15 AS — микросекунды | `PathObservation` из `RouteSet` | Совпадение AS не означает общего роутера или города: у AS нет одной географии. Пропущенные коллекторами связи искажают «различия» |

- **Различия** — элементы вне `shared_all` с позицией и маршрутом; «точка расхождения» и «точка схождения» — для маршрутов с общим началом или концом.
- **Уровень совпадения** — минимальный уровень элемента среди участников (в Phase 2 — min(c_e)); для IXP — min; для города — min по элементам, давшим город, с их `city_basis`.
- Сводный индекс сходства с весами по уровням (routing §B.7) в MVP не вводится: показывается разложение по уровням.

### 11.5. Окно времени

`compare` всегда несёт окно `observed_at` (min и max по маршрутам). Порог предупреждения `TIME_WINDOW_MISMATCH` зависит от пары (ревизия 4, S5-12; ADF §5.8):
- маршруты одного `kind` — разница `observed_at` > 6 ч `[E]`;
- пара `logical_observed` ↔ `measured` — > 16 ч `[E]`: цикл RIB-вида 8 ч + допуск staleness 2 ч + 6 ч. У логического пути `observed_at` — время дампа коллектора peer'а (до 8–10 ч назад), поэтому порог 6 ч давал бы предупреждение почти на каждой смешанной паре.

Сравнение при предупреждении продолжается. Пороги калибруются в SP-08.

### 11.6. Пример ответа (иллюстрация; нормативно — 07)

Форма — по [07-api-design.md](07-api-design.md) §9.6; поля `similarity.lcs`, `alignment.divergence_point` и `alignment.convergence_point` — предложение routing.

```json
{
  "data": {
    "routes": [
      {"route_id": "r1.eyJhIjoiMjAzLjAuMTEzLjEwIiwi….1042", "kind": "logical_observed", "observed_at": "2026-12-15T02:00:00Z", "label_index": 1},
      {"route_id": "m.msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM.0", "kind": "measured", "observed_at": "2026-12-15T09:40:00Z", "label_index": 2}
    ],
    "granularity": "as",
    "projections": [
      {"source_kind": "logical_observed", "source_id": "r1.eyJhIjoiMjAzLjAuMTEzLjEwIiwi….1042", "method": "as_chain_dedup", "lossy": true,
       "sequence": [64496, 64499, 64511]},
      {"source_kind": "measured", "source_id": "m.msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM.0", "method": "as_sequence", "lossy": true,
       "sequence": [64500, 64496, 64499, 64511],
       "excluded": [{"position": "hop:6", "asn": 64505, "code": "UNCONFIRMED_HOP_AS"}]}
    ],
    "metrics": [
      {"route_id": "r1.eyJhIjoiMjAzLjAuMTEzLjEwIiwi….1042", "as_count": 3, "hop_count": null, "hop_count_reason_code": "KIND_NOT_APPLICABLE",
       "rtt_ms": {"min": null, "p50": null, "reason_code": "KIND_NOT_APPLICABLE"}, "rtt_lb_ms": 20.2},
      {"route_id": "m.msr_2J8H4WQ9XD6BNT3KZFE7C5AVRM.0", "as_count": 4, "hop_count": 15,
       "rtt_ms": {"min": 31.4, "p50": 33.0, "reason_code": null},
       "rtt_lb_ms": null, "rtt_lb_reason_code": "KIND_NOT_APPLICABLE"}
    ],
    "shared": {"as": [64496, 64499, 64511], "ixp": null, "city": null, "ixp_city_reason_code": "KIND_NOT_APPLICABLE"},
    "similarity": {"jaccard": 0.75, "lcs": 0.75},
    "alignment": {"method": "lcs", "length": 3,
                  "ops": [["gap_b", 64500], ["match", 64496], ["match", 64499], ["match", 64511]],
                  "divergence_point": null, "convergence_point": 64496},
    "observed_window": {"from": "2026-12-15T02:00:00Z", "to": "2026-12-15T09:40:00Z"},
    "warnings": []
  },
  "meta": {"dataset_version": 1042, "policy_epoch": 7}
}
```

Разница `observed_at` — 7,7 ч; для смешанной пары порог — 16 ч (раздел 11.5), поэтому предупреждения нет. `meta.dataset_version` — `release_id` выпуска данных (S5-33). Предложения routing к контракту 07: при трёх и более маршрутах `alignment` — массив попарных объектов; уровень совпадения общих элементов (раздел 11.4) — отдельным полем рядом с `shared.as`.

### 11.7. Поток сравнения

Диаграмма `diagrams/route-comparison-flow.mmd`.

```mermaid
flowchart TD
  pick["Пользователь выбирает 2–8 маршрутов:<br/>mobile до 5, по умолчанию 3, лимит по линиям"] --> callCmp{"Вызов compare"}
  callCmp -->|"GET ?ids="| byId["Декодирование route_id: r1 — spec и release_id,<br/>пересчёт; выпуск удалён — текущий выпуск<br/>и superseded_route_id; m — результат измерения"]
  callCmp -->|"POST спецификации"| bySpec["Построение маршрутов по спецификациям,<br/>как в GET /v1/routes"]
  byId --> limits{"Не больше 8 маршрутов, тело в лимите,<br/>m-id только у вошедшего?"}
  bySpec --> limits
  limits -->|"нет"| errOut["Ошибка RFC 9457:<br/>VALIDATION_ERROR или 401 AUTH_REQUIRED"]
  limits -->|"да"| tw{"Разница observed_at больше порога?<br/>один kind — 6 ч, logical и measured — 16 ч"}
  tw -->|"нет"| gran{"Общая гранулярность"}
  tw -->|"да"| warn["Предупреждение TIME_WINDOW_MISMATCH,<br/>сравнение продолжается"]
  warn --> gran
  gran -->|"есть логический путь"| asOnly["Только AS,<br/>IXP и город: null и KIND_NOT_APPLICABLE"]
  gran -->|"только measured, 1b"| asIxpCity["AS, IXP, город с city_basis:<br/>метро якоря, одноплощадочный IXP, точка B;<br/>RTT, reached_share"]
  asOnly --> proj["Построение projection:<br/>source_kind, source_id, method, lossy true"]
  asIxpCity --> proj
  proj --> normSeq["Нормализация последовательностей:<br/>без prepending, AS_SET и route server,<br/>свёртка siblings, исключение hop A–X–B"]
  normSeq --> metrics["Метрики: число AS и hop, RTT min и p50,<br/>RTT_lb для логических, Jaccard"]
  normSeq --> align["Выравнивание LCS и Myers по парам:<br/>общие участки, точки расхождения и схождения"]
  align --> shared["Общие элементы по уровням<br/>с уровнем совпадения"]
  metrics --> respCmp["Ответ: metrics, projections, shared,<br/>alignment, окно observed_at,<br/>meta.dataset_version = release_id"]
  shared --> respCmp
  respCmp --> ui["Клиент: таблица сравнения и подсветка общих<br/>участков на карте, пересчёт только для hover"]
```

## 12. Отношения AS и инференс (C-03 = B+)

| Фаза | Что есть | Источник |
|---|---|---|
| MVP | `as_adjacency` (интервалы, `n_peers`, `n_collectors`, `position_stats`); наблюдаемый stub и его upstream-кандидаты; transit degree для LOD; соседи в карточке AS. Cone и `rel_type` не показываются, `as_rel` пуста | топологический набор RIS и RouteViews |
| Phase 1.5 | Собственный инференс AS-Rank / serial-1 в **shadow**: не меняет показываемые пути и метки; QA против CAIDA в `qa_caida`. ≈ 1–1,75 ИМ, первые 1,5–2 мес. При охвате S0–S2 < 50% поднимается в 1b | свои RIB; CAIDA — только QA |
| Phase 2 | Публичные `rel_type` ∈ {`p2p`, `a_provider_of_b`, `b_provider_of_a`, `s2s`, `unknown`} с меткой «inferred» — если согласие c2p с CAIDA на общих связях ≥ ≈ 90% `[E]` (p2p меряется отдельно); customer cone; `logical_inferred` с valley-free и потолком Low | `as_rel` |

**Алгоритм `infer_relationships`** (Phase 1.5, shadow; по Luckie et al., IMC 2013).

```text
procedure infer_relationships(paths_topology, window):
    P = sanitized, без poisoning и leak; при необходимости — пути за несколько суток окна
    deg = transit_degree(P)
    clique = infer_clique(top ASes by deg, mutual adjacency)      # верхушка иерархии
    for (a, b) in triplets in order of deg (сверху вниз):         # c2p — по позициям в путях после клики
        infer c2p if b появляется после a в пути, спускающемся от клики, и обратного свидетельства нет
    rest adjacencies → p2p; siblings (одна группа opaque-id) → s2s
    write as_rel_shadow(rel_type, algorithm_version, confidence)
    QA (отдельная роль): агрегаты согласия с CAIDA serial-1 в qa_caida; наружу — только метрики
```

| Вход | Выход | Сложность | Данные | Ограничения |
|---|---|---|---|---|
| санитизированные пути топологического набора | `rel_type` в shadow с версией алгоритма | O(Σ L) + сортировка по степени; офлайн, NetworkX допустим | RIS, RouteViews; CAIDA — только QA | AS-Rank: 99,6% c2p и 98,7% p2p на валидированных 34,6% связей, данные 2013 г., выборка смещена к подтверждённым операторами `[V]`; гибридные и prefix-specific политики нарушают модель Gao-Rexford `[S]` |

**Изоляция CAIDA:** без обучающей разметки, без join с prod, только агрегированные метрики; роль БД модуля `routing` к `qa_caida` доступа не имеет. Публикация метрик согласия — с цитированием и отчётом в CAIDA. Оверлей CAIDA — только в карточке одной AS по письменному разрешению этому оператору, никогда в PMTiles и bulk; в `commercial` выключен до лицензии UC San Diego OIC.

## 13. История и изменения маршрутов (ТЗ §1 E, ТЗ §6 вопрос 10)

| Фаза | Что делается |
|---|---|
| **1a, сбор без интерфейса** | Интервалы `prefix_origin` (8 ч) и `as_adjacency` (24 ч); выпуски `data_release` и `ingest_run`; журнал агрегированных префиксов B без `user_id` (S6-40); сводки собственных измерений бессрочно, сырьё 90 дней; `calibration_pair` типа `path` — с 1b. Разрешение истории показывается в UI |
| **Phase 1.5** | Пакетные MRT updates по watchlist каждые 15–60 мин без роли `stream`. Объёмы — замер в SP-03 и SP-07 |
| **Phase 2** | Интерфейс истории и time slider; `path_epoch` по watchlist — backfill из RIB-архивов (S6-40); backfill из архивов RIS (5 мин) и RouteViews (15 мин) `[V]`; детектор изменений; RIS Live — только при алертах < 15 мин; периодические измерения для сохранённых маршрутов |

**ТЗ §1 E → чем покрывается** (Stage 6, TZ-02).

| Требование ТЗ §1 E | Чем покрывается | Фаза |
|---|---|---|
| История маршрутов | этот раздел: интервалы `prefix_origin` и `as_adjacency`, выпуски `data_release`, сводки измерений; `path_epoch` и интерфейс истории — Phase 2 | сбор с 1a; интерфейс — Phase 2 |
| Изменения анонсов | интервалы `prefix_origin` (1a); детектор `detect_changes` (ORIGIN_CHANGE, MOAS, SUBPREFIX) — Phase 2 | 1a / Phase 2 |
| Появление новых AS | `autonomous_system.first_seen` ([06-database-design.md](06-database-design.md)) и первый интервал `prefix_origin` с этим origin; интерфейс — Phase 2 (интерфейс истории) | сбор с 1a; интерфейс — Phase 2 |
| Изменения связей | интервалы `as_adjacency`; интерфейс — Phase 2 | сбор с 1a; интерфейс — Phase 2 |
| История доступности узлов | видимость префикса и AS (`VISIBILITY_DROP`, Phase 2) и `reached` / `dst_loss_pct` повторных измерений сохранённых маршрутов (Phase 2, S6-18). Источника для доступности отдельных роутеров в плане нет — **отклонение от ТЗ §1 E («по возможности»), на подтверждение заказчика** | Phase 2 |
| Сравнение за разные периоды | запрос «на момент T1 и T2» по интервалам и выпускам `data_release` (S5-33); интерфейс — Phase 2. История слоёв карты не хранится: старые версии манифеста живут ≥ 7 суток — **отклонение, на подтверждение заказчика** | Phase 2 |

**Особое мнение routing по C-09** (minor, зафиксировано в протоколе): updates по watchlist стоит делать с MVP, иначе смены короче 8 ч не видны. Не принято: потеря восстановима из архивов, объём MVP на пределе. Здесь не пересматривается; смягчение — Phase 1.5 первым пунктом, замеры в Phase 0.

**Алгоритм `detect_changes`** (Phase 2; на updates Phase 1.5 и RIS Live).

```text
on update(peer, prefix, as_path) where prefix ∈ watchlist:
    prev = state[(peer, prefix)]; state[(peer, prefix)] = as_path
    if prev and dedup(prev) != dedup(as_path):   emit PATH_CHANGE(diff = myers_diff(prev, as_path))
    if origin(as_path) ∉ known_origins(prefix):   emit ORIGIN_CHANGE / MOAS
    if new more-specific of prefix with другим origin: emit SUBPREFIX
    if rov(prefix, origin) == INVALID:            emit RPKI_INVALID          # ROV — informational, ARIN RPA
    if has_valley(as_path, as_rel) or aspa_invalid(as_path): emit LEAK_SUSPECT  # нужны rel_type (Phase 2)
on withdraw / падение видимости > X% за Δt:       emit VISIBILITY_DROP
шумоподавление: min_peers (по образцу RIPEstat routing-history — 10 [V]); дебаунс 2–5 мин [E];
                изменения только в communities игнорируются
```

| Вход | Выход | Сложность | Данные | Ограничения |
|---|---|---|---|---|
| поток updates по watchlist | события изменений | O(L) на update | RIS, RouteViews; RPKI VRP; `as_rel` | ASPA — Internet-Draft (rev. -33 на 2026-12-14, IESG Evaluation) `[V]`: статус сверить перед реализацией. Смены data plane видны только по повторным измерениям (Phase 2) |

Изменения data plane (Phase 2): повторное измерение сохранённого маршрута и сравнение с прошлым по `align_pair`; порог изменения `[E]` — LCS-сходство AS < 1 или сходство по городам < 0,8.

## 14. Альтернативные пути (ТЗ §6 вопрос 12)

1. **Наблюдаемые альтернативы (с 1a):** разные AS-пути к pfx(B) у разных peer'ов набора путей; набор путей всех U в S2; разные суффиксы S1; в 1b — пути из 3 probes одного уровня. Данные для сценария «мой префикс глазами мира» есть с 1a (D-26); объём интерфейса — [12-mvp-roadmap.md](12-mvp-roadmap.md).
2. **Инферированные альтернативы (Phase 2):** `logical_inferred` top-k по valley-free на собственных отношениях, потолок Low, подпись «политически допустимые пути, не выбранные BGP».

```text
function k_valley_free(src, dst, k):               # Phase 2
    # состояния (AS, phase), phase ∈ {UP, PEAK, DOWN}
    # переходы: UP -c2p-> UP; UP -p2p-> PEAK; UP|PEAK -p2c-> DOWN; DOWN -p2c-> DOWN
    G' = expand(as_rel)
    cost(edge) = 1 + λ · pref_penalty(edge)        # предпочтение customer < peer < provider
    return Yen(G', (src, UP), {(dst, *)}, k)       # O(k · V · (E + V log V))
```

Визуализация: логическая семья с модификатором `inferred` (бейдж «?»), каждая альтернатива — отдельный `PathObservation` в `RouteSet`; лимиты линий — 8 на desktop и 5 на mobile. Точность: реальный путь попадает в набор кандидатов в 16–82% случаев (RouteScope, данные 2003–2004) `[V]`.

## 15. Наблюдаемая зависимость и концентрация путей (Phase 3; ТЗ §6 вопрос 11)

Формулировка «единственная точка отказа» не используется. Результат «альтернатив нет» означает «альтернатив не видно»: невидимые peer-связи увеличивают реальную устойчивость, поэтому анализ — пессимистичная оценка с меткой «нижняя граница связности».

```text
function path_concentration(T, v):                 # T — префикс(ы) или AS назначения
    Paths = наблюдаемые пути всех peer'ов набора путей к T (по необходимости — история updates)
    for X in transit ASes: share(X) = |{p : X ∈ transit(dedup(p))}| / |Paths|
    hegemony(X) = trimmed mean share по peer'ам (отбрасывая крайние peer'ы) [S, IHR]
function what_if(T, X):
    remaining = {p ∈ Paths : X ∉ p}
    return peers без оставшегося наблюдаемого пути → «наблюдаемой альтернативы не видно»
```

| Вход | Выход | Сложность | Данные | Ограничения |
|---|---|---|---|---|
| цель, элемент X | доля путей через X, список peer'ов без наблюдаемой альтернативы | O(N_paths · L) | RIB-вид, история; позже `as_rel` | Неполнота AS-графа (раздел 2); лицензия данных IHR `[U]` — считаем сами по своим путям. Кабельный what-if — только при лицензированном слое и с потолком confidence (IR-19) |

k-связность на valley-free графе состояний и betweenness — исследовательские задачи Phase 3 с той же оговоркой.

## 16. Анализ сети (ТЗ §1 D)

| Функция ТЗ | MVP | Позже | Раздел |
|---|---|---|---|
| AS Relationship Analysis | смежность, `position_stats`, stub и upstream-кандидаты | shadow-инференс (Phase 1.5); публичные `rel_type`, cone (Phase 2) | 12 |
| BGP Path Analysis | наблюдаемые пути у peer'ов, S0–S4, prepending, AS_SET, видимость префикса, MOAS, ROV informational | детектор hijack и leak, `originated_at` в API (Phase 2) | 5, 7, 13 |
| Network Dependency Analysis | — | наблюдаемая зависимость и концентрация путей (Phase 3) | 15 |
| Network Connectivity Analysis | соседи и transit degree в карточке AS | топология (`/v1/network/topology`, Phase 2) | 5.6, 12 |
| Route Change History | сбор без интерфейса; покрытие по пунктам ТЗ §1 E — таблица «ТЗ §1 E → чем покрывается» в разделе 13 | updates (Phase 1.5); интерфейс, `path_epoch` и детектор (Phase 2) | 13 |
| Latency Analysis | RTT_min и p50 по hop'ам, RTT_lb для логических (1b) | latency-сравнение и периодические измерения (Phase 2) | 11.2 |
| Network Failure Impact Analysis | — | what-if по наблюдаемым путям (Phase 3) | 15 |
| Infrastructure Dependency Graph | — | Phase 3, с гипотезами IXP и facility ≤ Low | 15 |

## 17. Ответы на вопросы ТЗ §6

| # | Вопрос | Ответ | Фаза | Раздел |
|---|---|---|---|---|
| 1 | Как получить маршрут между двумя IP? | Произвольный путь A→B из открытых данных не получить. Логический путь — из своего RIB-вида к pfx(B) с подстановкой S0–S4. Измеренный — MTR через Globalping из probe рядом с A (L1–L5, по умолчанию до L3); без подходящего probe измеренного пути нет. Обратный путь — отдельное измерение | 1a / 1b | 7, 8 |
| 2 | Как получить AS Path? | Прямое наблюдение у peer'а (S0), суффикс из чужого пути (S1), путь upstream-кандидата (S2) — по нашему RIB-виду из RIS и RouteViews; AS-проекция traceroute по правилу IP→AS. Инференс — Phase 2, потолок Low | 1a / 1b / Phase 2 | 5, 7, 8.5 |
| 3 | Как визуализировать BGP-маршрут? | Панель AS-цепочки + схематичная дуга «схема, не география»; S2 — сегмент-присоединение; S3/S4 — узел vantage с пунктиром и баннер «Путь из <vantage>, не из A». Без географических якорей | 1a | 7.4 |
| 4 | Как определить физическое прохождение трафика? | Только реконструкция по измерению: в 1b — диски `rtt_bound` от probe-якоря и подписи IXP; калиброванная геопроекция — Phase 1.5; кабельные кандидаты — Phase 1.5 после G1.5-geo и при лицензии, потолок Low | 1b / Phase 1.5 | 9 |
| 5 | Можно ли связать BGP path с физической инфраструктурой? | Только гипотетически: точки стыка AS-пар через общие IXP и facility — после grant PeeringDB, Phase 1.5, ≤ Low; агрегаты — `link_geo_hint`. Атрибутом логического пути физика не становится никогда | Phase 1.5 / 2 | 2.1, 7.4, 9.5 |
| 6 | Как определить примерную географию сетевых узлов? | Hop: профиль MVP (RTT-граница от якоря, IXP-подпись, PTR, страна текстом); калиброванный каскад — Phase 1.5. Конечная точка: DB-IP Lite (город). AS — не точка, а множество присутствий; на карте не позиционируется | 1b / Phase 1.5 | 9 |
| 7 | Как сравнивать несколько маршрутов? | `compare` на backend: `projection` на общей гранулярности, нормализация, метрики, Jaccard и LCS/Myers, окно времени | 1a / 1b | 11 |
| 8 | Как рассчитывать задержку? | RTT_min и p50 по MTR (`stats.min`, `timings[]`); RTT_lb = 2 · d / 200 км/мс для логических; one-way не измеряется; per-hop RTT не аддитивны | 1b | 11.2 |
| 9 | Как определить общие узлы двух маршрутов? | Равенство элементов на общей гранулярности после нормализации (AS со свёрткой siblings; IXP по IX-F; город — по правилу 11.1 с тремя основаниями), уровень совпадения = минимальный уровень участников (Phase 2 — min(c_e)); IP — только измеренный ↔ измеренный после повторов | 1a / 1b | 11.3–11.4 |
| 10 | Как обнаружить изменения маршрута? | Дифф снимков с MVP (интервалы `prefix_origin` 8 ч и `as_adjacency` 24 ч); updates по watchlist — Phase 1.5; `path_epoch`, детектор PATH_CHANGE, ORIGIN_CHANGE, SUBPREFIX, RPKI_INVALID, LEAK_SUSPECT и RIS Live — Phase 2 | 1a / 1.5 / 2 | 13 |
| 11 | Как определить потенциальные точки отказа? | «Наблюдаемая зависимость и концентрация путей»: доля наблюдаемых путей через X, what-if по наблюдаемым путям, метка «нижняя граница связности» | Phase 3 | 15 |
| 12 | Как визуализировать альтернативные пути? | Наблюдаемые альтернативы — с 1a; `logical_inferred` top-k valley-free с модификатором `inferred` и потолком Low — Phase 2 | 1a / Phase 2 | 14 |

## 18. Позиция routing по C-07′ и цена (open item R2-5)

**Позиция роли routing (`netscope-routing-engineer`, 2026-12-15): согласие с C-07′. Особого мнения нет.**

**Почему согласие.**
1. AUP PeeringDB вне одобренных целей запрещает воспроизведение, хранение в retrieval system и передачу без разрешения `[V]`. Дисциплина источников коммерческая с первого дня и распространяется на производные значения (C-02, FR-1). Техническая польза `netixlan` (согласованность IP PeeringDB с BGP — 93,4% `[S]`) это ограничение не снимает. Моя позиция по C-07 в Stage 3 уже допускала публичную разметку IXP-hop'ов через IX-F до ответа PeeringDB.
2. **1a не затронута:** логический путь не использует IP→AS hop'ов, слой IXP строится из IX-F с пометкой «неполно» (G0-9).
3. **Геопроекция MVP не теряет ничего:** после R3 hop LAN IXP не позиционируется вовсе, даже у локальных участников, поэтому отсутствие `ixp_lan_pdb` в MVP цены не имеет.
4. **Реальная цена — в 1b** и ограничена: для IXP вне allowlist (≈ 65% IXP и больше `[E]`, R2-5) нет метки IXP и коррекции IP→AS. Главный вред — ASN IXP как ложный транзит в AS-проекции. Его ловит правило `UNCONFIRMED_HOP_AS` по шаблону A–X–B на публичных данных, тест невмешательства не нарушается. Если LAN IXP не анонсирован, hop получает unknown — это разрыв, а не ложная AS.

**На чём держится согласие** (это уже часть решений, а не новые условия): письмо PeeringDB в первый день Phase 0 с явным перечнем routing-сценариев — метка IXP на hop'е, позиция по `ixpfx`/`ixfac`, коррекция IP→AS по `netixlan`, ASN route server'ов (ADF §6.3); отчёт о цене в SP-05.

**Метрики цены для SP-05** (уточнение Stage 5 — точные определения):

| Метрика | Определение | Где и кем считается | Публичность |
|---|---|---|---|
| **M1. Доля IXP-hop'ов вне allowlist** (11.2 №24) | \|H_pdb \ H_ixf\| / \|H_pdb ∪ H_ixf\|, где H_pdb — ответившие hop'ы SP-05 с адресом в LAN-префиксе PeeringDB `ixpfx`, H_ixf — в LAN-префиксе IX-F allowlist. Дополнительно — доля трасс SP-05 с хотя бы одним таким hop'ом | Только в `qa_pdb`, отдельной QA-ролью на копии адресов hop'ов SP-05; только при положительном заключении юриста или после письма PeeringDB (R2-3). Иначе не считается | Внутренний агрегат, не публикуется, в том числе на странице «Как мы измеряем» |
| **M2. Доля `UNCONFIRMED_HOP_AS`** | \|hop'ы с флагом\| / \|ответившие hop'ы с известной AS, кроме AS probe и origin AS цели\|; раздельно M2a — шаблон A–X–B (исключены из выравнивания) и M2b — остальные (только пониженный M) | В SP-05 на публичных данных | Публичная оценка |
| **M3. Влияние на сравнение** (вспомогательная) | Доля измеренных путей SP-05, у которых AS-проекция изменилась из-за M2a | SP-05 | Публичная |
| **M4. Точность эвристики** (вспомогательная) | Доля hop'ов M2a, чей адрес лежит в PeeringDB `ixpfx` | Только в `qa_pdb`, при тех же условиях, что M1 | Внутренний агрегат |

Объём — целевые измерения SP-05 ≈ 2–5 тыс. тестов; до G0-2 — только как внутренние R&D (вопрос (ж) письма Globalping). **Правило эскалации (ревизия 4, S5-13 — утверждено):** порог M3 > 10% `[E]` — вход продуктового решения G0-9, а не условие прохождения gate. M3 считается на публичных данных. При превышении на контрольной точке №1 архитектор и product поднимают приоритет grant PeeringDB: эскалация письма, юрист. G0-9 из-за этого не проваливается. Условие пересмотра №9 дополнено этим правилом ([14-architecture-decisions.md](14-architecture-decisions.md), [15-risks-and-limitations.md](15-risks-and-limitations.md)).

## 19. Работы routing в Phase 0 и первой половине 1a

Последовательность — по ADF §7.1, ч. 2 (S6-37, S6-34): в Phase 0 — SP-03 (walking skeleton вместе с SP-04), SP-07, SP-08; SP-02 и SP-05 — первая половина 1a; G0-3 и G0-5 — контрольная точка «середина 1a»; код SP-05 — основа 1b.

| Spike | Когда и статус кода | Что делает routing | Выход |
|---|---|---|---|
| SP-03 | Phase 0; walking skeleton вместе с SP-04 (основа 1a) | ingest набора путей, RIB-вид, S0–S4, `GET /v1/routes`; с недели 3 — контракт маршрута ревизии 4 без временного варианта: обратимый `route_id`, `data_release`, `pos` концов, коды `ENDPOINT_NOT_POSITIONED` и `NO_VANTAGE_FOR_SUBSTITUTION` (S6-10); замер объёма, `COPY`, p95; число уникальных путей на сессию (раздел 20, п. 8); топологический набор (CPU, время, трафик); метрика охвата S0–S2; отбор сессий; выбор графа по RSS (rustworkx или CSR); объёмы MRT и updates для Phase 1.5; проверка FR-8 вместе с backend | G0-10, условие №11, параметры D-12 и D-26 |
| SP-07 | Phase 0; исследовательский код | объёмы диффов и эпох watchlist (эпохи `path_epoch` — для backfill Phase 2, S6-40); updates для Phase 1.5 | параметры истории |
| SP-08 | Phase 0; исследовательский код | семантика сравнения: гранулярность, правила выравнивания, калибровка порогов `TIME_WINDOW_MISMATCH` (6 ч и 16 ч, S5-12) | контракт `compare` |
| SP-02 | первая половина 1a (S6-37); исследовательский код | MTR: таймаут при 30 hop'ах, стабильность hop'ов, `flow_stable`; пиковый час; число тестов на сценарий; модель очереди и сглаживающий лимитер (S6-27) | G0-3 (середина 1a), пресет |
| SP-05 | первая половина 1a (S6-37); код — основа 1b; исполнитель — routing, ревью — архитектор (роль geospatial, S5-71); до G0-2 — внутренние R&D | нормализация IP→AS с `UNCONFIRMED_HOP_AS`; правило якоря: таблица «регион → метро» и список AS провайдеров составляются и сверяются вместе (с `prefix_origin`) и указываются в отчёте; диски, подписи IXP, список с `reason_code`; контрактный тест профиля с золотым набором (S6-31); отчёт о покрытии с K5; метрики цены M1–M4; ≈ 2–5 тыс. тестов | G0-5 (середина 1a, порог K5), вход Phase 1.5, R2-5 |

Деление работ SP-03 между routing и backend/data, сметы и назначение исполнителей задаёт таблица работ [12-mvp-roadmap.md](12-mvp-roadmap.md) §6–§7 (S6-34); этот документ его не решает.

## 20. Замечания к утверждённым решениям

Ни одно замечание не меняет решений. Где нужна детализация, она сделана как «уточнение Stage 5» и отмечена в тексте; остальное — на решение архитектора.

**Stage 6 (2026-12-15).** Все пункты закрыты ревизией 4 ADF (реестр 10.15; в [15-risks-and-limitations.md](15-risks-and-limitations.md) §7 они числятся под номерами S5-01…S5-13, ранее ошибочно D-01…D-13). Тексты пунктов сохранены; итог записан в конце каждого. Решения S5-02, S5-03 и S5-07 относятся к числовому индексу, который по S6-41 включается только в Phase 2.

1. **Нет стартового фактора B для S3 и S4** (ADF §5.4, «—»). Без него не посчитать строку «Достоверность наблюдения». Принято: B = 0,90 — путь peer'а X наблюдался у X; итог ограничивает потолок Low или Speculative. Предложение — записать значение в D-21. **Итог.** Решено в ревизии 4: S5-02 (частично) — стартовый B: S3 = 0,90 (путь peer'а X наблюдался у X), S4 = 0,85 (общий хвост — наблюдаемый суффикс, как S1); итог по-прежнему ограничивают потолки Low и Speculative. Предложение 08 (0,90 для обоих) уточнено для S4. По S6-41 B — вход числового индекса Phase 2; в MVP база S3 — Low, S4 — Speculative. Исправлено в документе: разделы 7.1 и 10.4.
2. **Немонотонность фактора G** (D-21, §5.7). Верная грубая позиция понижает c_e hop'а: без позиции — 0,914, с диском r = 220 км — 0,720 (раздел 10.4). Маршрут с дисками выглядит менее достоверным, чем тот же маршрут без них. До решения документ реализует букву ADF и показывает вклад G отдельно в `basis[]`. Предложение: G — только в `confidence` узла `geo_projection` (ADF §5.1 уже даёт узлу свой `confidence`), а в элемент hop'а для score маршрута не входит. **Итог.** Решено в ревизии 4: S5-03 — G входит только в confidence узла `geo_projection`; в c_e элемента маршрута не входит; веса элемента маршрута — w_B 0,41, w_F 0,18, w_A 0,23, w_M 0,18 `[E]`. Пример пересчитан: hop без позиции и тот же hop с диском дают одинаковый c_e 0,916, score маршрута с дисками и без них одинаков (0,903); `basis[]` показывает G только у узла. В MVP числа нет вовсе (S6-41). Исправлено в документе: разделы 3.5, 10.1, 10.4.
3. **«Сравнение по городу» для измеренных путей в 1b** (ADF §5.8, §7.3) после R3 не имеет данных: в профиле MVP у hop'ов нет города, DB-IP даёт только страну текстом. Есть риск, что реализация возьмёт город hop'а из DB-IP и нарушит контрактный тест профиля. Принято уточнение 11.1: город — только метро якоря, города одноплощадочных IXP по подписи IX-F и город точки B. [07-api-design.md](07-api-design.md), [09-frontend-map-architecture.md](09-frontend-map-architecture.md) и [12-mvp-roadmap.md](12-mvp-roadmap.md) должны следовать тому же. **Итог.** Решено в ревизии 4: S5-01 (ADF 10.15) — уточнение Stage 5 утверждено ровно с тремя источниками города: метро probe-якоря; город одноплощадочного IXP из IX-F с подписью «город IXP, не позиция роутера» (у многоплощадочного IXP — только сам IXP); город точки B по geo-IP с подписью «по geo-IP». Город hop'а по DB-IP, rDNS или заявленной позиции probe запрещён и проверяется контрактным тестом; город логического пути в MVP не сравнивается. Исправлено в документе: разделы 3.5 (`city_basis`), 9.2, 11.1, 11.3.
4. **Условие кабельных кандидатов отстало от R3** (ADF §5.6, последний абзац; §5.2; условие №7; выжимка §1): «SP-05 на собственном ground truth показывает top-1 ≥ 60–70%». После R3 SP-05 эталона не строит. Кроме того, скорингу нужны позиции обоих концов морского сегмента, а в профиле MVP hop'ы позиционируются только в ≈ 1–2 мс от якоря. Предложение: проверка top-1 — работа Phase 1.5 после G1.5-geo; кабельные кандидаты — не раньше включения калиброванного профиля. **Итог.** Решено в ревизии 4: S5-04 (уточнение) — кабельные кандидаты не раньше включения калиброванного профиля: C-04 = лицензия, пройден G1.5-geo, top-1 ≥ 60–70% `[E]` на эталоне Phase 1.5 (`geo_reference`, hold-out) с латентной проверкой, пройдена UX-проверка; SP-05 эталона не строит (условие №7). Исправлено в документе: разделы 2, 9.5, 17.
5. **Граничные случаи `UNCONFIRMED_HOP_AS`** (R3-6) не определены: hop без известной AS с одной стороны; непрерывность отрезка через `*`. Принято консервативно: без соседа с одной стороны правило не применяется; непрерывность считается по ответившим hop'ам с известной AS. Нужна фиксация в [07-api-design.md](07-api-design.md) (`basis[]`, раздел 3.5). **Итог.** Решено в ревизии 4: S5-05 — оба граничных случая утверждены: если хотя бы с одной стороны нет hop'а с известной AS (начало или конец трассы), правило к hop'у не применяется; соседство и непрерывность отрезка считаются по ответившим hop'ам с известной AS, `*` и hop'ы без AS пропускаются и отрезок не разрывают. Исправлено в документе: раздел 8.5 (владелец правила); формулировку в `basis[]` повторяет 07 §9.4 и §9.6.
6. **Каталог `reason_code` не покрывает два случая:** RTT_lb при конечной точке без позиции (ASN, FR-6) и логический путь, когда ни один уровень S0–S4 не дал результата. `KIND_NOT_APPLICABLE` семантически не подходит. Новые коды согласуются с архитектором (ADF §4.4); кандидаты — `ENDPOINT_NOT_POSITIONED` и `NO_VANTAGE_FOR_SUBSTITUTION`. **Итог.** Решено в ревизии 4: S5-06 — в каталог ADF §4.4 добавлены `ENDPOINT_NOT_POSITIONED` (метрика или геометрия требует позиции конечной точки, а её нет: ASN, prefix без единого города, geo-IP только до страны — RTT_lb, логическая дуга) и `NO_VANTAGE_FOR_SUBSTITUTION` (pfx(B) есть в RIB, но ни один уровень S0–S4 не дал пути). Вместе с S5-48 и S5-53 каталог — 22 кода (17 + 5). Исправлено в документе: разделы 6.4, 7.2, 11.2.
7. **T½ свежести для RIB-вида.** В `research/stage2/routing.md` §C — 6 ч. При цикле 8 ч и staleness до 10 ч фактор F падает до ≈ 0,31, почти до пола 0,3, и уровень маршрута «пилит» внутри каждого цикла ingest без изменения данных. Принято T½ = 24 ч `[E]`: F(10 ч) = 2^(−10/24) ≈ 0,75. Это параметр Stage 2, а не ADF; отмечено для согласованности с [16-performance-and-capacity.md](16-performance-and-capacity.md) и калибровкой Phase 2. **Итог.** Решено в ревизии 4: S5-07 — T½ для RIB-вида и `as_adjacency` — 24 ч `[E]` (F(10 ч) ≈ 0,75); для `measured` — по routing §C; калибровка T½ — Phase 2 вместе со score. По S6-41 F — фактор числового индекса Phase 2; в MVP устаревание RIB-вида > 10 ч даёт ступень вниз по таблице правил. Исправлено в документе: разделы 10.1 и 10.4.
8. **Тип `asns int[]` в D-26** расходится с `asn bigint` в ADF §3.1 и ER-эскизе. Signed int не вмещает ASN ≥ 2³¹. Сейчас такие ASN либо специальные (их удаляет санитизация), либо ещё не распределены `[U]`, но гарантии на будущее нет. Предложение для [06-database-design.md](06-database-design.md): `bigint[]` (+ ≈ 0,3–0,4 ГБ на версию; число уникальных путей — в итоге пункта; в бюджете G0-10 ≤ 10 ГБ) или `int[]` с CHECK после санитизации. **Итог.** Решено в ревизии 4: S5-08 — `as_path_v{N}.asns` остаётся `int[]` (память data-VM, S5-68); санитизация D-12 дополнена фильтром нераспределённых ASN по реестру IANA AS Numbers (на 2026-12-15 старший распределённый RIR-диапазон — 403357–404380, все ASN ≥ 2³¹ нераспределены или private `[V]`); валидация публикации требует 0 ASN ≥ 2³¹, иначе версия отклоняется; переход на `bigint[]` (≈ +0,3–0,4 ГБ на версию) — условие пересмотра №39. Оценка числа путей вместо прежних «17–20 млн»: уникальных путей на версию ≈ 6–24 млн `[E]`. Нижняя граница — один путь на origin AS на сессию: 60 × ≈ 75–80 тыс. + 40 × ≈ 38 тыс. Верхняя — 60 × ≈ 0,30 млн + 40 × ≈ 0,16 млн, по числу уникальных путей с prepending в сводном виде potaroo на 2026-12-14 (IPv4 — 298 100, IPv6 — 159 686 `[V]`). Число на одну сессию `[U]` — замер SP-03 (G0-10). В [16-performance-and-capacity.md](16-performance-and-capacity.md) §4.2 стоит нижняя граница (≈ 6 млн); согласует группа 16. Исправлено в документе: разделы 5.3 и 5.4.
9. **Известные отставшие места ADF** (выжимка §0): §2.4 п. 3.3 говорит о «радиусе допущенной пары» и шаге IXP LAN для `local` в нормализации 1b. Документ следует R3: в 1b — только `rtt_bound` от якоря, IXP — только подпись. **Итог.** Решено в ревизии 4: S5-40 — тело ADF синхронизировано с ревизией 3 (§2.2 BC5, §2.4 п. 3.3, 10.2 ROUTING-10, «Ревизия 1» FR-2, §11.3 риск 8). Сверено: в документе нет старого текста — калибровки BC5 в Phase 0, шага IXP LAN в MVP, критерия SP-05 по 200 км, `calibration_pair` типа `geo` с 1b, порогов калиброванного профиля по первым 30 дням 1b. Исправлено в документе: IXP-hop в MVP получает диск `rtt_bound` на общих основаниях (S6-29), раздел 9.
10. **Между документами: [07-api-design.md](07-api-design.md) §9.4 и §9.6 сужают `UNCONFIRMED_HOP_AS`.** Там флаг описан только для hop'ов шаблона A–X–B, и «такой hop исключается из выравнивания». По R3-6 флаг и пониженный M получают все неподтверждённые hop'ы, а из выравнивания исключаются только hop'ы шаблона A–X–B. Предложение для 07: формулировка раздела 8.5 и `effect` из раздела 3.5. **Итог.** Решено в ревизии 4: S5-09 (документация) — действуют ADF §5.5 (R3-6) и раздел 8.5 этого документа; правку вносит владелец 07 §9.4, §9.6. В MVP флаг даёт `element_low` вместо пониженного M (S6-41, раздел 3.5).
11. **Между документами: `hop_class = dc_cloud` в примере MVP** ([07-api-design.md](07-api-design.md) §9.4). По ADF §5.6 класс `dc_cloud` — адрес из диапазонов E3, условия которых проверяет SP-01 `[U]`; в 1b он не присваивается (раздел 8.5). Hop в AS облачного probe с RTT_min ≤ 5 мс по правилу — `access`. Предложение: исправить пример 07 или отдельно утвердить правило «`dc_cloud` по списку AS облачного провайдера». **Итог.** Решено в ревизии 4: S5-10 (документация) — в MVP `hop_class` ∈ {`ixp_lan`, `access`, `backbone`} и на диски не влияет; `dc_cloud` — Phase 1.5 (E3). Правку примера вносит владелец 07 §9.4.
12. **Между документами: `vantage_point.method = "mtr"`** в примере [07-api-design.md](07-api-design.md) §9.4. По ADF §5.1 `method` в `vantage_point` — метод подстановки или подбора; тип измерения в нём не хранится. Перечень — раздел 3.5. **Итог.** Решено в ревизии 4: S5-11 (документация) — `method` — селектор подбора из раздела 3.5 или S-метод; тип измерения — отдельное поле. Правку вносит владелец 07 §9.4.

## 21. Открытые вопросы

| # | Вопрос | Где закрывается |
|---|---|---|
| 1 | Paris или стабильный flow-id у Globalping; методика `flow_stable` (11.2 №1) `[U]` | письмо Globalping, SP-02; [15-risks-and-limitations.md](15-risks-and-limitations.md) |
| 2 | Укладывается ли MTR в ≤ 30 с при 30 hop'ах (11.2 №2) `[U]` | SP-02 |
| 3 | Доля пар, закрываемых S0–S2 (11.2 №17) `[E]` → условие №11 | SP-03; [14-architecture-decisions.md](14-architecture-decisions.md) |
| 4 | U_anchor для GCP, Azure, OCI (`[E]`) и расстояние от метро-точки таблицы до AZ у AWS; тег облачного региона у Local Zones и Wavelength и право владельца менять системные теги (11.2 №22, №31) `[U]` | SP-05 (первая половина 1a), письмо Globalping (в) |
| 5 | Покрытие профиля MVP (11.2 №32), K5 и K2/K4 на выборке K5; K5 по prod-запросам — триггер №29 | SP-05, G0-5 (середина 1a), первые 30 дней публичного `measured`; [15-risks-and-limitations.md](15-risks-and-limitations.md) |
| 6 | Покрытие IX-F allowlist (≤ 35% IXP `[E]`, 11.2 №16) и доля IXP-hop'ов вне него (11.2 №24) | SP-01, SP-05 (M1–M4) |
| 7 | Параметры SP-03 и SP-07: N суток видимости ребра, пороги валидации версии RIB-вида, N и K watchlist | SP-03, SP-07 |
| 8 | ~~Семантика `TIME_WINDOW_MISMATCH` для пары «логический ↔ свежее измерение»~~ — решено (S5-12): 6 ч для одного `kind`, 16 ч для смешанной пары `[E]`; остаётся калибровка порогов | SP-08 |
| 9 | ~~Замечания 20.2, 20.4, 20.6 — на решение архитектора~~ — закрыты ревизией 4 (S5-03, S5-04, S5-06) | — |
| 10 | ~~Подтверждение перечней раздела 3.5~~ — решено (S5-58): перечни нормативны, задаёт 08; 07 ссылается и отражает их в OpenAPI, включая добавленные в Stage 6 `position_basis`, `anchor_kind`, `city_basis`, `effect` MVP, `DST_PREFIX_MOAS`, `AS_SET_PRESENT` | [07-api-design.md](07-api-design.md) |
| 11 | Числовой индекс confidence: веса, T½, значения B и M — калибровка (ECE < 0,05); в MVP — таблица правил (S6-41) | Phase 2, условие №41 |
| 12 | Статус ASPA перед реализацией LEAK_SUSPECT; лицензия данных IHR `[U]` | Phase 2 / Phase 3 |
| 13 | Условия RIR для opaque-id и RDAP (FR-14): без них L3 (подстановка) = только единственный upstream-кандидат, свёртки siblings нет | SP-01 |
| 14 | Число уникальных путей на сессию набора путей (оценка на версию ≈ 6–24 млн `[E]`, раздел 20, п. 8) `[U]` | SP-03 (G0-10) |
| 15 | Допустимая доля расхождений при сверке правильности ядра (раздел 5.7) | product и routing, контрольная точка «середина 1a» |

## 22. Источники

**Файлы исследования:**
- [research/stage4/architecture-decisions-final.md](research/stage4/architecture-decisions-final.md) — §2.6, §3.4, §4.4, §5, §7.1, D-07, D-10…D-12, D-21, D-22, D-26, D-27, D-30, 10.2, 10.12–10.16, «Ревизия 1–4»;
- [research/stage4/handoff-digest.md](research/stage4/handoff-digest.md) — глоссарий, ключевые числа, «Изменения ревизии 4»;
- [research/stage6/triage-routing-sources.md](research/stage6/triage-routing-sources.md) — замечания аудита Stage 6 к этому документу (RS-08-01…RS-08-10);
- [research/stage2/routing.md](research/stage2/routing.md) — §A (источники), §B (алгоритмы), §C (confidence), §D (стоимость), исправления по проверке фактов;
- [research/verification/routing.md](research/verification/routing.md); [research/stage3/review-routing.md](research/stage3/review-routing.md); [research/stage3/discussion-log.md](research/stage3/discussion-log.md) §4, §6, §8, §10, §11;
- [research/stage2/geospatial.md](research/stage2/geospatial.md) §3.4; [research/stage4/independent-review-final.md](research/stage4/independent-review-final.md), [-r2](research/stage4/independent-review-final-r2.md), [-r3](research/stage4/independent-review-final-r3.md).

**Официальные источники:**
- RIS MRT: https://ris.ripe.net/docs/mrt/ ; RIS commercial use: https://www.ripe.net/analyse/internet-measurements/routing-information-service-ris/commercial-use ; RIS Live: https://ris-live.ripe.net/manual/
- RouteViews: https://www.routeviews.org/routeviews/index.php/licenses/ («Commercial Terms of Use for RouteViews BGP Data Services», CC BY 4.0, проверено WebFetch 2026-12-15) ; https://www.routeviews.org/routeviews/index.php/archive/
- BGPKIT: https://github.com/bgpkit/bgpkit-broker ; https://bgpkit.com/
- Globalping API (OpenAPI, проверено через Context7 2026-12-15): https://api.globalping.io/v1/spec.yaml ; ToS: https://github.com/jsdelivr/globalping/blob/master/docs/terms/Terms%20of%20Use.md ; кредиты: https://globalping.io/credits ; блог о правке города probe: https://blog.globalping.io/globalping-dashboard-adopt-probes-earn-credits/
- IX-F Member Export schema: https://github.com/euro-ix/json-schemas
- PeeringDB AUP: https://www.peeringdb.com/aup
- IANA Special-Purpose AS Numbers: https://www.iana.org/assignments/iana-as-numbers-special-registry/iana-as-numbers-special-registry.xhtml ; IANA AS Numbers: https://www.iana.org/assignments/as-numbers/as-numbers.xhtml
- AWS Regions and AZ: https://aws.amazon.com/about-aws/global-infrastructure/regions_az/
- PostgreSQL 18 (UNLOGGED): https://www.postgresql.org/docs/18/sql-createtable.html
- CAIDA Public AUA: https://caida.org/about/legal/aua/public_aua
- ASPA draft: https://datatracker.ietf.org/doc/draft-ietf-sidrops-aspa-verification/
- potaroo BGP: https://bgp.potaroo.net/ ; отчёты AS 2.0 (проверено WebFetch 2026-12-15, данные на 2026-12-14): https://bgp.potaroo.net/as2.0/ , https://bgp.potaroo.net/v6/as2.0/

**Научные работы:**
- Mao et al., RouteScope, SIGMETRICS 2005: https://web.eecs.umich.edu/~zmao/Papers/routescope.pdf
- Oliveira et al., ToN 2010: https://web.cs.ucla.edu/~lixia/papers/10TonTopology.pdf
- Luckie et al., AS Relationships (AS-Rank), IMC 2013: https://www-old.caida.org/publications/papers/2013/asrank/
- Nomikos et al., remote peering, IMC 2018: https://arxiv.org/abs/1911.04924 ; RIPE Labs: https://labs.ripe.net/author/vgiotsas/uncovering-remote-peering-at-ixps/
- Ager et al., SIGCOMM 2012: https://people.cs.umass.edu/~phillipa/CSE390/p163.pdf
- Augustin et al., Paris traceroute, IMC 2006: https://hal.archives-ouvertes.fr/hal-01097553
- Ramanathan, Abdu Jyothi, Nautilus, SIGMETRICS 2024: https://arxiv.org/abs/2302.14201
- Luckie et al., Hoiho, CoNEXT 2021 (слайды): https://users.caida.org/~mjl/conext-geo.pdf
- Bozkurt et al., PAM 2017: https://link.springer.com/doi/10.1007/978-3-319-54328-4_13
- revtr 2.0 (обзор ISOC): https://pulse.internetsociety.org/blog/reverse-traceroutes-help-troubleshoot-improve-visibility-of-internets-health
- RIPE Labs, ≈ 1,1% AS: https://labs.ripe.net/author/thomas-holterbach/the-next-generation-of-bgp-data-collection-platforms/
