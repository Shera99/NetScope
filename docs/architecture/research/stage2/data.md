# Stage 2 — Data Engineer: потоки данных, нормализация, хранилища, история, оркестрация

Роль: `netscope-data-engineer`. Дата исследования: **2026-12-14**. Отчёт написан независимо (отчёты других ролей Stage 2 не читались).
Маркировка: `[V]` — подтверждено первоисточником; `[S]` — вторичный источник; `[U]` — не подтверждено; `[E]` — инженерная оценка/расчёт (допущения указаны).
Пометка `[V*]` — получено собственным измерением (HTTP-запрос к публичному API 2026-12-14), а не из документации.

---

## 1. Резюме

1. **Для MVP достаточно одной СУБД: PostgreSQL 18 + PostGIS 3.6.** Совокупный объём MVP-данных за 5 лет оценивается в 20-40 ГБ [E]. ClickHouse, TimescaleDB и графовая БД в MVP не нужны.
2. **Графовая БД не нужна.** Граф AS-уровня небольшой: ~78 тыс. AS в IPv4 DFZ и ~36 тыс. в IPv6 [V: APNIC, Jan 2026]. Рёбра хранятся в таблице `as_link`, а обход (valley-free path, customer cone, impact analysis) выполняется в графе в памяти backend (тысячи узлов, сотни тысяч рёбер — десятки-сотни МБ) [E]. Neo4j Community — GPLv3, один экземпляр, без кластера и онлайн-бэкапа [V]. Memgraph Community — BSL (source-available) [S]. Apache AGE (Apache-2.0, поддерживает PG 11-18) [V] — разумный запасной вариант, но выигрыша на этом объёме нет.
3. **ClickHouse откладываем на фазу «сырые BGP-обновления».** Сырые updates одного коллектора RIS (rrc00) — ~1.2-1.7 ГБ gz в сутки [E по V-выборке], весь RIS+RouteViews — порядка 10-30 ГБ gz/сутки [E]. Хранить их целиком не нужно: в MVP храним производные факты (интервалы «AS-link виден», «prefix→origin», «path epochs» для watchlist) и агрегаты. Порог перехода — раздел 5.4.
4. **TimescaleDB — не в MVP.** Компрессия, continuous aggregates, retention policy и job scheduler находятся под Tiger Data License (TSL), а не под Apache 2.0 [V]; для self-hosted использование бесплатно, но нельзя предлагать его как сервис [V]. Нативное секционирование PG + `pg_partman` (PG ≥ 14) закрывает потребность MVP [V].
5. **Главный риск проекта в части данных — лицензии, а не техника.** Ключевые блокеры для коммерческого продукта:
   - RIPEstat запрещает коммерческое использование и комбинирование данных в коммерческом продукте без письменного разрешения [V].
   - RIPE Atlas требует предварительного разрешения на коммерческое использование [V].
   - TeleGeography Submarine Cable Map: карты/URL/скриншоты — CC BY-SA 4.0 (с атрибуцией); доступ к базам и raw geocoded-данным — платная ежегодная лицензия, интерактивная карта не встраиваема [V]. Публичные JSON-эндпоинты `/api/v3/...` в продукте без лицензии не использовать. (Прежняя пометка «CC BY-NC-SA» первоисточником не подтверждена.)
   - **CAIDA AUA (критично):** лицензия на 1 год, только для некоммерческих исследований/образования, коммерческого **внутреннего тестирования и оценки** и нужд правительства США; любое иное коммерческое использование — отдельная лицензия UCSD Office of Innovation & Commercialization [V]. Слой CAIDA для коммерческого продукта: `commercial_use=blocked` до получения лицензии.
   - Правила PeeringDB (AUP) ограничивают передачу данных «оптом» и коммерческое применение; использование данных для таргетирования рекламы прямо запрещено [V].
   - GeoLite EULA — лицензия «для внутренних бизнес-целей» (разд. 3), раскрытие третьим лицам — только с письменного согласия MaxMind (6.1); для встраивания в коммерческий продукт существует платная Commercial GeoLite License [V].
   - RIS (сырые MRT и RIS Live) допускает коммерческое использование по умолчанию при атрибуции RIPE NCC (разрешение отзываемо) [V].
