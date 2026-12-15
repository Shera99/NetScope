# NetScope — Stage 2: Geospatial Engineer (геостек, геомодель, тайлы, базовая карта)

Роль: `netscope-geospatial-engineer`. Дата исследования: 2026-12-14. Статус: независимое исследование Stage 2 (отчёты других ролей не читались).

Маркировка: `[V]` — подтверждено официальной документацией/первоисточником; `[S]` — вторичный источник; `[U]` — не подтверждено; `[E]` — инженерная оценка (допущения указаны).

---

## 1. Резюме

1. **Геомодель строится на трёх классах объектов с принципиально разной достоверностью координат.** Точная геометрия: facility (PeeringDB отдаёт `latitude`/`longitude` у `fac`) [V]. Приблизительная: IXP (в PeeringDB — город/страна, координаты выводятся через связанные facility) [E], кабели (схематичные трассы) [S]. Реконструкции: AS-линки, hop'ы traceroute, «физический путь». Каждая геометрия обязана нести `geo_precision` (enum) + `accuracy_radius_m` + `geo_source` + `geo_confidence`. Это прямое продолжение доменного правила «логический ≠ измеренный ≠ физический маршрут».
2. **PostGIS — единственный источник истины для геоданных.** Актуальная стабильная ветка — **3.7** (3.7.0 — 2026-10-30; PostgreSQL 14–19) [V]; последний патч ветки 3.6 — 3.6.4 (2026-06-08; 3.6.0 — 2025-09-01 по release notes, анонс 2025-09-02) [V]. Хранить `geometry(…, 4326)` как основной тип и использовать `geography` точечно: для измерений (длины, `ST_DWithin` в метрах) и геодезической сегментации (`ST_Segmentize(geography)` → дуги по большому кругу) [V]. Для MVT всё равно нужен `geometry` в 3857 [V].
3. **Масштаб статических слоёв мал, а не «миллионы».** Кабели ≈ 694 системы, 1 893 landing (карта TeleGeography 2026) [S]; PeeringDB ≈ 5 865 facility, ≈ 1 310 IXP, ≈ 34 тыс. сетей [S]; GeoNames cities500 ≈ 185 тыс. записей [V]. Весь статический инфраслой — десятки тысяч точек и < 1 000 линий: сотни КБ–единицы МБ в PMTiles [E]. «Миллионы» возможны только в производных слоях (префиксы, измерения, история) — их нужно агрегировать (H3/кластеры), а не рисовать.
4. **Статические слои → предгенерация Tippecanoe → PMTiles → объектное хранилище + CDN.** Tippecanoe: BSD-2-Clause, поддерживается Felt, умеет `-o *.pmtiles`, кластеризацию (`-aC`, `-K`) и `--drop-densest-as-needed` [V]. Читатель PMTiles в MapLibre — `pmtiles` JS `Protocol` + `addProtocol` [V]. Формат только для чтения: обновление = новый файл (версионированное имя) [V].
5. **Динамические слои (изменяемые, с фильтрами/историей) → Martin поверх PostGIS.** Martin v2.1.0 (2026-12-07), Apache-2.0/MIT, умеет PostGIS table/function sources, PMTiles/MBTiles, `martin cp` для массовой генерации (README описывает вывод в MBTiles; вывод `.pmtiles` в bulk-режиме упомянут для 2.1.0 — проверить на стенде [U]) [V]. В MVP Martin опционален: динамических MVT-слоёв почти нет, маршруты отдаёт API как GeoJSON. pg_tileserv (Apache-2.0) и Tegola (MIT) — рабочие, но по активности подтвердить не удалось [U]; не рекомендуются.
6. **Дуги связей и маршрутов:** на клиенте для интерактивных оверлеев (≤ сотен дуг), на сервере — для предрассчитанных агрегатов, попадающих в тайлы. Great-circle: `turf.greatCircle` уже делит линию на `MultiLineString` при пересечении антимеридиана [V]; для MapLibre без разрезания действует приём «±360° к долготе» [V]. Globe-проекция доступна в MapLibre GL JS ≥ 5.0 (янв. 2025) [V], актуальная ветка — 6.x [S].
7. **H3 нужен точечно** — только для тепловых карт/агрегатов плотности (инфраструктура, измерения, префиксы) на малых zoom; для связей достаточно агрегирования по городу/facility. S2 и geohash не нужны. Supercluster — на клиенте для точечных слоёв ≤ ~50–100 тыс. точек [E]; при росте — Tippecanoe `-aC` или серверные кластеры.
8. **Геокодирование:** GeoNames `cities500/1000/5000/15000` (CC BY 4.0) в локальную PostGIS — основа поиска городов и привязки IXP/hop'ов к городу [V]. Публичный Nominatim непригоден для автокомплита (запрещён, ≤ 1 запр/с) [V]; self-host Nominatim (≥ 1 ТБ диска, 128 ГБ RAM для планеты) и Photon (≈ 95 ГБ, 64 ГБ RAM) — несоразмерны MVP [V]. Pelias (MIT, Elasticsearch) — избыточен.
9. **Базовая карта:** публичный `tile.openstreetmap.org` для продакшена не использовать (best-effort, без SLA, блокировка без предупреждения, запрет bulk/offline) [V]. Рекомендуется: MVP — OpenFreeMap (бесплатно, коммерческое использование разрешено, без SLA) [V] с конфигурируемым URL стиля; продакшен — собственная выборка Protomaps basemap (PMTiles, ODbL, z0–10) на том же S3/R2 + CDN [V]. Платные MapTiler/Stadia/Carto — запасной вариант с ценой, быстро растущей с трафиком [E].
10. **Лицензионные риски данных важнее технических:** TeleGeography (кабели) — лицензия геометрии `[U]`: подтверждены лишь CC BY-SA 4.0 для цитирования карт и платная годовая лицензия на геокодированный датасет [V]; бесплатным источником не считать; PeeringDB AUP запрещает воспроизведение, хранение и передачу данных без разрешения PeeringDB (кроме одобренных операционных целей) [V]. Эти вопросы передаются в роли Network Infrastructure Researcher / Product / Architect (раздел 7).

---

## 2. Область и метод

**Исследовано:** геомодель; PostGIS (типы, индексы, MVT, кластеризация, сегментация); векторные тайлы (Tippecanoe, Planetiler, Martin, pg_tileserv, Tegola, PMTiles); дуги/антимеридиан/globe; H3/S2/geohash/supercluster; геокодирование (GeoNames, Nominatim, Photon, Pelias); базовые карты и их стоимость; объёмы данных и LOD.

**Инструменты и источники, открытые в сессии:** Context7 (PostGIS `/websites/postgis_net`, Martin `/maplibre/martin`, PMTiles `/protomaps/pmtiles`, MapLibre GL JS `/maplibre/maplibre-gl-js`, Turf `/turfjs/turf`, deck.gl `/visgl/deck.gl`, h3-pg `/zachasme/h3-pg`, H3 `/uber/h3`, supercluster); WebFetch/WebSearch по официальным страницам (OSMF tile & Nominatim policy, OpenFreeMap, Protomaps docs, MapTiler, Stadia, GeoNames, Photon, Pelias, Nominatim docs, Cloudflare R2, GitHub-репозитории Tippecanoe/Planetiler/Martin/pg_tileserv/Tegola, PeeringDB API).

**Что проверить не удалось (помечено `[U]`):**

| Что | Причина |
|---|---|
| Страница лицензии TeleGeography на геокодированные данные кабелей; содержимое `submarinecablemap.com` | страница не отдала содержимое; использованы вторичные результаты поиска |
| Документация PeeringDB по полям `ix` (есть ли у IXP собственные координаты) и лимиты API | `apidocs` не отрендерилась; поля `fac` подтверждены живым ответом API |
| Активность pg_tileserv / Tegola (даты релизов/коммитов) | страница GitHub без дат |
| Страницы Protomaps hosting/pricing (404), страница Martin (только заголовки) | недоступны; использованы Context7 и docs.protomaps.com |
| Кредиты Stadia за один vector tile; MapTiler: коммерческое использование на Free-плане | страница не раскрыла |
| Бенчмарки `ST_AsMVT` на нашем объёме; поведение линий MapLibre на globe для длинных сегментов | нет эксперимента; закладывается как задача Spike (раздел 4) |
| Точный размер `alternateNamesV2` | в readme не указан |

---

## 3. Основная часть

### 3.1. Геомодель объектов

