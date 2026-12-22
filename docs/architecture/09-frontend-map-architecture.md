# 09. Frontend и карта: SPA, rendering, слои, визуализация маршрутов, производительность

| Поле | Значение |
|---|---|
| Документ | 09-frontend-map-architecture.md |
| Владелец (агент) | netscope-frontend-architect |
| Модель | Sonnet 5.5 (`claude-sonnet-5-5`) |
| Дата | 2026-12-15 |
| Статус | Stage 6 — финальная редакция (2026-12-15) |
| Основание | ADF §1 (строки SPA, Карта, Геометрия на клиенте), §2.4 п. 1, §2.6, §5.1–5.2, §5.6 (профиль MVP, п. 6–7), §5.7 («UI»), §5.8, §8.4; D-08, D-09, D-10, D-18, D-21, D-24, D-27, D-30; ревизии 1–3 (FR-6, FR-7, R3-1, R3-2); ревизия 4 (10.15, 10.16); условия пересмотра №12, №17, №22, №37, №41–№43 |

**Приоритет источников.** Реестры ADF 10.12–10.16 и «Ревизия 1/2/3/4» > текст разделов ADF > Stage 2/3 (`research/stage4/handoff-digest.md` §0). Новых архитектурных решений в документе нет. Детализация в зоне frontend помечена «**уточнение Stage 5**»; замечания Stage 5 закрыты решениями ревизии 4 (S5-xx, S6-xx) — итог у каждого пункта раздела 18; нерешённое — раздел 19 и [15](15-risks-and-limitations.md).

**Связанные документы:** [05-system-architecture.md](05-system-architecture.md) (роли, потоки чтения карты), [06-database-design.md](06-database-design.md), [07-api-design.md](07-api-design.md) (контракты `RouteSet`, `compare`, `map/layers`, snapshots, SSE), [08-network-routing-engine.md](08-network-routing-engine.md) (диаграмма [`route-comparison-flow`](diagrams/route-comparison-flow.mmd), профили геопроекции, имена `method`), [10-infrastructure-devops.md](10-infrastructure-devops.md) (Worker тайлов, CSP, CDN), [11-security.md](11-security.md) (CSP, приватность URL, согласие), [12-mvp-roadmap.md](12-mvp-roadmap.md), [14-architecture-decisions.md](14-architecture-decisions.md), [15-risks-and-limitations.md](15-risks-and-limitations.md), [16-performance-and-capacity.md](16-performance-and-capacity.md).

**Маркировка.** `[V]` — проверено по первичному источнику; `[S]` — вторичный источник; `[U]` — не проверено; `[E]` — инженерная оценка, калибруется в SP-04 и не является гарантией. Числа бюджетов и лимитов — из выжимки (`handoff-digest.md` §5.1) и все `[E]`; числа, которых там нет, помечены `[E]` с расчётом. Обозначения: S0–S4 и L0–L5 — уровни подстановки; «слой лимитов L2» и «слой кеша L1» — другие шкалы и всегда называются с уточнением.

**Диаграммы документа:** [`ui-route-comparison.mmd`](diagrams/ui-route-comparison.mmd) (поток пользователя в UI сравнения), [`frontend-components.mmd`](diagrams/frontend-components.mmd) (компоненты SPA). Диаграмму потока данных сравнения на стороне backend (`route-comparison-flow`) этот документ не дублирует — см. [08](08-network-routing-engine.md).

---

## Содержание

1. Назначение, охват и покрытие ТЗ
2. Инварианты frontend
3. Структура SPA
4. Состояние: Query, Router, Zustand, URL, i18n
5. Карта: источники, слои, манифест, basemap, проекция, deck.gl
6. Route Visualization Engine
7. Визуальная грамматика и Confidence
8. Геометрия: densify, антимеридиан, диски
9. Измеренный маршрут в профиле MVP
10. Панели и сценарии UI
11. UI сравнения маршрутов
12. Поиск, фильтры, выбор объектов
13. Доступность и i18n
14. Атрибуция и provenance на карте
15. Производительность, бюджеты и деградация
16. Фазы и лестница сокращений для frontend
17. Тестирование и fitness-функции
18. Замечания к утверждённым решениям
19. Открытые вопросы
20. Источники

---

## 1. Назначение, охват и покрытие ТЗ

Документ описывает всё, что выполняется в браузере: каркас SPA, состояние, карту, слои, визуализацию трёх типов маршрутов, UI сравнения, панели, доступность, i18n, атрибуцию и клиентскую производительность. Аудитория — команда Phase 0 (SP-04 и клиентская часть SP-03/SP-05 — walking skeleton) и 1a/1b.

### 1.1. Что в MVP, что позже (frontend)

| Область | 1a | 1b | Phase 1.5 | Phase 2 |
|---|---|---|---|---|
| Карта | Mercator, basemap, страны, города, слой IXP (G0-9), слой OSM (ЦОД и станции высадки, «OSM, неполно»; при любом исходе G0-6/G0-9, S6-02), манифест слоёв (`current.json`, S5-32) | кабели (при G0-6) | кабельные кандидаты, `physical_inferred` (по условиям D-19) | `agg-*`, globe, deck.gl, `map/objects`, time slider |
| Маршруты | `logical_observed` (S0–S4), AS-цепочка, подстановка | `measured`, диски `rtt_bound`, подписи IXP | `logical_inferred` за флагом, области, калиброванный профиль (G1.5-geo) | `logical_inferred` top-k, история |
| Сравнение | уровень AS: число, общие AS, Jaccard, LCS | IXP и город для измеренных (город — метро якоря, одноплощадочный IXP, точка B; S5-01), RTT, доступность (`reached_share`, S6-18) | экспорт CSV/PNG, OG-миниатюры | график во времени, latency-сравнение |
| UI | EN; строки Lingui с первого дня, перевод RU — после заморозки 1a и только если G0-1b включает RU-интерфейс (S6-43); **публичный атлас в конце 1a** (S6-37): panels, поиск, фильтры, snapshots, «Источники и атрибуция» | OIDC, квоты, согласие, очередь, SSE/polling, «первый успех без аккаунта» (кешированные измерения курируемых целей), «Мои измерения», экран аккаунта, `GET /v1/me` | SEO-оболочка `/as/{asn}`, `/ix/{id}` | проекты, embed |

**«Атлас сначала» (S6-37; подтверждает заказчик в чек-листе дня 0).** 1a заканчивается публичным атласом: S0–S4, сравнение AS, карточки, карта со слоем OSM, snapshot'ы, ToS и приватность для чтения. `measured` — второй публичный релиз в конце 1b (по инвайтам после G0-2, публично после G0-1b и юридических артефактов). Клиент 1a не запрашивает CSRF-токен и не вызывает `GET /v1/me` (S6-17). Архитектура frontend от порядка релизов не зависит. SP-02 и SP-05 — первая половина 1a; G0-3 и G0-5 — середина 1a (S6-13).

### 1.2. Покрытие ТЗ

| Пункт ТЗ | Как закрыт | Раздел |
|---|---|---|
| §1 F: глобальная карта, zoom и pan | MapLibre GL JS 6.22.x, Mercator (`renderWorldCopies`), `maxZoom` 12 | 5 |
| §1 F: фильтры по типам объектов | `FilterSpec`: слои, `kind`, уровень confidence; страна — для IXP | 12 |
| §1 F: поиск городов, стран, AS, IP, организаций | Омнипоиск: города, AS, IP, организации — `GET /v1/search`; страны — локальный справочник Natural Earth в сборке SPA (типа `country` в `/v1/search` нет, 07 §11.1); внешних геокодеров нет. «Организации» — только имя AS и группа организации (D-23, D-28); PeeringDB `org` — после grant | 12 |
| §1 F: выбор нескольких объектов | Множественный выбор `sel` ≤ 8 `[E]`, панель «Выбрано» | 12 |
| §1 F: связи между объектами | В MVP — маршруты и списки соседей в карточках; линии связей — агрегаты Phase 2 (`link_geo_hint`) | 6, 10 |
| §1 F: отдельные слои, скрытие элементов | `LayerRegistry`, панель Layers, манифест | 5, 10 |
| §1 F: подсветка маршрутов, информационные панели | `feature-state`, слои `rt-highlight` и `rt-shared-overlay`, Inspector | 6, 10 |
| §1 F: производительность | Раздел 15 | 15 |
| §1 C: несколько независимых маршрутов, одновременно на карте | Один GeoJSON-source `routes`; 8 desktop, 5 mobile, по умолчанию 3 | 6 |
| §1 C: включать, отключать, менять цвет | Видимость через `setFilter`, цвет — палитра из 8 цветов, `setPaintProperty` | 6, 11 |
| §1 C: сравнение длины, числа AS, latency, hop'ов, доступности и стабильности | Таблица «метрика ТЗ → MVP → фаза»: доступность — 1b (только `measured`), длина — Phase 1.5, стабильность — Phase 2 (S6-18) | 11.2 |
| §1 C: общие узлы и участки, различия, альтернативы | Вкладки «Общее» и «Различия»; альтернативы (`logical_inferred`) — Phase 2 | 11 |
| §1 C: отдельный интерфейс сравнения | Панель Compare | 11 |
| §5.4: структура, компоненты карты, Map Layers, Route Visualization Engine, Route Comparison Interface, Search, Filters, Side Panels, State Management | Разделы 3–6, 10–12 | 3–12 |
| §7: мобильные, не перегружать браузер, ограничивать линии, разбивать наборы, избегать лишних запросов, обновлять маршруты без перерисовки | Разделы 6.4, 15 | 6, 15 |
| §7: WebGL | MapLibre 6 — WebGL2 обязателен `[V]`; WebGPU — не выбор (5.1) | 5 |
| §7: миллионы объектов, большие графы, clustering, LOD, server-side aggregation | Статические слои из PMTiles (viewport-based loading по построению); агрегаты связей и кластеры точек — Phase 2 (D-08) | 5, 15 |
| §7: оценка нагрузки | Клиентская часть — раздел 15; серверная ёмкость — [16](16-performance-and-capacity.md) | 15 |

**Состав карты MVP** (S6-02, S6-19; при провале G0-6 и G0-9 тоже; заказчик подтверждает на контрольной точке №1): basemap, страны, города, IXP из IX-F (≤ 35%), слой OSM (ЦОД `telecom=data_center` ≈ 4,9 тыс. и станции высадки ≈ 62; ODbL; подпись «OSM, неполно»), маршруты. Слой OSM — класс PMTiles `open-osm-*`, отдельная выборка (collective database: без слияния с PeeringDB, TeleGeography, IX-F); у него свой переключатель и пункт легенды (5.3).

ISP, PoP, наземное волокно и BGP peering как слои на карте отсутствуют: у AS нет географии (D-30), facility из PeeringDB — только после grant. Это объём ADF, а не пробел frontend.

---

## 2. Инварианты frontend

1. **Три типа маршрута не смешиваются визуально** (протокол команды §2; ADF §5.2). Одна визуальная семья на сегмент; гибридных линий нет. Сегмент определяет семью по `kind` маршрута, а не по метрикам.
2. **Клиент не пересчитывает достоверность.** `final_level`, `confidence.level`, `weakest`, `coverage` берутся из API (D-21, FRONTEND-11); в коде frontend нет числовых порогов достоверности (в MVP числового `score` нет, S6-41). Клиент не проверяет и условия построения диска (радиус, `position_basis`): их гарантирует контрактный тест backend (S6-31).
3. **Клиент не считает выравнивание и метрики сравнения.** LCS/Myers и метрики — на backend (ADF §5.8); клиент рисует и подсвечивает. Локальный расчёт — только hover-подсветка по каноническим id.
4. **Манифест `current.json` — единственный источник слоёв и атрибуции** (FRONTEND-7, S5-32). SPA читает его из R2 через CDN; `GET /v1/map/layers` отдаёт ту же запись в конверте API для API-клиентов и тестов, SPA его не вызывает. Клиент не знает URL слоёв заранее.
5. **URL — источник состояния** (D-09): всё, что можно «шарить», живёт в URL; камера — только в hash.
6. **Нет данных — нет значения.** Поле `null` + `reason_code` показывается как «—» с пояснением; клиент не подставляет значения по умолчанию и не восстанавливает скрытое лицензией (`SOURCE_NOT_DISPLAYABLE`).
7. **Только Mercator в MVP.** Globe и deck.gl — Phase 2 по триггерам (C-08, условие №12).
8. **Без дополнительных внешних запросов с клиента.** Геокодинг, тайлы, шрифты, спрайты — только свои домены (приватность, лицензии; Mapbox-geocoding исключён).

---

## 3. Структура SPA

### 3.1. Стек (D-09; версии — `handoff-digest.md` §2, проверены 2026-12-14/15)

| Компонент | Версия | Примечание |
|---|---|---|
| React / TypeScript / Vite | 19.3.x / strict / 8.4.x | SPA, без SSR (Next.js и TanStack Start отклонены, D-09). SEO-оболочка — Phase 1.5 |
| TanStack Query / Router | 5.108.x / 1.171.x | серверное состояние / URL |
| Zustand | 5.1.x | vanilla-стор, подписка вне React через `subscribeWithSelector` `[V]` |
| Lingui | 6.13.x | ICU MessageFormat, каталоги EN и RU, компиляция на сборке |
| MapLibre GL JS | 6.22.x (минор зафиксирован) | ESM-only, WebGL2 обязателен `[V]` https://github.com/maplibre/maplibre-gl-js/blob/main/CHANGELOG.md |
| PMTiles client (`pmtiles`) | 4.5.x `[V]` npm 2026-12-15 | для overlay-классов; `Protocol` регистрируется один раз через `addProtocol("pmtiles", …)` `[V]` https://github.com/protomaps/PMTiles/blob/main/js/README.md |

**Выбор Stage 5 (ADF делегирует или молчит; уточнение Stage 5):**

| Вопрос | Выбор | Основание |
|---|---|---|
| Версия Turf (D-30, `[U]` в ADF) | `@turf/great-circle` и `@turf/circle` **7.5.1**, модульные импорты (не `@turf/turf`) `[V]` npm 2026-12-15 | `great-circle` сам режет линию по антимеридиану в `MultiLineString`, `npoints` по умолчанию 100; `circle` — геодезический, `steps` 64 по умолчанию `[V]` Context7 `/turfjs/turf`. Работает только в worker (раздел 8) |
| Клиент API | `openapi-typescript` 7.13.0 + `openapi-fetch` 0.17.0 `[V]` npm 2026-12-15 | enum'ы (`kind`, `reason_code`, `status`) генерируются из OpenAPI 3.1 (D-09, FRONTEND-1); отдельных ручных словарей нет |
| Валидация | Zod 4 (`zod/mini`) — только для URL-состояния и discriminator'ов ответа (`kind`, `status`) `[U]` размер проверить size-limit | Полная runtime-валидация ответов не берётся: бюджет JS (раздел 15.3). Типы ответов закрывает контрактный тест backend ↔ OpenAPI |
| Combobox | `react-aria-components` 1.23.0 `[V]` npm | качество a11y; если вклад в критический JS не укладывается в 180 КБ gz (size-limit; 180 КБ входят в бюджет до первого кадра, S5-67), замена на хуки `@react-aria/combobox` или собственный APG-combobox `[E]` |
| Bottom sheet (mobile) | Собственный `BottomSheet`: pointer events + CSS scroll-snap, три точки (peek, half, full) | `vaul` 1.1.2 — последний релиз 12.2024 `[V]` npm: риск заброшенности для базового компонента mobile `[E]` |
| Стили | CSS Modules + CSS-переменные (токены); без runtime CSS-in-JS | вес бандла, INP `[E]` |
| Lingui на Vite 8 | макросы компилирует `@lingui/vite-plugin` 6.13 со встроенным преобразованием (`lingui({ macroTransform: true })`, без Babel и SWC); каталоги `.po` — на лету | `[V]` проверено 2026-12-16: dev, Vitest и production-сборка на Vite 8.4.4 |