6. **Архитектурный вывод из лицензий:** базовый слой строить на сырых MRT/RIS Live + RouteViews (собственная обработка), а не на RIPEstat; PeeringDB, CAIDA, TeleGeography, GeoLite подключать как отключаемые слои с флагами лицензии на уровне `data_source` и фильтрацией выдачи API по лицензии.
7. **Нормализация держится на трёх ключах:** ASN (`bigint`), PeeringDB `net/org/ix/fac/ixlan` ID и внутренний суррогатный ID сущности + таблица `external_id`. Единого ключа «организация» между PeeringDB и CAIDA не существует; связываем через общий ASN с guardrail’ами и оценкой уверенности.
8. **Cable landing points → города → facilities** — это вероятностное сопоставление (GeoNames + расстояние + совпадение названий), результат — отношение «обслуживает метро» с confidence, а не факт физической связи.
9. **История:** временные интервалы (`valid_from/valid_to` либо `first_seen/last_seen`) вместо ежедневных полных снапшотов. Ежесуточное изменение PeeringDB — порядка 200-300 строк при ~250 тыс. строк всего [V* + E], так что SCD2 стоит копейки. Сырой дневной JSON-снапшот (~111 МБ) складываем в объектное хранилище как аудит-архив.
10. **Оркестрация MVP:** cron/APScheduler + идемпотентные CLI-задачи + таблица `ingest_run` (без очередей и без Airflow). Dagster (или Prefect) — когда появятся десятки партиционированных пайплайнов с регулярными backfill. Замечание: 13.07.2026 Prefect объявил о намерении купить Dagster Labs («agreed to acquire»; закрытие сделки в публичных формулировках не подтверждено) [S: https://dagster.io/blog/prefect-is-acquiring-dagster , https://www.businesswire.com/news/home/20260713065285/en/]; Dagster заявляет сохранение названия, open-source лицензии и roadmap — следить за roadmap.

---

## 2. Область и метод

**Исследовано:** PeeringDB, CAIDA (AS Relationships, AS-to-Organization, prefix2as, AS Rank, архив PeeringDB), RIPE RIS (MRT и RIS Live), RouteViews, RIPEstat, RIPE Atlas, Globalping, bgp.tools, GeoLite2 / DB-IP / IPinfo Lite, GeoNames, TeleGeography Submarine Cable Map; хранилища (PostgreSQL/PostGIS/ip4r, TimescaleDB, ClickHouse, Neo4j CE, Memgraph, Apache AGE); оркестраторы (cron/APScheduler, Dagster, Prefect, Airflow 3).

**Метод:** официальные страницы через WebFetch/WebSearch; документация библиотек через Context7 (PostgreSQL, ClickHouse, Dagster, Prefect, Airflow). Собственные измерения [V*]:
- Полная выгрузка PeeringDB API `depth=0` по 12 типам объектов (ровно 12 запросов с паузой ≥4 с, анонимно, один раз) — для подсчёта числа строк, размеров, покрытия координат и скорости изменений.
- Один запрос `netixlan?since=<30 дней>` — чтобы проверить поведение `since` и удалений.
- JSON-эндпоинты TeleGeography (`cable-geo.json`, `landing-point-geo.json`, `cable/synapse.json`) — для подсчёта кабелей и точек. Лицензионный текст на сайте не найден (см. 3.1.1).
- Размеры файлов RIS/RouteViews/CAIDA/GeoNames взяты со страниц индексов каталогов.

Сырые данные вне рабочих файлов не сохранялись; CAIDA/RIS/RouteViews архивы целиком не скачивались.

**Что проверить не удалось / ограничения (все связанные утверждения помечены `[U]`):**
- `routeviews.org/routeviews/index.php/collectors/` — 404; число коллекторов RouteViews взято с `archive.routeviews.org` (57 `/bgpdata`-каталогов на 2026-12-14 [V]), политика использования RouteViews на странице отсутствует — условия лицензии RouteViews `[U]`.
- `atlas.ripe.net/docs/apis/rate-limiting/` и страница «RIPE Atlas data policy» — 404; лимиты Atlas API `[U]`. Условия Atlas взяты из Service T&C [V].
- `ris.ripe.net/docs/ris-routecollectors/` — 404; точное число активных коллекторов RIS `[U]`.
- GitHub-страница `telegeography/www.submarinecablemap.com` — 404; первичный текст лицензии TeleGeography не найден, данные о CC BY-NC-SA — из вторичных источников `[S]`.
- Размеры `GeoLite2-City.mmdb` и CSV — на странице MaxMind не указаны `[U]`.
- Поддержка PostGIS 3.6.x в PG 19, TimescaleDB в PG 19, `ip4r` в PG 17+ — не подтверждена `[U]`.
- Число AS-links в CAIDA serial-2 не измерялось (файл не скачивался) — оценка `[E]`, к проверке при первой загрузке.
- Глобальные условия (ToS) Globalping на данные измерений — не найдены `[U]`.
- WebFetch отдаёт сжатое содержание через «малую модель»; цитаты условий лицензий — пересказ, перед использованием нужна юридическая вычитка полного текста.

---

## 3. Основная часть

### 3.1. Инвентаризация потоков данных

#### 3.1.1. Сводная таблица

| Источник | Что даёт | Формат | Размер снапшота | Объём в сутки | Частота обновления | Доставка | Инкрементальность |
|---|---|---|---|---|---|---|---|
| **PeeringDB** | org, net, ix, ixlan, ixpfx, netixlan, fac, netfac, ixfac, carrier, carrierfac, campus | REST JSON (`/api/<obj>?depth=0`) | **~111 МБ** JSON, 12 типов; 35 658 org, 36 155 net, 1 335 ix, 5 911 fac, 67 457 netixlan, 63 269 netfac, 2 671 ixpfx [V*] | Изменений ~200-300 строк/сутки (за 1 сутки: net 123, netixlan 108, netfac 25, org 21) [V*] | Постоянно (live DB) | API-ключ + `since=<epoch>`; локальный кэш peeringdb-py [V] | **Да:** `?since=` возвращает и удалённые (`status=deleted`: 694 из 3 454 в `netixlan` за 30 дней) [V*] |
| **CAIDA AS Relationships** (serial-1/serial-2) | p2c / p2p отношения (inferred), serial-2 + peering из BGP-communities и traceroute | текст `.as-rel2.txt.bz2` | **~2.0-2.2 МБ** bz2 (2026-12-01: 2.2 МБ) [V] | — | **Ежемесячно** (файл 1-го числа, публикуется ~5-го) [V] | HTTP каталог `publicdata.caida.org` (форма запроса + AUA) | Нет, полный снапшот |
| **CAIDA AS-to-Organization** | ASN → org_id (WHOIS), org name/country, `opaque_id`, `source` (RIR) | `.as-org2info.txt.gz` / `.jsonl.gz` | **3.9 МБ** txt.gz / 4.4 МБ jsonl.gz [V] | — | Страница каталога: ежеквартально [V]; фактически в каталоге файлы за 2026-11-01 и 2026-12-01 — **ежемесячно** [V] (расхождение страницы и каталога) | HTTP + AS Org API `api.data.caida.org/as2org/v1` | Нет |
| **CAIDA prefix2as** (routeviews-prefix2as) | prefix → origin AS (MOAS отсортированы по частоте) | TSV `.pfx2as.gz` | ~1.3 млн строк, ~6-10 МБ gz [E] | — | **Ежедневно**, один снапшот RV (медианный по размеру) [V] | HTTP; лог `pfx2as-creation.log` | Нет |
| **CAIDA AS Rank API** | rank, customer cone (ASNs/prefixes/addresses), degree, links с локациями | GraphQL / REST (`api.asrank.caida.org/v2`) | — | — | Ежемесячно (по историческим запросам dateStart/dateEnd) [V] | API | Нет; лимиты `[U]` |
| **CAIDA PeeringDB archive** | ежедневные снапшоты PeeringDB (JSON с 2018-03-11, SQLite ранее) | JSON | ≈ размер PeeringDB | — | Ежедневно, есть пропуски (2017, 2019) [V] | HTTP | Для backfill истории |
| **RIPE RIS MRT** | RIB-дампы (`bview`) и `updates` по коллекторам rrcNN | MRT (RFC 6396), gzip | rrc00 `bview`: **~400-430 МБ** gz [V] | rrc00: 3 × ~0.42 ГБ bview + 288 × `updates` (типично 4-6 МБ, выбросы 24 и 144 МБ) ≈ **1.2 + 1.2-1.7 ГБ** [E] | bview: **каждые 8 ч**; updates: **каждые 5 мин** [V] | HTTP `data.ris.ripe.net/rrcNN/YYYY.MM/` | Updates — инкрементальные потоки событий |
| **RouteViews MRT** | RIB и updates по 57 коллекторам (`/bgpdata`-каталоги, 2026-12-14) (`route-views2..8`, IXP-коллекторы) | MRT, bzip2 | route-views2 `rib`: **73-77 МБ** bz2 [V] | route-views2: 12 × ~75 МБ = **~0.9 ГБ** RIB + 96 × `updates` (0.7-14 МБ, типично 1-2 МБ, декабрьский максимум 14 МБ) ≈ 0.1-0.5 ГБ [V/E] | RIB: **каждые 2 ч**; updates: **каждые 15 мин** [V] | HTTP/rsync `archive.routeviews.org/<collector>/bgpdata/YYYY.MM/{RIBS,UPDATES}/` | Updates — инкрементальны |
| **RIS Live** | Живой поток BGP UPDATE/состояния пиров со всех коллекторов RIS | WebSocket JSON (`wss://ris-live.ripe.net/v1/ws/`); HTTP-stream JSON/SSE | — | Потоковый; числовые лимиты в документации не заданы [V]; при отставании клиента сервер шлёт ошибку и закрывает соединение [V]. Объём всего потока `[U]` | Секунды | WebSocket с фильтрами (`host`, `type`, `prefix` с `moreSpecific/lessSpecific`, `path`, `peer`); авторизации нет, рекомендуется `?client=<id>` [V] | Событийный поток |
| **RIPEstat Data API** | Обзорные «data calls» (routing-status, as-overview, prefix-overview, geoloc и т.д.) | JSON `stat.ripe.net/data/<endpoint>/data.json` | — | — | По-вызову (с кэшем) | HTTP; **8 одновременных запросов с IP**; >1000 запросов/сутки — регистрировать `sourceapp` [V: документация Data API https://stat.ripe.net/docs/02.data-api/, не T&C] | Нет |
| **RIPE Atlas** | Результаты ping/traceroute/DNS/HTTP от ~12 тыс. зондов + якорей | JSON (API + daily dumps `data-store.ripe.net/datasets/atlas-daily-dumps/`, bz2) | — | **Весь Atlas за один день 2024-02-21: ~1.3 млрд результатов, ~1.1 ТБ raw**; traceroute: anchoring 419 + built-in 51 + user-defined 60 ≈ **530 ГБ/сутки** [V: arXiv 2511.22474; порядок величины, не текущий объём 2026] | Реальное время (API/Streaming); dumps — суточные/часовые | API (ключ, кредиты `[U]`), dumps хранятся ~1 месяц (скользящее окно 30 дней) [V: RIPE Labs] | Нет |
| **Globalping** | ping, traceroute, mtr, dns, http с зондов по запросу | REST JSON | — | Лимиты: **250 тестов/ч на IP без ключа (до 50 зондов в запросе); 500/ч и до 500 зондов с бесплатным ключом**; сверх — кредиты [V: GitHub README] | По запросу | REST API | Нет |
| **bgp.tools** | `table.jsonl` (prefix→ASN, «Hits»), `asns.csv` (имена/классы), теги | text/JSONL/CSV, whois bulk | — | — | `table.*` обновляется ≥ каждые ~30 мин, не чаще (кэш ~2 ч); `asns.csv` — суточный кэш [V] | HTTP; **обязателен информативный User-Agent**; scraping HTML — бан [V] | Нет |
| **Hurricane Electric BGP Toolkit** | Web-инструмент | HTML | — | — | — | Официального API нет `[U]`; не использовать как источник (скрейпинг) | — |
| **MaxMind GeoLite** | IP → страна/город/ASN | `.mmdb` или CSV | Размеры `[U]` | — | Регулярно (периодичность на странице не указана) [V]; обязано обновлять и удалять старые версии **в течение 30 дней** [V] | Аккаунт + license key; **30 скачиваний/сутки** (HEAD не считается, превышение — 429; 1 000 lookups/сутки у веб-сервиса) [V: документация dev.maxmind.com, не EULA]; платная Commercial GeoLite License для коммерческого встраивания [V] | Нет |
| **DB-IP Lite** | IP → Country/City/ASN | MMDB, CSV | `[U]` | — | **Ежемесячно** [V] | HTTP; CC BY 4.0, ссылка на DB-IP [V] | Нет |
| **IPinfo Lite** | IP → ASN, страна, континент (без города) | API / файл | `[U]` | — | **Раз в 24 ч** [V] | API, без лимитов [V]; CC BY-SA 4.0, требуется атрибуция [V] | Нет |
| **GeoNames** | Населённые пункты, admin-иерархия, alt names | TSV (zip) | `allCountries.zip` **403 МБ**; `cities500` 13 МБ (~185 тыс. записей), `cities1000` 11 МБ (~130 тыс.), `cities5000` 5.5 МБ (~50 тыс.), `cities15000` 3.2 МБ (~25 тыс.); `alternateNamesV2` 196 МБ; `hierarchy` 2.0 МБ [V] | `modifications-<date>.txt` ~10 КБ/сутки [V] | **Ежедневно** [V] | HTTP `download.geonames.org/export/dump/` | **Да:** `modifications-*`, `deletes-*`, `alternateNames*` [V]; CC BY 4.0 [V] |
| **TeleGeography Submarine Cable Map** | Кабели (линии), landing points (точки), длина, владельцы, RFS | JSON (`/api/v3/cable/cable-geo.json`, `landing-point/landing-point-geo.json`, `cable/<id>.json`) | `cable-geo.json` **~756 КБ**: 736 line-features для **715 уникальных кабелей**; **1 930 landing points** [V*] | — | Нерегулярно `[U]` | HTTP (публичный JSON; публичность эндпоинта не даёт права использовать данные в продукте — нужна лицензия [V]) | Нет |
| **OpenStreetMap (telecom=\*, OpenInfraMap)** | Наземные ВОЛС/кабели частично | PBF/Overpass | Планет-файл десятки ГБ `[U]` | — | Ежеминутно/ежедневно | ODbL | Диффы |

Примечание по CAIDA as-org2info: README каталога фиксирует известный дефект выпусков 20260701 и 20260801 — «все LACNIC ASN отображены на `@del-<asn>`, потому что в сборке отсутствовал WHOIS-дамп LACNIC» [V]. Это прямой аргумент за проверки качества из раздела 7.

Дополнительно по PeeringDB (измерено [V*]): `ix`↔`ixlan` 1:1 (1 335 / 1 335); `ixpfx` 2 671 — префиксы peering-LAN, пригодные для определения «IP-хоп принадлежит IXP»; `netixlan.ipaddr4/ipaddr6` даёт связку «IP на LAN IXP → ASN» (критично для разметки traceroute); у `fac` координаты заполнены у **5 306 из 5 911 (89.8 %)**; `net.info_prefixes4/6`, `info_scope`, `info_type` — самоописания, не измерения.

#### 3.1.2. Правила использования источников (лицензии → архитектурные ограничения)

| Источник | Что сказано | Следствие для NetScope |
|---|---|---|
| RIS (MRT, RIS Live) | Коммерческое использование «по умолчанию» при: принятии ToS RIPE NCC, логотипе RIPE NCC, ссылке на `ripe.net/ris`, boilerplate-описании RIS; разрешение отзываемо [V] | Базовый слой BGP. Закладываем блок атрибуции в UI; риск отзыва → хранить derived-факты так, чтобы пересоздать из RouteViews |
| RouteViews | Страница архива не содержит текста политики; контакт `help@routeviews.org` [V]; условия лицензии `[U]` | Запросить письменное подтверждение условий |
| RIPEstat | Коммерческое использование запрещено без письменного разрешения; запрещены перепаковка/редистрибуция данных; комбинирование данных с другими источниками в коммерческом продукте требует разрешения; публикуя результаты — упомянуть RIPE NCC [V] | **Не строить ядро на RIPEstat.** Допустим как «внешняя справка» при наличии разрешения или в некоммерческом режиме |
| RIPE Atlas | «Any commercial use of the RIPE Atlas Data is subject to prior permission by the RIPE NCC» (T&C 4.5) [V]; сервис предназначен для исследований/мониторинга/отладки [V] | Для коммерческого продукта нужно письменное разрешение; в MVP — Globalping/собственные измерения как основной путь |
| PeeringDB | AUP: полные выгрузки — для «Internet operational issues»; «compiling marketing lists, demographic mapping, or any other commercial application» в это не входит; данные нельзя передавать оптом третьим лицам без одобрения PeeringDB; «any use of this material to target advertising or similar activities is explicitly forbidden» [V]; кэширование через peeringdb-py поощряется [V] | Не публиковать bulk-эндпоинты PeeringDB-данных; показывать данные по объектам; согласовать модель использования письменно (open question) |
| CAIDA (AS rel., as-org, prefix2as, PeeringDB archive) | AUA (https://www.caida.org/about/legal/aua/): ограниченная, непередаваемая лицензия **на 1 год** «solely for» некоммерческих исследований, некоммерческого образования, **коммерческого внутреннего тестирования и оценки** данных или нужд правительства США; иных лицензий нет. Данные — только внутри организации; по окончании — удалить копии; цитирование, отчёт о публикациях и сводка раз в 6 мес. Интеллектуальная собственность, созданная для коммерческого использования на данных CAIDA, по умолчанию совместная собственность UCSD/CAIDA и пользователя; иное коммерческое использование — лицензия UC San Diego Office of Innovation & Commercialization [V, перепроверено 2026-12-14] | **`commercial_use=blocked`** для слоёв CAIDA (as-rel, as-org, prefix2as, AS Rank, PeeringDB-archive) в публичном коммерческом продукте до получения лицензии UCSD; в MVP допустимо только как внутренняя оценка/тестирование. Нужен механизм purge (срок 1 год, удаление копий). Не раздавать «сырой» датасет; запросить лицензию (`topology-info@caida.org`, UCSD OIC). Заменители: собственный вывод отношений из MRT, prefix→origin из RIS/RV (без prefix2as), имена из PeeringDB/bgp.tools |
| TeleGeography | Карты, URL и скриншоты — CC BY-SA 4.0 (с атрибуцией TeleGeography); базы под ними — только платным подписчикам; сырые geocoded-данные — отдельная ежегодная лицензия; интерактивная карта не встраиваема [V: https://www2.telegeography.com/cite-telegeography-map , https://www2.telegeography.com/license-geocoded-map-data]. Тег «CC BY-NC-SA» из вторичных источников первоисточником не подтверждён [U] | Использовать JSON `/api/v3/...` в коммерческом продукте только после лицензии; в MVP — флаг `commercial_use=by_permission`; геометрию не перераспространять |
| MaxMind GeoLite | EULA: sec. 3 — «internal business purposes»; sec. 6.1 — раскрытие третьим лицам только с уведомления и письменного согласия MaxMind; sec. 6.3 — удалить старые версии в течение 30 дней после обновления. Из документации (не EULA): City «не рекомендуется для коммерческого использования»; существует платная Commercial GeoLite License [V] | Для публичного UI геолокации IP — предпочесть DB-IP Lite (CC BY 4.0) или IPinfo Lite (CC BY-SA 4.0; только страна/ASN) |
| bgp.tools | Бесплатные эндпоинты без SLA; при публичном/коммерческом использовании — ссылка на bgp.tools; платное Customer API [V] | Допустим как вспомогательный источник имён/классов ASN с кэшем |
| GeoNames | CC BY 4.0, данные «as is» [V] | Безопасный источник городов; атрибуция |

### 3.2. Объёмы: расчёты и допущения [E]

| Показатель | Допущение / формула | Результат |
|---|---|---|
| Текущий размер PeeringDB в БД | 111 МБ JSON → в PG ~1.3-2× с индексами (без нормализации полей `notes/social_media`) | ~150-250 МБ |
| Суточные изменения PeeringDB | `net` 123 + `netixlan` 108 + `netfac` 25 + `org` 21 ≈ 280 строк по 1 сутки; за 7 суток 1 416 (≈200/сутки) [V*] | 200-300 строк/сутки; ~0.3 МБ/сутки в SCD2 |
| Дневной JSON-снапшот PeeringDB в архиве | ~111 МБ raw; JSON gzip обычно 8-10× [E допущение] | ~11-14 МБ/сутки → **4-5 ГБ/год** |
| Префиксы (IPv4+IPv6) в DFZ | 1.05 млн + 0.24 млн (Jan 2026) [V: APNIC] | ~1.3 млн |
| `prefix_origin` — история в интервальной модели | Базовое состояние 1.3 млн строк + ~3-8 тыс. изменений/сутки (новые/ушедшие префиксы, смена origin) [E] | ~1.3 млн + 1.1-2.9 млн/год |
| `as_link` (логические связи) | AS-links CAIDA serial-2: оценка 0.5-0.7 млн [E, `[U]` — проверить при первой загрузке]; суточные изменения 1-3 тыс. | ~0.6 млн + ~0.4-1.1 млн/год |
| rrc00 updates, объём | 288 файлов × 4-6 МБ типично [V] | 1.2-1.7 ГБ gz/сутки |
| Число BGP-сообщений на rrc00 | 5 МБ gz ≈ 25-40 МБ распакованного MRT при ~100-150 Б/сообщение → ~200-350 тыс. сообщений/файл → ~60-100 млн/сутки [E, допущения: коэффициент gzip 5-8×] | 60-100 млн/сутки на коллектор |
| Весь RIS + RouteViews, updates | ~20-25 коллекторов RIS (`[U]`) и ~55 RV; неодинаковые по размеру; грубо в 8-15 раз больше rrc00 | **0.3-1 млрд сообщений/сутки; 10-30 ГБ gz/сутки** [E] |
| Хранение сырых updates в колоночной БД | ~10-20 Б/строка после сжатия в ClickHouse [E] | 5-20 ГБ/сутки → 2-7 ТБ/год при полном архиве |
| Traceroute по запросу пользователей | 1-10 тыс. запросов/сутки × 15 хопов × ~0.3 КБ JSONB ≈ 5 КБ/запрос | 5-50 МБ/сутки → 2-18 ГБ/год до downsampling |

### 3.3. Нормализация и связывание

#### 3.3.1. Ключи и идентификаторы

| Сущность | Внутренний ключ | Внешние ключи (источник) | Примечание |
|---|---|---|---|
| AS | `asn bigint` (4-байтовые ASN не помещаются в `integer`) | PeeringDB `net.asn` (уникален среди активных net), CAIDA `aut`, RIS/RV origin | Фильтровать reserved/private ASN (AS_TRANS 23456, 64512-65534, 4200000000-4294967294 и др.) из «публичных» таблиц — [E] список уточнить по IANA |
| Организация | `org_id bigint` (surrogate) | PeeringDB `org.id`; CAIDA `org_id` (WHOIS handle либо синтетические, в т.ч. `@del-<asn>`), `opaque_id`; RIR-источник `source` | **Общего ключа нет.** Связь PDB↔CAIDA — через ASN: PDB `net.org_id`→org, CAIDA `aut→org_id` |
| Сеть PeeringDB | `pdb_net_id` | `net.id`, `net.asn`, `net.irr_as_set`, `info_prefixes4/6` | Атрибуты «самодекларированные» |
| IXP | `ixp_id` | `ix.id`, `ixlan.id` (1:1 сейчас), `ixpfx.prefix`, RS ASN `ixlan.rs_asn` | `ixpfx` → IP-пространство peering LAN |
| Присутствие на IXP | `ixp_membership_id` | `netixlan.id`, `net_id`, `ix_id`, `ixlan_id`, `asn`, `ipaddr4/6`, `speed`, `is_rs_peer`, `operational` | Статус `deleted/not-operational` учитывать [V*] |
| Facility | `facility_id` | `fac.id`, `org_id`, `campus_id`, `latitude/longitude`, `clli`, `city/country/state` | 89.8 % с координатами [V*] |
| Присутствие в facility | `as_presence_id` | `netfac.id`, `net_id`, `fac_id`, `local_asn` | Декларативное присутствие, а не измерение |
| Кабель | `cable_id` | TeleGeography `id` (slug, напр. `synapse`), `feature_id` (`synapse-0` — сегменты) | Slug стабилен `[U]` |
| Landing point | `landing_point_id` | slug (напр. `belm-brazil`), название «City, [State,] Country», `is_tbd` | Страна — в `cable/<id>.json` (`country`); в geo-JSON — только `name` и точка [V*] |
| Населённый пункт | `place_id` | GeoNames `geonameid`, `feature code`, `admin1-4`, `population`, `timezone` | Опорная гео-иерархия |
| Префикс | `prefix cidr` (PK) | prefix2as, RIS/RV | Тип `cidr`/`inet` |

#### 3.3.2. Связывание организаций (PeeringDB org ↔ CAIDA org)

Алгоритм (псевдокод):

```
for each ASN in union(PDB.net.asn, CAIDA.aut, observed_origin_ASNs):
    pdb_org  = PDB.net[asn].org_id            # самодекларированная принадлежность
    caida_org = CAIDA.as2org[asn].org_id      # из WHOIS/RIR (источник «авторитетный», но с лагом)
    link(pdb_org, caida_org, evidence=asn)
cluster = connected_components(links)
guardrails:
   - cluster с > N (E: 50) ASN или > 5 org одной стороны -> ручная проверка (корпорации-гиганты, холдинги)
   - несовпадение country (PDB org.country vs CAIDA org.country) -> confidence↓
   - @del-<asn> (нет WHOIS записи) -> «неизвестная org», в кластеры не склеивать
   - имя: нормализация (casefold, unaccent, удаление legal-suffixes) + trigram similarity как вспомогательный признак, не как основной
canonical_organization = кластер; атрибуты — через claim-таблицу (см. 3.3.5)
```

Правило приоритета для **названия** организации: CAIDA/RIR (если `source` ≠ `@del`) → PeeringDB (`name_long`/`aka`) → bgp.tools `asns.csv` (только для UI-имени) [E]. Для **присутствия/политик** (peering policy, `info_type`, `info_scope`) приоритет у PeeringDB (самоописание). Для **отношений между AS** — CAIDA serial-2 (inferred) плюс собственные наблюдения из MRT; для **origin префикса** — собственные наблюдения RIS/RV (мульти-коллекторное подтверждение), prefix2as — как сверка.

#### 3.3.3. Сопоставление landing points → города → facilities

Исходные факты [V*]: 1 930 точек landing points с координатами и названием вида «Conil de la Frontera, Spain» (slug `conil-de-la-frontera-spain`); у части `is_tbd=true`; страна доступна в детальном JSON кабеля. Facilities PeeringDB: 5 911 записей, 605 без координат.

Двухшаговая схема (псевдокод):

```
Шаг 1. landing_point -> place (GeoNames)
  parse name -> (city, [admin], country)             # по последней запятой, справочник стран ISO/GeoNames countryInfo
  candidates = GeoNames cities500/1000 where country_code = c
               AND (asciiname ~ trigram_sim(city) >= 0.6 OR city IN alternatenames)
  score = 0.5*name_sim + 0.4*dist_score(point, candidate, scale=25 km) + 0.1*pop_prior
  accept if score >= 0.75 (confidence=score); 0.5..0.75 -> status='review'; <0.5 -> 'unmatched'
  fallback: nearest PPL* within 30 km of the point (confidence ≤ 0.5)

Шаг 2. place -> facilities / IXP
  facilities in same country AND ST_DWithin(fac.geog, lp.geog, 50 km) -> relation 'metro_proximity' (НЕ 'connected_to')
  дополнительно: ixp.city = place -> 'ix_in_metro'
```

Принципы: (1) результат — отношение «обслуживает метро» с `confidence`, а не утверждение, что кабель физически подключён к конкретному ЦОД; (2) координаты landing point — приближённые (береговая точка), поэтому радиус допускает 25-50 км; (3) каждая связь хранит метод (`name_match`, `geo_proximity`, `manual`) и оценку; (4) ручные оверрайды (таблица `manual_override`) имеют наивысший приоритет и переживают переобработку.

Для 605 фасилити без координат: геокодирование по `(city, state, country)` через GeoNames (confidence ≤ 0.6), иначе центроид страны с `precision='country'` и confidence ≤ 0.2. Две записи без города не геокодируются [V*].

#### 3.3.4. Дедупликация и конфликты источников

| Случай | Признак дубля/конфликта | Решение |
|---|---|---|
| Один ЦОД как разные facilities (PeeringDB campus, разные имена) | `campus_id` совпадает, либо ≤150 м и совпадающие org/адрес | Не сливать автоматически; кластер `campus`/`site` с `confidence`; сохранять оба PDB ID |
| Один город под разными названиями | GeoNames `alternatenames` | Канонический `place_id` = GeoNames; алиасы — в `place_alias` |
| Одинаковый landing point под разными slug (напр. при реструктуризации) | Расстояние < 5 км + совпадение нормализованного названия | `landing_point.canonical_id`; алиасы в `external_id` |
| Координаты facility в PDB vs геокодирование GeoNames | Расхождение > 50 км | Флаг `conflict`, приоритет координат PDB (self-declared, точные), но `confidence` ↓, в UI — предупреждение |
| Origin префикса: RIS ≠ RouteViews | Разные origin по коллекторам (MOAS, hijack, ошибка) | Хранить все пары `(prefix, origin)` с `seen_by_collectors`, `seen_by_peers`; «основной origin» — по числу независимых наблюдателей |
| PeeringDB присутствие ≠ реальная BGP-наблюдаемость | AS в `netixlan`, но нет пиринга в BGP | Это не конфликт: разные слои (декларация vs наблюдение), `source_layer` в таблицах |
| Отношение AS (CAIDA) ≠ наблюдаемое в BGP | Связь есть в MRT, нет в CAIDA (или наоборот) | Хранить `rel_type`, `rel_source`; в UI различать «inferred relationship» и «observed adjacency» |
| Сторонние локации IP (GeoLite vs DB-IP) | Расхождение городов | Не использовать как фактическую локацию маршрутизатора: IP-геолокация инфраструктурных адресов неточна [E]; применять только для эндпоинтов на уровне страны (confidence ≤ 0.4) |

#### 3.3.5. Модель provenance и confidence

Требования: атрибуция в UI, соответствие лицензиям, Confidence Score (согласуется с ролью аналитика/архитектора).

**Уровни:**
1. **`data_source`** — справочник источников: `source_id`, `name`, `url`, `license_spdx/text_url`, `commercial_use` (`allowed/by_permission/forbidden/unknown`), `redistribution` (то же), `attribution_text`, `local_storage_allowed`, `refresh_expected`, `reliability_prior` (0-1).
2. **`ingest_run`** — одна загрузка: `run_id`, `source_id`, `partition_key` (дата/эпоха файла), `fetched_at`, `source_version/etag/sha256`, `row_counts jsonb`, `status`, `code_version`.
3. **Строчная провенанс** в каждой фактовой таблице: `source_id`, `first_run_id`, `last_run_id`, `observed_first`, `observed_last`, `confidence real`, `confidence_basis jsonb` (метод, число независимых подтверждений, точность геометрии).
4. **`entity_claim`** (EAV для конфликтующих атрибутов): `(entity_type, entity_id, attribute, value jsonb, source_id, run_id, valid_from, valid_to, confidence)`. «Золотая запись» строится представлением/материализацией по правилам приоритета (3.3.2/3.3.4). Хранить только там, где реально бывают конфликты (имя, координаты, страна, тип сети), а не для всех полей.

**Эскиз формулы Confidence Score [E]** (веса — стартовые, калибровать на эталонах; конкретную шкалу и UI-семантику определяют роли аналитика/архитектора):

```
confidence = clamp01( reliability_prior(source)
                    × method_factor        # measured=1.0, observed(BGP)=0.95, declared=0.7, inferred=0.6, geocoded=0.5, ip_geoloc=0.3
                    × freshness(age; half_life per source)
                    × corroboration        # 1 + 0.15*min(k-1,3), k = число независимых источников/коллекторов
                    × geometry_precision ) # exact=1.0, city=0.8, country=0.4
```

Три «маршрута» из доменного правила не смешиваем: BGP-пути (`bgp_*`), traceroute (`traceroute_*`) и физические реконструкции (`cable_*`, `landing_point_place`) живут в разных таблицах с разными `evidence_type`.

### 3.4. Хранилища по классам данных

#### 3.4.1. Матрица «класс данных → хранилище»

| Класс данных | MVP | Структуры/индексы | Когда пересматривать |
|---|---|---|---|
| **Геообъекты** (facility, IXP, place, cable, landing point) | PostgreSQL 18 + PostGIS 3.6 (`geometry(Point/MultiLineString,4326)`, `geography` для расстояний) | GiST по геометрии; `pg_trgm` по названиям; упрощённые геометрии кабелей хранятся отдельно (для тайлов) | Нет (десятки тысяч объектов) |
| **AS и IP-префиксы** | PostgreSQL | `asn bigint` PK; `prefix cidr` с **GiST `inet_ops`** (или SP-GiST `inet_ops`); longest-prefix match: `WHERE prefix >>= $ip ORDER BY masklen(prefix) DESC LIMIT 1` | Если нужен быстрый LPM на сотни тысяч IP/с → in-memory radix-trie в backend |
| **BGP relationships (логические связи AS)** | PostgreSQL `as_link` (интервальная таблица) + **граф в памяти backend** | `(asn_a, asn_b)` канонически упорядоченная пара; btree по каждому ASN; `daterange` + exclusion constraint | Граф >10 млн рёбер по многим срезам времени |
| **Network connections** (логические + IXP + кабельные) | PostgreSQL: отдельные типизированные таблицы + SQL VIEW `network_connection` (union) | Индексы по концам | — |
| **История** | PostgreSQL: интервальные таблицы (SCD2) + секционированные события | `btree_gist` для exclusion по периодам; BRIN по времени для событий | См. 5.4 |
| **Измерения (measurements)** | PostgreSQL, секции по месяцу | BRIN/btree по `(target, started_at)` | Объём > ~300-500 ГБ/год |
| **Результаты маршрутов** (traceroute hops, кэш вычисленных маршрутов) | PostgreSQL (`jsonb` + нормализованные хопы), кэш — на стороне backend/Redis (решает backend) | Секции по месяцу, TTL-очистка | — |
| **Сырые BGP updates** | **Не хранить в MVP**; watchlist-события (≤90 дней) — секционированная таблица PG | BRIN | **ClickHouse**, см. 5.4 |

Фрагмент DDL (эскиз):

```sql
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE ip_prefix (
  prefix     cidr PRIMARY KEY,
  family     smallint GENERATED ALWAYS AS (family(prefix)) STORED
);
CREATE INDEX ip_prefix_gist ON ip_prefix USING gist (prefix inet_ops);   -- inet_ops не является default для inet/cidr ни в одной версии (в т.ч. PG 19) — указывать явно [V]

CREATE TABLE prefix_origin (
  prefix        cidr   NOT NULL,
  origin_asn    bigint NOT NULL,
  valid         daterange NOT NULL,            -- интервал наблюдений (день)
  seen_collectors smallint, seen_peers int,
  source_id smallint NOT NULL, first_run_id bigint, last_run_id bigint,
  confidence real,
  EXCLUDE USING gist (prefix inet_ops WITH =, origin_asn WITH =, valid WITH &&)
);

CREATE TABLE as_link (
  asn_a bigint NOT NULL, asn_b bigint NOT NULL, CHECK (asn_a < asn_b),
  rel_type text NOT NULL,                      -- p2c_a_to_b / p2c_b_to_a / p2p / s2s / unknown
  rel_source text NOT NULL,                    -- caida_serial2 | bgp_observed
  valid daterange NOT NULL,
  n_collectors smallint, source_id smallint NOT NULL, confidence real,
  EXCLUDE USING gist (asn_a WITH =, asn_b WITH =, rel_source WITH =, valid WITH &&)
);
```

#### 3.4.2. Подтверждённые факты по технологиям

| Технология | Факты | Вывод |
|---|---|---|
| **PostgreSQL** | Поддерживаются 19 (19.0), **18 (18.7, EOL 2030-11-14)**, 17, 16, 15 [V]. `inet_ops` для GiST/SP-GiST поддерживает `<<, <<=, >>, >>=, &&` и др.; для GiST не является классом по умолчанию для `inet/cidr` **ни в одной версии, включая PG 19** — указывается явно [V: https://www.postgresql.org/docs/19/gist.html]. В PG 19 изменены default-опклассы `inet/cidr` в расширении `btree_gist` (сломанные классы заменены, `pg_upgrade` блокирует кластеры с такими индексами) [V: release-19] — индексы `btree_gist` по `inet/cidr` не создавать (допустим `btree_gist` для bigint/daterange в EXCLUDE) | Выбрать **PG 18** (LTS-горизонт до 2030); `inet`/`cidr` + GiST `inet_ops` без сторонних расширений |
| **PostGIS** | 3.6.0 (2025-09-02) поддерживает PG 12-18; 3.6.1 требует PG 12-18 [S]. Поддержка PG 19 `[U]` | PG 18 + PostGIS 3.6.x; миграцию на PG 19 планировать после подтверждения совместимости |
| **ip4r** | Типы ip4/ip6/ip4r/ip6r/iprange, GiST для `>>=, <<=, &&`; лицензия как PostgreSQL; последняя версия в changelog 2.4.2 (PG 16) [V]; поддержка PG 17/18 `[U]` | **Не брать:** встроенные `cidr/inet` + GiST `inet_ops` достаточны для ~1.3 млн префиксов; ip4r оправдан только при профилировании [E] |
| **TimescaleDB** | Apache-2.0: hypertables, `time_bucket`, `first/last` и т.п. TSL (Tiger Data License): columnstore/compression, continuous aggregates, retention policy, jobs, `time_bucket_gapfill`; TSL бесплатна для self-hosted, но **нельзя продавать Community Edition как сервис** [V]. Продукт ребрендирован в TigerData [S]; поддержка PG 19 `[U]` | Не нужен в MVP; если возьмём — только self-hosted и с юридической проверкой формулировки «сервис»; на managed-PG облаках обычно доступна лишь Apache-редакция `[U]` |
| **pg_partman** | Требует PG ≥ 14; только нативное декларативное секционирование; управление временными/числовыми партициями, retention, фоновый worker [V] | Достаточен для лент событий/измерений |
| **ClickHouse** | Apache-2.0; релиз 26.9 (сентябрь 2026), ежемесячные релизы; TTL с `DELETE`; для TTL рекомендуется партиционировать по тому же полю времени, чтобы сбрасывать партиции целиком; обновления эмулируются через `ReplacingMergeTree` [V: Context7 / GitHub] | Лучший кандидат для сырых событий; в MVP — нет |
| **Neo4j Community** | GPLv3 (страница введения показывает GPLv3 без привязки к редакции; прямой источник — LICENSE/neo4j.com/licensing, проверить при выборе) [S]; Enterprise добавляет кластеризацию и онлайн-бэкап; CE — единичные инстансы [V]; в `licensing` Neo4j CE значится среди «developer offerings… generally for free and internal, non-production use» (формулировка страницы), точные пределы — по тексту лицензий [V] | Не использовать: GPLv3 + отсутствие HA без причин |
| **Memgraph** | Community — BSL (source-available), Enterprise — MEL; релиз 3.11.0 (2026-06-17) [S] | Не использовать в MVP: лицензия не OSI, in-memory мощностью дублирует граф backend |
| **Apache AGE** | Apache-2.0; поддерживает PG 11-18; openCypher; индексы по свойствам; версия 1.8.0 по бейджу [V] | Запасной путь, если появятся Cypher-запросы; для MVP — избыточен |

#### 3.4.3. Нужна ли графовая БД?

**Нет — в MVP и, вероятно, в v1.** Обоснование [E]:
- **Размер:** ~78 тыс. узлов, порядка 0.5-0.7 млн рёбер (проверить) — граф целиком в памяти (десятки-сотни МБ в `rustworkx`/`igraph`/`networkx` или в Rust/Go-структурах).
- **Типы запросов NetScope:** (а) кратчайший/valley-free путь между A и B (в памяти — миллисекунды); (б) customer cone (обход p2c-подграфа — в памяти; можно предрасчитать, CAIDA AS Rank тоже даёт cone [V]); (в) impact analysis — исключить узел/ребро и пересчитать достижимость (BFS с состоянием «фаза пути»); (г) общие узлы/участки у нескольких маршрутов — пересечения массивов ASN. Всё это — алгоритмы над целым графом, а не «глубокие запросы по свойствам».
- **Постоянное хранение графа** уже решено таблицей `as_link` + интервалы; рекурсивные CTE в PG покрывают ad-hoc запросы (k ≤ 3 hops).
- **Лишняя инфраструктура:** отдельный сервис, синхронизация, лицензии.

**Триггеры пересмотра:** (1) нужны интерактивные запросы по графам разных дат одновременно (>10 млн рёбер суммарно); (2) появятся мультислойные пути «логика+физика» с миллионами узлов (кабельная модель на уровне оптических сегментов); (3) в памяти backend граф не умещается в бюджет RAM; тогда сначала Apache AGE (остаётся в PG), потом отдельная БД.

### 3.5. Нужен ли ClickHouse в MVP

**Нет.** Пока хранится только производные факты и watchlist-события, партиционированный PostgreSQL справляется. Порог перехода [E] — выполнение **любого** условия:

| Критерий | Порог |
|---|---|
| Хранение неагрегированных BGP-событий более чем с 1-2 коллекторов | > ~10⁹ строк/месяц |
| Размер одной таблицы событий (горячий слой) | > ~300-500 ГБ или > ~2×10⁹ строк |
| Устойчивый приём событий при онлайн-запросах | > ~20 тыс. строк/с |
| Аналитические запросы по событиям | p95 > 2 с после секционирования, BRIN и rollup-таблиц |
| Стоимость хранения PG против колоночного | Разница ≥ 5× при ожидаемом сроке хранения > 1 года |
| Нужны долгие окна (годы) со сканированием | Да |

Схема гибрида после перехода: PostgreSQL остаётся источником истины для сущностей; ClickHouse — append-only события (`MergeTree`, `PARTITION BY toYYYYMM(ts)`, `TTL ts + INTERVAL N MONTH DELETE`) и агрегаты; загрузка из пайплайна напрямую, без CDC.

### 3.6. История

#### 3.6.1. Модели

| Класс | Модель | Реализация |
|---|---|---|
| PeeringDB (org/net/ix/fac/…), CAIDA org | **SCD Type 2** по бизнес-ключу (`net.id`, `fac.id`, …): строка = версия атрибутов; `valid_from/valid_to` (timestamptz) + хэш содержимого (`row_hash`) | Инкремент `?since=` (измененные и удалённые); при `status=deleted` закрыть версию; раз в неделю — полная сверка (снапшот vs состояние) для ловли пропусков |
| Связи (netixlan, netfac, as_link, prefix_origin) | **Интервалы присутствия** (`daterange`): факт «связь существует с D1 по D2»; новые наблюдения продлевают интервал | Ежедневный снапшот → diff → open/close в одной транзакции |
| BGP updates | **События** (append-only) | Только watchlist; секции по месяцу; сжатие в «path epochs» |
| Маршруты A→B по времени | **Path epochs**: `(vantage_peer, prefix, path_id, first_seen, last_seen)` | Меняется редко; хранит историю дешево |
| Агрегаты | Суточные/часовые счётчики по ASN/префиксу (число анонсов, withdrawal, новых origin) | Секции; downsampling |
| Измерения | Raw 90 дней → сводка (RTT min/med/max, AS-path, число хопов) навсегда | Задача очистки |

**Bitemporal?** Полная битемпоральность не нужна. Достаточно *valid time* (по наблюдениям источника) + *transaction time* в виде `first_run_id/last_run_id` (какой запуск ингеста увидел изменение). Это даёт воспроизводимость и «что мы знали на дату X» через `ingest_run.fetched_at` без дорогих двух осей во всех таблицах [E].

**Снапшот или diff?** Рекомендация: **diff в БД + сырые снапшоты в объектном хранилище** (раз в сутки gzip-JSON PeeringDB ~11-14 МБ [E]). Это даёт аудит и возможность перезапустить SCD2 с нуля. Для истории до запуска проекта — backfill из архива CAIDA PeeringDB (JSON с 2018-03-11, есть пропуски) [V] при условии соблюдения AUA CAIDA (**архив CAIDA — не для коммерческого использования без лицензии UCSD; срок лицензии 1 год, по окончании удалить копии**; для коммерческого продукта история PeeringDB строится только из собственных снапшотов с даты старта).

#### 3.6.2. Retention и downsampling

| Данные | Hot (PG) | Далее | Вечно |
|---|---|---|---|
| Сырые MRT-файлы | 7-14 суток кэш обработанных (≈5-15 ГБ при 1-3 коллекторах) [E] | Удалять; архивы RIS/RV остаются у источников → backfill повторной загрузкой | Нет |
| Снапшоты PeeringDB/CAIDA | — | Объектное хранилище, 4-5 ГБ/год [E] | Да (дёшево) |
| SCD2/интервалы (org, net, fac, as_link, prefix_origin) | Все | — | Да |
| Watchlist-события BGP | 90 суток | Свёртка в path epochs/агрегаты | Epochs: да |
| Суточные агрегаты по ASN | 5 лет | — | Да |
| Часовые агрегаты | 30 суток | Свёртка в суточные | Нет |
| Сырые traceroute | 90 суток | Сводка (AS-path, RTT, hops count) | Сводка: да |
| Кэш вычисленных маршрутов | TTL часы/сутки | — | Нет |

#### 3.6.3. Объём за 1/3/5 лет [E]

Допущения: см. 3.2. Столбцы — прирост размера в PostgreSQL (данные + индексы) на конец периода.

| Класс | 1 год | 3 года | 5 лет | Комментарий |
|---|---|---|---|---|
| Справочники + гео (PDB текущий, CAIDA org, GeoNames ≥500, кабели) | 0.5 ГБ | 0.6 ГБ | 0.7 ГБ | практически статичны |
| PeeringDB SCD2 | 0.2 ГБ | 0.6 ГБ | 1.0 ГБ | ≈250 строк/сутки × ~1 КБ + индексы |
| `as_link` история | 0.3 ГБ | 0.7 ГБ | 1.1 ГБ | ≈0.6 млн + 0.4-1.1 млн/год × ~120 Б |
| `prefix_origin` история | 0.6 ГБ | 1.5 ГБ | 2.5 ГБ | 1.3 млн + 1.1-2.9 млн/год × ~150 Б |
| Path epochs (watchlist) | 0.2 ГБ | 0.6 ГБ | 1.0 ГБ | допущение: 10 тыс. префиксов × ~100 пиров, 3-5 смен/год |
| Суточные агрегаты по ASN | 1.1 ГБ | 3.3 ГБ | 5.7 ГБ | 78 тыс. ASN × 365 × ~40 Б |
| Watchlist-события (90 дней) | 5-10 ГБ | 5-10 ГБ | 5-10 ГБ | плато из-за retention |
| Измерения/traceroute (после downsampling) | 2-6 ГБ | 5-15 ГБ | 8-25 ГБ | сильно зависит от трафика пользователей |
| **Итого PG** | **~10-20 ГБ** | **~18-35 ГБ** | **~25-45 ГБ** | комфортно на одном узле |
| Объектное хранилище (дневные снапшоты) | 5 ГБ | 15 ГБ | 25 ГБ | gz JSON/MRT-выдержки |
| *Если хранить сырые BGP updates (все RIS+RV) в ClickHouse* | 2-7 ТБ | 6-20 ТБ | 10-35 ТБ | не рекомендуется в MVP |

### 3.7. Оркестрация

#### 3.7.1. Сравнение

| Критерий | cron / APScheduler + CLI | Prefect 3 | Dagster | Airflow 3 |
|---|---|---|---|---|
| Процессы для минимальной установки | 1 (worker) | server + БД (PG ≥14.9 для multi-server; Redis для events при нескольких серверах) [V] | webserver + daemon + БД [V] | api-server + scheduler + dag-processor (обязателен) + metadata DB; triggerer опционален [V] |
| Модель | Функции + расписание | flow/deployment, `flow.serve(cron=…)` [V] | Software-defined assets, партиции (`DailyPartitionsDefinition`), backfill, asset checks, freshness checks [V] | DAG, расписания, assets, backfill |
| Backfill по датам | Скрипт-обёртка | Параметры/ручные запуски | **Родной (партиции + UI)** [V] | Родной |
| Лицензия | — | Apache-2.0 [S] | Сохранение open source заявлено (блог Dagster, 2026-07-13) [S] | Apache-2.0; Airflow 2 EOL 2026-04-22, актуальная ветка 3.x [S] |
| Комментарий | Минимум частей | Простой для Python; 13.07.2026 Prefect объявил о намерении купить Dagster Labs (закрытие не подтверждено) — риск изменения roadmap [S] | Лучше подходит для «снапшот-датасетов» с качеством | Самый тяжёлый, смысл при крупной команде |

#### 3.7.2. Рекомендация по фазам

- **MVP:** cron либо APScheduler в отдельном контейнере `worker` (backend-язык — решит архитектор; если Python/FastAPI, APScheduler удобен). Каждая загрузка — идемпотентная CLI-команда `ingest <source> --partition <key>`; состояние — таблица `ingest_run` + `pg_advisory_lock(source)` против параллельного запуска; расписание:

  | Задача | Расписание [E] |
  |---|---|
  | PeeringDB incremental `since` | раз в сутки (случайный минутный сдвиг; документ рекомендует 1/сутки…1/час [V]) |
  | CAIDA as-rel2 / as-org | проверка раз в сутки, загрузка при появлении нового файла (месячный ритм) |
  | prefix2as | ежедневно |
  | RIS bview / RV RIB (для нужных коллекторов) | раз в сутки (снапшот 00:00 UTC) для as_link/prefix_origin |
  | RIS Live (watchlist) | постоянный процесс + догрузка 5-мин MRT updates для закрытия пропусков |
  | GeoNames `modifications-<date>.txt` | ежедневно |
  | TeleGeography JSON | раз в неделю (по ETag/хэшу) |
  | Проверки качества | после каждой загрузки |

- **Позже (триггеры):** >10 партиционированных пайплайнов с зависимостями; регулярные backfill за годы; ≥2 data-инженера; нужен UI наблюдаемости/asset checks → **Dagster** (запасной — Prefect). Чтобы миграция была безболезненной, задачи пишем как чистые функции `run(source, partition_key)` без зависимости от планировщика.
- **Очереди (Kafka/NATS/RabbitMQ) для данных — не нужны:** RIS Live обрабатывается одним consumer’ом с ограниченной очередью в процессе; при отставании RIS закрывает соединение [V], поэтому нужен быстрый приёмник и переподключение с докачкой из MRT [E].

### 3.8. Качество данных, идемпотентность, backfill

#### 3.8.1. Проверки

| Уровень | Проверка | Реакция |
|---|---|---|
| Схема | Контракт полей на источник (типы, обязательные); неизвестные новые поля — warning | Fail при отсутствии обязательных |
| Объём | Число строк vs прошлый успешный снапшот: PeeringDB `net` (36 155), `netixlan` (67 457), `fac` (5 911) — падение >5 % → стоп публикации [E]; CAIDA as-rel: ±15 %; prefix2as: ±3 % | Алерт, откат транзакции |
| Ссылочная целостность | `netixlan.net_id ∈ net`, `netfac.fac_id ∈ fac`, `fac.org_id ∈ org`, `ixpfx.ixlan_id ∈ ixlan` | Fail/карантин строк |
| Домены | ASN в допустимых диапазонах; префиксы без bogon/слишком коротких (/8) и без слишком длинных (>/24 IPv4, >/48 IPv6) для DFZ; ISO-коды стран; lat ∈ [-90,90], lon ∈ [-180,180] | Карантин строк |
| Гео-разумность | Координата facility внутри габарита своей страны (GeoNames bbox) | `conflict` флаг |
| Семантика CAIDA | Доля ASN с org `@del-*` ≤ порога (в 20260701/20260801 были все LACNIC → `@del`) [V] | Блок публикации, оповещение |
| Дубликаты | Уникальность естественных ключей; одинаковые (name, lat, lon) | Кластеризация/review |
| Свежесть | SLO: PeeringDB ≤36 ч; prefix2as ≤36 ч; RIS Live lag ≤60 с; MRT updates ≤15 мин; CAIDA as-rel ≤45 дней; GeoNames ≤3 дня [E] | Алерт |
| Парсер MRT | Доля битых записей, число байтов пропусков, `ris_error` | Алерт |
| Согласованность источников | Расхождение origin RIS vs RV; доля префиксов без origin; выбросы по числу MOAS | Алерт/отчёт |

#### 3.8.2. Идемпотентность

- Уникальный ключ запуска: `(source_id, partition_key)` в `ingest_run`; повторный запуск с тем же `sha256` файла — no-op.
- Загрузка = «staging → валидация → единая транзакция (merge/SCD2) → `ingest_run.status='ok'`»; при ошибке — rollback, старые данные видны.
- Записи upsert по естественному ключу (`INSERT … ON CONFLICT DO UPDATE WHERE row_hash <> EXCLUDED.row_hash`).
- События BGP: ключ `(collector, peer, prefix, ts, path_hash)` либо идемпотентная перезапись целой партиции файла (replace-by-file).
- Время: всё в UTC; `fetched_at` != `observed_at`.

#### 3.8.3. Backfill

- Для детерминированных источников (MRT RIS/RV, CAIDA, GeoNames-даты) backfill = перезапуск по списку `partition_key` (даты/файлы); URL-адреса архивов предсказуемы [V].
- Для PeeringDB история до старта — из архива CAIDA (с 2018-03-11 JSON) [V]; восстановление `deleted` — только по снапшотам; API `since` покрывает период после.
- Ограничения скорости: PeeringDB — 20 запросов/мин анонимно, 40/мин с ключом; одинаковые анонимные запросы с ответом >100 КБ — 1/ч, любые одинаковые — 2/мин; рекомендация ≥2 с между запросами, batch по `asn__in` до 150 [V]. RIPEstat — ≤8 параллельных [V]. Globalping — см. 3.1.1. bgp.tools — не чаще 1 раза в 30 мин, кэш [V].
- Алерты: таблица `ingest_run` + эндпоинт `/health/data` (freshness по источникам) + уведомление (e-mail/Telegram/webhook) на провал/нарушение SLO [E]; Prometheus/Grafana — когда появится общий мониторинг.

### 3.9. Логическая модель данных

#### 3.9.1. Изменения относительно списка ТЗ (раздел 5.3)

| Сущность ТЗ | Изменение | Причина |
|---|---|---|
| AutonomousSystem | Остаётся (`autonomous_system`) + связь с `organization` | ASN — главный ключ |
| IPPrefix | Остаётся; добавлен `prefix_origin` (история origin) | MOAS/смена origin важны, и это интервал |
| NetworkNode | **Удалить как обобщённую сущность.** Заменить: `facility` (PDB), `as_presence` (netfac), `ip_observation` (IP интерфейса из traceroute) | Данных об «узлах сети» в открытом доступе нет; обобщение скрывало бы разные по достоверности факты |
| InternetExchange | `ixp` + `ixp_prefix` + `ixp_membership` (netixlan) + `ixp_facility` | Нужны для разметки traceroute IP→IXP/ASN |
| InternetProvider | **Слить в `organization`** (с ролью/типом из PDB `info_type`) | ISP — тип сети, а не отдельная сущность |
| DataCenter | **Слить в `facility`** (PDB `fac`; `campus`) | Единый источник |
| SubmarineCable / CableLandingPoint | `submarine_cable`, `cable_landing_point`, `cable_landing` (связка) + `landing_point_place` (город, confidence) | Нужен промежуточный слой связывания |
| NetworkConnection | **Разбить по слоям:** `as_link` (логическая), `ixp_membership` (peering LAN), `cable_landing` (физика); общая SQL VIEW `network_connection` | Нельзя смешивать три «маршрута» |
| BGPRelationship | Слить в `as_link` (`rel_type`, `rel_source`) | Единая запись связи AS |
| BGPRoute | `bgp_as_path` (дедуплицированные пути) + `bgp_path_epoch` (истор. эпохи для watchlist) + (опц.) `bgp_route_obs` для сырых наблюдений | Сырые RIB не храним |
| TracerouteResult | `traceroute_result` + `traceroute_hop` | Хопы нормализованы |
| NetworkMeasurement | `measurement` (тип, источник: globalping/atlas/own, probe, target) | Единый вход измерений |
| RouteComparison | `route_comparison` + `route_comparison_item` (ссылка на route typed: bgp/traceroute/physical) | Три типа маршрутов сравниваются явно |
| — | **Новые:** `data_source`, `ingest_run`, `entity_claim`, `external_id`, `place` (GeoNames), `manual_override` | Provenance, связывание, геослой |

#### 3.9.2. ER-диаграмма (Mermaid)

```mermaid
erDiagram
    DATA_SOURCE ||--o{ INGEST_RUN : "has runs"
    DATA_SOURCE ||--o{ ENTITY_CLAIM : "asserts"
    INGEST_RUN ||--o{ ENTITY_CLAIM : "produced"

    ORGANIZATION ||--o{ AUTONOMOUS_SYSTEM : "operates"
    ORGANIZATION ||--o{ FACILITY : "owns"
    ORGANIZATION ||--o{ IXP : "runs"
    ORGANIZATION ||--o{ EXTERNAL_ID : "identified by"
    AUTONOMOUS_SYSTEM ||--o{ EXTERNAL_ID : "identified by"

    AUTONOMOUS_SYSTEM ||--o{ PREFIX_ORIGIN : "originates"
    IP_PREFIX ||--o{ PREFIX_ORIGIN : "origin history"
    AUTONOMOUS_SYSTEM ||--o{ AS_LINK : "end a"
    AUTONOMOUS_SYSTEM ||--o{ AS_LINK : "end b"

    AUTONOMOUS_SYSTEM ||--o{ IXP_MEMBERSHIP : "member"
    IXP ||--o{ IXP_MEMBERSHIP : "has members"
    IXP ||--o{ IXP_PREFIX : "peering LAN"
    IXP }o--o{ FACILITY : "ixp_facility"
    AUTONOMOUS_SYSTEM ||--o{ AS_PRESENCE : "present at"
    FACILITY ||--o{ AS_PRESENCE : "hosts"

    PLACE ||--o{ FACILITY : "located in"
    PLACE ||--o{ IXP : "located in"
    PLACE ||--o{ LANDING_POINT_PLACE : "matched"
    CABLE_LANDING_POINT ||--o{ LANDING_POINT_PLACE : "matched to"
    SUBMARINE_CABLE ||--o{ CABLE_LANDING : "lands at"
    CABLE_LANDING_POINT ||--o{ CABLE_LANDING : "serves"

    BGP_AS_PATH ||--o{ BGP_PATH_EPOCH : "observed as"
    IP_PREFIX ||--o{ BGP_PATH_EPOCH : "for prefix"
    AUTONOMOUS_SYSTEM ||--o{ BGP_PATH_EPOCH : "vantage peer"

    MEASUREMENT ||--o{ TRACEROUTE_RESULT : "yields"
    TRACEROUTE_RESULT ||--o{ TRACEROUTE_HOP : "has hops"
    AUTONOMOUS_SYSTEM ||--o{ TRACEROUTE_HOP : "hop mapped to"
    IXP ||--o{ TRACEROUTE_HOP : "hop in IXP LAN"

    ROUTE_COMPARISON ||--o{ ROUTE_COMPARISON_ITEM : "contains"
    ROUTE_COMPARISON_ITEM }o--o| BGP_AS_PATH : "logical route"
    ROUTE_COMPARISON_ITEM }o--o| TRACEROUTE_RESULT : "measured route"

    DATA_SOURCE {
        smallint source_id PK
        text name
        text license
        text commercial_use
        text redistribution
        text attribution_text
    }
    INGEST_RUN {
        bigint run_id PK
        smallint source_id FK
        text partition_key
        timestamptz fetched_at
        text content_sha256
        text status
    }
    ENTITY_CLAIM {
        bigint claim_id PK
        text entity_type
        bigint entity_id
        text attribute
        jsonb value
        smallint source_id FK
        real confidence
    }
    EXTERNAL_ID {
        text entity_type
        bigint entity_id
        text system
        text external_key
    }
    ORGANIZATION {
        bigint org_id PK
        text name
        char country
        real match_confidence
    }
    AUTONOMOUS_SYSTEM {
        bigint asn PK
        bigint org_id FK
        text name
        text net_type
        text scope
    }
    IP_PREFIX {
        cidr prefix PK
        smallint family
    }
    PREFIX_ORIGIN {
        cidr prefix FK
        bigint origin_asn FK
        daterange valid
        smallint seen_collectors
        real confidence
    }
    AS_LINK {
        bigint asn_a FK
        bigint asn_b FK
        text rel_type
        text rel_source
        daterange valid
        real confidence
    }
    IXP {
        bigint ixp_id PK
        text name
        bigint org_id FK
        bigint place_id FK
    }
    IXP_PREFIX {
        cidr prefix PK
        bigint ixp_id FK
    }
    IXP_MEMBERSHIP {
        bigint membership_id PK
        bigint ixp_id FK
        bigint asn FK
        inet ipaddr
        int speed_mbps
        daterange valid
    }
    FACILITY {
        bigint facility_id PK
        text name
        bigint org_id FK
        bigint place_id FK
        geometry geom
        text geom_precision
        real confidence
    }
    AS_PRESENCE {
        bigint asn FK
        bigint facility_id FK
        daterange valid
    }
    PLACE {
        bigint place_id PK
        int geonames_id
        text name
        char country
        geometry geom
    }
    SUBMARINE_CABLE {
        bigint cable_id PK
        text slug
        text name
        numeric length_km
        text status
        geometry geom
    }
    CABLE_LANDING_POINT {
        bigint landing_point_id PK
        text slug
        text name
        geometry geom
    }
    CABLE_LANDING {
        bigint cable_id FK
        bigint landing_point_id FK
    }
    LANDING_POINT_PLACE {
        bigint landing_point_id FK
        bigint place_id FK
        text method
        real confidence
    }
    BGP_AS_PATH {
        bytea path_hash PK
        bigint_array asns
        int length
    }
    BGP_PATH_EPOCH {
        bigint vantage_asn FK
        cidr prefix FK
        bytea path_hash FK
        timestamptz first_seen
        timestamptz last_seen
    }
    MEASUREMENT {
        bigint measurement_id PK
        text kind
        text provider
        text target
        timestamptz started_at
    }
    TRACEROUTE_RESULT {
        bigint result_id PK
        bigint measurement_id FK
        text probe_id
        bigint probe_asn FK
        timestamptz ts
    }
    TRACEROUTE_HOP {
        bigint result_id FK
        smallint hop_no
        inet ip
        bigint asn FK
        bigint ixp_id FK
        real rtt_ms
        text asn_method
    }
    ROUTE_COMPARISON {
        bigint comparison_id PK
        text title
        timestamptz created_at
    }
    ROUTE_COMPARISON_ITEM {
        bigint item_id PK
        bigint comparison_id FK
        text route_type
        text color
    }
```

В диаграмме `asn_method` (в `TRACEROUTE_HOP`) фиксирует, как хоп отнесён к AS (longest-prefix match по RIS/RV, по `netixlan.ipaddr` на IXP LAN, по prefix2as) — это часть Confidence Score для измеренных путей. Таблицы `bgp_route_obs` и `manual_override` в диаграмму не вынесены (опциональны).

---

## 4. Рекомендации

| # | Тема | Рекомендация | Обоснование | Альтернативы (отвергнуты) | Уверенность |
|---|---|---|---|---|---|
| 1 | Основное хранилище | PostgreSQL 18 + PostGIS 3.6 как единственная БД MVP | Объём ≤ 45 ГБ за 5 лет [E]; GiST `inet_ops` для префиксов; PostGIS для геообъектов; PG 18 поддерживается до 2030 [V] | PG 19 (PostGIS/TimescaleDB-совместимость `[U]`); отдельная геопространственная БД | high |
| 2 | Префиксы | `cidr`/`inet` + GiST `inet_ops`; ip4r не брать | Встроенный индекс, ~1.3 млн префиксов; ip4r — внешнее расширение с неподтверждённой поддержкой PG 17/18 | ip4r; SP-GiST `inet_ops`; radix-trie в памяти для горячего LPM | medium |
| 3 | Граф | Нет графовой БД; граф `as_link` в памяти backend, ad-hoc — рекурсивные CTE | 78 тыс. узлов, ≤1 млн рёбер [E]; алгоритмы целиком над графом | Neo4j CE (GPLv3, без HA), Memgraph (BSL), Apache AGE (запас) | high |
| 4 | История | Интервальные таблицы (SCD2) + дневные сырые снапшоты PeeringDB/CAIDA в объектном хранилище | ≈250 строк/сутки изменений PDB [V*]; воспроизводимость и аудит | Полные ежедневные снапшоты в БД (4+ ТБ/год [E]); полная bitemporal | high |
| 5 | BGP-события | Не хранить сырые updates; хранить path epochs и агрегаты; RIS Live — только для watchlist | 0.3-1 млрд сообщений/сутки [E] | Хранение всего в PG (нереально) / в ClickHouse (преждевременно) | high |
| 6 | ClickHouse | Отложить; триггеры — раздел 3.5 | Нет нагрузки, которая требует; +1 технология | Сразу ClickHouse; TimescaleDB | medium |
| 7 | TimescaleDB | Не использовать в MVP | Ключевые функции под TSL; ограничения по «offering as service» [V]; managed-совместимость `[U]` | Использовать с самого начала | medium |
| 8 | BGP-источник | Ядро = собственная обработка MRT RIS/RouteViews + RIS Live; RIPEstat не критическая зависимость | RIPEstat: коммерческое использование и комбинирование запрещены без письменного разрешения [V]; RIS допускает коммерческое использование с атрибуцией [V] | RIPEstat как основной API | high |
| 9 | Лицензии в модели данных | `data_source` с флагами `commercial_use/redistribution`; слои PeeringDB/CAIDA/TeleGeography/GeoLite можно отключать; атрибуция формируется из БД | Лицензии различаются и могут запретить коммерческое использование | Жёсткая вшитая логика | high |
| 10 | Связывание | ASN как главный ключ; organization-кластеры с guardrails; landing point→place→facility как `metro_proximity` с confidence | Нет общих ключей между источниками; физическая связность не подтверждается данными | Автоматическое слияние без confidence | medium |
| 9a | CAIDA в коммерческом продукте | `commercial_use=blocked` для всех слоёв CAIDA до лицензии UCSD OIC; в MVP — только внутренняя оценка; предусмотреть purge-механизм | AUA: коммерческое — только внутреннее тестирование/оценка, срок 1 год, удаление копий [V] | Использовать CAIDA как есть | high |
| 11 | IP-геолокация | Не использовать для локализации хопов; для конечных точек — DB-IP Lite/IPinfo Lite, низкий confidence | GeoLite EULA — внутреннее использование (платная Commercial GeoLite License как альтернатива); точность инфраструктурных IP низкая [E] | GeoLite City как основной | medium |
| 12 | Оркестрация | MVP: cron/APScheduler + идемпотентные CLI + `ingest_run`; потом Dagster (запасной Prefect) | Минимум инфраструктуры; Dagster нативно закрывает партиции/backfill/checks [V] | Airflow 3 (≥4 процесса), Prefect/Dagster с первого дня | high |
| 13 | Качество | Проверки объёма/целостности/свежести; блок публикации при аномалиях | Реальные дефекты источников (CAIDA LACNIC `@del`) [V] | Только логирование | high |
| 14 | Измерения | В MVP — Globalping и/или собственные измерения по запросу; RIPE Atlas — после получения разрешения | Atlas требует разрешения на коммерческое использование [V]; Globalping имеет бесплатные лимиты [V] | Массовая загрузка Atlas dumps (≈530 ГБ/сутки traceroute [V]) | medium |

---

## 5. Риски и ограничения

1. **Лицензионные.** Неопределённость статуса NetScope (коммерческий/некоммерческий) блокирует выбор: RIPEstat, Atlas, TeleGeography, PeeringDB AUP, MaxMind. Необходимо решение заказчика и письменные согласования (раздел 6). Условия RouteViews не подтверждены `[U]`.
2. **Отзыв разрешения RIS** на коммерческое использование (может быть отозвано) [V] — смягчение: параллельный конвейер из RouteViews.
3. **Качество CAIDA:** известные сбои сборки (LACNIC `@del`, 2026-07/08) [V]; расхождение документации (ежеквартально) и фактической частоты (ежемесячно) as-org2info [V].
4. **PeeringDB:** данные самодекларированы; 10 % facility без координат [V*]; анонимный лимит 20 запр./мин и ограничение повторных запросов [V]; изменение AUP.
5. **Физическая реконструкция** — вероятностная: landing point → город → facility; нет публичных данных о наземных ВОЛС глобально (OSM частично) `[U]`.
6. **Ожидаемые объёмы AS-links и числа коллекторов RIS** — оценки (`[E]/[U]`), нужна калибровка при первой загрузке.
7. **Совместимость PG 19** (PostGIS, TimescaleDB, ip4r) не подтверждена `[U]` — остаёмся на PG 18.
8. **Консолидация рынка оркестраторов:** Prefect объявил о намерении купить Dagster Labs (2026-07-13, закрытие не подтверждено) [S] — возможны изменения лицензии/roadmap; мигрируем только при необходимости, задачи изолируем от планировщика.
9. **RIS Live:** при медленном потребителе соединение закрывается [V]; нет документированных лимитов и SLA, авторизация «может появиться» [V].
10. **Стоимость хранения/трафика MRT:** bview rrc00 ~0.4 ГБ × 3/сутки [V/E] — при расширении числа коллекторов трафик растёт линейно.
11. **TeleGeography URL/формат API** без публичного соглашения; slug’и могут меняться `[U]`.

---

## 6. Открытые вопросы и зависимости

| Кому | Вопрос |
|---|---|
| Заказчик / PM / юрист | Коммерческий или некоммерческий продукт? Нужна ли продажа доступа, API, бесплатный публичный сайт? Это определяет допустимость PeeringDB, RIPEstat, Atlas, TeleGeography, GeoLite, CAIDA. |
| Юрист | Письменно запросить: PeeringDB (использование данных в публичном сервисе, bulk), CAIDA (`topology-info@caida.org`: отображение производных данных в продукте), TeleGeography (коммерческая лицензия), RIPE NCC (Atlas/RIPEstat), RouteViews (`help@routeviews.org`). |
| Principal Architect | Подтвердить: единая PG 18 + PostGIS, граф в памяти backend, отложить ClickHouse/TimescaleDB. |
| Backend | Язык/фреймворк worker’а (APScheduler vs Go); где живёт in-memory граф и как перезагружается (по `ingest_run`); парсер MRT (кандидат — bgpkit-parser, Rust, MIT, поддерживает RIS Live [V]; Python-обёртка и интеграция — решение backend). |
| Geospatial | Формат/слой для тайлов (pre-tiled vs on-the-fly из PostGIS), упрощение геометрий кабелей; согласовать `geometry/geography` и точность; используемые GeoNames-файлы (cities500 vs cities1000). |
| Network/BGP Analyst | Правила valley-free и выбор «vantage points» для логического маршрута A→B; допустимая методика определения origin/MOAS; какие AS-links считаем «наблюдёнными» (порог по числу коллекторов/пиров); watchlist-политика. |
| Fact-checker | Проверить [V*]-измерения (число объектов PeeringDB/TeleGeography), оценку 78 тыс. AS и текущие размеры файлов. |
| DevOps | Объектное хранилище (S3-совместимое) для снапшотов; мониторинг freshness (`/health/data`); резервное копирование PG; бюджет трафика на MRT. |
| Security/Legal | Как хранить и отображать атрибуции (RIPE logo/boilerplate, CAIDA citation, GeoNames, DB-IP, IPinfo, bgp.tools). |

---

## 7. Источники

**Официальные первыми:**
- PeeringDB AUP — https://www.peeringdb.com/aup ; Limits — https://docs.peeringdb.com/howto/work_within_peeringdbs_query_limits/ ; API keys — https://docs.peeringdb.com/howto/api_keys/ ; FAQ — https://docs.peeringdb.com/faq ; RIPE Labs (PeeringDB update) — https://labs.ripe.net/author/leo_vegoda_2/peeringdb-update-october-2025-april-2026/ ; API (прямые измерения) — https://www.peeringdb.com/api/
- CAIDA AS Relationships — https://www.caida.org/catalog/datasets/as-relationships/ ; каталог — https://publicdata.caida.org/datasets/as-relationships/serial-2/ ; AS-to-Org — https://www.caida.org/catalog/datasets/as-organizations/ ; каталог и README — https://publicdata.caida.org/datasets/as-organizations/ , https://publicdata.caida.org/datasets/as-organizations/README.txt ; prefix2as — https://www.caida.org/catalog/datasets/routeviews-prefix2as/ , https://publicdata.caida.org/datasets/routing/routeviews-prefix2as/ ; PeeringDB archive — https://publicdata.caida.org/datasets/peeringdb/ ; AS Rank API — https://api.asrank.caida.org/v2/docs ; AUA — https://www.caida.org/about/legal/aua/
- RIPE RIS MRT — https://ris.ripe.net/docs/mrt/ ; листинг rrc00 — https://data.ris.ripe.net/rrc00/2026.12/ ; RIS Live manual — https://ris-live.ripe.net/manual/ ; RIS commercial use — https://www.ripe.net/analyse/internet-measurements/routing-information-service-ris/commercial-use/
- RouteViews archive — https://archive.routeviews.org/ , https://archive.routeviews.org/route-views2/bgpdata/2026.12/RIBS/ , https://archive.routeviews.org/route-views2/bgpdata/2026.12/UPDATES/
- RIPEstat Data API — https://stat.ripe.net/docs/02.data-api/ ; ToS — https://www.ripe.net/about-us/legal/ripestat-service-terms-and-conditions/
- RIPE Atlas T&C — https://www.ripe.net/about-us/legal/ripe-atlas-service-terms-and-conditions/ ; daily dumps — https://data-store.ripe.net/datasets/atlas-daily-dumps/ ; пост об архивах — https://labs.ripe.net/author/stephen_strowes/here-to-stay-ripe-atlas-daily-archives ; «A day in the life of RIPE Atlas» — https://arxiv.org/html/2511.22474v1
- Globalping — https://github.com/jsdelivr/globalping
- bgp.tools API — https://bgp.tools/kb/api
- MaxMind GeoLite — https://dev.maxmind.com/geoip/geolite2-free-geolocation-data/ ; EULA — https://www.maxmind.com/en/geolite2/eula ; DB-IP Lite — https://db-ip.com/db/lite.php ; IPinfo Lite — https://ipinfo.io/lite
- GeoNames — https://download.geonames.org/export/dump/ , https://download.geonames.org/export/dump/readme.txt
- TeleGeography API (прямые измерения) — https://www.submarinecablemap.com/api/v3/cable/cable-geo.json ; https://www.submarinecablemap.com/api/v3/landing-point/landing-point-geo.json
- PostgreSQL versions — https://www.postgresql.org/support/versioning/ ; GiST/SP-GiST `inet_ops` — https://www.postgresql.org/docs/current/gist.html , https://www.postgresql.org/docs/current/spgist.html , https://www.postgresql.org/docs/current/btree-gist.html (через Context7)
- PostGIS — https://postgis.net/2025/09/PostGIS-3.6.0 , https://postgis.net/2025/11/PostGIS-3.6.1
- ip4r — https://github.com/RhodiumToad/ip4r ; pg_partman — https://github.com/pgpartman/pg_partman
- TimescaleDB editions — https://www.tigerdata.com/docs/get-started/choose-your-path/timescaledb-editions ; https://github.com/timescale/timescaledb
- ClickHouse — https://github.com/ClickHouse/ClickHouse ; TTL — https://clickhouse.com/docs/concepts/features/operations/delete/ttl ; ReplacingMergeTree — https://clickhouse.com/docs/integrations/clickpipes/postgres/deduplication (через Context7)
- Neo4j — https://neo4j.com/licensing/ , https://neo4j.com/docs/operations-manual/current/introduction/ ; Apache AGE — https://github.com/apache/age ; Memgraph — https://memgraph.com/legal , https://memgraph.com/release-notes
- Dagster / Prefect / Airflow docs (Context7): https://dagster.io/docs/guides/build/partitions-and-backfills/partitioning-assets ; https://www.prefect.io/docs/v3/advanced/self-hosted ; https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/overview.html
- bgpkit-parser — https://github.com/bgpkit/bgpkit-parser

**Вторичные:**
- APNIC, «BGP in 2025» — https://blog.apnic.net/2026/01/08/bgp-in-2025/ ; Huston NANOG — https://smakd.potaroo.net/presentations/2026-02-04-bgp2025-nanog.pdf
- TeleGeography лицензия (первоисточник): https://www2.telegeography.com/cite-telegeography-map , https://www2.telegeography.com/license-geocoded-map-data ; ранее использованные вторичные ссылки (`CC BY-NC-SA`) не подтверждены и сняты
- Prefect/Dagster слияние и версии: https://thenewstack.io/prefect-acquires-dagster-orchestrator/ , https://datalakehousehub.com/blog/orchestration-in-2026/
- RouteViews интервалы (вторично): https://en.wikipedia.org/wiki/Route_Views , https://docs.thousandeyes.com/product-documentation/tests/bgp-tests/working-with-raw-bgp-data
- Aiven (PostGIS 3.6 / PG 18): https://aiven.io/changelog/7c487a7d-a0a7-4b62-a92e-de3a4fedd88d
- Cablewatch (источники и лицензии; страница в момент проверки вернула 503, использованы только поисковые выдержки): https://www.cablewatch.net/sources


---

## Исправления по итогам проверки фактов

Проверка: `docs/architecture/research/verification/data.md` (2026-12-14). Ключевые вердикты (CAIDA AUA, PG 19 `inet_ops`, TeleGeography) перепроверены мной по первоисточникам прямым запросом: AUA, документация PG 19 GiST, страница TeleGeography. Все три вердикта подтвердились.

| Пункт | Было | Стало | Основание |
|---|---|---|---|
| CAIDA AUA (критично) | «коммерческое использование прямо не оговорено» | Лицензия на 1 год: некоммерческие исследования/образование, коммерческое внутреннее тестирование и оценка, нужды правительства США; иное коммерческое использование - лицензия UCSD OIC; совместная IP; удалять копии по окончании. Слои CAIDA: `commercial_use=blocked`; добавлена рекомендация 9a, ограничен backfill из архива CAIDA | https://www.caida.org/about/legal/aua/ |
| TeleGeography | CC BY-NC-SA [S] | CC BY-SA 4.0 для карт/URL/скриншотов; базы и raw-данные - платная лицензия; интерактивная карта не встраиваема; NC-SA не подтверждена; JSON-эндпоинты без лицензии в продукте не использовать | https://www2.telegeography.com/cite-telegeography-map , https://www2.telegeography.com/license-geocoded-map-data |
| PG 19 `inet_ops` | «в PG 19 `inet_ops` становится default [V]» | Неверно для ядра GiST ни в одной версии; в PG 19 изменены default-опклассы `btree_gist` для `inet/cidr` (блокер `pg_upgrade`); DDL-комментарий исправлен; запрет индексов `btree_gist` по `inet/cidr` | https://www.postgresql.org/docs/19/gist.html , https://www.postgresql.org/docs/19/release-19.html |
| GeoLite | 30 скачиваний и «City не рекомендован» приписаны EULA | Пункты из документации dev.maxmind.com; EULA: sec. 3, 6.1, 6.3; добавлена Commercial GeoLite License | https://dev.maxmind.com/geoip/geolite2-free-geolocation-data/ , https://www.maxmind.com/en/geolite2/eula |
| RIPEstat | Лимит 8 запросов - без указания источника | Источник - документация Data API, не T&C | https://stat.ripe.net/docs/02.data-api/ |
| RouteViews | ~55 коллекторов; updates 1-5 МБ | 57 каталогов; updates типично 1-2 МБ, максимум 14 МБ | https://archive.routeviews.org/ |
| RIS bview | 408-430 МБ | 400-430 МБ | https://data.ris.ripe.net/rrc00/2026.12/ |
| Neo4j CE GPLv3 | [V] | Помечено [S]: прямой источник лицензии CE - LICENSE/neo4j.com/licensing | Вердикт 18a |
| Prefect/Dagster | «объявил о покупке» [S] | «agreed to acquire», закрытие не подтверждено; добавлены источники | https://dagster.io/blog/prefect-is-acquiring-dagster , https://www.businesswire.com/news/home/20260713065285/en/ |
| Atlas Feb 2024 | Объём за сутки без оговорки | Это один день 2024-02-21, порядок величины; ретеншн ~1 мес подтверждён RIPE Labs | https://labs.ripe.net/author/stephen_strowes/here-to-stay-ripe-atlas-daily-archives |
| PeeringDB AUP (пропущенный факт) | - | Добавлен прямой запрет таргетирования рекламы | https://www.peeringdb.com/aup |
| RIS Live auth (пропущенный факт) | - | Заложить поддержку API-ключа/токена в клиент (в руководстве: аутентификация «may change at a later stage») | https://ris-live.ripe.net/manual/ |
| PG 19 (пропущенный факт) | - | PG 19 вышел 2026-11-19; AGE поддерживает только до PG 18; вывод «остаёмся на PG 18» сохраняется | https://www.postgresql.org/support/versioning/ , https://github.com/apache/age |

Влияние на рекомендации: добавлена рекомендация 9a (CAIDA заблокирован для коммерции); рекомендации 9 и 11 усилены; откладывается использование as-rel/as-org/prefix2as как основы коммерческого слоя (заменители - собственный вывод из MRT RIS/RV). Остальные рекомендации не меняются. Открытый вопрос к юристу: лицензия UCSD OIC для CAIDA и лицензия TeleGeography.

### Оспоренные вердикты

Нет. Все вердикты проверяющего приняты; ключевые (REFUTED/PARTIALLY) подтверждены независимой перепроверкой.