#### 3.1.1. Что есть что

| Сущность | Тип геометрии | Источник координат | Типичная точность | `geo_precision` |
|---|---|---|---|---|
| Facility / ЦОД / colo | `Point` | PeeringDB `fac.latitude/longitude` (+ `address1`, `city`, `country`, `zipcode`) [V]; самоотчёт операторов | десятки метров — несколько км (качество зависит от того, кто заполнил) [E] | `facility_reported` (по умолчанию), `address_verified` — если координата проверена геокодированием адреса |
| Campus (группа facility) | `Point` (центроид) / `MultiPoint` | PeeringDB `campus_id` (поле есть у `fac`) [V] | центроид | `derived_centroid` |
| IXP | `Point` (производная) или `MultiPoint` (по facility) | PeeringDB `ix` (город/страна; собственные координаты не подтверждены [U]) + `ixfac` → координаты facility [E] | город → здание | `city` или `facility_reported` |
| PoP оператора | `Point` | сочетание facility + AS-присутствие (`netfac`) [E]; иногда город из rDNS/hostname | город | `city` / `inferred` |
| Landing point (кабельная станция) | `Point` | TeleGeography (≈ 1 893 landing, карта 2026) [S]; уточнение — OSM/GeoNames | км — десятки км (часто город) [E] | `city` / `landing_approx` |
| Submarine cable | `MultiLineString` (по сегментам/ветвям) | TeleGeography геометрия трассы [S]; лицензия спорна [U] | трасса схематична (десятки км, не батиметрия) [E] | `route_schematic` |
| Terrestrial fiber | `MultiLineString` | почти нет открытых данных; OSM `telecom`/Open Infrastructure Map — фрагментарно [U] | — | `inferred` / `unknown` |
| Город (для поиска/привязки) | `Point` | GeoNames `cities500/1000/5000/15000` [V] | центроид населённого пункта | `city_centroid` |
| Страна / регион | `MultiPolygon` | Natural Earth (public domain, масштабы 1:10m/50m/110m) [V] | — | `admin_polygon` |
| Дуга логического линка (AS–AS, IXP-peering) | `LineString` (геодезическая, сегментированная) | **вычисляется** из координат концов; НЕ физическая | — | `edge_kind='logical_arc'` |
| Hop traceroute | `Point` + дуга между hop'ами | IP-геолокация (MaxMind GeoLite2: радиус «от нескольких км до 1000 км») [V] или привязка к facility/городу | город / страна | `ip_geolocation` |
| Физический путь (маршрут по кабелям) | `MultiLineString` | результат поиска пути по графу кабелей/landing на сервере [E] | наследует худшую точность звена | `route_reconstructed` |

#### 3.1.2. Кодирование уровня точности

Единая схема для всех таблиц с геометрией (и для объектов в API/тайлах):

```sql
-- эскиз, не продакшен-DDL
CREATE TYPE geo_precision AS ENUM (
  'address_verified',   -- координата подтверждена геокодированием адреса / ручной проверкой
  'facility_reported',  -- координата из PeeringDB (самоотчёт)
  'landing_approx',     -- точка landing station из набора кабелей
  'city_centroid',      -- центроид города (GeoNames)
  'admin1_centroid',    -- центроид региона
  'country_centroid',   -- центроид страны (последний рубеж)
  'ip_geolocation',     -- IP→гео (GeoLite2 и т.п.)
  'inferred',           -- выведено эвристикой (rDNS, присутствие AS)
  'unknown'
);

-- обязательные колонки у каждого geo-объекта
--   geom            geometry(Point,4326)  NOT NULL
--   geo_precision   geo_precision         NOT NULL
--   accuracy_radius_m integer             -- оценка радиуса неопределённости, м
--   geo_source      text                  -- 'peeringdb:fac', 'geonames:cities500', 'telegeography:2026', ...
--   geo_confidence  smallint CHECK (geo_confidence BETWEEN 0 AND 100)
--   geo_updated_at  timestamptz
```

Правила:
- `geo_confidence` — вычислимая величина: базовое значение по `geo_precision` (напр. `address_verified`=95, `facility_reported`=80, `city_centroid`=50, `country_centroid`=15, `ip_geolocation`=20–40) [E] корректируется по возрасту записи и расхождению источников. Числа — стартовые гипотезы, калибруются выборочной проверкой (вопрос роли Data Engineer).
- Для линий — те же поля + `geom_method` (`source_polyline`, `great_circle_arc`, `graph_path`) и `min_endpoint_precision`; точность маршрута = худшая из составляющих.
- В тайлах и API отдавать **`geo_precision` и `accuracy_radius_m` как свойства фичи**; клиент рисует: сплошной маркер — `address_verified/facility_reported`; полупрозрачный маркер + круг неопределённости — `city_centroid`; пунктир для линий с `route_reconstructed/logical_arc`; значок «≈» в панели.
- Не смешивать «логическую» и «физическую» линию в одном слое: `edge_kind` ∈ {`logical_arc`, `measured_hop_arc`, `cable_route`, `reconstructed_physical`} — отдельные слои и стили.

#### 3.1.3. Эскиз таблиц (геочасть)

```sql
CREATE TABLE geo_facility (
  id bigint PRIMARY KEY, pdb_fac_id int UNIQUE, name text, org_id bigint,
  city text, country char(2), geonames_id int,
  geom geometry(Point,4326) NOT NULL,
  geo_precision geo_precision NOT NULL, accuracy_radius_m int, geo_source text, geo_confidence smallint
);
CREATE INDEX ON geo_facility USING gist (geom);

CREATE TABLE geo_cable (
  id bigint PRIMARY KEY, slug text UNIQUE, name text, status text, rfs_year int, length_km numeric,
  geom geometry(MultiLineString,4326) NOT NULL,         -- уже разрезано на антимеридиане
  geog geography GENERATED ALWAYS AS (geom::geography) STORED, -- для ST_Length/ST_DWithin в метрах
  geo_precision geo_precision NOT NULL DEFAULT 'landing_approx', geo_source text
);
CREATE INDEX ON geo_cable USING gist (geom);

CREATE TABLE geo_city (   -- GeoNames
  geonameid int PRIMARY KEY, name text, asciiname text, country char(2), admin1 text, population int,
  geom geometry(Point,4326) NOT NULL, tz text
);
CREATE INDEX ON geo_city USING gist (geom);
CREATE INDEX ON geo_city USING gin (asciiname gin_trgm_ops);   -- pg_trgm для поиска
```

### 3.2. PostGIS

**Версия:** актуальная стабильная ветка — **3.7** (3.7.0 — 2026-10-30; поддерживает PostgreSQL 14–19, GEOS 3.10+, Proj 6.1+) [V]. Ветка 3.6: 3.6.0 — 2025-09-01 по release notes (анонс 2025-09-02); патчи: 3.6.1 (2025-11-13), 3.6.2 (2026-02-09), 3.6.3 (2026-04-14, security fix), 3.6.4 (2026-06-08) [S: PostGIS release announcements, Debian/Crunchy release notes]. Рекомендация: PostgreSQL 17/18 + PostGIS 3.7.x (если нужен более обкатанный дистрибутив — 3.6.4 допустим); подтвердить совместимость выбранной версии PG и расширений (`h3`, `pg_trgm`) на момент развёртывания [U]. Нужные расширения: `postgis`, `pg_trgm`, `h3`/`h3_postgis` (опционально), `btree_gist` (при необходимости).

#### 3.2.1. geometry(4326) vs geography

| Критерий | `geometry(…,4326)` | `geography` |
|---|---|---|
| Математика | плоская декартова на градусах (для 4326 «метры» недоступны) | сфера/сфероид, метры [V] |
| Функции | полный набор | меньше функций и больше CPU [V] |
| Скорость | выше [V] | ниже [V] |
| Антимеридиан/полюса | не имеют специальной обработки; фигура через линию дат — как обычная [V] | то же: «расчёты не знают о date line», дуга — кратчайший большой круг; дуги > 180° моделируются неверно [V] |
| Индекс | GiST/SP-GiST/BRIN | GiST по сфере (автоматически) [V] |
| `ST_AsMVT` | напрямую после `ST_Transform(…,3857)` | сначала приведение к `geometry` |