### 3.2. Модули и правила зависимостей

Диаграмма — [`frontend-components.mmd`](diagrams/frontend-components.mmd).

```mermaid
flowchart LR
  subgraph Browser["Браузер: SPA React 19 + Vite 8"]
    Shell["App shell<br/>провайдеры, Lingui"]
    Url["TanStack Router<br/>URL = источник состояния"]
    Store["Zustand vanilla<br/>слои, фильтры, маршруты UI, выбор"]
    Query["TanStack Query<br/>серверное состояние"]
    Api["API client<br/>OpenAPI types, openapi-fetch"]
    Search["Search<br/>омнипоиск"]
    Panels["Panels<br/>Inspector, Layers, Routes"]
    Compare["Comparison<br/>метрики, diff, общее"]
    Engine["Route Visualization Engine<br/>нормализация, визуальная грамматика"]
    Geo["Web Worker geometry<br/>densify, антимеридиан, диски"]
    Layers["LayerRegistry и LayerAdapter<br/>манифест → слои"]
    MapCore["map-core<br/>MapLibre GL JS, PickingBus, QualityTier"]
    Hot["Горячее состояние<br/>hover, курсор, камера"]
    Attr["AttributionPanel и легенда"]
  end
  subgraph Server["Сервер и edge"]
    BackendApi["Backend API /v1"]
    EdgeWorker["Cloudflare Worker<br/>basemap PMTiles + Cache API"]
    R2Cdn["R2 + CDN<br/>PMTiles overlays"]
  end
  Deck["deck.gl<br/>Phase 2, ленивый чанк"]
  Shell --> Url
  Shell --> Panels
  Url -- "search params" --> Store
  Search --> Store
  Panels --> Store
  Store -- "спецификации маршрутов" --> Query
  Query --> Api
  Api -- "GET и POST /v1" --> BackendApi
  Query -- "RouteSet, compare" --> Engine
  Query -- "compare" --> Compare
  Query -- "манифест current.json" --> Layers
  Engine -- "узлы и сегменты" --> Geo
  Geo -- "GeoJSON-фичи" --> Engine
  Engine -- "updateData, paint, filter" --> MapCore
  Layers -- "source и layer" --> MapCore
  Layers -- "атрибуция по видимым слоям" --> Attr
  MapCore -- "pick и hover" --> Hot
  Hot --> Panels
  Hot --> Compare
  MapCore -- "XYZ-тайлы basemap" --> EdgeWorker
  MapCore -- "pmtiles Range" --> R2Cdn
  Layers -.-> Deck
  Deck -.-> MapCore
```

| Модуль | Ответственность | Запрещено |
|---|---|---|
| `app` | оболочка, провайдеры, Router, i18n, error boundaries | знать о MapLibre |
| `map-core` | создание `Map`, `QualityTier`, `PickingBus`, камера ↔ URL hash, обработка `webglcontextlost/restored`, регистрация `pmtiles://` | знать о маршрутах, AS, панелях |
| `layers` | `LayerRegistry`: манифест → source/layer MapLibre; шаблоны стилей по классам PMTiles; `LayerAdapter` | собственные URL слоёв |
| `routes` | доменная модель, Route Visualization Engine, визуальная грамматика, клиент геометрии (worker) | зависеть от `panels` |
| `comparison` | отображение `compare`, hover-подсветка, синхронизация таблица ↔ карта | считать метрики, выравнивание |
| `search`, `filters` | омнипоиск; `FilterSpec` → выражения MapLibre | прямые вызовы стороннего геокодера |
| `panels` | Inspector, Layers, Routes, Compare, Settings, BottomSheet | хранить map instance |
| `state` | сторы Zustand, схемы URL (Zod), ключи Query | — |
| `api` | типизированный клиент из OpenAPI | ручные DTO |
| `i18n`, `a11y` | каталоги, форматирование, live-region, управление фокусом | — |
| `workers` | геометрия маршрутов; (Phase 2) декодирование бинарных слоёв | доступ к DOM |

Правила (проверяются архитектурным тестом в CI, раздел 17):
- `map-core` не импортирует `routes`, `panels`, `search`;
- UI общается с картой через **команды** (`flyTo`, `fitBounds`, `setVisible`) и **события** (`pick`, `hover`) шины, а не через ссылку на `Map`; экземпляр `Map` не лежит в React state (иначе ре-рендеры на каждый кадр);
- `routes` не зависит от `panels`; `comparison` зависит от `routes` только через типы.

### 3.3. Маршруты SPA (Router)

| Путь | Что | Фаза |
|---|---|---|
| `/` | карта; маршруты, слои, фильтры — в search-параметрах | 1a |
| `/as/{asn}`, `/ix/{id}`, `/ip/{ip}`, `/prefix/{ip}/{len}`, `/cable/{id}` | карта + Inspector выбранного объекта. Пути — канонические; закладываются в 1a, чтобы SEO-оболочка 1.5 не меняла URL | 1a |
| `/m/{id}` | измерение (владелец; курируемые — по правилам 07, S5-57) | 1b |
| экран «Мои измерения» (`GET /v1/me/measurements`, курсор) и экран аккаунта (сессии, «выйти везде», удаление аккаунта) | пути — `[E]`, только для вошедших; состав — 10.2 (UI-11, UI-12) | 1b |
| `/s/{snap_id}` | snapshot (`url` из `POST /v1/snapshots`) | 1a |
| `/sources` | «Источники и атрибуция» (`GET /v1/sources`) | 1a |
| `/privacy`, `/terms` | ToS и приватность для чтения (содержание — [11](11-security.md), ADF §7.3) | 1a (S6-37) |
| `/how-we-measure`, `/opt-out` | юридические страницы измерений | 1b |

Путь `/auth/*` обслуживает backend на том же origin (D-17, FR-15б), SPA его не владеет. Языка в пути нет: предпочтение хранится в `localStorage`, начальное значение — `Accept-Language`, переопределение — `?lang=ru|en` `[E]`. Префикс языка в пути рассматривается вместе с SEO-оболочкой Phase 1.5 (`hreflang`, открытый вопрос 19.6).

### 3.4. Деление на чанки и загрузка

| Чанк | Содержимое | Когда грузится | Бюджет |
|---|---|---|---|
| `shell` | React, Router, Query, Zustand, оболочка, поиск | сразу | критический JS ≤ 180 КБ gz; **входит** в бюджет до первого кадра 700 / 800 КБ (S5-67) |
| `map` | MapLibre main + worker, `map-core`, `layers`, `pmtiles` | параллельно с оболочкой, после первого paint | ≈ 297 + 147 КБ gz `[V]` + код модулей |
| `geo-worker` | Turf (`great-circle`, `circle`), нормализация геометрии | при первом маршруте, prefetch в idle | вне бюджета первого кадра `[E]` |
| `panels-*` | Compare, Inspector, Layers, Settings | по требованию | — |
| `i18n-{lang}-{route}` | каталоги по чанкам | с чанком | EN — fallback |
| ленивые чанки после первого кадра | всё, что не нужно для первого кадра (панели, i18n, Turf) | после первого кадра | `size-limit` предупреждает при запасе < 30 КБ (S5-67) |
| `deck` (Phase 2) | deck.gl 9.4.x | только при включении массового слоя | ≈ 244 КБ gz `[S]` (замер Stage 2), вне MVP |

---

## 4. Состояние: Query, Router, Zustand, URL, i18n

### 4.1. Разделение (D-09)

| Класс | Инструмент | Что внутри |
|---|---|---|
| Серверное | TanStack Query | `RouteSet`, `compare`, карточки, поиск, манифест, `me/quota`, измерения |
| URL | TanStack Router (`validateSearch` + Zod) | то, что можно «шарить» (4.2) |
| UI | Zustand vanilla | слои, фильтры, список маршрутов (spec + `ui`), выбор, активная панель, настройки качества |
| Горячее | отдельный мини-стор и refs | hover, курсор, камера (не вызывают рендер React на каждый кадр) |

Обоснование выбора Zustand против Redux Toolkit и Jotai — императивные контроллеры карты подписываются вне React; решение обратимо, граница — модуль `state` `[E]` (Stage 2 §9.2).

### 4.2. URL-состояние (D-09; детализация — уточнение Stage 5)

ADF фиксирует `a`, `b`, `kinds`, `at`, `vantage` + сериализованный выбор; измерения — `/m/{id}`; snapshot закрепляет версию. Для 2–8 независимых маршрутов формат ADF не задаёт; схема ниже (`a2`/`b2`/`kinds2`/`m2`/`c`/`off`/`sel`) **утверждена** (S5-67):

| Параметр | Значение | Пример |
|---|---|---|
| `a`, `b`, `kinds`, `at`, `vantage` | маршрут 1; значения — как в `GET /v1/routes`. `kinds` по умолчанию `logical_observed`; `at` — только `latest` (история — Phase 2); `vantage` — `auto` | `?a=AS64500&b=198.51.100.7&kinds=logical_observed,measured` |
| `a2`, `b2`, `kinds2`, `vantage2` … `a8` … | маршруты 2–8 той же схемой (индекс — слот). На mobile клиент принимает ≤ 5, остальное отбрасывает с уведомлением | `&a2=AS64501&b2=203.0.113.9` |
| `m2` … | измеренный маршрут по `measurement_id` и индексу результата: `route_id = m.<measurement_id>.<result_index>` (S5-47). Личные измерения — только вошедшим | `&m2=msr_2J8H…` |
| `c` | индексы палитры по слотам (1–8) | `c=3,1,5` |
| `off` | слоты, выключенные пользователем | `off=2` |
| `sel` | множественный выбор объектов `type:id` | `sel=ix:26,as:64500` |
| `l` | включённые слои по `id` из манифеста | `l=ixp,cables` |
| `f` | фильтры: уровни, `kind`, страна | `f=lvl:medium;cc:DE` |
| `lang` | `en` или `ru` | `lang=ru` |
| hash | камера `#zoom/lat/lng`, `replaceState`, троттлинг ≈ 300 мс `[E]`; без bearing и pitch (north-up) | `#4.5/50.1/8.7` |

Правила:
- URL — **недоверенный ввод**: Zod-схема, клампинг (zoom, lat/lng), лимиты (маршрутов ≤ 8, длина значений), whitelist слоёв и палитры; при ошибке — мягкий `.catch()` без падения `[V]` (рекомендация TanStack Router, Stage 2 §8.2);
- **`route_id` обратим** (S5-47, хранилища спецификаций нет): логический — `r1.<base64url(канонический spec + ключ элемента)>.<release_id>`, измеренный — `m.<measurement_id>.<result_index>`. Клиент считает его непрозрачной строкой и не разбирает. Если сервер вернул `meta.superseded_route_id` (выпуск `release_id` удалён, расчёт на текущем выпуске), клиент заменяет id в слоте и обновляет URL; `compare` строится по id из текущего набора. Долговременная ссылка — только snapshot;
- **`ui_state` snapshot'а** — не «непрозрачный объект», а сериализация той же схемы, что URL-состояние (`a`…`a8`, `b`…, `kinds`…, `m2`…, `c`, `off`, `sel`, `l`, `f`, `lang`, камера). Без свободного текста и URL, ≤ 8 КБ `[E]` (S5-67). При восстановлении из `/s/{snap_id}` проходит ту же Zod-схему: whitelist ключей, клампинг, `.catch()`, неизвестные ключи отбрасываются; значения рендерятся только как текст. Серверная валидация — [07](07-api-design.md), модель угроз — [11](11-security.md);
- запись — на значимые изменения с debounce; `popstate` обновляет стор; камера в history не пишется;
- длинное состояние (все 8 маршрутов + выбор + цвета) укладывается в ≈ 2 000 символов `[E]` (8 × ≈ 60 симв. spec + служебные); сверх — кнопка «Поделиться» создаёт snapshot (`POST /v1/snapshots`, 1a). Параметр `?s=` и `POST /shares` из Stage 2 не используются: `shares` — Phase 3 (ADF §4.2);
- **приватность:** A или B могут быть IP пользователя. При «Поделиться» и копировании ссылки показывается предупреждение; значения URL не попадают в Sentry, аналитику и реферер (скраб на клиенте; политика `Referrer-Policy` — [11](11-security.md)) `[E]`;
- возвратный URL OIDC хранится в `state` (FRONTEND-9): после входа SPA восстанавливается из URL; несохранённого состояния, которого нет в URL, нет.

### 4.3. TanStack Query: ключи и свежесть

| Запрос | Ключ | `staleTime` | Примечание |
|---|---|---|---|
| Манифест | `['manifest']` — `current.json` из R2 через CDN (S5-32) | 60 с | совпадает с `max-age=60` (+ `stale-while-revalidate=60`, `stale-if-error=14400`); refetch при фокусе окна; снятый слой (`available:false`) убирается сразу; логики переключения на origin нет |
| `GET /v1/routes` | нормализованная query-строка | 60 с | ответ одинаков для всех (S5-48), CDN-TTL 60–300 с, браузеру `max-age=0` + ETag; отмена `AbortController` при удалении маршрута |
| `compare` | `ids` (отсортированные) | 60 с; с `m.`-id — 0 | `m.`-идентификаторы — только вошедшим (иначе `401 AUTH_REQUIRED`), ответ `private, no-store`; при `414 URI_TOO_LONG` — `POST` по спецификациям |
| Карточки AS, prefix, IP, объекты | путь | 300 с | CDN-TTL 300 с для AS; карточки B/C — `private` (S5-49) |
| Состояние входа | `['me']` — `GET /v1/me` (1b) | 60 с | по нему кнопки «Войти, чтобы измерить» / «Измерить»; `sessions[]`, CSRF-токен |
| Мои измерения | `['me','measurements']` — `GET /v1/me/measurements` (1b) | 0 | `private, no-store`, курсор; срок связи — S5-74 |
| Поиск | `(q, types)` | 60 с | debounce ≈ 150 мс `[E]`; предыдущий запрос отменяется |
| Измерение | `['measurement', id]` | 0 | SSE пишет в кеш через `setQueryData`; на mobile — polling каждые 2–3 с (рекомендация 07) |

Обработка ответов (контракт — [07](07-api-design.md)):
- `200` с `meta.superseded_route_id`: выпуск данных заменён, расчёт идёт на текущем; клиент подменяет `route_id` в слоте и URL (4.2), показывает уведомление «версия данных обновилась»;
- `410 ROUTE_VERSION_RETIRED` (резерв): один автоматический пересчёт по `links.current`, затем уведомление «версия данных обновилась»;
- origin недоступен (S5-30, S5-32): баннер «сервис данных недоступен». Карта и тайлы продолжают работать (манифест `current.json` и PMTiles — с edge и R2), закешированные публичные ответы отдаются до 4 ч (`stale-if-error`); поиск, новые маршруты, измерения и вход недоступны;
- `503 DATA_REBUILDING` + `Retry-After`: баннер «маршруты временно недоступны», повтор с backoff, уже нарисованные маршруты не стираются; поиск и карточки работают (FR-13);
- смена `dataset_version` в `meta` при уже нарисованных маршрутах: чип «данные обновились — пересчитать», автопересчёта нет (чтобы карта не «прыгала») `[E]`;
- заголовки запросов (S6-17): токен CSRF нужен только запросам с сессионной cookie (1b; выдаёт `GET /v1/me`); клиент 1a его не запрашивает. Анонимные `POST /v1/snapshots` и `POST /v1/routes/compare` — `Origin` приложения, `Content-Type: application/json` (браузер ставит сам; при `Sec-Fetch-Site: cross-site` сервер отказывает). `Idempotency-Key` обязателен на `POST /v1/measurements` и `/v1/opt-out-requests`, на `POST /v1/snapshots` необязателен;
- SSE: `EventSource`, события `status`, `progress`, `result`, `end`; возобновление по `Last-Event-ID` (07); ≤ 3 потока на пользователя; на mobile — polling.

