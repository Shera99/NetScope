# Stage 6. Аудит: проверка фактов Stage 5 (Fact-Checker), 2026-12-15

Проверено 40 утверждений по первоисточникам (WebFetch, прямые запросы к API/PyPI/npm/crates/GitHub raw, WebSearch). Context7 не применялся: все проверенные факты — условия и тарифы сервисов, метаданные пакетов и исходники, а не API библиотек.

## Выводы

Фактическая база Stage 5 в целом верна: 33 утверждения CONFIRMED, 4 PARTIALLY, 0 REFUTED, 3 UNVERIFIABLE. Опровергнутых утверждений нет. Ни одно расхождение не блокирует Phase 0.
Главные уточнения:
1. Cloudflare: `s-maxage`, Always Online и Workers Cache API подтверждены. Но рекомендованный вариант (`Cloudflare-CDN-Cache-Control` со `stale-while-revalidate`) в документации CDN-CC не подтверждён: там показан только `stale-if-error`. `stale-if-error` срабатывает лишь на 500/502/503/504 (530 при падении Tunnel не перечислен). Тест SP-04 нужен, и он должен включать отключение именно Tunnel.
2. Globalping: probes с тегом облачного региона — 362 из 5 723 (6,3%), Azure-регионы тоже есть. Частота «диска» в профиле MVP будет низкой.
3. pybgpkit-parser 0.25.0: единственный Linux-wheel — manylinux_2_38 x86_64 (нет aarch64 и musllinux). Это не указано; сборка на Apple Silicon и в ARM-образах уйдёт в sdist/Rust.
4. Globalping ToS (§3/§4/§5) не получилось прочитать: страница рисуется JS. Публичность результатов подтверждена README; §4 «reuse по письму» и §5 — нет.

## Таблица проверки

