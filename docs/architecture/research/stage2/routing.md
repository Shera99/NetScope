# Stage 2 — Network Routing Engineer: источники маршрутных данных, алгоритмы, Confidence Score

> Роль: `netscope-routing-engineer` · Дата: 2026-12-14 · Статус: независимое исследование Stage 2 (отчёты других ролей не читались).
> Маркировка: `[V]` — официальный источник/первоисточник, `[S]` — вторичный источник, `[U]` — не подтверждено, `[E]` — инженерная оценка (допущения указаны).
> **Ревизия 2026-12-14:** отчёт исправлен по итогам независимой проверки фактов (`verification/routing.md`). Перечень правок и оспоренные вердикты — в разделе «Исправления по итогам проверки фактов» в конце отчёта.

---

## 1. Резюме

1. **«Маршрут между двумя произвольными IP» из открытых данных получить нельзя.** Traceroute показывает путь только из точки, где он запущен. Поэтому измеренный путь A→B есть только при наличии probe в той же сети, что и A (или рядом с ней). Обратный путь B→A — отдельное измерение: около 47% маршрутов асимметричны на уровне AS [S]. В продукте нужно показывать, *откуда* измерен путь, а не обещать «путь между A и B».
2. **AS path напрямую наблюдается только у ~1% AS.** Только 1,1% из ~75 тыс. AS экспортируют маршруты в RIS или RouteViews, среди транзитных — 5,9% [S]. Для остальных AS(A) путь *инферируется* по AS relationships. Опубликованная точность такого инференса низкая, а данные старые. RouteScope (SIGMETRICS 2005, данные 2003–2004): единственный выведенный путь точно совпадает с реальным лишь в 3–35% случаев; реальный путь попадает в набор кандидатов в 16–82%; цифра «70–88%» — это совпадение *длины* пути при известном первом AS-хопе [V]. Группа iPlane приводит ~70% точных совпадений по своей более ранней работе (IMC 2006) [S]. Эти числа — иллюстрация, а не калибровка. Инферированный путь обязан нести Low confidence и показываться как набор кандидатов.
3. **У AS нет одной географии.** BGP-маршрут нужно показывать как логический граф. Привязку к карте делать только как *гипотезу*: общие IXP/facility соседних AS по PeeringDB, со штриховкой и пометкой «вероятно».
4. **Физический путь — всегда реконструкция.** Конвейер: геолокация хопов (IXP LAN → rDNS-подсказки Hoiho → RTT-ограничения ≈ 200 км/мс → RIPE IPmap → geo-IP как слабый prior), затем сопоставление межконтинентальных переходов с кабелями по landing points. Лучшая опубликованная система (Nautilus) ставит правильный кабель на первое место примерно в 77% случаев валидации [S].
5. **Лицензии сильнее технических ограничений.** Для коммерции сразу доступны:
   - сырые данные RIS (MRT, RIS Live) — по умолчанию разрешены при атрибуции; разрешение отзывное [V];
   - RouteViews — CC BY 4.0 плюс условия атрибуции; лицензия отзывна при нарушении [V];
   - M-Lab — CC0 [V];
   - BGPKIT и libBGPStream — MIT/BSD для кода [V];
   - Globalping — ToS (действует с 2026-11-06) не запрещает коммерческое использование business-пользователям, FAQ прямо его поддерживает [V]. Но все результаты измерений публичны (ToS §3) [V].

   Требуют разрешения или запрещены:
   - RIPEstat — коммерческое использование только с письменного разрешения, в том числе в комбинации с другими источниками [V];
   - RIPE Atlas — «любое коммерческое использование RIPE Atlas Data — с предварительного разрешения RIPE NCC» (ToS v3.5, ст. 4.5) [V]. Страница с условиями default permission («если все измерения организации публичны») сейчас отдаёт 404; эти условия подтверждены только поисковой выдачей [S/U];
   - Cloudflare Radar API — CC BY-NC 4.0 [V];
   - CAIDA AUA — коммерческое использование явно не предоставлено [V];
   - HE BGP Toolkit — публичного API нет [S].
6. **On-demand traceroute в MVP реально и почти бесплатно делать через Globalping.** С аутентификацией лимит 500 тестов/час, то есть до 12 000 в сутки [V]. Цели и результаты измерений Globalping публичны (ToS §3) [V] — это вопрос приватности для Security. RIPE Atlas — второй провайдер, в коммерческом prod — только после письменного разрешения RIPE NCC (ToS ст. 4.5) [V]. One-off traceroute стоит 60 кредитов за результат. Квоты UDM: до 1 млн кредитов и 100 тыс. результатов в сутки [V]; фактический лимит аккаунта читается из `max_daily_credits` (`/api/v2/credits/`) [V]. У Atlas ~13,4 тыс. probes (02.2026) [S] против ~5,7 тыс. у Globalping (счётчик сайта на 2026-12-14) [V].
7. **Задержку можно только измерить (RTT) или ограничить снизу.** One-way delay без синхронизированных часов на обоих концах не измерить. Для инферированных путей показываем только нижнюю границу (расстояние / 200 км/мс × 2) и коэффициент инфляции. По Bozkurt et al. минимальный ping медианно более чем в 3× выше c-latency [S].
8. **AS-граф неполон.** Один снимок публичных BGP-данных пропускает (Oliveira et al., ToN 2010; данные 2007–2008) [V]:
   - 10–20% связей Tier-1/2 AS;
   - 85% и более связей крупных контент-сетей; из их peer-связей — до 90%.

   С многолетней историей updates публичный вид захватывает все связи Tier-1 и почти все c2p-связи; невидимыми остаются в основном peer-связи [V]. Современные доли, вероятно, иные. Поэтому анализ точек отказа и «что если» — это анализ *нижней границы связности*. Его надо явно так и маркировать, и он относится к Phase 3.
9. **Confidence Score — многофакторный и объяснимый.** Факторы: тип наблюдения × свежесть × согласованность источников × точность геолокации × неоднозначность IP-to-AS. Агрегирование — взвешенное геометрическое среднее плюс «слабейшее звено». В MVP это *score*, а не калиброванная вероятность; калибровка — в Phase 2.
10. **Обнаружение изменений.**
    - Control plane: RIS Live в реальном времени и RIPEstat routing-history для истории [V].
    - Data plane: периодический traceroute. Он стоит кредитов, поэтому в Phase 2 и только для сохранённых маршрутов.
    - Индикаторы hijack/leak: MOAS, sub-prefix, RPKI-invalid, «долина» в пути по AS relationships.
11. **Состав MVP по маршрутам.**
    - Входит: поиск AS/IP, наблюдаемые BGP-пути к префиксу B из коллекторов, инферированный AS path с confidence, traceroute с probe рядом с A, геолокация хопов с радиусом неопределённости, сравнение маршрутов (метрики + Jaccard/LCS).
    - Phase 2: история, hijack/leak, кабельные гипотезы, k альтернатив.
    - Phase 3: failure impact.

---

## 2. Область и метод

**Что исследовано.**
- Часть A: 20+ источников маршрутных данных и измерений — по 10 вопросам ТЗ, с указанием real-time/задержки и формата/объёма.
- Часть B: 12 алгоритмических вопросов раздела 6 ТЗ.
- Часть C: модель Confidence Score.
- Часть D: реализуемость функций MVP и их стоимость.

**Метод.**
- Официальная документация через WebFetch: ris.ripe.net, ris-live.ripe.net, stat.ripe.net, atlas.ripe.net, ripe.net/legal, routeviews.org, bgp.tools/kb, bgpkit, github.com/CAIDA, caida.org, developers.cloudflare.com, team-cymru.com, measurementlab.net, ring.nlnog.net, globalping.io.
- OpenAPI-спецификация Globalping и документация RIPE Atlas API — через Context7.
- Живые вызовы RIPEstat API на 2026-12-14: `ris-peers`, `ris-full-table-threshold`.
- Научные статьи (IMC, SIGCOMM CCR, SIGMETRICS, NSDI, PAM, CoNEXT, OSDI) — через аннотации и авторские страницы.

**Что проверить не удалось** (соответствующие утверждения помечены `[U]` или `[S]`):

- `atlas.ripe.net/docs/commercial-use` отдаёт 404 (повторно проверено 2026-12-14; ссылка из анонса 2016 г. `atlas.ripe.net/get-involved/commercial-use/` — тоже 404). Условия default permission известны только по поисковой выдаче → `[S/U]`. Действующий ToS — v3.5 (обновлён 26.09.2025, действует с 04.11.2025), ст. 4.5 прочитана → `[V]`.
- Текст ToS Globalping на `globalping.io/terms/terms-of-use` рендерится JavaScript'ом. При ревизии он прочитан в официальном репозитории оператора: `github.com/jsdelivr/globalping`, файл `docs/terms/Terms of Use.md`, effective date 2026-11-06 → `[V]`, с оговоркой: совпадение с отрендеренной страницей не проверено.
- `radar.cloudflare.com/about` вернул 403. Лицензия взята из `developers.cloudflare.com/radar` → `[V]`.
- Страница RIPE DB Terms вернула 429 → условия RIPE DB `[S]`.
- Страница коллекторов RouteViews вернула 404. Число коллекторов не подтверждено → `[U]`.
- Условия использования IODA, PCH, RIPE IPmap, Hoiho, IHR, Team Cymru (в части коммерции) не найдены → `[U]`.
- При первом проходе PDF научных статей не парсились: в окружении нет `pdftotext`/`pdftoppm`. Часть цифр взята из аннотаций (`[V]` по аннотации) или из вторичных обзоров (`[S]`). При ревизии текст PDF извлечён через macOS PDFKit для RouteScope (SIGMETRICS 2005), Oliveira et al. (ToN 2010, зеркало UCLA) и слайдов Hoiho (CoNEXT 2021) — эти цифры теперь `[V]`. PDF Oliveira et al. SIGMETRICS 2008 (403) и IMC 2006 Madhyastha et al. не открывались.
- Serena не применялась: задача не содержит кода, работа шла только с Markdown.

**Расхождение во входных данных.** В ролевом файле указан путь `research/stage2/routing-engineer.md`, а в задаче оркестратора — `stage2/routing.md`. Отчёт записан по заданию оркестратора.

---

## 3. Основная часть

### 3.0. Три «маршрута» плюс latency: что получаемо

| Тип | Что это | Открытые данные | Нужны свои измерения | Только аппроксимация |
|---|---|---|---|---|
| **Logical: BGP route / AS path** | Что объявлено в control plane с точки зрения конкретного BGP-спикера | Да, если AS(A) или её сосед — peer коллектора (RIS/RV/PCH) [V] | Нет | Если AS(A) не видна коллекторам — инференс по AS relationships |
| **Measured: IP traceroute** | Ответившие интерфейсы на прямом пути от probe до B в момент t | Только исторические (Atlas built-in, M-Lab, Ark) — и не для произвольной пары [V] | Да: on-demand traceroute с probe рядом с A (Globalping/Atlas) | AS-путь из traceroute (IP-to-AS) — с ошибками на границах/IXP |
| **Physical: кабели, площадки** | Через какие кабели, города и ЦОД реально прошёл трафик | Нет. Есть только каталоги кабелей/площадок | Помогают, но не дают истины | Всегда реконструкция с confidence |
| **Latency path** | RTT по хопам и end-to-end | Нет для произвольной пары | Да (ping/traceroute) | Для инферированных путей — только нижняя граница |

---

### Часть A. Источники маршрутной информации и измерений

#### A.1. Сводная таблица (формат ТЗ)