### 4.4. Zustand: слайсы

`layers` (включённые, режим «неполные данные»), `filters`, `routes` (список слотов: `spec`, `slot`, `colorIndex`, `visible`, `hiddenByFilter`), `selection` (объекты и активный маршрут), `compare` (вкладка, режим «только различия»), `ui` (панели, sheet, onboarding, язык; `persist` с `partialize` — только настройки), `quality` (`QualityTier`, ручное переопределение).

Слот — свойство клиента (1–8), определяет цвет по умолчанию и номер-бейдж. **Слот занимает `route_id`, а не пара A→B:** `RouteSet` с тремя готовыми элементами занимает 3 слота; измерение с 3 probes — 3 слота (07 §11.11: `routes[]` до 3). Лимит 8 / 5 считается по **нарисованным линиям** (`route_id`) — утверждено (S5-67): измерение с 3 probes занимает до 3 линий, результаты сверх лимита остаются свёрнутыми в панели; клиент предлагает добавить только элементы с лучшим `rank`.

### 4.5. i18n (Lingui)

| Тема | Решение |
|---|---|
| Каталоги | EN (по умолчанию, fallback) и RU. Строки Lingui — с первого дня; **перевод RU сделан 2026-12-20 по решению владельца** (раньше — после заморозки 1a и по G0-1b: S6-43; D-09, D-31). Язык — переключатель EN/RU в шапке (решение владельца 2026-12-20) или `?lang=ru`, дальше сохранённый выбор. Полноту каталога проверяет `web/src/i18n/catalog.test.ts`. Тексты из API (описания источников, атрибуция, имена городов) — английские |
| Plural | ICU `plural`; в русском четыре формы (1 переход / 2 перехода / 5 переходов) `[E]` (CLDR) |
| Числа, даты, единицы | `Intl.NumberFormat` / `DateTimeFormat` (`unit: kilometer`, `millisecond`); **время сетевых данных — UTC по умолчанию**, локальное в tooltip |
| Термины | AS, BGP, IXP, RTT, MTR, traceroute, prefix, probe не переводятся (в русском тексте prefix — «префикс», чтобы склонялось); пояснения — в tooltip и глоссарии (обучающий слой) |
| Тексты ошибок | ключ — `code` / `reason_code` (07 §4.2); API-текст `detail` не показывается пользователю как есть |
| Названия | AS и организации — как в источнике; города и страны — локализованные имена из backend (`name_ru` GeoNames, D-23) |
| Подписи basemap | переключение `text-field` на `name:ru` / `name:en` — только если схема тайлов Protomaps содержит такие поля `[U]` (проверка в SP-04 вместе с кириллическими глифами) |
| RTL | не требуется для UI RU/EN; RTL-плагин MapLibre — не берём `[U]` |

---

## 5. Карта: источники, слои, манифест, basemap, проекция, deck.gl

### 5.1. Инициализация `Map` (уточнение Stage 5)

| Опция | Значение | Причина |
|---|---|---|
| Проекция | Mercator; `renderWorldCopies: true` | D-09; непрерывность линий через ±180° |
| `minZoom` / `maxZoom` | 1 / 12 `[E]` | basemap собран до z12 (D-08); выше — бессмысленный овер-зум; карта показывает инфраструктуру, не улицы |
| Поворот и наклон | выключены (north-up): `dragRotate:false`, `touchPitch:false`, поворот касанием и Shift+стрелки отключены `[U]` (проверить API 6.22) | схематичные дуги и подписи рассчитаны на north-up; жесты mobile проще |
| `pixelRatio` | `min(devicePixelRatio, 2)` | DPR 3 требует в 2,25× больше пикселей `[E]` |
| `maxCanvasSize` | по умолчанию [4096, 4096] | при превышении PR снижается `[V]` |
| `antialias` | `false` на mobile; на desktop — по результатам SP-04 | MSAA дорог `[E]`; линии сглаживаются слоем и `line-blur` |
| `attributionControl` | `false`; свои `AttributionPanel` и легенда | раздел 14 |
| `fadeDuration` | 0 в `reduced` | раздел 15.5 |
| Кеш тайлов | ограничить `maxTileCacheSize` / `maxTileCacheZoomLevels` на mobile `[U]` (проверить наличие опций в 6.22) | память ≤ 250 МБ |
| Воркер | `setWorkerUrl(...)`: воркер грузится по URL своего origin `[V]` https://github.com/maplibre/maplibre-gl-js/blob/main/CHANGELOG.md; нужен ли `worker-src blob:` в 6.x `[U]` | требование к CSP передано в [11](11-security.md) |
| WebGL2 | проверка при старте; нет — сразу `table-only` | MapLibre 6 требует WebGL2 `[V]` |