| № | Утверждение | Статус | Источник | Где в документах |
|---|---|---|---|---|
| 1 | `s-maxage` отключает `stale-while-revalidate` | CONFIRMED | developers.cloudflare.com/cache/concepts/cache-control/ («s-maxage disables stale-while-revalidate») | 05 №2, 15 |
| 2 | `stale-if-error` игнорируется при `s-maxage`/`proxy-revalidate` | CONFIRMED | там же | 05 №2, 00 З-00-2 |
| 3 | Always Online отключает обе директивы | CONFIRMED | там же | 05 §13 №2 |
| 4 | `Cloudflare-CDN-Cache-Control` с `max-age`, `stale-while-revalidate`, `stale-if-error` | PARTIALLY | cdn-cache-control: пример только со `stale-if-error`; SWR не упомянут; заголовок не уходит браузеру (подтверждено) | 05 №2, 15 RR |
| 5 | 250 тестов/ч и ≤ 50 probes без входа | CONFIRMED | globalping.io/credits, README jsdelivr/globalping | 03 §6 |
| 6 | 500 тестов/ч и ≤ 500 probes с входом | CONFIRMED | там же | 03 §6 |
| 7 | $1 = 4 000 кредитов | CONFIRMED | globalping.io/credits (README указывает устаревшие 2 000) | 03 |
| 8 | +150 тестов в сутки за probe | CONFIRMED | credits: 150 кредитов/сутки за probe; кредит расходуется только сверх часового лимита | 03, 14 |
| 9 | Хранение результатов до 6 месяцев | CONFIRMED | README: «typically available for up to six months» | 03, 11 |
| 10 | Результаты измерений публичны | CONFIRMED | README: «Measurement parameters and results are public» | 00, 11 |
| 11 | ToS §3 публичность, §4 reuse по письму, §5 доп. аккаунты запрещены | UNVERIFIABLE | страница ToS JS-рендер, текст не получен | 00, 03, 14 |
| 12 | Системные теги облачных регионов в объекте probe | CONFIRMED | api.globalping.io/v1/probes: `aws-…`, `gcp-…`, `azure-…`, `oci-…` | 03 №1, 06 |
| 13 | Владелец меняет город probe только в пределах страны | CONFIRMED | blog.globalping.io (adopt probes) | 14, 15 №22 |
| 14 | Владелец может/не может менять системные теги | UNVERIFIABLE | блог: системные теги ставит API; про правку не сказано | 08, 15 RR-15 |
| 15 | 5 719+ probes, 122+ стран | CONFIRMED | API: 5 722 probes, 122 страны | 03, 08 |
| 16 | CPX32: 4 vCPU, 8 ГБ, 160 ГБ NVMe | CONFIRMED | hetzner.com/cloud/regular-performance | 05, 10 |
| 17 | CPX42: 8 vCPU, 16 ГБ, 320 ГБ NVMe | CONFIRMED | там же | 10, 16 |
| 18 | CPX32 HEL 30,49; CPX42 HEL 59,49 EUR | CONFIRMED | там же | 10 §16 |
| 19 | CPX «unavailable» на дату | CONFIRMED | повторно 2026-12-15, обе модели | 00, 04, 05 |
| 20 | AX42 99 EUR + 49 EUR setup | CONFIRMED | hetzner.com/dedicated-rootserver/ax42 (64 ГБ, HEL1/FSN1) | 04, 10 |
| 21 | HEL дешевле FSN и NBG на 15–17% | PARTIALLY | CPX32/42: HEL к NBG = 15,0–15,3%; FSN у CPX на странице не указан | 10 §3 |
| 22 | pytricia только sdist | CONFIRMED | PyPI JSON 1.3.0 | 04, 10, 15 |
| 23 | pytricia LGPL-3.0 | CONFIRMED | PyPI | 04 |
| 24 | pybgpkit-parser 0.25.0: abi3, manylinux_2_38 | CONFIRMED (только x86_64) | PyPI JSON | 04 §11, 10 |
| 25 | bgpkit-parser 0.25.1 (MIT) | CONFIRMED | crates.io max_version | 04 |
| 26 | rustworkx 0.18.1: cp310-abi3 и cp314t | CONFIRMED | PyPI JSON (есть и aarch64) | 04 №15 |
| 27 | rustworkx хранит граф в `StableGraph`, не CSR | CONFIRMED | `src/lib.rs`: `StablePyGraph<Ty> = StableGraph<Py<PyAny>, Py<PyAny>, Ty>` | 16 §4.3, 00 З-00 |
| 28 | `btree_gist` по `inet`/`cidr` — блокер `pg_upgrade` в PG 19 | CONFIRMED | PG 19 docs btree-gist (v1.9), release notes; обсуждение pgsql-hackers | 04 №11.3, 06, 10 |
| 29 | PG 18 запрещает UNLOGGED у секционированных таблиц | CONFIRMED | PG 18 release notes («Disallow unlogged partitioned tables») | 06 §3, 14 |
| 30 | PG 19 вышел 2026-11-19 | CONFIRMED | заголовок postgresql.org/docs/19/release-19.html | 10 |
| 31 | PostGIS GPL-2.0-or-later, GEOS LGPL | CONFIRMED | postgis LICENSE.TXT (также SFCGAL GPL/V2+, если он включён в образ) | 04 №11.4, 10 |
| 32 | MapLibre GL JS 6.22.0, BSD-3, main ≈ 297 КБ gz | CONFIRMED (≈) | npm: 6.22.0 latest; bundlephobia 299,4 КБ gz; worker 147 КБ не проверен | 04, 09, 14 |
| 33 | Зоны одного региона AWS в пределах 100 км | CONFIRMED (верхняя граница) | AWS whitepaper: «up to 60 miles (about 100 km)» | 03 §11, 06, 08 |
| 34 | bgp.tools £0/£25/£200/£500 | CONFIRMED | bgp.tools/pricing (цена по крупнейшему ASN) | 02, 13 |
| 35 | Kentik Pro от $2 000/мес, 50 пользователей | PARTIALLY | kentik.com/pricing: годовая оплата, цена для США, остальные — по запросу | 02 |
| 36 | PeeringDB 36 155 сетей, 1 335 IX, 5 911 площадок | CONFIRMED | API 2026-12-15: 36 158 / 1 335 / 5 911 | 02, 03 |
| 37 | RIS: bview 8 ч, updates 5 мин | CONFIRMED | data.ris.ripe.net/rrc00 (bview 08:00, 16:00; updates .2100, .2105) | 03 §8 |
| 38 | RouteViews: RIB 2 ч, updates 15 мин | CONFIRMED | archive.routeviews.org (rib …1400, 1600, 1800, 2000) | 03 §8 |
| 39 | Protomaps: ODbL Produced Work, атрибуция OSM, копия у себя, fair use нет | CONFIRMED | docs.protomaps.com/basemaps/downloads (планета ≈ 120 ГБ; ежедневные сборки хранятся неделю) | 03 З-7 |
| 40 | BGPKIT Broker: MIT, индекс < 5 мин; условия публичного API `[U]` | CONFIRMED / условия UNVERIFIABLE | README bgpkit-broker; ссылок на ToS/SLA публичного API нет | 03 §8 |

