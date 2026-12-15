# NetScope — Stage 2: Frontend & Visualization Architecture (исследование)

Роль: `netscope-frontend-architect` · Дата: 2026-12-14 · Статус: независимое исследование Stage 2 (отчёты других ролей не читались).

Условные обозначения: `[V]` — подтверждено официальным источником; `[S]` — вторичный источник; `[U]` — не подтверждено, требует проверки; `[E]` — инженерная оценка/расчёт (допущения указаны). Версии пакетов взяты из npm registry на 2026-12-14 (`npm view`), это `[V]` для факта «такая версия опубликована», но не оценка её качества.

---

## 1. Резюме

1. **Референс (map.kmcd.dev) — не MapLibre/Leaflet-приложение, а кастомный Three.js-рендерер** на Astro: глобус по умолчанию, 2D-режим — ортографическая сцена Web Mercator в том же Three.js; Leaflet автор убрал, потому что его тайлсет стал платным. Данные — предрассчитанные статические файлы (`all_cables.json` 2,96 MB, бинарный формат OmniBuf), автор обновляет карту ежегодно `[V]` (https://kmcd.dev/posts/internet-map-2026/). Маршрутов, сравнения, поиска по IP/prefix и API там нет. Как baseline он полезен приёмами (воркер-кластеризация, один merged mesh, hover через текстуру, deep-link страницы объектов), но **кастомный движок для NetScope — неоправданная стоимость**.
2. **Рекомендуемый стек:** React 19 + TypeScript (strict) + Vite 8 (SPA), TanStack Router (типизированные search params) + TanStack Query + Zustand (vanilla-store с `subscribeWithSelector`), карта — **MapLibre GL JS 6.x** (базовая карта, globe, векторные тайлы, нативные слои маршрутов) + **deck.gl 9.4 через `@deck.gl/maplibre`** (массовые точки/дуги). Next.js для MVP не нужен.
3. **Поправка к ТЗ:** для MapLibre в deck.gl 9.4 рекомендуемый адаптер — **`MapLibreOverlay` из `@deck.gl/maplibre`**; `MapboxOverlay` из `@deck.gl/mapbox` теперь документирован как интеграция именно с Mapbox GL JS `[V]`.
4. **Mapbox GL JS исключён:** с v2 лицензия проприетарная (нужен активный аккаунт Mapbox; лицензия прекращается при нарушении ToS), биллинг по map load: 50 000 бесплатно/мес, далее $5/1000 `[V]`. Для публичного инструмента с непредсказуемым трафиком — риск стоимости и vendor lock-in без выгоды: globe и vector tiles есть и в MapLibre.
5. **CesiumJS, Leaflet, OpenLayers, globe.gl/three-globe, kepler.gl — не основной движок.** Cesium — 1,8 MB gzip и избыточен (нам не нужны 3D Tiles/terrain как основа); Leaflet — canvas/SVG, нет globe, 2.0 всё ещё в beta; OpenLayers — зрелый 2D, но нет globe; three-globe — нет GIS-слоёв/тайлов; kepler.gl — это готовое приложение для аналитики, а не встраиваемый движок для нашего UX.
6. **Ключевое архитектурное наблюдение:** сами **маршруты — это малые данные** (≤10 маршрутов × десятки–сотни сегментов), поэтому их надёжнее рисовать **нативными слоями MapLibre** (один GeoJSON-source, фиксированный набор слоёв по «визуальной грамматике», обновление через `GeoJSONSource.updateData` diff `[V]`), а **deck.gl оставить для массовых слоёв** (тысячи–миллионы связей, анимация потоков). Это снимает основной риск: globe-режим deck.gl остаётся «экспериментальным» `[V]`, а критичная для продукта часть (маршруты) от него не зависит.
7. **2D vs globe:** по умолчанию **2D Web Mercator** на desktop и mobile; globe — переключатель на desktop (по умолчанию выключен), на mobile — выключен и скрыт за «расширенными» настройками. Причина: точность чтения, подписи, deck.gl GlobeView экспериментальный, WebGL-память на mobile.
8. **Три типа маршрутов — три визуальные грамматики** (логический: схематичные приподнятые дуги между «якорями» AS, пунктир; измеренный: сплошная линия по hop-геолокациям + «ореол неопределённости»; физический: линия по геометрии кабеля/трассы, сплошная при документированной, штриховая при реконструированной). Цвет = идентичность маршрута (выбирает пользователь), **паттерн = тип**, **прозрачность/ореол/иконка «?» = confidence** — избыточное кодирование для WCAG 1.4.1 `[V]`.
9. **URL-состояние:** путь `/as/{asn}`, `/ix/{id}` — выбранный объект (канонический, SEO); query — слои/фильтры/маршруты как **спецификации входов** (не геометрия); камера — в hash через `replaceState`; измеренные traceroute — через неизменяемые **snapshot-id** (иначе ссылка нереплицируема); длинные состояния — короткая ссылка `?s=` на сервере. Всё из URL валидируется схемой (Zod) как недоверенный ввод.
10. **SEO для `/as/{asn}`, `/ix/{id}`:** на MVP не блокирует выбор SPA. Рекомендуется «SEO-оболочка» (prerender/SSR только карточек объектов с meta/OG/JSON-LD, затем монтирование SPA поверх; тот же приём использует референс), а переход на Next.js/TanStack Start — только если SEO станет приоритетом продукта.
11. **Mobile:** 2D, `pixelRatio ≤ 2`, одна WebGL-канва (interleaved), жёсткие бюджеты слоёв (≤5 000 дуг, кластеризация точек), без анимаций; четыре уровня деградации вплоть до табличного режима без WebGL (он же основа a11y). Реальные лимиты iOS Safari — `[S]` и требуют замеров на устройствах.
12. **Главные риски:** (а) MapLibre 6.x — молодой major (июль 2026), (б) совместимость deck.gl и MapLibre globe (interleaved + depth test) — нужен spike, (в) WebGPU пока нет ни в MapLibre GL JS (только roadmap), ни production-готового в deck.gl, (г) честная индикация confidence зависит от данных других ролей.

---

## 2. Область и метод

**Исследовано:** референс map.kmcd.dev (HTML страницы, сборка JS, HTTP-заголовки данных, статьи автора); версии/лицензии/размеры основных библиотек; документация MapLibre GL JS, deck.gl, Next.js, TanStack Router, Zustand, OpenLayers (Context7); changelog MapLibre; прайсинг и лицензия Mapbox; состояние Cesium, Leaflet, kepler.gl, globe.gl; WCAG 2.2.

**Как измерялись размеры бандлов `[E]`:** `npm pack` соответствующих пакетов, `gzip -9` минифицированных файлов дистрибутива; для deck.gl и three.js — сборка esbuild с `--minify` минимального набора импортов (см. табл. 5). Это оценка «сверху» без tree-shaking приложения и без brotli; реальные цифры нужно снять в CI на Stage 5.

**Что проверить не удалось / ограничения:**
- Исходный репозиторий карты kmcd.dev **не найден** (автор публикует блог `sudorandom/kmcd.dev`, но не код карты) `[V]` (отсутствие ссылки на странице и в статьях). Выводы о стеке сделаны по собранному JS (`map2d.*.js`) и статьям автора.
- Реальные FPS/память на устройствах **не измерялись** (нет физических устройств); все бюджеты — `[E]` и требуют benchmark-spike (раздел 12).
- Поведение deck.gl `MapLibreOverlay` в globe-режиме подтверждено только документацией, не экспериментом `[U]`.
- Страница WebFetch по Cesium ion pricing недоступна как первоисточник; цифры тарифов Cesium — `[S]`/`[U]`, на выбор не влияют (Cesium отклонён по другим причинам).
- Статус WebGPU в deck.gl сверен по `docs/developer-guide/webgpu.md` тега v9.4.2 (проверено fact-checker'ом) `[V]`. Доки ветки `master` описывают v10 (npm `beta` = 10.0.0-alpha.4) и расходятся с 9.4.2 — все выводы о globe/WebGPU фиксируются по v9.4.2; версию deck.gl пинить на 9.4.x.
- Совместимость RTL-плагина MapLibre и покрытие `name:ru` в выбранных тайлах — не проверялись `[U]`.
- Тарифы Context7/Web: `WebSearch` отдаёт сводки без прямых цитат; цифры, помеченные `[V]`, получены из страниц/репозиториев, а не из этих сводок.

---

## 3. Референс: map.kmcd.dev — технический разбор

### 3.1. Что показывает

Интерактивная «карта интернет-инфраструктуры»: подводные кабели, радиостанции (VLF) докабельной эпохи, города с пирингом (IXP), маршрутизируемое адресное пространство IPv4/IPv6; шкала времени 1858–2026; переключение плоская карта / 3D-глобус `[V]` (https://map.kmcd.dev/city/khanty-mansiysk-ru).

- **Слои:** Cables, Arches (дуги над глобусом с пульсами), Surface (по поверхности), Radio, Peering, Backbone, IPv4 Addresses, IPv6 Subnets, Alerts.
- **Панели:** Internet Outages, Statistics, Raw Data & Formats, About, How it works.
- **Поиск:** по стране, городу, кабелю, ASN с синтаксисом-квалификаторами (`decom`, `country:JP`, `asn:15169`) — хороший паттерн для нашего омни-поиска.
- **Управление:** WASD-панорамирование, Esc, автовращение глобуса, переключатели HUD/текста/фона.
- **Источники:** Cloudflare Radar (отключения, обновление каждые 15 минут), TeleGeography, Submarine Networks, PeeringDB, Route Views, CAIDA, IPinfo, Natural Earth.

### 3.2. Технологический стек (по сборке)

| Аспект | Факт | Метка |
|---|---|---|
| Сайт/фреймворк | Astro (артефакты `/_astro/*.js`, island-скрипты) | [V] (HTML страницы) |
| Рендер карты | **Three.js** (`WebGLRenderer` встречается 38 раз в чанке `map2d.*.js`, 1 090 793 байт); глобус — 3D-сцена; 2D — **ортографическая сцена Web Mercator** в Three.js, камера синхронизирована с глобусом | [V] (сборка) + [V] статья https://kmcd.dev/posts/internet-map-2026-part-2/ |
| Leaflet | **Заменён** на Three.js: «Leaflet tileset ушёл на платный API-ключ»; в CSS остались классы `.leaflet-control-attribution` и id `leaflet-map` как наследие | [V] статья + HTML |
| Базовая карта | Нет растровых/векторных тайлов; границы стран — SVG, растеризуемый на offscreen canvas в текстуру при остановке зума, кэшируется | [V] статья |
| Данные | Статические файлы на `data.map.kmcd.dev`: `all_cables.json` (2 964 309 байт по `Content-Length`, `cache-control: public, max-age=86400`, `content-encoding: br`), `radio.json`, `cables.csv`, `year-summaries.json`, `meta.json`, `outages.json` | [V] (HTTP-заголовки) |
| Бинарный формат | **OmniBuf** (`.obuf`): all_cables 2 894,8 KiB JSON → 1 089,9 KiB; globe-data 1 484,9 → 223,1 KiB; суммарно −70% raw, −29,6% после Brotli q11 (664,5 → 467,5 KiB); декод 17,4 мс → 4,53 мс; peak heap 11,4 → 4,7 MB; Brotli q6 даёт −42,8% (−29,6% — худший случай q11); автор не указывает, какие замеры шли под 4× CPU throttle, часть замеров (13,39 → 3,29 мс) — на ноутбуке автора | [V] https://kmcd.dev/posts/omnibuf-case-study-internet-infrastructure-map/ |
| Воркеры | `city-data-worker`, `city-cluster-worker` — потоковая загрузка региональных тайлов городов и кластеризация вне main thread | [V] (сборка + статья part-2) |
| Оптимизации рендера | все кабели в **одном merged mesh**; hover-подсветка — обновлением текстуры, а не перестройкой геометрии; raycast отключён для фоновых полигонов стран; дельта-кодирование GeoJSON границ, урезание точности координат; цель — 60 FPS | [V] статья part-2 |
| Конвейер данных | Go-скрипт: fetch (WHOIS, BGP, PeeringDB) → index (on-disk trie, BadgerDB v4) → process (атрибуция префиксов городам по «каскаду»: geofeeds RFC 8805, облачные диапазоны AWS/GCP, BGP communities, WHOIS APNIC/RIPE, эвристика PeeringDB) → output; автор обновляет карту **ежегодно** (`all_cables.json` изменён 2026-10-31); автоматизация пайплайна и частота «раз в месяц» источником не подтверждены | [V] https://kmcd.dev/posts/internet-map-2026/ |
| Deep-link | страницы `/city/{slug}`, `/cable/{slug}?year=` с `<title>`, meta, OG, JSON-LD; при открытии панели клиентский код подменяет meta/canonical и роли (`dialog`, `h1/h2`) | [V] (сборка) |
| a11y UI | в HTML 38 `aria-label`, 26 `aria-expanded`, 19 `aria-pressed`, 4 `aria-live`; `<html lang="en" data-theme="dark">` | [V] (HTML) |
| Аналитика | `analytics.ahrefs.com` | [V] |
| Исходный код | карта: **не опубликован**; блог: github.com/sudorandom/kmcd.dev | [V] |

### 3.3. Сильные стороны как baseline

- Производительность за счёт **предрассчитанных бинарных артефактов** и воркеров; на «обзорном» уровне вообще нет серверных запросов в рантайме.
- Сильное «wow»: глобус по умолчанию, временная шкала, дуги.
- Статические deep-link страницы с корректными meta/JSON-LD — готовая модель для `/as/{asn}`.
- Богатый синтаксис поиска (`asn:`, `country:`).
- Адекватный базовый a11y UI-chrome (aria-атрибуты, клавиатура).

### 3.4. Слабые стороны / чего нет (разрыв до ТЗ NetScope)

| Требование ТЗ | В референсе |
|---|---|
| Выбор A→B, маршруты BGP/traceroute/physical | нет |
| Несколько маршрутов, сравнение, diff AS path | нет |
| Поиск по IP/prefix/организации | только страна/город/кабель/ASN |
| Динамические данные, API, история маршрутов | статические срезы (обновление ~раз в год); «история» — по годам |
| Неопределённость/confidence | не показывается (атрибуция городов — эвристика, «80/20 вес выбран ради эстетики» — признание автора) |
| Базовая карта с улицами/подписями | нет (кастомные текстуры); при зуме до уровня города карта «пустая» |
| Масштабируемость движка | кастомный Three.js-движок: каждая функция (подписи, picking, проекции, коллизии, globe↔mercator, мобильные жесты) пишется вручную |
| Мобильные | не исследовалось; Three.js-сцена с огромными mesh на iOS — риск `[U]` |

### 3.5. Выводы для NetScope

**Заимствовать:** предрассчитанные компактные артефакты для статичных слоёв; воркеры для кластеризации/декодирования; «один буфер вместо тысяч объектов»; hover без перестройки геометрии; статические deep-link страницы объектов; поиск с квалификаторами; идею автоматизированного пайплайна (частота у референса — ежегодная, расписание NetScope определять независимо).
**Не заимствовать:** собственный движок рендера (стоимость поддержки), отказ от базовой карты, отсутствие индикации достоверности.
**Урок про лицензию тайлов:** причина ухода автора с Leaflet — платные тайлы; базовую карту NetScope нужно строить на собственных/открытых тайлах (PMTiles/OpenFreeMap-класс — отдать Geospatial/DevOps), а не на тайловом провайдере с ключом.

---

## 4. Выбор фреймворка

### 4.1. Постановка

Продукт — тяжёлое интерактивное приложение «карта + панели», а не контентный сайт. SEO-значимые страницы — только карточки объектов (`/as/{asn}`, `/ix/{id}`, возможно `/city/…`). Конкуренты и референсы (bgp.tools, bgp.he.net, kmcd) показывают, что страницы объектов — естественный источник органического трафика `[E]`; но это вторичная цель относительно ядра (карта + маршруты).

### 4.2. Варианты

| Критерий (вес) | React 19 + Vite 8 SPA | Next.js 16 (App Router) | TanStack Start (React) | SvelteKit 3 | SolidStart 2 |
|---|---|---|---|---|---|
| Актуальные версии (npm, 2026-12-14) | react 19.3.1, vite 8.4.3 [V] | next 16.5.1 [V] | @tanstack/react-start 1.170.1 (dist-tag `latest`) [V] | @sveltejs/kit 3.5.3, svelte 5.61.0 [V] | @solidjs/start 2.2.5 [V] |
| Экосистема карт/deck.gl (30%) | Официальные React-биндинги deck.gl (`@deck.gl/react` 9.4.2) и `@vis.gl/react-maplibre` 8.1.3 [V npm] | то же | то же | deck.gl/MapLibre framework-agnostic, но обёртки/примеры/компоненты — сообщество [U] | аналогично Svelte [U] |
| Тяжёлая клиентская карта (25%) | нативно: вся страница — клиент | карта только client-only: `next/dynamic(..., {ssr:false})` внутри Client Component [V]; лишняя граница server/client | selective SSR [U: не проверено подробно] | хорошо | хорошо |
| SEO/SSR для объектов (15%) | нет «из коробки» → нужна SEO-оболочка/prerender | **да**: `generateStaticParams` + ISR (`revalidate`), `dynamicParams` [V] | да (SSR) | да | да |
| Операционная сложность (15%) | статический хостинг/CDN; ноль серверного рантайма | Node-рантайм или `output:'export'` (без серверных функций) [V] | Node/edge-рантайм | Node/adapter | Node/adapter |
| Найм/зрелость (10%) | максимальные | максимальные | растёт | средние | малые |
| Риск для MVP (5%) | минимальный | средний (SSR-рантайм, кэш-слои) | средний (1.x, моложе) | средний (меньше map-примеров) | выше |

Решающие факторы: (1) ядро продукта целиком клиентское и рендерится в WebGL — SSR даёт ему ноль; (2) у React лучшая поддержка vis.gl/deck.gl; (3) отсутствие серверного рантайма фронтенда упрощает DevOps и удешевляет хостинг (статика на CDN); (4) SEO-потребность локальна (карточки объектов) и закрывается дёшево.

### 4.3. SSR/SEO для `/as/{asn}`, `/ix/{id}` — варианты

| Вариант | Суть | Плюсы | Минусы | Когда |
|---|---|---|---|---|
| **A. SPA + «SEO-оболочка»** (рекомендуется после MVP) | Бэкенд/edge отдаёт для `/as/{asn}` и `/ix/{id}` HTML с `<title>`, meta description, OG, canonical, JSON-LD и коротким текстом (имя AS, страна, число префиксов, upstream/peers); затем грузится SPA и открывает карту с выбранным объектом (без гидратации — SPA монтируется поверх) | один фронтенд; нулевой SSR-рантайм React; приём уже используется референсом [V] | дублирование небольшого шаблона на бэкенде; два места правок | Phase 1.5/2 |
| B. Next.js целиком | App Router: SSR/ISR карточек, карта — client-only | единый стек SEO + приложение | SSR-рантайм, кэширование, сложнее деплой, выгода только для карточек | если SEO станет KPI №1 |
| C. TanStack Start | SSR на том же Router | единый роутер/типизация | 1.x, меньше эксплуатационного опыта [U] | если нужен SSR без Next |
| D. Astro/статика для карточек + React-остров карты | генерация миллионов страниц не нужна; ISR отсутствует | быстро | количество AS велико, нужны инкрементальные сборки [U] | не рекомендуется |
| E. Только SPA | — | максимум простоты | Googlebot исполняет JS, но надёжность индексации/превью в мессенджерах (OG) слабее; Google называет dynamic rendering «обходным решением» и советует SSR/SSG/гидратацию [S: https://developers.google.com/search/docs/crawling-indexing/javascript/dynamic-rendering] | MVP |

**Рекомендация:** MVP — вариант E с заложенным URL-дизайном (раздел 8), Phase 2 — вариант A. Важно не выбирать фреймворк «под SEO» сейчас: URL-схема уже совместима с любым вариантом.

### 4.4. TypeScript и инструменты

- **TypeScript strict** — обязателен: домен (Route, Hop, ASPath, Confidence) насыщен типами; клиент API генерируется из OpenAPI бэкенда (Backend Architect), чтобы типы не дублировались вручную `[E]`.
- **Vite 8** (npm `vite` 8.4.3 [V]); `maplibre-gl` 6 — **ESM-only**, UMD-сборок нет [V], что совместимо с Vite.
- **Роутер:** TanStack Router 1.171.0 [V npm] — search params как «JSON-first» типизированное состояние с `validateSearch` (Zod/Valibot) и кастомной сериализацией `parseSearchWith/stringifySearchWith` [V: Context7 /tanstack/router]. Альтернатива — React Router 8.5.4 [V npm] + `nuqs` 2.10.3 [V npm]; выбираем TanStack за встроенную типизацию search-параметров.
- **Валидация:** Zod 4.6.7 [V npm] (или Valibot 1.6.0) — для URL, ответов API (рантайм-проверка на границе) и localStorage.

---

## 5. Библиотеки карт — сравнение

### 5.1. Актуальные версии и лицензии

| Библиотека | Версия (2026-12-14) | Лицензия | Метка |
|---|---|---|---|
| MapLibre GL JS | 6.22.0 (10.12.2026); линия 5.x ещё получает патчи (5.24.2 от 14.12) | BSD-3-Clause | [V] npm + changelog |
| Mapbox GL JS | 3.37.0 | `SEE LICENSE` — проприетарная Mapbox TOS (v2+); v1.13 и старше — BSD-3 | [V] npm + https://raw.githubusercontent.com/mapbox/mapbox-gl-js/main/LICENSE.txt |
| deck.gl | 9.4.2 (11.12.2026); `@luma.gl/core` 10.0.5 | MIT | [V] npm |
| CesiumJS | 1.148.1 (02.12.2026) | Apache-2.0 | [V] npm; https://cesium.com/blog/2026/12/04/cesium-releases-in-december-2026/ |
| Leaflet | 1.9.4 (stable); 2.0 — beta (npm `beta` = 2.0.0-beta.6 от 2026-12-03) | BSD-2-Clause | [V] npm + [S] https://leafletjs.com |
| OpenLayers (`ol`) | 10.11.0 | BSD-2-Clause | [V] npm |
| three.js | 0.187.0 | MIT | [V] npm |
| globe.gl / three-globe | 2.46.2 / 2.45.7 | MIT | [V] npm |
| kepler.gl | `@kepler.gl/components` 3.3.0-alpha.38 (dist-tag `latest` указывает на alpha, стабильного релиза нет — довод в пользу «референс, не зависимость») | MIT | [V] npm |

### 5.2. Состояние MapLibre GL JS 6.x (важно для решения)

- **v6.0.0 (июль 2026):** только ESM, **WebGL2 обязателен** (WebGL1 удалён), `Map` композирует `Camera`, цель TS — ES2022 (меньшие бандлы) `[V]` (changelog: https://github.com/maplibre/maplibre-gl-js/blob/main/CHANGELOG.md).
- **Globe** развивается в 6.x: солнце/небо в globe (6.10), центр глобуса может достигать полюсов (6.13), fog на глобусе без terrain (6.22), множество исправлений по антимеридиану, маркерам, fitBounds `[V]`. Проекция задаётся `map.setProjection({type:'globe'})` после `style.load`; custom layers на глобусе получают `defaultProjectionData`/`projectionTransition` `[V]` (Context7 /maplibre/maplibre-gl-js). Есть также `vertical-perspective` `[V]` (changelog).
- **GeoJSON:** `GeoJSONSource.updateData({add, remove, update, removeAll})` — порядок remove→add→update, требует уникальных id (`id` или `promoteId`), best-effort для отсутствующих id `[V]`; в 6.12 исправлен рост памяти при частых `setData` `[V]`.
- **Feature-state** (`setFeatureState`, выражение `feature-state`) для hover/highlight, требует id/`promoteId` `[V]`.
- **Клавиатура по умолчанию:** `+/-` зум, стрелки — панорама 100 px, Shift+стрелки — поворот/наклон `[V]`.
- **Опции для мобильных:** `pixelRatio`, `maxCanvasSize` (по умолчанию [4096, 4096]; при превышении PR снижается, а не ошибка), `cooperativeGestures` `[V]`.
- **WebGPU в GL JS нет:** roadmap «Graphics Modernization» из 4 фаз (WebGL2-улучшения → Drawable-архитектура → вершинные/инстансинг → WebGPU backend), срок не указан `[V]` (https://maplibre.org/roadmap/maplibre-gl-js/graphics-modernization/). Нативная (не-JS) библиотека MapLibre Native получила WebGPU-рендерер в октябре 2025 `[S]`. Вывод: «WebGPU» в нашей архитектуре — не выбор, а возможная будущая миграция; закладываем абстракции, но не зависим.
- **Производительность (6.x):** integer vertex attributes (6.3), единоразовая загрузка projection data за кадр (6.11.2), ускорение символов и выбора тайлов `[V]`.
- **CSP-дружественный воркер:** `setWorkerUrl(...)` + `maplibre-gl-worker.mjs` в дистрибутиве `[V]` (пример в docs deck.gl). По данным fact-checker'а, 6.0.0 убрал отдельный CSP-бандл, и ESM-сборка грузит воркер по реальному URL без `worker-src blob:` — требование к CSP проверить при настройке заголовков (передать Security) `[U]`.

### 5.3. Состояние deck.gl 9.4 и интеграция

| Аспект | Факт | Метка |
|---|---|---|
| Пакет интеграции | `@deck.gl/maplibre` → `MapLibreOverlay` (`IControl`); поддерживает MapLibre v4.5.1, v5, v6; ES-modules only | [V] https://github.com/visgl/deck.gl/blob/master/docs/api-reference/maplibre/overview.md |
| `@deck.gl/mapbox` | относится к Mapbox GL JS; для MapLibre отсылает к `@deck.gl/maplibre` | [V] https://github.com/visgl/deck.gl/blob/master/docs/api-reference/mapbox/overview.md |
| Режимы | **overlaid** (по умолчанию; отдельный canvas поверх карты, под маркерами/попапами) и **interleaved** (общий WebGL2-контекст, `beforeId` вставляет слой между слоями стиля; режим фиксирован при создании); **один interleaved overlay на карту** | [V] |
| Globe | «интеграция с глобусом использует экспериментальный `GlobeView`»; при back-face culling по умолчанию не рендерятся `TextLayer` и non-billboard `IconLayer`; **в interleaved globe depth test может скрывать слои на некоторых зумах → использовать overlaid или `parameters:{depthCompare:'always'}`**; `PathLayer`/`TripsLayer` на глобусе — `cullMode:'none'`; агрегирующие слои (`Heatmap`, `Hexagon`, `Grid`, `Contour`, `ScreenGrid`) и полигоны `MVTLayer` в GlobeView **не работают**; выше zoom 12 GlobeView рендерится как Web Mercator; полигоны/линии следуют кривизне только при `resolution` > 0 | [V] для v9.4.2: depth test и агрегирующие слои — https://github.com/visgl/deck.gl/blob/v9.4.2/docs/api-reference/core/globe-view.md ; `cullMode:'none'` — `.../v9.4.2/docs/api-reference/layers/path-layer.md` и `trips-layer.md`; TextLayer/IconLayer и culling — `.../v9.4.2/docs/api-reference/maplibre/overview.md`. В 9.4 ArcLayer и LineLayer на GlobeView рендерятся без `cullMode:'none'`. В ветке `master` (v10) TextLayer/IconLayer/PathStyleExtension на GlobeView уже работают, note про depth test удалён — версионно-зависимо, GlobeView «Experimental» |
| Terrain | слои deck.gl не драпируются по terrain MapLibre | [V] |
| Антиалиасинг | MapLibre по умолчанию `antialias:false` → у `PathLayer/ArcLayer/LineLayer` рваные края; решения: `antialiasing:true` у слоя или `canvasContextAttributes:{antialias:true}` у карты | [V] |
| ArcLayer | `greatCircle` (по умолчанию false), `numSegments` (50), `heightMode`, `widthUnits/widthMinPixels`, `antialiasing` | [V] |
| GreatCircleLayer | с v8.2 эквивалентен `ArcLayer{greatCircle:true, getHeight:0}` | [V] https://github.com/visgl/deck.gl/blob/master/docs/api-reference/geo-layers/great-circle-layer.md |
| Бинарные атрибуты | `data.attributes` (типизированные массивы/luma `Buffer`), для `PathLayer` — `startIndices` + `_pathType:'open'` | [V] |
| Масштаб | «интерактивные операции до ~1M элементов, при ~10M падение до 10–20 FPS»; Chrome ограничивает одну аллокацию 1 GB → крэш генерации буферов ~10M+; смена `data` пересчитывает все GPU-буферы (самая дорогая операция, секунды на миллионы); picking: 16M объектов/слой, 256 pickable-слоёв | [V] https://github.com/visgl/deck.gl/blob/master/docs/developer-guide/performance.md |
| GPU-фильтрация | `DataFilterExtension` (`getFilterValue`, `filterRange` — обновление «почти бесплатно»; значения 32-bit float → epoch в секундах теряет точность) | [V] (Context7 /visgl/deck.gl) |
| WebGPU | «WIP, не production-ready»; интерливинг с базовой картой **не поддерживается**; picking в v9.4.2 **поддерживается** (async-only); ArcLayer, PathLayer, TripsLayer, GreatCircleLayer на WebGPU работают; расширения в основном не портированы (❌ DataFilterExtension, PathStyleExtension, FillStyleExtension, CollisionFilter, Mask, Brushing, Fp64; ClipExtension 🚧), шейдер-хуки 🚧 | [V] https://github.com/visgl/deck.gl/blob/v9.4.2/docs/developer-guide/webgpu.md |

### 5.4. Сводная таблица по сценариям ТЗ

Оценка: ●●● отлично, ●● приемлемо, ● слабо/с ограничениями, ○ нет. Оценки — суждение автора на основании документации (`[E]`), а не бенчмарка.

| Сценарий | MapLibre GL JS 6 | Mapbox GL JS 3 | deck.gl 9.4 | CesiumJS | Leaflet | OpenLayers | globe.gl / three-globe | kepler.gl |
|---|---|---|---|---|---|---|---|---|
| Много точек (10⁴–10⁶) | ●● (circle-слои из векторных тайлов/кластеры GeoJSON; 10⁵–10⁶ из тайлов) | ●● | ●●● (Scatterplot, до ~1M интерактивно [V]) | ●● (Primitive collections) | ● (Canvas ~10⁴) | ●● (WebGLVectorLayer [V]) | ●● (points можно merge [S]) | ●●● (на deck.gl) |
| Тысячи линий | ●●● | ●●● | ●●● | ●● | ● | ●● | ●● | ●●● |
| Сотни тысяч–миллионы линий/дуг | ● (GeoJSON-source упирается в воркер-тайлинг; из PMTiles/MVT ●●) | ● | ●●● (бинарные атрибуты; ~1M [V]) | ● | ○ | ● | ● (без instancing >~1000 арок тормозят на mobile, Shopify [S]) | ●● |
| Динамические маршруты (частые обновления малых наборов) | ●●● (`updateData` diff [V]) | ●●● | ●● (смена `data` пересчитывает буферы [V]; для малых наборов ок) | ●● | ●● | ●● | ●● | ● |
| Несколько маршрутов одновременно | ●●● | ●●● | ●●● | ●● | ●● | ●● | ●● | ● |
| Гео-слои (векторные тайлы, полигоны, стили) | ●●● (style spec, MVT, PMTiles) | ●●● | ●● (GeoJson/MVT/Tile-слои) | ●● (свои форматы, 3D Tiles) | ●● (плагины) | ●●● (богатые источники/проекции) | ○ | ●● |
| 2D | ●●● | ●●● | ●● (как overlay) | ● (Cesium 2D-режим) | ●●● | ●●● | ○ | ●●● |
| 3D / globe | ●● (globe встроен [V]; 3D terrain) | ●●● (globe, зрелее) | ●● (GlobeView экспериментальный [V]) | ●●● (истинный 3D-глобус, terrain) | ○ | ○ (нет globe) | ●●● (Three.js) | ●● (globe-режимы ограничены [U]) |
| WebGL / WebGPU | WebGL2 обязателен; WebGPU — roadmap [V] | WebGL (проприетарный) | WebGL2; WebGPU WIP [V] | WebGL (+ экспериментальные пути [U]) | DOM/Canvas | Canvas + WebGL | WebGL (three.js WebGPU-сборка есть [V: файлы three.webgpu.js в пакете]) | WebGL |
| Мобильные | ●●● (основной use-case Mapbox-класса библиотек) | ●●● | ●● (зависит от слоёв/объёма) | ● (тяжёлый) | ●● (лёгкий, но слабый на нагрузке) | ●● | ● | ● (тяжёлый UI) |
| Лицензия для коммерции | BSD-3, свободно [V] | **проприетарная + биллинг по map loads** [V] | MIT [V] | Apache-2.0 (библиотека); данные/ion — отдельные условия [S/U] | BSD-2 | BSD-2 | MIT | MIT |
| Размер (min+gzip, `[E]` измерено) | main 297 KB + worker 147 KB (raw 1104+512 KB) | 523 KB (1907 KB raw) | 244 KB для минимального набора (878 KB raw), без tree-shaking приложения | 1,78 MB (6,1 MB raw, `Build/Cesium/Cesium.js`) + ассеты/воркеры (23 MB каталог) | 41 KB (144 KB raw) | 290 KB (1045 KB raw, весь `ol.js`; tree-shakeable) | three.js подмножество 128 KB + three-globe | десятки MB `unpackedSize` (24 MB пакета components) |
| Зрелость / активность | высокая; релизы почти еженедельно (6.1→6.22 за июль–декабрь 2026) [V] | высокая, но вендор-контролируемая | высокая; vis.gl/OpenJS | высокая (Cesium) | высокая, но 2.0 затянулась (alpha 05.2025, beta 11.2026 [S]) | высокая | средняя (один мейнтейнер) [S] | активная (3.x, OpenJS governance [S]) |

### 5.5. Вердикты по каждой

- **MapLibre GL JS — основа.** Свободная лицензия, vector tiles, style spec, globe, `updateData`, feature-state, мобильная зрелость, большой размер, но разумный (~440 KB gzip main+worker `[E]`).
- **deck.gl — для массовых слоёв.** Единственный из кандидатов с бинарными атрибутами, GPU-фильтрацией и миллионами элементов; интеграция через `MapLibreOverlay`.
- **Mapbox GL JS — отклонён.** Нет технических преимуществ, которые нельзя получить в MapLibre; есть лицензионное и ценовое обязательство (50k loads бесплатно, затем $5/1000 в диапазоне 50–100k; $4, $3, $2.5 выше; >5M — «contact sales» `[V]` https://www.mapbox.com/pricing). Дополнительно: временный геокодинг Mapbox «нельзя хранить и кэшировать» `[V]` — конфликт с нашим поиском.
- **CesiumJS — отклонён для MVP.** Нужен был бы, если бы ядро — 3D Tiles/terrain/спутниковые орбиты. У нас 3D — вспомогательное; цена — ~1,8 MB gzip, отдельная модель данных (Entities/Primitives), ion-экосистема с условиями Community-тарифа `[U]`. Пересмотр — только если появится требование «настоящий 3D с рельефом/подводными кабелями по батиметрии».
- **Leaflet — отклонён.** Отсутствует globe; выдерживает 10⁴ объектов, но не 10⁵–10⁶ линий; 2.0 ещё beta. Аргумент «легче и проще» — для не-WebGL, а у нас WebGL-ядро.
- **OpenLayers — запасной вариант 2D.** Сильные проекции и WebGL-слои (`WebGLVectorLayer` заменил `WebGLPoints` с 10.4 `[V]`), но нет globe, а экосистема deck.gl на OL не ориентирована. Использовать, если потребуется нестандартные CRS (в проекте не требуется).
- **globe.gl / three-globe — не использовать как основу.** Нет тайлов/GIS-стилей/коллизий подписей; per-arc мэши без инстансинга — риск на mobile (Shopify: >1000 дуг «ставили на колени» часть мобильных, затем перешли на инстансинг; «до миллиона дуг» — предварительный бенчмарк на M1-ноутбуке, мобильные цифры после instancing не опубликованы — как опору для mobile-бюджетов не использовать) `[S]` https://shopify.engineering/how-we-built-shopifys-bfcm-2023-globe. Допустимо как **маркетинговый hero** на лендинге (вне ядра).
- **kepler.gl — референс UX, не зависимость.** Это Redux-приложение (`@kepler.gl/components`, `reducers`) для аналитики данных; встраивание тянет Redux, тему и собственный UX `[S]` https://docs.kepler.gl; используем идеи (фильтры, time-playback), не код.
- **Custom Three.js (как у референса) — отклонён** (см. 3.5).

---

## 6. Оптимальная комбинация и 2D vs globe

### 6.1. Решение

```
React 19 + TS + Vite 8
 ├─ MapLibre GL JS 6.x        ← базовая карта, projection (mercator|globe), векторные тайлы (инфраструктура: PoP/IXP/DC/кабели),
 │                              нативные слои МАРШРУТОВ (GeoJSON + updateData), подписи, popups, клавиатура
 └─ deck.gl 9.4 (MapLibreOverlay) ← массовые слои: связи (ArcLayer/GreatCircle), точки >10⁵, анимация потоков (опц.), GPU-фильтры
```

Почему маршруты — нативные слои MapLibre, а не deck.gl:
1. Объём малый (≤10 маршрутов × ≤~500 вершин `[E]`), производительность deck.gl не нужна.
2. Единая проекция и depth: на globe маршруты рисуются самим MapLibre без экспериментальных путей.
3. Интерактивность и a11y проще (queryRenderedFeatures, feature-state, popups, подписи через symbol-layers с `symbol-placement: line`).
4. Стили (`line-dasharray`, `line-gradient`, casing) — декларативно.

Почему deck.gl — для массовых слоёв: бинарные буферы, GPU-фильтр, 10⁵–10⁶ элементов `[V]`. Если массовый слой на globe окажется нестабильным — fallback: на глобусе массовые связи заменяются серверной агрегацией (меньше элементов) либо слой отключается (деградация, раздел 10).

### 6.2. Спайки до утверждения (Stage 3/4)

| Spike | Что проверить | Критерий успеха |
|---|---|---|
| S1 | `MapLibreOverlay` interleaved + globe + ArcLayer(greatCircle) + `depthCompare:'always'` / overlaid | слой видим на всех зумах, picking точен, нет мерцаний на 3 браузерах (Chrome, Safari, Firefox) |
| S2 | ArcLayer на 10k/100k/1M дуг: FPS, JS heap, GPU память, время первой отрисовки | desktop ≥50 FPS при 100k; mobile (iPhone SE-класс, mid-Android) ≥30 FPS при 5k |
| S3 | `updateData` для 10 маршрутов×500 сегментов, 20 обновлений/с | кадр <16 мс на mid-ноутбуке |
| S4 | Контекст-потеря WebGL (бэкграунд iOS): восстановление карты и overlay | карта восстанавливается без перезагрузки |
| S5 | Антимеридиан: маршрут Токио→Лос-Анджелес в mercator и globe | линия непрерывна, без «обратного» пересечения карты |

### 6.3. 2D vs globe по умолчанию

| Контекст | Решение | Обоснование |
|---|---|---|
| Desktop | **2D (Mercator) по умолчанию**; переключатель «Globe» (persist в localStorage, параметр URL `proj=globe`) | точность чтения расстояний/подписей; меньше риска с deck.gl GlobeView (экспериментальный [V]); основное действие — работа с маршрутами/панелями; globe — эффектный режим для обзора межконтинентальных связей |
| Mobile | **только 2D**; globe скрыт (включается в «Расширенных настройках») | память/GPU; жесты pinch+rotate на глобусе плохо сочетаются со скроллом страницы |
| Лендинг/обзор (опц.) | авто-вращающийся globe как hero | маркетинг; по примеру референса (глобус по умолчанию [V]) — но вне ядра |

Нюанс: MapLibre globe автоматически переходит в mercator при приближении (поведение custom-layer шейдеров описано в примерах `[V]`), поэтому «globe» — это режим обзора, а не отдельный продукт.

---

## 7. Архитектура приложения

### 7.1. Модули и правила зависимостей

```mermaid
flowchart LR
  subgraph app[app: shell, routing, providers, i18n]
  end
  subgraph core[map-core]
    MH[MapHost]:::c
    PJ[ProjectionManager]
    PB[PickingBus]
    CAM[CameraSync]
    QT[QualityTier]
  end
  LAY[layers: registry, LOD, deck/maplibre adapters]
  RT[routes: model, engine, grammar]
  CMP[comparison: metrics, diff]
  SRCH[search]
  FLT[filters]
  PNL[panels]
  ST[(state: Zustand + URL + Query)]
  API[api client: OpenAPI-generated + zod]

  app --> core & PNL & ST
  LAY --> core
  RT --> core
  CMP --> RT
  SRCH --> API
  FLT --> ST
  PNL --> ST
  RT --> API
  LAY --> API
  ST --> API
  classDef c fill:#eef
```

Правила: `map-core` ничего не знает о маршрутах, AS и панелях (только слои/источники/события); `routes` не зависит от `panels`; UI общается с картой через **команды** (flyTo, fitBounds, setVisible) и **события** (pick, hover) на шине, а не через ссылки на map-объект; map instance не лежит в React state.

| Модуль | Ответственность |
|---|---|
| `map-core` | создание MapLibre `Map` (опции качества), `MapLibreOverlay`, переключение projection, camera↔URL sync, **PickingBus** (единая точка hover/click: порядок приоритета routes → nodes → mass layers; предотвращает двойные события), детектор качества (QualityTier), обработка `webglcontextlost/restored` |
| `layers` | реестр слоёв: `{id, kind: maplibre|deck, source (PMTiles/MVT/binary/API), minzoom/maxzoom, mobile:{enabled,maxItems}, pickable, a11yLabel, i18nKey}`; LOD-политики; подгрузка по viewport; группы (инфраструктура, кабели, пиринг, алерты); lazy-import deck.gl при первом массовом слое |
| `routes` | доменная модель маршрута, **Route Visualization Engine**, визуальная грамматика, геометрия (great-circle, антимеридиан) в воркере |
| `comparison` | метрики, diff AS path, общие узлы/участки, синхронная подсветка |
| `search` | омни-поиск (классификация ввода, провайдеры, результаты, действия «Set A/B») |
| `filters` | декларативный FilterSpec → фильтры MapLibre/DataFilterExtension |
| `panels` | боковые панели/нижний sheet: Inspector объекта, Layers, Filters, Routes, Compare, Settings |
| `state` | сторы Zustand, схемы URL-состояния, ключи Query |
| `api` | клиент из OpenAPI + рантайм-валидация ответов (Zod) |
| `i18n`, `a11y` | каталоги RU/EN, форматирование, live-region, фокус-менеджмент |
| `workers` | геометрия маршрутов, декодирование бинарных слоёв, кластеризация, поиск по локальному словарю |

### 7.2. Модель маршрута (доменное ядро фронтенда)

Принцип ТЗ: **три типа маршрутов никогда не смешиваются** — это три разных `kind`, у каждого свои поля и свои метрики; смешение допускается только на уровне Route Comparison (колонки сгруппированы по типу, с пометкой неприменимо «—»).

```json
{
  "id": "rt_01",
  "kind": "bgp_logical",            // bgp_logical | traceroute_measured | physical_inferred
  "spec": { "a": {"type":"ip","value":"8.8.8.8"}, "b": {"type":"asn","value":"AS3356"},
            "at": "2026-12-14T12:00:00Z", "vantage": "rrc00", "snapshot": null },
  "provenance": { "source": "RIPE RIS", "collectedAt": "2026-12-14T12:00:00Z", "method": "rib-snapshot" },
  "confidence": { "score": 0.82, "level": "high", "basis": ["rib-observed","geo-anchor:ixp-colo"] },
  "nodes": [ { "id":"n1", "ref": {"type":"asn","id":15169}, "pos":[-122.08,37.42],
               "posConfidence": {"score":0.6,"radiusKm":300}, "label":"AS15169" } ],
  "segments": [ { "id":"s1", "from":"n1", "to":"n2", "geometry": {"type":"LineString","coordinates":[...]},
                  "geometryKind":"schematic|great_circle|polyline", "confidence":{"score":0.5},
                  "metrics": {"rttMs":null,"lengthKm":null} } ],
  "metrics": { "asHops":3, "ipHops":null, "rttMsP50":null, "lengthKm":null, "countries":["US","DE"] },
  "ui": { "color":"#E69F00", "visible":true, "highlighted":false, "order":1 }
}
```

- `ui` — только клиентское состояние (в URL не сериализуется, кроме цвета/порядка).
- `posConfidence.radiusKm` — радиус неопределённости геопривязки узла (для ореола).
- Метрики, которые недоступны для данного `kind`, = `null` + причина (`reasonCode`), UI показывает «—» и объяснение (честность данных, принцип 11 протокола).

### 7.3. Route Visualization Engine

**Конвейер:**

```mermaid
flowchart LR
  A[RouteSpec из URL/формы] --> B[API: compute/lookup]
  B --> C[DTO]
  C --> D[Normalizer → RouteModel + zod]
  D --> E[GeometryWorker: densify great-circle, split antimeridian, simplify by zoom]
  E --> F[(routesStore Zustand)]
  F --> G[LayerAdapter: diff по id]
  G --> H1[GeoJSONSource.updateData]
  G --> H2[setPaintProperty / setFilter]
  G --> H3[feature-state hover/select]
```

**Источник/слои — решение:**

| Вариант | Плюсы | Минусы |
|---|---|---|
| Отдельный source+слои на каждый маршрут | простая изоляция, `setLayoutProperty('visibility')` | 10 маршрутов × 4–6 слоёв = 60 слоёв; порядок слоёв (z-order) и «подсветка пересечений» сложнее; рост стоимости стиля; сложно менять стиль массово |
| **Один source `routes` + фиксированный набор слоёв по «грамматике» (рекомендуется)** | константное число слоёв (≈12), добавление/удаление маршрута = `updateData` diff; единый hit-test; единая сортировка | требуется аккуратная модель идентификаторов и выражений |

Решение: **один GeoJSON source** `routes-segments` (+ `routes-nodes`), `promoteId: 'seg_id'` (уникальные id сегментов — требование `updateData` `[V]`), в свойствах — `route_id`, `kind`, `confidence_level`, `geometry_kind`, `color` не хранится (берётся из выражения по `route_id`).

**Фиксированные слои (порядок снизу вверх):**
1. `routes-physical-line` (kind=physical) — сплошная; `…-inferred` — штрих (по `geometry_kind`/confidence);
2. `routes-traceroute-halo` (круги неопределённости hop-геолокации, `circle-radius` от `radiusKm`→px через интерполяцию по zoom, низкая opacity);
3. `routes-traceroute-line`;
4. `routes-logical-line` (пунктир, схематичные дуги);
5. `routes-casing/highlight` (подсветка выбранного/hover маршрута — шире, `line-blur`);
6. `routes-shared-overlay` (общие участки при сравнении — толстая светлая линия);
7. `routes-hit` — невидимый слой (`line-width` ≈ 20–24 px, `opacity` 0) для hit-test пальцем/мышью (WCAG 2.5.8: цель ≥24×24 CSS px, AA `[V]` — перечислен в «new features» страницы WCAG 2.2; полный текст в сессии не вычитан);
8. `routes-nodes` (circle) и `routes-labels` (symbol: порядковый номер hop, ASN, RTT).

**Динамические стили без перерисовки карты:**
- Видимость маршрута: `setFilter(layer, ['in',['get','route_id'],['literal',visibleIds]])` — для источника в тысячи вершин затраты пренебрежимы `[E]`.
- Цвет: `line-color: ['match',['get','route_id'], id1,'#…', id2,'#…', '#999']` — обновляется `setPaintProperty` (paint-свойства не требуют перекладки геометрии `[E]`).
- Подсветка маршрута: выражение `['==',['get','route_id'], highlightedId]` в `line-width/opacity` + `setPaintProperty` (одно обращение на смену).
- Hover отдельного сегмента/узла: `feature-state` по `seg_id` (`promoteId`) `[V]`.
- Добавление/удаление/замена геометрии: `updateData({add, remove, update})` `[V]`.
- Полная замена `setData` — только при инициализации/восстановлении из URL.

**Лимиты:** ≤10 одновременных маршрутов в UI (палитра 8–10 различимых цветов, подходящих при дальтонизме — например Okabe–Ito `[E]`); при превышении — подсказка. Сегмент: ≤~200 вершин после упрощения по zoom.

**Pick/hover/highlight:**
- Единый обработчик указателя (PickingBus): `queryRenderedFeatures(bboxWithSlop, {layers:[hit-layers]})` → если пусто, `overlay.pickObject({x,y,radius})` для deck-слоёв. Приоритет «маршруты выше инфраструктуры».
- Hover — `feature-state`, не React state; курсор/tooltip — DOM-слой вне React-дерева, чтобы не перерисовывать приложение на каждый `mousemove`.
- Клик по сегменту → Inspector (метрики hop/AS, источник, confidence, время измерения).
- Двусторонняя подсветка: событие `hover(routeId, elementId)` в маленьком отдельном сторе (чтобы подписываются только таблица сравнения и слои).

### 7.4. Визуальная грамматика трёх типов маршрутов и confidence

Принцип: **цвет = идентичность маршрута** (выбирает пользователь), **паттерн/форма = тип** (не меняется), **прозрачность/ореол/иконка = confidence**. Это избыточное кодирование, удовлетворяющее WCAG 1.4.1 (цвет не единственное средство) и 1.4.11 (контраст графических объектов ≥3:1) `[V]` https://www.w3.org/TR/WCAG22/.

| Свойство | Логический (BGP/AS path) | Измеренный (traceroute) | Физический (кабели/трассы) |
|---|---|---|---|
| Что это на самом деле | control plane: последовательность AS, **геометрии нет** | data plane: hop-ы с IP, **с одной точки в момент времени** | реконструкция: кабели/landing points/площадки |
| Геометрия | схематичные **приподнятые дуги** между «якорями» AS (якорь = лучшая известная геопривязка: IXP/PoP/штаб-квартира; политику якорей определяют Routing/Geo) | узлы — hop-геолокации; сегменты — great-circle между соседними hop | линия вдоль геометрии кабеля/трассы; landing points — маркеры |
| Линия | пунктир `[1,2]`, тонкая, дуги над землёй (в deck: `ArcLayer getHeight>0` либо в MapLibre — Безье-аппроксимация) | сплошная, средняя; «звёздочки» (нет ответа) — серый штрих без узла | сплошная толстая при документированной геометрии; **штрих/двойная линия** при реконструкции |
| Узлы | значок AS (бейдж с ASN), номер перехода | круг + номер hop; **ореол неопределённости** радиусом `radiusKm` | маркер площадки/landing point |
| Подписи | ASN, роль (transit/peer, если известна) | RTT по hop, `min/avg`, rDNS (если есть) | название кабеля, длина (с пометкой «≈») |
| Метаданные в карточке | источник RIB, время снимка, vantage | точка измерения, время, протокол (ICMP/UDP/TCP), число проб | источник геометрии, степень реконструкции |
| Анимация | опц. «поток» по направлению (отключаема, `prefers-reduced-motion`) | опц. пульс по hop (отключаема) | нет |
| Подпись типа в UI | значок «схема» + текст «Логический путь (AS path), не географический» | «Измерено 14.12.2026 12:03 UTC из …» | «Физическая трасса (оценка)» |

**Confidence (отображение):** уровни `high (≥0.8) / medium (0.5–0.8) / low (0.2–0.5) / unknown (<0.2)` — пороги `[E]`, определение Confidence Score — за ролями Routing/Geo (открытый вопрос). Кодирование: opacity линии 1.0/0.75/0.5/0.3 + для `low/unknown` — иконка «?» и штрих; **не опираться только на прозрачность** (трудно различимы >3 уровней `[E]`). В любом tooltip/карточке — числовой score, источник, метод. Агрегированный confidence маршрута — **минимум по сегментам**, а не среднее (иначе слабое звено скрывается) `[E]`; показывается рядом с каждой метрикой длины/латентности.

Антимеридиан: линии строятся с «развёрнутыми» долготами (непрерывные >180°) в воркере; в mercator включены world copies; на globe проверяются дефекты двойной отрисовки у антимеридиана (исправлялись в 6.x `[V]`) — Spike S5.

### 7.5. Route Comparison UI

**Раскладка:** desktop — нижняя выдвижная панель (или правая вкладка «Compare»), mobile — полноэкранный sheet с горизонтально прокручиваемой таблицей и режимом «карточки».

**Вкладки:**
1. **Метрики** (таблица маршруты × метрики): число AS, IP-hops, RTT (min/p50/p95, если измерено), физическая длина (≈, с confidence), страны, кабели, время/источник, стабильность (число изменений AS-path за период — из History). Группировка колонок по типу данных; недоступные значения «—» с tooltip-причиной. Подсветка «лучшее» в строке (с текстом, не только цветом). Сортировка по колонке.
2. **Path diff:** выровненные цепочки AS: алгоритм LCS/Myers по массивам ASN (учесть **prepending** — сворачивать повторы с бейджем `×3`, AS_SET `{…}`, private ASN, IXP route servers как «прозрачные» узлы — решение Routing); визуально «subway diff» — общие участки на одной линии, расхождения — ветвями. Клик по ячейке → подсветка на карте.
3. **Общее/различия:** списки общих узлов (по каноническим id: ASN, IXP id, facility id, cable segment id), общих линков (пары узлов), участков; переключатель «показать только различия».
4. (Phase 2) **График во времени:** RTT/длина AS-path.

**Синхронная подсветка:** единый `hoverRef` в сторе: наведение на строку/ячейку/узел → слой `routes-highlight` и `routes-shared-overlay`; наведение на сегмент карты → подсветка соответствующей ячейки таблицы и строки diff. Клавиатура: таблица как `role="grid"` с roving tabindex; Enter — «показать на карте»; `aria-live=polite` — «Маршрут 2 добавлен, 5 AS, расхождение с маршрутом 1 в позиции 3».

Вычисления diff — на клиенте (≤10 маршрутов, малые массивы) по каноническим id из API; **метрики — авторитетно от бэкенда**, клиент их не пересчитывает (иначе расхождения). Экспорт (CSV/PNG/PDF) — Phase 2.

### 7.6. Омни-поиск (AS, IP, prefix, город, организация)

**Классификация ввода на клиенте (мгновенно, без сети):**

| Ввод | Тип | Пример |
|---|---|---|
| `AS15169`, `as 15169`, `15169` (5–10 цифр с оговоркой) | ASN | неоднозначность «число» ↔ ASN решается показом нескольких групп |
| IPv4/IPv6 литерал | IP | `8.8.8.8`, `2001:db8::1` |
| CIDR | prefix | `1.1.1.0/24` |
| `asn:`, `country:JP`, `cable:`, `ix:` | квалификаторы (как у референса [V]) | |
| иное | текст → организации/города/IXP/кабели | `Cloudflare`, `Хабаровск` |

**Запросы:** debounce ~150 мс, параллельные типизированные запросы к `GET /search?q=&types=` (бэкенд: полнотекстовый/триграммный индекс — решение Backend/Data), отмена предыдущих (`AbortController`), кэш Query по `(q,types)`. Мелкие справочники (страны ~250, возможно IXP) можно держать локально (fuse.js 7.5.0 / minisearch 7.2.0 `[V npm]`) для офлайн-подсказок и мгновенной реакции; полнотекстовый поиск по организациям — на сервере.
**UI:** combobox (WAI-ARIA) — рекомендую `react-aria-components` (1.23.0 `[V npm]`) за качество a11y; сгруппированные результаты с иконками типа; действия в строке результата: «Показать», **«Задать как A» / «Задать как B»**, «Добавить в маршрут»; недавние/избранные (localStorage); горячая клавиша `/` или `Ctrl/Cmd+K`.
**Геокодинг городов/стран — только через собственный бэкенд** (GeoNames и т. д. — Geospatial/Data): прямые клиентские вызовы сторонних геокодеров раскрывают запросы пользователя и ключи; кроме того, лицензия Mapbox запрещает хранение результатов временного геокодинга `[V]`.
**Приватность:** введённый IP пользователя в строке поиска не пишется в URL до явного «поделиться» (см. 8).

### 7.7. Фильтры

Единая декларативная схема `FilterSpec` (в сторе и в URL): типы объектов (AS/IXP/DC/PoP/кабели/…), страна, RIR, тип сети (из PeeringDB `info_type` — уточнить у Data), статус кабеля, **порог confidence**, временное окно (для History), минимальная пропускная способность. Компиляция:
- слои MapLibre → выражения `filter` (`setFilter`);
- слои deck.gl → **`DataFilterExtension`** (`filterRange` обновляется «почти бесплатно» без пересборки буферов `[V]`; помнить о 32-bit float — время передавать смещением от эпохи слоя, а не unix-time `[V]`) либо перезапрос агрегата с сервера.
Счётчик активных фильтров + «Сбросить»; фильтры не должны скрывать **выбранные и маршрутные** объекты (иначе маршрут «пропадает» при ужесточении фильтра) `[E]`.

### 7.8. Боковые панели

| Панель | Desktop | Mobile |
|---|---|---|
| Layers / Filters | левая рейка (collapsible) | нижний sheet, вкладки |
| Search | верхняя панель + `/` | верхняя строка, полноэкранный режим при фокусе |
| Inspector объекта | правая панель (AS/IXP/DC/кабель: ключевые поля, соседи, источник, confidence, ссылка «поделиться») | нижний sheet 3 snap-точки (peek/half/full) |
| Routes (список, цвет, вкл/выкл, порядок) | правая вкладка | sheet |
| Compare | нижняя панель/вкладка | полноэкранный sheet |
Sheet — собственный компонент на pointer events/CSS scroll-snap либо `vaul` (1.1.2, последний релиз 12.2024 `[V npm]` — оценить жизнеспособность) поверх Radix Dialog (1.3.4 `[V npm]`); решить в Stage 5. Панели — маунт по требованию (code-splitting).

---

## 8. URL-состояние (shareable links)

### 8.1. Схема

| Что | Где | Пример | Примечание |
|---|---|---|---|
| Выбранный объект | **path** | `/as/15169`, `/ix/26`, `/city/{slug}` | канонический URL, основа SEO-оболочки |
| Камера | **hash**, `replaceState`, троттлинг ~300 мс | `#8.5/55.75/37.62/0/0` (zoom/lat/lng/bearing/pitch) | MapLibre умеет синхронизацию через опцию `hash` `[U: опция не перепроверена в этой сессии]`; не пушить в history на каждый `move` |
| Проекция/тема/язык | query | `?proj=globe&lang=ru` | `lang` — также из пути/куки |
| Слои/фильтры | query, компактные коды | `?l=ix,cab,dc&f=cc:JP,US;conf:0.5` | алфавит кодов — стабильный реестр слоёв |
| Маршруты | query: **спецификации входов** | `?r=bgp:8.8.8.8>AS3356@2026-12-14T12:00Z&r=trc:snap_9fK2…&r=phy:…` | не геометрия; воспроизводимо при повторной загрузке |
| Измеренный traceroute | **snapshot-id** | `trc:snap_9fK2…` | измерение нереплицируемо → бэкенд хранит неизменяемый снимок (TTL/политика — Backend/Data) |
| Историческое время | query | `?at=2026-12-01T00:00Z` | для BGP/физических данных воспроизводимо |
| Порядок/цвет маршрутов | query | `c=E69F00,56B4E9` | опц. |
| Длинное состояние | короткая ссылка | `?s=Ab3dE9` | `POST /shares` → хранит JSON состояния; TTL; без PII |

### 8.2. Правила

- Состояние из URL — **недоверенный ввод**: валидация Zod (`validateSearch` в TanStack Router `[V]`), клампинг чисел (zoom, lat/lng), лимиты (≤10 маршрутов, длина строк), whitelist кодов слоёв; при ошибке — «мягкий» fallback (`.catch()`), без падения приложения `[V]` (рекомендация TanStack).
- **Приватность:** если пользователь ввёл собственный IP как точку A — ссылка раскрывает его получателю; показывать предупреждение при «Поделиться» и предлагать маскирование (/24) — согласовать с Security.
- Ограничение длины: целевая длина ссылки ≤~2 000 символов `[E]` (консервативно для прокси/мессенджеров); сверх — автопереход на `?s=`.
- Источник истины: **URL ↔ Zustand**: чтение при загрузке, запись на значимые изменения (debounce), `popstate` обновляет стор; камера — только hash.
- Деградация: если снимок/маршрут недоступен (удалён), показывать заглушку маршрута с причиной, остальные — загружать.

---

## 9. Состояние (state management)

### 9.1. Разделение

| Класс состояния | Инструмент | Что внутри | Почему |
|---|---|---|---|
| Серверное | **TanStack Query 5.108.7** [V npm] | сущности (AS/IXP/…), результаты поиска, маршруты/снимки, агрегаты по viewport | кэш, дедупликация, отмена, `staleTime` по слою (статичные слои — дольше) |
| URL | TanStack Router search params | то, что должно «шариться» (раздел 8) | единый источник для ссылок |
| Клиентское UI | **Zustand 5.1.0** [V npm] | слои, фильтры, список маршрутов (spec+ui), выбор, панели, compare-настройки, качество | малый размер, vanilla-стор, **подписка вне React** через `subscribeWithSelector` [V] → контроллеры карты подписываются без ре-рендеров |
| Эфемерное «горячее» | отдельный мини-стор / refs | hover, курсор, камера | не должно вызывать рендер React на каждый кадр/мышь |

### 9.2. Почему Zustand, а не Redux Toolkit/Jotai

- Redux Toolkit 2.16.0 `[V npm]`: избыточен (нет сложных асинхронных конвейеров на клиенте — их берёт Query), больше церемонии; плюс (DevTools/тайм-тревел) для нас не критичен.
- Jotai 3.1.0 `[V npm]`: удобен для тонкозернистых производных атомов, но императивные контроллеры карты (subscribe/unsubscribe, батчинг команд) естественнее с vanilla-стором.
- Zustand: слайсы (`layers`, `filters`, `routes`, `selection`, `compare`, `ui`), `persist` (`partialize`) для настроек (проекция, язык, тема) `[V]`.
- Допускаются смешанные подходы; решение обратимо (граница — слой `state/`).

### 9.3. Поток данных (событие → карта)

```mermaid
sequenceDiagram
  participant U as Пользователь
  participant UI as React UI
  participant S as Zustand/URL
  participant Q as TanStack Query
  participant E as RouteEngine
  participant M as MapLibre (+deck)
  U->>UI: задаёт A и B / открывает ссылку
  UI->>S: addRoute(spec)
  S->>Q: fetch route (abort при удалении)
  Q-->>E: DTO
  E->>E: normalize + geometry worker
  E->>M: source.updateData({add})
  E->>M: setPaintProperty(color) / setFilter(visible)
  M-->>S: pick/hover события (через PickingBus)
  S-->>UI: selection → Inspector, Compare
```

---

## 10. Мобильные устройства, производительность и деградация

### 10.1. Известные ограничения (внешние факты)

- iOS Safari: в ветке Apple (iOS 15 beta) встречается сообщение об ошибке «Total canvas memory use exceeds the maximum limit»; числовой лимит (ранее приведённые «384 MB») **не подтверждён** `[U]` (https://developer.apple.com/forums/thread/687866). Основной подтверждённый источник — WebKit bug 300782 (reload loop при WebGL-нагрузке, статус NEW), Safari убивает «тяжёлые» WebGL-страницы под давлением памяти с циклом перезагрузки `[S]` (https://bugs.webkit.org/show_bug.cgi?id=300782); ссылка на старую проблему Mapbox GL JS с OOM на iOS `[S]`. Авторитетного значения лимитов нет `[U]` → тестировать на реальных устройствах.
- **Потеря контекста WebGL** при уходе приложения в фон (iPadOS 17 beta; фиксы в Safari 17.1 `[S]` https://developer.apple.com/forums/thread/737042) → обязателен обработчик восстановления.
- Утечки при пересоздании/ресайзе WebGL-canvas; обходной приём: обнулять `width/height` canvas перед удалением `[S]` (Apple forum 668999/687866).
- MapLibre 6 требует WebGL2 `[V]`; interleaved-режим deck.gl — тоже `[V]`.

### 10.2. Меры

| Мера | Обоснование | Метка |
|---|---|---|
| `pixelRatio: min(devicePixelRatio, 2)`; `maxCanvasSize` по умолчанию [4096,4096] (не поднимать) | на DPR=3 экран требует в 2,25× больше пикселей, чем при 2 | [V] опции; [E] эффект |
| **Один WebGL-контекст** (interleaved) на mobile | меньше памяти/контекстов | [V] interleaved делит контекст |
| `antialias:false` на mobile; для линий — `antialiasing:true` в слое только где нужно | MSAA дорог | [V] поведение по умолчанию |
| Бюджеты слоёв (таблица 10.3) | см. формулу | [E] |
| Кластеризация точек (MapLibre cluster либо серверная агрегация), LOD по zoom | | [V] возможности; [E] пороги |
| Отключить анимации потоков, `fadeDuration` минимальный, без 3D-зданий/terrain | CPU/GPU | [E] |
| Debounce подписей/коллизий; `symbol` только при zoom ≥ порога | | [E] |
| Lazy-import deck.gl и панелей | старт | [E] |
| Жесты: `touch-action:none` на карте, двухпальцевое вращение опционально, long-press = «Задать A/B», `cooperativeGestures` для встраиваемого режима | конфликт со скроллом | [V] опция |
| Hit-slop 24–44 px у линий (слой `routes-hit`) | WCAG 2.5.8 (24×24 AA), эргономика пальца | [V] критерий в списке WCAG 2.2; значение 24 px — [S] |
| Обработчик `webglcontextlost/restored` + повторное создание overlay, восстановление источников из стора | потеря контекста | [E] — проверить S4 |
| Нет «drag-only» функций: любой drag имеет альтернативу одним указателем (кнопки, клавиатура) | WCAG 2.5.7 (AA) | [V] перечислен в «new features» |

### 10.3. Формулы и бюджеты `[E]`

Вершин на кадр для дуг: `V = N × numSegments × 2` (ArcLayer по умолчанию `numSegments=50` `[V]` → 100 вершин/дугу). 10⁵ дуг → 10⁷ вершин/кадр (+ второй проход picking); 5·10³ дуг → 5·10⁵. Память GPU инстанс-атрибутов ≈ 50–80 байт/дугу (позиции source/target в 64-битной точности + цвета + ширина) → 1M дуг ≈ 50–80 MB только буферов, плюс копии CPU при смене `data` `[V: пересчёт всех буферов — самая дорогая операция]`.
Сетевой объём бинарного представления: 4×float32 (lng/lat двух концов) + 4 B цвет + 2 B ширина ≈ 22 B → 1M связей ≈ 22 MB raw (до Brotli) — **не для mobile**: серверная агрегация/LOD обязательны.

| Уровень | Устройство | Globe | Дуг (одновременно) | Точек (после кластеризации) | Анимации | Антиалиасинг | pixelRatio |
|---|---|---|---|---|---|---|---|
| **A** | desktop с дискретной/сильной iGPU | да (опц.) | ≤100 000 (viewport) | ≤500 000 (из тайлов) | да | да | до 2 |
| **B** | ноутбук iGPU, планшет | нет (по умолчанию) | ≤20 000 | ≤100 000 | опц. | нет | до 2 |
| **C** | телефон | нет | ≤5 000 | ≤30 000 | нет | нет | ≤2 |
| **D** | нет WebGL2 / софт-рендер / потеря контекста | — | — | — | нет | — | — |
| Fallback D | **табличный/списочный режим**: поиск, Inspector, список маршрутов, таблица сравнения; статичная карта-изображение (опц.) | | | | | | |

Определение уровня: стартовая эвристика — `pointer: coarse`, ширина экрана, `navigator.hardwareConcurrency`, `navigator.deviceMemory` (поддерживается ограниченно — в Chromium, в Safari отсутствует `[U]`: не опираться), результат рендера теста и **рантайм-мониторинг кадров**: если p95 времени кадра >25 мс в течение ~3 с — понижать уровень (с уведомлением и ручным переопределением). Чтение `WEBGL_debug_renderer_info` — ограниченно/нежелательно (фингерпринтинг) `[E]`.

### 10.4. Загрузка и бюджеты `[E]`

| Компонент | gzip, ориентир |
|---|---|
| Приложение (React+Router+Query+Zustand+UI), без карты | 120–200 KB `[E]`, замерить в CI |
| MapLibre (main + worker) | ≈297 + 147 KB (замерено) |
| deck.gl (лениво, после первого кадра/при включении массового слоя) | ≈244 KB (минимальный набор, замерено) |
| Итого без данных | ≈0,8–0,9 MB gzip (brotli на ~20% меньше) |
Цели `[E]`: LCP <2,5 с на средней 4G mid-Android для обзора; первый интерактивный кадр карты <3 с; бюджет JS первого экрана ≤~650 KB gzip (deck и панели — отложенные).
Загрузка данных: viewport-based (векторные тайлы/PMTiles для статичных слоёв — Geospatial), `AbortController` на `moveend`, квантование bbox/zoom в ключах Query, дедупликация, prefetch соседних тайлов только на desktop.

---

## 11. Доступность (a11y) и интернационализация (i18n)

### 11.1. Доступность

Цель: **WCAG 2.2 AA** для интерфейса вокруг карты (W3C Recommendation; страница редакции датирована 12.12.2024) `[V]` https://www.w3.org/TR/WCAG22/. Сама WebGL-канва недоступна скринридерам → **эквивалентные альтернативы на DOM**:

| Требование | Решение |
|---|---|
| Клавиатура (2.1.1, A) | стандартные клавиши MapLibre (`+`/`-`, стрелки, Shift+стрелки) [V]; все панели/таблицы/комбобокс — полностью с клавиатуры; отдельные горячие клавиши (`/`, `Esc`, `A`/`B` — «задать точку») с возможностью отключения |
| Альтернатива карте | **список/таблица**: маршрут как упорядоченный список hop-ов; Inspector с текстовым описанием; режим «Только таблица» (он же fallback уровня D) |
| Не только цвет (1.4.1, A) | паттерны линий + иконки + подписи (7.4); легенда с образцами линий |
| Контраст графики (1.4.11, AA) | линии/узлы ≥3:1 к базе карты; два набора базовых карт (светлая/тёмная), палитра маршрутов проверена на контраст и дальтонизм |
| Размер цели (2.5.8, AA) и drag (2.5.7, AA) | hit-slop, кнопки зума/панорамирования, постановка точек через поиск/контекстное меню/long-press, **без обязательного перетаскивания** |
| Анимации (2.3.3, AAA; хорошая практика) | `prefers-reduced-motion`: без пульсов и «потоков», `flyTo`→`jumpTo`/быстрый `easeTo` |
| Живые уведомления | `aria-live="polite"` для «маршрут добавлен/удалён/готов», не для hover; ошибки — `role="alert"` |
| Фокус | видимый фокус; возврат фокуса после закрытия sheet/панели; ловушка фокуса только в модальных; skip-ссылки «к карте/к панелям» |
| Чтение таблицы сравнения | `role="grid"` либо нативная `<table>` + `scope`, заголовки групп; roving tabindex |
| Тестирование | `axe-core` через `@axe-core/playwright` 4.14.1 (MPL-2.0) [V npm], ручные проверки NVDA/VoiceOver; в CI — smoke a11y на панелях |
Референс уже содержит `aria-label/expanded/pressed/live` на UI [V], но канва остаётся недоступной — наш «табличный режим» — осознанное превосходство.

### 11.2. i18n (RU/EN)

| Тема | Решение | Метка |
|---|---|---|
| Библиотека | **Lingui 6.13.0** (ICU MessageFormat, компиляция каталогов на сборке → малый рантайм) — предпочтительно; альтернативы: `react-i18next` 18.0.3 + `i18next` 27.2.12; `react-intl` 12.2.3 (FormatJS) | [V npm]; выбор — [E], confidence medium |
| Множественные числа | в русском 4 формы (one/few/many/other): «1 переход / 2 перехода / 5 переходов» — через ICU `plural` и `Intl.PluralRules` | [E] (CLDR); Context7/URL не проверялись |
| Числа/даты/единицы | `Intl.NumberFormat`/`DateTimeFormat` (в т.ч. `unit: 'kilometer'/'millisecond'`); **время в сетевых данных — UTC по умолчанию** + локальное в tooltip | [E] |
| Термины | AS, BGP, IXP, RTT, traceroute, prefix — не переводить, давать RU-пояснения в tooltip/глоссарии (обучающий слой для новичков) | [E] |
| Названия сущностей | AS/организации — как в источнике; города/страны — локализованные имена из бэкенда (GeoNames alternate names) | [E] |
| Подписи базовой карты | `name:ru`/`name:en` переключаются `setLayoutProperty('text-field', ['get','name:'+lang])` [V пример MapLibre]; требуется, чтобы тайлы содержали поля `name:*` и глифы кириллицы | [U: зависит от выбранных тайлов] |
| RTL | не нужен для UI RU/EN; для арабских/ивритских подписей карты нужен RTL-плагин MapLibre (`setRTLTextPlugin`) | [U] — не проверено |
| URL | язык — в пути (`/ru/…`) или параметре; `hreflang` для SEO-оболочки | [E] |
| Файлы | каталоги по маршрутам/панелям (code-splitting), fallback на EN | [E] |

---

## 12. Рекомендации (сводка)

| № | Тема | Рекомендация | Уверенность |
|---|---|---|---|
| R1 | Фреймворк | React 19 + TS strict + Vite 8 SPA; SEO — «оболочка» для `/as/{asn}`, `/ix/{id}` в Phase 1.5/2; Next.js/TanStack Start — только если SEO станет KPI | high (SPA), medium (сроки SEO) |
| R2 | Карта | MapLibre GL JS 6.x как основа | high |
| R3 | Массовые слои | deck.gl 9.4 через `@deck.gl/maplibre` (`MapLibreOverlay`), lazy-load | high (выбор), medium (globe-совместимость до S1) |
| R4 | Маршруты | нативные слои MapLibre: один source + фиксированный набор слоёв по грамматике, `updateData` diff | high |
| R5 | Проекция | 2D по умолчанию (desktop+mobile), globe — опция desktop | high |
| R6 | Грамматика | цвет=маршрут, паттерн=тип, ореол/прозрачность/иконка=confidence; агрегированный confidence = минимум | high |
| R7 | Comparison | таблица метрик + path diff (LCS) + общее/различия, синхронная подсветка через `hoverRef` | high |
| R8 | Поиск | клиентская классификация ввода + серверный поиск; React Aria combobox; квалификаторы `asn:` и т. п. | medium-high |
| R9 | URL | path=объект, query=spec входов, hash=камера, `snap_id` для traceroute, `?s=` для длинных; Zod-валидация | high |
| R10 | State | Query (сервер) + Router (URL) + Zustand vanilla (UI) + эфемерные refs | high |
| R11 | Mobile | Уровни A–D, бюджеты 10.3, один контекст WebGL, табличный fallback | medium (цифры — `[E]`, нужен S2) |
| R12 | a11y/i18n | WCAG 2.2 AA на UI, табличная альтернатива карте; Lingui RU/EN, UTC по умолчанию | medium-high |
| R13 | Mapbox/Cesium/Leaflet/OL/globe.gl/kepler | не использовать как основу (см. 5.5) | high |
| R14 | Spikes | S1–S5 до утверждения архитектуры (Stage 3/4) | — |

**Рассмотренные и отклонённые альтернативы:** Next.js как основа (ради SEO-подмножества страниц), SvelteKit/SolidStart (меньше экосистемы карт), Mapbox GL JS (лицензия/цена), Cesium (вес/избыточность), кастомный Three.js (стоимость), отдельные source/слои на каждый маршрут (число слоёв/z-order).

---

## 13. Риски и ограничения

| Риск | Вероятность/влияние | Митигация |
|---|---|---|
| MapLibre 6.x — молодой major (июль 2026; ~22 минорных за 5 месяцев) | средняя/средняя | пин минорной версии, автообновления через Renovate с e2e-смоуком, lockfile; следить за changelog |
| deck.gl + MapLibre globe: interleaved depth test, back-face culling, экспериментальный GlobeView | высокая/средняя | S1; режим overlaid либо `depthCompare:'always'`; fallback — отключать массовые слои на globe |
| Режим overlay (interleaved vs overlaid) фиксируется при создании [V] | средняя/низкая | выбор по результату S1; смена режима = пересоздание overlay |
| WebGPU недоступен (GL JS) / не production (deck.gl) | — | не закладываться; изолировать рендер-слой адаптерами |
| iOS память/потеря контекста | высокая/высокая на mobile | уровни деградации, S4, реальные устройства в CI/QA |
| Схематичная геометрия логического маршрута ошибочно читается как географическая | высокая/высокая (доверие) | приподнятые дуги, пунктир, явные подписи «схематично», обучающий tooltip |
| Confidence Score без единого определения → несогласованные пороги | средняя/высокая | единый контракт в API (`score`, `level`, `basis`), пороги `[E]` согласовать с Routing/Geo |
| URL-состояние как вектор атаки/утечки (инъекции, PII) | средняя/средняя | Zod, лимиты, whitelist, маскирование IP, `?s=` без PII |
| Базовая карта: лицензия тайлов/стоимость | средняя/средняя | собственные PMTiles/OSM-производные; провайдеры с ключом — не использовать (урок референса [V]) |
| SEO-оболочка и SPA расходятся по контенту | низкая/средняя | один источник данных; тест на соответствие `title/description` |
| Глифы/шрифты (кириллица, CJK, арабский) в подписях | средняя/средняя | сервер глифов/офлайн-стек (Geo/DevOps), RTL-плагин `[U]` |
| Размеры бандла (замеры `[E]` не от финального приложения) | низкая | бюджеты в CI (size-limit), lazy-import |
| Лицензия/версия deck.gl 10: `@deck.gl/*` dist-tag `beta` = 10.0.0-alpha.4, доки `master` ≠ 9.4.2 | средняя/средняя | пин 9.4.x, читать доки по тегу, не по `master` |
| Тестирование WebGL в CI (SwiftShader смещает позиции на сотни метров ниже zoom 12 в GlobeView [V]) | средняя/низкая | не делать пиксель-сравнений globe; юнит-тесты движка + smoke-рендер |
| Нет авторитетного бенчмарка на реальных устройствах | высокая/средняя | S2 с матрицей устройств до Stage 4 |

---

## 14. Открытые вопросы и зависимости

| Кому | Вопрос |
|---|---|
| Network Routing Engineer | Определение **Confidence Score** (шкала, компоненты, как агрегировать по пути); политика «якорей» AS для геометрии логического маршрута; обработка prepending, AS_SET, IXP route servers; формат hop-геолокации с радиусом неопределённости; как фиксировать vantage/время измерения |
| Geospatial Engineer | Формат векторных тайлов (PMTiles/MVT), источник и лицензия базовой карты (глифы, `name:ru`, RTL), LOD для кабелей, обработка антимеридиана на сервере, геокодер для поиска (GeoNames), точность геопривязки AS/IP |
| Backend Architect | Контракт API маршрутов (DTO выше), snapshot-id traceroute, `POST /shares`, `GET /search`, потоковое обновление (SSE/WebSocket?) для измерений, OpenAPI → клиент, CORS/кэш-заголовки для бинарных слоёв |
| Data Engineer | Временное измерение (`at=`), история маршрутов, формат бинарной упаковки массовых связей (Arrow/собственный; OmniBuf-урок), частота обновления слоёв, `info_type` PeeringDB для фильтров |
| Performance Engineer | Утвердить бюджеты 10.3/10.4 и план S1–S5; матрица тестовых устройств; Web Vitals/FPS-мониторинг |
| Security Engineer | CSP (`worker-src`, отказ от `blob:` через `setWorkerUrl`), валидация URL-состояния, приватность IP в ссылках, риск сторонних геокодеров/тайлов |
| DevOps | Хостинг SPA на CDN, prerender/edge для SEO-оболочки, кэширование статических слоёв, size-limit в CI |
| Product Manager | Приоритет SEO для страниц объектов; приоритет mobile; нужен ли globe как «wow» в MVP; языки помимо RU/EN; режим embed/виджет |
| Principal Architect | Подтвердить, что «маршрут — малые данные + нативные слои MapLibre» не противоречит бэкенд-модели (геометрия приходит готовой или строится на клиенте?) |

---

## 15. Этапность (frontend)

| Фаза | Содержимое |
|---|---|
| MVP | SPA-каркас, MapLibre 2D, слои инфраструктуры (тайлы), поиск (AS/IP/prefix/город), выбор A→B, **один–три маршрута** (BGP/AS path и traceroute-снимок), Inspector, базовое сравнение (метрики + diff), URL-состояние, RU/EN, mobile-деградация A–D (минимум C/D), a11y AA для UI, табличная альтернатива |
| Phase 2 | deck.gl-слои связей, globe, SEO-оболочка объектов, физические маршруты, история/time slider, график во времени, экспорт |
| Phase 3 | анализ влияния отказов (overlay последствий), графы зависимостей, embed/виджеты, офлайн/PWA (`vite-plugin-pwa` 2.0.0 [V npm]) при необходимости |

---

## 16. Источники

**Официальные/первичные**
- Референс: https://map.kmcd.dev/city/khanty-mansiysk-ru · https://kmcd.dev/series/internet-map/ · https://kmcd.dev/posts/internet-map-2026/ · https://kmcd.dev/posts/internet-map-2026-part-2/ · https://kmcd.dev/posts/omnibuf-case-study-internet-infrastructure-map/ · https://data.map.kmcd.dev/all_cables.json (заголовки)
- MapLibre: https://github.com/maplibre/maplibre-gl-js/blob/main/CHANGELOG.md · https://maplibre.org/roadmap/maplibre-gl-js/graphics-modernization/ · Context7 `/maplibre/maplibre-gl-js`
- deck.gl: https://github.com/visgl/deck.gl/blob/master/docs/api-reference/maplibre/overview.md · https://github.com/visgl/deck.gl/blob/master/docs/api-reference/mapbox/overview.md · https://github.com/visgl/deck.gl/blob/master/docs/api-reference/core/globe-view.md · https://github.com/visgl/deck.gl/blob/master/docs/developer-guide/performance.md · https://github.com/visgl/deck.gl/blob/master/docs/api-reference/geo-layers/great-circle-layer.md · Context7 `/visgl/deck.gl`
- Mapbox: https://www.mapbox.com/pricing · https://raw.githubusercontent.com/mapbox/mapbox-gl-js/main/LICENSE.txt · https://docs.mapbox.com/mapbox-gl-js/guides/pricing/
- Cesium: https://cesium.com/blog/2026/12/04/cesium-releases-in-december-2026/
- Next.js (Context7 `/vercel/next.js`), TanStack Router (Context7 `/tanstack/router`), Zustand (Context7 `/websites/zustand_pmnd_rs`), OpenLayers (Context7 `/openlayers/openlayers`)
- WCAG 2.2: https://www.w3.org/TR/WCAG22/
- npm registry (версии/лицензии/время публикации, 2026-12-14): maplibre-gl, mapbox-gl, deck.gl, @deck.gl/maplibre, cesium, ol, leaflet, three, globe.gl, three-globe, @kepler.gl/components, react, vite, next, @sveltejs/kit, @solidjs/start, @tanstack/react-start, @tanstack/react-router, @tanstack/react-query, zustand, @reduxjs/toolkit, jotai, zod, @lingui/core, react-i18next, react-intl, react-aria-components, @axe-core/playwright и др.

**Вторичные**
- Google Search Central — dynamic rendering: https://developers.google.com/search/docs/crawling-indexing/javascript/dynamic-rendering
- Leaflet 2.0: https://leafletjs.com/2025/05/18/leaflet-2.0.0-alpha.html
- kepler.gl: https://docs.kepler.gl
- Shopify, BFCM globe: https://shopify.engineering/how-we-built-shopifys-bfcm-2023-globe
- Apple/WebKit (iOS WebGL память/контекст): https://developer.apple.com/forums/thread/687866 · https://developer.apple.com/forums/thread/737042 · https://bugs.webkit.org/show_bug.cgi?id=300782
- Обзор MapLibre 6.0: https://latlong.blog/2026/07/maplibre-gl-js-60-esm-only-webgl2-required-and-finally-mapbox-free.html (не открывался; упомянут в выдаче поиска `[U]`)

---

## 17. Исправления по итогам проверки фактов

Независимая проверка: `docs/architecture/research/verification/frontend.md` (25 пунктов: 17 CONFIRMED, 5 PARTIALLY, 1 REFUTED, 1 UNVERIFIABLE-самооценка, плюс пропущенные факты). Все замечания приняты.

| Пункт | Было | Стало | Основание |
|---|---|---|---|
| Частота обновления kmcd (резюме п.1, табл. 3.2, 3.4, 3.5) — REFUTED | «обновляются раз в месяц / ежемесячно автоматически», «заимствовать ежемесячный пайплайн» | «автор обновляет карту ежегодно»; заимствуется только идея автоматизированного пайплайна, расписание NetScope определяется независимо | https://kmcd.dev/posts/internet-map-2026/ («I update the map annually»); `all_cables.json` last-modified 2026-10-31 |
| WebGPU в deck.gl (табл. 5.3, раздел 2) — PARTIALLY | «picking не поддерживается; расширения/шейдер-хуки нет; в 9.4.2 мог измениться [U]» | picking поддерживается (async-only); интерливинга нет; ArcLayer/PathLayer/TripsLayer/GreatCircleLayer на WebGPU есть; расширения в основном ❌ (DataFilterExtension, PathStyleExtension и др.), шейдер-хуки 🚧; статус сверен по v9.4.2 `[V]` | https://github.com/visgl/deck.gl/blob/v9.4.2/docs/developer-guide/webgpu.md |
| Globe-ограничения deck.gl (табл. 5.3) — PARTIALLY | все пункты со ссылкой на `globe-view.md` (master) | источники разнесены по файлам v9.4.2 (`globe-view.md`, `path-layer.md`, `trips-layer.md`, `maplibre/overview.md`); добавлено: ArcLayer/LineLayer на GlobeView работают без `cullMode:'none'`; в `master` (v10) поведение TextLayer/IconLayer и depth test иное; выводы фиксируются по 9.4.2 | https://github.com/visgl/deck.gl/blob/v9.4.2/docs/api-reference/core/globe-view.md и др. |
| iOS Safari «384 MB» (раздел 10.1) — PARTIALLY | «Total canvas memory use exceeds the maximum limit (384 MB)» как `[S]` факт | цифра убрана (`[U]`, в ветке Apple не найдена); сообщение об ошибке на iOS 15 beta; основной источник — WebKit bug 300782 (NEW) | https://developer.apple.com/forums/thread/687866 ; https://bugs.webkit.org/show_bug.cgi?id=300782 |
| OmniBuf (табл. 3.2) — PARTIALLY | «−29,6% после Brotli; … (4× CPU throttle)» | указаны оба значения Brotli (q6 −42,8%, q11 −29,6%); привязка «4× throttle» к цифрам убрана, часть замеров — на ноутбуке автора | https://kmcd.dev/posts/omnibuf-case-study-internet-infrastructure-map/ |
| Leaflet 2.0 (табл. 5.1) | «beta 4 от 12.11.2026» | npm `beta` = 2.0.0-beta.6 (2026-12-03) | npm registry, 2026-12-14 |
| Shopify (5.5) — PARTIALLY | «до миллиона дуг на M1» без оговорок | оговорка: предварительный бенчмарк на M1-ноутбуке, мобильные цифры после instancing не опубликованы; не опора для mobile-бюджетов | https://shopify.engineering/how-we-built-shopifys-bfcm-2023-globe |
| Раздел 2 (ограничения) | «WebGPU-док прочитан в v9.3.12» | статус сверен по v9.4.2; добавлено: доки `master` описывают v10 (`10.0.0-alpha.4`), пин deck.gl 9.4.x, читать доки по тегу | verification/frontend.md, «Пропущенные факты» |
| Риски (раздел 13) | нет риска версии deck.gl 10 | добавлена строка риска «доки master ≠ 9.4.2; пин 9.4.x» | verification/frontend.md |
| CSP-воркер MapLibre (5.2) | «setWorkerUrl позволяет убрать blob: из CSP» как `[V]` | факт сохранён; добавлено: 6.0.0 убрал CSP-бандл и, по данным проверки, ESM грузит воркер по URL без `worker-src blob:` — требование к CSP проверить `[U]` | verification/frontend.md; changelog MapLibre 6.0.0 |
| kepler.gl (5.1) | alpha-версия без пояснения | пометка: dist-tag `latest` = alpha, стабильного релиза нет — подкрепляет «референс, не зависимость» | npm registry |

Принятые дополнения из «Пропущенных фактов», не меняющие рекомендации: (1) `@deck.gl/maplibre` ES-only — тестовый стек (Jest/CJS) должен поддерживать ESM; (2) Next.js `output:'export'` не поддерживает `headers()`/redirects/rewrites — при выборе static export CSP и заголовки безопасности задаются на CDN; (3) Mapbox: map load считается при каждой инициализации карты (пересоздание в SPA растит счёт) — дополнительный довод против Mapbox. Не проверялись (остаются на spike S1–S5): MapLibreOverlay + globe, мобильные FPS/память, RTL-плагин и `name:ru`, цены Cesium ion, размеры deck.gl (244 KB) и three.js (128 KB).

**Влияние на рекомендации:** R1–R14 не меняются. Усиливается R3 (deck.gl 9.4 пинится на 9.4.x, WebGPU не закладывается: интерливинга нет, ключевые расширения не портированы) и спайк S1 (проверять на 9.4.2, а не по доке `master`).

### Оспоренные вердикты

Нет. Все вердикты приняты; более сильных первичных доказательств, чем у fact-checker'а (исходники v9.4.2, статья автора kmcd), у меня нет.