WebGPU: в MapLibre GL JS его нет (roadmap «Graphics Modernization» без срока `[V]` https://maplibre.org/roadmap/maplibre-gl-js/graphics-modernization/), в deck.gl 9.4 он WIP и без интерливинга с базовой картой `[V]` https://github.com/visgl/deck.gl/blob/v9.4.2/docs/developer-guide/webgpu.md. WebGPU — не выбор, а возможная будущая миграция; её изолирует `LayerAdapter`.

### 5.2. Источники тайлов (D-08)

> **Снимок Земли (решение владельца 2026-12-22, 17 §4):** класс `imagery` — растровый source `imagery@<версия>` (WebP 512 px, z0–5). Порядок слоёв держат пустые слои-закладки стиля: заливка (`slot-fill-end`), снимок (`slot-imagery-end`), границы (`slot-borders-end`), затем данные и маршруты. На экранах с плотностью > 1 source объявлен с `tileSize: 256`: берётся уровень на единицу подробнее. С zoom 5,5 до 7,5 снимок гаснет, дальше — векторная карта. Нет слоя в манифесте — видна заливка. Звёзды — отдельный canvas под картой (`map/starfield.ts`), рисуется только при смене размера окна. Стартовый zoom — глобус в 78 % меньшей стороны окна (`startZoom`).

> **Реализация шага 1 (2026-12-17):** подложка — класс `base` (выборка сборки Protomaps до z7, с 2026-12-22 — только суша, вода и границы, 38 МБ; `NETSCOPE_BASEMAP_MAX_ZOOM`) подключается через `pmtiles://` с того же origin: локально Cloudflare Worker нет, файлы раздаёт nginx (сервис `tiles`) за прокси Vite. Схема v4: суша `earth`, вода `water`, границы `boundaries` (`kind = country`, спорные — пунктиром), подписей подложки нет (§7). Манифест — `/tiles/current.json`, перечитывается раз в 60 с; новая `version` — новый source `base@<версия>`, прежний удаляется. Глифы и спрайты не нужны, пока нет символьных слоёв. На шаге 2 `base` переходит на Worker (XYZ) и z0–10 по D-08.

| Класс | Откуда | Как подключается |
|---|---|---|
| `base-*` | Cloudflare Worker (pmtiles + Cache API), отдельный домен тайлов | XYZ-источник `tiles: [".../{z}/{x}/{y}"]`: Worker сам читает PMTiles, клиенту `pmtiles://` не нужен `[V]` (для ZXY-API protocol не нужен: Context7 `/protomaps/pmtiles`) |
| `open-*`, `ixf-*`, `cables-<src>-*`, `pdb-*` (только `bulk`) | R2 за CDN напрямую, файл < 512 МБ | `pmtiles://<url>` через `Protocol` (Range-запросы) |
| `agg-*` | Phase 2 | — |

`Protocol` создаётся с `metadata: false` (без лишнего блокирующего запроса); атрибуция берётся из манифеста, а не из метаданных файла `[V]` (опция `metadata` — Context7 `/protomaps/pmtiles`). Если Protomaps не подтверждает условия, basemap собирается самостоятельно раз в квартал (z0–10, при необходимости z11–12 по регионам; открытый профиль Protomaps на эфемерной VM, ≈ $5–20 за сборку `[E]`, условие №37; S5-18): формат PMTiles и стиль basemap при этом не меняются. OpenFreeMap — только для dev. Стиль basemap — статический JSON, версионируется вместе со сборкой SPA; глифы, спрайты и кириллица — свои (SP-04); источник и лицензия глифов и спрайтов — в таблице атрибуции (раздел 14). Light-тема в 1a; dark — открытый вопрос 19.7.

### 5.3. Манифест и слои

**Загрузка карты (S5-32).** SPA читает канонический манифест `current.json` из R2 через CDN (`Cache-Control: public, max-age=60, stale-while-revalidate=60, stale-if-error=14400`), поэтому карта работает и без origin; логики переключения на origin нет, `GET /v1/map/layers` SPA не вызывает. Тот же манифест (`manifest/<version>.json`) публикуется одним шагом BC8; при отзыве runbook перезаписывает `current.json` и делает purge его URL ([10](10-infrastructure-devops.md)). `GET /v1/map/layers` ([07](07-api-design.md) §11.6) отдаёт ту же запись в конверте API для API-клиентов и тестов. Поля: `layers[]` с полями `id`, `class`, `url`, `version`, `available`, `incomplete`, `data_as_of`, `tile_distribution`, `min_zoom`, `max_zoom`, `attribution[]`; `reason_code` у недоступного слоя.

Алгоритм `LayerRegistry`:
1. манифест → для каждого `available: true` и известного клиенту `class` добавить source и слои по шаблону стиля класса (шаблоны — в коде frontend, URL — из манифеста); неизвестный `class` игнорируется (прямая совместимость);
2. `available: false` → source и слои удалить, слой пропадает из панели и атрибуции; причина (`SOURCE_NOT_DISPLAYABLE`) пользователю показывается нейтрально: «слой недоступен по условиям лицензии источника» (без имени значений, 07 §8.2);
3. изменилась `version` → новый source `id@version`, перенос слоёв, затем удаление старого; старые файлы живут ≥ 7 суток (D-08), поэтому открытые сессии с кешированным манифестом дочитывают тайлы;
4. `incomplete: true` → бейдж «неполные данные» в панели Layers и в легенде (слой IXP при G0-9 = IX-F; слой OSM — всегда; кабели при C-04 = C отсутствуют целиком);
5. включение и скрытие слоя пользователем — `setLayoutProperty(visibility)`, состояние — в `l`.

Слои MVP по классам (стили — шаблоны frontend):

| Класс | Слой | Представление |
|---|---|---|
| `base-*` | basemap | вода, границы, подписи; минимальный набор (карта — подложка) |
| `open-*` | страны (Natural Earth), города (GeoNames cities5000) | тонкие границы; города — прозрачные circle-слои для выбора (подписи даёт basemap, без дублей) `[E]`. *Изменено решением владельца 2026-12-16:* подписи городов из basemap выключены; подписываются только города, где есть точки (концы A и B, IXP, ЦОД), — своим слоем подписей |
| `open-*` (реализация 2026-12-17) | города GeoNames cities5000 без частей городов, source-layer `cities` (`name`, `cc`, id = geonameid, `minzoom` по населению) | слой `cities-hit` прозрачный (зона наведения), `cities-hover` — точка у города под курсором и у выбранного в поиске (feature-state `hover`/`picked`); название — HTML-подсказкой, своих глифов пока не нужно. Выбор города в подсказках A/B: перелёт к нему (zoom 6) и пояснение над картой «город — не сеть» (UI-4 до `resolve`) |
| `ixf-*` (реализация 2026-12-17) | IXP экспортов IX-F allowlist, source-layer `ixp` (`name`, `members`, id = `ixf_id`, `minzoom` по числу участников) | `ixp-points` — нейтральные точки, радиус по участникам; `ixp-labels` — подписи с zoom 3, при наложении выше IXP с большим числом участников (`symbol-sort-key`); глифы — свои: Noto Sans Medium (OFL, `web/public/fonts`, диапазоны латиница, кириллица, пунктуация); наведение — имя и число сетей (IXP важнее города под курсором); в легенде — «неполные данные». Атрибуция — строка на каждую IXP из allowlist |
| `open-osm-*` | OSM telecom: ЦОД (`telecom=data_center`, ≈ 4,9 тыс.) и станции высадки (≈ 62) | точки с отдельным переключателем и пунктом легенды, подпись «OSM, неполно» (всегда `incomplete`); ODbL, `display_scope {per_object, bulk}`; с 1a при любом исходе G0-6/G0-9 (S6-02) |
| `open-osm-*` (реализация 2026-12-17) | ЦОД и станции высадки OSM, source-layer `telecom` (`kind`, `name`, `operator`; станции высадки с zoom 1, ЦОД — с 3) | слой по умолчанию выключен; флажок в легенде, состояние — `l=dc`. `osm-telecom` — мелкие серые точки ЦОД и кольца станций высадки, `osm-telecom-hit` — прозрачная зона наведения (подсказка «имя · оператор»); приоритет наведения IXP → ЦОД → город. Атрибуция OSM — только пока слой включён |
| `ixf-*` | IXP | точки с подписью при zoom ≥ порога `[E]`, ранг и `minzoom` из свойств тайла; метка «неполные данные» при `incomplete` |
| `cables-*` | подводные кабели каталога NetScope: `cables` (линии) и `landings` (точки высадки) | **Решение владельца 2026-12-20:** слой включён при входе (`l=nocables` — выключен); тонкая сплошная бирюзовая линия, без цветов слотов и пунктира; скрыт, пока на карте маршрут. Наведение — название кабеля, у точки — названия её кабелей; клик по кабелю — карточка `/cable/<id>`, кабель выделен и показан целиком |

Кластеризация и LOD по zoom для точек в MVP не требуются: справочные слои < 300 тыс. объектов (geospatial §3.8.1 `[S]`), IXP ≈ 1,3 тыс.; LOD по рангу и `minzoom` задаёт сборщик тайлов (Tippecanoe).

### 5.4. `LayerAdapter` (D-09)

Изолирует рендер от остального приложения; позже за ним появляется deck.gl.

```
interface LayerAdapter {
  mount(map): void
  applyDiff({add, remove, update}): void      // GeoJSONSource.updateData
  setVisibleRoutes(ids: Set<string>): void    // setFilter
  setRouteColors(byRouteId): void             // setPaintProperty
  setHighlight(ref | null): void              // feature-state
  setQuality(tier): void
  unmount(): void
}
```

### 5.5. PickingBus

Единая точка hover и click. Порядок приоритета: маршруты (`rt-hit`) → узлы маршрута → объекты инфраструктуры → (Phase 2) deck-слои. `queryRenderedFeatures(bboxWithSlop, {layers})`; одно событие на действие. Hover — `feature-state`, не React state; tooltip — DOM вне React-дерева. Клик по сегменту → Inspector (метрики, источник, confidence); клик по пустой карте — снятие выбора, обратного геокодирования нет.

### 5.6. Mercator, globe, 3D

> **Изменено решением владельца 2026-12-16 (17 §4, D-09).** По умолчанию — глобус: встроенная проекция MapLibre `globe` (`map.setProjection({type: 'globe'})`, 6.22 `[V]` типы пакета `maplibre-gl@6.22.0`); при приближении она сама переходит в Mercator (событие `projectiontransition`). 2D (Mercator) — переключателем Globe / 2D; выбор хранится в URL. Маршрут в фокусе: видны только его линия и точки A, B, остальные маршруты и линейные слои скрыты до «Show all». Логическая дуга на глобусе — кривая, отогнутая от геодезической; нативные линии MapLibre лежат на поверхности. Тестовый набор антимеридиана и визуальная регрессия — на обеих проекциях; FPS глобуса на телефоне — часть G0-4. Ниже — исходное решение; в части deck.gl оно в силе.

MVP — только Mercator (D-09, FRONTEND-8). Globe и deck.gl — Phase 2 по итогам PoC и триггерам условия №12 `[E]`:

| Триггер C-08 / №12 | Проверка |
|---|---|
| < 40 FPS на mobile при 500 линиях | SP-04, PoC Phase 2 |
| > 1 500 / 5 000 линий (mobile / desktop) | то же |
| анимированные дуги как продуктовое требование | продуктовое решение |

Что известно о рисках для PoC `[V]` (Stage 2 §5.3, версионно-зависимо; читать документацию по тегу v9.4.2, не `master`): режим interleaved/overlaid фиксируется при создании overlay; один interleaved overlay на карту; `GlobeView` экспериментален, агрегирующие слои и полигоны `MVTLayer` на нём не работают; в interleaved globe возможен depth-test, поэтому — overlaid либо `depthCompare:'always'`; `@deck.gl/maplibre` ESM-only; `MapLibreOverlay` поддерживает MapLibre v6. PoC-критерии — Stage 2 §6.2 (S1 — overlay + globe, S2 — 10k/100k/1M дуг, S4 — потеря контекста, S5 — антимеридиан). Подготовка к Phase 2 в MVP: `ProjectionManager` с единственной реализацией Mercator; формат выхода geometry-worker не зависит от проекции.

«3D» из ТЗ в MVP — только globe (Phase 2). Terrain и 3D-здания не планируются: CesiumJS отклонён (D-09), цена — ≈ 1,8 МБ gz `[E]` (замер Stage 2).

---

## 6. Route Visualization Engine

### 6.1. Конвейер

```
URL / форма → spec → GET /v1/routes → RouteSet (items: ready | pending | unavailable)
   → Normalizer (RouteModel, discriminated union по kind)
   → GeometryWorker (densify, unwrap longitudes, диски, схематичные дуги)
   → routesStore (Zustand)
   → LayerAdapter (diff по fid) → updateData + setPaintProperty/setFilter + feature-state
```

Диаграмма взаимодействия пользователя — [`ui-route-comparison.mmd`](diagrams/ui-route-comparison.mmd) (раздел 11.5); backend-часть сравнения — `route-comparison-flow` в [08](08-network-routing-engine.md).

### 6.2. Один source и фиксированный набор слоёв (D-09)

Один GeoJSON-source `routes` с `promoteId: "fid"`. Фичи — LineString (сегменты), Point (узлы, метки) и Polygon (диски) с общим свойством `role`. Число слоёв **постоянно (≈ 14)** при любом числе маршрутов (Stage 2 допускал ≈ 12; точный набор — уточнение Stage 5).

Свойства фичи (цвет в фичах **не хранится**):

| Свойство | Содержание |
|---|---|
| `fid` | `{route_id}:{role}:{idx}`, уникален (требование `updateData` `[V]`) |
| `route_id`, `slot` | маршрут и слот 1–8 |
| `family` | `logical` / `measured` / `physical` (из `kind`; `inferred` — отдельный флаг) |
| `kind`, `geometry_kind`, `level`, `inferred` | как в API; `level` = `final_level` |
| `role` | `segment`, `attach` (S2), `substitution`, `link` (порядок прохождения), `disc`, `node`, `ixp`, `label` |
| `hop_index`, `radius_km`, `label` | для дисков, подписей |

Слои снизу вверх:

| № | Слой (`id`) | Что |
|---|---|---|
| 1 | `rt-disc-fill` | заливка диска `rtt_bound`, видна только у hover/selected (низкая opacity) |
| 2 | `rt-disc-line` | кольца дисков; концентрические у одного probe |
| 3 | `rt-substitution-line` | соединитель A → vantage (раздел 7.5) |
| 4 | `rt-measured-casing`, `rt-measured-link` | измеренная семья: длинный пунктир «порядок прохождения, не трасса» |
| 5 | `rt-logical-casing`, `rt-logical-line` | логическая семья: приподнятая дуга, точечный пунктир |
| 6 | `rt-logical-attach` | S2: сегмент-присоединение A–U |
| 7 | `rt-shared-overlay` | общие участки при сравнении (широкая светлая подложка) |
| 8 | `rt-highlight` | hover и выбранный маршрут (шире, `line-blur`) |
| 9 | `rt-hit` | невидимый слой для hit-test (24 px; 44 px при `pointer: coarse` `[E]`, WCAG 2.5.8 AA) |
| 10 | `rt-ixp` | подсвеченные площадки IXP (мультиточка) |
| 11 | `rt-nodes` | endpoints A и B, probe, vantage |
| 12 | `rt-labels` | номер-бейдж, ASN, hop, подпись диска |

Зарезервировано под Phase 1.5 (слои не создаются в MVP): `rt-physical-line` (сплошная семья), `rt-area-*` (области).

### 6.3. Обновление без полной перерисовки (ТЗ §7)

| Действие пользователя | Операция MapLibre |
|---|---|
| добавить, удалить или заменить маршрут | `GeoJSONSource.updateData({add, remove, update})` (порядок remove → add → update) `[V]`; `setData` — только при старте и восстановлении из URL |
| включить / выключить | `setFilter(layer, ['in', ['get','route_id'], ['literal', visibleIds]])` |
| сменить цвет | `setPaintProperty` с `match` по `route_id`; геометрия не перекладывается `[E]` |
| hover и выбор | `feature-state` по `fid` |
| смена фильтра по `kind` или уровню | `setFilter`; маршрут скрыт фильтром (`hiddenByFilter`) остаётся в списке с пометкой |

Видимость = `visible && !hiddenByFilter`; сравнение работает по `visible` (выбор пользователя), а не по фильтру. Утечка памяти при частых `setData` исправлена в 6.12 `[V]`, но `updateData` — основной путь.

### 6.4. Лимиты и расчёт

| Что | Desktop | Mobile | Источник |
|---|---|---|---|
| Маршруты (цель / стресс); единица — нарисованная линия (`route_id`, S5-67) | 8 / 10 | 5 / 8 | D-24 |
| По умолчанию в UI | 3 | 3 | D-09 |
| Вершин на маршрут | ≈ 500 | ≈ 500 | D-24 |

Расчёт `[E]`: при densify 1° (≈ 111 км) трасса Токио — Лос-Анджелес (≈ 80°) даёт ≈ 80 вершин, антиподы (180°) ≈ 180; запас D-24 (≈ 500) покрывает маршрут с десятком сегментов. Всего вершин: 8 × 500 = 4 000 (desktop цель), 10 × 500 = 5 000 (стресс); mobile 5 × 500 = 2 500, 8 × 500 = 4 000. Диски: 64 вершины на кольцо (`circle` по умолчанию `[V]`); допущение ≤ 20 дисков на маршрут → ≤ 1 280 вершин, на 8 маршрутов ≈ 10 тыс. Объём ничтожен для GeoJSON-source и `updateData`; узкое место — подписи и перекрытия, а не вершины.

Упрощение по zoom — Douglas–Peucker в worker с допуском ≈ ½ px на zoom (`156 543 м / 2^z` на px в Mercator `[E]`, geospatial §3.8.2); на сегмент ≤ ≈ 200 вершин после упрощения `[E]`.

Бюджет «построение маршрута»: ≤ 1,2 с desktop / ≤ 2 с mobile (D-24). Разложение `[E]`: p95 API ≤ 500 мс (D-24) + сеть (допущение 300 мс desktop / 600 мс mobile) → остаётся ≈ 400 мс (desktop) и ≈ 900 мс (mobile) на нормализацию, worker, `updateData` и первый кадр. Проверяется в SP-04.

---

## 7. Визуальная грамматика и Confidence

> **Утверждённый дизайн (решение владельца 2026-12-16).** Прототип: https://claude.ai/artifact/9sS4LMbZVSegciQDNFrnuM — desktop, mobile, режимы карты, состояния, основы и условный пример измеренного пути. Что зафиксировано:
> - **Тема тёмная**, ориентир — map.kmcd.dev. Интерфейс монохромный, цвет только у маршрутов. Шрифты: Inter (интерфейс), JetBrains Mono (ASN, IP, префиксы), Space Grotesk (логотип).
> - **Карта:** суша и границы стран; глобус по умолчанию, 2D — переключателем (§5.6). Подписи городов из подложки выключены: подписаны только города, где есть точки (A, B, IXP, ЦОД).
> - **Фокус маршрута:** видны только его линия и точки, остальные маршруты и линейные слои скрыты до «Show all».
> - **Логический путь:** точечная светящаяся дуга. Все AS пути пронумерованы по порядку. A и B — точки по geo-IP. Транзитные AS — номерные значки, равномерно на дуге, со страной регистрации (iptoasn) и подписью «место на линии схематично».
> - **Измеренный путь (шаг 3):** длинный пунктир через позиции hop'ов, подводные участки тоньше и подписаны «схематично», круги — граница по RTT. Hop'ы одного города на общем виде группируются («7–9 Tokyo») и расходятся при приближении. Hop'ы без ответа — только в списке.
> - **Палитра на тёмном фоне** — те же цвета Okabe–Ito в другом порядке слотов (§7.4).

### 7.1. Принцип

**Цвет = идентичность маршрута** (слот, выбирается пользователем); **паттерн и форма = семья** (не меняются); **прозрачность и значок = уровень**; **номер-бейдж = слот** (не опирается на цвет, WCAG 1.4.1). Избыточное кодирование нужно и для дальтоников: цвет не несёт смысла типа или достоверности.

### 7.2. Три семьи и модификатор `inferred` (D-09, FRONTEND-1)

| Свойство | Логическая (`logical_observed`) | Измеренная (`measured`) | Физическая (`physical_inferred`, Phase 1.5, резерв) |
|---|---|---|---|
| Что это | control plane: последовательность AS, **географии нет** | data plane: hop'ы с одной точки в момент времени | реконструкция по кабелям и площадкам |
| Геометрия на карте | приподнятая дуга A–B, промежуточные AS равномерно; `geometry_kind = schematic` | probe, диски `rtt_bound`, подсвеченные IXP, точка B; соединены схематичной линией `schematic` / `sea_abstract` | линия вдоль кабеля, `cable_candidate`; области — калиброванный профиль |
| Линия | тонкая, **точечный** пунктир `[0.5, 2]`, дуга над землёй | средней толщины, **длинный** пунктир `[4, 2]` (в MVP сплошной линии у `measured` нет: любое соединение — не трасса) | сплошная, толстая; при кандидате — двойная линия `[E]` |
| Узлы | бейдж AS (`AS64501`), номер | probe-маркер, кольца дисков с номером hop'а, подсветка IXP | маркер площадки, landing point |
| Подпись типа | «Логический путь (AS path) — схема, не география» | «Измерено {время UTC} из {vantage}; порядок прохождения, не трасса» | «Физическая трасса (оценка)» |
| Анимация | нет в MVP | нет в MVP | нет |

Модификатор `inferred` (Phase 2; Phase 1.5 за флагом): бейдж «?» на маршруте и потолок прозрачности ≤ уровня Low. Значок «?» используется **только** для `inferred`, чтобы не путать с уровнем достоверности.

Нельзя смешивать (проверяется контрактным и unit-тестами, раздел 17):
- один сегмент — одна семья; фича с неизвестным или смешанным `kind` не рисуется, в телеметрию уходит событие без идентификаторов;
- `projection` (представление в `compare`) на карте не рисуется;
- у `measured` нет дуг и нет элементов «логического» вида; у `logical_observed` нет дисков и подписей IXP-фабрики: география измеренного пути не «переезжает» на логический (протокол команды §2, ADF §5.2);
- базовые кабели инфраструктуры рисуются нейтральным цветом, тоньше любой семьи маршрута.

### 7.3. Confidence на карте и в панели (D-21, FRONTEND-11)

Уровни (из API) — порядковая шкала MVP по таблице правил backend (S6-41): High, Medium, Low, Speculative; числовых порогов клиент не знает и не показывает. Рисуется `final_level` = min(уровень наблюдения, потолок репрезентативности). API отдаёт `confidence {level, observation_level, weakest, coverage, basis[]}` и `representativeness {level, substituted_from, cap}` без `score`; числовой индекс — Phase 2 после калибровки (ECE < 0,05, условие №41), аддитивно.

| Уровень | Линия | Дополнительный сигнал (не прозрачность) |
|---|---|---|
| High | opacity 1,0 `[E]` | — |
| Medium | 0,75 | — |
| Low | 0,5 | кольцо на бейдже маршрута, чип «Low» в панели |
| Speculative | 0,3; по умолчанию **скрыт** (D-21): вместо линии — свёрнутая строка «есть гипотеза уровня Speculative, скрыта» с кнопкой показа, на карте маршрут появляется только после раскрытия (S5-67) | то же + пометка «гипотеза» |

Прозрачность различима хуже, чем 3 уровня `[E]`, поэтому смысл дублируется чипом уровня в карточке маршрута и в подписи легенды.

**Карточка маршрута** (RouteCard) — состав:
- главная подпись: **класс доказательства** (`evidence_class`: «измерено из X», «наблюдалось у peer Y», «гипотеза») и точность (радиус, если есть);
- две строки: «Достоверность наблюдения» и «Насколько это путь из A» (репрезентативность, `substituted_from`);
- `final_level` — чип; `weakest` («слабое звено: фактор …, позиция …») кликабельно подсвечивает элемент на карте;
- `coverage`, `data_as_of`, `provenance` (раздел 14); `basis[]` — раскрывающийся список;
- числового индекса в MVP нет; прозрачность, скрытие и чипы определяются **уровнем из API**, без порогов на клиенте; методика (таблица правил) публикуется ссылкой.

**Точность позиции и фактор G (S5-03).** Фактор G входит только в confidence узла `geo_projection` (позиция hop'а) и в `basis[]` этого узла; в достоверность маршрута он не входит, поэтому верная, но грубая позиция не понижает уровень наблюдения. Точность позиции показывается подписью радиуса (`hops[].geo.radius_km`) и основанием узла; на чип уровня маршрута она не влияет.

### 7.4. Палитра и контраст

> **Тёмная тема (2026-12-16):** порядок слотов — голубой `#56B4E9`, оранжевый `#E69F00`, зелёно-бирюзовый `#009E73`, пурпурный `#CC79A7`, жёлтый `#F0E442`, красно-оранжевый `#D55E00`, синий `#0072B2`, светло-серый `#D9DEE4` (вместо тёмно-серого `#333333`, невидимого на тёмной подложке). Ореол линии — свечение цвета маршрута и тёмный casing.

8 цветов палитры Okabe–Ito `[S]` (Okabe & Ito, Color Universal Design, https://jfly.uni-koeln.de/color/): оранжевый `#E69F00`, голубой `#56B4E9`, зелёно-бирюзовый `#009E73`, жёлтый `#F0E442`, синий `#0072B2`, красно-оранжевый `#D55E00`, пурпурный `#CC79A7`, тёмно-серый `#333333` вместо чёрного. Выбор пользователя ограничен этой палитрой (radio-group со swatch'ами, доступен с клавиатуры); индексы хранятся в URL (`c`). Произвольный цвет не предлагается: контраст не гарантируется (открытый вопрос 19.8). Каждая линия имеет **casing** (контрастный ореол), чтобы графика держала ≥ 3:1 к basemap (WCAG 1.4.11 AA `[V]` https://www.w3.org/TR/WCAG22/); жёлтый и оранжевый без casing на светлой подложке этого не дают.

### 7.5. Подстановка S0–S4 и L0–L5 на карте (D-27, FRONTEND-2)

| Ситуация | Отображение |
|---|---|
| S0, S1 | без баннера; чип уровня и подпись «наблюдаемый суффикс» у S1 |
| S2 | AS(A) не вписывается в цепочку U: ребро A–U — отдельный сегмент-присоединение (`rt-logical-attach`) со статусом «наблюдаемая смежность; выбор A не наблюдался»; при нескольких U — набор путей всех U без выбора |
| S3 | баннер «Показан путь из AS X, не из A»; узел vantage схематичный с пунктиром (FR-6) |
| S4 | «Общий хвост ≥ 50% peer'ов»; уровень Speculative, **свёрнут по умолчанию** строкой «есть гипотеза уровня Speculative, скрыта» с кнопкой показа; на карте — после раскрытия (S5-67, замечание 18.2) |
| Соединитель A → vantage | отдельный слой `rt-substitution-line`, заголовок «Путь из <vantage>, не из A», в метрики и подсчёт не входит |
| L1–L3 (измерение) | подпись probe: «ближайший по уровню L{n}»; L4–L5 — только по явному выбору, подпись «региональная выборка»; A = город без сети → L4 с потолком Low (FR-5) |
| ASN-конец | **без точки на карте** (FR-6, `pos = null`); показывается в панели; `RTT_lb` и дуга получают `ENDPOINT_NOT_POSITIONED` (S5-66, замечание 18.1) |

---

## 8. Геометрия: densify, антимеридиан, диски

### 8.1. Где что считается (D-30)

| Геометрия | Где |
|---|---|
| Клиентские дуги маршрутов (API отдаёт узлы и сегменты со ссылками на узлы) | **Web Worker**: densify great-circle ≈ 1°, антимеридиан, упрощение по zoom |
| Диски `rtt_bound` | worker: геодезический круг вокруг `geo.node` |
| Серверные дуги (кабели; агрегаты Phase 2) | сервер: `ST_Segmentize(geography)` + разрез по 180° до записи в GeoJSONSeq; клиент ничего не режет |
| Длины | сервер: `ST_Length(geography)`; клиент длину не считает |
| Области | сервер, геодезический буфер (Phase 1.5) |

### 8.2. Правила worker

1. **`schematic` (логическая дуга).** Конечные позиции — только узлы, которые API вернул с `pos ≠ null` (S5-66, замечание 18.1): для IP — город DB-IP Lite с подписью «по geo-IP, не проверено», для prefix — только если весь префикс покрыт одним городом, для ASN и geo-IP уровня страны — `pos = null`; для S3/S4 начальный узел — vantage. **Дуга рисуется, только если `pos` есть у обоих концов**; иначе — маркеры доступных концов и панель AS-цепочки. Приподнятая дуга строится в плоскости карты: квадратичная кривая Безье с отклонением ≈ 0,2 × длина хорды `[E]`, плавное убывание к концам. Промежуточные AS — равномерно по дуге (D-30). Запрещённые якоря — штаб-квартира, страна регистрации, центроид присутствия AS: узлам с `pos: null` позиция **не выдумывается**.
2. **`great_circle` / `sea_abstract` / `schematic` для `measured`.** `npoints = ceil(угловое расстояние / 1°) + 1` (минимум 2) для `@turf/great-circle`; линия рисуется длинным пунктиром. `sea_abstract` — межконтинентальный участок, абстрактная дуга.
3. **Антимеридиан в Mercator.** Основной приём — «долгота ±360°» (развёртка: каждая следующая долгота выбирается так, чтобы |Δlon| ≤ 180°): одна непрерывная фича, `renderWorldCopies: true` делает её сплошной на любом центре карты; допустим только для GeoJSON-source, не для MVT (D-30) `[V]` (пример MapLibre «line that crosses 180th meridian»). Запасной приём — разрез Turf на `MultiLineString`. Выбор подтверждает визуальная регрессия набора из 4 кейсов (17.2); для полигонов дисков через ±180° поведение развёрнутых координат `[U]`, при дефекте — разрез.
4. **Полюса.** Широта клампится к ±85,05° (предел Mercator); полярная пара входит в тестовый набор.
5. **Диск.** `@turf/circle`, `steps: 64`, `units: kilometers`, радиус = `hops[].geo.radius_km`, центр = позиция `geo.node`. Рисуется **радиус hop'а**, а не `accuracy_radius_m` узла-якоря (тот показывается только подписью; S5-67, замечание 18.3). Диск рисуется, если API вернул `geo.node` и `hops[].geo.radius_km`; радиус и `position_basis` клиент не проверяет — их гарантирует контрактный тест backend (S6-31), как в разделе 9 и инварианте 2. IXP-hop не исключается: диск `rtt_bound` от якоря строится по общим правилам, к нему добавляется подпись IXP (S6-29).
6. Выход worker — GeoJSON-фичи по схеме 6.2 + диффы (по `fid`); сообщения — transferable-массивы; один worker на вкладку.

### 8.3. Тестовый набор антимеридиана (D-30)

Фиджи — Самоа, Токио — Лос-Анджелес, Окленд — Гонолулу, полярная пара. Unit-тесты worker (непрерывность, отсутствие «обратного» перехода через карту, число вершин) и визуальная регрессия в Mercator (Playwright, раздел 17). Globe — Phase 2. SwiftShader в CI смещает позиции в GlobeView `[V]` (Stage 2 §13) — к MVP не относится, пиксельные сравнения globe не планируются.

---

## 9. Измеренный маршрут в профиле MVP

Профиль MVP (ADF §5.6, R3-1, R3-2): диск у probe-якоря, подписи IXP, список hop'ов. Это скорее «список hop'ов с подсказками и несколькими дисками у старта, чем карта пути» (цена варианта C, ADF «Ревизия 3»); UI не должен создавать иного впечатления: в UX и маркетинге 1b «путь на карте» не обещается, формулировка — «список hop'ов с подсказками; диски — где есть облачный якорь» (IR15-1). Объём UX дисков 1b зависит от K5 (доля измерений, у которых probe по умолчанию — якорь; порог ≥ 20% `[E]` на эталонных сценариях SP-10, G0-5 в середине 1a; S6-13): при K5 < 20% UX строится вокруг списка hop'ов, а для дисков остаются отрисовка и легенда (≈ 0,25 ИМ — в буфер).

| Элемент | Правило отображения |
|---|---|
| Probe | маркер; подпись «позиция проверена по облачному региону» (`position_basis = cloud_region`) или «заявленная позиция, не проверена» (`declared`) |
| Диск | единственная подпись основания: «граница по RTT от probe с проверенной позицией (облачный регион)». Радиус = 100 км × RTT_min + `u_anchor_km` региона якоря (по умолчанию 100 км; `cloud_region_metro`, S6-31, D-06); считает backend, клиент берёт `hops[].geo.radius_km`. Смысл для пользователя: «граница по скорости сигнала в волокне (≈ 2/3 c) и проверенному облачному региону probe: hop почти наверняка внутри круга»; та же оговорка — в tooltip диска (формулировки [08](08-network-routing-engine.md) §9.2). Метка `[E]` у 100 км/мс сохраняется |
| Концентрические диски | диски одного probe — кольца без заливки с номером hop'а; заливка и подсветка — у выбранного hop'а; номера на кольцах не перекрываются (`text-allow-overlap: false`), полный перечень — в списке |
| Hop без диска | остаётся в списке: «≤ N км от probe (по RTT)» (`distance_bound_km`), причина `GEO_PROBE_POSITION_UNVERIFIED` или `GEO_RADIUS_TOO_LARGE` в tooltip |
| Hop из LAN IXP | подсветка объекта IXP (мультиточка площадок), подпись «адрес из LAN IXP X; площадки: …»; **позиции hop'а в городе IXP нет никогда**; если у hop'а есть `geo.node` по `rtt_bound` от якоря — диск по общим правилам (центр — метро якоря) **плюс** подпись IXP, исключений по `hop_class` нет (S6-29); confidence ≤ Medium |
| rDNS | сырой PTR в списке, без разбора и без позиции |
| DB-IP | только страна текстом «по geo-IP, не проверено», без точки; город hop'а по DB-IP, rDNS или заявленной позиции probe не используется никогда (S5-01) |
| Точка B | по правилу конечных точек D-22 и S5-66: город DB-IP Lite, подпись «по geo-IP, не проверено»; ASN и страна — без точки (`ENDPOINT_NOT_POSITIONED` там, где нужна позиция) |
| Соединение | длинный пунктир по порядку прохождения: «порядок прохождения, не трасса»; межконтинентальный участок — `sea_abstract` |
| Областей | нет (только калиброванный профиль Phase 1.5) |
| `UNCONFIRMED_HOP_AS` | значок «AS не подтверждена» в строке hop'а; hop исключён из AS-выравнивания (решает backend) |

Режим «список»: если G0-5 не пройден (нет облачных тегов в MTR, контрактный тест красный или K5 < 20%), диски выключены флагом или ужаты до отрисовки и легенды, на карте — только probe, подсвеченные IXP и B; список hop'ов остаётся. Клиент ориентируется на данные API (нет `geo.node`), а не на собственную проверку.

Покрытие дисками низкое (риск №8, 11.2 №32): диск получают hop'ы в пределах ≈ 1–2 мс RTT от облачного probe-якоря, и только если выбранный probe — якорь; у типичного измерения дисков может не быть (S6-32). При равном уровне L подбор предпочитает probe-якорь (08 §3.5), K5 считается в отчёте SP-05. Честное сообщение при трассе без дисков: «По этой трассе нет hop'ов, чью позицию можно ограничить; показан список» — без извинений и без заполнения пустоты догадками. Отчёт о покрытии — вход в 15 и G1.5-geo.

Таблица hop'ов (также табличная альтернатива карте, раздел 13): `#`, IP, PTR, AS (`ip_asn`; источник `ip_asn_source` — в tooltip), RTT min/avg/max, потери, класс (`hop_class`), позиция (диск / «≤ N км» / подпись IXP).

---

## 10. Панели и сценарии UI

### 10.1. Раскладка

| Панель | Desktop | Mobile |
|---|---|---|
| Search | верхняя панель, `/` или `Ctrl/Cmd+K` | верхняя строка, полноэкранный режим при фокусе |
| Layers и Filters | левая рейка (сворачиваемая) | `BottomSheet`, вкладки |
| Routes (список, цвет, вкл/выкл, порядок, удаление) | правая вкладка | sheet |
| Inspector (AS, IXP, prefix, IP, кабель, hop) | правая панель | sheet, 3 snap-точки (peek, half, full) |
| Compare | нижняя выдвижная панель или вкладка | полноэкранный sheet, горизонтальная прокрутка и режим «карточки» |
| Settings (язык, режим качества, подсказки) | popover | sheet |
| Мои измерения и аккаунт (1b, вошедшие) | отдельные экраны | отдельные экраны |
| Атрибуция и легенда | угол карты | компактный значок «©», доступный в 1 касание; не перекрывается sheet'ом (`map` получает нижний padding высотой sheet в peek) |

Панели монтируются по требованию (код-сплиттинг). Mobile в 1a: поиск, карточки, одиночный A→B, просмотр permalink и сравнений; редактирование набора маршрутов — desktop-first (ADF §7.2).

### 10.2. Сценарии

| № | Сценарий | Шаги и вызовы | Исходы и ошибки |
|---|---|---|---|
| UI-1 | Первый запуск | карта, слои по умолчанию (basemap, IXP), онбординг «Как читать карту» (3 карточки: семья линии, диск = граница по скорости сигнала в волокне — hop почти наверняка внутри круга, уровень достоверности); примеры пар (SP-10 `[E]`) | онбординг закрывается и не возвращается (`ui` в `localStorage`) |
| UI-2 | Поиск объекта | ввод → классификация на клиенте (ASN, IP, CIDR, `asn:`, `ix:`, `country:`, текст) → `GET /v1/search` (страны — локальный справочник) → результат → Inspector; действия «Задать как A» и «Задать как B» (12) | пустой результат; `ENDPOINT_AMBIGUOUS` — выбор из вариантов |
| UI-3 | Логический маршрут | A, B → `endpoints/resolve` → `GET /v1/routes` → карточка маршрута, AS-цепочка, подстановка, confidence | `TARGET_NOT_IN_RIB`, `DATA_REBUILDING`, `410` — раздел 10.3 |
| UI-4 | Город или объект как B | клик по городу или объекту → «Выберите сеть» (подсказки `resolve`) | `ENDPOINT_NEEDS_NETWORK_CHOICE`; скрытого выбора «какого-нибудь IP в городе» нет (ADF §5.3) |
| UI-5 | Измерение (1b) | кнопка по состоянию входа (`GET /v1/me`): «Войти, чтобы измерить» или «Измерить с 3 probes» (решение клиента, не статус сервера; S5-48) → вход (OIDC, возврат в состояние) → согласие → `POST /v1/measurements` (`Idempotency-Key` обязателен) → 202 → очередь с позицией → SSE или polling → результат | `QUOTA_EXHAUSTED`, `PROVIDER_BUDGET_EXHAUSTED`, `POLICY_DENIED`, `TARGET_OPTED_OUT`, `NO_PROBE_WITHIN_LEVEL`, `LEVEL_REQUIRES_EXPLICIT_CHOICE`, `PROVIDER_UNAVAILABLE`; статусы `expired` / `rejected` / `failed`. **Два пути отказа (S5-56):** отказ при приёме (политика целей, opt-out, квота, лимит на цель) — синхронный Problem без ресурса (`403`/`422`/`429`), сообщение у формы, карточки измерения нет; статус `rejected` ставится только после приёма (повторная проверка перед отправкой, kill-switch, отказ провайдера) и показывается в панели измерения |
| UI-6 | Несколько маршрутов | «Добавить маршрут» → UI-3 → слот, цвет, бейдж; включение, выключение, смена цвета, порядок | лимит 8 / 5, подсказка (раздел 11.4) |
| UI-7 | Сравнение | выбрать ≥ 2 → Compare → вкладки | [`ui-route-comparison.mmd`](diagrams/ui-route-comparison.mmd); раздел 11 |
| UI-8 | Permalink | «Поделиться» → `POST /v1/snapshots` (анонимно допустим; `Idempotency-Key` необязателен) → `/s/{snap_id}`; открытие ссылки; автор (вошедший) видит кнопку «Скрыть» (`POST /v1/snapshots/{snap_id}/hide`, S6-22): скрытый snapshot → `404`. Измеренная часть snapshot'а с некурируемой целью у анонима заменена заглушкой «видно после входа» (S5-57); при `meta.superseded_route_id` URL обновляется | `snapshot.stale` — баннер «данные закреплены на {дата}; пересчитать»; `404`; значения отозванных источников — `null` + пометка |
| UI-9 | Деградация | нет WebGL2 или потеря контекста → `table-only`; режим экономии | раздел 15.5 |
| UI-10 | Mobile | поиск → карточка → одиночный A→B → sheet; просмотр сравнения карточками | polling вместо SSE |
| UI-11 | Мои измерения (1b, вошедшие) | `GET /v1/me/measurements` (`private, no-store`, курсор; срок связи — S5-74); открытие записи → `/m/{id}`; нужен и для DSAR | пусто; «скрыть» — отзыв согласия «виден другим» (S6-23) |
| UI-12 | Аккаунт (1b) | `GET /v1/me`: `sessions[]` (без IP), «Выйти везде» (`/auth/logout` `scope=all`), «Удалить аккаунт» (`DELETE /v1/me`; нужен вход не старше ≈ 10 мин `[E]`, иначе `REAUTH_REQUIRED` → повторный вход; связь с измерениями обнуляется сразу, snapshot'ы аккаунта удаляются); экспорт и прочие запросы — письмом на privacy@ ≤ 30 сут. `[E]` | отзыва отдельной сессии и API отзыва согласий нет (S6-23) |

«Первый успех без аккаунта» (1b, PRODUCT-9): на пустом экране — примеры популярных пар, кешированные измерения **курируемых целей** (≈ 20–50 общеизвестных целей `[E]`, список ведёт product; запускают их вошедшие пользователи с согласием, системных измерений в MVP нет) с указанием возраста (старше 30 мин — подпись возраста, ADF §5.5), вход в одну кнопку с возвратом в состояние. Результаты `measured` видят вошедшие; анонимы — только курируемые цели. Попадание в кеш не вызывает провайдера и не тратит MC, но входит в лимит «≤ 5 уникальных целей в сутки» (S5-57). Продуктовая метрика — время до первого маршрута ≤ 60 с (D-24, ADF §7.4): клиент измеряет интервал «загрузка → первый `ready`» и шлёт обезличенное событие (без значений A, B, ASN, prefix — D-16).

Согласие на измерение (1b; тексты — [11](11-security.md), [07](07-api-design.md)): attestation «имею право измерять эту цель»; согласие «результат виден другим вошедшим пользователям NetScope» (FR-12; анонимам — только курируемые цели, S5-57); явная оговорка, что результат публичен у провайдера Globalping и ссылка живёт ≈ 6 мес. `[V]` (routing §A), «скрыть у нас» не удаляет копию провайдера (UI пишет это явно). Квота показывается заранее (Free: ≤ 10 измерений в сутки, ≤ 5 уникальных целей, ≤ 3 probes; 2 активных).

### 10.3. Пустые состояния и ошибки по `reason_code`

Тексты — в каталоге i18n по ключу кода; API-`detail` напрямую не показывается.

| Код | Где виден | Поведение UI |
|---|---|---|
| `TARGET_NOT_IN_RIB` | элемент `unavailable` | «Цель не покрыта нашей таблицей маршрутов»; предложение другого B |
| `NO_PROBE_WITHIN_LEVEL` | измерение | «Нет probe в допустимом уровне»; предложение расширить уровень (L4–L5 — только явно) |
| `LEVEL_REQUIRES_EXPLICIT_CHOICE` | измерение | диалог выбора L4/L5 с подписью «региональная выборка» |
| `QUOTA_EXHAUSTED` / `PROVIDER_BUDGET_EXHAUSTED` | измерение | остаток квоты, время сброса; кэшированные примеры |
| `POLICY_DENIED` / `TARGET_OPTED_OUT` | измерение | нейтральный отказ без раскрытия деталей политики |
| `SOURCE_NOT_DISPLAYABLE` | любое поле | «—» + «значение недоступно по условиям лицензии источника» |
| `KIND_NOT_APPLICABLE` | `compare` | «—» + «метрика неприменима к этому типу маршрута» (только когда метрика не определена для `kind`) |
| `ENDPOINT_NOT_POSITIONED` | `compare` (`RTT_lb`), логическая дуга | «—» + «у конечной точки нет позиции (ASN, адрес без города или только страна): расстояние и дуга не строятся»; показана AS-цепочка и маркеры доступных концов (S5-06, S5-66) |
| `NO_VANTAGE_FOR_SUBSTITUTION` | элемент `unavailable` | «Цель есть в таблице маршрутов, но ни один источник не дал пути»; предложение другой цели или измерения (S5-06) |
| `MEASUREMENT_NOT_REQUESTED` | элемент `measured` в `RouteSet` | не ошибка: «Измерение не запрошено» + кнопка по состоянию входа: «Войти, чтобы измерить» или «Измерить» (`links.measure`; S5-48) |
| `ENDPOINT_UNRESOLVABLE` | ввод (`422`) | ошибка у поля: «имя не разрешилось в адрес»; повтор вручную |
| `ENDPOINT_AMBIGUOUS` / `ENDPOINT_NEEDS_NETWORK_CHOICE` | ввод | выбор из вариантов / сети |
| `GEO_RADIUS_TOO_LARGE` | hop | «≤ N км от probe (по RTT)» без диска |
| `GEO_PROBE_POSITION_UNVERIFIED` | hop | то же + «позиция probe не проверена» |
| `GEO_METHOD_NOT_VALIDATED` | hop | только калиброванный профиль (Phase 1.5); в MVP не приходит |
| `TIME_WINDOW_MISMATCH` | `compare.warnings` | баннер, ответ `200` |
| `PROVIDER_UNAVAILABLE` | измерение | «Провайдер недоступен»; измерение не потеряно (refund на сервере) |
| `DATA_REBUILDING` | `503` | баннер и backoff; остальное работает |

**Транспортные коды (07 §4.4).** `Problem.code` — объединение двух словарей; у каждого кода свой текст в каталоге i18n.

| Код (HTTP) | Поведение UI |
|---|---|
| `BAD_REQUEST` (400), `VALIDATION_ERROR` (422), `IDEMPOTENCY_KEY_REQUIRED` (400), `IDEMPOTENCY_KEY_REUSED` (422) | сообщение у поля по `errors[]`, без автоповтора; в телеметрию — событие без значений |
| `AUTH_REQUIRED` (401) | вход с возвратом в состояние (FRONTEND-9) |
| `REAUTH_REQUIRED` (403) | повторный вход перед удалением аккаунта (UI-12) |
| `CSRF_FAILED` (403; только при сессии, S6-17) | обновить токен через `GET /v1/me` и повторить один раз |
| `TURNSTILE_FAILED` (403) | заново показать Turnstile и повторить один раз |
| `FORBIDDEN` (403), `NOT_FOUND` (404) | нейтральное пустое состояние (чужое или скрытое неотличимо от несуществующего) |
| `IDEMPOTENCY_IN_PROGRESS` (409), `STATE_CONFLICT` (409) | повтор с тем же ключом после паузы; при конфликте состояния — обновить ресурс |
| `ROUTE_VERSION_RETIRED` (410), `CURSOR_EXPIRED` (410) | пересчёт по `links.current` (4.3); курсор — начать список заново |
| `PAYLOAD_TOO_LARGE` (413) | сообщение |
| `URI_TOO_LONG` (414) | переход на `POST compare` по спецификациям |
| `RATE_LIMITED`, `TARGET_RATE_LIMITED` (429) | действие заблокировано до `Retry-After`, обратный отсчёт, без автоповтора раньше срока |
| `INTERNAL_ERROR` (500) | баннер, повтор вручную |
| `SERVICE_UNAVAILABLE` (503), `SERVICE_READ_ONLY` (503, S5-36) | баннер, чтение работает, backoff по `Retry-After` |

---

## 11. UI сравнения маршрутов

Диаграмма потока — [`ui-route-comparison.mmd`](diagrams/ui-route-comparison.mmd) (ниже, раздел 11.5 воспроизводит её). Поток данных backend (выравнивание, проекции) — `route-comparison-flow` в [08](08-network-routing-engine.md).

### 11.1. Состав

- **Список маршрутов** (Routes): строка на `route_id` — номер-бейдж, цвет (swatch, меняется), тумблер видимости, семья и чип уровня, A → B, статус (`pending`, `partial` — с индикатором), удалить, «показать на карте» (`fitBounds`).
- **Compare** (≥ 2 включённых маршрута): три вкладки.
  1. **Метрики** — таблица «маршруты × метрики» (у `measured` — `reached_share`, S6-18);
  2. **Различия** — выровненные цепочки AS («subway diff»): общие участки на одной линии, расхождения ветвями; prepending свёрнут с бейджем `×3`, AS_SET `{…}`; hop'ы с `UNCONFIRMED_HOP_AS` показаны, но отмечены как исключённые из выравнивания (решает backend, `alignment.ops`);
  3. **Общее** — списки общих AS, IXP и городов; переключатель «показать только различия». У элемента «город» (гранулярность 1b, S5-01) показывается подпись основания по полю основания в `basis[]` (`anchor_metro` / `ixp_city` / `endpoint_geoip` или эквивалент, формат — 07 §9.6): «метро probe-якоря», «город IXP, не позиция роутера», «по geo-IP». У многоплощадочного IXP элемент — только сам IXP. Города hop'а нет и быть не может.
- Данные — только из `GET /v1/routes/compare?ids=` (≤ 8; при `414` — `POST` по спецификациям). `compare` с `m.`-идентификаторами доступен только вошедшим (иначе `401 AUTH_REQUIRED`) и приходит `private, no-store`. Клиент рисует `alignment`, `shared`, `similarity`, `metrics`.

### 11.2. Метрики ТЗ → MVP

| Метрика ТЗ | В MVP | Фаза |
|---|---|---|
| Число AS | `as_count` у всех `kind` | 1a |
| Число сетевых переходов | `hop_count` у `measured`; у логических `null` + `KIND_NOT_APPLICABLE` (метрика не определена для `kind`) | 1b |
| Latency | RTT min/p50 у `measured`; у логических — RTT_lb (нижняя граница по расстоянию), подпись «оценка снизу, не измерение»; если у конечной точки нет позиции — `null` + `ENDPOINT_NOT_POSITIONED` | 1b |
| Физическая длина | в 1b нет; Phase 1.5 с калиброванным профилем (`distance_lb_km` по большой окружности, `ST_Length`); нижняя оценка по радиусам не публикуется (S6-18) | 1.5 |
| Общие узлы и участки | общие AS (1a); IXP и города — между измеренными (1b); город — только из трёх источников S5-01, город логического пути в MVP не сравнивается | 1a, 1b |
| Различия | LCS-выравнивание, Jaccard | 1a |
| Доступность и стабильность | доступность — 1b, только `measured`: `reached` (последний hop — цель), `dst_loss_pct` из MTR, в `compare.metrics` — `reached_share`; стабильность и `originated_at` — Phase 2 (S6-18) | 1b / Phase 2 |
| Альтернативные варианты прохождения | набор путей S2 (несколько U) и `RouteSet.items`; top-k `logical_inferred` | 1a / Phase 2 |

### 11.3. Сравнение разных `kind`

Допустимо только через `projection` на общей гранулярности (AS); таблица группирует колонки по типу данных, неприменимое — «—» с причиной. Колонка маршрута, для которой применена проекция, помечена «lossy: проекция {method}» (`projections[]`); IXP и город для логического пути не показываются: город логического пути в MVP не сравнивается (S5-01). `TIME_WINDOW_MISMATCH` (разница `observed_at` > 6 ч `[E]`) — баннер, не блокировка; окно `observed_window` показывается в заголовке. Если `dataset_version` маршрутов различаются, сервер добавляет `warnings`; клиент предлагает пересчитать (07 §11.9).

### 11.4. Лимиты и поведение

Лимит слотов — 8 desktop, 5 mobile; по умолчанию открыто 3 (D-09); единица счёта — нарисованная линия (`route_id`, S5-67). При достижении лимита «Добавить» блокируется подсказкой и предложением убрать маршрут. Сервер принимает ≤ 8 и не различает устройство (07 §9.6), поэтому ограничение на mobile — клиентское. «Лучшее значение» в строке подсвечивается значком и текстом, не только цветом; сортировка по колонке.

Синхронная подсветка: единый `hoverRef` в мини-сторе; наведение на ячейку, узел диффа или строку → `rt-highlight` и `rt-shared-overlay`; наведение на сегмент карты → подсветка ячейки и строки diff. Таблица — `role="grid"` с roving tabindex (или `<table>` с `scope`); Enter — «показать на карте»; `aria-live="polite"`: «Маршрут 2 добавлен: 5 AS, расхождение с маршрутом 1 в позиции 3».

Экспорт (CSV, PNG) — Phase 1.5; PNG с атрибуцией, впечатанной в изображение и неперекрываемой рамкой (INFRA-8; правило — раздел 14).

### 11.5. Поток взаимодействия

```mermaid
flowchart TD
  Open["Открытие приложения<br/>или permalink"] --> Has{"В URL или snapshot<br/>есть маршруты?"}
  Has -- "нет" --> Empty["Пустое состояние:<br/>поиск и примеры пар"]
  Has -- "да" --> Restore["Восстановление маршрутов<br/>из URL, /m/id или /s/snap_id"]
  Empty --> Pick["Омнипоиск:<br/>Задать как A и как B"]
  Pick --> Resolve["GET /v1/endpoints/resolve"]
  Resolve --> Net{"Нужна сеть?<br/>ENDPOINT_NEEDS_NETWORK_CHOICE"}
  Net -- "да" --> Choose["Панель выбора сети"]
  Choose --> Resolve
  Net -- "нет" --> Fetch["GET /v1/routes<br/>RouteSet"]
  Restore --> Fetch
  Fetch --> St{"Статус элемента<br/>RouteSet"}
  St -- "ready" --> Draw["Рисуем маршрут:<br/>семья, цвет, номер-бейдж"]
  St -- "pending" --> Wait["Ожидание измерения:<br/>очередь, SSE или polling"]
  Wait --> Draw
  St -- "unavailable" --> Reason["Пустое состояние<br/>по reason_code"]
  Draw --> Ctl["Управление маршрутом:<br/>вкл и выкл, цвет из палитры,<br/>порядок, удаление"]
  Draw --> More{"Добавить ещё<br/>маршрут?"}
  More -- "да, слоты есть" --> Pick
  More -- "лимит 8 desktop или 5 mobile" --> Limit["Подсказка о лимите,<br/>предложение убрать маршрут"]
  Draw --> Two{"На карте 2 или больше<br/>включённых маршрутов?"}
  Two -- "да" --> Cmp["GET /v1/routes/compare?ids"]
  Cmp --> Kinds{"kind маршрутов<br/>разные?"}
  Kinds -- "да" --> Proj["Сравнение только через projection<br/>на гранулярности AS, пометка lossy"]
  Kinds -- "нет" --> Warn{"В warnings есть<br/>TIME_WINDOW_MISMATCH?"}
  Proj --> Warn
  Warn -- "да" --> Banner["Баннер: маршруты сняты<br/>с разницей больше 6 ч"]
  Warn -- "нет" --> Tabs["Вкладки сравнения"]
  Banner --> Tabs
  Tabs --> Met["Метрики:<br/>таблица маршруты × метрики"]
  Tabs --> Diff["Различия:<br/>выравнивание AS-цепочек"]
  Tabs --> Shared["Общее:<br/>общие AS, IXP, города"]
  Met --> Hover["Наведение на ячейку,<br/>строку или сегмент карты"]
  Diff --> Hover
  Shared --> Hover
  Hover --> Sync["Синхронная подсветка:<br/>карта и таблица"]
  Tabs --> Share["Поделиться:<br/>POST /v1/snapshots"]
  Share --> Link["Ссылка /s/snap_id"]
```

---

## 12. Поиск, фильтры, выбор объектов

**Омнипоиск.** Классификация ввода на клиенте мгновенно: `AS15169`, `as 15169`, число 5–10 цифр — ASN (при неоднозначности «число» показываются группы), IPv4/IPv6 литерал, CIDR, квалификаторы `asn:`, `ix:`, `country:`, `cable:`, иначе текст (имя AS, группа организации, город, IXP по `display_scope`). Запрос `GET /v1/search?q=&types=` с debounce ≈ 150 мс `[E]`; серверный p95 ≤ 100 мс (D-24). Страны — по локальному справочнику Natural Earth (≈ 250 записей), встроенному в сборку SPA `[E]`; типа `country` в `GET /v1/search` нет (07 §11.1). Квалификатор `country:` или совпадение с названием страны даёт действия «Показать» (`fitBounds` по bbox страны) и «Фильтр IXP по стране»; «Задать как A» — только для `measured`, подбор probe по стране (ADF §5.3). Действия в строке результата для остальных объектов: «Показать», «Задать как A», «Задать как B». Недавние запросы — только локально, без IP (опция «не запоминать»). Города и организации ищутся через `GET /v1/search`; внешних геокодеров нет (приватность, лицензии).

**Фильтры (1a):** `FilterSpec` — слои, `kind`, минимальный уровень достоверности, страна (для IXP). Компиляция: фильтры слоёв MapLibre и `setFilter` у `routes`. Выбранные объекты и маршруты, видимые по выбору пользователя, фильтром не скрываются. Счётчик активных фильтров и «Сбросить». DataFilterExtension (deck.gl) — Phase 2.

**Множественный выбор.** Shift/Ctrl/Cmd-клик по объектам или чекбоксы в списках (mobile); хранится в `sel`; предел ≤ 8 объектов `[E]` (равен лимиту маршрутов, ограничивает длину URL). Панель «Выбрано (N)»: таблица ключевых полей рядом, «Приблизить» (`fitBounds`), «Задать как A» и «Задать как B» для сетей.

**Связи между объектами.** В MVP — маршруты и списки соседей/участников в карточках (AS: соседи с `position_stats`; IXP: площадки). Линии связей между объектами на карте — агрегаты Phase 2 (`link_geo_hint`, потолок Low, `map/objects` вне MVP).

---

## 13. Доступность и i18n

Цель — WCAG 2.2 AA для интерфейса вокруг карты `[V]` https://www.w3.org/TR/WCAG22/. Канва WebGL недоступна скринридеру, поэтому у каждой функции есть DOM-эквивалент.

| Требование | Решение |
|---|---|
| 2.1.1 Клавиатура | клавиши MapLibre по умолчанию (`+`/`-`, стрелки) `[V]`; панели, таблицы, комбобокс — полностью с клавиатуры; skip-ссылки «к карте», «к панелям» |
| 2.1.4 Односимвольные сочетания | `/`, `A`, `B`, `Esc` — отключаемые в Settings |
| Альтернатива карте | режим «Только таблица»: маршрут как упорядоченный список (AS-цепочка или hop'ы), Inspector с текстом, таблица сравнения. Он же `table-only` при деградации; для измеренного маршрута таблица hop'ов (раздел 9) |
| 1.4.1 Не только цвет | семья — паттерн, номер-бейдж, чипы и подписи; легенда с образцами |
| 1.4.11 Контраст графики | casing, палитра Okabe–Ito (7.4); для тёмной темы — отдельная проверка (вопрос 19.7) |
| 2.5.8 Размер цели, 2.5.7 Перетаскивание | hit-слой 24 px, 44 px на `pointer: coarse` `[E]`; точки A и B задаются поиском, меню, long-press, кнопкой «взять центр карты»; обязательного drag нет |
| Анимации | в MVP анимаций потоков нет; `flyTo` → `jumpTo` при `prefers-reduced-motion` |
| Живые уведомления | `aria-live="polite"`: «маршрут добавлен», «измерение готово», «режим экономии включён»; ошибки — `role="alert"`; hover не объявляется |
| Фокус | видимый; возврат после закрытия sheet или панели; ловушка фокуса только в модальных (согласие, вход) |
| Тестирование | `@axe-core/playwright` 4.14.1 `[V]` npm (Stage 2) в CI на панелях; ручные проверки NVDA и VoiceOver перед 1a и 1b |

i18n — раздел 4.5. Карта и UI не используют `title`-подсказки как единственный носитель смысла.

---

## 14. Атрибуция и provenance на карте

Требования — ADF §3.5 и infra §D.4 `[V]`: атрибуция генерируется **по видимым слоям из манифеста**; текст и URL приходят из API (`meta.attribution[]`, `layers[].attribution[]`) не HTML (07 §8.3), клиент рендерит текст со ссылкой (`rel="noopener noreferrer"`).

| Источник | Что и где показывается |
|---|---|
| OpenStreetMap (basemap, ODbL Produced Work) | «© OpenStreetMap contributors» со ссылкой на openstreetmap.org/copyright — **всегда** в углу карты; не может быть скрыта; на mobile — компактный значок, раскрывается в 1 касание |
| OpenStreetMap telecom (слой `open-osm-*`: ЦОД, станции высадки; ODbL, S6-02) | подпись «OSM, неполно» в легенде и панели слоя; share-alike относится только к выборке OSM, она или способ её получения — на странице «Источники» `[S]` (юрист подтверждает в SP-01, условие №43); без слияния с PeeringDB, TeleGeography, IX-F |
| Глифы и спрайты стиля basemap | источник и лицензия указываются здесь и на странице «Источники»; если взяты Protomaps basemaps-assets — шрифты SIL OFL, спрайты MIT (производные tangrams/icons) `[V]` https://github.com/protomaps/basemaps-assets |
| Natural Earth, GeoNames | GeoNames — ссылка на странице «Источники» и в результатах поиска городов; Natural Earth не требует |
| IX-F | в панели слоя и на странице «Источники» (по манифесту) |
| RIPE RIS, RouteViews (маршруты) | в карточке логического маршрута: строка «Данные: RIPE RIS, RouteViews» со ссылкой; логотип RIPE NCC, ссылка и boilerplate RIS — на странице «Источники и атрибуция» (требование ToS RIS `[V]` https://www.ripe.net/analyse/internet-measurements/routing-information-service-ris/commercial-use); включение в экспорт — Phase 1.5 |
| DB-IP Lite | «IP Geolocation by DB-IP» со ссылкой — везде, где показано значение, полученное по geo-IP (подпись «по geo-IP», страна hop'а), а не только на отдельной странице (условие DB-IP: на страницах с результатами) |
| Globalping | в карточке измерения: ссылка `links_provider` на первоисточник, оговорка о публичности (раздел 10.2) |
| TeleGeography (кабели, при G0-6) | по манифесту слоя `cables-tg` |
| CAIDA | в MVP не показывается (только QA, `qa_caida`); с Phase 2 — только агрегированные метрики согласия с обязательным цитированием CAIDA (`display_scope = aggregate`, [03](03-data-sources.md) §3.4, §6.3) |

**Правило экспорта и рамок (FOP-04).** Атрибуция по `source_set` видимых данных, включая DB-IP, неотключаема: в PNG-экспорте и OG-миниатюрах (Phase 1.5), в embed (Phase 2) и при любой брендированной рамке; рамка не перекрывает строку атрибуции. Раздел 5.2 и 11.4 (PNG с впечатанной атрибуцией) ссылаются на это правило.

Provenance маршрута (`provenance[]`: `source_id`, `dataset_version`, `license_code`) показывается в раскрывающемся блоке карточки с `data_as_of`; для непубличных источников — только статус «не показывается» (R2-6), никаких имён значений. Страница `/sources` перечисляет все источники с лицензией, версиями, свежестью и `not_displayed` у непубличных. При отзыве слой исчезает вместе с атрибуцией (≤ 4 ч для тайлов, D-08); snapshot после `policy_epoch` отдаёт `null` вместо значений и пометку. `AttributionPanel` не перекрывается панелями (padding `map` под sheet).

---

## 15. Производительность, бюджеты и деградация

### 15.1. NFR клиента (D-24, ADF §8.4; все `[E]`, калибруются в SP-04)

| Метрика | Desktop | Mobile |
|---|---|---|
| LCP p75 (оболочка) / INP | ≤ 2,5 с / ≤ 200 мс | так же |
| Критический JS (оболочка + поиск, без карты; входит в бюджет до первого кадра) | ≤ 180 КБ gz | ≤ 180 КБ gz |
| JS до первого кадра карты (MapLibre main + worker ≈ 297 + 147 КБ gz `[V]`) | ≤ 800 КБ gz | ≤ 700 КБ gz |
| Время до интерактивной карты | ≤ 2,5 с | ≤ 5 с |
| FPS: медиана / p5 | ≥ 55 / ≥ 40 | ≥ 40 / ≥ 30 |
| Память вкладки | — | ≤ 250 МБ |
| Трафик первой загрузки | ≤ 1,5 МБ | ≤ 1,2 МБ |
| Построение маршрута | ≤ 1,2 с | ≤ 2 с |
| Режим экономии | frame time p95 > 28 мс в течение 2 с | так же |
| Время до первого маршрута (продуктовая) | ≤ 60 с | ≤ 60 с |

Серверные и тайловые цели, влияющие на клиент: p95 тайла с edge ≤ 100 мс (холодный ≤ 300 мс), hit ratio ≥ 90% (источник — счётчики Worker в Workers Analytics Engine, сэмплирование ≤ 1% `[E]`; Cache API не виден в Cache Analytics и несовместим с tiered cache `[V]`; единственный порог 90%, 95% в Phase 2 — ожидание; S6-25); p95 логического маршрута ≤ 500 мс; поиск ≤ 100 мс (D-24; ёмкость — [16](16-performance-and-capacity.md)).

### 15.2. Лимиты линий (одна таблица, FRONTEND-5)

| Класс | Desktop: цель / стресс | Mobile: цель / стресс |
|---|---|---|
| Пользовательские маршруты — линии по `route_id` (≈ 500 вершин) | 8 / 10 | 5 / 8 |
| Агрегаты связей (Phase 2) | top-N 300 в viewport; 2 000 / 5 000 | top-N 150; 500 / 1 500 |
| Прочие линии (кабели) | ≤ 5 000 видимых / 50 000 | ≤ 1 500 / 10 000 |

Кабели: ≈ 715 систем и 1 930 landing points (JSON сайта TeleGeography на 2026-12-14 `[V]`, [03](03-data-sources.md) §6.5; печатная карта 2026 — 694 / 1 893) — укладываются в лимиты; кабельные линии не должны превышать целевой лимит видимых фич (LOD задаёт сборщик тайлов).

### 15.3. Разбор JS-бюджета `[E]`

MapLibre main + worker ≈ 444 КБ gz `[V]`. Остаток до лимита первого кадра: 800 − 444 = **356 КБ** desktop; 700 − 444 = **256 КБ** mobile. Критический JS (180 КБ) **входит** в эти лимиты (утверждено, S5-67; замечание 18.4), поэтому на `map-core`, `layers`, `pmtiles` и клиентский код карты остаётся ≈ 176 КБ (desktop) и **≈ 76 КБ** (mobile). После первого кадра код грузится ленивыми чанками; `size-limit` предупреждает при запасе < 30 КБ. Следствия:
- Turf и нормализация геометрии вынесены в worker-чанк, грузятся при первом маршруте и не входят в бюджет первого кадра;
- `pmtiles`, Lingui-каталоги и Zod — под наблюдением size-limit с первого коммита скелета SP-04; полные стили basemap подгружаются как JSON, не как JS;
- панели Compare, Inspector, Settings — отдельные чанки;
- deck.gl (≈ 244 КБ gz `[S]`) не вошёл бы в mobile-бюджет вовсе — ещё одно обоснование отложенного ленивого чанка Phase 2.

Трафик первой загрузки (если лимит ≤ 1,5 / 1,2 МБ включает JS): на тайлы basemap, стиль, глифы (кириллица), спрайт остаётся ≈ 1,5 − 0,8 = 0,7 МБ (desktop) и ≈ 1,2 − 0,7 = **0,5 МБ** (mobile) `[E]`. Это узкое место mobile; проверяется в SP-04 на реальных устройствах (G0-4). Стартовый вид — обзор мира (низкий zoom, небольшое число тайлов).

CI: `size-limit` по двум метрикам JS, Lighthouse CI, регрессия построения маршрута на эталонном наборе (D-24, ADF §2.6).

### 15.4. Как не перегружать браузер (ТЗ §7)

| Практика | Реализация |
|---|---|
| Лимит одновременных линий | 8 / 5 слотов; прочие линии — по таблице 15.2 |
| Viewport-based loading | PMTiles Range-запросы подгружают только видимые тайлы; никакого GeoJSON по viewport для больших слоёв (D-08, «Отклонено») |
| Разбиение наборов | один PMTiles-файл на лицензионный класс; детали объектов — по `id` запросом, не в тайле (в тайлах минимум свойств) |
| Лишние запросы | Query: дедупликация, `staleTime`, отмена `AbortController` при удалении маршрута и смене поиска; квантование bbox не нужно (viewport-запросов к API нет); prefetch соседних тайлов — только desktop |
| Обновление без перерисовки | раздел 6.3 |
| Подписи | `symbol`-слои только от порога zoom; `text-allow-overlap: false`; сбор коллизий дебаунсится |
| WebGL-контекст | один контекст (MapLibre); `webglcontextlost/restored`: пересоздание карты и восстановление `routes` из Zustand и URL (S4 Stage 2) |
| Утечки canvas | при размонтировании карты `map.remove()`, обнуление `width/height` canvas `[S]` (Apple forums 668999/687866) |

iOS Safari: числового лимита памяти нет `[U]` (https://developer.apple.com/forums/thread/687866); WebKit bug 300782 — перезагрузка при WebGL-давлении `[S]` (https://bugs.webkit.org/show_bug.cgi?id=300782); потеря контекста при уходе в фон `[S]` (https://developer.apple.com/forums/thread/737042). Поэтому бюджет памяти ≤ 250 МБ проверяется только на реальных устройствах (iPhone SE-класс и mid-Android, Stage 2 §6.2 — S2).

### 15.5. Три уровня деградации (D-09, D-24)

| Уровень | Когда | Что делает клиент |
|---|---|---|
| `full` | WebGL2 доступен, кадры в бюджете | DPR ≤ 2, все слои, подписи, диски |
| `reduced` | frame time p95 > 28 мс в течение 2 с (режим экономии); либо выбор пользователя | `pixelRatio` ≤ 1,5 `[E]`, `antialias: false`, `fadeDuration: 0`, упрощённая геометрия (допуск ×2 `[E]`), без заливки дисков и необязательных подписей, лёгкие слои IXP; уведомление `aria-live` и кнопка «вернуть полный режим» |
| `table-only` | нет WebGL2, контекст не восстановлен | карта скрывается; поиск, Inspector, список маршрутов, таблица сравнения и таблица hop'ов работают полностью; статичная картинка карты не обязательна |

Авторежим экономии включается по замерам SP-04 на устройствах G0-4 (S6-43); обязательны `table-only` и fallback без WebGL2. Возврат `reduced → full` — только вручную (без «мерцания» режимов) `[E]`. Начальный уровень определяется не по `navigator.deviceMemory` (в Safari нет `[U]`) и не по `WEBGL_debug_renderer_info` (фингерпринтинг), а по рантайм-мониторингу кадров; для `pointer: coarse` DPR ограничен 2 с самого начала.

Мониторинг в проде: `web-vitals` (LCP, INP), p95 frame time по сессиям и tier — обезличенные события, без идентификаторов (D-16).

---

## 16. Фазы и лестница сокращений для frontend

| Ступень лестницы 1b (ADF §7.7) | Что меняется в frontend |
|---|---|
| 1. Кабели | слой `cables-*` не подключается; манифест не содержит класс |
| 2. Сравнение по IXP и городу (город — метро якоря, одноплощадочный IXP, точка B) и RTT | в Compare поля `null` + `KIND_NOT_APPLICABLE`; остаётся уровень AS |
| 3. SSE | остаётся polling (основной путь на mobile и так) |
| 4. «Области» | применена R3 по построению: областей в UI нет |
| 5. Кеш измерений для анонимов | пример-пары без кешированных измерений курируемых целей |
| 6. Несколько маршрутов и сравнение на mobile | на mobile одиночный маршрут; permalink сравнения — просмотр списком |

**Порядок релизов (S6-37, «атлас сначала»).** UI 1a — публичный атлас: карта со слоем OSM, сравнение AS, карточки, snapshot'ы, ToS и приватность для чтения, `/sources`. UI `measured` (вход, согласие, очередь, «Мои измерения», аккаунт) — второй публичный релиз в конце 1b. При отказе заказчика, а также в ветках «нет G0-2», «нет G0-1b», «буфер исчерпан» атлас публикуется в конце 1a без изменений архитектуры.

Не снимается: provenance, confidence, representativeness на каждом маршруте; подписи основания диска; табличная альтернатива; страница «Источники и атрибуция».

Контрольные точки по frontend (SP-04 → G0-4 в Phase 0; середина и конец 1a): FPS и JS в бюджете, Worker hit ≥ 90% (по счётчикам Worker в WAE, S6-25) и p95 edge ≤ 100 мс; в SP-04 сравнивается кеш без Cache API (условие №42). Не пройден G0-4 — план Б тайлов (региональные файлы < 512 МБ или Bunny) и деградация mobile (ADF §7.1).

«BGP-атлас» (если G0-2 не пройден): `measured` и геопроекция выключены флагом, остаются карта, `logical_observed`, сравнение по AS; UI не меняется, тумблер «Измерить» скрыт.

---

## 17. Тестирование и fitness-функции

1. **Архитектурный тест модулей** (eslint-boundaries или dependency-cruiser `[E]`): правила 3.2; запрет импорта `maplibre-gl` вне `map-core`, `layers`, `routes/adapter`.
2. **Антимеридиан** (D-30): unit worker + визуальная регрессия Mercator для 4 кейсов.
3. **Контрактные тесты клиента**: enum'ы и discriminated union генерируются из OpenAPI (нет ручных словарей); каждый ответ маршрута несёт `kind`, `provenance`, `confidence`, `representativeness`, `dataset_version` (ADF §2.6); статическая проверка «в коде нет порогов confidence».
4. **Тест грамматики:** для каждой пары (`kind`, `geometry_kind`) — ровно одна семья; смешанный сегмент не рисуется; `projection` не попадает в `routes`; контрактный тест профиля геопроекции (диск только `rtt_bound` от `cloud_region`, ≤ 300 км; hop LAN IXP — диск от якоря по общим правилам плюс подпись IXP, позиции в городе IXP нет; rDNS и DB-IP без точки; города hop'а нет нигде, S5-01) на фикстуре API.
5. **URL:** round-trip схемы 4.2, клампинг, мусорные параметры, 9 маршрутов → 8.
6. **Лицензионная устойчивость:** `null` + `SOURCE_NOT_DISPLAYABLE` рендерится без падений; слой `available: false` убирается из карты и атрибуции.
7. **a11y:** `@axe-core/playwright` на панелях, сценарий «весь A→B с клавиатуры».
8. **e2e (Playwright):** UI-1…UI-8; восстановление из `/s/{snap_id}`; `410`; `DATA_REBUILDING`; потеря контекста (эмуляция).
9. **Производительность:** `size-limit` (две метрики JS), Lighthouse CI, Web Vitals и FPS на реальных устройствах матрицы SP-04 (не в SwiftShader).

10. **Новые контракты ревизии 4:** разбор `meta.superseded_route_id` (замена слота и URL); `ui_state` snapshot'а проходит Zod-схему 4.2 (неизвестные ключи отброшены, ≤ 8 КБ); заглушка «видно после входа» в snapshot; свёрнутая строка Speculative; дуга не рисуется без `pos` у обоих концов; кнопки измерений по состоянию входа; транспортные коды 10.3.

---

## 18. Замечания к утверждённым решениям

Утверждённое не изменено; ниже — найденные пробелы и противоречия. В Stage 6 у каждого пункта указан итог: «Решено в ревизии 4», «Исправлено в документе» или «Остаётся открытым».

| № | Замечание | Где | Предложение | Итог (Stage 6) |
|---|---|---|---|---|
| 18.1 | **(major)** D-30 требует «схематичную приподнятую дугу A–B» для `logical_observed`, FR-6 — «ASN-конец без точки на карте», а в примере 07 §9.3 у всех узлов `pos: null`, `geo_precision: none`, у `destination_endpoint` нет координат. Для пары ASN → ASN, и даже IP → IP, дуге не за что зацепиться; в D-22 есть «конечные точки: город — DB-IP», но контракт `path.nodes` их не несёт | D-30, FR-6, D-22; 07 §9.3 | Рисовать дугу, **только если** API вернул `pos ≠ null` для обоих концов (geo-IP конечных точек со своим `geo_precision` и подписью «по geo-IP, не проверено»). Иначе — на карте только доступные маркеры, основное представление — панель AS-цепочки (D-30 так и называет её основной). 07 и 08 — подтвердить, кладут ли они `pos` геолокации IP-конечной точки в `path.nodes[0]` и `[last]` | **Решено в ревизии 4: S5-66** — `path.nodes[0]` и `[last]` несут `pos` конечной точки (IP — город DB-IP, подпись «по geo-IP, не проверено»; ASN и страна — `null`); дуга рисуется только при `pos` у обоих концов, иначе маркеры и панель AS-цепочки; `RTT_lb` — `ENDPOINT_NOT_POSITIONED` (8.2, 10.3). Исправлено в документе. |
| 18.2 | **(minor)** «Speculative скрыт по умолчанию» (D-21) и S4 `COMMON_TAIL` с потолком Speculative: маршрут S4 при обычных настройках невидим целиком. Поведение для пользователя в ADF не описано | D-21, §5.4 | Показать свёрнутую строку «Есть гипотеза (общий хвост ≥ 50% peer'ов), скрыта как Speculative» с кнопкой показа; на карте — только после включения. Подтвердить архитектору | **Решено в ревизии 4: S5-67 (1)** — свёрнутая строка «есть гипотеза уровня Speculative, скрыта» с кнопкой показа; на карте — после раскрытия (7.3, 7.5). |
| 18.3 | **(minor)** В 07 §9.4 узел `g1` несёт `accuracy_radius_m = 100000` (неопределённость якоря, U_anchor), а hop — `geo.radius_km = 140` (итоговый радиус диска). Какое значение рисовать, из контракта прямо не следует | D-10, D-30; 07 §9.4 | Зафиксировать: диск строится по `hops[].geo.radius_km` вокруг `geo.node`; `accuracy_radius_m` узла — неопределённость самой позиции якоря, диском не рисуется. Согласовать с 07 и 08 | **Решено в ревизии 4: S5-67 (5)** — диск по `hops[].geo.radius_km` вокруг узла; `accuracy_radius_m` узла-якоря диском не рисуется, только подписью (8.2). |
| 18.4 | **(minor)** Неясно, входит ли «критический JS ≤ 180 КБ» в «JS до первого кадра ≤ 700 / 800 КБ». При входящем варианте на mobile на весь код карты, кроме MapLibre, остаётся ≈ 76 КБ gz (раздел 15.3) — очень тесно | D-24 | Подтвердить трактовку в 16; измерить в SP-04; при невходящем — переписать расчёт | **Решено в ревизии 4: S5-67 (4)** — 180 КБ входят в бюджет 700 / 800 КБ; после первого кадра ленивые чанки; `size-limit` предупреждает при запасе < 30 КБ (3.4, 15.3). |
| 18.5 | **(minor)** Формат URL для 2–8 независимых маршрутов (`a2`, `b2`, `m2`, `c`, `off`) в ADF не определён (D-09 перечисляет только `a`, `b`, `kinds`, `at`, `vantage`), а Stage 2 предлагал иной (`?r=`, `?s=`, `POST /shares`, который в ADF — Phase 3) | D-09 | Принять схему 4.2 как уточнение; отразить `ui_state` snapshot'а в 07 (объект по схеме URL-состояния 4.2, ≤ 8 КБ `[E]`; серверная валидация — 07) | **Решено в ревизии 4: S5-67 (2)** — схема URL утверждена, `ui_state` ≤ 8 КБ `[E]`; исправлено в документе: `ui_state` — сериализация схемы 4.2, не непрозрачный объект (FOP-05). |
| 18.6 | **(minor)** «Слот» маршрута: `RouteSet` может дать несколько `ready` элементов, а измерение с 3 probes — три `measured` (07 §11.11). В ADF «до 8 / 5 маршрутов» без определения единицы счёта; при мобильном лимите 5 одно измерение съедает 3 слота | D-09, D-24 | Считать лимит по `route_id` (раздел 4.4); согласовать с продуктом (вопрос 19.4) | **Решено в ревизии 4: S5-67 (3)** — лимит 8 / 5 считается по нарисованным линиям (`route_id`); результаты сверх лимита свёрнуты в панели (4.4, 6.4). |
| 18.7 | **(minor)** Stage 2 описывал измеренную линию сплошной, но в профиле MVP любое соединение позиционированных элементов — «порядок прохождения, не трасса» (D-30), поэтому у `measured` в MVP сплошной линии нет. Пунктиры логической (точечный) и измеренной (длинный) семей различимы паттерном, дугой и наличием дисков; риск путаницы остаётся | D-09, D-30 | Закрепить различие паттернов (7.2); проверить на интервью SP-10 (≥ 5 интервьюируемых, G0-8) | **Решено в ревизии 4: S5-67 (6)** — паттерны семей закреплены (7.2); их проверяют на интервью SP-10 (≥ 5 интервьюируемых, G0-8) — это задача плана 12, не открытый вопрос документа. |

---

## 19. Открытые вопросы

| № | Вопрос | Кому | Связь |
|---|---|---|---|
| 19.1 | ~~Какие значения `pos` и `geo_precision` получают конечные точки логического маршрута~~ **Закрыт: S5-66** (08, 07 §9.3; замечание 18.1) | — | — |
| 19.2 | Размер вклада `react-aria-components`, `pmtiles`, Lingui-рантайма, Zod в критический JS; нужна ли замена | SP-04, 16 | 15.3 |
| 19.3 | Совместимость макросов Lingui 6.13 с Vite 8 `[U]` | SP-04 | 3.1 |
| 19.4 | ~~Единица счёта лимита 8 / 5~~ **Закрыт: S5-67 (3)** — по нарисованным линиям (`route_id`); 3 probes — до 3 линий | — | 4.4 |
| 19.5 | ~~Вариант «Speculative скрыт» для S4~~ **Закрыт: S5-67 (1)** — свёрнутая строка с кнопкой показа | — | 7.3 |
| 19.6 | Язык в пути (`/ru/…`) и `hreflang` для SEO-оболочки Phase 1.5 | 14, 12 | 3.3 |
| 19.7 | Нужна ли тёмная тема (контраст 1.4.11 проверяется отдельно) и когда | product, 12 | 5.2, 13 |
| 19.8 | Произвольный цвет маршрута: допускать ли (риск контраста) | product | 7.4 |
| 19.9 | Опции `maxTileCacheSize`, отключение поворота клавиатурой в MapLibre 6.22; нужен ли `worker-src blob:` | SP-04, 11 | 5.1 |
| 19.10 | Наличие полей `name:ru` в тайлах Protomaps и покрытие кириллических глифов | SP-04, 10 | 4.5 |
| 19.11 | Разбиение сессий по tier: доля mobile, превышающая бюджет трафика 1,2 МБ | SP-04, [15](15-risks-and-limitations.md) | 15.3 |
| 19.12 | Тексты согласия, оговорки об открытости результатов у Globalping, срок ссылки | 11, 07, 12 | 10.2 |
| 19.13 | Итог K5 (G0-5, середина 1a): объём UX дисков 1b; список курируемых целей (≈ 20–50 `[E]`) — задача product | SP-05, SP-10, product, [12](12-mvp-roadmap.md) | 9, 10.2 |

---

## 20. Источники

**Файлы research и архитектуры**
- `research/stage4/architecture-decisions-final.md` (ADF): §1, §2.4, §2.6, §3.5, §4.2, §5.1–5.8, §7.1–7.4, §8.4; D-08, D-09, D-10, D-18, D-21, D-24, D-27, D-30; реестры 10.7, 10.8, 10.9, 10.12–10.16; «Ревизия 3» (профиль MVP, цена варианта C); «Ревизия 4» (S5-01, S5-03, S5-06, S5-18, S5-30, S5-32, S5-47, S5-48, S5-56, S5-57, S5-66, S5-67, IR15-1, S6-02, S6-13, S6-17, S6-18, S6-19, S6-22, S6-23, S6-25, S6-29, S6-32, S6-37, S6-41, S6-43).
- `research/stage4/handoff-digest.md` — числа, глоссарий, ловушки согласованности.
- `research/stage2/frontend.md` (§5–§11), `stage2/geospatial.md` (§3.4, §3.7, §3.8), `stage2/performance.md` (§3.2–3.3, §3.6), `stage2/infra.md` §D.4 (атрибуция); `verification/frontend.md`; `stage3/review-frontend.md`.
- [07-api-design.md](07-api-design.md) (§8, §9.3–9.6, §11.6–11.12), [05-system-architecture.md](05-system-architecture.md), [14-architecture-decisions.md](14-architecture-decisions.md).

**Внешние `[V]` / `[S]`**
- MapLibre GL JS changelog (ESM-only, WebGL2, `updateData`, `setWorkerUrl`, globe): https://github.com/maplibre/maplibre-gl-js/blob/main/CHANGELOG.md `[V]`; roadmap Graphics Modernization: https://maplibre.org/roadmap/maplibre-gl-js/graphics-modernization/ `[V]`.
- PMTiles (`Protocol`, `addProtocol`, `metadata`): https://github.com/protomaps/PMTiles/blob/main/js/README.md `[V]` (Context7 `/protomaps/pmtiles`, 2026-12-15).
- Turf `great-circle`, `circle`: https://github.com/turfjs/turf `[V]` (Context7 `/turfjs/turf`, 2026-12-15); версии `@turf/great-circle` 7.5.1, `openapi-typescript` 7.13.0, `openapi-fetch` 0.17.0, `react-aria-components` 1.23.0, `vaul` 1.1.2, `zod` 4.6.7, `pmtiles` 4.5.0 — npm registry, 2026-12-15 `[V]`.
- deck.gl: https://github.com/visgl/deck.gl/blob/v9.4.2/docs/developer-guide/webgpu.md , https://github.com/visgl/deck.gl/blob/v9.4.2/docs/api-reference/core/globe-view.md , https://github.com/visgl/deck.gl/blob/master/docs/developer-guide/performance.md `[V]`.
- Mermaid, ограничение «Direction in subgraphs» (направление подграфа игнорируется при связях с внешними узлами): https://mermaid.js.org/syntax/flowchart.html `[V]`.
- Protomaps basemaps-assets (глифы SIL OFL, спрайты MIT): https://github.com/protomaps/basemaps-assets `[V]`.
- WCAG 2.2: https://www.w3.org/TR/WCAG22/ `[V]`.
- RIPE RIS, коммерческое использование: https://www.ripe.net/analyse/internet-measurements/routing-information-service-ris/commercial-use `[V]`.
- iOS и WebGL: https://developer.apple.com/forums/thread/687866 , https://developer.apple.com/forums/thread/737042 , https://bugs.webkit.org/show_bug.cgi?id=300782 `[S]`/`[U]`.
- Okabe & Ito, Color Universal Design: https://jfly.uni-koeln.de/color/ `[S]`.
- Референс продукта: https://map.kmcd.dev/city/khanty-mansiysk-ru (Stage 2 §3).