| Source | Data | API | Update Frequency | Cost | License | Usage в NetScope |
|---|---|---|---|---|---|---|
| **RIPE RIS (MRT)** | RIB (`bview`) и BGP updates от peers на 23 активных RRC (3 multihop: RRC00/24/25; остальные — на IXP) [V: число RRC — по странице route-collectors, не MRT] | HTTPS-архив `data.ris.ripe.net/rrcXX/YYYY.MM/{bview,update}.YYYYMMDD.HHmm.gz` [V] | `bview` каждые 8 ч, `update` каждые 5 мин [V] | Бесплатно | Коммерческое использование разрешено по умолчанию (отзывно) при атрибуции: лого RIPE NCC, ссылка на ripe.net/ris, boilerplate [V] | Ядро BGP-данных (batch-инжест) |
| **RIS Live** | UPDATE, OPEN, NOTIFICATION, KEEPALIVE, RIS_PEER_STATE в JSON; фильтры host/peer/path/prefix [V] | WebSocket `wss://ris-live.ripe.net/v1/ws/`, firehose `/v1/stream/?format=json\|sse` [V]; рекомендован параметр `client=` (идентификатор клиента) [V] | Real-time; цифр задержки и SLA нет [V] | Бесплатно, без аутентификации; манифест: «may change at a later stage» [V] | Как RIS [V] | Детекция изменений, «живой» вид путей |
| **RIPEstat Data API** | 58 data calls (looking-glass, bgp-state, routing-history, asn-neighbours, prefix-overview, network-info, rpki-validation и др.) [V] | REST JSON `stat.ripe.net/data/<call>/data.json` | От near-real-time (looking-glass) до 8 ч + updates (bgp-state) [V] | Бесплатно; общего лимита нет, 8 одновременных запросов с IP; регистрация при регулярных >1000 запросов/сутки; `sourceapp` рекомендован [V: страница Data API, `stat.ripe.net/docs/02.data-api/`, — не ToS] | ToS ст. 3.3: коммерция только с письменного разрешения; запрет «re-package, compile, re-distribute»; запрет распространяется и на комбинацию с другими источниками в коммерческом продукте [V] | Прототипирование и dev; в prod — только после разрешения RIPE NCC |
| **RIPE Atlas** | ping, traceroute (ICMP/UDP/TCP, Paris), DNS, TLS, HTTP (только к anchors), NTP [V]; 13 421 probes и 974 anchors на 02.2026 [S] | REST API v2 (создание — по API key), результаты публичных измерений, daily dumps [V/S] | One-off: результаты через 8–10 с [V]; built-in traceroute каждые 30 мин [V]; archives — окно ~30 дней [S] | Кредиты: traceroute 30/результат, one-off ×2 [V]. Получение: хостинг probe/anchor [V], спонсорство (по arXiv 2411.00124 — от $5 000 [S]), перевод от других пользователей [U] | ToS v3.5, ст. 4.5: «any commercial use of the RIPE Atlas Data is subject to prior permission by the RIPE NCC» [V]. Default permission при публичности всех измерений — только по поисковой выдаче, страница 404 [S/U] | Второй on-demand провайдер (в коммерческом prod — после письменного разрешения); история built-in и anchoring |
| **RouteViews** | RIB и updates в MRT, BMP-поток (Kafka), REST API [V/S]; 883 full-route сессии от 277 ASN (2025) [S] | `archive.routeviews.org`, `api.routeviews.org`, `stream.routeviews.org` [S] | RIB каждые 2 ч, updates — ротация каждые 15 мин [V] (для FRR-коллекторов; интервалы отсчитываются от старта демона, а не по фиксированным часам [V]); Kafka — real-time [S] | Бесплатно | CC BY 4.0; коммерция — атрибуция, лого, boilerplate; лицензия отзывна [V] | Второй источник BGP, расширение видимости |
| **CAIDA BGPStream** | Единый доступ к RIS, RV, RIS Live, RV BMP stream [V] | libBGPStream (C), PyBGPStream, broker | Исторические данные и live [V] | Бесплатно | Код BSD-2 [V]; данные — по лицензиям источников | Альтернатива BGPKIT для инжеста |
| **BGPKIT** | broker (индекс MRT RIS и RV), parser (MRT, BMP, RIS Live; Rust/Python), monocle, commons (asinfo, as2rel, RPKI, collectors) [V] | `api.bgpkit.com/v3/broker`, self-host (SQLite/Postgres) [V] | Индексация < 2–5 мин [V] | Бесплатно | Код MIT [V]; лицензия данных as2rel не указана [U] | **Рекомендуемый инжест-стек** |
| **bgp.tools** | `table.jsonl` (prefix → origin, видимость), `asns.csv`, whois, теги [V]; платный API: prefix, prefix-realtime, ASN, as-cone, super-lg, bgp-rel-dump [V] | HTTP с обязательным идентифицирующим User-Agent; whois TCP/43 [V] | Dumps — не чаще раза в 30 мин, кэш ~2 ч; `asns.csv` — 24 ч [V] | Free API без SLA. Платный API — по договору с Port 179 LTD; тарифы мониторинга £25–£500+/мес [V] | Атрибуция при публичном или коммерческом использовании; скрейпинг HTML → бан без предупреждения [V] | Вспомогательный источник; платный API — Phase 2+ |
| **Hurricane Electric BGP Toolkit** | Веб: AS, префиксы, IX, peers | Публичного API нет; лимиты запросов; «commercial API access» — по контакту [S] | — | Индивидуально [S] | Условия не опубликованы [U] | Не автоматизировать |
| **Globalping** | ping, traceroute (ICMP/TCP/UDP), mtr, dns, http [V]; ~3 091 probes на конец 2025 [V-blog]; 5 719+ probes, 1 640+ ASN, 122+ страны по счётчику `globalping.io/about-us` на 2026-12-14 (страница не датирована) [V] | REST `api.globalping.io/v1/measurements`; выбор по continent/region/country/state/city/asn/network/tags/magic [V] | Секунды; timeout теста ≤ 30 с + ~10 с [V] | Anon: 250 тестов/ч, ≤ 50 probes. Auth: 500 тестов/ч, ≤ 500 probes. Сверх лимита 1 тест = 1 credit; $1 = 4 000 credits (+5% бонуса за каждые $100 пожертвований за 12 мес., кап 1 500%); хостинг probe = +150 тестов/сутки [V] | Код open source. ToS (Globalping Limited, Англия; effective 2026-11-06) [V]: коммерция не запрещена business-пользователям, FAQ — «we support commercial use»; запрет коммерции — только для consumer-использования «for domestic and private use» (§9); Measurement Data публичны (§3); запрет обхода лимитов доп. аккаунтами/IP (§5); запрет security-тестирования, при этом routing/latency-диагностика разрешена (§6.8) | **Основной on-demand traceroute в MVP** |
| **NLNOG RING** | Shell-доступ к узлам операторов | ssh, ring-tools | — | Взнос — свой узел; только операторы с ASN и DFZ-роутерами [V] | Mutual trust, «zero tolerance» к злоупотреблениям [V] | Не для продукта, только для отладки командой |
| **M-Lab** | NDT, traceroute (scamper) от серверов M-Lab к клиентам, reverse traceroute (revtr 2.0) [V/S] | BigQuery, GCS [V] | Continuous [V] | Бесплатно (оплата BigQuery по своему billing) | CC0 1.0 [V] | Исторические пути к eyeball-сетям, валидация |
| **CAIDA AS-Rel / Ark / ITDK** | AS relationships serial-1/2 (ежемесячно) [V]; Ark: ~400 VP, IPv4 team probing > 10 млн /24 [V]; ITDK (alias-resolved роутеры) ~2 раза в год [V] | `data.caida.org` | Ежемесячно, ежедневно, 2×/год [V] | Бесплатно | Public AUA: «No license is granted for any other purpose» — коммерция явно не разрешена [V] | При получении разрешения — AS-rel и ITDK |
| **Cloudflare Radar** | BGP hijack и leak events (confidence 1–10), MOAS, маршруты, RPKI [V] | REST, нужен API token (Account:Radar Read) [V] | События — batch, задержка 10–30 мин [S] | Бесплатно [V] | API — **CC BY-NC 4.0** [V] | Только внутренняя валидация; в продукт — только по договору |
| **IODA** | Сигналы отключений: BGP-видимость /24, активное зондирование, телескоп [S] | Dashboard и API [S] | Near-real-time [U] | Бесплатно | [U] | Phase 3: слой «доступность» |
| **Team Cymru IP-to-ASN** | IP → origin AS, префикс, CC, RIR, дата [V] | whois (bulk), DNS [V] | Каждые 4 ч; > 50 BGP-peers [V] | Бесплатно [V] | Коммерческие условия не указаны [U]; не для геолокации [V] | Fallback IP→AS |
| **PCH route collectors** | MRT updates (файл в минуту), ежедневный `show ip bgp` на > 225 IXP [S] | HTTP downloads | 1 мин / сутки [S] | Бесплатно | [U] | Phase 2: видимость peering на IXP |
| **RPKI (Routinator / rpki-client)** | VRP (ROA), ASPA; JSON/CSV/RTR [S] | Локальный relying party | Цикл обновления 10–60 мин [E] | Бесплатно | Routinator BSD-3 [S], rpki-client ISC [S] | ROV-статус, ASPA-проверки |
| **IRR (RADb, RIPE DB)** | route/route6, aut-num, as-set | whois, RDAP, API | Постоянно | RADb: регистрация $595/год, запросы бесплатно с лимитами [S]; RIPE DB AUP с лимитами [S] | AUP, персональные данные | Признаки hijack (IRR-origin), сиблинги |
| **RIPE IPmap** | Геолокация инфраструктурных IP: engines latency, crowdsourced, single-radius [V] | `/v1/locate/{ip}/best`, `/v1/locate/all` [V] | — | Бесплатно | ToS не найдены [U] | Геолокация хопов |
| **CAIDA Hoiho** | Geohints из rDNS роутеров | `api.hoiho.caida.org` [S] | — | Бесплатно | [U] | Геолокация хопов |
| **PeeringDB** | IX, ixlan-префиксы, facilities, netfac/ixfac | REST | Live | API: 20 запросов/мин анонимно, 40/мин с ключом [S] | AUP (зона infra-researcher) | Детекция IXP, facility-гипотезы |
| **IHR (IIJ)** | AS hegemony (зависимости), delay/forwarding anomalies | API, daily dumps [S] | Ежедневно [S] | Бесплатно | [U] | Точки отказа, зависимости |

#### A.2. Матрица 10 вопросов ТЗ (кратко)

Обозначения: Рег. — регистрация; Плат. — есть платные тарифы; Комм. — коммерческое использование; Лок. — можно хранить локально; Prod — пригодность для production.

| Источник | API | Ограничения | Рег. | Плат. | Обновление | Комм. | Лицензионные ограничения | Лок. | Prod |
|---|---|---|---|---|---|---|---|---|---|
| RIS MRT | архив | нет | нет | нет | 5 мин / 8 ч | да, с атрибуцией [V] | отзывно, лого и boilerplate | да [E] | **да** |
| RIS Live | WS/SSE | отключение медленных клиентов [V] | нет | нет | real-time | как RIS | как RIS | да | да, без SLA |
| RIPEstat | REST | 8 concurrent/IP [V: Data API docs] | при регулярных > 1000/сутки [V: Data API docs] | нет | разная | только письменно [V: ToS ст. 3.3] | запрет redistribute и комбинирования в коммерческом продукте [V] | серая зона [U] | dev; prod после разрешения |
| RIPE Atlas | REST | Квоты UDM: 1 млн кредитов/сутки; 100 тыс. результатов/сутки; 100 одновременных измерений; 1000 probes/измерение; 50 результатов/с на измерение; 25 periodic + 25 one-off одного типа к одной цели [V: `user-defined-measurements.html`, раздел Quotas]. Фактический дневной лимит аккаунта — `max_daily_credits` [V] | да (API key) | нет (кредиты) | 8–10 с | только с предварительного разрешения (ToS v3.5 ст. 4.5) [V]; default при публичности [S/U] | ст. 4.6: RIPE NCC вправе воспроизводить и объединять Atlas Data; ст. 10.2: IP RIPE NCC (ПО, БД, сайт) — только с письменного разрешения [V] | да [U] | да, с квотами и после разрешения |
| RouteViews | архив/API/Kafka | нет | нет | нет | 15 мин / 2 ч (FRR) | да, CC BY + условия [V] | отзывно; атрибуция в продукте и отчётах | да | **да** |
| BGPKIT | REST/lib | не указаны [U] | нет | нет | < 5 мин | код MIT | данные — источников | да | да |
| bgp.tools | HTTP/whois | dumps ≤ 1/30 мин [V] | для платного | да | 30 мин | free — с атрибуцией [V] | без скрейпинга | кэш 2–24 ч | ограниченно |
| HE | нет | query limit [S] | — | по запросу | — | [U] | [U] | — | нет |
| Globalping | REST | 250 или 500 тестов/ч [V]; обход лимитов доп. аккаунтами/IP запрещён (ToS §5) [V] | желательно | credits | секунды | да, для business-пользователей [V: ToS §9, FAQ credits] | Measurement Data публичны (§3); явной лицензии на перераспространение результатов нет [U] | [U] | **да** (MVP) |
| NLNOG RING | ssh | только операторы | да | нет | — | не описано | trust-модель | — | нет |
| M-Lab | BigQuery | квоты GCP | GCP | GCP | continuous | да, CC0 [V] | нет | да | да |
| CAIDA | файлы | AUA | да (часть данных) | нет | мес/день | не разрешена явно [V] | цитирование, отчёт о публикациях | да | после разрешения |
| Cloudflare Radar | REST | token | да | нет | 10–30 мин | **нет** (NC) [V] | CC BY-NC | да (NC) | нет |
| Team Cymru | whois/DNS | null-route злоупотребляющих [V] | нет | нет | 4 ч | [U] | [U] | [U] | fallback |
| PCH | файлы | — | нет | нет | 1 мин / сутки | [U] | [U] | [U] | Phase 2 после проверки |
| RPKI RP | локально | — | нет | нет | 10–60 мин | да | BSD/ISC | да | **да** |

#### A.3. Real-time и задержка; формат и объём

| Источник | Задержка | Формат | Объём (оценка) |
|---|---|---|---|
| RIS Live | Секунды; не задокументирована [V] | JSON по WebSocket/SSE | Firehose всех RRC: точная скорость не опубликована [U]; планировать стенд с замером |
| RIS updates | ≤ 5 мин + публикация [V] | MRT (RFC 6396), gzip | — |
| RIS bview | Срез раз в 8 ч [V] | MRT gzip | На 2026-12-14 RIS ≈ 1 400 peer-сессий, ≈ 320 из них несут > 900 тыс. IPv4-префиксов, то есть близки к full-table; официальный порог RIS — 996 419 [V] [E: приблизительный ручной подсчёт по `ris-peers`, v4/v6-сессии считаются раздельно]. Порядок — ~3×10⁸ RIB-записей за срез [E] |
| RouteViews | RIB 2 ч, updates 15 мин (FRR-коллекторы, от старта демона) [V]; Kafka — секунды [S] | MRT, BMP (raw) | Архив вырос с 11,1 до 67 ТБ за 2025 г.; full-table ≈ 1,1 млн IPv4 и 253 тыс. IPv6 префиксов [S] |
| BGPKIT broker | Индекс < 2–5 мин [V] | JSON-метаданные | Малый |
| RIPEstat looking-glass | «near real-time» [V] | JSON | Малый, на запрос |
| RIPEstat bgp-state | 8 ч + updates [V] | JSON | Средний |
| RIPE Atlas one-off | 8–10 с [V] | JSON (результат = объект) | 1,5 млрд результатов и 1,3 ТБ в сутки по всей платформе (01.11.2025) [S] |
| Atlas daily dumps | ~1 сутки, окно ~30 дней [S] | JSONL, bz2 | Десятки ГБ в сутки [U] |
| Globalping | Секунды [V] | JSON | Малый |
| Cloudflare Radar events | 10–30 мин [S] | JSON | Малый |
| CAIDA AS-rel | Ежемесячно [V] | Текст `as1\|as2\|rel` | ~ МБ |
| Team Cymru | 4 ч [V] | Текст | — |
| M-Lab traceroute | Часы–сутки [U] | scamper1, hopannotation1 [V] | Большой (BigQuery) |

#### A.4. Полезные data calls RIPEstat (для прототипа)

| Data call | Что возвращает | Свежесть | Применение |
|---|---|---|---|
| `looking-glass` | По каждому RRC и peer: `as_path`, communities, `next_hop`, `last_updated`; параметр `look_back_limit` (по умолчанию 86 400 с) [V] | Near-real-time [V] | Наблюдаемые AS-пути к префиксу B |
| `bgp-state` | Маршруты ресурса на момент t: `path`, `community`, `source_id=rrc-peerIP` [V] | Последний bview (8 ч) + updates [V] | Состояние «на дату», исторический снимок |
| `routing-history` | Таймлайны origin→prefix, `full_peers_seeing`, `min_peers` (по умолчанию 10), `normalise_visibility`, `include_first_hop` [V] | История | Route Change History, MOAS |
| `asn-neighbours` | Соседи left/right/uncertain, `power`, `v4_peers`; `lod=1` даёт пути [V] | Последний срез или `query_time` | Соседи AS, ориентация (upstream ↔ downstream) |
| `prefix-overview`, `network-info` | Origin, покрывающий префикс, видимость | Текущее | IP→prefix→AS |
| `rpki-validation` | ROV-статус пары (AS, prefix) | Текущее | Признаки hijack, badge |
| `ris-peers`, `rrc-info`, `ris-full-table-threshold` | Peers коллекторов, full-table-пороги [V] | Текущее | Выбор vantage points, оценка видимости |
| `bgp-updates`, `bgp-update-activity` | Updates за окно | История | Детекция изменений |
| `visibility`, `routing-status` | Видимость префикса | Текущее | «Доступность» |
| `atlas-probes` | Probes в ресурсе | Текущее | Поиск probe рядом с A |

