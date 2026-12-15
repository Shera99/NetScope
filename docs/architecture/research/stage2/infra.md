# NetScope — Stage 2. Интернет-инфраструктура: модель предметной области и источники инфраструктурных и геоданных

| | |
|---|---|
| Роль | `netscope-infra-researcher` (Network Infrastructure Researcher) |
| Дата | 2026-12-14 |
| Статус | Stage 2, независимое исследование. Проверка фактов проведена (`verification/infra.md`); исправления внесены 2026-12-14, см. раздел 8 |
| Маркировка | `[V]` — официальный первоисточник (URL); `[S]` — вторичный источник или поисковая выдача по официальной странице, которую не удалось открыть напрямую; `[U]` — не подтверждено; `[E]` — инженерная оценка или расчёт |

> Это не юридическое заключение. Все выводы о лицензиях — инженерное прочтение официальных текстов. Перед коммерческим запуском нужна проверка юристом (см. раздел 6).

---

## 1. Резюме

1. **Главный риск — лицензии, а не технологии.** Ни один из «очевидных» глобальных источников, на которых построен референс `map.kmcd.dev` (там указаны TeleGeography, PeeringDB и Cloudflare Radar [V] https://map.kmcd.dev/), не даёт открытой лицензии для коммерческого продукта:
   - AUP PeeringDB исключает «any other commercial application» и запрещает передавать данные «in bulk» без одобрения [V];
   - сырые геоданные TeleGeography доступны только по годовой платной лицензии [V];
   - данные API Cloudflare Radar распространяются по CC BY-NC 4.0 [V];
   - каталог IXP от PCH — по CC BY-NC-SA [V];
   - Master AUA CAIDA разрешает коммерческое использование только в виде «commercial internal testing and evaluation» [V]. Public AUA (публичные наборы) о коммерческом использовании **молчит**: она даёт ограниченную непередаваемую лицензию, и «no license is granted for any other purpose» [V]. Вывод «коммерция без разрешения недопустима» — инженерная интерпретация `[E]`, а не цитата.
2. **Физический слой — дефицит открытых данных.** Глобального открытого набора геометрий подводных кабелей, пригодного для коммерческого использования, нет. Объём у TeleGeography зависит от снимка:
   - печатная карта 2026 года (страница от 2026-03-02) — 694 кабельные системы и 1 893 landing stations [V];
   - JSON-эндпоинты сайта на 2026-12-14 — 715 кабельных систем (736 features геометрии) и 1 930 landing points, из них у 1 928 положение известно (`is_tbd=false`) [V].
   Для оценок объёма — порядок ≈ 700 кабелей и ≈ 1 900 точек, всегда с датой снимка. Сырые данные (GeoJSON/JSON через S3) продаются по годовой лицензии, цена не публикуется (запрос через форму) [V]. Landing points в публичном API указаны с точностью до города, а не до здания станции [V]/[E].
3. **Наземная оптика.** Глобального открытого набора нет:
   - в OSM 36 263 объекта с `telecom:medium=fibre` и 15 784 объекта `communication=line` (taginfo, 2026-12-14) [V], покрытие фрагментарное;
   - ITU BBmaps — только просмотр или WMS. Отдельной лицензии подсайта не найдено `[U]`; общие условия ITU по умолчанию разрешают только личное, образовательное и некоммерческое использование [V];
   - AfTerFibre покрывает только Африку. CC BY 4.0 — лишь по вторичному источнику [S]; на сайте проекта (теперь afterfibre.opentelecomdata.org) лицензия не видна `[U]`.
   Слой terrestrial fiber не стоит обещать в MVP.
4. **Масштаб невелик по объёму, но с широким охватом.**
   - RIR выделили 118 541 ASN на конец 2025 года («Total ASNs currently assigned by each RIR», NRO Q4 2025) [V].
   - В глобальной таблице видны 80 187 AS в IPv4 и 38 401 в IPv6 (CIDR Report, 2026-12-14; отчёт обновляется ежедневно) [V].
   - В PeeringDB: 36 155 networks, 1 335 IX, 5 911 facilities, 292 carriers, 76 campuses [V].
   Почти все наборы — от единиц до сотен мегабайт. Исключение — OSM planet: 90 ГБ в PBF [V].
5. **ISP и PoP — не первичные сущности.**
   - ISP — это роль или классификация AS и организации (PeeringDB `info_type`, ASdb, AS Rank, APNIC aspop).
   - PoP — производная сущность «присутствие AS в facility или metro». Её восстанавливают из PeeringDB `netfac`/`netixlan`, IXP-префиксов в traceroute и hostname-хинтов, и она всегда идёт с confidence [E].
6. **Геолокация IP для публичного показа.**
   - Коммерческое использование прямо разрешено у IPinfo Lite (CC BY-SA 4.0, обновление ежедневно, уровень страны + ASN, без лимита запросов) [V] и DB-IP Lite (CC BY 4.0, уровень города, ежемесячно) [V].
   - IP2Location LITE: базы DB1, DB11, PX1, PX10 и ASN LITE «governed exclusively» по CC BY-SA 4.0 — коммерческое использование разрешено самой CC [V]. Остальные LITE-базы (например, DB3–DB9) подпадают под проприетарное соглашение Hexasoft v1.1. Оно запрещает, в частности, сервис, «whose primary … purpose is to provide IP geolocation, proxy/VPN detection, or ASN data» третьим лицам (п. 5(c)), и любую передачу CSV (п. 5(b)) [V]. Для NetScope брать только CC BY-SA-базы.
   - MaxMind GeoLite (EULA от 12.02.2026, §6.1): раскрытие третьим лицам запрещено, «except as explicitly permitted by the Creative Commons License» [V]. Страница Commercial GeoLite License ($5–10 тыс. в год) относит показ пар «IP → местоположение» и агрегатов третьим лицам к отдельной котировке [V]. Но она описывает цены коммерческой лицензии и о бесплатной EULA под CC BY-SA 4.0 не говорит. Где граница между «CC разрешает» и «нужна платная лицензия» — вопрос для юриста `[U]`. Для публичного сервиса — риск, по умолчанию не использовать.
7. **Геолокация инфраструктурных IP (роутеры, IXP).** Здесь нужны RIPE IPmap (ежедневные дампы и API) [V], IXP-префиксы из PeeringDB → facility или metro и hostname-хинты (CAIDA Hoiho/ITDK). Базы «IP → город» для backbone ненадёжны [S].
8. **Безопасные базовые слои:** Natural Earth (public domain) [V], GeoNames (CC BY 4.0) [V], Wikidata (CC0) [V], iptoasn (PDDL, ежечасно) [V], RIR delegated stats (ежедневно) [V], DB-IP Lite (CC BY 4.0) [V].
9. **Share-alike требует архитектурного разделения.**
   - ODbL (OSM): публично используемая Derivative Database должна остаться под ODbL. Collective Database позволяет держать данные раздельно и не распространяет share-alike на независимые наборы [V]. Produced Work (карта, тайлы) можно лицензировать как угодно. Но получатель вправе запросить использованные данные и Derivative Database; если OSM-данные не менялись, достаточно указать на openstreetmap.org. Атрибуция нужна всегда [V].
   - CC BY-SA 4.0: если включить существенную часть базы в собственную БД, она становится Adapted Material [V].
   - Слияние PeeringDB-facilities с OSM в одну производную БД сталкивает требования AUP PeeringDB и ODbL [E].
10. **Real-time среди инфраструктурных источников нет.**
    - Ближе всего к нему: API PeeringDB (изменения видны сразу, синхронизация раз в час или раз в сутки), минутные diff-файлы OSM и RDAP по запросу.
    - CAIDA обновляется ежемесячно. ITDK становится публичным с задержкой не меньше года [V]. Свежий год выдают только по запросу: академическим исследователям, госорганам США и корпоративным членам CAIDA [V]. «Публично» означает Public AUA без явного коммерческого разрешения.
11. **Рекомендация** (подробнее — раздел 4). Трёхуровневая политика источников:
    - A — открытые и коммерчески безопасные;
    - B — нужно письменное разрешение: PeeringDB, CAIDA, RIPE IPmap;
    - C — платные: TeleGeography geocoded data, DC-базы.
    У каждой записи хранятся `source`, `license` и `confidence`. Данные уровней B и C нельзя реэкспортировать через публичный API.

---

## 2. Область и метод

**Исследовано:** модель предметной области (часть A) и 30 с лишним источников инфраструктурных и геоданных (часть B). Источники маршрутизации и измерений (RIPE RIS/RIPEstat/Atlas, RouteViews, bgp.tools, HE BGP Toolkit) — зона `netscope-routing-engineer`, здесь они упоминаются только как зависимости.

**Инструменты:**
- `WebFetch` — официальные страницы лицензий, ToS и документации, а также листинги каталогов publicdata.caida.org.
- `WebSearch` (режимы standard/extended) — поиск.
- Context7 (`/peeringdb/peeringdb-py`) — конфигурация локального зеркала PeeringDB.
- Точечные запросы к публичным API на чтение: PeeringDB `/api/fac/1`, taginfo, submarinecablemap API.
- Serena не использовалась: в задаче нет кода, это исследовательский отчёт.

**Что открыть или проверить не удалось** (такие утверждения помечены `[U]` или `[S]`):

| Ресурс | Проблема | Последствие |
|---|---|---|
| potaroo.net (отчёты по ASN Джеффа Хьюстона) | таймаут 30 с, дважды | число выделенных ASN взято из первичного PDF NRO Q4 2025 (после проверки фактов текст извлечён из потоков PDF) — `[V]` |
| NRO Number Resource Status Report Q2 2026 (PDF) | текст графиков не извлекается | использованы данные Q4 2025 из первичного PDF `[V]` |
| afterfibre.nsrc.org | 307 → afterfibre.opentelecomdata.org (SPA, лицензии в тексте нет); страница EU Africa Knowledge Platform — 403 | лицензия AfTerFibre — `[S]`/`[U]` |
| bbmaps.itu.int | страницы условий подсайта не найдено; есть только `llms.txt` | условия BBmaps — `[U]`, общие условия ITU — `[V]` |
| datacentermap.com (`/research`, `/research/explorer`, главная) | HTTP 429 | возможности и цены DC Map взяты из поисковой выдачи `[S]`/`[U]` |
| infrapedia.com (ToS, FAQ) | SPA, текст не рендерится | условия взяты из поисковой выдачи `[S]` |
| radar.cloudflare.com/about | HTTP 403 | лицензия подтверждена на developers.cloudflare.com `[V]`, остальное `[S]` |
| github.com/telegeography/www.submarinecablemap.com | 404 (репозиторий удалён; TeleGeography: «We no longer maintain… a GitHub repository») | историческая лицензия CC BY-NC-SA 3.0 — `[S]` |
| IXPDB Terms and Conditions | страница не найдена | условия IXPDB — `[U]` |
| PeeringDB Data Ownership Policy (PDF) | не распарсен | не использован |
| ARIN RDAP rate limits | не опубликованы в найденных источниках | `[U]` |
| peeringdb.com/apidocs | SPA | список объектов подтверждён через API и Context7 |

---

## 3. Основная часть

### Часть A. Модель предметной области интернет-инфраструктуры

#### A.1. Сущности и определения

| Сущность | Определение для NetScope | Ключ / идентификатор | Источник истины | Слой (лог./изм./физ.) |
|---|---|---|---|---|
| **Autonomous System (AS)** | Совокупность префиксов под единой политикой маршрутизации; номер ASN (16/32 бита) выдаёт RIR или NIR | `asn` | RIR delegated stats [V], RDAP | логический |
| **Organization** | Юрлицо, держатель ресурсов. Одна организация может держать несколько AS (siblings) | RIR `opaque-id` в delegated-extended [V]; CAIDA `org_id` [V]; PeeringDB `org.id` | RIR/WHOIS → CAIDA AS2Org [V]; PeeringDB `org` | — |
| **ISP** (как роль) | Не отдельная сущность, а роль или классификация AS и организации: access/eyeball, transit/NSP, content, enterprise и т. д. | атрибут AS | PeeringDB `info_type`/`info_types` (пример значения `NSP` [V]); ASdb (NAICS) [S]; CAIDA AS Rank (customer cone) [V]; APNIC aspop (оценка числа пользователей) [S] | логический |
| **IXP** (Internet Exchange) | Организация или сервис L2-обмена трафиком между сетями | PeeringDB `ix.id`; IX-F ID [V]; PCH ID [V] | IX-F JSON export самого IXP (авторитетен) [V]; PeeringDB; IXPDB; PCH | логический + физический (через facility) |
| **IX LAN** | Peering-LAN (VLAN) IXP; у IXP может быть несколько LAN. Атрибуты: MTU, 802.1q, `rs_asn` (route server) [V] | PeeringDB `ixlan.id` | PeeringDB `ixlan`, IX-F `vlan_list` | логический |
| **IX prefix** | IPv4/IPv6-префикс peering LAN. Позволяет опознать IXP-хоп в traceroute | префикс | PeeringDB `ixpfx`, PCH `/api/ixp/subnets` [V] | измеренный ↔ физический мост |
| **IX membership** | AS подключена к IX LAN с конкретными IP | (`ixlan`, `asn`, ip4/ip6) | PeeringDB `netixlan`; IX-F `member_list`; PCH `subnet_details` [V] | логический |
| **Facility / Data center** | Здание или площадка колокации | PeeringDB `fac.id` (адрес, `latitude`/`longitude`, CLLI, `campus_id` [V]); OSM `telecom=data_center` [V] | PeeringDB; OSM; коммерческие DC-базы | физический |
| **Campus** | Группа соседних facility, связанных между собой | PeeringDB `campus` (76 шт.) [V] | PeeringDB | физический |
| **Carrier** | Оператор транспорта (не обязательно AS), присутствующий в facility | PeeringDB `carrier`, `carrierfac` (292 шт.) [V] | PeeringDB | физический |
| **PoP** | Место присутствия сети: оборудование и/или стык AS в facility или metro. Глобального набора нет — сущность производная | (`asn`, `facility` или `metro`) | вывод из PeeringDB `netfac` (net↔fac [V]) и `netixlan`→`ixfac`; hostname-хинты; карты операторов | физический (реконструкция) |
| **Submarine cable system** | Именованная кабельная система: владельцы, поставщики, RFS, длина, статус | slug, например `2africa` [V] | TeleGeography (платно); OSM (фрагменты); Wikidata | физический |
| **Cable segment** | Участок геометрии между точками ветвления или landing points. В публичных данных TeleGeography кабель — набор features `MultiLineString` с `feature_id` [V] | (`cable`, `feature_id`) | TeleGeography | физический (схематично `[U]`) |
| **Landing point** | Точка выхода кабеля на берег. У TeleGeography — город (`Butuan City, Philippines`, поле `is_tbd`) [V], а не здание | slug | TeleGeography; OSM `telecom=cable_landing_station` (62 объекта) [V] | физический |
| **Landing station** | Здание кабельной станции. Публично известно редко | — | OSM, отчёты операторов | физический |
| **Terrestrial fiber route** | Наземная (long-haul/metro) трасса ВОЛС | — | OSM, ITU BBmaps, AfTerFibre, Internet Atlas, карты операторов | физический (низкий confidence) |
| **Backbone** | (а) логический — Tier-1 и крупные транзитные AS (customer cone); (б) физический — long-haul и подводные системы | производная | CAIDA AS Rank/AS-rel; TeleGeography Transport Networks (платно) | логический/физический |
| **AS adjacency (BGP peering)** | Связь между AS, видимая в AS_PATH. Тип выводится: p2c (`-1`) или p2p (`0`) [V] | (`asn1`, `asn2`) | CAIDA AS Relationships (вывод) [V]; коллекторы BGP (routing-engineer) | логический |
| **Interconnection (физический стык)** | Место, где реализован adjacency: IXP (публичный или route server) или PNI в facility. В BGP место не видно | (`asn1`, `asn2`, `ix`/`fac`) | вывод из общего присутствия в PeeringDB плюс IXP-хоп в traceroute | физический (вывод) `[E]` |

#### A.2. Связи (концептуальная ER-диаграмма)

```mermaid
erDiagram
  ORGANIZATION ||--o{ AUTONOMOUS_SYSTEM : "holds"
  ORGANIZATION ||--o{ FACILITY : "operates"
  ORGANIZATION ||--o{ IXP : "operates"
  ORGANIZATION }o--o{ SUBMARINE_CABLE : "owns_consortium"
  AUTONOMOUS_SYSTEM ||--o{ IP_PREFIX : "originates_or_registered"
  AUTONOMOUS_SYSTEM }o--o{ AUTONOMOUS_SYSTEM : "as_adjacency_p2c_p2p"
  IXP ||--|{ IX_LAN : "has"
  IX_LAN ||--|{ IX_PREFIX : "peering_lan"
  IX_LAN ||--o{ IX_MEMBERSHIP : "netixlan"
  AUTONOMOUS_SYSTEM ||--o{ IX_MEMBERSHIP : "connects"
  IXP }o--o{ FACILITY : "ixfac"
  AUTONOMOUS_SYSTEM }o--o{ FACILITY : "netfac_presence"
  FACILITY }o--o| CAMPUS : "part_of"
  FACILITY }o--|| METRO : "located_in"
  POP }o--|| AUTONOMOUS_SYSTEM : "derived_for"
  POP }o--|| METRO : "in"
  SUBMARINE_CABLE ||--|{ CABLE_SEGMENT : "geometry"
  SUBMARINE_CABLE }o--|{ LANDING_POINT : "lands_at"
  LANDING_POINT }o--o| LANDING_STATION : "building"
  LANDING_POINT }o--|| METRO : "in"
  TERRESTRIAL_ROUTE }o--o{ METRO : "connects"
```

Связь ISP ↔ AS моделируется атрибутом (роль, классификация), а не таблицей. `METRO` — нормализованный город или агломерация (GeoNames ID) для склейки сущностей из разных источников [E].

#### A.3. Что реально наблюдаемо и откуда

| Сущность | Наблюдаемо напрямую? | Как получено | Основные источники | Достоверность геопривязки |
|---|---|---|---|---|
| Факт регистрации ASN, страна | да | реестр | RIR delegated stats (ежедневно) [V], RDAP | страна — высокая (это страна регистрации, а не обслуживания) |
| Видимость AS и префиксов в BGP | да (control plane) | BGP-коллекторы | RIS, RouteViews (routing-engineer) | — |
| Тип связи AS–AS | **нет, вывод** | алгоритм по AS-путям | CAIDA AS-rel serial-1/2 (serial-2 добавляет traceroute и multilateral peering) [V] | — |
| Организация AS | частично | WHOIS + эвристики | CAIDA AS2Org [V], PeeringDB `org` | — |
| Членство в IXP и IP на LAN | да (самодекларация) | IXP публикует, сеть заполняет | IX-F JSON [V], PeeringDB `netixlan`, PCH | IXP — город или здание |
| Присутствие AS в facility | самодекларация | сеть заполняет | PeeringDB `netfac` [V] | facility — координаты здания (пример `fac/1`: 39.016363, −77.459023, Ashburn) [V] |
| Координаты facility | да | geocoding адреса | PeeringDB `latitude`/`longitude` [V]; OSM | высокая (адрес) |
| PoP | **нет** | вывод | `netfac` ∪ (`netixlan`→`ixfac`) ∪ hostname ∪ RTT | средняя/низкая `[E]` |
| Местоположение роутера (IP) | **нет, оценка** | RTT-триангуляция, DNS-хинты, crowdsourcing | RIPE IPmap [V], CAIDA ITDK (geolocation, Hoiho) [V] | от километров до страны |
| Местоположение конечного IP | **нет, оценка** | коммерческие БД | IPinfo, DB-IP, IP2Location, MaxMind | радиус от единиц до 1 000 км (MaxMind) [V] |
| Трасса подводного кабеля | **нет**, публикуется схематично | картография вендора | TeleGeography (лицензия) | схема, а не GPS-трасса `[U]` |
| Landing point | да (город) | вендор, OSM | TeleGeography [V], OSM (62 станции) [V] | город — высокая, здание — редко |
| Наземная трасса | крайне редко | карты операторов, OSM-маппинг | OSM, ITU, AfTerFibre | низкая, неполная |
| Какой кабель несёт конкретный трафик | **нет** | только вероятностная реконструкция | traceroute + RTT + landing points | низкая `[E]` |

Вывод для архитектуры: «физический путь» в NetScope — всегда реконструкция поверх измеренного пути (traceroute) или логического (AS path) с явным confidence. Подтверждённым фактом он не бывает (ключевое правило протокола) [E].

#### A.4. Масштаб (с источником и датой)

| Показатель | Значение | Дата данных | Источник | Метка |
|---|---|---|---|---|
| ASN, выделенные пятью RIR («Total ASNs currently assigned by each RIR», слайд 20) | **118 541** (AFRINIC 2 670, APNIC 30 716, ARIN 32 127, LACNIC 14 008, RIPE NCC 39 020) | Q4 2025 | NRO Number Resource Status Report Q4 2025 (первичный PDF) | [V] (цифры по RIR), [E] (сумма) |
| ASN-блоки, переданные IANA в RIR («Assigned to RIRs», слайд 18) — **другой показатель, не путать** | ≈ 130 837 (APNIC 33 413, AFRINIC 3 326, LACNIC 17 151, ARIN 31 339, RIPE NCC 45 608) | Q4 2025 | там же | [V], [E] (сумма) |
| AS в IPv4 routing system | **80 187** | 2026-12-14 | https://www.cidr-report.org/as2.0/ | [V] |
| AS в IPv6 routing system | **38 401** (отчёт «Produced: Mon Dec 14 16:46:47 2026 AEST»; число дрейфует ежедневно) | 2026-12-14 | https://www.cidr-report.org/v6/as2.0/ | [V] |
| AS, анонсирующие ровно 1 префикс | 28 339 | 2026-12-14 | CIDR Report | [V] |
| Записей в IPv4-таблице | 1 094 366 | 2026-12-14 | CIDR Report | [V] |
| Записей в IPv6-таблице | 270 190 | 2026-12-14 | CIDR Report v6 | [V] |
| AS в IPv4 / IPv6 (годовой отчёт, столбец «Jan 2026», строки «AS Count» в таблицах 1 и 4) | 77 900 / 36 100 | 2026-01 | G. Huston, «BGP in 2025», APNIC blog, 2026-01-08 (перепроверено при исправлении) | [V] |
| Доля выделенных ASN, видимых в IPv4 | ≈ 68 % (80 187 / 118 541) | — | расчёт; даты числителя и знаменателя различаются | [E] |
| PeeringDB: networks / IX / facilities / carriers / campuses | 36 155 / 1 335 / 5 911 / 292 / 76 | 2026-12-14 | https://www.peeringdb.com/ | [V] |
| Покрытие PeeringDB | «almost one-third of ASNs» (формулировка PDB); ≈ 45 % от видимых в IPv4 (36 155 / 80 187) | — | https://docs.peeringdb.com/; расчёт | [V]; [E] |
| Страны с IXP (PCH) | 161 | 2026-12-14 | https://www.pch.net/ixp/summary | [V] |
| Подводные кабельные системы (печатная карта 2026) | **694** (in-service + planned) | 2026-03-02 | https://resources.telegeography.com/2026-submarine-cable-map | [V] |
| Landing stations (печатная карта 2026) | **1 893** | 2026-03-02 | там же | [V] |
| Кабелей в отслеживании TeleGeography | «more than 600 active and planned» | 2026 | FAQ TeleGeography | [V] |
| Кабельных систем в `/api/v3/cable/all.json` (живой сайт) | **715** | 2026-12-14 (сайт: «Last updated Dec 10, 2026») | https://www.submarinecablemap.com/api/v3/cable/all.json | [V] (подсчёт ответа API) |
| Features геометрии в `cable-geo.json` | 736 (715 уникальных `id`) | 2026-12-14 | https://www.submarinecablemap.com/api/v3/cable/cable-geo.json | [V] |
| Landing points в `landing-point-geo.json` | **1 930** (2 с `is_tbd=true`, 1 928 с известным положением) | 2026-12-14 | https://www.submarinecablemap.com/api/v3/landing-point/landing-point-geo.json | [V] |
| OSM `telecom=data_center` / `telecom=exchange` / `telecom=cable_landing_station` | 4 926 / 25 805 / 62 | 2026-12-14 | taginfo API | [V] |
| OSM `communication=line` / `telecom:medium=fibre` | 15 784 / 36 263 | 2026-12-14 | taginfo API | [V] |
| ATLAS (агрегатор ЦОД) | 18 110 ЦОД, из них 6 131 с координатами | 2026-12-11 | GitHub Ringmast4r | [V] (данные о себе), провенанс `[U]` |
| GeoNames | > 32 млн названий, > 13 млн объектов | — | https://www.geonames.org/about.html | [V] |

Наблюдения `[E]`:
- Ни один открытый источник не покрывает facilities полностью: в PDB 5 911, в OSM 4 926, у ATLAS 18 110 с непрозрачным происхождением.
- Покрытие landing stations в OSM — около 3 % от числа у TeleGeography: 62 из 1 893 по печатной карте или 62 из 1 930 по API на 2026-12-14.
- Расхождение 694 → 715 кабелей и 1 893 → 1 930 точек объясняется разными снимками (март и декабрь 2026) и разными объектами (печатная карта и живой сайт). Объём слоя кабелей указывать с датой снимка.
- Глобальный граф AS — около 80 тыс. узлов и сотен тысяч рёбер. Для backend и браузера это немного, проблема только в визуализации (зона performance и frontend).

#### A.5. Следствия для модели данных (эскиз)

1. **Происхождение и лицензия у каждой записи.** Без этого невозможно выполнить требования атрибуции, ShareAlike и запрет реэкспорта [E].
2. **Многоисточниковые сущности** (IXP, facility) хранятся как «canonical entity + source records», а не как слитая строка. Это нужно, чтобы не создавать Derivative Database из ODbL- и AUP-данных (см. D.3) [E].
3. **Уровни геоточности:** `exact_building | street | city | metro | country | schematic`.
4. **Сущность PoP** хранит `evidence[]` (netfac, netixlan, hostname, rtt) и `confidence`.

```sql
-- Эскиз, не финальная схема (финальная — у data-engineer / architect)
CREATE TABLE data_source (
  source_id        text PRIMARY KEY,          -- 'peeringdb','caida_asrel','tg_geocoded','osm','ipinfo_lite',...
  license_code     text NOT NULL,             -- 'PDB-AUP','CAIDA-PUBLIC-AUA','ODbL-1.0','CC-BY-SA-4.0','PROPRIETARY'
  commercial_use   text NOT NULL CHECK (commercial_use IN ('yes','permission','paid','no')),
  api_redistribution boolean NOT NULL,        -- можно ли отдавать поля через публичный API NetScope
  share_alike      boolean NOT NULL,
  attribution_text text
);
CREATE TABLE source_snapshot (
  snapshot_id   bigserial PRIMARY KEY,
  source_id     text REFERENCES data_source,
  fetched_at    timestamptz NOT NULL,
  source_version text,                        -- например, '20261201' для CAIDA
  checksum      text
);
CREATE TABLE entity_source_record (            -- связь канонической сущности с записью источника
  entity_type   text NOT NULL,                -- 'facility','ixp','cable','landing_point','pop',...
  entity_id     bigint NOT NULL,
  snapshot_id   bigint REFERENCES source_snapshot,
  source_key    text NOT NULL,                -- fac.id, slug кабеля, OSM way id ...
  geo_precision text,                         -- 'building','city','metro','country','schematic'
  confidence    real CHECK (confidence BETWEEN 0 AND 1),
  PRIMARY KEY (entity_type, entity_id, snapshot_id, source_key)
);
```

---

### Часть B. Источники инфраструктурных и геоданных

Обозначения в карточках: **Q1** — данные; **Q2** — API; **Q3** — ограничения; **Q4** — регистрация; **Q5** — платные тарифы; **Q6** — частота обновления; **Q7** — коммерческое использование; **Q8** — лицензия; **Q9** — локальное хранение; **Q10** — пригодность для production; **RT** — real-time или с задержкой; **Fmt** — формат и объём; **ToS** — ссылки.

#### B.1. PeeringDB

| | |
|---|---|
| Q1 | `org`, `net` (ASN, `info_type(s)`, политики, `irr_as_set`, `info_prefixes4/6`), `ix`, `ixlan` (MTU, `rs_asn`), `ixpfx`, `netixlan`, `fac` (адрес, lat/long, CLLI, `campus_id`, `region_continent`), `netfac`, `ixfac`, `carrier`, `carrierfac`, `campus`, `poc` [V] (`/api/fac/1`, `/api/ixlan/1`, Context7 fixtures; homepage stats) |
| Q2 | REST/JSON `https://www.peeringdb.com/api/<obj>`. Параметр `since=<unix ts>` — инкрементальная выборка, удалённые объекты выбираются через `status=deleted` [V]. `depth` 0–2 для списков, 0–4 для одиночных объектов; при большой глубине медленно [V] https://docs.peeringdb.com/api_specs/ |
| Q3 | Анонимно — **20 запросов в минуту на IP**. Повторяющиеся одинаковые анонимные запросы любого размера — **2 в минуту**; одинаковые с ответом больше 100 КБ — **1 в час**. Аутентифицированные запросы — **40 в минуту** «per user or organization (when an organizational API key is used)»: лимит считается на пользователя, а при org API-ключе — на организацию [V]. Рекомендации PeeringDB: пауза не меньше 2 с, батчи до 150 ASN в `asn__in`, свой User-Agent, локальный кеш [V] https://docs.peeringdb.com/howto/work_within_peeringdbs_query_limits/. Веб-интерфейс без авторизации — 120 запросов в минуту на IP, отдельно от API [S] |
| Q4 | Анонимный доступ есть. API-ключ (user или org; org-ключ привязан к e-mail) нужен для полной синхронизации, включая контакты [V] https://docs.peeringdb.com/howto/api_keys/ |
| Q5 | Нет. PeeringDB — сообщество, финансируется спонсорами [S] |
| Q6 | Изменения вносят сами сети, IXP и операторы ЦОД. Видны в API сразу. Импорт IX-F JSON (поля `ixf_net_count`, `ixf_last_import`) [V] |
| Q7 | **Ограничено.** AUP: используется только для «Internet operational purposes approved by PeeringDB». Сюда включены troubleshooting, abuse reporting и «Internet research and analysis». Исключены маркетинговые списки, «demographic mapping» и «any other commercial application». Bulk-передача третьим лицам — только с одобрения [V] https://www.peeringdb.com/aup. Документация PeeringDB прямо пишет, что AUP «prevents the database being used for commercial purposes» [V] https://docs.peeringdb.com/ |
| Q8 | Данные — «All Rights Reserved» плюс AUP; открытой лицензии нет. Код (peeringdb, peeringdb-py) — BSD-2-Clause, данные эта лицензия не покрывает [V]/[S] |
| Q9 | Технически да: официальный клиент `peeringdb-py` делает локальное зеркало. Юридически AUP запрещает «stored in a retrieval system» без разрешения, кроме одобренных операционных целей [V]. Значит, локальное зеркало легально только в рамках одобренной цели. |
| Q10 | Технически — **да** (стабильный API, инкрементальная синхронизация). Юридически для коммерческого продукта — **условно**: нужно письменное подтверждение от PeeringDB, что NetScope попадает в «operational / research and analysis», либо отдельное одобрение `[E]` |
| RT | Почти real-time (данные в API актуальны). На практике задержка равна интервалу синхронизации: 1–24 ч |
| Fmt | JSON. Общий объём не опубликован `[U]`. По оценке — десятки МБ в JSON `[E]` |
| ToS | AUP https://www.peeringdb.com/aup; public dumps https://public.peeringdb.com/ (там «By using this data, you agree to adhere to our AUP») [V] |

**Локальное зеркало через peeringdb-py** (Context7 `/peeringdb/peeringdb-py`) [V]:
- Бэкенд — Django ORM. По умолчанию `sqlite3` (`PDB_ORM_DB_ENGINE`), подойдёт любой движок, который поддерживает Django. Пример в документации — MySQL. PostgreSQL прямо не назван, но через Django возможен `[E]`.
- Начальная загрузка идёт из публичного кеша `PDB_SYNC_CACHE_URL=https://public.peeringdb.com`. Дальше `peeringdb sync` после первой полной синхронизации обновляет только изменённые объекты (`PDB_SYNC_LOOKBACK`).
- Документация CLI советует cron раз в сутки со случайным сдвигом. Страница howto говорит, что cron больше не нужен из-за «automatic synchronization process». Это противоречие; разрешить на этапе реализации `[U]`.
- `PDB_SYNC_ONLY` позволяет синхронизировать только нужные типы. Рекомендация — **не синхронизировать `poc`**: это персональные данные, а значит GDPR и объём AUP `[E]`.
- PeeringDB не рекомендует строить SQL-запросы к схеме зеркала: «the SQL data structure might change without notice» [V]. Для NetScope следствие такое: зеркало — это staging, а ETL перекладывает данные в собственную схему `[E]`.

**История:** у CAIDA есть архив ежедневных снапшотов PeeringDB с 2010-07-29, сейчас в JSON. Доступ через форму, условия — CAIDA Public AUA [V] https://www.caida.org/catalog/datasets/peeringdb/. Данные остаются данными PeeringDB, и её AUP тоже применяется `[E]`.

#### B.2. CAIDA

Общие условия:
- **Public AUA** (обновлена 2022-08-11): «limited, non-exclusive, non-transferable, non-assignable, and terminable license». Действует оговорка «No license is granted for any other purpose». Нужна цитата датасета и сообщение CAIDA о публикациях. Отдельного запрета на коммерческое использование в тексте нет, но нет и разрешения [V] https://www.caida.org/about/legal/aua/public_aua/.
- **Master AUA** (непубличные наборы): только «non-profit research, non-profit education, commercial internal testing and evaluation of the data» и цели правительства США. Для коммерческого использования нужна «full Commercial License from the UC San Diego Office of Innovation & Commercialization» или письменное разрешение руководства CAIDA [V] https://www.caida.org/about/legal/aua/.

| Набор | Q1 данные | Q2 доступ | Q6 частота | Fmt / объём | Q7–Q8 |
|---|---|---|---|---|---|
| **AS Relationships** serial-1 (с 1998) / serial-2 (с 2015-10) | p2c `<prov>\|<cust>\|-1`, p2p `<a>\|<b>\|0\|<source>`. Serial-2 добавляет вывод по traceroute (Ark, до 2018-08) и multilateral peering [V] | публичный листинг https://publicdata.caida.org/datasets/as-relationships/ (листинг открыт без формы на 2026-12-14 [V]) | ежемесячно; последний файл `20261201.as-rel2.txt.bz2` (2026-12-05) [V] | txt.bz2, **около 2 МБ** в месяц [V] | Public AUA |
| **AS Organizations (AS2Org)** | AS → `org_id`, `aut_name`, `opaque_id`, `source`; org → name, country [V] | publicdata + API `api.data.caida.org/as2org/v1` [V] | каталог говорит «quarterly» [V], но в листинге файлы **ежемесячные** (20261001, 20261101, 20261201) [V] | txt.gz 3,9 МБ, jsonl.gz 4,4 МБ [V] | Public AUA |
| **AS Rank** | ранг, customer cone, степени, организации, связи, история (`dateStart`/`dateEnd`) [V] | GraphQL `https://api.asrank.caida.org/v2/graphql` и REST-обёртка `/v2/restful/asns/...` [V] | топология ежемесячно; org и страна примерно раз в 3 месяца [V] https://asrank.caida.org/faq | JSON | лимиты и аутентификация не описаны `[U]`. Геолокация в AS Rank от NetAcuity (Digital Element) [V] — для коммерции дополнительная неопределённость `[E]` |
| **ITDK** | router-level топология, алиасы (MIDAR, iffinder, speedtrap), node→AS (bdrmapIT), геолокация узлов [V] | данные старше года — публично по Public AUA; новее — по запросу (академические исследователи, госорганы США, корпоративные члены CAIDA), обработка 2–3 рабочих дня [V]. Для коммерческого продукта «публично» = Public AUA без явного коммерческого разрешения `[E]` | периодически; публичные релизы 2025-03 и 2025-08, свежий 2026-03 — restricted [V] | объём в README релиза `[U]` | Public AUA для старых релизов |
| **IXPs** | слияние PeeringDB (status ok), PCH (active) и HE; IX, facilities, ix-facilities, ix-asns, локации GeoNames [V] | publicdata, каталог `2026/` обновлён 2026-12-10 [V] | регулярно `[U]` | JSONL [V] | Public AUA, **плюс** наследуются AUP PeeringDB и CC BY-NC-SA PCH `[E]` |
| **PeeringDB archive** | ежедневные снапшоты PDB [V] | форма | ежедневно | SQL/SQLite/JSON | Public AUA + AUP PeeringDB |

- **Q4:** для части наборов форма с данными пользователя; листинги publicdata открыты [V].
- **Q5:** членство в CAIDA или коммерческая лицензия UCSD OIC, цены не опубликованы `[U]`.
- **Q9:** локальное хранение разрешено в рамках лицензии. Передача третьим лицам — нет (non-transferable) `[E]`.
- **Q10:** технически да (стабильные файлы). Для коммерческого продукта — только после письменного подтверждения от `data-info@caida.org` `[E]`.
- **RT:** нет, задержка от одного месяца до года и больше.

#### B.3. PCH IXP Directory

| | |
|---|---|
| Q1 | Каталог IXP (статусы Active/Defunct/Planned/…), подсети peering LAN, участники подсетей [V] |
| Q2 | `https://www.pch.net/api/ixp/directory/(STATUS)` в JSON или CSV; `/api/ixp/subnets/IXP_ID` в JSON или CSV; `/api/ixp/subnet_details/IXP_ID?subnet=` только JSON [V] https://www.pch.net/ixp/data |
| Q3/Q4 | Лимиты не указаны `[U]`. Регистрация не нужна [V] |
| Q5 | Нет |
| Q6 | Сводка обновлена 2026-12-14 [V]. Частота датасета не указана `[U]` |
| Q7–Q8 | **NC-SA.** Страница датасетов: CC BY-NC-SA 3.0 Unported. Футер сайта: CC BY-NC-SA 4.0. Это внутреннее противоречие, но в обоих случаях **NonCommercial + ShareAlike** [V]. Какая версия применяется к данным API, страница не поясняет; при сомнениях она советует писать на info@pch.net [V]. Просьба сообщать PCH об использовании [V]. Для коммерческого NetScope версия не важна (обе NC); письменный запрос нужен, только если появится некоммерческая редакция `[E]` |
| Q9 | Разрешено в рамках CC, только некоммерчески |
| Q10 | Для коммерческого NetScope — **нет**. Можно использовать для внутренней сверки (QA) PeeringDB `[E]` |
| RT | Нет |

#### B.4. Euro-IX IXPDB и IX-F Member Export

| | |
|---|---|
| Q1 | IXPDB: «live public source» данных IXP — архитектура, участники, оборудование, ёмкость, утилизация, флаги трафика. Данные берутся из IX-F Member Export JSON (схемы 1.0 и 0.7) [V] https://ixpdb.euro-ix.net/en/ |
| Q2 | Заявлен «free API» `api.ixpdb.net` (Swagger `api.ixpdb.net/docs`) [V]. Состав эндпоинтов не удалось прочитать (SPA) `[U]`. Каждый IXP публикует свой IX-F JSON по URL; список IXP с экспортом — в IXPDB (фильтр `api=on`) [V] https://github.com/euro-ix/json-schemas |
| Q3/Q4 | Лимиты `[U]`. Регистрация для чтения, по-видимому, не нужна `[U]` |
| Q5 | Нет `[U]` |
| Q6 | Регулярный автоматический сбор у IXP [S] |
| Q7–Q8 | IXPDB: «© 2022 IXPDB. All Rights Reserved» и ссылка на AUP / Terms and Conditions; сам текст не найден `[U]`. Третьим лицам доступно «Near Real Time Mirror» без персональных данных [S] (Euro-IX privacy statement). У каждого IXP свои условия на IX-F JSON (например, у DE-CIX есть «API Terms of Use») [S] |
| Q9 | `[U]` |
| Q10 | Ценен как **авторитетный** источник членства (данные идут из IXP-менеджера). Перед использованием в production нужно письменно уточнить условия у ixpdb-admin@euro-ix.net `[E]` |
| RT | Близко к real-time для IXP с автоматическим экспортом [S] |

#### B.5. TeleGeography: Submarine Cable Map (публичная) и платные продукты

| | |
|---|---|
| Q1 | Публичный сайт: кабельные системы (длина, landing points, владельцы, поставщики, RFS, `is_planned`, URL) [V] (на примере `/api/v3/cable/2africa.json`: 45 000 км, 50 landing points, 8 владельцев). Геометрия — GeoJSON `FeatureCollection` с `MultiLineString` (`id`, `name`, `color`, `feature_id`) [V]; landing points — `Point` (`id`, `name`, `is_tbd`) на уровне города [V] |
| Q2 | Официального публичного API нет. JSON-эндпоинты сайта (`/api/v3/cable/cable-geo.json`, `/api/v3/landing-point/landing-point-geo.json`, `/api/v3/cable/all.json`, `/api/v3/cable/{id}.json`) — внутренний бэкенд фронтенда. Они не документированы и могут измениться без предупреждения `[E]` |
| Q3 | Встраивание запрещено: «not an embeddable resource» [V]. Отдельной страницы ToS о скрейпинге найти не удалось `[U]` |
| Q4 | Для просмотра — нет. Для данных — договор |
| Q5 | **Да.** Geocoded data — **годовая лицензия**: Submarine Cable Map dataset, Data Center (building level), Internet Exchange (building level), Cloud Infrastructure. Поставка — «JSON API» (GeoJSON/JSON) в S3 клиента (или по SFTP) при каждом обновлении карты [V] https://www2.telegeography.com/license-geocoded-map-data. Цена не публикуется, запрос через форму [V] (сам размер цены — `[U]`). Transport Networks Research Service (long-haul и подводные сети, ёмкость, цены, landing stations) — подписка «One price for your whole organization», цена по запросу [V]/[U] |
| Q6 | «Often»: аналитики отслеживают новые системы, landing points и вывод из эксплуатации [V] (FAQ). Печатная карта — раз в год (2026 — 30-е издание) [S] |
| Q7–Q8 | **Карты** (ссылки, URL, скриншоты): CC BY-SA 4.0 с обязательным указанием TeleGeography [V] https://www2.telegeography.com/license-telegeography-map. **Данные**: «Access to the underlying databases remains restricted to paying subscribers» [V]. Публичный GitHub-репозиторий больше не поддерживается [V] (FAQ). Его старые копии `cable-geo.json` и `landing-point-geo.json` распространялись по CC BY-NC-SA 3.0 [S] (цитата README в issue стороннего репозитория) — **некоммерческие и устаревшие** |
| Q9 | По платной лицензии — да (S3). Публичные JSON — права не предоставлены `[E]` |
| Q10 | Платный датасет — **да**, это де-факто отраслевой стандарт. Публичные эндпоинты и GitHub-копии для коммерческого production — **нет** `[E]` |
| RT | Нет. Задержка от дней до недель после публичных анонсов `[E]` |
| Fmt | `cable-geo.json` — 755 851 байт (736 features, 715 кабелей); `landing-point-geo.json` — 361 783 байта (1 930 точек); `all.json` — 715 записей `{id, name}` [V] (ответы API на 2026-12-14) |
| ToS | FAQ https://www2.telegeography.com/submarine-cable-faqs-frequently-asked-questions; лицензия карт https://www2.telegeography.com/license-telegeography-map |

#### B.6. Infrapedia

| | |
|---|---|
| Q1 | «Network and datacenter infrastructure atlas»: subsea, terrestrial, ЦОД, IXP. Данные добавляют сами операторы [S] |
| Q2 | Публичного API данных нет. Клиентский код `infrapedia/api-infrapedia` под MIT, это код, а не данные [S] |
| Q3 | Скачивание данных недоступно: «all KMZ information is stored and not available for download» [S] (FAQ) |
| Q4/Q5 | Регистрация для части функций `[U]`. Платные тарифы `[U]` |
| Q7–Q8 | ToS: неисключительная, непередаваемая, отзываемая лицензия на доступ к сайту; контент «not for resale»; защищённый контент только для личного использования без письменного разрешения [S] https://www.infrapedia.com/terms-and-conditions |
| Q9–Q10 | **Нет.** Годится только как ручной справочник для аналитиков `[E]` |

#### B.7. OpenStreetMap (telecom-объекты)

| | |
|---|---|
| Q1 | Теги [V] (https://wiki.openstreetmap.org/wiki/Telecoms): `telecom=data_center` (и `building=data_center`), `telecom=exchange`, `telecom=internet_exchange`, `telecom=cable_landing_station`, `telecom=connection_point/distribution_point`; кабели `communication=line` + `location=underground/overhead/underwater` (для подводных — `submarine=yes` или `seamark:type=cable_submarine`); `telecom:medium=fibre/copper`; `man_made=street_cabinet/manhole` + `utility=telecom`; мачты и башни. Счётчики — в A.4 |
| Q2 | Нет единого API данных для массовых выборок. Способы: planet-дампы, региональные экстракты (Geofabrik и др.), Overpass для небольших выборок `[S]` |
| Q3 | Официальные тайлы OSMF «not intended for commercial use», при интенсивном использовании нужен свой tile-сервер [V] (Licence FAQ) |
| Q4/Q5 | Нет / нет |
| Q6 | Planet — **еженедельно** (PBF около 90 ГБ) [V] https://planet.openstreetmap.org/; есть каталог `replication/` с diff-файлами [V] (минутные, часовые и суточные diff — `[S]`) |
| Q7–Q8 | **ODbL 1.0** — коммерческое использование разрешено [V]. **Share-alike:** публично используемая Derivative Database должна остаться под ODbL. Внутреннее использование — не «Public Use» [V]. Collective Database не распространяет share-alike на независимые наборы [V]. **Produced Work** (карта, тайлы, приложение) можно лицензировать как угодно. Но получатель вправе запросить копию использованных данных и любых Derivative Database; если OSM-данные не менялись, достаточно указать на openstreetmap.org [V]. Атрибуция «© OpenStreetMap contributors» со ссылкой на /copyright обязательна и для Produced Work [V] |
| Q9 | Да |
| Q10 | Да, это зрелая экосистема. Для telecom-слоя покрытие фрагментарное (A.4): 62 landing stations против 1 893–1 930 у TeleGeography `[E]` |
| RT | Почти real-time через diff-файлы `[S]` |
| ToS | https://osmfoundation.org/wiki/Licence/Licence_and_Legal_FAQ; https://www.openstreetmap.org/copyright |

**Последствия ODbL для производной БД NetScope** [V] по Collective Database Guideline (https://osmfoundation.org/wiki/Licence/Community_Guidelines/Collective_Database_Guideline_Guideline) и `[E]`:
- Данные «независимы» (share-alike на не-OSM часть не распространяется), если наборы не ссылаются друг на друга, либо не-OSM данные полностью заменяют тип геометрии или данных для объекта в «regional cut», либо добавляют новый тип объектов без OSM-данных.
- «Reference» включает ключ БД и любой join, в том числе ради производительности [V].
- **Слияние или дедупликация** проприетарного списка с OSM-объектами guideline не покрывает. При публичном использовании проприетарные данные могут попасть под ODbL [V].
- Для NetScope: OSM-facilities, OSM-кабели и OSM-landing stations нужно держать в **отдельных слоях или таблицах**, без построчного слияния с PeeringDB и TeleGeography. Нельзя «обогащать» записи PeeringDB координатами из OSM, если результат отдаётся наружу. Иначе возникает конфликт: ODbL требует открыть производную БД, а AUP PeeringDB и лицензия TeleGeography это запрещают `[E]` → вопрос к юристу.

#### B.8. OpenInfraMap

| | |
|---|---|
| Q1 | Визуализация инфраструктуры (энергетика, телеком и др.) из OSM: «sourced directly from OpenStreetMap» [V] https://openinframap.org/about |
| Q2 | API нет. Есть тайлы (векторные, через tegola по репозиторию), политики для третьих лиц нет `[U]` |
| Q7–Q8 | Данные — ODbL (OSM). Аналитика OpenInfraMap — CC BY. Морские регионы — MarineRegions.org, CC BY [V]. Код — BSD-3-Clause [V] |
| Q9–Q10 | Тайлы как production-зависимость — **нет** (политики и SLA нет) `[E]`. Как образец пайплайна OSM → тайлы — полезно (open source) |

#### B.9. Наземная оптика: что вообще существует в открытом доступе

| Источник | Покрытие | Доступ / формат | Лицензия | Оценка |
|---|---|---|---|---|
| OSM (`communication=line`, `telecom:medium=fibre`) | глобально, но фрагментарно (15 784 / 36 263 объектов) [V] | PBF/Overpass | ODbL [V] | лучший открытый глобальный вариант, но неполный |
| **ITU Broadband Maps / Interactive Transmission Maps** (bbmaps.itu.int) | национальные backbone-сети (оптика, микроволновые линии, земные станции); публичная версия — только валидированные данные; полная (TIES) — под паролем [S] | веб-карта, WMS-слои, каталог слоёв `/api/getLayerCatalog`, словарь данных [S] | Отдельных условий подсайта не найдено `[U]`. Общие условия ITU: скачивать и использовать контент можно для «personal, educational, or non-commercial purposes»; коммерческое использование — с письменного разрешения ITU. Условия подсайта, если они есть, имеют приоритет [V]. `llms.txt` BBmaps: «Attribution required»; сторонние слои сохраняют свои условия; слой ЦОД берётся из PeeringDB (значит, AUP PeeringDB) и Microsoft Cloud [S]. Подводные кабели в ITU Interactive Transmission Maps — данные TeleGeography (флаер ITU) [S] | **некоммерческое по умолчанию**; только визуальная сверка до письменного ответа ITU |
| **AfTerFibre** (NSRC) | наземная оптика Африки, по оценке 2019 года «примерно на 70 % полная» [S] | CSV/SHP/KML/GeoJSON [S]; сайт переехал: afterfibre.nsrc.org → 307 → afterfibre.opentelecomdata.org (SPA) [V] | CC BY 4.0 — только по странице EU Africa Knowledge Platform [S]; на сайте проекта лицензия в тексте не видна `[U]`; по старому посту автора у части изображений (Flickr) статус прав неясен [S] | **условно**: использовать только после подтверждения лицензии на странице проекта или письменного ответа NSRC |
| **Open Fibre Data Standard (OFDS)** | стандарт (JSON/GeoJSON/CSV), развивается при поддержке Internet Society [S] | — | реестра опубликованных наборов не найдено [S] | потенциально важен для будущего импорта |
| **Internet Atlas** (UW-Madison, Barford) / InterTubes | long-haul оптика США, более 1,4 тыс. карт сетей (данные 2014–2017) [S] | детальный доступ по аккаунтам для исследователей [S] | академический доступ `[U]` | не для коммерции |
| Wikipedia / Wikidata (списки проектов) | текстовые и частично структурированные данные | SPARQL | Wikidata CC0 [V] | только атрибутика, не геометрия |
| Карты операторов (PDF/KMZ на сайтах) | отдельные сети | ручной сбор | проприетарные | ручная сверка, без копирования геометрии |
| TeleGeography Transport Networks | long-haul + подводные | подписка | проприетарная | платно, цена `[U]` |

Вывод `[E]`: слой terrestrial fiber в MVP **не реализуем** с достаточным качеством. Phase 2+: OSM-слой с пометкой «community-mapped, incomplete» плюс региональные открытые наборы (AfTerFibre — после подтверждения лицензии). Confidence — `low`.

#### B.10. Коммерческие базы ЦОД и кабелей

| Продукт | Что даёт | Цена | Лицензия / ограничения | Метка |
|---|---|---|---|---|
| TeleGeography Geocoded Data License | кабели, landing points, ЦОД и IXP на уровне здания, облачные регионы; JSON/GeoJSON в S3 | по запросу (годовая) | «use … for interactive maps, data visualizations» [V]; объём реэкспорта `[U]` | [V]/[U] |
| TeleGeography Data Center Research Service | рынок колокации, площадки, цены | по запросу, без ограничения числа пользователей | проприетарная | [S]/[U] |
| Data Center Map (datacentermap.com) | Data Explorer: экспорт KMZ/KML/SHP/CSV/GeoJSON; в демо — 3 записи; API «available later»; данные продаются через партнёрства с университетами и со скидкой исследователям | не опубликована | проприетарная | [S]/[U] |
| DC Hub | платформа ЦОД | Pro $1 188/год, Enterprise $5 990/год, институциональный от $3 000/год (маркетинговая страница вендора) | права на реэкспорт `[U]` | [S] |
| ATLAS (Ringmast4r/Global-Data-Center-Map) | 18 110 ЦОД, 4 180 операторов, 152 страны, 6 131 с координатами | бесплатно с атрибуцией | источники — «open sources» без перечня; скрипты сбора не опубликованы [V] | провенанс `[U]` → **не использовать** (риск чужих прав) |

#### B.11. GeoNames

| | |
|---|---|
| Q1 | Gazetteer: более 32 млн названий, более 13 млн объектов; города, админ-деления, альтернативные названия, почтовые индексы [V] |
| Q2 | Web services (search, reverse geocoding и др.) [V] |
| Q3 | Бесплатно: **10 000 кредитов в сутки и 1 000 в час** на приложение (`username`) [V] https://www.geonames.org/export/ |
| Q4 | Аккаунт (`username`) для web services `[V]`/`[S]` |
| Q5 | Premium web services: «Best Price» от 40 € за 100 тыс. кредитов (99 % uptime) до 300 € за 25 млн; «Best Availability» 250 € за 1 млн и 500 € за 5 млн (99,9 %, SLA) [V] https://www.geonames.org/commercial-webservices.html. Premium Data Subscription — цена не указана `[U]` |
| Q6 | Дампы (`allCountries.zip`, `cities*`, по странам) — **ежедневно** [V] |
| Q7–Q8 | **CC BY 4.0**: «This work is licensed under a Creative Commons Attribution 4.0 License», ссылка на creativecommons.org/licenses/by/4.0/ [V] https://www.geonames.org/about.html. Страница `/export/` называет лицензию просто «cc-by» и разрешает коммерческое использование [V] https://www.geonames.org/export/. Нужна атрибуция GeoNames |
| Q9–Q10 | Да. Для production — локальные дампы, не бесплатный web service `[E]` |
| RT | Неприменимо (справочник) |

#### B.12. Natural Earth, Wikidata, Overture (базовые геослои)

| Источник | Данные | Лицензия | Q7 | Комментарий |
|---|---|---|---|---|
| **Natural Earth** | векторные и растровые базовые слои (границы, береговые линии, населённые пункты) 1:10m/50m/110m | **Public domain**, атрибуция «unnecessary» (предлагаемая: «Made with Natural Earth») [V] https://www.naturalearthdata.com/about/terms-of-use/ | да | лучший выбор для базовой карты и мелкого масштаба |
| **Wikidata** | структурированные данные о кабелях, IXP, ЦОД, городах | **CC0** (structured data) [V] https://www.wikidata.org/wiki/Wikidata:Licensing | да | хорош для обогащения: названия, ссылки, даты |
| **Overture Maps** | Divisions (адм. границы), Places, Buildings, Transportation | Divisions, Buildings, Transportation, Base — **ODbL**; Places — CDLA-Permissive-2.0 / Apache-2.0 / CC0 по источникам [V] https://docs.overturemaps.org/attribution/ | да | альтернатива для reverse geocoding; ODbL — те же правила, что у OSM |

#### B.13. MaxMind GeoLite (GeoLite2)

| | |
|---|---|
| Q1 | GeoLite City, Country, ASN [V] |
| Q2 | Загрузка `.mmdb`/CSV (30 загрузок в сутки) и GeoLite web service (**1 000 запросов в сутки** на сервис) [V] https://dev.maxmind.com/geoip/geolite2-free-geolocation-data/ |
| Q3 | Точность: радиус «от нескольких км до 1 000 км»; нельзя определять конкретный адрес или домохозяйство [V] |
| Q4 | **Аккаунт и license key обязательны** [V] |
| Q5 | GeoIP (платные) — точнее и с дополнительными полями. **Commercial GeoLite License:** City (вкл. ASN и Country) **$10 000**, Country $5 000, ASN $5 000 — на год, для одного продукта, «where you will not share the GeoLite Data with any third parties». В примерах «sharing» названы показ пар «IP → местоположение» и агрегатов третьим лицам; для таких случаев — котировка через enterprise@maxmind.com [V] https://www.maxmind.com/en/commercial-geolite-license. Эта страница описывает только коммерческую лицензию и не упоминает бесплатную EULA и CC BY-SA 4.0 [V]. Для включения в продукт для пользователей нужна отдельная **Commercial Redistribution License**, по одной на каждый продукт [V] https://support.maxmind.com/knowledge-base/articles/commercial-license-for-geolite |
| Q6 | Дважды в неделю (вторник и пятница) [S] (поисковая выдача по dev.maxmind.com); MaxMind советует проверять несколько раз в день [V] |
| Q7–Q8 | **EULA (редакция от 12.02.2026)** [V] https://www.maxmind.com/en/geolite2/eula: копирайтные элементы — по CC BY-SA 4.0 («those copyrightable elements are governed by the Creative Commons License», §3); плюс лицензия для «your own internal business purposes». §6.1: «Except as explicitly permitted by the Creative Commons License, you will not disclose the Services to any third party» без письменного согласия MaxMind [V]. CC BY-SA 4.0 сама разрешает Share с атрибуцией и ShareAlike. Значит, публичный показ в рамках CC формально не запрещён. Но что из GeoLite охраняется копирайтом (и попадает под CC), а что — нет (и остаётся под §6.1), EULA не уточняет: это вопрос для юриста `[U]`. **Старые версии нужно удалять в течение 30 дней** после выхода новой (§6.3). MaxMind может в любой момент перестать давать данные бесплатно (§9) или прекратить лицензию. Обязательная атрибуция («This product includes GeoLite Data created by MaxMind…») |
| Q9 | Да, с обязательством обновлять и удалять |
| Q10 | Для внутренней аналитики — да. Для **публичного показа геолокации хопов** — **условно или рискованно** `[E]`. Страница цен Commercial GeoLite относит такой показ к отдельной котировке. EULA §6.1 отсылает к CC BY-SA 4.0, которая показ с атрибуцией допускает. Позиция MaxMind для бесплатной EULA однозначно не сформулирована: до юридической оценки или письменного ответа MaxMind считать показ рискованным |
| RT | Нет (дважды в неделю) |

#### B.14. IPinfo (бесплатный IPinfo Lite и платные тарифы)

| | |
|---|---|
| Q1 | Lite: ASN, AS name, AS domain, страна, континент [V] https://ipinfo.io/lite |
| Q2 | API `https://api.ipinfo.io/lite/<ip>?token=` — «without usage limits»; загрузки CSV/MMDB/JSON/Parquet [V] |
| Q4 | Нужен токен (регистрация, без карты) [V] |
| Q5 | Core $26/мес (город, 150 тыс. запросов), Plus $68/мес, Max $212/мес, Enterprise — индивидуально. **Скачивание баз в платных self-serve тарифах недоступно**, от $1 000/мес через продажи [V] https://ipinfo.io/pricing |
| Q6 | Ежедневно (каждые 24 ч) [V] |
| Q7–Q8 | **CC BY-SA 4.0.** «Freely use and incorporate the data into commercial and non-commercial applications»; атрибуция «IP address data is powered by IPinfo» [V] |
| Q9–Q10 | Да / да (для уровня страны и ASN) |
| RT | Задержка не больше 24 ч |

#### B.15. IP2Location LITE

| | |
|---|---|
| Q1 | DB1 (страна) … DB11 (город, координаты, ZIP, часовой пояс), ASN LITE, IP2Proxy LITE (PX1/PX10) [V] |
| Q4 | Бесплатный аккаунт; загрузки перенесены на ip2location.com [V] |
| Q6 | В ToS не зафиксирована; Hexasoft может менять расписание [V]. Ежемесячно — `[S]` |
| Q7–Q8 | Два режима (LITE Database License Agreement, Version 1.1, дата не указана) [V] https://lite.ip2location.com/terms-of-use: <br>**(1) «CC BY-SA 4.0 Databases»** — IP2Location LITE DB1 и DB11, IP2Proxy LITE PX1 и PX10, ASN LITE «in all formats and versions» (CSV, BIN, CIDR, MMDB). По §2 они «governed exclusively by» CC BY-SA 4.0: соглашение на них не распространяется (определение «LITE Databases» в §1(d) их прямо исключает). Коммерческое использование разрешено, нужны атрибуция и ShareAlike по CC BY-SA 4.0 [V]. <br>**(2) Остальные LITE-базы** (например, DB3–DB9) — проприетарная непередаваемая отзываемая лицензия Hexasoft. Условия: заметная атрибуция (шрифт не меньше 10px, ссылка без `nofollow`, `sponsored`, `ugc`; §3); BIN — только внутри Derivative Work; «Under no circumstances may the CSV, text, or database dump formats be redistributed» (§5(b)); **§5(c)** запрещает API, lookup-сервис или информационный сервис, «whose primary commercial or functional purpose is to provide IP geolocation, proxy/VPN detection, or ASN data to third parties»; §5(d) запрещает составные IP-базы на продажу. Показ локальных результатов конечным пользователям внутри продукта разрешён (§5(a)) [V]. <br>Условия аккаунта ip2location.com для скачивания не проверялись `[U]` |
| Q10 | Да — **только для CC BY-SA-баз** (DB1, DB11, ASN LITE), с атрибуцией и ShareAlike. Базы режима (2) в NetScope не брать: карта с геолокацией хопов — не «primary purpose» по §5(c), но если публичный API Phase 3 станет «lookup service», риск реален `[E]`. Рекомендуемую формулировку атрибуции из §3 использовать и для CC-баз как хорошую практику `[E]` |

#### B.16. DB-IP Lite

| | |
|---|---|
| Q1 | IP to Country / City (страна, регион, город, lat/long) / ASN Lite [V] |
| Q2 | Только загрузка CSV/MMDB (City Lite: CSV 635,3 МБ, MMDB 119,5 МБ) [V] https://db-ip.com/db/download/ip-to-city-lite |
| Q4 | Регистрация не требуется, только согласие с лицензией [V] |
| Q6 | **Ежемесячно** (текущий релиз — декабрь 2026) [V] |
| Q7–Q8 | **CC BY 4.0** (коммерческое разрешено по самой лицензии); атрибуция DB-IP.com и ссылка на страницах, где используются результаты [V] |
| Q10 | Да. Это самый permissive вариант на уровне города, но с пониженными точностью и покрытием [V] |

#### B.17. iptoasn.com

| | |
|---|---|
| Q1 | IP-диапазон → ASN, страна, описание AS (v4, v6, combined) [V] https://iptoasn.com/ |
| Q2 | Публичный API **закрыт**; есть open-source `iptoasn-webservice` для своего сервера [V] |
| Q6 | **Ежечасно** [V] |
| Q7–Q8 | **PDDL 1.0** (public domain) [V] |
| Q10 | Да. Простой fallback для IP → ASN без лицензионных обременений |

#### B.18. RIPE IPmap

| | |
|---|---|
| Q1 | Геолокация IP, в том числе инфраструктурных. Движки: `single-radius`/`latency` (RTT через RIPE Atlas), `reverse-dns` (CAIDA `sc_hoiho`), `crowdsourced`, `ixp` (PeeringDB), `simple-anycast`, `worlds` (GeoNames и Natural Earth) [V] https://ipmap.ripe.net/docs/01.manual/ |
| Q2 | `https://ipmap-api.ripe.net/v1/locate/{ip}[/best\|/partials]`, `/v1/locate/all?resources=`, `/v1/crowdsource/{ip}` (GET/POST), `/v1/worlds/reverse/{lat}/{lon}`; фильтр `engines=` [V] https://ipmap.ripe.net/docs/02.api-reference. **Ежедневные полные дампы** CSV (лучшая локация на IP) на `ftp.ripe.net/ripe/ipmap/` [V] |
| Q3 | Лимиты не опубликованы `[U]`. Score — «NOT an accuracy factor» [V] |
| Q4 | Нет; просят передавать параметр `client` [V] |
| Q7–Q8 | Действуют «RIPE NCC Website and Publicly Available RIPE NCC Services Terms of Service» [V] https://www.ripe.net/about-us/legal/terms-of-service. Ст. 3.5 полностью: пользователь не должен «re-package, download, compile, re-distribute or re-Use any or all of the data … unless this is permitted as part of their Use of the Website or the particular Publicly Available RIPE NCC Service». Ст. 2.2: дополнительные условия конкретного сервиса имеют приоритет над ToS. Ст. 3.4: реклама, direct marketing и маркетинговые исследования — только с письменного разрешения [V]. На страницах IPmap отдельных условий для API и дампов не найдено `[U]`. Значит, ToS **не даёт явного права** на коммерческую редистрибуцию данных IPmap, но и не запрещает её однозначно: всё зависит от того, что «permitted as part of» сервиса. Для RIS такое право есть явно: отзываемое разрешение по умолчанию, в том числе для «paid services, products, reports, or any other derivative» и для упаковки RIS вместе с другими данными в коммерческий продукт. Условия: принять ToS и указать атрибуцию (логотип, ссылка на ripe.net/ris, boilerplate) [V]. **Для IPmap аналога не найдено** — нужно письменное разрешение RIPE NCC |
| Q10 | Технически — да (лучшее открытое средство для инфраструктурных IP; по академическому сравнению `single-radius` точнее коммерческих БД на core-IP [S]). Юридически — запросить подтверждение у atlas@ripe.net `[E]` |
| RT | API по запросу (single-radius может запустить новые измерения [S]); дампы — ежедневно |

#### B.19. Geofeeds (RFC 8805 / RFC 9632)

- Операторы сами публикуют геолокацию своих префиксов в CSV (`prefix,country,region,city,…`). Ссылка на файл — атрибут `geofeed:` (или `remarks: Geofeed …`) в `inetnum`. Возможна RPKI-подпись [V] https://www.rfc-editor.org/rfc/rfc9632.html.
- Для массового сбора RFC рекомендует FTP-дампы RIR, а не WHOIS или RDAP, и забирать файлы не чаще раза в неделю, если HTTP `Expires` не говорит иное [V].
- Лицензии на сами geofeed-файлы обычно не указаны `[U]`. Это самодекларация оператора, высокая ценность для «authoritative» confidence `[E]`.

#### B.20. RIR delegated statistics

| | |
|---|---|
| Q1 | Распределение ASN, IPv4 и IPv6 по RIR и странам; extended-формат с `opaque-id` (держатель) [V] |
| Q2 | Файлы: `registry\|cc\|type\|start\|value\|date\|status[\|opaque-id]`, статусы `allocated`/`assigned` (в extended также available и reserved — `[S]`) [V] https://ftp.ripe.net/pub/stats/ripencc/RIR-Statistics-Exchange-Format.txt; сводный NRO: `https://ftp.ripe.net/pub/stats/ripencc/nro-stats/latest/nro-delegated-stats` [V] |
| Q6 | **Ежедневно**; выкладываются в течение 3 рабочих дней [V] |
| Q7–Q8 | Условия на странице NRO не указаны [V]. Формальная лицензия `[U]`. Данные публикуются для общего использования, риск низкий `[E]` |
| Q10 | Да. Основа справочника ASN и страны регистрации |

#### B.21. RDAP / WHOIS

| | |
|---|---|
| Q1 | Регистрационные данные IP, ASN, организаций, контактов |
| Q2 | RDAP (JSON) у каждого RIR; bootstrap-файлы IANA (RFC 9224). Публичный redirector rdap.org ограничен «10 requests in 10 seconds» (Cloudflare), при превышении 429; для production рекомендуют собственный клиент с bootstrap [V] https://about.rdap.org/ |
| Q3 | **RIPE DB AUP:** запросы к персональным данным — 1 000 за 24 ч на IP или аккаунт (20 000 на proxy IP); копирование значительной части БД — только с согласия RIPE NCC; обход лимитов приводит к блокировке [V] https://docs.db.ripe.net/RIPE-Database-Acceptable-Use-Policy/. **ARIN:** RDAP получил полноценный поиск (2025) [S]; числовые лимиты не опубликованы `[U]`. **ARIN Bulk Whois** — только для «Internet operational or technical research purposes»; редистрибуция запрещена; производные данные — только с письменного разрешения [S] |
| Q6/RT | Real-time по запросу |
| Q7–Q8 | Отдельные ToS каждого RIR; персональные данные подпадают под GDPR `[E]` |
| Q10 | Да, для запросов по требованию с кешированием. **Не** для массовой выгрузки |

#### B.22. Cloudflare Radar

| | |
|---|---|
| Q1 | Трафик, атаки, outages, BGP (в том числе hijacks и leaks), сущности ASN (`/radar/entities/asns/{asn}`, `/rel` — связи provider-customer и peer, `/as_set` — IRR AS-SET) [S]. Раздел Routing использует данные RouteViews (CC BY 4.0) и CAIDA AS2Org и AS relationships [S] |
| Q2 | REST API; **API-токен** с правом Account → Radar → Read [V] https://developers.cloudflare.com/radar/get-started/first-request/ |
| Q3 | Глобальный лимит Cloudflare API: 1 200 запросов за 5 минут на пользователя [V] https://developers.cloudflare.com/fundamentals/api/reference/limits/ |
| Q5 | API бесплатный [V] |
| Q7–Q8 | **Данные Radar API — CC BY-NC 4.0**: «Data available via Radar API endpoints is made available under the CC BY-NC 4.0 license» [V] https://developers.cloudflare.com/radar/. Определения «commercial use» у Cloudflare нет [V]. Остальное — только по поисковой выдаче `radar.cloudflare.com/about` (напрямую 403) [S]: прямые загрузки с radar.cloudflare.com — тоже CC BY-NC 4.0; встраиваемые и скачиваемые графики — CC BY 4.0; исключения — через radar@cloudflare.com. **Чужие данные внутри Radar** [S]: раздел Routing — RouteViews (CC BY 4.0), раздел AS — данные CAIDA (по AUA), часть данных — PeeringDB и APNIC. Вывод «Radar = CC BY-NC» не переносится на эти слои автоматически. Брать их нужно из первоисточников и на их условиях, а не через Radar API |
| Q10 | Для коммерческого NetScope **данные API — нет**. Встраивание графиков с атрибуцией — возможно (CC BY 4.0, `[S]`). Нужные базовые данные (RouteViews, CAIDA, PeeringDB) — напрямую у первоисточников `[E]` |
| RT | Почти real-time (референс обновляет outage-данные каждые 15 минут [V] map.kmcd.dev) |

#### B.23. Прочие релевантные

| Источник | Данные | Лицензия / доступ | Оценка |
|---|---|---|---|
| **ASdb** (Stanford ESRG) | классификация AS по NAICS (top-level точность 93 %); снапшот 2026-03-22 [S] | «for research use»; явная лицензия не найдена `[U]` | для роли ISP; коммерческие права нужно уточнить |
| **APNIC aspop** | оценка числа пользователей на AS (погрешность около 20 %, усреднение за 60 дней) [S] https://stats.labs.apnic.net/aspop | лицензия не найдена `[U]` | для веса «eyeball ISP», нужно спросить APNIC Labs |
| CAIDA AS Classification | legacy, загрузка удалена [S] | — | не использовать |
| Hurricane Electric BGP Toolkit, bgp.tools, RIPEstat, RIS, RouteViews | маршрутизация и IX-членство | см. отчёт routing-engineer | зависимость |

---

### Часть C. Сводная таблица (формат ТЗ, расширенный)

Сокращения: **Comm.** — коммерческое использование (Да / Разреш. = нужно письменное разрешение / Платно / Нет); **Store** — локальное хранение; **Prod** — пригодность для production; **RT** — real-time.

| Source | Data | API | Update Frequency | Cost | License | Usage в NetScope | Comm. | Store | Prod | RT |
|---|---|---|---|---|---|---|---|---|---|---|
| PeeringDB | IX, IX LAN/prefix, members, facilities, campus, carriers, net↔fac | REST, `since`; анонимно 20/мин на IP (одинаковые запросы 2/мин, одинаковые > 100 КБ 1/ч); аутентифицированно 40/мин на пользователя или организацию (org-ключ) | непрерывно (самодекларация) | бесплатно | AUP, All Rights Reserved | слои IXP и ЦОД, PoP-вывод, IXP-хопы | **Разреш.** (AUP исключает commercial application) | по AUP — только в одобренных целях | технически да | почти (1–24 ч) |
| CAIDA AS Relationships | p2c/p2p AS-связи | файлы | ежемесячно (20261201) | бесплатно | Public AUA | граф AS, анализ зависимостей | **Разреш.** | да (без передачи) | условно | нет (месяц) |
| CAIDA AS2Org | AS → организация | файлы + API | ежемесячно (листинг) | бесплатно | Public AUA | группировка siblings | **Разреш.** | да | условно | нет |
| CAIDA AS Rank | ранг, cone, связи, история | GraphQL/REST | ежемесячно / раз в 3 мес. | бесплатно | AUA `[U]` | ранжирование AS, backbone | **Разреш.** | `[U]` | условно | нет |
| CAIDA ITDK | router-level топология и геолокация | файлы | периодически, публично с задержкой больше года | бесплатно / членство | Public AUA / restricted | исследование, Phase 3 | **Разреш.** | да | нет (устаревает) | нет |
| PCH IXP Directory | IXP, подсети, участники | REST JSON/CSV | `[U]` | бесплатно | CC BY-NC-SA 3.0/4.0 | только внутренняя сверка | **Нет** | да (NC) | нет | нет |
| Euro-IX IXPDB / IX-F | членство и ёмкость IXP из IXP-менеджеров | REST (Swagger) + JSON у IXP | автоматически, почти RT | бесплатно | All Rights Reserved + T&C `[U]` | авторитетное членство IXP | `[U]` | `[U]` | условно | почти |
| TeleGeography SCM (публичный сайт) | кабели, landing points (город) | недокументированные JSON | «often» | бесплатно (просмотр) | карты CC BY-SA 4.0; данные не лицензированы | ссылка или скриншот с атрибуцией | **Нет** (данные) | нет | нет | нет |
| TeleGeography Geocoded Data | кабели, LP, ЦОД и IX (здание), облака | JSON/GeoJSON в S3 | при каждом обновлении карты | годовая, цена `[U]` | проприетарная | основной слой подводных кабелей | **Платно** | да (по договору) | да | нет (дни–недели) |
| TeleGeography Transport Networks | long-haul, ёмкость, цены | веб, выгрузки | `[U]` | подписка `[U]` | проприетарная | Phase 3, backbone | **Платно** | по договору | да | нет |
| Infrapedia | subsea, terrestrial, ЦОД | нет | `[U]` | `[U]` | ToS: not for resale, личное использование | ручная сверка | **Нет** | нет | нет | нет |
| OpenStreetMap | telecom-объекты, кабели, ЦОД, landing stations | дампы, Overpass | еженедельно (planet) + diff | бесплатно | ODbL 1.0 | отдельный слой community-mapped | Да (share-alike) | да | да | почти (diff) |
| OpenInfraMap | визуализация OSM-инфраструктуры | тайлы без политики | `[U]` | бесплатно | ODbL (данные), CC BY (аналитика) | образец пайплайна | Да (данные OSM) | — | нет (тайлы) | — |
| ITU BBmaps | национальные backbone | веб, WMS | `[U]` | бесплатно (публ.) | условия подсайта `[U]`; общие условия ITU — некоммерческое по умолчанию [V] | визуальная сверка | **Нет** без письменного разрешения ITU [V] | `[U]` | нет | нет |
| AfTerFibre | наземная оптика Африки | файлы | нерегулярно | бесплатно | CC BY 4.0 [S] (на сайте проекта не подтверждено `[U]`) | региональный слой Phase 2 после проверки лицензии | `[U]` (по вторичному источнику — да) | да | условно | нет |
| Datacentermap / DC Hub / TG DC Research | ЦОД | экспорт (API позже) | `[U]` | по запросу / $1,2–6 тыс. в год [S] | проприетарная | опция: полнота слоя ЦОД | **Платно** | по договору | да | нет |
| GeoNames | gazetteer, города | web services + дампы | ежедневно (дампы) | бесплатно; premium 40–500 € | CC BY 4.0 | геокодинг, нормализация metro | Да | да | да (дампы) | — |
| Natural Earth | базовые слои | файлы | редко | бесплатно | Public domain | базовая карта | Да | да | да | — |
| Wikidata | кабели, IXP, ЦОД (атрибуты) | SPARQL, дампы | непрерывно | бесплатно | CC0 | обогащение | Да | да | да | почти |
| MaxMind GeoLite | IP → город, страна, ASN | mmdb/CSV, web service 1 000/сутки | 2 раза в неделю [S] | бесплатно; Commercial $5–10 тыс./год | EULA (CC BY-SA 4.0 + internal use) | внутренняя аналитика | показ третьим лицам — **юридически неясно** (EULA §6.1 ↔ CC BY-SA; Commercial GeoLite относит показ к котировке) `[U]` | да (удалять через 30 дней) | условно | нет |
| IPinfo Lite | IP → страна, ASN | API без лимита + загрузка | ежедневно | бесплатно; платные $26–212/мес | CC BY-SA 4.0 | основной IP → страна и ASN | Да (атрибуция, SA) | да | да | ≤ 24 ч |
| IP2Location LITE | IP → город (DB11), ASN, proxy | загрузка | ежемесячно [S] | бесплатно | DB1/DB11/PX1/PX10/ASN — только CC BY-SA 4.0; прочие LITE — проприетарное соглашение (§5(b) CSV, §5(c) competing services) | резерв для городского уровня (только CC-базы) | Да (CC-базы: атрибуция + SA); прочие — условно | да | да (CC-базы) | нет |
| DB-IP Lite | IP → город, страна, ASN | загрузка | ежемесячно | бесплатно | CC BY 4.0 | IP → город по умолчанию | Да | да | да | нет |
| iptoasn | IP → ASN, страна | загрузка (API закрыт) | ежечасно | бесплатно | PDDL 1.0 | fallback IP → ASN | Да | да | да | почти |
| RIPE IPmap | геолокация инфраструктурных IP | REST + ежедневные дампы | дампы ежедневно; API по запросу | бесплатно | RIPE NCC ToS (ст. 3.5 — «unless permitted as part of» сервиса; явного права на редистрибуцию нет) | геолокация хопов traceroute | **Разреш.** `[U]` | `[U]` | условно | по запросу |
| Geofeeds (RFC 8805/9632) | геолокация префиксов от операторов | HTTPS CSV по ссылке из inetnum | не чаще недели | бесплатно | обычно не указана `[U]` | authoritative-сигнал | `[U]` | да | условно | нет |
| RIR delegated stats / NRO | ASN, IP → RIR, страна, держатель | файлы | ежедневно | бесплатно | не указана `[U]` | справочник ASN | Да `[E]` | да | да | нет (сутки) |
| RDAP / WHOIS | регистрационные данные | RDAP JSON | real-time | бесплатно | ToS RIR; RIPE DB AUP | карточки AS и org по запросу | Да (по запросу) | кеш; без bulk | да | да |
| Cloudflare Radar | трафик, outages, BGP-события, AS-связи | REST (токен), 1 200 / 5 мин | почти RT | бесплатно | CC BY-NC 4.0 (данные API) [V]; графики CC BY 4.0 [S] | только embed-графики CC BY | **Нет** (данные API; базовые RouteViews/CAIDA — брать у первоисточников) | нет | нет | почти |
| ASdb | классификация AS | загрузка | раз в год / квартал [S] | бесплатно | research use `[U]` | роль ISP | `[U]` | `[U]` | условно | нет |
| APNIC aspop | пользователи на AS | веб | ежедневно (усредн. 60 дней) | бесплатно | `[U]` | вес eyeball-ISP | `[U]` | `[U]` | условно | нет |

---

## 4. Рекомендации (часть D)

### D.1. Источники для MVP (по уровням)

| Уровень | Источники | Назначение в MVP | Уверенность |
|---|---|---|---|
| **A — открытые, коммерчески безопасные (брать сразу)** | RIR delegated stats/NRO, RDAP (с кешем), iptoasn (PDDL), IPinfo Lite (CC BY-SA), DB-IP Lite City (CC BY), GeoNames dumps (CC BY), Natural Earth (PD), Wikidata (CC0), OSM telecom-слой (ODbL, отдельный слой) | справочник ASN, IP → ASN и страна, IP → город (оценка), геокодинг, базовая карта, community-слой ЦОД и кабелей | high |
| **B — критичные, но нужно письменное разрешение (запросить до старта разработки)** | **PeeringDB** (IXP, facilities, netfac/netixlan — ядро инфраструктурного слоя), **CAIDA** AS-rel / AS2Org / AS Rank, **RIPE IPmap** | слой IXP и ЦОД, граф AS, геолокация хопов | medium (зависит от ответов) |
| **C — платные (заложить бюджет)** | **TeleGeography Geocoded Data** (подводные кабели и landing points; опционально ЦОД и IX на уровне здания) | слой подводных кабелей в коммерческой версии | high (без этого слой кабелей в коммерции нелегален) |
| **Исключить из коммерческого продукта** | PCH (NC-SA), данные Cloudflare Radar API (NC), GitHub-копии TeleGeography (NC-SA, устарели), публичные JSON submarinecablemap.com, Infrapedia, ATLAS (провенанс), ITU BBmaps (общие условия ITU — некоммерческое по умолчанию), IP2Location LITE вне CC-перечня (§5(c)) | допустимо только для внутренней QA-сверки, если это позволяет лицензия | high |
| **Отложить до подтверждения лицензии** | AfTerFibre (CC BY 4.0 только по вторичному источнику), MaxMind GeoLite для публичного показа (EULA §6.1 ↔ CC BY-SA) | Phase 2+, после ответа владельца или юриста | medium |

**Обоснование и альтернативы:**
- *PeeringDB.* Альтернатив с сопоставимым покрытием и открытой лицензией нет. PCH — NC. IXPDB — неясные условия. OSM покрывает около 4,9 тыс. ЦОД без связей «сеть ↔ площадка» `[E]`. Поэтому нужно сразу отправить в PeeringDB письменный запрос с описанием NetScope: инструмент анализа и troubleshooting сетей; данные PeeringDB не реэкспортируются bulk через API; есть атрибуция; персональные контакты (`poc`) не хранятся. Если ответ будет отрицательным — fallback: IX-F JSON напрямую от IXP (условия у каждого IXP свои) плюс OSM, с потерей покрытия `[E]`.
- *CAIDA.* Public AUA о коммерческом использовании молчит (не разрешает и не запрещает) [V]. Поэтому письменное подтверждение — мера снижения риска, а не формальное требование текста `[E]`. Альтернатива — **собственный вывод AS-связей** из RIS и RouteViews алгоритмами уровня Gao/CAIDA. RIS по умолчанию разрешает коммерческое использование, включая платные продукты и комбинирование с другими данными, при атрибуции и принятии ToS [V]. RouteViews — CC BY 4.0 [S]. Это снимает зависимость от AUA, но нужна работа routing-engineer. Рекомендация: в MVP использовать CAIDA при подтверждении от `data-info@caida.org`, в Phase 2 вести собственный вывод (medium).
- *Подводные кабели.* Альтернативы — OSM (покрытие около 3 % landing stations) и Wikidata (без геометрии). Для коммерческого запуска нужна лицензия TeleGeography. Если бюджета нет — запускать без слоя кабелей или со слоем OSM с пометкой «incomplete». Использовать данные TeleGeography без лицензии нельзя (high).
- *IP-геолокация.* IPinfo Lite (страна и ASN) + DB-IP Lite (город) по умолчанию. Резерв городского уровня — IP2Location LITE **DB11** (CC BY-SA 4.0, без ограничений проприетарного соглашения). Базы IP2Location LITE вне CC-перечня (DB3–DB9 и др.) не брать: на них действует §5(c). MaxMind GeoLite — только для внутренней аналитики, пока нет юридической оценки соотношения EULA §6.1 и CC BY-SA 4.0 или Commercial License. Для хопов traceroute приоритет: geofeed → IXP-префикс (PeeringDB) → RIPE IPmap → hostname-хинт → DB-IP → страна RIR. Источник и уровень точности показывать в UI (medium–high).

### D.2. Что потребует оплаты

| Позиция | Когда нужна | Стоимость | Метка |
|---|---|---|---|
| TeleGeography Geocoded Data License (кабели и LP; опционально ЦОД и IX) | коммерческий запуск слоя кабелей | годовая, по запросу | [V]/[U] |
| TeleGeography Transport Networks | Phase 3 (long-haul, ёмкость) | подписка, по запросу | [U] |
| CAIDA commercial license (UCSD OIC) | если CAIDA откажет в Public AUA для коммерции | по запросу | [U] |
| MaxMind Commercial GeoLite / GeoIP | только если нужна точность MaxMind и показ третьим лицам, а юрист не подтвердит показ по CC BY-SA бесплатной EULA | от $5 000 до $10 000 в год за продукт без раскрытия; с раскрытием — кастом | [V] |
| IPinfo (город, API) | если DB-IP Lite недостаточно | $26–212/мес; базы — от $1 000/мес | [V] |
| GeoNames premium web services | только если не локальные дампы | 40–500 € за пакет кредитов | [V] |
| DC-базы (Datacentermap, DC Hub, TG DC Research) | если нужна полнота слоя ЦОД сверх PeeringDB | по запросу / $1,2–6 тыс. в год | [S]/[U] |

### D.3. Лицензионные риски (матрица)

| Тип риска | Источники | Что запрещено или требуется | Архитектурная мера |
|---|---|---|---|
| **NonCommercial (NC)** | PCH, Cloudflare Radar (данные API), старые данные TeleGeography (CC BY-NC-SA 3.0), CAIDA Master AUA, ITU (общие условия сайта) | коммерческое использование. CC: NC — «not primarily intended for or directed towards commercial advantage or monetary compensation» [V]. Бесплатный тариф коммерческого продукта, рассчитанный на апсейл, по смыслу, вероятно, тоже коммерческий `[E]` | не загружать в production-хранилище; флаг `commercial_use='no'` блокирует ETL |
| **Share-alike** | OSM и Overture (ODbL), IPinfo Lite, IP2Location LITE (CC-базы DB1/DB11/PX1/PX10/ASN), GeoLite (CC BY-SA 4.0) | ODbL: Derivative DB при публичном использовании остаётся под ODbL [V]. Получатель Produced Work вправе запросить использованные данные и Derivative DB [V]. CC BY-SA 4.0 §4: если включить «all or a substantial portion» содержимого базы в свою БД, она становится Adapted Material, и при Share — BY-SA [V] | отдельные таблицы и слои; не сливать построчно с AUP- и проприетарными данными; в API отдавать SA-поля с лицензией и атрибуцией; юридическая проверка |
| **Запрет редистрибуции и bulk-передачи (в том числе через собственный API)** | PeeringDB (без bulk-передачи), CAIDA (non-transferable), MaxMind (§6.1, кроме разрешённого CC), IP2Location LITE вне CC-перечня (CSV — никогда; standalone — нет; §5(c) — нет сервиса IP-геолокации или ASN для третьих лиц), TeleGeography (договор), RIPE NCC ToS (ст. 3.5: явного права нет, «unless permitted as part of» сервиса), ARIN Bulk Whois, RIPE DB AUP | отдавать набор целиком или существенную часть третьим лицам | флаг `api_redistribution=false`; публичный API (Phase 3) отдаёт только производные агрегаты или ссылки; rate limit и пагинация, которые не позволяют выкачать набор |
| **Запрет хранения или обязательное удаление** | MaxMind (удалить через 30 дней после обновления), PeeringDB (хранение — только для одобренных целей) | — | джобы ротации; хранить версию снапшота |
| **Персональные данные** | PeeringDB `poc`, WHOIS/RDAP-контакты | GDPR, RIPE DB AUP (1 000 запросов в сутки) | не хранить контакты; кешировать только не-персональные поля |
| **Недокументированные эндпоинты** | submarinecablemap.com JSON | права не предоставлены, эндпоинты могут измениться | не использовать |
| **Отзывная или изменчивая лицензия** | MaxMind (§9–10), RIS (отзываемое разрешение), PeeringDB (approval) | — | абстракция провайдеров; fallback-источник для каждого слоя |

### D.4. Требования атрибуции (собрать на странице «Data sources» и в углу карты)

| Источник | Формулировка или требование | Метка |
|---|---|---|
| OpenStreetMap | «© OpenStreetMap contributors» со ссылкой на openstreetmap.org/copyright; указать ODbL | [V] |
| TeleGeography (карты и скриншоты) | «TeleGeography must be properly credited», CC BY-SA 4.0; для данных — по договору | [V] |
| IPinfo Lite | «IP address data is powered by IPinfo» (или ссылка) | [V] |
| DB-IP Lite | атрибуция DB-IP.com и ссылка на страницах, использующих результаты («IP Geolocation by DB-IP») | [V] |
| IP2Location LITE | CC-базы (DB1, DB11, ASN): атрибуция по CC BY-SA 4.0 (автор, лицензия, ссылка). Прочие LITE-базы: обязательный текст «[Product] uses the IP2Location LITE database for IP geolocation» со ссылкой на ip2location.com, шрифт не меньше 10px, без `nofollow`. Использовать эту формулировку и для CC-баз — хорошая практика `[E]` | [V] |
| MaxMind GeoLite | «This product includes GeoLite Data created by MaxMind, available from maxmind.com» | [V] |
| GeoNames | ссылка или упоминание GeoNames (CC BY 4.0) | [V] |
| Natural Earth | не требуется («Made with Natural Earth» — по желанию) | [V] |
| CAIDA | цитирование «The CAIDA UCSD [Dataset] – [dates]» + URL; сообщать о публикациях | [V] |
| RIPE RIS (если используется) | принять RIPE NCC ToS; логотип RIPE NCC, ссылка на https://www.ripe.net/ris, boilerplate-текст (разрешение отзываемое) | [V] |
| ITU BBmaps (если будет разрешение) | «Source: ITU Broadband Maps, https://bbmaps.itu.int» | [S] |
| PeeringDB | в AUP требования нет; рекомендуется указывать источник `[E]` | [V]/[E] |
| Wikidata | не требуется (CC0) | [V] |
| Overture | «Overture Maps Foundation, overturemaps.org» + атрибуция OSM для ODbL-тем | [V] |

### D.5. Прочие рекомендации для архитектуры

1. **Реестр `data_source`** (A.5) с полями `license_code`, `commercial_use`, `api_redistribution`, `share_alike`, `attribution_text`. Пайплайн не должен загружать источник с `commercial_use='no'` в production (high).
2. **Каноническая модель плюс записи источников** вместо слияния (A.5): склейка IXP и facility по нормализованному metro (GeoNames ID), имени и префиксам, с хранением всех исходных записей. Это даёт и прослеживаемость для Confidence Score (high).
3. **Уровни геоточности как обязательный атрибут** любой точки на карте: здание / город / metro / страна / схема (high).
4. **Частота ETL** `[E]`: PeeringDB — ежечасно или ежесуточно через `since`; IPinfo Lite — ежедневно; iptoasn — ежедневно (ежечасно избыточно для MVP); DB-IP и IP2Location — ежемесячно; GeoLite — дважды в неделю с удалением старого через 30 дней; CAIDA — ежемесячно; RIR stats — ежедневно; RIPE IPmap dumps — ежедневно или еженедельно; OSM — еженедельный экстракт telecom-тегов (osmium tags-filter) или diff; TeleGeography — по поставке в S3.
5. **Объёмы для MVP** `[E]`: всё, кроме OSM, укладывается в пару ГБ (DB-IP City CSV 635 МБ — самое крупное). Тянуть весь OSM planet (90 ГБ) не нужно: достаточно отфильтрованного telecom-экстракта (десятки МБ `[E]`).

---

## 5. Риски и ограничения

| # | Риск | Вероятность / влияние | Митигирование |
|---|---|---|---|
| R1 | PeeringDB не одобрит коммерческое использование → нет слоя IXP и ЦОД | средняя / высокое | запрос до старта; fallback на IX-F JSON от IXP + OSM; режим «non-commercial community edition» |
| R2 | Бюджет на TeleGeography не согласован → нет легального слоя кабелей | средняя / высокое | запуск без слоя кабелей или со слоем OSM с пометкой «incomplete» |
| R3 | Неверная трактовка share-alike (ODbL, CC BY-SA) при публичном API | средняя / высокое | раздельные слои, юридическая экспертиза до Phase 3 (публичный API) |
| R4 | Изменение условий: MaxMind может прекратить бесплатную раздачу (§9); IPinfo, PeeringDB, RIPE — смена политик | средняя / среднее | абстракция провайдеров, по 2 источника на критичный слой |
| R5 | Качество самодекларации: PeeringDB и IX-F заполняются сетями; координаты PeeringDB — geocoding адреса; OSM — неполный | высокая / среднее | confidence, сверка источников, ручная модерация «горячих» объектов |
| R6 | Геолокация роутеров ошибочна (MPLS, anycast, удалённый пиринг) | высокая / высокое (ложная физика маршрута) | иерархия сигналов (D.1), уровни точности, отказ от «точной» физики |
| R7 | Публикация карт критической инфраструктуры может ограничиваться законами отдельных юрисдикций `[U]` | низкая–средняя / высокое | обзор у юриста; использовать только опубликованные данные; гео-фильтры |
| R8 | Устаревание: ITDK — лаг больше года; AS2Org в каталоге значится квартальным (фактически ежемесячно); геометрия кабелей схематичная | высокая / низкое–среднее | показывать дату данных у каждого слоя |
| R9 | Недокументированные эндпоинты TeleGeography используются «по образцу» референса | — / высокое (юридически) | запрет в ETL-политике |
| R10 | Персональные данные (PeeringDB `poc`, WHOIS) | средняя / среднее (GDPR) | не синхронизировать `poc`; не хранить контакты |
| R11 | Неверное применение условий IP2Location: базы вне CC-перечня (DB3–DB9 и др.) подпадают под §5(c) и §5(b) | низкая / среднее | в реестре `data_source` разрешить только DB1/DB11/ASN LITE; проверять перечень CC-баз при каждом обновлении условий (Version 1.1, изменения вступают через 30 дней после публикации) |
| R12 | Неясность MaxMind: EULA §6.1 отсылает к CC BY-SA 4.0, а страница Commercial GeoLite относит показ третьим лицам к котировке | средняя / среднее | MaxMind не в публичном контуре до юридической оценки |

**Ограничения этого исследования:** цены TeleGeography, Datacentermap и CAIDA OIC не опубликованы. Условия IXPDB, RIPE IPmap (для коммерции), ASdb, APNIC aspop, подсайта ITU BBmaps и лицензия AfTerFibre на сайте проекта не найдены. Число выделенных ASN взято на конец 2025 года из первичного PDF NRO (текст извлечён при исправлении отчёта).

---

## 6. Открытые вопросы и зависимости

| Кому | Вопрос |
|---|---|
| **netscope-product-analyst** | Будет ли NetScope коммерческим с первого дня (подписки, API)? Есть ли некоммерческий режим (open-source или исследовательская версия)? Это определяет, можно ли вообще трогать NC-источники и требуется ли одобрение PeeringDB и CAIDA. Есть ли бюджет на TeleGeography? |
| **netscope-principal-architect** | Принять политику уровней A/B/C и реестр `data_source` как архитектурное решение (ADR)? Принять запрет реэкспорта B/C через публичный API? Нужен ли юрист до Phase 3? |
| **netscope-routing-engineer** | Можно ли в Phase 2 заменить CAIDA AS-rel собственным выводом из RIS и RouteViews? Подтвердить условия RouteViews (CC BY 4.0 — у меня только `[S]`). Какой формат IXP-префиксов нужен для детекции IXP-хопов? |
| **netscope-data-engineer** | Дизайн синхронизации PeeringDB (peeringdb-py как staging и ETL в свою схему); исключение `poc`; хранение снапшотов и версий (`source_version`); удаление GeoLite через 30 дней; telecom-экстракт OSM |
| **netscope-geospatial-engineer** | Нормализация metro (GeoNames ID), склейка IXP и facility без слияния ODbL- и AUP-данных; работа с антимеридианом и упрощением `MultiLineString` кабелей; уровни геоточности |
| **netscope-security-engineer** | Хранение секретов: API-ключ PeeringDB, license key MaxMind, токены IPinfo и Cloudflare; ограничения публичного API против выкачивания наборов (D.3) |
| **netscope-devops-engineer** | Расписание ETL-джоб (D.5 п. 4), объёмы хранения (около 2 ГБ без OSM) |
| **netscope-fact-checker** | Перепроверить: число ASN (NRO Q2/Q3 2026), ARIN RDAP limits, условия IXPDB, расписание GeoLite, цены DC Hub |
| **Юрист (через владельца продукта)** | (1) MaxMind: допускает ли CC BY-SA 4.0 в EULA §6.1 публичный показ «IP → местоположение» без Commercial License? (2) CAIDA Public AUA: допустимо ли коммерческое использование при её молчании? (3) ODbL и CC BY-SA: граница Derivative Database и Adapted Material для каноничной модели NetScope |
| **Внешние запросы (оркестратору или владельцу продукта)** | Письма: PeeringDB (согласование использования по AUP), `data-info@caida.org` (коммерческое использование Public AUA), atlas@ripe.net (IPmap), ixpdb-admin@euro-ix.net (T&C), sales@telegeography.com (цена geocoded data), APNIC Labs (aspop), NSRC (лицензия AfTerFibre), ITU BDT (условия BBmaps для коммерции), MaxMind (позиция по публичному показу под бесплатной EULA) |

---

## 7. Источники

**Официальные (первоисточники):**
- PeeringDB AUP — https://www.peeringdb.com/aup
- PeeringDB Docs (About, AUP и коммерческое использование) — https://docs.peeringdb.com/
- PeeringDB query limits — https://docs.peeringdb.com/howto/work_within_peeringdbs_query_limits/
- PeeringDB API keys — https://docs.peeringdb.com/howto/api_keys/
- PeeringDB API specs — https://docs.peeringdb.com/api_specs/
- PeeringDB peeringdb-py howto — https://docs.peeringdb.com/howto/peeringdb-py/
- peeringdb-py docs (Context7 `/peeringdb/peeringdb-py`) — https://github.com/peeringdb/peeringdb-py/blob/master/docs/config.md, https://github.com/peeringdb/peeringdb-py/blob/master/docs/cli.md
- PeeringDB statistics (homepage) — https://www.peeringdb.com/ ; public data — https://public.peeringdb.com/ ; пример API — https://www.peeringdb.com/api/fac/1
- CAIDA Public AUA — https://www.caida.org/about/legal/aua/public_aua/
- CAIDA Master AUA — https://www.caida.org/about/legal/aua/
- CAIDA AS Relationships — https://www.caida.org/catalog/datasets/as-relationships/ ; листинг — https://publicdata.caida.org/datasets/as-relationships/serial-2/ ; README — https://publicdata.caida.org/datasets/as-relationships/serial-2/README.txt
- CAIDA AS2Org — https://www.caida.org/catalog/datasets/as-organizations/ ; листинг — https://publicdata.caida.org/datasets/as-organizations/ ; README — https://publicdata.caida.org/datasets/as-organizations/README.txt
- CAIDA AS Rank API — https://api.asrank.caida.org/v2/docs ; About — https://asrank.caida.org/about ; FAQ — https://asrank.caida.org/faq
- CAIDA ITDK — https://www.caida.org/catalog/datasets/internet-topology-data-kit/ ; листинг — https://publicdata.caida.org/datasets/topology/ark/ipv4/itdk/
- CAIDA IXPs — https://www.caida.org/catalog/datasets/ixps/ ; CAIDA PeeringDB archive — https://www.caida.org/catalog/datasets/peeringdb/
- PCH IXP data — https://www.pch.net/ixp/data ; directory — https://www.pch.net/ixp/dir ; summary — https://www.pch.net/ixp/summary
- Euro-IX IXPDB — https://ixpdb.euro-ix.net/en/ ; IX-F JSON schema — https://github.com/euro-ix/json-schemas
- TeleGeography FAQ — https://www2.telegeography.com/submarine-cable-faqs-frequently-asked-questions
- TeleGeography map license — https://www2.telegeography.com/license-telegeography-map ; citation — https://www2.telegeography.com/cite-telegeography-map
- TeleGeography geocoded data — https://www2.telegeography.com/license-geocoded-map-data
- TeleGeography 2026 map — https://resources.telegeography.com/2026-submarine-cable-map
- TeleGeography Transport Networks — https://www2.telegeography.com/transport-networks
- Submarine Cable Map (JSON сайта) — https://www.submarinecablemap.com/api/v3/cable/cable-geo.json, https://www.submarinecablemap.com/api/v3/landing-point/landing-point-geo.json, https://www.submarinecablemap.com/api/v3/cable/all.json, https://www.submarinecablemap.com/api/v3/cable/2africa.json
- OSMF Licence FAQ — https://osmfoundation.org/wiki/Licence/Licence_and_Legal_FAQ
- OSMF Collective Database Guideline — https://osmfoundation.org/wiki/Licence/Community_Guidelines/Collective_Database_Guideline_Guideline
- OSM copyright — https://www.openstreetmap.org/copyright ; OSM Telecoms — https://wiki.openstreetmap.org/wiki/Telecoms ; planet — https://planet.openstreetmap.org/
- taginfo API — https://taginfo.openstreetmap.org/api/4/key/values?key=telecom ; https://taginfo.openstreetmap.org/api/4/tag/stats?key=communication&value=line ; https://taginfo.openstreetmap.org/api/4/tag/stats?key=telecom:medium&value=fibre ; https://taginfo.openstreetmap.org/api/4/tag/stats?key=building&value=data_center
- OpenInfraMap — https://openinframap.org/about ; https://github.com/openinframap/openinframap
- GeoNames — https://www.geonames.org/export/ ; https://www.geonames.org/about.html ; https://www.geonames.org/commercial-webservices.html
- Natural Earth terms — https://www.naturalearthdata.com/about/terms-of-use/
- Wikidata licensing — https://www.wikidata.org/wiki/Wikidata:Licensing
- Overture attribution — https://docs.overturemaps.org/attribution/
- MaxMind GeoLite EULA — https://www.maxmind.com/en/geolite2/eula ; GeoLite dev — https://dev.maxmind.com/geoip/geolite2-free-geolocation-data/ ; updating — https://dev.maxmind.com/geoip/updating-databases ; GeoLite — https://www.maxmind.com/en/geolite ; Commercial GeoLite — https://www.maxmind.com/en/commercial-geolite-license ; redistribution — https://support.maxmind.com/knowledge-base/articles/commercial-license-for-geolite
- IPinfo Lite — https://ipinfo.io/lite ; free DB — https://ipinfo.io/products/free-ip-database ; pricing — https://ipinfo.io/pricing
- IP2Location LITE terms — https://lite.ip2location.com/terms-of-use ; https://lite.ip2location.com/
- DB-IP Lite — https://db-ip.com/db/lite.php ; https://db-ip.com/db/download/ip-to-city-lite
- iptoasn — https://iptoasn.com/
- RIPE IPmap manual — https://ipmap.ripe.net/docs/01.manual/ ; API — https://ipmap.ripe.net/docs/02.api-reference
- RIPE NCC Terms of Service — https://www.ripe.net/about-us/legal/terms-of-service
- RIPE RIS commercial use — https://ripe.net/analyse/internet-measurements/routing-information-service-ris/commercial-use
- RIPE Database AUP — https://docs.db.ripe.net/RIPE-Database-Acceptable-Use-Policy/
- RIR Statistics Exchange Format — https://ftp.ripe.net/pub/stats/ripencc/RIR-Statistics-Exchange-Format.txt ; NRO stats — https://www.nro.net/about/rirs/statistics/
- NRO Number Resource Status Report Q4 2025 (PDF, слайды 18 и 20) — https://www.nro.net/wp-content/uploads/NRO-Number-Resource-Status-Report-Q4-2025-FINAL.pdf
- ITU Terms of Use — https://www.itu.int/en/about/Pages/terms-of-use.aspx
- RFC 9632 (geofeeds) — https://www.rfc-editor.org/rfc/rfc9632.html
- rdap.org — https://about.rdap.org/
- Cloudflare Radar docs (лицензия) — https://developers.cloudflare.com/radar/ ; first request — https://developers.cloudflare.com/radar/get-started/first-request/ ; API limits — https://developers.cloudflare.com/fundamentals/api/reference/limits/
- CIDR Report — https://www.cidr-report.org/as2.0/ ; https://www.cidr-report.org/v6/as2.0/
- G. Huston, BGP in 2025 — https://blog.apnic.net/2026/01/08/bgp-in-2025/
- Creative Commons BY-NC-SA 4.0 legal code — https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.en

**Вторичные и поисковая выдача ([S]):**
- Cloudflare Radar About (403 напрямую, по поисковой выдаче) — https://radar.cloudflare.com/about
- ITU BBmaps `llms.txt` — https://bbmaps.itu.int/llms.txt ; флаер ITU Interactive Transmission Maps — https://itu.int/en/ITU-D/Technology/Documents/InteractiveTransmissionMaps/Misc/Flyer_MAPS_FINAL.pdf
- PeeringDB web rate limiting — https://docs.peeringdb.com/blog/web_rate_limiting/
- Issue с цитатой README TeleGeography (CC BY-NC-SA 3.0) — https://github.com/ddeliberador/motor4pufpr/issues/35
- Infrapedia ToS/FAQ — https://www.infrapedia.com/terms-and-conditions ; https://www.infrapedia.com/faq
- Euro-IX privacy statement — https://euro-ix.net/en/about-us/legal/privacy-statment
- Data Center Map research — https://www.datacentermap.com/research/ ; https://www.datacentermap.com/research/explorer/
- DC Hub pricing — https://dchub.cloud/pricing
- ATLAS — https://github.com/ringmast4r/Global-Data-Center-Map
- ITU Interactive Transmission Maps — https://www.itu.int/en/ITU-D/Technology/Pages/InteractiveTransmissionMaps.aspx ; BBmaps — https://bbmaps.itu.int/
- AfTerFibre — https://afterfibre.nsrc.org (307 → https://afterfibre.opentelecomdata.org/) ; https://africa-knowledge-platform.ec.europa.eu/node/46363
- Open Fibre Data Standard — https://open-fibre-data-standard.readthedocs.io ; https://www.internetsociety.org/blog/2025/04/the-open-fibre-data-standard/
- Internet Atlas — https://ls.wisc.edu/news/internet-atlas-maps-the-physical-internet-to-enhance-security
- ARIN Bulk Whois — https://arin.net/reference/research/bulkwhois ; ARIN RDAP — https://www.arin.net/blog/2025/06/24/updated-rdap-api/
- Cloudflare Radar ASN rel endpoint — https://developers.cloudflare.com/api/resources/radar/subresources/entities/subresources/asns/methods/rel
- ASdb — https://asdb.stanford.edu/about ; APNIC aspop — https://stats.labs.apnic.net/aspop ; https://www.potaroo.net/ispcol/2024-11/aspop.pdf
- MaxMind GeoLite on Snowflake (расписание) — https://dev.maxmind.com/geoip/geolite-on-snowflake/
- Референс kmcd.dev — https://map.kmcd.dev/ ; https://kmcd.dev/posts/internet-map-2026/

---

## 8. Исправления по итогам проверки фактов

Основание — вердикты `docs/architecture/research/verification/infra.md` (26 утверждений: 16 CONFIRMED, 7 PARTIALLY, 3 UNVERIFIABLE, 0 REFUTED). Каждое исправление перепроверено 2026-12-14 по первоисточнику: WebFetch официальных страниц, прямые запросы к публичным JSON submarinecablemap.com, извлечение текста из PDF NRO. Context7 не применялся: исправления касаются лицензий, ToS и статистики, а не API библиотек.

| Пункт | Было | Стало | Основание |
|---|---|---|---|
| Резюме п. 2; A.4; B.5 Fmt; B.7 Q10 — объём TeleGeography | «Карта TeleGeography 2026 показывает 694 кабельные системы и 1 893 landing stations»; `all.json` — «≈ 900–1 000 записей» `[E]` | Два снимка с датами: печатная карта (2026-03-02) — 694 / 1 893 [V]; JSON сайта (2026-12-14) — 715 кабелей, 736 features, 1 930 landing points (1 928 с известным положением) [V]. Оценка `[E]` «900–1 000» удалена как ошибочная | Вердикт #6, исправление 1; https://resources.telegeography.com/2026-submarine-cable-map ; https://www.submarinecablemap.com/api/v3/cable/all.json ; https://www.submarinecablemap.com/api/v3/landing-point/landing-point-geo.json |
| Резюме п. 2; B.5 Q5 — цена TeleGeography | «цена не опубликована [V]/[U]» | «цена не публикуется, запрос через форму [V]», поставка в S3 или по SFTP | Вердикт #7, исправление 1; https://www2.telegeography.com/license-geocoded-map-data |
| B.1 Q3; часть C — лимиты PeeringDB | B.1: «С ключом организации или пользователя — 40 в минуту»; C: «20/мин анонимно, 40/мин с ключом» (без лимитов на одинаковые запросы) | B.1: дословно «40/minute per user or organization (when an organizational API key is used)»; C: добавлены 2/мин для одинаковых запросов и 1/ч для одинаковых > 100 КБ | Вердикт #2, исправление 2 (частично оспорено, см. ниже); https://docs.peeringdb.com/howto/work_within_peeringdbs_query_limits/ |
| Резюме п. 4; A.4 — AS в IPv6 | 38 365 | 38 401 (отчёт «Produced: Mon Dec 14 16:46:47 2026 AEST»), с оговоркой о ежедневном дрейфе | Вердикт #4, исправление 3; https://www.cidr-report.org/v6/as2.0/ |
| Резюме п. 6; B.15; C; D.1; D.3; D.4; R11 — IP2Location LITE | «CC BY-SA 4.0 для DB1/DB11/ASN»; к ним же применены атрибуция 10px, «BIN только внутри Derivative Work», «CSV — никогда»; п. 5(c) не упомянут | Два режима. CC-базы (DB1, DB11, PX1, PX10, ASN LITE) «governed exclusively by» CC BY-SA 4.0 — §3 и §5 к ним не применяются. Прочие LITE-базы — проприетарное соглашение v1.1 с §3 (10px, без nofollow), §5(b) (CSV — никогда), **§5(c)** (запрет сервиса IP-геолокации, proxy или ASN для третьих лиц), §5(d). NetScope использует только CC-базы | Вердикт #23, исправление 4 (частично оспорено, см. ниже); https://lite.ip2location.com/terms-of-use |
| B.18; C; D.3 — RIPE IPmap и ToS ст. 3.5 | B.18: «если сервис этого не допускает (ст. 3.5)»; D.3: «RIPE NCC ToS (ст. 3.5)» — в матрице запретов редистрибуции | Полная цитата ст. 3.5 с «unless this is permitted as part of their Use of … the particular Publicly Available RIPE NCC Service»; ст. 2.2 (приоритет условий сервиса); вывод — «явного права нет, запросить письменное разрешение», а не «запрещено» | Вердикт #19, исправление 5; https://www.ripe.net/about-us/legal/terms-of-service |
| Резюме п. 1; D.1 — CAIDA Public AUA | В резюме только Master AUA; молчание Public AUA отражено лишь в B.2 | В резюме и D.1 явно: Public AUA о коммерции молчит; запрет — интерпретация `[E]`; письменное подтверждение — мера снижения риска | Вердикт #10, исправление 6; https://www.caida.org/about/legal/aua/public_aua/ |
| B.22; C; D.1; D.3 — Cloudflare Radar | «Данные API и прямых загрузок — CC BY-NC 4.0 [V]»; «встраиваемые графики — CC BY 4.0 [S]» | [V] — только для API (developers.cloudflare.com). Прямые загрузки (NC) и графики (CC BY 4.0) — `[S]`. Определения «commercial use» нет. Чужие слои Radar (RouteViews CC BY 4.0, CAIDA, PeeringDB, APNIC) брать у первоисточников | Вердикт #9, исправление 7, пропущенный факт; https://developers.cloudflare.com/radar/ ; https://radar.cloudflare.com/about (`[S]`) |
| Резюме п. 9; B.7; D.3 — ODbL | В резюме и D.3 нет оговорки о Produced Work (в B.7 была) | Везде: получатель Produced Work вправе запросить данные и Derivative DB (если OSM не менялся — достаточно ссылки на openstreetmap.org); атрибуция обязательна; Collective Database не распространяет SA на независимые наборы | Вердикт #15, исправление 8; https://osmfoundation.org/wiki/Licence/Licence_and_Legal_FAQ |
| Резюме п. 3; B.9; C; D.1 — AfTerFibre | «CC BY 4.0 [S]», «годится при атрибуции», в C — «Comm. Да [S]» | CC BY 4.0 — только вторично `[S]`, на сайте проекта не видно `[U]`; сайт переехал (307 → afterfibre.opentelecomdata.org); в D.1 — уровень «Отложить до подтверждения лицензии»; в C — Comm. `[U]` | Вердикт #21, исправление 9; https://afterfibre.nsrc.org (редирект проверен) |
| Резюме п. 3; B.9; C; D.1; D.3; D.4 — ITU BBmaps | «условия повторного использования не найдены [S]»; C: Comm. `[U]` | Общие условия ITU: личное, образовательное и некоммерческое использование; коммерция — с письменного разрешения; условия подсайта имеют приоритет [V]. Условия подсайта — `[U]`. `llms.txt` BBmaps: «Attribution required», слой ЦОД — PeeringDB [S]; кабели в ITM — TeleGeography [S]. C: Comm. — «Нет без письменного разрешения» | Вердикт #20, исправление 9; https://www.itu.int/en/about/Pages/terms-of-use.aspx ; https://bbmaps.itu.int/llms.txt |
| Резюме п. 4; A.4; разд. 2, 5, 7 — число ASN (NRO) | «≈ 118 541 … [S] (цифры по RIR)»; PDF «не распарсился» | 118 541 — [V] по первичному PDF («Total ASNs currently assigned by each RIR»); добавлена отдельная строка «Assigned to RIRs» ≈ 130 837 с пометкой «другой показатель, не путать»; PDF перенесён в официальные источники | Вердикт #5, исправление 11; https://www.nro.net/wp-content/uploads/NRO-Number-Resource-Status-Report-Q4-2025-FINAL.pdf |
| Резюме п. 6; B.13; C; D.1; D.2; R12 — MaxMind GeoLite | «MaxMind относит показ пар IP → местоположение к платной лицензии»; C: «**Платно** для показа третьим лицам» | Цитата EULA §6.1 «Except as explicitly permitted by the Creative Commons License…». Страница Commercial GeoLite описывает только коммерческую лицензию и о бесплатной EULA не говорит. Граница CC ↔ §6.1 — вопрос для юриста `[U]`. Рекомендация прежняя: MaxMind не в публичном контуре | Пропущенный факт; https://www.maxmind.com/en/geolite2/eula ; https://www.maxmind.com/en/commercial-geolite-license |
| Резюме п. 10; B.2 — CAIDA ITDK | «публично с задержкой ≥ 1 года» | Добавлено: свежий год — только по запросу (академия, госорганы США, корпоративные члены), обработка 2–3 рабочих дня; «публично» = Public AUA без коммерческого разрешения | Пропущенный факт; https://www.caida.org/catalog/datasets/internet-topology-data-kit/ |
| B.3 — PCH | противоречие 3.0 / 4.0 отмечено | Добавлено: страница не поясняет, какая версия относится к API; контакт info@pch.net; для коммерческого NetScope неважно (обе NC) | Пропущенный факт; https://www.pch.net/ixp/data |
| B.18; D.1; D.4 — RIPE RIS | «явное отзываемое разрешение на коммерческое использование с атрибуцией» | Уточнено: разрешение по умолчанию прямо покрывает «paid services, products, reports, or any other derivative» и упаковку RIS с другими данными. Условия: принять ToS и указать атрибуцию (логотип, ссылка, boilerplate); разрешение отзываемое | Пропущенный факт (частично оспорено, см. ниже); https://www.ripe.net/analyse/internet-measurements/routing-information-service-ris/commercial-use |
| B.11 — GeoNames | «CC BY 4.0 [V] (about.html)» | Метка [V] сохранена; добавлены дословная цитата about.html и формулировка «cc-by» со страницы `/export/` | Исправление 10 (оспорено, см. ниже); https://www.geonames.org/about.html |
| A.4 — Huston, «BGP in 2025» | 77 900 / 36 100 [V] | Метка [V] сохранена после повторного открытия статьи; указаны таблицы и столбец | Вердикт #26, исправление 12 (оспорено, см. ниже); https://blog.apnic.net/2026/01/08/bgp-in-2025/ |
| D.1; разд. 5 и 6 — рекомендации, риски, вопросы | — | Новый уровень «Отложить до подтверждения лицензии» (AfTerFibre, MaxMind для публичного показа); IP2Location LITE вне CC-перечня и ITU — в «Исключить»; риски R11 (IP2Location) и R12 (MaxMind); строка «Юрист»; письма NSRC, ITU BDT, MaxMind | Следствие исправлений выше |
| B.5, B.10 — объём лицензии TeleGeography (Cloud, IX, DC) | уже отражено в отчёте | без изменений | Пропущенный факт; уже покрыт (B.5 Q5, B.10) |

**Влияние на рекомендации.** Ни один источник уровня A не оказался NC или share-alike сверх уже известного, поэтому политика A/B/C сохраняется. Изменения:
- IP2Location LITE DB11 стал «чище», чем было написано: только CC BY-SA 4.0. Ограничение — брать только базы из CC-перечня.
- MaxMind и AfTerFibre переведены в «Отложить до подтверждения».
- ITU окончательно исключён из коммерческого контура: условия по умолчанию некоммерческие.
- Формулировки о CAIDA и RIPE IPmap смягчены: «нет явного разрешения» вместо «запрещено». Уровень B и необходимость письменных запросов не меняются.

### Оспоренные вердикты

1. **#23 IP2Location LITE (PARTIALLY) и исправление 4 — оспорено частично.** Проверяющий предлагает считать коммерческое использование «условно разрешённым» из-за п. 5(c). Но п. 5(c) к базам, которые рекомендует отчёт, не применяется. §1(d): «"LITE Databases" means … excluding the CC BY-SA 4.0 Databases». §2: «This Agreement governs all LITE Databases except the CC BY-SA 4.0 Databases, which are governed exclusively by the Creative Commons Attribution-ShareAlike 4.0 International License». §1(i) относит к CC-базам DB1, DB11, PX1, PX10 и ASN LITE «in all formats and versions» (https://lite.ip2location.com/terms-of-use, Version 1.1). Поэтому для DB11 и ASN LITE коммерческое использование разрешено самой CC BY-SA 4.0 без §5(c). Замечание проверяющего верно для **остальных** LITE-баз и учтено. Попутно найдена собственная ошибка исходного отчёта: ограничения §3 и §5(b) были ошибочно применены к CC-базам. Исправлено.
2. **#6 TeleGeography (PARTIALLY) — оспорено частично.** Числа 694 и 1 893 не ошибочны. Они дословно есть на странице печатной карты 2026 года от 2026-03-02: «694 cable systems» и «1,893 landing stations» (https://resources.telegeography.com/2026-submarine-cable-map). Проверяющий не смог прочитать их на SPA-карте, но источник в A.4 был указан. Принято: в резюме не было даты снимка, а значения живого API (715 / 1 930) отличаются; оценка `[E]` «900–1 000» для `all.json` была ошибкой. Теперь в отчёте оба снимка с датами.
3. **#2 PeeringDB (PARTIALLY) — оспорено частично.** (а) Лимит «повторяющиеся одинаковые анонимные запросы — 2 в минуту» в исходном B.1 Q3 был; его не было только в сводной таблице C, исправлено. (б) Утверждение проверяющего, что 40/мин «привязаны к API-ключу организации» и что «отдельного лимита для аутентифицированного пользователя без ключа страница не называет», неточно. Текст: «Authenticated queries limited to 40/minute per user or organization (when an organizational API key is used)» (https://docs.peeringdb.com/howto/work_within_peeringdbs_query_limits/). Лимит считается на пользователя, а при org-ключе — на организацию. Формулировка в отчёте приведена к цитате.
4. **#17 GeoNames (PARTIALLY) и исправление 10 — оспорено.** Проверяющий смотрел `/export/`, где написано только «cc-by». Отчёт ссылался на https://www.geonames.org/about.html. Там дословно: «This work is licensed under a Creative Commons Attribution 4.0 License» со ссылкой на https://creativecommons.org/licenses/by/4.0/. Метка [V] для CC BY 4.0 обоснована, понижать до `[S]`/`[U]` не нужно.
5. **#26 Huston «BGP in 2025» (UNVERIFIABLE) и исправление 12 — оспорено.** Статья доступна по URL из раздела 7 исходного отчёта: https://blog.apnic.net/2026/01/08/bgp-in-2025/ (Geoff Huston, 8 января 2026). Таблица 1 (IPv4) и таблица 4 (IPv6), строка «AS Count», столбец «Jan 2026»: 77 900 и 36 100. Метка [V] сохранена.
6. **Пропущенный факт о RIPE RIS — оспорена формулировка.** Проверяющий (по поисковой выдаче) пишет, что платные сервисы на базе RIS «требуют дополнительных условий» — это можно понять как отдельный договор. На самой странице «additional conditions» — это и есть перечисленные правила, на которых RIPE NCC «grants by default a revocable permission to all organisations»: принять ToS и указать атрибуцию (логотип, ссылка, boilerplate). Отдельного запроса не нужно, но разрешение отзываемое (https://www.ripe.net/analyse/internet-measurements/routing-information-service-ris/commercial-use). Уточнение внесено в B.18, D.1 и D.4.
7. **Исправления 6 (CAIDA Public AUA) и 8 (ODbL) — по существу уже были в отчёте.** B.2: «Отдельного запрета на коммерческое использование в тексте нет, но нет и разрешения [V]». B.7: «по запросу нужно предоставить использованную OSM-БД и Derivative DB [V]». Вердикты не оспариваются; формулировки перенесены также в резюме и в D.1 и D.3, где их не хватало.