Решение [E]: **основной столбец — `geometry(…,4326)`** (быстрые индексы, прямой путь к MVT, совместимость с GeoJSON/Tippecanoe). `geography` — **вычисляемое/приводимое** значение для: длины кабелей и маршрутов (`ST_Length(geog)`), радиусного поиска (`ST_DWithin(geog, …, метры)`), и **геодезической сегментации дуг**. Документация PostGIS прямо рекомендует geography для глобальных/континентальных данных и geometry для локальных; для больших полигонов — `ST_Subdivide` [V]. Наши данные глобальные, но работают в основном точечные запросы и тайлы, поэтому geometry + явные касты.

#### 3.2.2. Индексы

| Индекс | Когда | Заметки |
|---|---|---|
| **GiST** (по умолчанию) | точки, линии, полигоны; bbox-запросы тайла `geom && ST_Transform(ST_TileEnvelope(...),4326)`; kNN `<->` | `CREATE INDEX CONCURRENTLY` на проде [V]; для 10⁴–10⁵ объектов — достаточно |
| **SP-GiST** | точечные слои с неравномерной плотностью (города, hop'ы, измерения) | также lossy (bbox); 2D-класс по умолчанию [V]; выигрыш нужно мерить [U] |
| **BRIN** | очень большие, почти статичные, **физически отсортированные** таблицы точек (история измерений) | компактен, быстро строится, но чтение медленнее, нет kNN, нужна сортировка (Hilbert через `ORDER BY geom`) и `VACUUM`/`brin_summarize_new_values` [V] |

Рекомендация: GiST для всех справочных слоёв; BRIN только для будущих таблиц измерений/истории (> десятков млн строк) [E]; SP-GiST — по результатам бенчмарка.

#### 3.2.3. `ST_AsMVT` / `ST_AsMVTGeom`

- Сигнатура: `ST_AsMVTGeom(geom, bounds box2d, extent=4096, buffer=256, clip_geom=true)`; геометрия должна быть в системе координат карты (обычно 3857, через `ST_Transform`); функция снапит на целочисленную сетку, убирает повторные точки, **не** выполняет масштабно-зависимое упрощение — упрощать надо до вызова [V].
- Канонический паттерн: `ST_AsMVTGeom(ST_Transform(geom,3857), ST_TileEnvelope(z,x,y), extent=>4096, buffer=>64)` + фильтр `geom && ST_Transform(ST_TileEnvelope(z,x,y, margin=>64.0/4096), 4326)` [V]; затем агрегат `ST_AsMVT(...)`.
- При PostGIS ≥ 3.0 возможен Wagyu для клиппинга полигонов — быстрее и корректнее GEOS, но может отбрасывать мелкие полигоны [V].

```sql
-- эскиз функции-источника для Martin (динамический слой facility)
CREATE FUNCTION tiles.facilities(z int, x int, y int, query_params json) RETURNS bytea AS $$
  WITH env AS (SELECT ST_TileEnvelope(z,x,y) AS g, ST_Transform(ST_TileEnvelope(z,x,y,margin=>64.0/4096),4326) AS g4326),
  mvt AS (
    SELECT ST_AsMVTGeom(ST_Transform(f.geom,3857), env.g, 4096, 64, true) AS geom,
           f.id, f.name, f.geo_precision, f.geo_confidence
    FROM geo_facility f, env
    WHERE f.geom && env.g4326 AND (z >= 4 OR f.rank_score > 0.8)   -- LOD по zoom
  )
  SELECT ST_AsMVT(mvt.*, 'facilities', 4096, 'geom') FROM mvt;
$$ LANGUAGE sql STABLE PARALLEL SAFE;
```

#### 3.2.4. Кластеризация на сервере

| Функция | Свойства | Применимость |
|---|---|---|
| `ST_ClusterDBSCAN(geom, eps, minpoints)` | оконная; шума нет (NULL); `eps` в единицах SRID; детерминизм через `ORDER BY` в окне [V] | аналитика (кластеры facility по городу), **не** для расчёта «на лету» на каждый тайл — оконная функция по всему набору |
| `ST_ClusterKMeans(geom, k, max_radius)` | `k` задаётся заранее; веса через M-координату (3.1+); `max_radius` (3.2+) [V] | предрасчёт «обзорных» кластеров на малых zoom |

Для тайлов предпочтительнее: (а) **Tippecanoe `-aC`/`-K`** при предгенерации [V]; (б) предрассчитанные таблицы агрегатов по H3-ячейкам для каждого уровня; (в) supercluster на клиенте для небольших точечных слоёв. `ST_ClusterDBSCAN` в `eps` на 4326 даёт градусы — для глобальных данных проекцируйте в 3857/равновеликую или используйте H3.

#### 3.2.5. Геодезические линии и антимеридиан в PostGIS

- `ST_Segmentize(geography, max_len_m)`: добавляет вершины **вдоль больших кругов** сфера-дуг; подсегменты равной длины; слишком малая максимальная длина может создать огромное число вершин [V]. Пример документации: `ST_Segmentize('LINESTRING(0 0,60 60)'::geography, 2000000)`.
- Рецепт дуги A→B: `ST_Segmentize(ST_MakeLine(a,b)::geography, 100000)::geometry` — геодезическая дуга с шагом ~100 км [E].
- PostGIS не умеет автоматически «разрезать» такую линию на линии дат: точки идут по долготе в −180…180, поэтому дуга A(170E) → B(−170E) после каста в `geometry` пересечёт всю карту по Мercator'у «обратным» путём. Необходимые шаги [E]: (1) сегментировать как geography; (2) найти скачок долготы между соседними вершинами |Δlon| > 180; (3) разрезать на части (SQL-функция `split_at_antimeridian(geometry)`), собрать `MultiLineString`; либо (4) «развернуть» долготы (добавить ±360) и хранить второй вариант для клиента. `ST_ShiftLongitude` (−180…180 ↔ 0…360) [V] удобен для объектов в Тихом океане (центрирование на 180°).
- Практика [E]: в БД хранить **разрезанный** `MultiLineString` (совместимо с RFC 7946 §3.1.9 «cutting at the antimeridian» [S/U — RFC не открывался в сессии]); для клиента развёртка по ±360 делается при построении оверлея (раздел 3.4).

### 3.3. Векторные тайлы

#### 3.3.1. Статические vs динамические слои

| Слой | Объём [E] | Частота изменений | Подход |
|---|---|---|---|
| Submarine cables | ~700 фич, 1–5 МБ GeoJSON | недели–месяцы | **PMTiles** (предгенерация) |
| Landing points | ~1 900 точек | то же | PMTiles |
| Facilities | ~5 900 (PeeringDB) → растёт | сутки | PMTiles, пересборка ежесуточно/еженедельно |
| IXP | ~1 300 | сутки | PMTiles |
| Города GeoNames (метки/поиск) | 25 тыс.–185 тыс. | редко | PMTiles (cities15000 для карты; остальное — только для поиска в БД) |
| Страны/регионы | ~250 / ~5 тыс. полигонов | редко | PMTiles (Natural Earth 1:50m/10m) |
| Агрегаты AS-связей по городам (edge-bundles) | 10⁴–10⁵ дуг [E] | сутки | PMTiles (дуги заранее сегментированы) |
| Измерения/история/фильтры по ASN/времени | 10⁶–10⁹ строк [E] | непрерывно | **Martin (function source)** с агрегатами H3, только Phase 2+ |
| Маршруты пользователя (A→B…) | ≤ сотни фич | на лету | **GeoJSON из API**, не тайлы |

Принцип: если слой помещается в < ~10 МБ gzip и меняется реже раза в сутки — **только PMTiles**. Сервер тайлов вообще не нужен для MVP (сокращает эксплуатацию: ни Martin, ни тайловый кеш).

#### 3.3.2. Генераторы и серверы — сравнение

| Инструмент | Роль | Лицензия | Живость | Вывод |
|---|---|---|---|---|
| **Tippecanoe** (Felt) | GeoJSON/FlatGeobuf/CSV → MBTiles/PMTiles; кластеры (`-aC`, `-K`), `-as` drop-densest | BSD-2-Clause [V] | «actively maintained» Felt; версия 2.x «equivalent to 1.36.0 original» [V] | **Основной генератор статических слоёв** |
| **Planetiler** | OSM-планета/свои профили (Java/YAML) → PMTiles/MBTiles | Apache-2.0 [V] | активен, «side project, support limited» [V]; 0.10.1: планета за ≈19 мин на 192 vCPU/720 ГБ RAM → 81 ГБ PMTiles [V] | нужен только для собственной базовой карты; для наших слоёв — избыточен |
| **Martin** (MapLibre) | PostGIS table/function sources, PMTiles/MBTiles, `martin cp` | MIT или Apache-2.0 [V] | v2.1.0 от 2026-12-07; v2.0.0 от 2026-12-02; 4.1k stars, 3 599 коммитов [V] | **Динамический сервер** (Phase 2); также раздача PMTiles/ MBTiles |
| **pg_tileserv** (Crunchy) | PostGIS layers + function layers `(z,x,y)→bytea` | Apache-2.0 [V] | релизов/дат в выдаче нет [U]; 402 коммита, 37 issues [V] | запасной вариант, не рекомендуется |
| **Tegola** | PostGIS → MVT | MIT [V] | версия v0.21.0 в usage, активность не подтверждена [U] | не рекомендуется |

Прим.: у Martin есть кеш на уровне источника (`cache` с `minzoom/maxzoom` или `disable`) [V] и опция ограничить дальнейшую «MLT/MVT» конверсию [V].

#### 3.3.3. PMTiles: клиент, хостинг, обновление

- Клиент: `new pmtiles.Protocol(); maplibregl.addProtocol('pmtiles', protocol.tile)`; источник — `url: "pmtiles://https://cdn.example/overlay-2026-12-14.pmtiles"`; `metadata:true` подтягивает attribution ценой дополнительного блокирующего запроса [V].
- Серверная часть: нужны только **HTTP Range requests** [V]; для CDN-схемы — бакет + (опционально) serverless-функция Z/X/Y→range + edge-кеш; рекомендуемые варианты Protomaps: Cloudflare (самый дешёвый, ≈$5/мес scale-to-zero), AWS для корпоративных нужд [V].
- Браузерный `FetchSource` не использует `If-Match` (ломает кеш/CORS); при смене ETag игнорирует браузерный кеш; в CORS нужно **expose `ETag`** [V]. Поэтому: **иммутабельные файлы с версией в имени** (`overlay-YYYYMMDD.pmtiles`) + короткоживущий манифест `current.json`.
- Формат только читаемый; обновление = пересборка файла [V]. Для почасовых обновлений — Martin/динамика.
- Спецификация версии 3; дедупликация тайлов снижает размер глобальных basemap на ≥ 70 % [V].

#### 3.3.4. Конвейер статических слоёв (Mermaid)

```mermaid
flowchart LR
  PDB[(PeeringDB dump)] --> ETL
  TG[(Cable geometry)] --> ETL
  GN[(GeoNames / Natural Earth)] --> ETL
  ETL[ETL / нормализация] --> PG[(PostgreSQL + PostGIS)]
  PG -->|ogr2ogr -> GeoJSONSeq| TIP[Tippecanoe]
  TIP --> PMT[overlay-YYYYMMDD.pmtiles]
  PMT --> R2[(Object storage R2/S3)]
  R2 --> CDN[CDN edge cache]
  CDN --> MLB[MapLibre GL JS + pmtiles protocol]
  PG -. dynamic layers Phase 2 .-> MART[Martin function sources]
  MART --> CDN
  API[FastAPI / routes GeoJSON] --> MLB
```

Эскиз команды сборки (ключи `-o *.pmtiles`, `-aC`, `-as` подтверждены в README [V]; прочие стандартные, проверить на стенде [U]):

```
tippecanoe -o overlay.pmtiles -zg --drop-densest-as-needed -L facilities:fac.geojsonseq -L ixp:ixp.geojsonseq \
           -L cables:cables.geojsonseq -L landing:landing.geojsonseq --force
```

Для нагруженных точечных слоёв при малых zoom использовать `--cluster-densest-as-needed` (`-aC`) или `-K 10` [V]; для линий — `--drop-lines`/`--drop-densest-as-needed` [V]; кабели лучше не «дропать», а упрощать.

### 3.4. Линии связей и маршрутов

#### 3.4.1. Great-circle, антимеридиан, globe

| Аспект | Факт / решение |
|---|---|
| Построение дуги | `turf.greatCircle(start,end,{npoints:100,offset:10})` → `LineString` или `MultiLineString` при пересечении антимеридиана [V] |
| Альтернатива MapLibre без разрезания | если `endLng − startLng ≥ 180` — вычесть 360 из долготы конца (иначе прибавить 360) → линия идёт «короткой стороной» [V: пример MapLibre «line that crosses 180th meridian»] |
| Globe | `map.setProjection({type:'globe'})` на `style.load`; globe доступен с MapLibre GL JS 5.0 [V]; в 6.1.0 исправлен дубль fill/line слоёв вблизи антимеридиана на globe [S]; актуальные релизы 6.x (6.12.0 найден в выдаче, дату подтвердить [U]) [S]; v6 — ESM-only (UMD больше нет) [S] |
| deck.gl `GreatCircleLayer` | `GlobeView` включает back-face culling по умолчанию (`cullMode:'back'`); для видимости дуг переопределять `parameters:{cullMode:'none'}` [V] (прямого утверждения про сам GreatCircleLayer в документации GlobeView нет); `GlobeView` экспериментален; `HeatmapLayer`/агрегационные слои и `MVTLayer` fill в нём не работают [V]; в interleaved-режиме MapLibre globe возможна ошибка depth test → `interleaved:false` или `depthCompare:'always'` [V]; один interleaved-overlay на карту [V] |
| Линии «поверх» шара | чем короче сегмент, тем лучше линия следует кривизне шара: сегментировать до ~50–100 км (≈ 1° вдоль дуги) [E]; поведение MapLibre line-layer на globe для длинных сегментов и вне тайлов проверить в Spike [U] |

Рекомендации [E]: (1) **основной движок оверлеев — нативные слои MapLibre (`line`, `circle`, `symbol` из GeoJSON/PMTiles)**: меньше зависимостей, работает с globe и Mercator, фичи доступны для hit-testing/`feature-state`; (2) deck.gl — только если потребуются анимированные дуги/10⁵+ линий в Mercator; на globe — считать экспериментальным; (3) по умолчанию Mercator, globe — переключатель (нужен в основном для презентационного эффекта и междуокеанских дуг).

#### 3.4.2. Где считать

| Тип линии | Где | Почему |
|---|---|---|
| Пользовательские маршруты (A→B; hop'ы; сравнение ≤ ~50 маршрутов) | **Клиент** (turf/собственный slerp из координат hop'ов) | мгновенная реакция на смену цвета/видимости, нет запроса; сервер отдаёт только узлы с `geo_precision` |
| Физический путь по кабелям | **Сервер** (граф landing/cable в БД; поиск пути; результат — `MultiLineString` + `confidence`) | требует графа и данных, которых нет у клиента |
| Предагрегированные дуги (AS-links между городами, bundles) | **Сервер → PMTiles** | десятки тысяч дуг; сегментация и разрезание на антимеридиане выполняется один раз |
| Длина маршрута для сравнения | Сервер: `ST_Length(geography)` по ломаной hop'ов/кабелей | единая методика (сфероид) |

Для сравнения маршрутов (общие участки/узлы): хранить hop'ы как ссылки на `facility_id/city_id`, а пересечения считать по идентификаторам, не по геометрии [E].

#### 3.4.3. Ограничение числа линий (мобильные)

Бюджет по умолчанию [E]: ≤ 2 000 видимых линейных фич и ≤ 50 000 вершин одновременно на мобильном; ≤ 10 000 / 500 000 на десктопе; в Mercator при > 5 000 линий переходить на агрегированные bundles. Числа — стартовая гипотеза для проверки Performance Engineer'ом.

### 3.5. Пространственные индексы и агрегация (H3 / S2 / geohash)

| Вариант | Вердикт | Обоснование |
|---|---|---|
| **H3** (v4.x, Uber) | **Да, для тепловых карт и плотности**; опционально | число ячеек `2 + 120·7^r` (res0 = 122; res5 ≈ 2,0 млн) [V]; средняя длина ребра res5 ≈ 9,85 км [V]; площадь res1 ≈ 609 788 км² [V]; JS-биндинг h3-js и расширение `h3-pg` (+`h3_postgis`: `h3_cell_to_boundary_geography` разрезает по антимеридиану) [V]; пентагоны (12 на каждом res) требуют внимания |
| **S2** | Нет | не даёт преимуществ над H3/GiST для наших задач; лишняя зависимость |
| **geohash** | Нет (кроме ключа кеша тайлов/BRIN-сортировки) | прямоугольные, искажены у полюсов; для BRIN-сортировки достаточно Hilbert-порядка PostGIS [V] |
| **Supercluster** (JS) | Да, на клиенте для точечных слоёв ≤ ~50–100 тыс. | `radius=40 px`, `maxZoom=16`, `minPoints=2`, `map/reduce` для суммирования свойств, `getClusterExpansionZoom` [V]; индекс неизменяем после `load` [V] |
| **MapLibre GeoJSON `cluster:true`** | Да для небольших слоёв | `clusterRadius` по умолчанию 50, `clusterMaxZoom` [V]; `setData` на каждое движение камеры вызывает перезагрузку тайлов — избегать [V] |

Соответствие zoom → H3 res для глобальных агрегатов [E]: z0–2 → res 1–2; z3–4 → res 3; z5–6 → res 4; z7–8 → res 5; выше — отдельные объекты. Heatmap: нативный `heatmap`-слой MapLibre для точек в Mercator; поведение на globe [U]; deck.gl `HeatmapLayer` на `GlobeView` не работает [V] → для globe использовать H3-полигоны (fill) с градиентом.

Серверная часть: таблицы `agg_h3_res{N}(cell h3index, metric, ts)` — предрасчёт ночью; отдача через PMTiles (Phase 1) или Martin (Phase 2).

### 3.6. Геокодирование и поиск мест

| Решение | Что даёт | Лицензия / условия | Ресурсы self-host | Вердикт |
|---|---|---|---|---|
| **GeoNames dumps** | cities500 ≈ 185 тыс., cities1000 ≈ 130 тыс., cities5000 ≈ 50 тыс., cities15000 ≈ 25 тыс. записей; `alternateNamesV2` (языки, `isPreferredName`); колонки: geonameid, name, asciiname, alternatenames, lat/lon, feature class/code, country, admin1–4, population, timezone [V]; ежедневные `modifications-<date>.txt`/`deletes-<date>.txt` [V] | **CC BY 4.0**, коммерческое использование разрешено, нужна атрибуция [V] | десятки МБ; в PostgreSQL + `pg_trgm` | **База поиска городов** и привязки IXP/hop'ов к городу |
| GeoNames web services | поиск, лимит **10 000 кредитов/сутки и 1 000/час** на приложение; платный Premium с SLA [V] | — | — | Не использовать в рантайме |
| **Nominatim** (public) | адресный геокодинг OSM | ≤ **1 запр/с** на сайт/приложение суммарно; **автокомплит запрещён**; нужен идентифицирующий User-Agent/Referer; кеширование обязательно; bulk — только однопоточный one-off; ODbL-атрибуция [V] | — | Только бэкенд-пакетный one-off и «редкий» поиск адреса с кешем |
| **Nominatim** (self-host) | полный геокодер | ODbL (данные) | планета: ≥ **1 ТБ** диска, **128 ГБ+** RAM, импорт ≈ 2,5 суток (SSD: 4–5) [V]; PG 13+/PostGIS 3.2+ [V] | Не нужен |
| **Photon** (Komoot) | поиск «по мере набора» поверх OSM/Nominatim, OpenSearch | Apache-2.0 [V] | планета ≈ **95 ГБ** диска (+10 %/год), рекомендуется **64 ГБ** RAM, Java 21+, обновление требует ×2 диска [V]; публичный komoot — только «очень редкие» запросы [V] | Отложить; рассмотреть, если появится запрос «поиск адресов» |
| **Pelias** | мультиисточниковый геокодер (OSM, OpenAddresses, WOF, GeoNames), Elasticsearch 7/8 | MIT [V] | сложный стек (API, PIP, Placeholder, libpostal) [V] | Избыточен |
| Платные (Stadia, MapTiler) | геокодинг + автокомплит | Stadia: геокодирование 20 кредитов/запрос, автокомплит v2 — 1 кредит; хранение результатов — только Standard+ [V] | — | Запасной вариант для адресов |

Что именно искать в NetScope: города/страны (GeoNames), facility/IXP/AS/организации (собственные индексы PostgreSQL/поисковый индекс — зона Backend/Data), IP/префиксы (отдельный путь). **Полноценный адресный геокодер в MVP не нужен**: координаты facility уже есть в PeeringDB [V]. Для facility без координат — разовый пакетный геокодинг Nominatim (однопоточно, с кешем) [V], результат помечать `address_verified` только после проверки расстояния до города.

**Поиск городов (эскиз):** `geo_city` + `pg_trgm` (`similarity`/`%`) по `asciiname`/выбранным `alternatenames` (en, ru + приоритет `isPreferredName`), ранжирование `population DESC`; префиксный поиск `ILIKE 'abc%'` + индекс `text_pattern_ops`. Базовый набор для автокомплита: cities15000 (≈ 25 тыс.), полный поиск — cities1000/500. Размер `alternateNamesV2` в readme не указан [U] — отфильтровать по языкам.

**IP-геолокация (hop'ы traceroute):** MaxMind GeoLite2 даёт **радиус погрешности «от нескольких км до 1 000 км»**, «не для идентификации адреса», у платной версии точность выше; GeoLite «не рекомендуется для коммерческого использования»; требуется аккаунт + лицензионный ключ, лимит 30 загрузок/сутки, обязателен апдейт ≤ 30 дней [V]. Для hop'ов — присваивать `ip_geolocation` + `accuracy_radius_m` и снижать `geo_confidence`; приоритет — привязка к facility/IXP по prefix/ASN-присутствию (зона Network Infrastructure/Routing).

### 3.7. Базовая карта

| Вариант | Условия | Стоимость | Атрибуция | Вердикт |
|---|---|---|---|---|
| **OSM tile server** (`tile.openstreetmap.org`) | best-effort без SLA, блокировка без предупреждения, возможна смена политики; **запрещены** bulk/scraping, предзагрузка, offline; требуется уникальный User-Agent, кеширование ≥ 7 дней по заголовкам, Referer не стирать; для надёжного продакшена политика сама отсылает к сторонним провайдерам/self-host [V] | бесплатно | «© OpenStreetMap» в видимом месте [V] | **Не использовать в продакшене** (тем более коммерческом). Допустимо лишь локальная разработка |
| **OpenFreeMap** | публичный инстанс бесплатен, без регистрации/ключей; лимитов на просмотры нет; **коммерческое использование — да**; **без SLA**, персональной поддержки нет, возможно появление платного Pro [V]; офлайн-загрузки ≤ 3 000 тайлов/50 МБ [V]; схема OpenMapTiles, стили Positron/Bright/Liberty/Dark/Fiord/3D [V]; еженедельные полные дампы planet в Btrfs/MBTiles/PMTiles [V]; globe работает в MapLibre ≥ 5 (практика блога) [S] | $0 (донаты) | OpenFreeMap + OpenMapTiles + OSM (MapLibre добавляет автоматически) [V] | **MVP по умолчанию**; риск зависимости от одного волонтёрского сервиса — закрыть конфигурируемым URL и планом миграции на self-host |
| **Protomaps basemaps** (self-host) | дневные сборки планеты (v4) ≈ 120 ГБ, z0–15; **ODbL Produced Work**, обязателен OSM-attribution; рекомендуют копировать в свой бакет (hotlink не рекомендован, URL могут меняться) [V]; `pmtiles extract --bbox/--maxzoom` для вырезки — каждый zoom ≈ удваивает размер [V]; репозиторий `protomaps/basemaps` содержит стили для MapLibre [V (Context7)] | хранение ~ копейки: z0–10 ≈ 120 ГБ / 2⁵ ≈ **~4 ГБ** [E: расчёт, не факт источника; замерить `pmtiles extract --maxzoom=10`] → при консервативных $0,0185/ГБ-мес (сейчас $0,015; $0,0185 — для новых подписок с 2027-01-01, для существующих с 2027-03-15 [V]) ≈ **$0,07/мес**; egress R2 бесплатен [V]; Class B $0,36/млн, бесплатно 10 млн/мес [V] | OSM (+Protomaps) | **Рекомендуется для продакшена**: тот же стек, что и оверлеи; нужна работа со шрифтами/спрайтами (хостинг glyph-ов — [U]) |
| **MapTiler Cloud** | Free ($0): 5k sessions, 100k API-запросов, **«для тестов, прототипов, личного и некоммерческого использования»**, лого MapTiler; Flex **$30/мес**: 25k sessions, 3k search sessions, 500k запросов, overage **$2,50/1k sessions**, **$0,15/1k API**; Custom — по договору [V] | см. таблицу ниже [E] | MapTiler logo на Free | Платный запасной вариант; дорогой при росте |
| **Stadia Maps** | Free: 200 000 кредитов/мес, **коммерческое использование запрещено**; Starter $20 (1 млн кредитов, +3¢/1k), Standard $80 (7,5 млн, +2¢/1k), Professional $250 (25 млн, +1,5¢/1k) [V]; расход кредитов на vector-тайл — [U] | — | OSM/Stadia/OpenMapTiles | Запасной вариант (+геокодинг) |
| **CARTO basemaps** | требуется API-ключ (растр — с 2026-09-25); бесплатно: некоммерческое 5 млн запросов/мес; коммерческое — **1 млн запросов/мес бесплатно**, далее **Basemaps Commercial $500/мес или $5 000/год до 10 млн**; переходный период для старых ключей закончился **2026-11-30** [S: carto.com/legal/basemap-terms, issues на GitHub — есть расхождение по 30.11/01.12] | — | OSM + CARTO | Не рекомендуется (дорогой коммерческий порог) |

**Стоимость при росте** [E] (допущения: одна загрузка карты = 1 «session»/map load у MapTiler; в самохосте ≈ 40–60 Range-запросов к бакету на загрузку без учёта CDN-кеша; без скидок):

| Загрузок карты/мес | MapTiler Flex (формула $30 + ($2,50 × (N−25k)/1k)) | Self-host PMTiles на R2 (≈ 60 запросов/загрузку, 10 млн бесплатно, $0,36/млн, storage ~4 ГБ) | OpenFreeMap |
|---|---|---|---|
| 25 000 | $30 | ≈ $0 (1,5 млн запросов — в бесплатном лимите) | $0 |
| 100 000 | $30 + 75×2,5 = **$217,5** | 6 млн запросов — $0; + хранение ≈ $0,07 | $0 |
| 1 000 000 | $30 + 975×2,5 = **$2 467,5** | 60 млн − 10 млн = 50 млн × $0,36 = **$18** (+ CDN-кеш снижает) | $0 (риск — без SLA) |
| 10 000 000 | **≈ $24 967** (в реальности — Custom-договор) | ≈ **$198** (+ CDN/функции) | $0, но вероятно потребуется self-host |

Цифры по MapTiler и R2 — из прайс-страниц [V] + арифметика [E]; **только порядок величины, не бюджет**. Непроверенные допущения [E]: «1 загрузка карты = 1 session» (MapTiler), «60 range-запросов на загрузку» (измерить в Spike); один Class B считается на каждый range-GET. Не учтены: Class A ($4,50/млн), Workers/CDN, запросы glyph/sprite, хранение basemap (оценка 4 ГБ не подтверждена), трафик API.

**Рекомендация по базовой карте:** минималистичный тёмный/светлый стиль (карта — подложка, а не основной контент); MVP на OpenFreeMap с `BASEMAP_STYLE_URL` в конфиге; в Phase 1 (до публичного запуска) — собственная выборка Protomaps z0–10 (+z11–12 для выбранных регионов) в R2/S3 за CDN; минимальный набор слоёв (вода, границы, подписи городов) снижает размер/время загрузки на мобильных.

### 3.8. Большие наборы: объёмы, упрощение, кластеризация по zoom

#### 3.8.1. Количество объектов по слоям (на 2026-12-14)

| Слой | Количество | Источник | Метка |
|---|---|---|---|
| Кабельные системы | 694 (активные + строящиеся); в статье TeleGeography — 607 действующих + 102 планируемых = 709, расхождение в методике | карта TeleGeography 2026 | [S] |
| Landing points | 1 893 | то же | [S] |
| Facility (PeeringDB) | 5 865 | PeeringDB live stats через снапшоты | [S] |
| IXP (PeeringDB) | ≈ 1 310 | то же | [S] |
| Сети (PeeringDB) | ≈ 34 500 | то же | [S] |
| Связи сеть↔facility / сеть↔IXP | ≈ 60 000 / ≈ 64 000 | ISOC Pulse | [S] |
| Города GeoNames | 25k / 50k / 130k / 185k (cities15000/5000/1000/500) | GeoNames readme | [V] |
| Префиксы BGP, AS-связи, измерения, история | 10⁵–10⁶ префиксов, 10⁵ AS-рёбер, 10⁶–10⁹ измерений | не подтверждено в этой сессии | [E]/[U] |

Вывод [E]: **все справочные геослои суммарно < 300 тыс. объектов**; проблема масштаба относится к связям, измерениям и истории, которые не должны становиться «объектами карты» без агрегации.

#### 3.8.2. LOD: правила по zoom

| Zoom | Что показывать | Упрощение/агрегация |
|---|---|---|
| 0–2 | страны (Natural Earth 1:110m/50m), кластеры/H3 res 1–2 по числу facility/IXP, магистральные кабели (по пропускной/значимости) | кабели: `ST_Simplify`/Tippecanoe tolerance ≈ 1–2 px |
| 3–5 | все кабели, landing points, IXP-кластеры (H3 res 3–4) | упрощение по пикселю; подписи только крупных |
| 6–8 | facility кластерами (Tippecanoe `-aC` или supercluster), IXP точками | точки выше порога `rank_score` |
| 9+ | все facility, IXP, связи выбранного объекта | без упрощения; кабели с `maxzoom` источника ≈ 10–12 |

Допуск упрощения под zoom (3857): ≈ `156 543 м / 2^z` на 1 px; ½ px как порог [E]. Tippecanoe вычисляет автоматически при `-zg`; для динамики — `ST_Simplify` **до** `ST_AsMVTGeom` (т.к. тот упрощение по масштабу не делает [V]).

#### 3.8.3. Бюджеты тайлов и клиента [E]

- Размер одного MVT ≤ 500 КБ (рекомендация MapLibre/Tippecanoe — лимит 500 КБ сжатого тайла по умолчанию у Tippecanoe, ключ `-M` [V: README felt/tippecanoe]); свойства фич минимальные (id, тип, precision, 2–3 метки); детали — отдельным запросом к API по `id`.
- Для больших переменных слоёв — **vector tiles, а не GeoJSON**: MapLibre-гайд «Large data» советует переходить на вектор-тайлы и упрощать GeoJSON [V].
- `maxzoom` источника: выше него MapLibre использует овер-зум последнего тайла [V] — не генерировать лишние zoom для статических слоёв.
- Подсветка/hover — `feature-state` (нужен числовой `id`/`promoteId`) [V], без перезагрузки источника; не вызывать `setData` на каждое перемещение [V].

#### 3.8.4. Прикидка размеров [E]

| Артефакт | Допущения | Оценка |
|---|---|---|
| Overlay PMTiles (кабели+landing+facility+IXP+города 15k+страны) | 10⁴ точек × ~100 байт свойств; 700 линий × ~500 вершин; 250 полигонов | 5–30 МБ |
| Дуги AS-связей по городам (bundle) | 5·10⁴ дуг × ~30 вершин | 30–150 МБ |
| Basemap z0–10 | планета z0–15 = 120 ГБ [V] × 2⁻⁵ | ≈ 4 ГБ [E: не подтверждено источником, замерить] |
| Нагрузка на тайл-хранилище | 40–60 range-запросов на загрузку без CDN-кеша | см. таблицу стоимости |

---

## 4. Рекомендации

| № | Решение | Обоснование | Альтернативы (отклонены) | Уверенность |
|---|---|---|---|---|
| R1 | PostGIS 3.7.x (3.6.4 допустим как обкатанная альтернатива; проверить совместимость с версией PG) как единственное геохранилище; `geometry(…,4326)` + явные касты к `geography` для метров и геодезической сегментации | глобальные данные, прямой путь к MVT/GeoJSON; документация описывает компромисс geometry/geography [V] | `geography` везде (медленнее, меньше функций [V]); GeoPandas/GDAL-файлы без БД | high |
| R2 | Поля точности `geo_precision` / `accuracy_radius_m` / `geo_source` / `geo_confidence` — обязательные у каждого геообъекта; `edge_kind` разделяет логическую/измеренную/физическую линии | требование протокола (Confidence Score, не смешивать три маршрута) | единое поле `confidence` без источника; «точность» только в UI | high |
| R3 | Статические слои → Tippecanoe → PMTiles (версионированные файлы) → объектное хранилище (R2/S3) + CDN | слои малы, меняются редко; нет сервера тайлов, минимум эксплуатации; PMTiles читаются MapLibre напрямую [V] | Martin для всего (лишний компонент); pg_tileserv/Tegola (активность [U]) | high |
| R4 | Динамические MVT-слои (Phase 2: история/измерения/фильтры) → Martin v2.x поверх PostGIS function sources + агрегаты H3 | активно развивается, Apache-2.0/MIT, function sources + кеш + `martin cp` [V] | pg_tileserv; свой `ST_AsMVT` в FastAPI (дублирует Martin, нагрузка на API) | medium |
| R5 | Оверлеи на нативных слоях MapLibre (GeoJSON/PMTiles). deck.gl — только по необходимости. Mercator по умолчанию, globe — переключатель | globe в MapLibre ≥ 5 [V]; deck.gl GlobeView экспериментален, ограничения [V] | deck.gl как основной движок; Cesium/Three.js | medium |
| R6 | Интерактивные дуги — на клиенте (great-circle ≤ 100 pts, разрез/развёртка по антимеридиану); предагрегированные дуги — на сервере и в PMTiles; длины — `ST_Length(geography)` | реакция UI без запросов; единая методика длины | всё на сервере (задержка); всё на клиенте (нет данных о кабелях) | medium-high |
| R7 | H3 (res 1–5) только для агрегатов плотности/heatmap; supercluster на клиенте для точечных слоёв ≤ ~50k; S2/geohash не вводить | не усложнять MVP; H3 есть в PG (`h3-pg`) и JS [V] | S2, geohash | high |
| R8 | Поиск городов — локальный GeoNames (cities15000 для автокомплита, cities500/1000 для привязки) в PostGIS + `pg_trgm`; рантайм-геокодера в MVP нет; публичный Nominatim — только бэкенд, ≤ 1 rps, кеш | лицензия CC BY 4.0 [V]; политика Nominatim запрещает автокомплит [V]; self-host Nominatim/Photon/Pelias несоразмерны [V] | Photon self-host (95 ГБ, 64 ГБ RAM [V]); Pelias; платный геокодер | high |
| R9 | Базовая карта: MVP — OpenFreeMap (конфигурируемый URL), продакшен — собственный Protomaps z0–10 PMTiles на R2/S3 + CDN; OSM tile server не использовать | политика OSMF [V]; стоимость self-host ≈ десятки $/мес vs тысячи $ у платных [E, порядок величины; допущения в 3.7] | MapTiler/Stadia/Carto (дорого при росте; ограничения коммерческого использования на free [V]) | medium-high |
| R10 | Spike до фиксации стека (1–2 дня): (а) линия по globe для сегментов 100/500/2000 км; (б) `ST_AsMVT` на 10⁵ точек (холодный/тёплый); (в) число range-запросов на загрузку; (г) качество геометрии кабелей/лицензия | закрывают `[U]` | — | high |

---

## 5. Риски и ограничения

| Риск | Влияние | Митигация |
|---|---|---|
| **Лицензия TeleGeography (критично) `[U]`**: подтверждены только CC BY-SA 4.0 для цитирования карт/скриншотов и платная годовая лицензия на геокодированный датасет (цены не публикуются) [V]; лицензию репозитория (CC BY-NC-SA 3.0) подтвердить не удалось. Использовать геометрию кабелей в коммерческом продукте без договора нельзя считать допустимым | Коммерческое использование может быть нарушено; невозможность хранить/распространять геометрию | Юридически уточнить письменно; альтернатива — собственная реконструкция по OSM/открытым данным, либо платная лицензия; изолировать слой за feature-flag |
| **PeeringDB AUP (критично)**: запрещены воспроизведение, хранение и передача данных без разрешения PeeringDB (кроме одобренных операционных целей); полные выгрузки допустимы для troubleshooting, abuse и Internet research; использование для таргетированной рекламы запрещено. До загрузки данных в PostGIS/PMTiles коммерческого продукта нужно письменное разрешение [V] | Прямое влияние на слой facility/IXP и модель монетизации | Запросить разрешение / оформить отношения; Product/Architect — решение до Stage 3 |
| Точность координат facility (самоотчёт), «город вместо здания» | Ложная точность на карте | Показывать `geo_precision`, радиус неопределённости; выборочная верификация |
| Кабельные трассы схематичны | Пользователь может принять линию за реальную прокладку | Подпись «схематичная трасса», стиль линий, `geo_precision='route_schematic'` |
| Globe: ограничения MapLibre/deck.gl (culling, depth, heatmap) [V]; поведение длинных линий [U] | Артефакты на globe | Mercator по умолчанию; Spike; запас по сегментации |
| Антимеридиан: ошибки разрезания/развёртки (линии через всю карту; дубли fill/line) [S] | Визуальные баги | Тесты на «граничные» пары (Fiji–Samoa, Tokyo–LA, Auckland–Honolulu) |
| Зависимость от OpenFreeMap без SLA [V] | Падение подложки | Конфигурируемый стиль; миграция на PMTiles до публичного запуска |
| Версионность клиентских библиотек: MapLibre v6 ESM-only, мажорные изменения [S]; deck.gl-интеграция ограничена [V] | Миграции, поломки плагинов | Закрепить версии; ADR о миграции |
| Лицензии данных: ODbL (OSM/Protomaps/Nominatim) — share-alike для производных баз, атрибуция [V]; GeoNames CC BY 4.0 [V]; Natural Earth PD [V]; GeoLite2 EULA [V] | Юридическое соответствие | Реестр лицензий и атрибуций (в UI «О данных») — зона PM/Architect |
| Цена масштабирования при self-host: операции R2/CDN, Workers | Рост расходов | Иммутабельные файлы, длинный cache-control, edge-кеш; мониторинг Class B |
| Оценки `[E]` (размеры, запросы/загрузку, бюджеты линий) не подтверждены измерениями | Неверный capacity planning | Spike + нагрузочные тесты (Performance Engineer) |

---

## 6. Открытые вопросы и зависимости

| Кому | Вопрос |
|---|---|
| **Network Infrastructure Researcher** | Лицензия TeleGeography (коммерческая) и PeeringDB AUP; есть ли у `ix` собственные координаты; альтернативные открытые источники кабелей и наземной оптики (OSM, Infrapedia, ITU) и их лицензии. |
| **Network Routing Engineer** | Как привязывать hop'ы traceroute к facility/IXP/городу (rDNS, IXP-префиксы PeeringDB); допустимый `geo_confidence` для IP-геолокации; нужна ли поддержка «физического пути» в Phase 1. |
| **Data Engineer** | Частота пересборки PMTiles (ежесуточно?), хранение версий; ETL для GeoNames/Natural Earth/PeeringDB; верификация координат facility; реестр `geo_source`. |
| **Backend Architect** | Контракт API для маршрутов (GeoJSON + `geo_precision`); хостинг Martin (Phase 2); кеш `Cache-Control` для тайлов и манифеста PMTiles; серверные пути по графу кабелей (pgRouting или networkx). |
| **Frontend & Visualization Architect** | Подтверждение MapLibre-first, режим globe, бюджеты линий на мобильных, стили `geo_precision`; нужна ли deck.gl; шрифты/спрайты для собственного basemap. |
| **Performance Engineer** | Бюджеты (≤ 2 000/10 000 линий; размеры тайлов); методика Spike (а)–(г); целевые устройства. |
| **DevOps** | Cloudflare R2/S3 + CDN, CORS (`ETag` exposed), CI-сборка Tippecanoe, версионированные артефакты; стоимость при росте. |
| **Product / Business Analyst** | Допустимость слоя facility/IXP на PeeringDB при коммерческой модели; нужен ли адресный поиск (иначе геокодер не нужен). |
| **Principal Architect** | Утвердить правило «три класса маршрутов — три слоя»; принять R3/R9 и Spike R10. |

---

## 7. Источники

**Официальные / первоисточники**
- PostGIS: https://postgis.net/docs/ST_AsMVTGeom.html · https://postgis.net/docs/ST_AsMVT.html · https://postgis.net/docs/ST_TileEnvelope.html · https://postgis.net/docs/ST_Segmentize.html · https://postgis.net/docs/ST_ShiftLongitude.html · https://postgis.net/docs/ST_ClusterDBSCAN.html · https://postgis.net/docs/ST_ClusterKMeans.html · https://postgis.net/docs/using_postgis_dbmanagement.html · https://www.postgis.net/2025/09/PostGIS-3.6.0/ [V]
- Martin: https://github.com/maplibre/martin · https://github.com/maplibre/martin/releases · https://github.com/maplibre/martin/blob/main/docs/content/martin-cp.md [V]
- PMTiles: https://docs.protomaps.com/pmtiles/ · https://docs.protomaps.com/deploy/ · https://github.com/protomaps/pmtiles (js/examples/maplibre.html, js/src/adapters.ts, js/src/index.ts) [V]
- Protomaps basemaps: https://docs.protomaps.com/basemaps/downloads [V]
- Tippecanoe: https://github.com/felt/tippecanoe [V] · Planetiler: https://github.com/onthegomap/planetiler [V] · pg_tileserv: https://github.com/CrunchyData/pg_tileserv [V] · Tegola: https://github.com/go-spatial/tegola [V]
- MapLibre GL JS: https://github.com/maplibre/maplibre-gl-js (docs/guides/large-data.md; examples: globe, antimeridian) · https://maplibre.org/roadmap/maplibre-gl-js/globe-view [V]
- deck.gl GreatCircleLayer / GlobeView / MapLibreOverlay: https://github.com/visgl/deck.gl (docs/api-reference/geo-layers/great-circle-layer.md, core/globe-view.md, maplibre/overview.md) [V]
- Turf `greatCircle`: https://github.com/turfjs/turf/blob/master/packages/turf-great-circle/README.md [V]
- supercluster: https://www.npmjs.com/package/supercluster [V]
- H3: https://h3geo.org/docs/ · https://github.com/uber/h3 · h3-pg: https://github.com/postgis/h3-pg (старый `zachasme/h3-pg` перенесён и архивирован) [V]
- OSMF Tile Usage Policy: https://operations.osmfoundation.org/policies/tiles/ [V]; Nominatim Usage Policy: https://operations.osmfoundation.org/policies/nominatim/ [V]; Nominatim install: https://nominatim.org/release-docs/latest/admin/Installation/ [V]
- OpenFreeMap: https://openfreemap.org/ [V]
- GeoNames: https://download.geonames.org/export/dump/readme.txt · https://www.geonames.org/export/ [V]
- Photon: https://github.com/komoot/photon [V]; Pelias: https://github.com/pelias/pelias [V]
- MapTiler pricing: https://www.maptiler.com/cloud/pricing/ [V]; Stadia pricing: https://stadiamaps.com/pricing/ [V]
- Cloudflare R2 pricing: https://developers.cloudflare.com/r2/pricing/ [V]
- MaxMind GeoLite2: https://dev.maxmind.com/geoip/geolite2-free-geolocation-data/ · https://www.maxmind.com/en/geoip-databases [V]
- Natural Earth terms: https://www.naturalearthdata.com/about/terms-of-use/ [V]
- PeeringDB: https://www.peeringdb.com/api/fac (поля facility, живой ответ) · https://www.peeringdb.com/aup · https://docs.peeringdb.com/api_specs/ [V]

**Вторичные**
- TeleGeography 2026 map (694 систем, 1 893 landing): https://resources.telegeography.com/2026-submarine-cable-map · FAQ: https://www2.telegeography.com/submarine-cable-faqs-frequently-asked-questions · компаньон-статья: https://resources.telegeography.com/how-many-submarine-cables-are-there-anyway · лицензии (противоречия): https://github.com/ddeliberador/motor4pufpr/issues/35, https://zenodo.org/records/24134688 [S/U]
- PostGIS 3.6.x релизы: https://lists.osgeo.org/pipermail/postgis-users/2025-September/046848.html · https://access.crunchydata.com/documentation/postgis/3.6.3/release_notes.html · https://sources.debian.org/src/postgis/3.6.2%2Bdfsg-1/doc/release_notes.xml [S]
- MapLibre GL JS v6: https://newreleases.io/project/github/maplibre/maplibre-gl-js/release/v6.1.0 · https://newreleases.io/project/github/maplibre/maplibre-gl-js/release/v6.0.0 · https://newreleases.io/project/github/maplibre/maplibre-gl-js/release/v6.12.0 [S]
- PeeringDB объёмы: https://pulse.internetsociety.org/en/blog/peeringdb-shows-that-automation-drives-network-interconnection-growth/ · https://peeringdb.com/sponsors (статистика на главной в снапшотах) [S]
- CARTO basemaps terms: https://carto.com/legal/basemap-terms/ · https://carto.com/basemaps/apikey/ · https://github.com/CartoDB/basemap-styles/pull/49 [S]
- OpenFreeMap + globe (блог): https://shkspr.mobi/blog/2025/01/minimum-viable-clustered-marker-globe-using-openfreemap-and-maplibre-gl/ [S]

---

## Исправления по итогам проверки фактов

Проверка: `docs/architecture/research/verification/geospatial.md` (2026-12-14). Все вердикты приняты; оспоренных нет.

| Пункт | Было | Стало | Основание |
|---|---|---|---|
| PostGIS версия (#1) | «актуальная ветка 3.6», R1 = 3.6.x | актуальная ветка 3.7 (3.7.0 — 2026-10-30, PG 14–19); 3.6.4 — последний патч 3.6; R1 = 3.7.x (3.6.4 допустим) | https://postgis.net/news/ |
| PostGIS 3.6.0 дата (#8) | 2025-09-01 | 2025-09-01 по release notes, анонс 2025-09-02 | https://www.postgis.net/2025/09/PostGIS-3.6.0/ |
| PeeringDB AUP (#23) | «коммерческое использование запрещено» | запрещены воспроизведение/хранение/передача без разрешения; выгрузки допустимы для operational/research целей; нужно письменное разрешение до загрузки в PostGIS/PMTiles | https://www.peeringdb.com/aup |
| TeleGeography лицензия (#21b) | «источники расходятся» [S] | `[U]`: подтверждены CC BY-SA 4.0 (цитирование) и платная лицензия на датасет; не считать бесплатным источником | https://www2.telegeography.com/license-geocoded-map-data |
| R2 цена хранения (#18) | $0,0185/ГБ-мес | сейчас $0,015; $0,0185 с 2027-01-01 (новые) / 2027-03-15 (существующие); в расчётах $0,0185 как консервативная | https://developers.cloudflare.com/r2/pricing/ |
| Protomaps z0–10 ~4 ГБ (#14) | [E] без оговорок | [E]: расчёт, не факт источника; замерить `pmtiles extract --maxzoom=10` | https://docs.protomaps.com/basemaps/downloads |
| Таблица стоимости (#26) | почти точные суммы | порядок величины; допущения (1 загрузка = 1 session, 60 range-запросов) не проверены; не учтены Class A, Workers/CDN, glyph/sprite | расчёт по прайсам MapTiler и R2 |
| deck.gl GreatCircleLayer (#7) | «требует cullMode none» | GlobeView по умолчанию `cullMode:'back'`, переопределяется на `none`; прямого требования для слоя в доке нет | https://deck.gl/docs/api-reference/core/globe-view |
| h3-pg (#25) | `zachasme/h3-pg` | `postgis/h3-pg` | https://github.com/postgis/h3-pg |
| Martin `martin cp` (#8) | вывод не уточнён | README: MBTiles; `.pmtiles` в bulk — упомянут для 2.1.0, проверить на стенде | https://github.com/maplibre/martin |
| Tippecanoe 500 КБ (#9) | `[U]` | `[V]` (`-M`, по умолчанию 500K сжатых) | https://github.com/felt/tippecanoe |

Учтённые пропущенные факты: PostGIS 3.7.0; CARTO — с 2026-12-01 лимит 1M запросов/мес действует для всех ключей, есть Commercial Plus (50M за $1 500/мес); MapLibre — параллельно 6.x (6.22.0, ESM-only, без UMD) и 5.x (5.24.2), для новой разработки 6.x; свежие данные PeeringDB (окт. 2026): 1 329 IXP, 35 541 сеть (масштаб остаётся малым); GeoLite2 EULA — удаление старых БД в течение 30 дней и лимит 30 загрузок/сутки учесть в ETL. Не проверялось ни нами, ни проверяющим (остаются `[U]`/`[E]`): лимиты PeeringDB API, размеры `alternateNamesV2`, активность pg_tileserv/Tegola, Planetiler 0.10.1, дедупликация PMTiles, кредиты Stadia за vector tile, поведение line-слоёв MapLibre на globe.

### Оспоренные вердикты

Нет: у меня нет более сильных первичных доказательств, чем приведённые проверяющим.