> Рекомендация `[E]`: RIPEstat — только для прототипа и fallback. В production собственная копия RIB строится из RIS/RV MRT и RIS Live (коммерция разрешена с атрибуцией). Параллельно запросить у RIPE NCC (`stat@ripe.net`) письменное разрешение на коммерческое использование RIPEstat. Обоснование: страница RIS commercial-use перечисляет RIPEstat как способ доступа к данным RIS, но ToS RIPEstat ст. 3.3 требует письменного разрешения. Противоречие надо снять официально. Ст. 3.3 запрещает и комбинирование данных RIPEstat с другими источниками в коммерческом продукте [V], поэтому агрегирование с BGPKIT/RIS ограничение не снимает: в prod-хранилище не должно быть данных, полученных через RIPEstat, без разрешения. Лимиты (8 одновременных запросов с IP, регистрация при регулярных > 1000 запросов/сутки) — со страницы Data API [V: https://stat.ripe.net/docs/02.data-api/], а не из ToS.

#### A.5. RIPE Atlas: детали, важные для продукта

- **Произвольные цели.** Traceroute к любой публичной цели — да [V].
- **Ограничения** — раздел «Quotas» страницы user-defined measurements [V: https://atlas.ripe.net/docs/getting-started/user-defined-measurements.html]:
  - ≤ 25 периодических и ≤ 25 one-off измерений одного типа к одной цели одновременно (цель может согласиться на большее);
  - ≤ 100 одновременных измерений;
  - ≤ 1000 probes на измерение;
  - ≤ 50 результатов/с на измерение;
  - ≤ 1 000 000 кредитов и ≤ 100 000 результатов в сутки;
  - при превышении квот новое измерение не создаётся; исключения — по запросу на atlas@ripe.net.

  Страница `credits.html` этих чисел не содержит (на неё ссылалась первая версия отчёта). API `/api/v2/credits/` возвращает `max_daily_credits` и `past_day_credits_spent` конкретного аккаунта [V]. Архитектурное правило: квоты не зашивать константами, а читать из API аккаунта и обрабатывать отказ создания измерения (HTTP 4xx) как штатную ветку адаптера.
- **Выбор probes** по `area`, `country`, `asn`, `prefix`, `probes` (ID), `msm` (повтор) [V/Context7]. Поддерживаются параметры `paris` и `protocol` (ICMP, UDP, TCP) [V].
- **Стоимость** [V]:
  - traceroute = 10 × N × (⌊S/1500⌋ + 1) = **30** кредитов за результат по умолчанию;
  - ping = **3**;
  - one-off — **×2**;
  - хост probe получает 15 кредитов в минуту (≈ 21 600 в сутки) [V], anchor — «в 10 раз больше» [V]; ≈ 216 000 в сутки — наш расчёт, числом на странице не указано [E].
- **Покрытие.**
  - 13 421 probes и 974 anchors — на 02.2026 [S]; 183 страны и ~1,5 млрд результатов в сутки — срез одного дня, 1 ноября 2025 г. (на ту же дату 13 248 probes и 920 anchors) [S]. В продуктовых текстах указывать дату.
  - Revtr-исследование: Atlas измеряет из 4 344 AS, где живут 67,1% пользователей Интернета [S]. Значит, для ~⅔ пользователей probe «в той же AS» теоретически существует, но AS-покрытие — лишь ~5–6% от ~75 тыс. AS [E].
- **Коммерческое использование.** ToS v3.5 (действует с 04.11.2025), ст. 4.5: коммерческое использование Atlas Data — только с предварительного разрешения RIPE NCC [V]. Полный список условий default permission не прочитан: страница 404 [S/U]. До коммерческого запуска нужно письменное подтверждение RIPE NCC.
- **Приватность.** По поисковой выдаче default permission требует публичности *всех* измерений организации [S/U]. Тогда любая цель пользователя станет публичной в Atlas. Даже непубличные данные остаются публичными в агрегированном виде и видны хостам задействованных probes (ToS ст. 4.2) [V]. Передаётся Security Engineer.
- **Бесплатные исторические данные.** Built-in traceroute от каждого probe к 13 root-серверам каждые 1 800 с и к `topology4/6` каждые 900 с [V]. Anchoring mesh: ping каждые 240 с, traceroute каждые 900 с [S]. Кредиты списываются за результаты *своих* измерений [V], поэтому чтение чужих публичных результатов, по-видимому, бесплатно [E; явного подтверждения не найдено — U]. Это источник «фоновых» путей и RTT.

#### A.6. Globalping: детали

- **Типы и протоколы.** `ping|traceroute|dns|mtr|http`. Traceroute — ICMP/TCP/UDP, IPv6 пока «experimental» [V].
- **Только публичные цели.** Частные IP и известные вредоносные домены заблокированы [S].
- **Выбор probes:** `magic` (fuzzy: страна, город, `AS123`, `US-NY`, теги `eyeball-network` и `datacenter-network`, облачные регионы) или структурные поля [V]. Можно переиспользовать набор probes предыдущего измерения по его `id` — удобно для повторов и сравнения [V].
- **Лимиты** [V]:
  - создание измерения: 250 (anon) или 500 (auth) тестов в час;
  - 1 probe = 1 тест;
  - `GET` результата — 2 запроса/с на измерение;
  - `GET /v1/limits` показывает остаток.
- **Особенность для архитектуры.** Квота аутентифицированного пользователя — одна на аккаунт NetScope, если вызовы идут с backend. Альтернатива — запуск из браузера пользователя с его анонимной квотой (250/ч на IP). Цена: потеря серверного контроля над злоупотреблениями и зависимость от CORS [U]. Кроме того, ToS §5 запрещает обходить лимиты «additional accounts, IP addresses, probes, or any other means» [V]. Если NetScope оркестрирует браузеры пользователей ради суммарной квоты, это может быть расценено как обход [E]. Правильный путь при росте — credits или договорённость с оператором: ToS §6 прямо предлагает «remove limits or provide custom solutions for legitimate projects» [V]. Вопрос передаётся Security и Backend.
- **Условия использования** (ToS, effective 2026-11-06, Globalping Limited, Англия и Уэльс) [V: `github.com/jsdelivr/globalping/docs/terms/Terms of Use.md`]:
  - §3: Measurement Data (параметры и результаты) **публичны**; доступ есть у любого, кто знает ID измерения; оператор может индексировать и публиковать их. Нельзя передавать в целях и опциях конфиденциальные или лишние персональные данные;
  - §6.8: security-тестирование (сканирование уязвимостей, pentest, поиск чувствительных ресурсов) запрещено; обычная диагностика — connectivity, routing, DNS, TLS, latency — разрешена;
  - §9: запрет коммерческого использования относится только к consumer-использованию «for domestic and private use»; для business-пользователей действуют исключения ответственности, а не запрет;
  - §4: копировать или переиспользовать части сайта и платформы — только с письменного разрешения. Явной лицензии на перераспространение результатов в платном продукте нет [U] — нужно письменное подтверждение.

---

### Часть B. Алгоритмы (12 вопросов раздела 6 ТЗ)

#### B.1. Как получить маршрут между двумя IP-адресами?

**Фундаментальное ограничение.** Traceroute измеряет путь *от точки измерения* до цели. Прямой путь A→B можно измерить только из A или из узла, который маршрутизируется *так же*, как A: та же AS, тот же upstream, тот же регион. Обратный путь B→A — другой путь. По revtr 2.0 (IMC 2022) около **47%** маршрутов асимметричны на уровне AS [S: пересказ авторов в блоге ISOC; выборка — пути между серверами M-Lab и клиентами]; RouteScope на данных 2004 г. (351 traceroute- и 125 BGP-шлюзов) — более 60% AS-путей [V]. Reverse traceroute без кооперации B существует (revtr 2.0, точность AS-уровня ≥ 98,3% [S]), но требует IP Options и спуфинг-способных VP. Как сервис он доступен только внутри M-Lab, поэтому для MVP недоступен [E].

**Иерархия подбора probe к A.** Внутри уровня — ранжирование. Чем выше уровень, тем выше confidence.

| Уровень | Критерий | Confidence «репрезентативности» [E] |
|---|---|---|
| L0 | Probe в том же /24 (IPv4) или /48 (IPv6), что A | 0,95 |
| L1 | Та же origin AS и тот же город (по probe geo) | 0,85 |
| L2 | Та же origin AS, другой город | 0,7 (региональный routing и hot-potato могут различаться) |
| L3 | Sibling AS (as2org) или прямой единственный upstream AS(A) | 0,55 |
| L4 | Тот же город или страна, AS с общим upstream (по as2rel) | 0,4 |
| L5 | Та же страна, любая eyeball-AS | 0,25 |
| — | Нет подходящего probe | Измеренного пути нет |

```pseudo
function select_vantage_points(A_ip, k=3):
    asA   = ip_to_as(A_ip)            # LPM по собственной RIB (RIS/RV), fallback Cymru
    pfxA  = covering_prefix(A_ip)
    geoA  = geolocate(A_ip)           # город и радиус; для eyeball-IP допустим geo-IP DB
    cands = []
    cands += probes(prefix=pfxA)                                    # L0
    cands += probes(asn=asA, city=geoA.city)                        # L1
    cands += probes(asn=asA)                                        # L2
    cands += probes(asn in siblings(asA) ∪ single_upstream(asA))    # L3
    cands += probes(city=geoA.city, asn shares_upstream_with asA)   # L4
    cands += probes(country=geoA.country, tag='eyeball-network')    # L5
    # провайдеры: Globalping (magic "AS123+City") → Atlas (type=asn/prefix)
    rank by (level, probe_stability, last_seen, provider_cost)
    return first k distinct (prefer different probes of one level for robustness)
```

**Протокол измерения.**
1. Paris-traceroute: стабильный flow-id, чтобы не получить ложные связи при per-flow load balancing (Augustin et al., IMC 2006) [S].
2. 2–3 probes одного уровня.
3. Протоколы ICMP и, при наличии порта, TCP/443 (часто проходит фильтры) [E].
4. Результаты нормализуются (B.7) и сохраняются с `source_probe`, `level`, `t`.

**Что показывать без подходящего probe.**
- **Не** рисовать «измеренный» путь.
- Показать:
  1. наблюдаемые BGP-пути *к префиксу B* от ближайших к A vantage points (B.2);
  2. инферированный AS path с низким confidence;
  3. нижнюю границу RTT по расстоянию (B.8);
  4. явный баннер: «Измерение из сети A невозможно: нет probe в AS{asA}. Показан путь из AS{X} (уровень L4)».
- Опция Phase 2: путь B→A, если есть probe рядом с B, — с пометкой «обратное направление, маршрут может отличаться».

#### B.2. Как получить AS path?

Четыре метода — от сильного к слабому. В UI их нельзя смешивать.

**(1) Прямое наблюдение из RIB.** Если в AS(A) есть peer RIS, RV или PCH, его best path к префиксу(B) — это *логический путь, выбранный BGP-спикером AS(A)* [V]. Ограничения:
- это вид одного роутера (одной сессии), а у AS бывают региональные политики;
- только 1,1% AS экспортируют маршруты коллекторам [S];
- на RIS ≈ 320 IPv4 full-table-сессий [E].

**(2) View соседних AS.** Если AS(A) не peer, но её провайдер P — peer, то путь = `AS(A) + path_P(prefix B)` в предположении, что A выбирает P. Это корректно для single-homed A. Для multi-homed A нужно сравнить пути всех провайдеров и выбрать по предпочтению; это уже частичный инференс. Источник соседей — RIPEstat `asn-neighbours` [V] или собственная RIB.

**(3) Инференс по AS relationships (Gao-Rexford).**
- Модель: AS предпочитает customer-маршруты, затем peer, затем provider. Экспортирует customer-маршруты всем, а peer- и provider-маршруты — только customers. Отсюда valley-free: `(c2p)* (p2p)? (p2c)*`.
- Источники relationships:
  - CAIDA serial-1/2 (лицензия под вопросом);
  - BGPKIT as2rel (лицензия данных [U]);
  - собственный инференс по алгоритму AS-Rank.
- Точность inferred relationships: AS-Rank (IMC 2013) — **99,6% c2p** и **98,7% p2p** на валидированных 34,6% из 126 082 связей [V-аннотация]. Данные 2013 г.; валидированная выборка смещена к связям, которые подтвердили операторы. ProbLink (NSDI 2019) снижает ошибку в 1,6× в целом и до 6,1× на «трудных» связях. Валидационные наборы смещены в сторону «лёгких» связей [S].
- Точность инференса **путей** заметно ниже. Все цифры ниже — старые (2003–2006) и иллюстративные. На современном интернете с плоской IXP-топологией и content-сетями точность, вероятно, ниже. **В Confidence Score их не использовать как вероятности.**
  - RouteScope (SIGMETRICS 2005; данные 2003–2004) [V: PDF, аннотация и табл. 8–10; цифры — для собственного алгоритма RouteScope]. Метрики различаются:
    - «Exact match» — единственный выведенный путь равен реальному: 3–35%;
    - «Match» — реальный путь входит в набор равноценных кандидатов: 16–82% по vantage points (tier-1/2/3, табл. 8), 60–70% для BGP-шлюзов (табл. 9);
    - «Match length» при *известном* первом AS-хопе: 48–88% по vantage points, 70–88% для BGP-шлюзов (табл. 10). Отсюда цифра «70–88%» из аннотации.

    Главные источники ошибок — неточные relationships и выбор первого AS-хопа;
  - группа iPlane (OSDI 2006) пишет, что AS path предсказывается точно «for around 70% of the paths». Это пересказ их более ранней работы — Madhyastha et al., «A structural approach to latency prediction», IMC 2006 — а не измерение самой iPlane [S; IMC 2006 не открывался];
  - реальные политики нарушают Gao-Rexford: сиблинги, гибридные отношения, prefix-specific policies, география (Anwar et al., IMC 2015) [S].
- **Следствие для продукта:** инферированный путь показывать как *набор кандидатов* (top-k с весами), а не как единственную линию. Метрика «Match» заметно выше «Exact match».

```pseudo
function infer_as_paths(asA, pfxB, k=5):
    origin = origin_as(pfxB)
    # 1) Наблюдаемые пути от всех peers коллекторов — «якоря»
    observed = rib_paths_to(pfxB)              # {peer_as: [path]}
    if asA in observed: return observed[asA] with type=BGP_OBSERVED_SELF
    # 2) Пути провайдеров A
    for P in providers(asA) ∪ peers(asA):
        if P in observed:
            cand += [asA] + observed[P]        # type=BGP_OBSERVED_NEIGHBOR
    # 3) Gao-Rexford-симуляция на графе as2rel (состояния UP/PEAK/DOWN)
    cand += k_shortest_valley_free(asA, origin, k)  # type=INFERRED
    # Ранжирование: LocalPref(customer>peer>provider) → длина → совпадение
    # суффикса с наблюдаемыми путями → популярность (число peers с тем же суффиксом)
    return rank(cand) with per-path confidence
```

Полезный приём (RouteScope, iPlane) [S]: суффикс пути от «точки слияния» до origin берётся из *наблюдаемых* путей. Инферируется только префикс-часть «A → первая AS, которую видят коллекторы».

**(4) Извлечение из traceroute (IP-to-AS).** LPM каждого хопа по RIB даёт последовательность AS. Схлопнуть повторы, убрать `*` и приватные адреса. Известные ошибки:

| Ошибка | Причина | Коррекция |
|---|---|---|
| IXP-адрес в пути | Интерфейс на IXP LAN принадлежит IXP-префиксу (часто неанонсируемому или анонсируемому IXP-AS) | Сопоставить с ixlan-префиксами PeeringDB/PCH, пометить хоп как IXP. AS = владелец интерфейса из `netixlan` [S] (traIXroute, PAM 2016: ~20% путей Ark пересекают IXP; согласованность IP PeeringDB с BGP — 93,4%) |
| Third-party address | Роутер отвечает адресом другого интерфейса, в том числе адресом соседа на p2p-линке /30–/31; механизм описан в traIXroute и bdrmapIT [S]. Классическая работа Hyun et al. (PAM 2003) по ссылке не проверялась [U] | Эвристики bdrmap/MAP-IT/bdrmapIT: точность владения роутером 91,8–98,8% (IMC 2018) [V-аннотация] |
| Point-to-point адрес соседа | Линк адресуется из пространства одной стороны | Сдвиг границы AS на хоп (bdrmapIT) |
| Сиблинги | Одна организация, несколько ASN | Свернуть по CAIDA as2org или as2org+ (с учётом лицензии) |
| MPLS | Скрытые хопы (invisible tunnels — ~16,5% туннелей по репликации 2025) [S] | Пометка «возможны скрытые хопы» при скачке RTT и TTL-аномалиях |
| Неанонсируемые адреса | Инфраструктура вне BGP | Fallback whois/IRR, иначе `unknown` |

Итог: каждый AS-хоп хранит `method ∈ {BGP_SELF, BGP_NEIGHBOR, INFERRED, TRACEROUTE_MAPPED}` и собственный confidence.

#### B.3. Как визуализировать BGP-маршрут?

**Принцип:** AS — логическая сущность без одной географии. Крупные транзитные AS присутствуют на сотнях площадок.

1. **Основной вид — логический граф.** Узлы — AS, рёбра — отношения (c2p, p2p). Ориентированная цепочка A → … → B с бейджами: тип наблюдения, число peers коллекторов, видевших путь, RPKI-статус origin.
2. **Наложение на карту — только как гипотеза.** Для каждой пары соседних AS (X, Y) в пути:
   - общие IXP: `netixlan(X) ∩ netixlan(Y)`;
   - общие facility: `netfac(X) ∩ netfac(Y)`;
   - кандидатные города — города этих IXP и facility;
   - выбираем кандидатов, минимизирующих суммарную длину пути A→…→B (динамическое программирование по цепочке), с учётом «ближе к A» в начале и «ближе к B» в конце (hot-potato как эвристика [E]).

```pseudo
function geo_hypothesis(as_path, geoA, geoB):
    layers = [ {geoA} ]
    for (X, Y) in pairs(as_path):
        C = cities(common_ixp(X,Y)) ∪ cities(common_fac(X,Y))
        if C empty: C = {centroid_of_presence(X,Y)} with flag LOW
        layers.append(C)
    layers.append({geoB})
    # Viterbi: стоимость = Σ great_circle(c_i, c_{i+1}); штраф за «возвраты»
    best = viterbi(layers, cost=great_circle, penalty=backtrack)
    return best, alternatives(top-3) with per-edge confidence ∝ 1/|C|
```

3. **UI.** Рёбра-гипотезы — пунктиром. В подсказке: «Точка обмена трафиком X↔Y — *вероятно* DE-CIX Frankfurt (общие IXP: 3; выбран по близости к пути)». При отсутствии общих точек — «geo-гипотеза не построена».

Опубликованная база метода: Constrained Facility Search (Giotsas et al., CoNEXT 2015). Метод сужает facility по PeeringDB и alias resolution при помощи targeted traceroute; авторы подтверждают точность через операторов, но цифры в аннотации не приведены [S]. Без traceroute наш вариант слабее, поэтому confidence низкий.

#### B.4. Как определить физическое прохождение трафика?

Только **реконструкция по traceroute**. Без измерения — только «коридор» между гео-гипотезами из B.3.

**Шаг 1 — геолокация каждого хопа.** Каскад методов от сильного к слабому:

| # | Метод | Точность (литература) | Примечания |
|---|---|---|---|
| 1 | **IXP LAN → IXP → город** | Высокая для города IXP [E] | ixlan-префиксы PeeringDB/PCH. Не учитывает remote peering, при RTT-противоречии понижать |
| 2 | **rDNS geohints (Hoiho)** | 94,0% корректной геолокации *хостнеймов с geohint* на 13 суффиксах, операторы которых подтвердили regex; для сравнения DRoP — 56,6%, HLOC — 73,1% (Luckie et al., CoNEXT 2021) [S: аннотация]. Это не доля всех роутеров: из 2,56 млн IPv4-роутеров (08.2020) geohint в имени был лишь у **8,8%** [V: слайды авторов CoNEXT 2021] | Применим к малой доле хопов. Устаревшие PTR, «чужие» имена |
| 3 | **RTT-ограничения (speed of light in fiber)** | Строгое отсечение невозможных мест | d_max ≈ RTT_min/2 × 200 км/мс ≈ **100 км на 1 мс RTT** (2×10⁸ м/с, как в Nautilus [S]) |
| 4 | **RIPE IPmap (latency / single-radius)** | Single-radius: 80,3% city-level на ground truth; покрытие 78,5% из 26 559 core-IP (CCR 2020) [S]; по слайдам RIPE79 медианная ошибка ~6 км и точнее коммерческих БД на core-инфраструктуре [S] | ToS не найдены [U] |
| 5 | **geo-IP БД** (слабый prior) | Для роутеров ненадёжны: NetAcuity ~73% city-level, MaxMind Paid — ~41% покрытия и ~52% точности (Gharaibeh et al., IMC 2017; данные 2017 г.; пересказ APNIC blog, Fig. 5 — в табл. 1 цифры покрытия иные) [S] | Не использовать как единственный источник |

```pseudo
function geolocate_hop(ip, observations):        # observations: [(probe_geo, rtt_min)]
    if ixp := ixlan_lookup(ip):    cand = {ixp.city: 0.9}
    elif h := hoiho(rdns(ip)):     cand = {h.city: 0.8}
    elif m := ipmap_best(ip):      cand = {m.city: m.score_norm*0.8}
    else:                          cand = geoip(ip) scaled by 0.4
    # RTT feasibility: убрать кандидатов, недостижимых со скоростью 200 км/мс
    for (pg, rtt) in observations:
        cand = {c: w for c,w in cand if great_circle(pg, c) <= rtt/2*200 + 50}  # +50 км допуск
    if cand empty: return region_disc(observations)  # пересечение дисков (CBG-подобно), низкий conf
    return argmax(cand), radius_km, conf
```

**Шаг 2 — сегментация.** Пары последовательных геолоцированных хопов (g_i, g_{i+1}) с ΔRTT_min. Отрицательные и «скачущие» ΔRTT — норма: ICMP slow path, асимметричный обратный путь. Используется минимум по нескольким probes и повторам.

**Шаг 3 — кабельные гипотезы.** Для сегмента, пересекающего море (концы на разных массивах суши или great-circle над водой):
- кандидаты — кабели, у которых есть landing points в радиусе R от обоих концов (R = радиус неопределённости + 100 км [E]);
- фильтры:
  - RFS ≤ t;
  - **латентная проверка**: ΔRTT_min ≥ 2·L_cable/200 − ε, иначе кабель физически невозможен;
  - совпадение владельца кабеля с ASN соседних хопов — бонус.
- Скоринг — по образцу Nautilus [S]: S = f × [0,5·(C₁+C₂) + 0,4·(2 − d₁ − d₂) + 0,1·(O₁+O₂)], где:
  - C — согласованность геолокации;
  - d — нормированное расстояние до landing point;
  - O — совпадение владельца;
  - f = 0,5 для «точно подводных» и 0,25 для «возможно подводных».

  Мы добавляем множитель латентной согласованности (0..1) [E].
- Валидация Nautilus [S]:
  - на 328 линках, отобранных targeted traceroute (не независимая выборка всех линков), — top-1 верен в ~77% (252), вторичное совпадение — ~19% (63), нет в списке — ~4% (13);
  - на картах операторов — 31 из 34 (Tata) и 52 из 58 (Vodafone).

**Шаг 4 — наземные сегменты.** Открытых данных о трассах волокна почти нет. Показываем «коридор» (great-circle и буфер = радиус неопределённости) с низким confidence. iGDB (IMC 2022) — open-source пример связывания логического и физического слоёв через дороги и rights-of-way [S]; это вариант для Phase 3.

**Шаг 5 — ранжирование и confidence.** Выдать top-3 кабеля на сегмент с нормированными весами. Confidence пути = агрегирование (Часть C). Длину «физического пути» показывать только как диапазон.

#### B.5. Можно ли связать BGP path с физической инфраструктурой?

**Только гипотетически.** BGP не несёт геоинформации, а AS path ничего не говорит о точке стыка. Механизм связи — трёхступенчатый, на каждом шаге confidence падает:

1. **AS-пара → точки стыка.** Общие IXP и facility (PeeringDB) → кандидатные города (B.3). Плюс BGP communities с geo-семантикой: многие транзитные AS кодируют город или регион входа в communities. Это требует словаря по AS [S, общеизвестная практика; словарь — Phase 2].
2. **Последовательность городов → межгородские переходы.** Если пара городов разделена морем, кандидаты — кабели (B.4, шаг 3), но без ΔRTT. Латентная проверка невозможна, поэтому confidence ниже, чем при traceroute.
3. **Владение.** Если AS-пара (X→Y) — совладельцы или арендаторы кабеля (по данным консорциумов), кабель получает бонус. Это слабый признак: ёмкость продаётся третьим сторонам.

**Правило для UI:** связь «BGP path ↔ кабель» показывается *только* в режиме «Гипотезы инфраструктуры», с confidence ≤ 0,4 [E], и никогда — как атрибут самого BGP-маршрута.

#### B.6. Как определить примерную географию сетевых узлов?

| Объект | Метод | Точность / ошибки |
|---|---|---|
| Роутер (интерфейс) | Каскад B.4: IXP LAN → Hoiho → RTT → IPmap → geo-IP | См. таблицу B.4. Ошибки geo-IP для роутеров велики: они часто дают адрес регистрации AS/RIR, а не место установки. Особенно ненадёжны ARIN-адреса на city-level (Gharaibeh et al., IMC 2017) [S] |
| Роутер (alias set) | Объединить интерфейсы одного роутера (CAIDA ITDK, ~2 раза в год [V]); geo = согласованная по интерфейсам | MIDAR даёт высокий PPV на интернет-масштабе (ToN 2013) [S] |
| AS | **Не точка, а множество присутствий**: facilities и IXP (PeeringDB), гео префиксов, PoP из rDNS | Отображать как набор точек и «облако», а не маркер |
| Probe (Atlas/Globalping) | Заявленная хостом или провайдером локация | Публичная локация может быть округлена [U] |
| Конечный IP (eyeball) | geo-IP БД, город | Для eyeball-адресов geo-IP заметно лучше, чем для роутеров [S] |
| IXP / facility | PeeringDB (адрес, координаты) | Высокая, но данные — самодекларации |

**Важно:** Team Cymru прямо предупреждает, что его country code не годится для геолокации [V].

#### B.7. Как сравнивать несколько маршрутов?

**Нормализованное представление.** Единая модель для measured, BGP, inferred и physical с явным `kind`:

```json
{
  "route_id": "r-01J...",
  "kind": "measured",
  "direction": "forward",
  "src": {"ip": "203.0.113.10", "asn": 64500, "vantage": {"provider": "globalping", "probe_id": "...", "level": "L1"}},
  "dst": {"ip": "198.51.100.7", "prefix": "198.51.100.0/24", "asn": 64511},
  "observed_at": "2026-12-14T10:15:00Z",
  "as_path": [{"asn": 64500, "method": "TRACEROUTE_MAPPED", "conf": 0.9}, {"asn": 3356, "conf": 0.85}, {"asn": 64511, "conf": 0.95}],
  "hops": [
    {"ttl": 3, "ip": "80.81.192.10", "asn": 3356, "ixp_id": 31, "rtt_min_ms": 12.4,
     "geo": {"city_id": "FRA", "lat": 50.11, "lon": 8.68, "radius_km": 25, "method": "IXP_LAN"},
     "alias_router_id": null, "flags": ["ixp"], "conf": 0.86}
  ],
  "segments": [{"from_ttl": 7, "to_ttl": 8, "kind": "submarine_candidate",
                "cables": [{"id": "cable-x", "p": 0.62}, {"id": "cable-y", "p": 0.25}], "conf": 0.45}],
  "metrics": {"as_hops": 3, "ip_hops_responsive": 11, "ip_hops_total": 14, "rtt_min_ms": 41.2,
              "rtt_p50_ms": 43.0, "geo_length_km": [3800, 4300], "c_latency_fiber_ms": 38.3,
              "inflation": 1.08, "stability_30d": 0.92},
  "confidence": {"score": 0.78, "weakest": {"ttl": 9, "score": 0.31}, "coverage": 0.79}
}
```

**Метрики сравнения** (в UI отдельные колонки с пометкой типа):

| Метрика | Определение | Тип |
|---|---|---|
| AS hops | Длина AS path без prepending | logical/measured |
| IP hops | Ответившие и все хопы | measured |
| RTT | min / p50 / p95 / jitter (IQR) из N ≥ 10 [E] | measured |
| Геодлина | Σ great-circle по геолоцированным хопам — **диапазон** | physical (approx) |
| Inflation | RTT_min / RTT_lb (B.8) | derived |
| Стабильность | Доля времени без смены AS path за 30 дней (routing-history, updates) | logical |
| Доступность | Доля успешных traceroute/ping до B (если есть повторные измерения) | measured |
| Общие элементы | См. B.9 | все |

**Меры сходства** (между маршрутами R1 и R2 на уровне L ∈ {AS, IXP, city, cable, router}):

- **Jaccard**: J = |S1 ∩ S2| / |S1 ∪ S2| — порядок не важен. Подходит для вопроса «через какие сети и точки».
- **LCS-similarity**: |LCS(P1, P2)| / max(|P1|, |P2|) — учитывает порядок и общие участки.
- **Нормированный edit distance**: 1 − Lev(P1, P2) / max(|P1|, |P2|) — «насколько надо переписать путь». Веса операций можно учитывать по confidence элемента.
- **Сводный индекс**: Sim = Σ_L w_L · Sim_L, где w_AS = 0,4, w_city = 0,3, w_IXP = 0,2, w_cable = 0,1 [E]. При этом показывать разложение по уровням, а не только одно число.

Для вопроса «где расходятся» берутся первая и последняя общая точка (LCP/LCS-выравнивание) → «участок общего пути» и «точка расхождения».

#### B.8. Как рассчитывать задержку?

1. **RTT.** RTT_min = min из N проб (N ≥ 3 по умолчанию у Atlas и Globalping; для сравнения рекомендуется 10–16 [E]). Минимум отсекает очереди и показывает «пропагационную» компоненту. Медиана — типичный опыт. Jitter — IQR.
2. **Per-hop RTT в traceroute не аддитивны.** Хоп отвечает ICMP через slow path, обратный путь от хопа может отличаться, бывают отрицательные Δ. Используем только min по повторам и как ограничение, не как точное значение [E].
3. **One-way delay** без синхронизированных часов на обоих концах (OWAMP/TWAMP, GPS/PTP) измерить нельзя. Делить RTT на 2 — допущение, неверное при асимметрии. В UI показывать «≈ RTT/2 (допущение симметрии)» только по запросу [E].
4. **Нижняя граница по расстоянию:** RTT_lb = 2·d_gc / v. Для v = 200 км/мс (волокно ≈ 2/3 c) [S]:

   | Пара | d_gc | RTT_lb (волокно) | RTT_lb (вакуум, c-latency) |
   |---|---|---|---|
   | Ханты-Мансийск – Москва | 1 899 км | 19,0 мс | 12,7 мс |
   | Ханты-Мансийск – Франкфурт | 3 826 км | 38,3 мс | 25,5 мс |
   | Москва – Франкфурт | 2 021 км | 20,2 мс | 13,5 мс |
   | Амстердам – Нью-Йорк | 5 863 км | 58,6 мс | 39,1 мс |
   | Франкфурт – Сингапур | 10 258 км | 102,6 мс | 68,4 мс |

   [E: haversine, R = 6 371 км.]
5. **Path inflation** = RTT_min / RTT_lb(вакуум). По Bozkurt et al. (PAM 2017) минимальный ping медианно более чем в 3× выше c-latency [S]; HTML-fetch — ~37× [S]. В UI: inflation > 2,5 (относительно волокна) → подсказка «маршрут значительно длиннее прямого — возможен обход (tromboning)».
6. **Latency для инферированных путей** не измерена: показываем RTT_lb по гео-гипотезе. Phase 2 — эмпирическая оценка по историческим Atlas-измерениям между теми же парами (город/AS, город/AS) с интервалом [E].

#### B.9. Как определить общие узлы двух маршрутов?

| Уровень | Как определяется равенство | Confidence совпадения |
|---|---|---|
| **AS** | Равенство ASN после удаления prepending; опционально свёртка сиблингов (as2org) | min(conf₁, conf₂) |
| **IP-интерфейс** | Равенство IP | min(conf) |
| **Роутер** | Alias resolution: интерфейсы в одном ITDK-узле (MIDAR/Speedtrap, офлайн) [V]. On-demand MIDAR в MVP — нет | 0,8 × min(conf) [E] |
| **IXP** | Хопы из одного ixlan-префикса или одного IXP | min(conf) |
| **Facility** | Пересечение facility-гипотез (B.3, CFS) | Произведение вероятностей [E] |
| **Город/метро** | Совпадение `city_id` или пересечение кругов неопределённости (метро-кластер 50 км [E]) | f(радиусов) |
| **Кабель** | P(общий) = Σ_c p₁(c)·p₂(c), независимость — допущение [E] | = P |

```pseudo
function common_elements(R1, R2):
    out = {}
    for L in [AS, ROUTER, IP, IXP, FACILITY, CITY, CABLE]:
        S1, S2 = elements(R1, L), elements(R2, L)    # с confidence
        out[L] = [(e, combine(S1[e], S2[e])) for e in S1 ∩ S2]
    out.shared_segments = lcs_segments(R1.as_path, R2.as_path)
    return out
```

#### B.10. Как обнаружить изменения маршрута?

**Control plane (BGP).**

```pseudo
on RIS_Live UPDATE (peer, prefix, as_path, communities) where prefix ∈ watched:
    prev = state[(peer, prefix)]
    state[(peer, prefix)] = as_path
    if prev and prev != as_path:
        emit PATH_CHANGE(peer, prefix, prev, as_path, diff = lcs_diff(prev, as_path))
    if origin(as_path) ∉ known_origins(prefix):               emit ORIGIN_CHANGE / MOAS  (hijack?)
    if more_specific(prefix) of watched appears with new origin: emit SUBPREFIX            (hijack?)
    if rov(prefix, origin) == INVALID:                         emit RPKI_INVALID
    if has_valley(as_path, as2rel) or aspa_invalid(as_path):   emit LEAK_SUSPECT        (provider→customer→provider)
on WITHDRAW / RIS_PEER_STATE down: обновить видимость; падение visibility > X% за Δt → VISIBILITY_DROP
```

- История — RIPEstat `routing-history` (таймлайны origin) и `bgp-updates` [V] или собственный архив updates.
- Индикаторы hijack и leak соответствуют практике BGPalerter (RIS Live, BSD-3 [S]), ARTEMIS [S] и Cloudflare Radar. У Radar leak-детекция — тип provider-customer-provider, у hijack — скоринг 1–10 по «тегам» доказательств [V].
- ASPA — пока Internet-Draft, а не RFC. На 2026-12-14 по datatracker: `draft-ietf-sidrops-aspa-verification-33` от 2026-12-06; состояние IESG — «IESG Evaluation», цель — Proposed Standard; документ стоит на телеконференции IESG 2026-12-17 и имеет DISCUSS [V]. Публикация RFC возможна в ближайшие месяцы. Поддерживать опционально, номер ревизии сверять перед реализацией.
- Шумоподавление:
  - `min_peers` (как в routing-history: 10 [V]);
  - дебаунс 2–5 мин [E];
  - игнорировать изменения только в communities.

**Data plane.**
- Периодический traceroute по сохранённым маршрутам (Phase 2). Сравнение с прошлым по Sim (B.7). Порог изменения: Sim_AS < 1 или Sim_city < 0,8 [E].
- Изменения задержки: сравнение распределений RTT с доверительными интервалами по методу Fontugne et al. (IMC 2017, delay/forwarding anomalies по Atlas) [S]. Альтернатива — данные IHR [S].
- Бесплатный фон: built-in и anchoring-измерения Atlas к фиксированным целям [V/S].

#### B.11. Как определить потенциальные точки отказа?

**Граф зависимостей маршрута** — мультиуровневый: AS → (AS-AS связи) → IXP/facility (гипотезы) → город → кабель (гипотезы). У каждого ребра есть confidence.

| Метод | Что даёт | Сложность | Оговорка |
|---|---|---|---|
| **Удаление узла или ребра** + пересчёт valley-free достижимости A→B | «Связность сохранится / потеряется / уйдёт через X» | O(V+E) на сценарий в state-graph | Недостающие рёбра ведут к ложным «отказам» |
| **Точки сочленения** (articulation points) на подграфе valley-free путей A→B | Единичные точки отказа | O(V+E) (Tarjan) | Как выше |
| **k-связность** (Menger: число вершинно-непересекающихся путей = min vertex cut) | «Сколько независимых путей» | Max-flow O(V·E²) | Valley-free ограничение не сводится к обычному max-flow. Аппроксимация: max-flow на расширенном графе состояний (UP/PEAK/DOWN) с расщеплением вершин [E] |
| **Betweenness centrality** (Brandes, O(V·E)) | Глобально «важные» AS и IXP | ~80 тыс. AS — минуты офлайн [E] | Кратчайшие ≠ политические пути |
| **AS hegemony** (IHR [S: слайды IHR]; статья Fontugne et al., PAM 2018 не проверена [U]) | Доля путей к AS, проходящих через транзит, по наблюдаемым BGP-путям | Готовые данные | Лицензия [U] |
| **Кабельный what-if** | Маршруты, чьи сегменты имеют p(cable) > θ | — | Только гипотезы |

**Обязательная оговорка о неполноте:**
- один снимок публичных BGP-данных пропускает **10–20%** связей Tier-1/2 AS и **85% и более** связей крупных контент-сетей; из peer-связей контент-сетей — **до 90%** (Oliveira et al., ToN 2010, §I; данные 2007–2008) [V]. Многолетняя история updates открывает все связи Tier-1 и почти все c2p-связи; хронически невидимы peer-связи [V];
- на одном крупном IXP peering-связей больше, чем было известно для всего Интернета (Ager et al., SIGCOMM 2012) [S];
- маршруты коллекторам отдают лишь **1,1%** AS [S].

Следствие: результат «нет альтернатив» означает «не видно альтернатив». Peering-рёбра, которых нет в данных, *увеличивают* реальную устойчивость. Наш анализ — пессимистичная оценка. В UI это показывается всегда.

#### B.12. Как визуализировать альтернативные пути?

1. **Наблюдаемые альтернативы** (сильнее всего):
   - все *разные* AS-пути к префиксу(B), видимые разными peers коллекторов, особенно peers в провайдерах A и её соседях;
   - traceroute с нескольких probes одного уровня (L1–L3);
   - исторические пути (routing-history и updates за 30 дней) — «маршрут, который использовался ранее».
2. **Инферированные альтернативы**: k кратчайших valley-free путей (Yen) на расширенном графе состояний с учётом LocalPref. Подпись: «политически допустимые пути, *не* выбранные BGP».

```pseudo
function k_shortest_valley_free(src, dst, k):
    # Состояния: (AS, phase), phase ∈ {UP, PEAK, DOWN}
    # Переходы: UP --c2p--> UP; UP --p2p--> PEAK; UP|PEAK --p2c--> DOWN; DOWN --p2c--> DOWN
    G' = expand(as2rel)
    cost(edge) = 1 + λ·pref_penalty(edge)    # customer < peer < provider с точки зрения src
    return Yen(G', (src, UP), {(dst, *)}, k)   # O(k·V·(E + V log V))
```

3. **What-if:** «если AS X или кабель Y недоступны» — удалить элемент и пересчитать (1) из наблюдаемых путей, которые его не содержат, затем (2) инференсом.
4. **UI:**
   - основной путь — сплошная линия;
   - наблюдаемые альтернативы — тонкие линии с прозрачностью ∝ числу peers, видевших путь;
   - инферированные — пунктир;
   - список альтернатив с метриками (AS hops, RTT_lb, Sim с основным).
   - Лимит — до 5 одновременно [E], ради читаемости и производительности.

#### Сводная схема (Network Routing Flow)

```mermaid
flowchart TD
    Q[Запрос: A, B] --> R1[IP→prefix→AS по собственной RIB]
    R1 --> BGP[Наблюдаемые AS-пути к pfx B из RIB/RIS Live]
    R1 --> VP{Есть probe L0–L3 рядом с A?}
    VP -- да --> TR[On-demand traceroute: Globalping → Atlas]
    TR --> MAP[IP-to-AS + IXP + alias + geo каскад]
    MAP --> PHY[Кабельные/коридорные гипотезы]
    VP -- нет --> INF[Инференс AS path: neighbor view → valley-free]
    BGP --> INF
    INF --> GEOH[Geo-гипотезы по общим IXP/facility]
    MAP --> NORM[Нормализованный Route + метрики]
    PHY --> NORM
    GEOH --> NORM
    NORM --> CONF[Confidence Score]
    CONF --> UI[Слои: measured / BGP / inferred / physical]
```

---

### Часть C. Модель Confidence Score

**Назначение:** количественно и объяснимо показать, насколько элементу (хоп, AS-ребро, геоточка, кабельный сегмент) и маршруту в целом можно доверять. В MVP это **score ∈ [0, 1], не вероятность**. Калибровка — в Phase 2.

**Факторы элемента e.**

| Фактор | Обозн. | Значения (стартовые, [E]) |
|---|---|---|
| Тип наблюдения | B | MEASURED_HOP 0,95; BGP_SELF 0,90; BGP_NEIGHBOR 0,70; TRACEROUTE_MAPPED AS 0,85; INFERRED_PATH 0,45 (×1,0/0,8/0,6 для ранга 1/2/3); GEO_HYPOTHESIS 0,35; CABLE_CANDIDATE = p(cable)·0,8 |
| Свежесть | F | F = max(F_min, 2^(−age/T½)). T½: BGP 6 ч; traceroute 24 ч; AS-rel 30 сут; geo 90 сут; кабели 180 сут; F_min = 0,3 |
| Согласованность источников | A | Beta-среднее: A = (1 + n_agree) / (2 + n_agree + n_disagree). Например, 3 из 3 источников согласны → 0,8; 1 из 2 → 0,5 |
| Точность геолокации | G | G = 1 / (1 + r/r₀), r — радиус неопределённости, r₀ = 50 км. IXP-город (r ≈ 25) → 0,67; страна (r ≈ 500) → 0,09. Для элементов без гео — 1 |
| Неоднозначность IP-to-AS | M | Уникальный origin — 1,0; MOAS — 0,7; IXP LAN — 0,75 (после коррекции по netixlan — 0,9); подозрение на third-party — 0,6; неанонсируемый — 0,5; приватный или `*` — n/a |

**Формула элемента** — взвешенное геометрическое среднее. Произведение слишком сильно штрафует за накопление умеренных факторов, а log-линейная форма остаётся объяснимой:

```
c_e = exp( w_B·ln B + w_F·ln F + w_A·ln A + w_G·ln G + w_M·ln M ) ,   Σw = 1
стартовые веса [E]: w_B = 0.35, w_F = 0.15, w_A = 0.20, w_G = 0.15, w_M = 0.15
потолок по типу [E]: для INFERRED_PATH, GEO_HYPOTHESIS, CABLE_CANDIDATE   c_e = min(c_e, B)
```

**Потолок по типу** (добавлен при ревизии) [E]. Геометрическое среднее сглаживает слабый B. Пример: инферированный путь с F = 1, A = 0,5, G = 1, M = 1 без потолка получает c_e ≈ 0,66, то есть Medium. Это противоречит литературе: точное совпадение единственного выведенного пути у RouteScope — 3–35% (B.2). Потолок гарантирует, что инферированные элементы и гипотезы никогда не поднимаются выше Low.

**Литературные цифры точности не являются вероятностями.** Значения «70–88%» (RouteScope), «~70%» (iPlane/IMC 2006), «94,0%» (Hoiho), «~77%» (Nautilus) получены в старых и смещённых выборках на других метриках. Они задают только порядок стартовых значений B [E]. Настоящая калибровка — по собственному ground truth в Phase 2.

**Агрегирование по маршруту.**
- `score` = взвешенное геометрическое среднее c_e по элементам, вес — «важность» элемента (AS-хоп > IP-хоп > геоточка) [E].
- `weakest` = min c_e и его позиция. Показывать всегда: цепь рвётся в слабом звене.
- `coverage` = доля хопов с определёнными AS и гео (ответившие и сопоставленные / все TTL).
- Уровень маршрута = понижение по слабейшему звену: если `weakest < 0,2`, итоговый уровень не выше Medium.

**Шкала и UI.**

| Уровень | Диапазон | Отображение линии | Подпись |
|---|---|---|---|
| High | ≥ 0,80 | Сплошная, насыщенная | «Измерено» / «Видно в BGP» |
| Medium | 0,50–0,79 | Сплошная, полупрозрачная | «Наблюдалось частично» |
| Low | 0,20–0,49 | Пунктир | «Инферировано» |
| Speculative | < 0,20 | Точечный пунктир или коридор-буфер | «Гипотеза» (скрыто по умолчанию) |

- Тип маршрута кодируется **стилем линии**, confidence — **прозрачностью**. Цвет оставлен пользователю (ТЗ C: «изменять цвет»).
- Геоточки — круги радиуса r. Кабельные гипотезы — несколько полупрозрачных линий с весами p.
- Tooltip «Почему такой score»: разложение по факторам, источники, возраст, число согласующихся источников.
- Фильтр «скрыть ниже порога» (по умолчанию 0,2).

**Калибровка (Phase 2).** Ground truth:
1. пары «инферированный AS path vs traceroute из той же AS» по Atlas built-in;
2. probes с известной локацией как цели для проверки геолокации;
3. операторские подтверждения.

Метод — isotonic regression от score к частоте корректности. Цель [E]: ECE < 0,05.

---

### Часть D. Реализуемость функций MVP на открытых данных и цена

**Модель стоимости on-demand измерений** [E]. Допущения:
- запрос маршрута = 3 probes рядом с A (traceroute);
- опционально 3 probes рядом с B для обратного направления;
- без кэша.

| Провайдер | Цена теста | 1 запрос (3 теста) | 1 запрос (6 тестов) | Бесплатный потолок в сутки | Потолок запросов в сутки (3 / 6 тестов) |
|---|---|---|---|---|---|
| Globalping (auth) | 0 в пределах 500/ч; сверх — 1 credit ≈ $0,00025 при $1 = 4 000 credits [V] | 0 (или ≈ $0,00075) | 0 (или ≈ $0,0015) | 12 000 тестов | 4 000 / 2 000 + докупка кредитов |
| RIPE Atlas one-off traceroute | 60 кредитов [V] | 180 | 360 | До 1 000 000 кредитов (квота UDM [V: user-defined-measurements.html]); фактический лимит — `max_daily_credits` аккаунта [V] | 5 555 / 2 777 (при квоте 1 млн) |
| Заработок Atlas | probe = 21 600 кредитов/сутки [V]; anchor ≈ 216 000 («в 10 раз больше» [V], число — расчёт [E]) | — | — | — | 1 probe ≈ 120 запросов/сутки (3 теста); 1 anchor ≈ 1 200 |

Пример [E]: 500 запросов/сутки × 6 тестов = 3 000 тестов. Globalping укладывается в бесплатную квоту (25% от 12 000). При росте: каждый собственный онлайн-probe даёт +150 тестов/сутки; пожертвования дают 4 000 credits за $1 плюс накопительный бонус 5% за каждые $100 за 12 месяцев, кап 1 500% [V: globalping.io/credits]. На Atlas это 180 000 кредитов/сутки, то есть ≈ 9 probes или ≈ 1 anchor. Кэширование: дедуп по (probe-уровень, AS источника, /24 цели) с TTL 15–60 мин [E]. Даже 30–50% попаданий в кэш снижают стоимость пропорционально [E].

| Функция | Данные | MVP? | Цена | Комментарий |
|---|---|---|---|---|
| Поиск AS, IP, префикса; карточка AS | Собственная RIB (RIS/RV MRT), PeeringDB, as2org, RPKI | **Да** | Инфраструктура инжеста (~ГБ/сутки [E]) | Атрибуция RIS и RV обязательна |
| Наблюдаемые AS-пути к префиксу B | RIB и RIS Live | **Да** | ~0 | High confidence; для AS(A) как peer — «путь из A» |
| Инферированный AS path A→B | as2rel + наблюдаемые суффиксы | **Да** (с confidence) | ~0 | Нужна лицензионно чистая as2rel: собственный инференс или BGPKIT (уточнить) |
| Traceroute с probe рядом с A | Globalping (основной), Atlas (fallback после письменного разрешения RIPE NCC) | **Да** | 0 – $ (см. выше) | Квоты на пользователя — Security. Результаты публичны у обоих провайдеров: Globalping — всегда (ToS §3), Atlas — по условию default permission |
| Геолокация хопов с радиусом | PeeringDB ixlan, Hoiho, RTT, IPmap | **Да (частично)** | ~0 | Проверить ToS IPmap и Hoiho |
| Сравнение маршрутов (метрики, Jaccard, LCS, общие узлы AS/IXP/город) | Нормализованная модель | **Да** | CPU | Router-level alias — только через ITDK (лицензия CAIDA) |
| RTT и нижняя граница | Измерения + геометрия | **Да** | 0 | Для инферированных путей — только RTT_lb |
| Geo-гипотезы BGP-пути (общие IXP/facility) | PeeringDB | **Да** (как опция, Low) | 0 | Маркировка «гипотеза» |
| Кабельные гипотезы для measured-пути | Кабельный датасет + landing points | Phase 1.5–2 | Зависит от лицензии кабельных данных | Зона infra-researcher и geospatial |
| История изменений BGP | RIS Live + архив updates или RIPEstat routing-history | Phase 2 (MVP-lite через routing-history по запросу) | Хранилище updates | Разрешение на RIPEstat в prod |
| Hijack/leak-индикаторы | RIS Live, RPKI, as2rel, IRR | Phase 2 | Низкая | Radar — только как внутренний бенчмарк (NC) |
| Периодический traceroute и data-plane история | Atlas periodic или Globalping scheduled [U] | Phase 2 | Кредиты: 1 маршрут × 3 probes × 48 в сутки × 30 = 129 600 кредитов/мес на Atlas (periodic, 30 за результат) [E] | Только для сохранённых маршрутов |
| k альтернатив (инферированных) | as2rel | Phase 2 | CPU | Подпись «не выбраны BGP» |
| Failure impact / what-if, k-связность, betweenness | Полный AS-граф + гипотезы | Phase 3 | CPU и память | Обязательная оговорка о невидимых рёбрах |
| Reverse path без probe у B | revtr 2.0 | Нет | — | Доступен только в M-Lab |

---

## 4. Рекомендации

| # | Тема | Рекомендация | Обоснование | Отвергнутые альтернативы | Уверенность |
|---|---|---|---|---|---|
| R1 | Модель домена | Три разных типа маршрута (`measured`, `bgp_observed`, `inferred`) плюс `physical_hypothesis` как отдельные сущности с полем `method`. Никаких «гибридных» линий без пометки | Требование ТЗ; источники различаются по природе и точности | Единый `Route` без типа — смешение слоёв | high |
| R2 | BGP-данные в prod | Собственная RIB из RIS и RouteViews MRT плюс RIS Live (инжест через BGPKIT parser/broker; BGPStream — запасной). Два независимых источника (RIS и RV) и локальный архив MRT — страховка от отзыва одного из разрешений. Атрибуция RIS и RV — обязательный элемент UI, отчётов и экспорта | Коммерция разрешена с атрибуцией, но разрешения отзывные [V]; задержка ≤ 5–15 мин; независимость от RIPEstat | RIPEstat как основной backend (ToS ст. 3.3); bgp.tools/HE (лимиты, ToS) | high |
| R3 | RIPEstat | Использовать для прототипа и fallback; запросить письменное разрешение; передавать `sourceapp`. Без разрешения данные RIPEstat не попадают в prod-хранилище и не комбинируются с другими источниками | Богатые data calls, но коммерция, в том числе в комбинации с другими данными, — только письменно [V] | Полный отказ — теряем быстрый старт | medium |
| R4 | On-demand traceroute | Globalping — основной (auth-аккаунт, credits при росте, при необходимости — договорённость об увеличении лимитов). RIPE Atlas — fallback и для редких AS, в коммерческом prod только после письменного разрешения RIPE NCC. Оба — через единый адаптер `MeasurementProvider`, который читает квоты из API провайдера (`/v1/limits`, `max_daily_credits`), а не из констант. До запуска — письменное подтверждение от Globalping о показе результатов в платном продукте | Globalping бесплатен до 12 тыс. тестов/сутки [V], коммерция для business-пользователей не запрещена [V]. Atlas шире по probes, но кредиты и предварительное разрешение [V]. У обоих результаты публичны → фильтр целей (Security) | Собственная сеть probes (дорого, Phase 3); NLNOG RING (не для продукта); измерения из браузеров пользователей ради суммарной квоты (риск нарушения ToS §5 Globalping) | high (технически); medium (лицензионно — до получения подтверждений) |
| R5 | Подбор probe | Иерархия L0–L5 (B.1) с явным уровнем в UI; без probe — не показывать «измеренный» путь | Фундаментальное ограничение traceroute | Probe «где угодно» (вводит в заблуждение) | high |
| R6 | AS path | Порядок: BGP_SELF → BGP_NEIGHBOR → inferred (valley-free с наблюдаемыми суффиксами) → traceroute-mapped как валидация. Инферированный путь — как набор top-k кандидатов с потолком confidence Low | Опубликованная точность инференса путей низкая и старая: точное совпадение 3–35%, попадание в набор кандидатов 16–82% (RouteScope, данные 2003–2004) [V]. Отсюда приоритет наблюдаемых путей | Чистая Gao-Rexford-симуляция (ниже точность); показ одного инферированного пути как «маршрута» | high |
| R7 | AS relationships | Собственный инференс по алгоритму AS-Rank на своих RIB (лицензионно чисто) плюс сравнение с CAIDA и BGPKIT для QA | CAIDA AUA не даёт коммерцию явно [V]; лицензия BGPKIT as2rel не указана [U] | Прямое использование CAIDA в prod без разрешения | medium |
| R8 | Геолокация хопов | Каскад IXP LAN → Hoiho → RTT feasibility → IPmap → geo-IP (prior). Всегда хранить радиус и метод | Наилучшая опубликованная точность для инфраструктуры [S]; geo-IP для роутеров ненадёжен [S] | Только MaxMind/GeoLite | high |
| R9 | Физический путь | Только для measured-путей; top-3 кабеля со скорингом в стиле Nautilus плюс латентная проверка; наземные — коридор | Nautilus top-1 ≈ 77% [S]; без traceroute — гипотезы слишком слабые | «Рисовать кабель» по BGP-пути | high |
| R10 | Confidence | Формула Части C плюс потолок по типу для инферированных элементов и гипотез; показывать score, weakest и coverage; литературные цифры не использовать как вероятности; калибровка в Phase 2 | Объяснимость и честность; без потолка геометрическое среднее поднимает инференс до Medium | Бинарный флаг «точно / неточно»; ML-модель в MVP | medium |
| R11 | Сравнение маршрутов | Нормализованная модель B.7; Jaccard (наборы) + LCS (порядок) по уровням AS, IXP, город; сводный индекс с разложением | Простые, объяснимые, быстрые меры | Графовые ядра, embeddings (избыточно для MVP) | high |
| R12 | Latency | RTT min, p50, IQR из N ≥ 10; RTT_lb и inflation; без one-way | Физические ограничения | Показ «one-way» как RTT/2 без оговорки | high |
| R13 | Изменения | Phase 2: RIS Live-детектор (path/origin/sub-prefix/RPKI/valley) с дебаунсом; data plane — только для сохранённых маршрутов | Стоимость периодических измерений | Периодические traceroute для всех запросов | medium |
| R14 | Failure analysis | Phase 3; на state-graph valley-free; всегда показывать «нижняя граница связности»; строить граф по многолетней истории updates, а не по одному снимку | Неполнота AS-графа по одному снимку — от 10–20% (Tier-1/2) до ≥ 85% (контент-сети); история закрывает Tier-1 и c2p, но не peer-связи [V, ToN 2010] | Выдача «единственной точки отказа» без оговорок | high |

---

## 5. Риски и ограничения

1. **Лицензионные.**
   - RIPEstat: письменное разрешение, в том числе на комбинирование с другими источниками [V].
   - RIPE Atlas: предварительное разрешение по ToS v3.5 ст. 4.5 [V]; условия default permission не подтверждены [S/U].
   - CAIDA (AUA), Cloudflare Radar. Radar API — CC BY-NC 4.0, отдельного коммерческого условия на странице нет; для платного продукта — договор с Cloudflare или отказ от источника [V].
   - Globalping: коммерция для business-пользователей не запрещена [V], но явной лицензии на перераспространение результатов нет [U]; ToS меняются «from time to time», пользователю предлагается проверять их при каждом использовании (§11) [V].
   - Атрибуция RIS и RouteViews обязательна: RIS — лого RIPE NCC, ссылка на ripe.net/ris, boilerplate; RouteViews — лого, строка «This [Product/Report] utilizes data provided by RouteViews», boilerplate, упоминание CC BY 4.0 [V]. Это требование к дизайну: экран «Источники», отчёты, экспорт.
   - Разрешения RIS и RouteViews **отзывные**: при нарушении атрибуции или злоупотреблении. RIS — «at any time», в том числе для всех сразу, если RIPE NCC прекратит default permission [V]. Митигирование — два независимых BGP-источника и локальный архив MRT (R2).
2. **Приватность.** Цели и результаты измерений публичны у Globalping всегда (ToS §3) [V] и у Atlas по условию default permission [S/U]. Непубличные данные Atlas всё равно видны хостам probes и публичны в агрегированном виде (ToS ст. 4.2) [V]. Traceroute к пользовательским IP — это персональные данные и потенциальная разведка. Нужны политика, предупреждение пользователю и фильтры целей (Security).
3. **Злоупотребления.** Платформа может стать прокси для сканирования через Globalping/Atlas. Globalping прямо запрещает security-тестирование через свою сеть (ToS §6.8) [V]; нарушение пользователем NetScope ударит по аккаунту NetScope. Нужны квоты на пользователя, запрет приватных и bogon-целей, дедуп, лимит одновременных измерений к одной цели. У Atlas квота — 25 periodic + 25 one-off одного типа к одной цели [V: user-defined-measurements.html, Quotas].
4. **Покрытие vantage points.** Atlas покрывает ~4,3 тыс. AS (~67% пользователей) [S], Globalping — ~1,6 тыс. ASN (счётчик сайта на 2026-12-14) [V]. Для значительной доли запросов будет только L4–L5 или вообще ничего.
5. **Точность инференса.** AS path: точное совпадение 3–35%, попадание в набор кандидатов 16–82% (RouteScope, данные 2003–2004) [V]; современная точность не измерена. Geo-гипотезы BGP — без опубликованной точности (только CFS с traceroute) [S]. Кабели: top-1 ~77% на 328 отобранных линках при наличии traceroute [S], без него — не определено.
6. **Артефакты traceroute.** Load balancing (нужен Paris), MPLS-невидимость (~16,5% туннелей [S]), third-party адреса, ICMP rate limiting, фильтрация. Хопы `*`.
7. **Неполнота AS-графа** искажает failure analysis и альтернативы в пессимистичную сторону [S].
8. **Операционные.**
   - RIS Live без SLA. Сейчас аутентификация не нужна, но манифест прямо предупреждает: «This may change at a later stage» [V]. Митигирование: всегда передавать параметр `client=` с идентификатором NetScope, а в конфигурации инжестора заранее предусмотреть поле для токена или ключа.
   - Квоты Globalping «subject to change» [S]; ToS §5 ссылается на «текущие лимиты, опубликованные на сайте» [V] — адаптер читает `GET /v1/limits`.
   - Квоты Atlas персональны и меняются: адаптер читает `max_daily_credits` и обрабатывает отказ создания измерения [V].
   - Объём RIB и updates (RouteViews: 67 ТБ архива [S]) — для истории нужна выборочная политика хранения (Data Engineer).
9. **Время ответа.** One-off Atlas — 8–10 с и больше; Globalping — до ~40 с с timeout. В UI нужен асинхронный UX с прогрессом. У Globalping есть `inProgressUpdates` [V].
10. **Устаревание данных** PeeringDB (самодекларации) и кабельных каталогов — геогипотезы могут ссылаться на закрытые площадки.

---

## 6. Открытые вопросы и зависимости

| Кому | Вопрос |
|---|---|
| Principal Architect | Принять ли разделение `measured / bgp_observed / inferred / physical_hypothesis` как ядро доменной модели? Какой путь отчёта считать каноническим: ролевой файл (`routing-engineer.md`) или задание (`routing.md`)? |
| Product Analyst | Приемлем ли UX «нет probe рядом с A → нет измеренного пути» для MVP? Нужна ли функция «путь от меня» (измерение из браузера или probe пользователя)? Приемлемо ли предупреждение «цель измерения станет публичной» (Globalping ToS §3)? |
| Security Engineer | Публичность целей и результатов в Globalping (всегда, ToS §3) и RIPE Atlas; квоты на пользователя и анти-скан для traceroute (Globalping ToS §6.8 запрещает security-тестирование); запуск Globalping из браузера (anon-квота пользователя) против backend-аккаунта с учётом запрета обхода лимитов (ToS §5) |
| Infra Researcher | Лицензия кабельных данных (landing points, RFS, владельцы) для коммерции; условия PeeringDB для коммерческого показа; PCH-лицензия |
| Data Engineer | Хранение RIB-снимков и updates: какой горизонт истории в MVP и Phase 2; дедуп и компрессия; оценка скорости RIS Live firehose стендом |
| Backend Architect | Асинхронный конвейер измерений (провайдеры, ретраи, кэш по ключу (AS источника, /24 цели, TTL)); адаптер `MeasurementProvider` |
| Geospatial Engineer | Метро-кластеризация городов (радиус 50 км?), хранение радиусов неопределённости, буферы-коридоры |
| Frontend Architect | Визуальный язык: стиль линии = тип, прозрачность = confidence; лимит одновременно видимых альтернатив (≤ 5); инферированный путь как набор кандидатов; обязательный блок атрибуции RIS (лого RIPE NCC, ссылка, boilerplate) и RouteViews (лого, строка «utilizes data provided by RouteViews», CC BY 4.0) в UI, отчётах и экспорте |
| Performance Engineer | Вычисление betweenness и k-shortest valley-free на ~80 тыс. AS: офлайн-пакеты или on-demand |
| Fact-checker | Проверено при ревизии: ToS Globalping, квоты Atlas, RouteScope, ToN 2010. Остаётся: условия default permission Atlas (страница 404), лицензии IPmap, Hoiho, IHR, IODA, Team Cymru; IMC 2006 (Madhyastha et al.) и SIGMETRICS 2008 (PDF 403) |
| Юрист / владелец продукта | Письма в RIPE NCC (RIPEstat — включая комбинирование; Atlas — ст. 4.5 и актуальные условия default permission), Globalping Limited (legal@globalping.io: показ результатов в платном продукте, увеличение лимитов), CAIDA (AUA), bgp.tools (платный API) |

---

## 7. Источники

**Официальные (первичные)**

- RIPE RIS MRT: https://ris.ripe.net/docs/mrt/
- RIS route collectors: https://ris.ripe.net/docs/route-collectors/
- RIS Live manual: https://ris-live.ripe.net/manual/
- RIS commercial use: https://ripe.net/analyse/internet-measurements/routing-information-service-ris/commercial-use
- RIPEstat Data API: https://stat.ripe.net/docs/data-api/ripestat-data-api
- RIPEstat Data API — лимиты (8 concurrent/IP, > 1000/сутки, `sourceapp`): https://stat.ripe.net/docs/02.data-api/
- RIPEstat looking-glass: https://stat.ripe.net/docs/data-api/api-endpoints/looking-glass
- RIPEstat asn-neighbours: https://stat.ripe.net/docs/data-api/api-endpoints/asn-neighbours
- RIPEstat bgp-state: https://stat.ripe.net/docs/data-api/api-endpoints/bgp-state
- RIPEstat routing-history: https://stat.ripe.net/docs/data-api/api-endpoints/routing-history
- RIPEstat ris-peers (живой вызов 2026-12-14): https://stat.ripe.net/data/ris-peers/data.json
- RIPEstat ris-full-table-threshold: https://stat.ripe.net/data/ris-full-table-threshold/data.json
- RIPEstat Terms: https://www.ripe.net/about-us/legal/ripestat-service-terms-and-conditions
- RIPE Atlas user-defined measurements (раздел Quotas — источник лимитов): https://atlas.ripe.net/docs/getting-started/user-defined-measurements.html
- RIPE Atlas credits: https://atlas.ripe.net/docs/getting-started/credits.html
- RIPE Atlas credits API (`max_daily_credits`): https://atlas.ripe.net/docs/apis/rest-api-reference/credits
- RIPE Atlas built-in measurements: https://atlas.ripe.net/docs/getting-started/built-in-measurements.html
- RIPE Atlas REST API (measurements): https://atlas.ripe.net/docs/apis/rest-api-reference/measurements
- RIPE Atlas Terms v3.5 (обновлены 26.09.2025, действуют с 04.11.2025; ст. 4.2, 4.5, 4.6, 10.2): https://www.ripe.net/about-us/legal/ripe-atlas-service-terms-and-conditions/
- RIPE Atlas Terms v3.4 (PDF, заменены v3.5): https://www.ripe.net/documents/4136/RIPE_Atlas_Service_Terms_and_Conditions_v3.4.pdf
- RIPE Atlas commercial use (404 при проверке 2026-12-14): https://atlas.ripe.net/docs/commercial-use
- RIPE IPmap API: https://ipmap.ripe.net/docs/02.api-reference/
- RIPE IPmap manual: https://ipmap.ripe.net/docs/01.manual/
- RouteViews: https://www.routeviews.org/routeviews/
- RouteViews archive: https://www.routeviews.org/routeviews/archive/
- RouteViews licenses: https://www.routeviews.org/routeviews/index.php/licenses/
- BGPStream data: https://bgpstream.caida.org/data
- libbgpstream: https://github.com/CAIDA/libbgpstream
- BGPKIT: https://bgpkit.com/
- bgpkit-broker: https://github.com/bgpkit/bgpkit-broker
- bgpkit-commons: https://github.com/bgpkit/bgpkit-commons
- bgp.tools API: https://bgp.tools/kb/api
- bgp.tools customer API: https://bgp.tools/kb/customer-api
- bgp.tools pricing: https://bgp.tools/pricing
- Globalping API spec: https://api.globalping.io/v1/spec.yaml
- Globalping credits: https://globalping.io/credits
- Globalping Terms of Use (страница, рендерится JS): https://globalping.io/terms/terms-of-use
- Globalping Terms of Use (исходный текст, effective 2026-11-06): https://github.com/jsdelivr/globalping/blob/master/docs/terms/Terms%20of%20Use.md
- Globalping about-us (счётчик probes/ASN/стран): https://globalping.io/about-us
- Globalping review 2025: https://blog.globalping.io/review-2025-outlook-2026/
- NLNOG RING: https://ring.nlnog.net/
- M-Lab data: https://www.measurementlab.net/data/
- CAIDA AS relationships: https://www.caida.org/catalog/datasets/as-relationships/
- CAIDA Ark: https://www.caida.org/projects/ark/
- CAIDA Public AUA: https://caida.org/about/legal/aua/public_aua
- Cloudflare Radar: https://developers.cloudflare.com/radar/
- Cloudflare Radar BGP anomalies: https://developers.cloudflare.com/radar/investigate/bgp-anomalies
- Cloudflare Radar first request: https://developers.cloudflare.com/radar/get-started/first-request/
- Team Cymru IP-ASN: https://www.team-cymru.com/ip-asn-mapping
- HE contact: https://bgp.he.net/contact
- ASPA draft (статус: rev. -33 от 2026-12-06, IESG Evaluation): https://datatracker.ietf.org/doc/draft-ietf-sidrops-aspa-verification/
- rpki-client: https://www.rpki-client.org/
- Routinator: https://routinator.docs.nlnetlabs.nl/
- PeeringDB query limits: https://docs.peeringdb.com/howto/work_within_peeringdbs_query_limits/
- PCH BGP routing data: https://www.pch.net/resources/BGP_Routing_Data
- RADb subscription: https://www.radb.net/subscription

**Научные статьи**

- Luckie et al., AS Relationships, Customer Cones, and Validation, IMC 2013: https://www-old.caida.org/publications/papers/2013/asrank/
- Jin et al., ProbLink, NSDI 2019: https://www.usenix.org/conference/nsdi19/presentation/jin
- Mao et al., On AS-level path inference (RouteScope), SIGMETRICS 2005 (прочитан PDF: аннотация, табл. 5, 8–10; данные 2003–2004): https://web.eecs.umich.edu/~zmao/Papers/routescope.pdf
- Madhyastha et al., iPlane, OSDI 2006 (цифра ~70% — пересказ ссылки [31]): https://www.usenix.org/legacy/events/osdi06/tech/full_papers/madhyastha/madhyastha_html/index.html
- Madhyastha et al., A structural approach to latency prediction, IMC 2006 — первоисточник ~70%; не открывался, DOI (проверен через Crossref): https://doi.org/10.1145/1177080.1177092
- Anwar et al., Investigating Interdomain Routing Policies in the Wild, IMC 2015: https://people.cs.umass.edu/~phillipa/papers/AnwarIMC15.pdf
- Oliveira et al., In search of the elusive ground truth, SIGMETRICS 2008 (PDF 403): https://smsf.cs.arizona.edu/~bzhang/paper/08-sigmetrics-completeness.pdf
- Oliveira et al., The (In)Completeness of the Observed Internet AS-level Structure, IEEE/ACM ToN 18(1), 2010 (прочитан PDF, §I): https://web.cs.ucla.edu/~lixia/papers/10TonTopology.pdf
- Ager et al., Anatomy of a Large European IXP, SIGCOMM 2012: https://people.cs.umass.edu/~phillipa/CSE390/p163.pdf
- Marder et al., bdrmapIT, IMC 2018: https://www-old.caida.org/publications/papers/2018/pushing_boundaries_bdrmapit/
- Nomikos & Dimitropoulos, traIXroute, PAM 2016: https://arxiv.org/abs/1611.03895
- Augustin et al., Paris traceroute, IMC 2006: https://hal.archives-ouvertes.fr/hal-01097553
- Vanaubel et al., Through the Wormhole, IMC 2017: https://doi.org/10.1145/3131365.3131378
- Keys et al., MIDAR, IEEE/ACM ToN 2013: https://www.caida.org/catalog/papers/2013_alias_resolution_midar/alias_resolution_midar.pdf
- Gharaibeh et al., Router geolocation in public and commercial databases, IMC 2017: https://www.caida.org/publications/papers/2017/look_at_router_geolocation/look_at_router_geolocation.pdf
- Luckie et al., Learning to Extract Geographic Information from Internet Router Hostnames (Hoiho), CoNEXT 2021, DOI 10.1145/3485983.3494869; по ссылке — слайды доклада (8,8% роутеров с geohint, 08.2020): https://users.caida.org/~mjl/conext-geo.pdf ; запись NSF PAR: https://par.nsf.gov/biblio/10322969
- Du et al., RIPE IPmap Active Geolocation, CCR 2020: https://ccronline.sigcomm.org/2020/ccr-april-2020/ripe-ipmap-active-geolocation-mechanism-and-performance-evaluation/
- Giotsas et al., Mapping Peering Interconnections to a Facility, CoNEXT 2015: https://www.caida.org/catalog/papers/2015_mapping_peering_interconnections/mapping_peering_interconnections.pdf
- Ramanathan & Abdu Jyothi, Nautilus, SIGMETRICS 2024: https://arxiv.org/abs/2302.14201
- Anderson et al., iGDB, IMC 2022: https://par.nsf.gov/biblio/10419666-igdb-connecting-physical-logical-layers-internet
- Bozkurt et al., Why Is the Internet so Slow?!, PAM 2017: https://link.springer.com/doi/10.1007/978-3-319-54328-4_13
- Vermeulen et al., Internet Scale Reverse Traceroute, IMC 2022 (DOI 10.1145/3517745.3561422) — обзор: https://pulse.internetsociety.org/blog/reverse-traceroutes-help-troubleshoot-improve-visibility-of-internets-health
- de Vries et al., How Asymmetric Is the Internet?, AIMS 2015: https://link.springer.com/chapter/10.1007/978-3-319-20034-7_12
- Fontugne et al., Pinpointing Delay and Forwarding Anomalies, IMC 2017: https://arxiv.org/abs/1605.04784
- Globalping: A Community-Driven, Open-Source Platform for Scalable, Real-Time Network Measurements (arXiv 2411.00124): https://arxiv.org/html/2411.00124v2

**Вторичные**

- RIPE Labs, A Day in the Life of RIPE Atlas: https://labs.ripe.net/author/yevheniya-nosyk/a-day-in-the-life-of-ripe-atlas/
- RIPE Labs, Next generation of BGP data collection (GILL, 1,1% AS): https://labs.ripe.net/author/thomas-holterbach/the-next-generation-of-bgp-data-collection-platforms/
- RIPE Labs, Atlas daily archives: https://labs.ripe.net/author/stephen_strowes/here-to-stay-ripe-atlas-daily-archives
- RIPE Labs, Atlas anchors service: https://labs.ripe.net/author/suzanne_taylor_muzzin/announcing-the-ripe-atlas-anchors-service
- APNIC blog, RouteViews in 2025: https://blog.apnic.net/2026/01/19/all-the-new-things-routeviews-in-2025/
- APNIC blog, Router geolocation databases: https://blog.apnic.net/2017/11/03/trust-geolocation-databases-geolocate-routers/
- APNIC blog, Why is the Internet so slow: https://blog.apnic.net/2017/06/19/why-is-the-internet-so-slow/
- BGPalerter (RIPE routing-wg): https://mailman.ripe.net/archives/list/routing-wg@ripe.net/thread/MXFSYA5QCYWNIT5LD4HFKF7BJGRUFZ23
- IHR slides (AIMS 2024): https://www.caida.org/workshops/aims/2406/slides/aims2024_internet_health_report.pdf
- ISOC Pulse, Reverse traceroutes (пересказ revtr 2.0, 47% асимметрии): https://pulse.internetsociety.org/blog/reverse-traceroutes-help-troubleshoot-improve-visibility-of-internets-health

---

## Исправления по итогам проверки фактов

Основание — вердикты `docs/architecture/research/verification/routing.md` (`netscope-fact-checker`, 2026-12-14). Перепроверка: WebFetch официальных страниц, Context7 (`/websites/atlas_ripe_net`), WebSearch, Crossref. PDF разобраны через macOS PDFKit: `pdftotext` в окружении нет. Serena не применялась: правки касаются только Markdown.

| Пункт | Было | Стало | Основание |
|---|---|---|---|
| Вердикт 6 — квоты Atlas (Резюме п. 6, A.2, A.5, Часть D, R4, Риск 3) | Квоты [V] со ссылкой на `credits.html`; константы в расчётах | Квоты по-прежнему [V], но со ссылкой на раздел Quotas страницы UDM. Добавлены 50 результатов/с и порядок исключений (atlas@ripe.net). Фактический лимит аккаунта — `max_daily_credits`. Адаптер читает квоты из API и обрабатывает отказ создания измерения; констант нет | https://atlas.ripe.net/docs/getting-started/user-defined-measurements.html ; https://atlas.ripe.net/docs/apis/rest-api-reference/credits (см. «Оспоренные вердикты») |
| Вердикт 4 — RIPEstat (A.1, A.2, A.4, R3) | 8 concurrent/IP и > 1000/сутки приписаны ToS | Лимиты — со страницы Data API. Ст. 3.3 ToS дополнена запретом комбинирования с другими источниками в коммерческом продукте | https://stat.ripe.net/docs/02.data-api/ ; https://www.ripe.net/about-us/legal/ripestat-service-terms-and-conditions |
| Вердикт 7 — Atlas commercial use (Резюме п. 5–6, A.1, A.2, A.5, Часть D, R4, Риски 1–2) | «Default permission при публичности всех измерений» [S]; ToS v3.4; «данные — IP RIPE NCC (ст. 10.2)» | Действующий ToS — v3.5 (с 04.11.2025): ст. 4.5 — предварительное разрешение [V]. Default permission — [S/U]: страница 404, ссылка 2016 г. тоже 404. Ст. 10.2 касается IP RIPE NCC (ПО, БД, сайт), права на Atlas Data — ст. 4.6. Добавлено: непубличные данные видны хостам probes и публичны в агрегате (ст. 4.2). Atlas в коммерческом prod — только после письменного разрешения | https://www.ripe.net/about-us/legal/ripe-atlas-service-terms-and-conditions/ ; https://mailman.ripe.net/archives/list/mat-wg@ripe.net/thread/HWYP7UZTCKRS6YD3U2EYZ3KESE4HPXRM/ |
| Вердикт 10 — Globalping (Резюме п. 5–6, A.1, A.2, A.6, Часть D, R4, Риски 1–4, Открытые вопросы) | Коммерция «в рамках ToS» [S]; ToS не прочитан [U]; «> 4 734 probes, 1 389 ASN, 124 страны (08.2026)» [S] | ToS прочитан (effective 2026-11-06, Globalping Limited). Коммерция business-пользователям не запрещена; «domestic and private use» — только consumer-режим (§9) [V]. **Новое:** Measurement Data публичны (§3); обход лимитов доп. аккаунтами/IP запрещён (§5); security-тестирование запрещено, routing/latency разрешены (§6.8). Явной лицензии на перераспространение результатов нет [U]. Probes: 5 719+, 1 640+ ASN, 122+ страны по счётчику сайта на 2026-12-14 [V]; цифра 4 734 удалена | https://github.com/jsdelivr/globalping/blob/master/docs/terms/Terms%20of%20Use.md ; https://globalping.io/credits ; https://globalping.io/about-us |
| Вердикт 16 — инференс путей (Резюме п. 2, B.2, Часть C, R6, Риск 5) | «RouteScope 70–88% [S], iPlane ≈70% [V]» как точность инференса | RouteScope прочитан в PDF. 70–88% — совпадение *длины* пути при известном первом AS-хопе. Exact match — 3–35%, путь в наборе кандидатов — 16–82%. Данные 2003–2004 [V]. iPlane: ~70% — пересказ IMC 2006 той же группы [S]. Цифры объявлены иллюстративными. В Части C добавлен потолок confidence по типу; инферированный путь — как набор кандидатов | https://web.eecs.umich.edu/~zmao/Papers/routescope.pdf (аннотация, табл. 5, 8–10) ; https://www.usenix.org/legacy/events/osdi06/tech/full_papers/madhyastha/madhyastha_html/index.html |
| Вердикт 17 — неполнота AS-графа (Резюме п. 8, B.11, R14) | «10–20% Tier-1/2 и 85–90% peering-связей контент-сетей» [S] | По ToN 2010 [V]: 10–20% (Tier-1/2) и ≥ 85% *всех* связей контент-сетей по одному снимку; до 90% их *peer*-связей. История updates закрывает Tier-1 и c2p. Данные 2007–2008 | https://web.cs.ucla.edu/~lixia/papers/10TonTopology.pdf (§I) |
| Вердикт 21 / обяз. испр. 5 — Hoiho (B.4) | «94,0% … на 13 валидированных суффиксах» [S] | Уточнено: 94,0% — хостнеймы *с geohint* на 13 суффиксах, regex которых подтвердили операторы. Geohint есть лишь у 8,8% из 2,56 млн роутеров (08.2020) [V: слайды] | https://users.caida.org/~mjl/conext-geo.pdf ; https://par.nsf.gov/biblio/10322969 |
| Вердикт 20 — geo-IP (B.4) | Без года и оговорок | Указан 2017 г. и расхождение цифр покрытия между Fig. 5 и табл. 1 | https://blog.apnic.net/2017/11/03/trust-geolocation-databases-geolocate-routers/ |
| Вердикт 19 — Nautilus (B.4, Риск 5) | «на 328 линках — top-1 ~77%» | Указано, что 328 линков отобраны targeted traceroute и это не независимая выборка; абсолютные числа 252/63/13 | https://arxiv.org/abs/2302.14201 |
| Вердикт 8 — даты Atlas (A.5) | «13 421 probes и 974 anchors (02.2026), 183 страны» | 183 страны и ~1,5 млрд результатов/сутки — срез 01.11.2025 (на ту же дату 13 248 / 920); 13 421 / 974 — 02.2026 | https://labs.ripe.net/author/yevheniya-nosyk/a-day-in-the-life-of-ripe-atlas/ |
| Вердикт 5 — заработок anchor (A.5, Часть D) | «anchor = 216 000 [V]» | «В 10 раз больше» [V]; 216 000 — расчёт [E] | https://atlas.ripe.net/docs/getting-started/credits.html |
| Вердикт 11 — RouteViews (A.1–A.3) | «RIB 2 ч, updates 15 мин» | Добавлено: для FRR-коллекторов, отсчёт от старта демона | https://www.routeviews.org/routeviews/index.php/archive/ |
| Вердикт 24 — ASPA (B.10) | «rev. -29» | rev. -33 от 2026-12-06; IESG Evaluation; телеконференция IESG 2026-12-17; есть DISCUSS; цель — Proposed Standard | https://datatracker.ietf.org/doc/draft-ietf-sidrops-aspa-verification/ |
| Вердикт 2 / обяз. испр. 8 — RIS Live (A.1, Риск 8) | «без аутентификации, может измениться» | Цитата манифеста; передавать `client=`; заранее предусмотреть поле токена в конфигурации инжестора | https://ris-live.ripe.net/manual/ |
| Вердикт 18 — асимметрия (B.1) | «47% [S]; RouteScope > 60% [S]» | 47% — [S] с оговоркой о выборке (M-Lab). RouteScope > 60% — [V] по PDF, данные 2004 г. | https://pulse.internetsociety.org/blog/reverse-traceroutes-help-troubleshoot-improve-visibility-of-internets-health ; https://web.eecs.umich.edu/~zmao/Papers/routescope.pdf |
| Вердикт 15 — AS-Rank (B.2) | Без оговорок | Данные 2013 г.; выборка смещена к связям, подтверждённым операторами | https://www-old.caida.org/publications/papers/2013/asrank/ |
| Пропущенный факт 1 — отзывность RIS/RV (Риски 1, R2) | Отзывность упомянута кратко | Условия отзыва раскрыты; стратегия: два BGP-источника и локальный архив MRT | https://www.ripe.net/analyse/internet-measurements/routing-information-service-ris/commercial-use ; https://www.routeviews.org/routeviews/index.php/licenses/ |
| Пропущенный факт 2 — атрибуция в UI (Риски 1, R2, Открытые вопросы) | «Атрибуция обязательна» | Конкретные элементы атрибуции RIS и RV; требование передано Frontend как элемент дизайна (экран «Источники», отчёты, экспорт) | те же |
| Пропущенный факт 3 — комбинирование RIPEstat (A.4, R3) | Нет | Запрет распространяется на комбинацию с другими источниками; данные RIPEstat не попадают в prod-хранилище без разрешения | https://www.ripe.net/about-us/legal/ripestat-service-terms-and-conditions |
| Пропущенный факт 4 — Cloudflare Radar (Риски 1) | «NC» | Отдельного коммерческого условия нет; для платного продукта — договор или отказ | https://developers.cloudflare.com/radar/ |
| Пропущенный факт 5 — credits Globalping (A.1, Часть D) | +150 тестов/сутки за probe | Добавлен бонус спонсоров 5% за каждые $100 за 12 мес. (кап 1 500%) | https://globalping.io/credits |
| Пропущенный факт 6 — свежесть цифр Atlas (A.5) | Даты смешаны | Каждое число с датой среза; в продуктовых текстах указывать дату | https://labs.ripe.net/author/yevheniya-nosyk/a-day-in-the-life-of-ripe-atlas/ |
| Пересмотр рекомендаций | R4 high; R6 обоснован «70–88%»; R10 без потолка; R14 «10–90%» | R4: Atlas — после письменного разрешения; квоты из API; подтверждение от Globalping; уверенность high технически и medium лицензионно. R6: инференс как top-k кандидатов. R10: потолок по типу. R14: граф по многолетней истории. R2/R3: второй источник, атрибуция, запрет комбинирования RIPEstat | см. строки выше |

### Оспоренные вердикты

1. **Вердикт 6 (UNVERIFIABLE → оспорен, тег [V] сохранён с исправленной ссылкой).** Все шесть чисел есть дословно на официальной странице RIPE Atlas в разделе «Quotas»: https://atlas.ripe.net/docs/getting-started/user-defined-measurements.html. Там указано: «Up to 100 simultaneous measurements», «Up to 1000 probes may be used per measurement», «Up to 50 measurement results per second per measurement», «Up to 1,000,000 credits may be used each day», «Up to 100,000 results can be generated per day», «Up to 25 periodic and 25 one-off measurements of the same type running against the same target at any time». Страница была в списке источников первой версии отчёта. Ошибка первой версии в другом: число привязали к `credits.html`. Её я признаю и исправил. Довод проверяющего о персональном `max_daily_credits` в `/api/v2/credits/` принят: архитектура читает лимит аккаунта, а 1 млн — верхняя публичная квота, а не гарантия.
2. **Обязательное исправление 6 (Hoiho → APNIC) — оспорено как неприменимое.** В отчёте 94,0% привязано к Luckie et al., CoNEXT 2021 (B.4, строка 2), а не к APNIC. APNIC-блог цитируется только для NetAcuity/MaxMind (B.4, строка 5; вердикт 20). Ссылку менять не нужно. Содержательные уточнения вердикта 21 приняты: geohint-выборка, 13 суффиксов, доля 8,8%.
3. **Вердикт 16 (RouteScope [S]) — частично оспорен по тегу; по существу усилен.** PDF RouteScope прочитан. Цифра «70–88%» есть в аннотации, поэтому тег — [V], а не [S]. Но таблицы 5, 8–10 показывают, что это метрика «match length» при известном первом AS-хопе, а точное совпадение — 3–35%. Это более сильная поправка, чем в вердикте, и она внесена (см. таблицу выше).
4. **Вердикт 17 («85–90%» склеено из двух версий статьи) — частично оспорен.** В ToN 2010 (§I, https://web.cs.ucla.edu/~lixia/papers/10TonTopology.pdf) есть обе формулировки: «10%–20% for Tier-1 and Tier-2 ASes to 85% or more for large content networks» и «may miss up to 90% of peer links in the case of large content provider networks». Это не две версии статьи, а две разные метрики одной статьи: все связи против peer-связей. Формулировка в отчёте разделена соответственно, тег — [V].
5. **Вердикт 10 (Globalping, PARTIALLY) — не оспаривается, а закрыт более сильным источником.** Текст ToS прочитан в официальном репозитории оператора. Ограничение «domestic and private use» относится только к consumer-пользователям (§9), а не к коммерческому использованию business-пользователями. Найдены новые существенные условия (§3, §5, §6.8), они внесены в отчёт.