## Замечания

| ID | Severity | Документы | Суть | Предложение |
|---|---|---|---|---|
| FC-01 | minor | 05, 07, 10, 15 | Рекомендация «`Cloudflare-CDN-Cache-Control` с `stale-while-revalidate`» не подтверждена: страница CDN-CC показывает только `stale-if-error`. `stale-if-error` срабатывает лишь на 500/502/503/504 (без возможности менять), а Workers Cache API не поддерживает обе директивы | В тест SP-04: отключить именно Tunnel/`cloudflared`, зафиксировать 530; SWR проверить отдельно; Worker с basemap не строить на `cache.put` |
| FC-02 | minor | 03, 08, 15 | Probes с облачным тегом региона — 362 из 5 723 (6,3%): AWS 26 регионов, GCP 40, OCI 34, Azure есть. По умолчанию 3 probes подбираются на уровне L3, поэтому «диск» (честный радиус) в MVP появится редко | Добавить в SP-05/G0-5 метрику «доля MTR с ≥ 1 якорным hop'ом» и ожидание для «первого успеха» |
| FC-03 | minor | 04, 10 | У pybgpkit-parser 0.25.0 нет Linux aarch64 и musllinux wheel (только manylinux_2_38 x86_64). Образы заданы linux/amd64; для локальной разработки на Apple Silicon нужна эмуляция amd64 или сборка Rust из sdist | Добавить в 10 §dev: `--platform linux/amd64` или Rust-toolchain; закрепить базовый образ trixie (glibc 2.41) |
| FC-04 | minor | 03, 14 | Globalping ToS §3/§4/§5 не прочитан (страница рендерится JS): утверждения про §4 «reuse по письму» и §5 «доп. аккаунты запрещены» без проверки по тексту. Публичность результатов подтверждена только README | Прочитать ToS в браузере до письма G0-2 и поставить `[V]` с цитатой; до этого `[U]` |
| FC-05 | minor | 15, 08 | Что владелец probe не может менять системный тег региона, нигде не подтверждено (блог: теги ставит API; правка города — только внутри страны) | Оставить в письме Globalping (в) |
| FC-06 | minor | 10 | «HEL дешевле FSN и NBG на ≈ 15–17%»: у CPX32/42 на странице Hetzner указаны HEL1, NBG1, SIN (FSN нет), разница HEL/NBG = 15,0–15,3% | Заменить на «≈ 15% дешевле NBG; FSN для CPX не предлагается» |
| FC-07 | minor | 02 | Kentik Pro «от $2 000/мес» — цена для США, годовая оплата, прочие регионы по запросу | Добавить оговорку |
| FC-08 | minor | 03 | Условия публичного BGPKIT Broker API (лимиты, SLA) нигде не опубликованы; в README ссылок нет | Оставить `[U]`; self-host Broker как запасной вариант уже предусмотрен |
