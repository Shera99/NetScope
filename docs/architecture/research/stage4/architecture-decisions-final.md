# NetScope — Stage 4: утверждённая архитектура (architecture decisions final)

| Поле | Значение |
|---|---|
| Автор | netscope-principal-architect |
| Дата | 2026-12-15 |
| Статус | **approved (Stage 4), ревизия 4 от 2026-12-15**; **ревизия 5 (2026-12-15)**: исполнение вдвоём по [`17-solo-plan.md`](../../17-solo-plan.md), см. раздел «Ревизия 5» в конце. Решения утверждены. Часть из них условна — ветви при ответах на gate Phase 0 описаны заранее (раздел 7.1). Ревизия 1 закрывает major FR-1…FR-3 независимой проверки `stage4/independent-review-final.md`. Ревизия 2 закрывает major R2-1 и minor R2-2…R2-6 проверки `stage4/independent-review-final-r2.md`. Ревизия 3 закрывает major R3-1, R3-2, minor R3-3…R3-7 и nit R3-8 проверки `stage4/independent-review-final-r3.md`: геопроекция MVP переведена на физический профиль без калибровки, тонкая калибровка — пакет Phase 1.5 «Геокалибровка» с gate G1.5-geo. **Ревизия 4 (Stage 6)** закрывает замечания Stage 5 к утверждённым решениям: 73 замечания `15-risks-and-limitations.md` §7 (номера S5-01…S5-73), 3 замечания авторов вне §7 (S5-74…S5-76) и IR15-1…IR15-8 (реестр 10.15); тело документа синхронизировано с ревизией 3 (разделы «Ревизия 1»…«Ревизия 4» в конце). **Ревизия 4, часть 2** закрывает 43 замечания финального аудита Stage 6 уровня решений (реестр 10.16, S6-01…S6-43): площадка 2 × AX42 вместо недоступного Hetzner Cloud, «атлас сначала», сметы по работам с P50/P80, единые G0-4 и G0-10, Confidence Score по таблице правил в MVP, порядок ворот TargetPolicy |
| Вход | `stage3/architecture-draft.md`; рецензии `stage3/review-{infra,routing,geospatial,backend,frontend,data,devops,security,product,performance}.md` и `stage3/independent-review-draft.md` — все прочитаны целиком; позиции и дебаты по C-01…C-10; `stage2/*`, `verification/*`; для ревизии 1 — `stage4/independent-review-final.md`; для ревизии 2 — `stage4/independent-review-final-r2.md`; для ревизии 3 — `stage4/independent-review-final-r3.md`; для ревизии 4 — `15-risks-and-limitations.md` §7–§8, `stage5/stage5-writer-issues.json` (157 замечаний с дублями), разделы «Замечания к утверждённым решениям» документов 00–16, `stage4/handoff-digest.md` §0 и §10; для ревизии 4, части 2 — `research/stage6/audit-*.md` (11 аудиторов Stage 6) |
| Протокол обсуждения | `stage3/discussion-log.md` (протокол не переписывается; уточнение C-07 → C-07′ зафиксировано здесь, разделы 6.1 и «Ревизия 1») |
| Выход | стек, архитектура, данные, API, алгоритмы, источники, MVP и фазы; реестр решений D-01…D-31; ответ на каждое из 169 возражений (140 рецензий Stage 3 + 15 замечаний FR, 6 замечаний R2 и 8 замечаний R3 независимой проверки Stage 4); реестр замечаний Stage 5 S5-01…S5-76 и IR15-1…IR15-8 (10.15, ревизия 4); реестр замечаний финального аудита Stage 6 S6-01…S6-43 (10.16, ревизия 4, часть 2) |

**Маркировка:** `[V]` первоисточник; `[S]` вторичный источник; `[U]` не подтверждено, проверить до реализации; `[E]` инженерная оценка. Ссылки: `routing §B.2` — раздел `stage2/routing.md`; `ROUTING-3`, `IR-7` — возражения из рецензий Stage 3 (реестр в разделе 10).

**Метод Stage 4.**
1. Прочитаны все 11 рецензий: 140 возражений (blocker — 5, major — 78, minor — 57).
2. Прочитаны позиции 11 ролей и раунд дебатов по C-02, C-03, C-06.
3. Решения принимались сравнением доводов: правило команды запрещает решать по мнению одного агента. Протокол — в `stage3/discussion-log.md`.
4. Через Context7 перепроверены три факта, от которых зависят решения:
   - procrastinate ставит задачу в транзакции приложения только через psycopg-коннекторы `[V]` → D-03, D-04;
   - в PostgreSQL 18 UNLOGGED запрещён для секционированных таблиц; UNLOGGED-таблица не пишется в WAL, после сбоя очищается, не реплицируется `[V]` → D-26;
   - pgBackRest исключает данные UNLOGGED-отношений из бэкапа `[V]` → D-26.
5. **Serena не применялась**: работа идёт только с Markdown, кода нет. WebSearch и WebFetch не понадобились: новых внешних фактов сверх перепроверенных рецензентами не требуется.
6. **Ревизия 1 (2026-12-15)** — через WebFetch перепроверены два факта, на которых держатся правки FR-1:
   - PeeringDB AUP: вне «Internet operational purposes approved by PeeringDB» данные без предварительного разрешения нельзя воспроизводить, **хранить в retrieval system** и передавать; «any other commercial application» исключено `[V]` (https://www.peeringdb.com/aup; формулировка о хранении уточнена в ревизии 2, R2-3). Одобренные цели перечислены примерами: troubleshooting, abuse reporting, «Internet research and analysis» `[V]`. Отдельно внутреннее использование, тестирование и производные данные не упомянуты. Поэтому хранение зеркала в `qa_pdb` держится на толковании QA как «research and analysis». Для коммерческого оператора протокол C-02 такие толкования признал недостаточными → нужны положительное заключение юриста или письмо PeeringDB;
   - схема IX-F Member Export 1.0 содержит LAN-префиксы `ixp_list[].vlan[].ipv4|ipv6.prefix`, адреса участников `member_list[].connection_list[].vlan_list[].ipv4|ipv6.address` с `member_list[].asnum`, признак route server `services[].type = ixrouteserver` и площадки `ixp_list[].switch[].city|colo` `[V]` (https://github.com/euro-ix/json-schemas, `versions/ixp-member-list-1.0.schema.json`). Полей лицензии в схеме нет — условия задаёт каждый IXP (как и было решено: allowlist).
7. **Ревизия 2 (2026-12-15)** — перепроверены факты, на которых держится правка R2-1:
   - **Context7, OpenAPI Globalping** (`api.globalping.io/v1/spec.yaml`):
     - тот же набор probes повторяется, если передать `id` прошлого измерения в `locations` `[V]`;
     - уникальных ID у probes нет, выбор — только по локации или по `id` измерения `[V]`;
     - probes автоматически получают теги `datacenter-network` и `eyeball-network`; probes в AWS, GCP, Azure и OCI — ещё и код облачного региона (`aws-eu-west-1` и т. п.) `[V]`;
     - позиция probe в ответе — `city`, `asn`, `network`, `latitude`, `longitude` `[V]`.
   - **WebFetch и WebSearch, remote peering:**
     - Nomikos et al., IMC 2018 (аннотация): у крупнейших IXP удалённые участники — ≈ 40% членов; методика даёт точность > 95% и покрытие 93% `[S]` (https://arxiv.org/abs/1911.04924);
     - RTT в этой методике меряется из looking glass'ов и probes RIPE Atlas **внутри** IXP. Колокация определяет область, где может стоять роутер участника. Одиночный порог RTT ошибается: при 10 мс ≈ 40% удалённых участников выглядят локальными, при 1 мс — 18% `[S]` (RIPE Labs, https://labs.ripe.net/author/vgiotsas/uncovering-remote-peering-at-ixps/).
   - **WebFetch, PeeringDB AUP** — формулировка о хранении в retrieval system `[V]` (п. 6, R2-3).
8. **Ревизия 3 (2026-12-15)** — перепроверены факты, на которых держится профиль геопроекции MVP (R3-1):
   - **Context7, OpenAPI Globalping** (`api.globalping.io/v1/spec.yaml`):
     - probes в AWS, Google Cloud, Azure и Oracle Cloud **автоматически** получают код облачного региона (`aws-eu-west-1`, `gcp-us-south1`, `azure-polandcentral`, `oci-us-ashburn-1`) и имя провайдера (`aws`, `gcp`, `azure`, `oci`) `[V]`;
     - объект `probe` в каждом результате измерения содержит позицию и `tags` `[V]`;
     - `GET /v1/probes` отдаёт все probes онлайн с позицией и тегами, без лимита `[V]` — покрытие якорями считается без расхода тестов.
   - **WebFetch, блог Globalping** (https://blog.globalping.io/globalping-dashboard-adopt-probes-earn-credits/): владелец «усыновлённого» probe может сменить город, но только на город той же страны `[V]`. Пользовательские теги состоят из имени пользователя или организации GitHub и произвольной строки `[V]`. Системные теги API назначает сам; что владелец может их менять, в статье не сказано `[U]`.
   - **WebFetch, AWS** (https://aws.amazon.com/about-aws/global-infrastructure/regions_az/): зоны доступности одного региона разнесены на километры, но все — в пределах 100 км (60 миль) друг от друга `[V]`. Для GCP, Azure и OCI аналогичная граница не проверена `[U]`.
9. **Ревизия 4 (2026-12-15, Stage 6)** — перепроверены факты, на которых держатся решения реестра 10.15:
   - **WebFetch, Cloudflare** (https://developers.cloudflare.com/cache/concepts/cache-control/): `s-maxage` включает семантику `proxy-revalidate` — общий кеш не отдаёт устаревшее; «Do not use s-maxage with stale-while-revalidate»; `stale-if-error` игнорируется при `s-maxage`; при включённом Always Online `stale-while-revalidate` и `stale-if-error` игнорируются `[V]`. (https://developers.cloudflare.com/cache/concepts/cdn-cache-control/): при `Cloudflare-CDN-Cache-Control` решения о кеше Cloudflare принимает по нему, обычный `Cache-Control` проходит к браузеру; `Cloudflare-CDN-Cache-Control` дальше не передаётся; `stale-if-error` в нём поддерживается `[V]` → S5-30;
   - **WebFetch, архив RPKI RIPE NCC** (https://ftp.ripe.net/rpki/): каталоги `afrinic.tal`, `apnic.tal`, `arin.tal`, `lacnic.tal`, `ripencc.tal` обновляются ежедневно; в дневном каталоге — `roas.csv.xz`, `output.json.xz`, журнал Routinator и контрольные суммы `.sha256` `[V]`. Условия использования архива на странице не указаны → `[U]`, SP-01 → S5-31;
   - **WebFetch, Routinator** (https://routinator.docs.nlnetlabs.nl/en/stable/manual-page.html): `--rrdp-proxy` — HTTP- или SOCKS-прокси для всех соединений RRDP; `--disable-rsync` — только RRDP `[V]` → ветка условия №36;
   - **WebFetch, реестр IANA AS Numbers** (https://www.iana.org/assignments/as-numbers/as-numbers.xhtml): старший распределённый RIR диапазон — 403357–404380 (ARIN, 2026-03-14); 404381–4199999999 — Unallocated; 4200000000–4294967294 — private use; ни один ASN ≥ 2³¹ не распределён `[V]` → S5-08;
   - **Context7, Kamal** (`/basecamp/kamal-site`): `ssh.proxy` и `ssh.proxy_command` в `deploy.yml` `[V]` → S5-70.
   Serena не применялась: правится только Markdown. Остальные факты ревизии 4 взяты из документов Stage 5 с их маркировкой (PyPI-wheels — 04 `[V]`; `hops[].resolvedHostname` Globalping — 03 `[V]`; единица квоты Globalping — 15 `[V]`).
10. **Ревизия 4, часть 2 (2026-12-15, финальный аудит Stage 6)** — перепроверены факты, на которых держатся решения реестра 10.16:
   - **WebFetch, Hetzner Cloud:** https://www.hetzner.com/cloud/regular-performance/ (CPX02…CPX62, CPX11…CPX51), https://www.hetzner.com/cloud/general-purpose/ (CCX13…CCX63), https://www.hetzner.com/cloud/cost-optimized/ (CX23…CX53, CAX11…CAX41) — у каждого тарифа «This product is currently unavailable» `[V]`: запасного пути внутри Hetzner Cloud нет → S6-01;
   - **WebFetch, Hetzner AX42** (https://www.hetzner.com/dedicated-rootserver/ax42/): Ryzen 7 PRO 8700GE (8 ядер), 64 ГБ DDR5 ECC, 2 × 512 ГБ NVMe, €99,00/мес, €49,00 setup, локации HEL1 и FSN1, кнопка заказа активна `[V]` → S6-01;
   - **WebFetch, DigitalOcean** (https://www.digitalocean.com/pricing/droplets): Basic 4 vCPU / 8 ГиБ — $48, Basic 8 vCPU / 16 ГиБ — $96, General Purpose 4 vCPU / 16 ГиБ — $126, 8 vCPU / 32 ГиБ — $252; посекундная тарификация с 2026-01-01 `[V]` → S6-01, S6-38;
   - **WebFetch, GitHub** (https://docs.github.com/en/apps/github-authentication-discovery-endpoints): «GitHub does not currently implement OpenID Connect in its OAuth flows and does not issue ID tokens» `[V]`; changelog 2025-07-14 — PKCE поддерживается для OAuth и GitHub Apps, метод S256 `[V]` → S6-05;
   - **WebFetch, Cloudflare HTTP headers** (https://developers.cloudflare.com/fundamentals/reference/http-headers/): в same-zone подзапросах Worker `CF-Connecting-IP` равен `x-real-ip` (IP клиента), Worker может его изменить; в cross-zone — адрес Worker `[V]` → S6-24;
   - **WebSearch, Cloudflare Workers Cache API** (https://developers.cloudflare.com/workers/runtime-apis/cache/): содержимое не реплицируется за пределы дата-центра; Cache API несовместим с tiered cache; запросы `edgeWorkerCacheAPI` отфильтрованы из Cache Analytics `[V]` → S6-25;
   - **WebFetch, Sentry** (https://sentry.io/pricing/): Developer — один пользователь; Team — $29 помесячно, $26 при оплате за год `[V]`; **Healthchecks** (https://healthchecks.io/pricing/): Hobbyist и Supporter — 20 проверок, Business — $20 за 100 `[V]` → S6-38.
   Цены GitHub Team, Actions и условия Tailscale Personal — по проверке аудита SKP-05 `[V]` (не перепроверялись). Context7 не применялся: новых фактов об API библиотек ревизия 4, часть 2 не вводит. Serena не применялась: правится только Markdown.

## 0. Главные изменения относительно черновика

| # | Изменение | Почему | Решения |
|---|---|---|---|
| 1 | Добавлен класс данных **«RIB-вид»**: наблюдаемые пути «peer × префикс → AS path» в UNLOGGED-таблицах на версию. Из D-07 удалена «сборка наблюдаемых путей по графу» | Без него `LOGICAL_OBSERVED` нереализуем. Путь, найденный обходом графа, — инференс (ROUTING-1, BACKEND-2, DATA-1, PERFORMANCE-5, IR-7) | D-26, D-06, D-07 |
| 2 | Контракт конечных точек и **иерархия подстановки** S0–S4 (логический путь) и L0–L5 (измерение). **Репрезентативность** ограничивает итоговый уровень сверху | Иначе путь из чужой сети получает High (IR-3, ROUTING-2, ROUTING-3, FRONTEND-2, IR-6) | D-27, D-21 |
| 3 | C-05: в MVP нет `PHYSICAL_INFERRED`. Есть **геопроекция измеренного пути** у `MEASURED`; SP-05 — go/no-go | Коридор — геометрия неопределённости, а не гипотеза трассы (GEOSPATIAL-6, FRONTEND-6, PRODUCT-4, IR-5) | D-10, D-30 |
| 4 | C-06: **Valkey убран из MVP**. Общий GCRA-счётчик — в PG UNLOGGED за портом `RateLimiter`. Valkey включается по измеримым триггерам | Довод про Kamal опровергнут `[V]`, fan-out идёт через `NOTIFY`. Собственные условия сторонников B выполняются | D-05 |
| 5 | C-02: **форма запуска A + дисциплина источников B**. Globalping переведён в уровень B, письмо Globalping — go/no-go | Обе стороны дебатов сошлись. ToS Globalping §4 требует письма в любом режиме (IR-1, IR-2) | D-14, D-13, D-11 |
| 6 | **PMTiles по лицензионным классам**; Cloudflare Worker для basemap; runbook снятия с purge по URL | Один overlay отдаёт все наборы целиком, его нельзя отозвать по частям. Файлы > 512 МБ не кешируются `[V]` (GEOSPATIAL-1, INFRA-1, DEVOPS-1, DEVOPS-2) | D-08, D-29 |
| 7 | **Политика лицензий как механизм**: `license_grant`, `display_scope`, lineage артефактов, отзыв | Флаги черновика не выражали «только внутренняя обработка» и отзыв (INFRA-2, DATA-3, DATA-11, IR-14) | D-29 |
| 8 | Слой агрегированных связей и `GET /v1/map/objects` — **в Phase 2** с ограничениями | У смежности AS нет наблюдаемой географии; эндпоинт — путь к bulk-выгрузке (IR-4, GEOSPATIAL-2, SECURITY-11) | D-19, D-18 |
| 9 | `api` — **один контейнер** с N процессами uvicorn; роль `scheduler` убрана; **psycopg 3 вместо asyncpg**; egress-proxy; Cloudflare Tunnel | DEVOPS-3, BACKEND-9, BACKEND-1 `[V]`, SECURITY-5, SECURITY-9 | D-02, D-03, D-15 |
| 10 | MVP разделён на **1a (закрытая бета) и 1b (публичная бета)**; до публичной беты **≈ 7–8 мес. базово и ≈ 8–9,5 мес. с резервом 15–20%** (ревизия 1) | Объём недооценён на 25–50% (IR-12, PRODUCT-2); план без резерва (FR-3) | D-19, D-20 |
| 11 | Новые решения: CI/CD (D-25), RIB-вид (D-26), конечные точки (D-27), AS→Org (D-28), лицензионный механизм (D-29), геометрия на карте (D-30), приватность и юрисдикция (D-31) | Пропуски черновика | раздел 9 |
| 12 | В Phase 0 добавлены продуктовая валидация, юридические артефакты и денежные лимиты; go/no-go расширены до 10 gate'ов | PRODUCT-1, SECURITY-14, IR-20 | D-19 |
| 13 | **Ревизия 1.** PeeringDB до `license_grant` — только dev и QA в изолированной схеме `qa_pdb`; публичная разметка IXP-hop'ов и коррекция IP→AS — только из IX-F allowlist; **lineage на уровне значений** и тест невмешательства | Внутренняя обработка давала публичные производные в обход дисциплины C-02 (FR-1) | D-10, D-11, D-12, D-13, D-22, D-23, D-28, D-29, D-30 |
| 14 | **Ревизия 1.** G0-5 меряет не только радиус, но и **правильность** геолокации: эталонный набор на переносимых источниках, порог ≥ 90% по каждому `method`, калибровка радиусов, поток `calibration_pair` типа `geo` с 1b | Заявленный радиус не доказывает, что hop внутри диска (FR-2) | D-21, D-22 |
| 15 | **Ревизия 1.** Phase 0 — 8 недель; код SP-03/04/05 — walking skeleton и первая итерация 1a/1b; shadow-инференс C-03 — Phase 1.5 с ИМ; резерв 15–20% и упорядоченная лестница сокращений; владелец безопасности 0,25 FTE | План без резерва, часть работ не размещена (FR-3) | D-17, D-19, D-20 |
| 16 | **Ревизия 2.** G0-5 различает **проверку радиуса** (E1–E4) и **проверку грубых ошибок** (новый класс E5 — согласованность по RTT из города). E1 — только для локальных участников. Шаг IXP LAN — только для адресов с классом `local`, радиус — физическая граница по RTT. Hold-out для `k_m`, G0-5 и CI. Стратификация по классам hop'ов. Проверка позиций probe. Поведение при n < 100 в проде | По правилам ревизии 1 IXP LAN и rDNS городского уровня были непроверяемы, а E1 загрязнён remote peering (R2-1) | D-11, D-21, D-22, D-30 |
| 17 | **Ревизия 3.** Геопроекция MVP — **физический профиль**:<br>• диск hop'а — только RTT-граница от probe-якоря, позиция которого задана системным тегом облачного региона Globalping;<br>• hop из LAN IXP — подпись IXP без позиции роутера;<br>• rDNS — сырой PTR;<br>• остальные hop'ы — списком, без дисков.<br>Эталон E1–E5, калибровка, классификация участников IXP, проверка probe по ориентирам и области перенесены в пакет **Phase 1.5 «Геокалибровка»** (≈ 2–2,6 ИМ) с gate G1.5-geo и поправками R3. Системных тестов в MVP нет. Правило `UNCONFIRMED_HOP_AS` сужено | Проверка позиции probe не доказывала город, без E3 не работала. Проверка грубых ошибок подтверждала 500 км, а рисовала 150 км. Методика превращалась в исследовательский проект внутри MVP (R3-1, R3-2; ТЗ §12 п. 3) | D-11, D-19, D-20, D-21, D-22, D-30 |
| 18 | **Ревизия 4 (Stage 6).** Закрыты замечания Stage 5 к утверждённым решениям (реестр 10.15):<br>• контракт API — обратимый `route_id` без хранилища, `GET /v1/routes` одинаков для всех (`MEASUREMENT_NOT_REQUESTED`), `policy_epoch` в ETag и ключе L1, карточки B/C без CDN, 5 новых `reason_code`;<br>• кеш Cloudflare — CDN-TTL только в `Cloudflare-CDN-Cache-Control`, без `s-maxage`; канонический манифест — `current.json` в R2;<br>• egress — прямого выхода нет ни у одного контейнера; роли `rpki-rp` в MVP нет (VRP — суточный архив RIPE NCC); SSH — через Cloudflare Access;<br>• доступность — SLA в MVP нет, внутренний SLO origin API 99,0% / 30 дней, выведенный из RTO;<br>• данные — `display_scope` как множество, UNLOGGED-указатель RIB, «цель в RIB» по `prefix_origin`, сводка измерений без `user_id`, связь ≤ 12 мес.;<br>• план — G0-1a неделя 1 / G0-1b неделя 8, сроки всех gate'ов, ставки ролей, ставка ИМ как допущение.<br>Бюджет, срок и ИМ до публичной беты не меняются | Пробелы контрактов и плана, найденные авторами Stage 5 (15 §7, §8; `stage5/stage5-writer-issues.json`) | D-01…D-27, D-29…D-31 |
| 19 | **Ревизия 4, часть 2 (финальный аудит Stage 6, реестр 10.16).**<br>• площадка — 2 × Hetzner AX42 в одном парке (вся линейка Hetzner Cloud недоступна `[V]`); staging, restore-test и DR — DigitalOcean;<br>• «атлас сначала»: публичный атлас в конце 1a, публичный `measured` — в конце 1b; SP-02 и SP-05 — в 1a;<br>• G0-1a — предусловие T0 («чек-лист дня 0»); ветка G0-7 блокирует публичный запуск;<br>• сметы по работам: ёмкость × a (0,88) × (1 − KTLO); P50/P80 вместо «резерва 15–20%»; devops 1,0 FTE, архитектор 1,0 FTE, QA данных с 1a;<br>• единые тексты G0-4 и G0-10; «сборка» — от скачивания до смены указателя;<br>• Confidence Score в MVP — таблица правил, числовой индекс — Phase 2;<br>• порядок ворот TargetPolicy: абонентские цели без PTR, кеш до лимита цели, лимит ASN — доля ёмкости; сглаживающий лимитер измерений;<br>• слой OSM (ЦОД и станции высадки, ODbL) — минимальное содержание слоя A;<br>• DSAR-минимум, автор snapshot'а, IP клиента через Worker, GitHub — OAuth 2.0 + PKCE.<br>Срок и ИМ **меняются**: публичный атлас ≈ 6 / 6,5 мес. (P50/P80), публичный `measured` ≈ 9–9,5 / 10 мес., ≈ 50 / 55 ИМ; инфраструктура ≈ 350–470 USD/мес | 11 аудиторов Stage 6 (`research/stage6/audit-*.md`): недоступность Hetzner Cloud, заниженные сметы и ёмкость, неполные ветки gate'ов, стыки контрактов | D-02, D-05, D-06, D-08, D-11, D-13, D-15…D-22, D-24, D-26, D-29…D-31 |

---

## 1. Итоговый технологический стек

Версии — актуальные на 2026-12-14 по реестрам пакетов, проверенным в Stage 2 (backend §3, frontend §3, devops §3, geospatial §3) `[V]`. Минорные версии пинятся в lockfile и образе при старте Phase 0 и обновляются через Renovate.

| Компонент | Технология и версия | Обоснование | Отклонённые альтернативы |
|---|---|---|---|
| Архитектурный стиль | Modular monolith: одна кодовая база, один образ, несколько runtime-ролей (D-01, D-02) | Команда 2–5 инженеров. Гибрид оценён в 4,25 против 3,75 у монолита `[E]` (architect §3.6.2). Изоляция секретов и тяжёлых нагрузок | Микросервисы (ТЗ §12 п. 2); serverless (нет состояния для графа); «всё в одном процессе» (ключи провайдеров рядом с публичным API) |
| Язык и рантайм backend | **Python 3.14**, запасной — 3.13. Минор фиксируется в SP-11: pytricia собирается из sdist в builder-стадии, базовый образ — с glibc ≥ 2.38 (wheel pybgpkit-parser `manylinux_2_38` — 04 `[V]`); 3.13 — только если сборка или импорт под 3.14 падают (условие №15, ревизия 4) | Нагрузка I/O-bound, сильная экосистема домена и GIS. rustworkx 0.18.1 и pytricia 1.3.0 замерялись на Python 3.14.2 (arm64) `[E]` (backend §3.4) | Go, Rust (дорогая доменная логика); Node/TS (слабая экосистема) |
| Веб-фреймворк | **FastAPI 0.168.x**, uvicorn 0.57.x, Pydantic 2.14.x `[V]` | OpenAPI 3.1 из схем; нативный SSE с 0.135 `[V]`; стандарт документации заказчика (D-18) | Go chi/huma, Rust axum; GraphQL в MVP |
| Доступ к БД | **psycopg 3.3.x (async) + psycopg_pool 3.3.x** — один драйвер и один API доступа на всё приложение (ревизия 5, решение владельца 2026-12-16; до этого — SQLAlchemy 2.1.x + psycopg 3.3.x). Путь чтения `api` — `AsyncConnectionPool` (≤ 20 соединений на процесс), пакетная загрузка (CLI, `worker-ingest`) — синхронный psycopg того же драйвера (COPY). SQLAlchemy — только как зависимость Alembic | Задача procrastinate ставится в транзакции приложения только через psycopg-коннекторы `[V]` (Context7); `PsycopgConnector` принимает `AsyncConnection` без посредника — FR-8 снят. Один драйвер — один бюджет соединений, `LISTEN/NOTIFY` поддерживается. Весь SQL проекта — сырой (COPY, `sql.Identifier`, таблицы версии RIB-вида), ORM не используется. LGPL psycopg уже в реестре лицензий | asyncpg (нет транзакционного defer, два драйвера); SQLAlchemy 2.1 async как слой доступа (второй API поверх того же драйвера без пользы ORM; FR-8 `[U]`); outbox + relay — запасной вариант (BACKEND-1) |
| Очередь и периодика | **procrastinate 3.12.x** на PostgreSQL `[V]` | БД уже есть, нагрузка — сотни задач в минуту `[E]`. Периодические задачи дедуплицируются между воркерами `[V]` | Celery + брокер; arq (maintenance-only `[V]`); APScheduler/cron параллельно; Kafka/NATS; Temporal (не раньше Phase 3) |
| Парсинг MRT | **bgpkit-parser 0.25.1** (Rust, MIT) через pybgpkit-parser 0.25.0 или CLI; индекс файлов — BGPKIT Broker `[V]` | Быстрый Rust-парсер; фильтрация до выхода в Python | Собственный Rust/Go-сервис в MVP (только по условию №30 — после эфемерной VM и ступеней D-26; ревизия 4); BGPStream — запасной |
| Граф AS | **rustworkx 0.18.1** в памяти каждого процесса `api` (или компактный CSR на массивах — выбор по RSS в SP-03; ревизия 4); NetworkX — только офлайн `[V]` | rustworkx ≈ 20–80 МБ на процесс, компактный CSR ≈ 6–25 МБ, NetworkX 0,2–0,4 ГБ `[E]` (performance §3.4.2; `16-performance-and-capacity.md` §4.3) — всё в бюджете 300 МБ | Neo4j CE (GPLv3), Memgraph (BSL), igraph (GPL), Apache AGE (резерв) |
| LPM | PG GiST `inet_ops` (указывать явно) + pytricia 1.3.0 (LGPL) для батчей | `inet_ops` не default ни в одной версии `[V]`; `btree_gist` по inet блокирует `pg_upgrade` в PG 19 `[V]` | py-radix (замеры недостоверны), ip4r, `btree_gist` по inet/cidr |
| СУБД | **PostgreSQL 18 + PostGIS 3.7.x**, запасной — 3.6.x. Расширения: PostGIS, `pg_trgm`, `btree_gist` — только по `bigint`/`int` и диапазонам, никогда по `inet`/`cidr` (ревизия 4) | Одна СУБД. PG 18 поддерживается до 2030-11-14 `[V]`. PostGIS 3.7.0 (2026-10-30) поддерживает PG 14–19 `[V]`. К публичному запуску 3.7 будет ≈ 9 мес. | PG 19 сейчас (AGE и расширения `[U]`); TimescaleDB (TSL); ClickHouse в MVP; отдельная гео-БД; pg_partman и h3-pg в MVP (DATA-8) |
| Наблюдаемые пути | UNLOGGED-таблицы RIB-вида на версию данных (D-26) | Не пишутся в WAL и не попадают в бэкап `[V]`; точность до префикса | Logged-таблицы (≥ 20 ГБ WAL в сутки `[E]`); Parquet + индекс в памяти; гранулярность (peer, origin AS) по умолчанию |
| Кеш и rate limiting | In-process LRU + PG (UNLOGGED-таблица GCRA, `external_response_cache`) за портами `Cache` и `RateLimiter`. **Valkey 9.2.x** (BSD-3) — только по триггерам C-06 | Общий счётчик между процессами — штатное назначение UNLOGGED `[V]` | Valkey с MVP (C-06); Redis 8 (RSALv2/SSPLv1/AGPLv3 `[V]`); Dragonfly (DSAL) |
| Объектное хранилище | Cloudflare R2 — публичные PMTiles; Hetzner Object Storage — MRT-кеш, снимки, repo1; второй провайдер (B2 или R2) — repo2 и невосстановимые объекты | Egress R2 $0; хранение $0,0185/ГБ·мес с 2027-01-01 `[V]` | Один провайдер для бэкапов |
| Тайлы | **Tippecanoe → PMTiles, один файл на лицензионный класс**; Martin 2.x — Phase 2 `[V]` | Слои малы и статичны. Отзыв источника — исключение одного файла | Единый overlay; Martin в MVP; pg_tileserv и Tegola (активность `[U]`) |
| Базовая карта | Выборка Protomaps basemap z0–10 (+z11–12 для регионов) в R2 через **Cloudflare Worker** (pmtiles + Cache API). OpenFreeMap — только dev | Файлы > 512 МБ CDN не кеширует `[V]`. maxZoom MVP — 12 | Тайлы OSMF (политика `[V]`); MapTiler/Stadia/CARTO (цена); Planetiler (100+ ГБ RAM `[V]`) |
| Edge | Cloudflare: DNS, WAF, CDN, Pages, R2, Worker, **Tunnel**, Turnstile | Единый origin (BACKEND-7); origin без входящих портов (SECURITY-5) | Прямой доступ к origin; allowlist IP Cloudflare без mTLS; Bunny — запасной для тайлов |
| SPA | **React 19.3.x + TypeScript strict + Vite 8.4.x**; TanStack Query 5.108.x, TanStack Router 1.171.x; Zustand 5.1.x; Lingui 6.13.x `[V]`. Мажор TypeScript — по lockfile `[U]` | Ядро продукта — клиентский WebGL, SSR ему ничего не даёт | Next.js / TanStack Start (SEO — Phase 1.5 оболочкой); Redux; react-i18next |
| Карта | **MapLibre GL JS 6.22.x** (пин минора) `[V]`; нативные слои; Mercator. Globe — Phase 2. deck.gl 9.4 — ленивый чанк с Phase 2 по итогам PoC (C-08) | Маршруты малы; один WebGL-контекст на mobile | Mapbox GL (проприетарная лицензия); Cesium (1,78 МБ gz); Leaflet/OpenLayers; kepler.gl; globe.gl |
| Геометрия на клиенте | Great-circle densify и разрез по антимеридиану в Web Worker (`@turf/*` 7.5.1 модульными пакетами — ратифицировано, ревизия 4, ч. 2, S6-06) | Гео-логика маршрутов в одном месте (FRONTEND-3, GEOSPATIAL-4) | Готовая геометрия маршрутов с сервера |
| Измерения | **Globalping API v1** через серверный аккаунт и собственный httpx-клиент. RIPE Atlas — интерфейс `MeasurementProvider`, реализация в Phase 2 | 1 640+ ASN `[V]`; $1 = 4 000 тестов `[V]` | cousteau/sagan (GPLv3); собственные probes; оркестрация браузеров; OAuth per-user в MVP |
| Аутентификация | **OIDC + PKCE (Google); OAuth 2.0 + PKCE (GitHub)** — GitHub не реализует OIDC и не выдаёт ID-токенов `[V]`, личность — `GET /user` по access token, ключ — числовой `id`; PKCE у GitHub — с 2025-07-14 `[V]` (ревизия 4, ч. 2, S6-05); серверные сессии в PG; cookie `__Host-`, `SameSite=Lax` | RFC 9700 `[V]` | JWT в localStorage; пароли; анонимные измерения |
| Поиск | PG `pg_trgm` + GeoNames (cities5000 — автокомплит, cities500/1000 — привязка) + LPM | p95 ≤ 100 мс `[E]` | Elasticsearch/OpenSearch; Photon (95 ГБ, 64 ГБ RAM `[V]`); Pelias; Nominatim self-host |
| Хостинг | **Ревизия 4, ч. 2 (S6-01):** prod — **2 × Hetzner AX42** (8 ядер, 64 ГБ ECC, 2 × 512 ГБ NVMe, €99/мес + €49 setup `[V]`) в одном парке (HEL1 или FSN1): app-хост и data-хост, связь — vSwitch `[U]` или WireGuard между хостами; staging (24/7), еженедельный restore-test и DR — **DigitalOcean** (EU) `[V]`. Вся линейка Hetzner Cloud (CX, CAX, CPX, CCX) на 2026-12-15 «currently unavailable» `[V]`. **Docker Compose (dev) + Kamal 2.12.x (staging, prod; kamal-proxy)** `[V]` | Дешевле PaaS `[E]`. Zero-downtime с одним экземпляром `[V]`. 64 ГБ снимают риск памяти data-VM (S5-68) и эфемерную ingest-VM; app и data — в одной площадке (RTT < 1 мс). Ветка — всё на DO (условие №16) | Kubernetes/ArgoCD; PaaS; AWS/GCP (×2–2,5 по цене `[E]`); managed PG |
| Бэкапы | **pgBackRest 2.60.x**: repo1 — Hetzner Object Storage, repo2 — другой провайдер. WAL-G — план Б `[V]` | PITR, хранение 14 дней `[E]`; еженедельный restore-test на DigitalOcean — он же репетиция DR (ревизия 4, ч. 2, S6-03) | Бэкап у одного провайдера |
| Наблюдаемость | OpenTelemetry SDK + Grafana Alloy → Grafana Cloud Free (10k серий, 14 дней `[V]`); Sentry SaaS; Healthchecks; внешний uptime-пробник | Бесплатно; внешняя точка наблюдения | SigNoz (ещё один ClickHouse-стек); self-host Sentry; LGTM сразу |
| Сеть и egress | cloudflared → kamal-proxy; приватная связь app-хоста и data-хоста — vSwitch Hetzner `[U]` или WireGuard (ревизия 4, ч. 2, S6-01); forward-proxy **Squid** с allowlist доменов на роль (ратифицирован, S6-06); SSH — Cloudflare Access через тот же Tunnel (ревизия 4) | Docker не умеет egress-allowlist по доменам (SECURITY-9, DEVOPS-5); Squid даёт ACL по исходной сети роли | Прямой выход контейнеров в интернет; tinyproxy (нет ACL по роли); отдельный WireGuard-хаб (нужен входящий порт); relying party RPKI в MVP (ревизия 4) |
| CI/CD | GitHub Actions → GHCR → Kamal. Миграции expand/contract отдельным one-off контейнером (Alembic `[E]`) | D-25 | Ручной деплой; миграции при старте `api` |
| Секреты и цепочка поставок | SOPS + age, gitleaks, Renovate, OSV/Trivy, SBOM | security §14 | Секреты в репозитории или в env-файлах |

---

## 2. Архитектура

### 2.1. Стиль

**Modular monolith с runtime-ролями.** Одна кодовая база и один Docker-образ запускаются в нескольких ролях. Между ролями нет синхронных RPC — только очередь procrastinate на PG и `NOTIFY`. **Прямого выхода в интернет нет ни у одного контейнера** (ревизия 4, S5-31): HTTP(S)-вызовы наружу — только через egress-proxy с allowlist доменов на роль; к источникам данных ходит только `ingest`, к провайдерам измерений — только `integrations`, платформенные вызовы (OIDC, Turnstile, DoH, Sentry, Healthchecks) — роль, которой они нужны; не-HTTP исключения (`cloudflared`, pgBackRest) перечислены поимённо. Эволюция:
- тяжёлый ingest выносится на отдельный хост в той же площадке по триггеру №18 (ревизия 4, ч. 2, S6-01: на app-хосте AX42 с 64 ГБ эфемерная VM в базе не нужна; Hetzner Cloud почасово недоступен `[V]`);
- роли `stream` и `martin` появляются в Phase 2;
- отдельный нативный ingest-сервис — только по условию №30: после эфемерной VM (№18) и ступеней D-26 (№6) (ревизия 4; триггеры backend §3.6 не действуют).

### 2.2. Модули (bounded contexts)

| BC | Пакеты | Владеет данными (схема БД) | MVP |
|---|---|---|---|
| BC1 Source Registry & Ingestion | `sources`, `ingest` | `data_source`, `dataset_version` (версия одного источника), `ingest_run`, `license_profile`, `license_grant`, `artifact`, `artifact_lineage`; `data_release` — выпуск данных запроса (`meta.dataset_version`), `license_policy_state` — `policy_epoch` (ревизия 4) | 1a |
| BC2 Infrastructure Catalog | `catalog` | `ixp`, `ixp_lan_prefix`, `ixp_lan_member` (адрес участника → ASN), `facility`, `city`, `country`, `cable`, `landing_point`, `external_id`, `entity_claim`. До grant PeeringDB — только из IX-F allowlist (FR-1) | 1a; слои — по гейтам C-04 и C-07′ |
| BC3 Routing Intelligence | `routing` | `vantage_peer`, `rib_version` (реестр, logged) и UNLOGGED-указатель `current_rib_version`, `rib_view_v{N}`, `as_path_v{N}`, `rib_prefix_v{N}`, `prefix_origin`, `as_adjacency` (таблицы с интервалами `valid` — только BC3), `as_rel` (пусто до Phase 2), `org_group`, `rpki_vrp` (ревизия 4); изолированные схемы `qa_caida` и `qa_pdb` (владелец — QA-роль) | 1a |
| BC4 Measurement | `measurements`, `integrations` | `measurement`, `measurement_event`, `measurement_hop`, `provider_account`, `credit_ledger`, `target_policy`, `opt_out` | 1b |
| BC5 Geolocation & Path Inference | `geo`, `physical` | `ip_geo_dbip` (гео конечных точек), `cloud_region_metro` (таблица «код региона → метро» и AS провайдеров), `hop_geo`; пакет Phase 1.5 «Геокалибровка»: `geo_reference` (эталонный набор), `geo_method_calibration`, `calibration_pair` типа `geo` (совместно с BC3), `ixp_member_locality`, `probe_position_check` (R2-1, R3) | `ip_geo_dbip` — 1a; `cloud_region_metro` и `hop_geo` (только `radius_basis = rtt_bound`) — 1b; эталон, калибровка и оба кеша — Phase 1.5 (R3); `physical` — Phase 1.5 (синхронизировано в ревизии 4) |
| BC6 Route Analysis & Comparison | `routes` | `route_snapshot`; `RouteSet` вычисляется и не хранится | 1a |
| BC7 Temporal History | `history` | `watchlist`, `path_epoch` (путь `asns int[]` + `path_hash`) и логика диффа; интервалы `as_adjacency` и `prefix_origin` — данные BC3, читаются через его интерфейс (ревизия 4) | сбор — 1a; интерфейс — Phase 2 |
| BC8 Map Delivery | `tiles` | сборка PMTiles по классам; манифест | 1a |
| BC9 Search | `search` | триграммные индексы, GeoNames | 1a |
| BC10 Identity & Workspace | `identity` | `app_user`, `session`, `consent_record`, `quota`, `api_key` (механизм) | 1b |
| BC11 Platform Edge | `edge` | `rate_limit_gcra` (UNLOGGED), `idempotency_key`, `audit_event`, продуктовые счётчики | 1a |

**Правила границ:**
- модуль владеет своей схемой;
- чужие данные читаются только через публичный интерфейс модуля или read-модель;
- роль БД — на runtime-роль (login-роль); внутри `api` модули разделяются пулами или `SET LOCAL ROLE` — это граница кода, а не безопасности (FR-15(а); SECURITY-9; синхронизировано в ревизии 4);
- у ролей prod (`api`, `worker-*`, роль модуля `routing`) нет доступа к `qa_caida` и `qa_pdb` (ROUTING-14, FR-1). Читает их только QA-роль; наружу выходят только агрегированные метрики, а не значения. QA-роль читает prod-таблицы только на чтение и по перечню (`as_adjacency`, `prefix_origin`, `org_group`): направление данных — только prod → QA (ревизия 4, S5-64). Агрегаты по PeeringDB до grant — только для внутренних решений, не для публикации (R2-3).

Границы проверяют архитектурные тесты в CI (architect §3.6.4).

### 2.3. Runtime-роли

| Роль | Назначение | Размещение и ресурсы | Фаза |
|---|---|---|---|
| `api` | FastAPI, stateless. **Один контейнер, N процессов uvicorn** (стартово 2–3 `[E]`). В каждом процессе — граф AS текущей `graph_version` (rustworkx или компактный CSR, ревизия 4) | app-VM; `mem_limit` и `cpus`, `oom_score_adj` в защиту `api` | 1a |
| `worker-ingest` | MRT (набор путей и топологический набор), каталоги, RIB-вид, интервалы истории, сборка PMTiles. Регистрирует периодические задачи procrastinate (роли `scheduler` нет, BACKEND-9) | app-VM с cgroup-лимитами, `concurrency=1` для тяжёлых очередей, окна вне пика. По триггеру — на эфемерную почасовую VM | 1a |
| `worker-measure` | **Единственная** роль с ключами провайдеров: очередь `measure-globalping`, опрос результатов, ledger | app-VM, отдельная docker-сеть `internal`, выход только через `egress-proxy` | 1b |
| `egress-proxy` | Forward-proxy **Squid** с `CONNECT`-allowlist доменов **на роль** (ACL по исходной docker-сети) и журналом; прямой выход запрещён nftables; не-HTTP исключения — только `cloudflared` и pgBackRest (ревизия 4) | app-VM | 1a |
| `cloudflared` | Cloudflare Tunnel до kamal-proxy; SSH через Cloudflare Access к app-VM и по приватной сети к data-VM (ревизия 4); входящих портов нет | app-VM | 1a |
| `kamal-proxy` | Zero-downtime деплой (health check → переключение → дренирование) `[V]` | app-VM | 1a |
| `alloy` | Агент метрик, логов и трейсов с маскированием IP | обе VM | 1a |
| `postgres` | PG 18 + PostGIS; pgBackRest — в том же кастомном образе (`archive_command` исполняет процесс PG); полные и дифф-бэкапы запускают таймеры хоста через `docker exec` (ревизия 4) | data-VM (accessory вне обычного цикла деплоя) | 1a |
| `stream` | RIS Live | Phase 2, только при требовании алертов < 15 мин (C-09) | Phase 2 |
| `martin` | Динамические тайлы | Phase 2 | Phase 2 |
| `valkey` | GCRA и кеш | только по триггерам C-06 (D-05) | по триггеру |

Роли `rpki-rp` в MVP нет: VRP — суточный снимок архива RIPE NCC, его берёт `worker-ingest` через egress-proxy (ревизия 4, S5-31; ветка — условие №36).

**Триггер выноса тяжёлого ingest** на отдельный хост в той же площадке (PERFORMANCE-4, BACKEND-8, DEVOPS-6; до ревизии 4, ч. 2 — «эфемерная VM») — любое из условий `[E]`; измеряется вне окон деплоя, деплой Kamal в окна ingest запрещён (ревизия 4, S5-70); на app-хосте 64 ГБ порог RSS 75% ≈ 48 ГБ в MVP недостижим (S6-01, S6-07):
- p95 `api` в окно ingest > 1,5× нормы;
- RSS app-VM > 75%;
- топологический набор по всем peer'ам дольше 2 ч.

### 2.4. Потоки данных

1. **Чтение карты.** Браузер получает канонический манифест `current.json` из R2 через CDN (`max-age=60`, `stale-while-revalidate=60`, `stale-if-error` ≤ 4 ч; ревизия 4, S5-32) и подключает PMTiles-источники:
   - basemap — через Worker с Cache API;
   - overlay-классы — из R2 за CDN.

   Origin в чтении карты не участвует: при его недоступности карта работает. `GET /v1/map/layers` — та же запись манифеста в конверте API для API-клиентов и тестов; SPA её не вызывает.
2. **Логический маршрут.** `GET /v1/routes?a=&b=&kinds=` → `api`:
   1. фиксирует выпуск данных (`dataset_version` = `release_id` выпуска `data_release`, ревизия 4) на время запроса;
   2. разрешает конечные точки (D-27): LPM по `rib_prefix_v{N}`;
   3. выбирает уровень подстановки S0–S4;
   4. читает строки `rib_view_v{N}` для pfx(B) по нужным peer'ам;
   5. собирает `LOGICAL_OBSERVED` с provenance, confidence и representativeness.

   Ответ — `RouteSet` с детерминированным обратимым `route_id` и CDN-кешем по `Cloudflare-CDN-Cache-Control` (`s-maxage` не используется, ревизия 4). Ответ одинаков для всех пользователей. Внешних вызовов в синхронном пути нет.
3. **Измерение.** `POST /v1/measurements` (IP-литерал, пресет, согласие) → TargetPolicy (D-11; «цель в RIB» — по logged `prefix_origin`, ревизия 4). Резерв квоты, запись `measurement` и defer задачи идут **одной транзакцией psycopg** → 202 + `Location`. Дальше:
   1. `worker-measure` через egress-proxy обращается к Globalping;
   2. опрос идёт цепочкой коротких задач `schedule_in`;
   3. нормализация: IP→AS по правилу D-11 (IXP LAN из IX-F allowlist → `prefix_origin` выпуска на момент завершения → iptoasn; флаг `UNCONFIRMED_HOP_AS`); `hop_geo` по профилю MVP — диск только `rtt_bound` от probe-якоря (метро облачного региона), hop из LAN IXP — подпись IXP без позиции, PTR — из результата Globalping; у каждого значения — `source_set`. Калиброванный каскад — Phase 1.5 (FR-1, R2-2, R3-1, R3-2; синхронизировано в ревизии 4);
   4. `measurement_event` + `NOTIFY` → SSE или polling;
   5. settle или refund в ledger.
4. **Обновление данных.** Периодическая задача → `worker-ingest`:
   1. скачивание MRT через egress-proxy;
   2. парсинг с фильтрами на стороне Rust;
   3. `COPY` в `rib_view_v{N+1}` (UNLOGGED), дифф интервалов истории;
   4. индексы и `ANALYZE`; валидация объёма и целостности;
   5. атомарная смена UNLOGGED-указателя `current_rib_version`, запись выпуска `data_release` и `NOTIFY`;
   6. процессы `api` в фоне загружают новый граф — только если сменилась `graph_version` — и подменяют ссылку;
   7. сборка изменившихся PMTiles-классов → R2 → новый `current.json` (ревизия 4).
5. **Отзыв источника.** Истёк или отозван `license_grant`, либо изменились условия (license watch) → пересчёт эффективной политики → по `artifact_lineage` находятся затронутые артефакты. Затем:
   - файл исключается из манифеста (`current.json` перезаписывается, purge его URL), удаляется из R2, делается purge URL тайлов и snapshot'ов по `artifact_lineage` (≤ 4 ч);
   - растёт `policy_epoch`: меняются ETag и ключи слоя кеша L1 (ревизия 4);
   - сериализаторы API скрывают поля;
   - помечаются snapshot'ы;
   - пишется запись в audit;
   - полное отключение источника — ≤ 1 рабочий день.
6. **Наблюдаемость.** OTel и Alloy → Grafana Cloud (IP замаскированы); ошибки → Sentry без PII; heartbeat'ы задач → Healthchecks; внешний uptime-пробник → `/readyz`, `/health/data`.

### 2.5. Диаграмма верхнего уровня

```mermaid
flowchart LR
  subgraph Client["Браузер: desktop / mobile"]
    SPA["SPA: React + MapLibre GL JS<br/>маршруты, сравнение, панели"]
  end

  subgraph CF["Cloudflare"]
    EDGE["DNS + WAF + CDN<br/>единый origin"]
    PAGES[("Pages: статика SPA")]
    WRK["Worker: PMTiles basemap<br/>Cache API"]
    R2[("R2: PMTiles по классам<br/>base / open / ixf / pdb / cables<br/>канонический манифест current.json")]
    TUN["Tunnel"]
    TS["Turnstile"]
  end

  subgraph AppVM["Hetzner app-VM: один образ, runtime-роли"]
    CFD["cloudflared"]
    KP["kamal-proxy"]
    API["api: uvicorn x N<br/>REST /v1 + SSE, граф AS в памяти"]
    ING["worker-ingest<br/>MRT, каталоги, RIB-вид,<br/>PMTiles, периодика"]
    MEAS["worker-measure<br/>ключи провайдеров, ledger"]
    EGR["egress-proxy: Squid<br/>allowlist доменов на роль"]
    ALY["alloy"]
  end

  subgraph DataVM["Hetzner data-VM, приватная сеть"]
    PG[("PostgreSQL 18 + PostGIS<br/>схема на модуль, procrastinate,<br/>RIB-вид UNLOGGED, GCRA UNLOGGED,<br/>ledger, сессии, audit")]
    BR["pgBackRest"]
  end

  EPH["Эфемерная ingest-VM<br/>по триггеру"]
  OS1[("Hetzner Object Storage<br/>MRT-кеш до 72 ч, repo1")]
  OS2[("Второй провайдер<br/>repo2, невосстановимые объекты,<br/>WORM-выгрузка audit")]

  subgraph Ext["Внешние источники: license_profile + grants"]
    BGP["RIS MRT, RouteViews MRT"]
    CAT["GeoNames, Natural Earth, DB-IP,<br/>RIR stats, RDAP, iptoasn,<br/>VRP: суточный архив RIPE NCC,<br/>IX-F allowlist; PeeringDB — только qa_pdb до grant;<br/>TeleGeography по лицензии"]
  end

  GP["Globalping API<br/>после письма G0-2"]
  ATL["RIPE Atlas<br/>Phase 2"]

  subgraph Obs["Наблюдаемость"]
    GC["Grafana Cloud Free"]
    SEN["Sentry, Healthchecks"]
    UP["Внешний uptime-пробник"]
  end

  subgraph CICD["CI/CD"]
    GHA["GitHub Actions"]
    GHCR[("GHCR")]
  end

  SPA --> EDGE
  EDGE --> PAGES
  EDGE --> WRK
  WRK --> R2
  EDGE --> R2
  EDGE --> TUN
  TS -.-> EDGE
  TUN --> CFD
  CFD --> KP
  KP --> API
  API --> PG
  ING --> PG
  MEAS --> PG
  PG -->|"задачи, NOTIFY"| ING
  PG -->|"задачи, NOTIFY"| MEAS
  ING --> EGR
  MEAS --> EGR
  EGR --> BGP
  EGR --> CAT
  EGR --> GP
  EGR -.-> ATL
  EGR -->|"MRT-кеш"| OS1
  EGR -->|"новые PMTiles, current.json"| R2
  API -->|"OIDC, Turnstile, DoH"| EGR
  ING -.->|"тяжёлые задачи"| EPH
  EPH -.-> PG
  BR --> OS1
  BR --> OS2
  ALY -.->|"через egress-proxy"| GC
  EGR -.->|"Sentry, Healthchecks"| SEN
  UP -.-> EDGE
  GHA --> GHCR
  GHA -.->|"эфемерный overlay-ключ, Kamal"| KP
```

**Ревизия 4, ч. 2 (S6-01):** на диаграмме «app-VM» и «data-VM» — выделенные серверы Hetzner AX42 в одном парке (vSwitch или WireGuard вместо «приватной сети»); узла «Эфемерная ingest-VM» в базе нет (вынос `worker-ingest` — по условию №18 на отдельный хост); staging, restore-test и DR — DigitalOcean; «эфемерный overlay-ключ» CI заменён service token Cloudflare Access (ревизия 4, S5-70).

### 2.6. Fitness functions (CI)

- Архитектурные тесты зависимостей модулей; роли prod не читают `qa_caida` и `qa_pdb`.
- Контрактные тесты: каждый ответ маршрута содержит `kind`, `provenance`, `confidence`, `representativeness`, `dataset_version`. Нет смешанных `kind` в одном сегменте.
- **Тест реестра лицензий на уровне значений** (BACKEND-10, DATA-11, FR-1):
  - каждое публичное значение несёт `source_set` — множество источников-предков (раздел 3.5);
  - класс вывода (`per_object` — карточки и маршруты; `aggregate`; `bulk` — PMTiles, списки, экспорт) должен входить в разрешённые классы **каждого** предка по эффективной политике;
  - источник с `display_scope ∈ {none, internal}` не может быть предком ни одного публичного эндпоинта, PMTiles-класса, экспорта или snapshot'а — ни полем, ни производным значением (позиция и радиус hop'а, ASN hop'а, группа организаций, калибровочный коэффициент).
- **Тест невмешательства** (FR-1): публичные ответы, PMTiles, экспорт и snapshot'ы эталонного набора запросов собираются дважды — с источниками `none`/`internal` в фикстуре и без них.
  - Результаты должны совпасть побайтно после нормализации случайных идентификаторов (`snap_id`, `measurement_id`) и временных меток (R2-6).
  - Эндпоинты реестра источников (`/v1/sources`, страница атрибуции) законно перечисляют непубличный источник со статусом «не показывается». Они сравниваются по отдельному правилу: допустимое различие — только строки источников `none`/`internal` с этим статусом (R2-6).
  - Фикстура содержит **синтетические** записи с `data_source = peeringdb`, которые выиграли бы в каскаде геолокации и в коррекции IP→AS. Реальные записи PeeringDB в репозиторий не попадают (R2-3).
- **Контрактный тест профиля геопроекции MVP** (ревизия 3, R3-1, R3-2): ни у одного hop'а нет диска, кроме `radius_basis = rtt_bound` от probe-якоря (`position_basis = cloud_region`) с радиусом ≤ 300 км. Hop из LAN IXP не получает позицию в городе IXP. Позиция по rDNS и DB-IP не рисуется (раздел 5.6, профиль MVP). Критерий выхода 1b.
  **Ревизия 4, ч. 2 (S6-31, S6-29): тест проверяет правильность, а не только верхнюю границу.** Для каждого диска: (1) `position_basis = cloud_region`, `radius_basis = rtt_bound`; (2) центр равен метро региона `cloud_region_metro[tag]`; (3) `radius_km` = 100 × RTT_min + `u_anchor_km` региона с допуском округления ≤ 1 км, RTT_min — из того же результата MTR; (4) `radius_km` ≤ 300, иначе диска нет и `reason_code = GEO_RADIUS_TOO_LARGE`; (5) ни одной позиции по rDNS, DB-IP или заявленной позиции probe; ни одного центра в городе IXP — hop из LAN IXP получает диск по тем же правилам, что любой hop, и подпись IXP. (6) Золотой набор записанных MTR (якорь, не-якорь, IXP-hop, граница RTT_min = 2 мс) с ожидаемым выходом. DDL `hop_geo` держит CHECK (`center IS NULL OR (position_basis = 'cloud_region' AND radius_basis = 'rtt_bound' AND radius_km <= 300)`) — для профиля MVP; в Phase 1.5 расширяется миграцией.
- **Регрессия правильности геолокации** (FR-2, R2-1) — с калиброванным профилем Phase 1.5 (ревизия 3): на замороженной **hold-out** части эталона — она не участвовала в подборе `k_m` — каждая допущенная пара (`method`, `hop_class`) держит порог своей проверки: ≥ 90% для проверки радиуса, ≥ 95% для проверки грубых ошибок (раздел 5.6).
- Тест отзыва: имитация отзыва → артефакты пересобраны без источника, манифест обновлён (DATA-3). **Ревизия 4 (IR15-3):** тест проходит и путь доставки. В CI: после имитации отзыва растёт `policy_epoch`, меняется ETag, запрос с `If-None-Match` получает 200 без отозванного значения, ключ слоя кеша L1 сменился. На staging через edge — учения перед выходом 1a и раз в квартал: отозванное значение не отдаётся через CDN дольше SLA (тайлы ≤ 4 ч, источник ≤ 1 рабочего дня).
- Контрактный тест заголовков кеша (ревизия 4, S5-30): ни один ответ не содержит `s-maxage`; CDN-TTL задаётся только в `Cloudflare-CDN-Cache-Control`; `stale-if-error` ≤ 14400 с.
- size-limit для двух метрик JS, Lighthouse CI, регрессия p95 на эталонном наборе запросов.
- Тестовый набор антимеридиана и визуальная регрессия (D-30).

---

## 3. Данные

### 3.1. Хранилище для каждого класса данных

| Класс данных | Хранилище и структура (MVP) | Ключевые правила | Триггер пересмотра |
|---|---|---|---|
| Геообъекты (IXP, facility, город, страна, кабель, landing point) | PostGIS `geometry(…,4326)` + явные касты в `geography` для метров; GiST; `pg_trgm` | Обязательные `geo_precision`, `accuracy_radius_m`, `geo_source`, `geo_confidence`. `geom_display` с разрезом по антимеридиану (DATA-12). IXP — мультиточка площадок, точность `metro` (GEOSPATIAL-5) | Нет |
| AS, префиксы, origin | `asn bigint`; `prefix cidr` + GiST `inet_ops`; `prefix_origin` (интервалы `valid tstzrange`, ключ — суррогатный `prefix_id bigint`, неперекрытие — EXCLUDE через `btree_gist`; ревизия 4) | LPM `prefix >>= $ip ORDER BY masklen(prefix) DESC LIMIT 1`; pytricia для батчей | LPM > сотен тысяч IP/с → compiled trie |
| **Наблюдаемые пути (RIB-вид)** | UNLOGGED-таблицы на версию: `rib_view_v{N}`, `as_path_v{N}`, `rib_prefix_v{N}`; UNLOGGED-указатель `current_rib_version` (D-26; ревизия 4) | Не в WAL и не в бэкапе `[V]`. После сбоя или restore указатель очищается вместе с таблицами; версия помечается `lost` и пересобирается. Пока текущей версии нет, маршруты отвечают `DATA_REBUILDING`, а `/readyz` проверяет только БД (FR-13, исправлено в ревизии 2) | SP-03: > 10 ГБ на версию, сборка > 30 мин или p95 БД-части > 50 мс в окне сборки (ревизия 4) → сокращение сессий или (peer, origin AS) + исключения |
| Смежность и отношения AS | `as_adjacency` (наблюдение): пара AS, `valid daterange`, `n_collectors`, `n_peers`, `first_seen`, `last_seen`, `position_stats`. `as_rel` (Phase 2): `rel_type` ∈ {`p2p`, `a_provider_of_b`, `b_provider_of_a`, `s2s`, `unknown`}, `algorithm_version`, `confidence` | Санитизация до записи (ROUTING-5, DATA-7). `as_rel` пуста до Phase 2 | Граф > 10 млн рёбер по многим датам |
| Сетевые связи | VIEW над типизированными таблицами. Агрегаты страна↔страна и город↔город — Phase 2 (MV → `agg-*.pmtiles`) | Географическая дуга — только через общий IXP или facility, как `link_geo_hint` (`geometry_kind = schematic`, `evidence` ∈ {`shared_ixp`, `shared_facility`}) с confidence ≤ Low; `projection` — только представление в `compare` (FR-4). **Никогда** по стране регистрации AS (IR-4) | — |
| История | Интервалы `as_adjacency` и `prefix_origin` (дифф снимков); `dataset_version`, `ingest_run`; SCD2 справочников; `path_epoch` (путь `asns int[]` + `path_hash`, ревизия 4) только для watchlist; сырьё PeeringDB (без `poc`) — до grant только QA-бакет `qa_pdb` (FR-1) | Разрешение показывается в UI: `prefix_origin` — 8 ч (набор путей), `as_adjacency` — 24 ч (топологический набор, D-12; FR-11). Updates — Phase 1.5, backfill — Phase 2 (раздел 3.4) | ClickHouse по порогам data §3.5 (> 10⁹ строк/мес, > 300–500 ГБ, p95 > 2 с) |
| Измерения | `measurement`, `measurement_event`, `measurement_hop`, `hop_geo` (ключ hop'а — `measurement_id`, `result_index`, `hop_idx`); сырой `jsonb` хранится 90 дней, затем сводка навсегда — **без `user_id`**; связь «пользователь — измерение» ≤ 12 мес. (ревизия 4, S5-74) | ≈ 0,3 млн измерений — верхняя граница хранения, не прогноз (ожидаемо ≈ 13,5–27 тыс. за 90 дней, ревизия 4); ≈ 10⁷ строк `measurement_hop` за 90 дней `[E]` (FR-10). Секционирование `measurement_hop` по месяцу или агрегация — решение в `06-database-design.md`. Нормализация фиксируется по `dataset_version` на момент завершения | > 10⁷ строк → секции по месяцу |
| Результаты маршрутов | `RouteSet` не хранится: детерминированный обратимый `route_id` (спецификация закодирована в нём, ревизия 4), HTTP/CDN-кеш. `route_snapshot` — самодостаточный `jsonb` (`RouteResult`, упрощённая геометрия, `provenance[]`, `license_profile` на момент создания) | Срок хранения и purge при отзыве (DATA-2); `snap_id` ≥ 128 бит | — |
| Калибровка | `calibration_pair` с `pair_kind` ∈ {`path`, `geo`} (ROUTING-12, FR-2); `geo_reference` — эталонный набор E1–E5 с разбиением `fit` / `holdout`; `geo_method_calibration` — `k_m` и уровень проверки на пару (`method`, `hop_class`) и версию; кеши `ixp_member_locality` (класс `local` / `remote` / `undetermined` адреса участника IXP) и `probe_position_check` (результат проверки позиции probe) (R2-1) | С ревизии 3 эталон, коэффициенты, поток пар типа `geo` и оба кеша — пакет Phase 1.5 «Геокалибровка» (раздел 5.6); в MVP пишется только `calibration_pair` типа `path`. Эталон строится только из источников, допустимых для публичного вывода: коэффициент — производное значение, его предки проверяет тест lineage (раздел 2.6). Кеши обновляются раз в месяц, срок действия записи — 30 дней | Пара ниже порога своей проверки → пересчёт `k_m` или отключение пары; n < 100 за 90 дней → пара не рисуется (раздел 5.6) |
| Сырые загрузки | Hetzner Object Storage: последние 1–2 цикла набора путей + последний топологический набор, не дольше 72 ч | Архивы — у RIS и RouteViews; пересборка RIB-вида после сбоя — из кеша | — |
| Невосстановимые объекты | Снимки справочников (PeeringDB без `poc` — после grant; до него снимки лежат только в `qa_pdb` и перезагружаемы), архив сводок измерений, эталонный набор геолокации, ключи шифрования | Репликация во второй провайдер с ключами без права удаления; restore-test проверяет наличие и checksum (DEVOPS-7) | — |
| Реестр источников и лицензий | `data_source`, `dataset_version`, `license_profile`, `license_grant`, `artifact`, `artifact_lineage` (D-29) | Эффективная политика проверяется в ETL, тайлах, API, экспорте, snapshot'ах | — |
| Платформенные | `app_user`, `session`, `consent_record`, `quota`, `credit_ledger`, `idempotency_key`, `rate_limit_gcra` (UNLOGGED), `audit_event` (append-only + суточная WORM-выгрузка), `opt_out` | Сессии и квоты — только в PG (SECURITY-8) | Valkey — по триггерам D-05 |
| QA | Изолированные схемы `qa_caida` и `qa_pdb` (FR-1) | Нет доступа у ролей prod; QA-роль читает prod-таблицы только на чтение и по перечню (направление prod → QA, ревизия 4); наружу из схем — только агрегированные метрики. `qa_pdb` наполняется только при **положительном** заключении юриста в SP-01 о QA-использовании PeeringDB или после письма PeeringDB: AUP запрещает хранение в retrieval system без разрешения `[V]` (R2-3). Агрегаты по PeeringDB до grant — только для внутренних решений, **не публикуются** (в том числе на странице «Как мы измеряем»); правило публикации агрегатов CAIDA — раздел 5.9 | `license_grant` PeeringDB → данные переходят в `catalog` с политикой `pipeline` |

### 3.2. Ключевые сущности

Предварительный список ТЗ §5.3 скорректирован по итогам исследования.

| Сущность | Таблица | Назначение |
|---|---|---|
| AutonomousSystem | `autonomous_system` | AS: `as_name` (iptoasn, provenance), страна регистрации (справочно), `org_group_id`, transit degree |
| OrgGroup | `org_group` | Группа держателя ресурсов по opaque-id RIR внутри одного RIR; имя — из RDAP после проверки условий RIR в SP-01, до неё — имя AS из iptoasn (D-28, FR-14). `source_set` без PeeringDB до grant (FR-1) |
| IPPrefix / PrefixOrigin | `ip_prefix`, `prefix_origin` | Префиксы и интервалы origin (MOAS — несколько строк) |
| VantagePeer | `vantage_peer` | Сессия коллектора: `collector`, `peer_asn`, `peer_ip`, AFI, full-feed, набор (`path` / `topology`) |
| RibVersion | `rib_version` | Версия RIB-вида: статус, время дампа по коллектору, счётчики, checksum |
| AsPath, RibViewRow | `as_path_v{N}`, `rib_view_v{N}` | Интернированные AS-пути; строки «peer × prefix → path_id» с `originated_at` и флагами |
| AsAdjacency | `as_adjacency` | Наблюдаемая смежность, позиционная статистика (`left/right`), видимость |
| RpkiVrp (ревизия 4) | `rpki_vrp` | Суточный снимок VRP по каждому из 5 TAL (архив RIPE NCC) с датой источника; ROV — informational |
| AsRelationship | `as_rel` | Инферированное отношение — Phase 2 |
| InternetExchange, IxpLanPrefix, IxpLanMember | `ixp`, `ixp_lan_prefix`, `ixp_lan_member` | IXP (мультиточка площадок); LAN-префиксы и адреса участников с ASN для разметки hop'ов и IP→AS. Источник до grant PeeringDB — только IX-F allowlist: `vlan[].ipv4/ipv6.prefix`, `connection_list[].vlan_list[].ipv4/ipv6.address` → `asnum`, route server — `services[].type = ixrouteserver` `[V]`. PeeringDB `ixpfx`/`netixlan` — после grant (FR-1) |
| DataCenter (Facility) | `facility` | Площадка (PeeringDB по `display_scope`; при лицензии — TeleGeography) |
| City, Country | `city`, `country` | GeoNames (`name_ru` из `alternateNamesV2`), Natural Earth |
| SubmarineCable, CableLandingPoint | `cable`, `landing_point` | Только по лицензии (C-04); `valid_until` |
| NetworkConnection | VIEW `network_connection` | Объединённое представление связей; агрегаты — Phase 2 |
| BGPRoute (наблюдаемый) | — | Не хранится отдельно: строка RIB-вида + `as_path` |
| PathObservation | — | Конверт ответа (раздел 5.1); не таблица |
| Measurement (TracerouteResult / NetworkMeasurement) | `measurement`, `measurement_hop`, `measurement_event` | Запрос, провайдер, `provider_account_id`, `credits_cost`, `vantage_point` (без `probe_id`), статус, hop'ы, сырой `jsonb`. У hop'а — `asn` и `ip_asn_source` ∈ {`ixf`, `rib`, `iptoasn`; `pdb` — только после grant} (FR-1) |
| HopGeo | `hop_geo` | `measurement_id`, `result_index`, `hop_idx` (ключ, ревизия 4), `method`, `hop_class` ∈ {`ixp_lan`, `backbone`, `access`, `dc_cloud`}, `radius_raw_km`, `radius_km` (итоговый), `radius_basis` ∈ {`calibrated`, `rtt_bound`, `gross_floor`}, `calibration_version`, `source_set`, `confidence`, `geo_dataset_version` — часть результата, не атрибут IP (FR-1, FR-2, R2-1) |
| GeoReference, GeoMethodCalibration | `geo_reference`, `geo_method_calibration` | Эталонные позиции классов E1–E5 с `r_ref`, `hop_class`, частью разбиения (`fit` / `holdout`, группами) и `source_set`. Калибровка — на пару (`method`, `hop_class`) и версию: уровень проверки (`radius` / `gross`), `k_m`, `n` hold-out, доля и интервал Wilson, доля «не определено» для E5 (раздел 5.6, FR-2, R2-1) |
| CalibrationPair | `calibration_pair` | `pair_kind = path`: утверждение (S/L-уровень) ↔ наблюдение (traceroute). `pair_kind = geo`: hop (`method`, `hop_class`, `radius_raw_km`, `radius_km`, `calibration_version`) ↔ независимый эталон (`ref_class`, `check_kind` ∈ {`radius`, `gross`}, `r_ref`, расстояние или исход E5, попадание) |
| IxpMemberLocality | `ixp_member_locality` | Адрес участника IXP из IX-F allowlist → `local` / `remote` / `undetermined`, город попадания, RTT_min, число probes, способ (ping / MTR / пассивно), `checked_at`, `valid_until` (30 дней). Шаг 1 каскада применяется только к `local` (раздел 5.6, R2-1) |
| ProbePositionCheck | `probe_position_check` | Ключ — кортеж метаданных probe Globalping (`city`, `asn`, `network`, координаты, теги): уникальных ID у probes нет `[V]`. Результат RTT-проверки по ориентирам, `checked_at`, `valid_until` (30 дней). Без IP probe (раздел 5.6, R2-1) |
| RouteComparison | — | Вычисляется (`compare`); хранится только внутри `route_snapshot` |
| RouteSnapshot | `route_snapshot` | Самодостаточный permalink |
| Watchlist, PathEpoch | `watchlist`, `path_epoch` | Префиксы для детальной истории; эпохи путей |
| DataSource, DatasetVersion, IngestRun | `data_source`, `dataset_version`, `ingest_run` | Происхождение и версии |
| DataRelease (ревизия 4) | `data_release` | Выпуск данных запроса: `release_id`, `rib_version`, `graph_version`, `source_versions`; значение `meta.dataset_version` и часть `route_id` |
| LicensePolicyState (ревизия 4) | `license_policy_state` | Текущий `policy_epoch` эффективной политики; входит в ETag, `meta` и ключ слоя кеша L1 |
| IpGeoDbip, CloudRegionMetro (ревизия 4) | `ip_geo_dbip`, `cloud_region_metro` | Гео конечных точек по DB-IP Lite (1a); таблица «код региона → метро» и AS провайдеров для probes-якорей (1b) |
| LicenseProfile, LicenseGrant | `license_profile`, `license_grant` | Условия и письменные разрешения (D-29) |
| Artifact, ArtifactLineage | `artifact`, `artifact_lineage` | PMTiles, MV, snapshot'ы и их источники |
| ExternalId, EntityClaim | `external_id`, `entity_claim` | Внешние ключи и конфликтующие атрибуты; в MVP создаются пустыми (DATA-4) |
| User, Session, ConsentRecord, Quota, CreditLedger | `app_user`, `session`, `consent_record`, `quota`, `credit_ledger` | Учётная запись, сессии, согласие на публичность, квоты MC, двухфазный ledger |
| ProviderAccount | `provider_account` | Аккаунт провайдера (prod/staging; в Phase 2 — BYO/OAuth) |
| AuditEvent, OptOut, IdempotencyKey | `audit_event`, `opt_out`, `idempotency_key` | Аудит, реестр отказов целей, идемпотентность |

### 3.3. ER-эскиз

```mermaid
erDiagram
  LICENSE_PROFILE ||--o{ DATA_SOURCE : governs
  DATA_SOURCE ||--o{ LICENSE_GRANT : "written grants"
  DATA_SOURCE ||--o{ DATASET_VERSION : publishes
  INGEST_RUN }o--|| DATASET_VERSION : produces
  ARTIFACT ||--o{ ARTIFACT_LINEAGE : "derived from"
  DATASET_VERSION ||--o{ ARTIFACT_LINEAGE : "used in"

  ORG_GROUP |o--o{ AUTONOMOUS_SYSTEM : groups
  AUTONOMOUS_SYSTEM ||--o{ PREFIX_ORIGIN : originates
  IP_PREFIX ||--o{ PREFIX_ORIGIN : "announced as"
  AUTONOMOUS_SYSTEM ||--o{ AS_ADJACENCY : "side a or b"
  AUTONOMOUS_SYSTEM ||--o{ AS_REL : "Phase 2"
  VANTAGE_PEER }o--|| AUTONOMOUS_SYSTEM : "peer asn"
  RIB_VERSION ||--o{ RIB_VIEW_ROW : contains
  VANTAGE_PEER ||--o{ RIB_VIEW_ROW : observes
  AS_PATH ||--o{ RIB_VIEW_ROW : "path_id"
  RIB_VERSION ||--|| DATASET_VERSION : "is a"

  INTERNET_EXCHANGE ||--o{ IXP_LAN_PREFIX : has
  INTERNET_EXCHANGE }o--o{ FACILITY : "present at"
  FACILITY }o--|| CITY : "located in"
  CITY }o--|| COUNTRY : "part of"
  SUBMARINE_CABLE }o--o{ LANDING_POINT : lands
  LANDING_POINT }o--|| CITY : near

  APP_USER ||--o{ SESSION : has
  APP_USER ||--o{ CONSENT_RECORD : gives
  APP_USER ||--o{ MEASUREMENT : requests
  PROVIDER_ACCOUNT ||--o{ MEASUREMENT : "runs under"
  MEASUREMENT ||--o{ MEASUREMENT_EVENT : emits
  MEASUREMENT ||--o{ MEASUREMENT_HOP : contains
  MEASUREMENT_HOP ||--o| HOP_GEO : geolocated
  MEASUREMENT ||--o{ CREDIT_LEDGER : "reserve, settle"
  MEASUREMENT ||--o{ CALIBRATION_PAIR : "ground truth"
  WATCHLIST ||--o{ PATH_EPOCH : tracks
  ROUTE_SNAPSHOT }o--o{ MEASUREMENT : embeds

  RIB_VIEW_ROW {
    smallint peer_id
    cidr prefix
    int path_id
    timestamptz originated_at
    smallint flags
  }
  AS_ADJACENCY {
    bigint asn_a
    bigint asn_b
    daterange valid
    int n_peers
    jsonb position_stats
  }
  LICENSE_PROFILE {
    text license_code
    jsonb display_scope
    text tile_distribution
    bool export_allowed
    bool purge_on_termination
    int retention_max_days
  }
  HOP_GEO {
    bigint measurement_id
    smallint result_index
    smallint hop_idx
    text method
    real radius_km
    real confidence
  }
```

### 3.4. История

**Собирается с MVP** (DATA-5, IR-8):
1. Интервалы `as_adjacency` и `prefix_origin` по диффу снимков. Разрешение: `prefix_origin` — 8 ч (набор путей), `as_adjacency` — 24 ч (топологический набор раз в сутки, D-12; FR-11, исправлено в ревизии 2).
2. `dataset_version` и `ingest_run` всех загрузок.
3. Собственные измерения: сводка навсегда (без `user_id`), сырьё 90 дней, связь с пользователем ≤ 12 мес. (ревизия 4). Задним числом их не восстановить.
4. SCD2 справочников. Сырые снимки PeeringDB — без `poc` и с `retention_max_days`; до grant — только в QA-бакете `qa_pdb`, в историю prod не входят (FR-1).
5. `path_epoch` по снимкам (хранит путь `asns int[]` и `path_hash`, а не `path_id`; ревизия 4) — только для watchlist: агрегированные префиксы B из запросов пользователей + top-N популярных + префиксы top-K AS. **Ревизия 4, ч. 2 (S6-40):** в MVP пишется только **журнал агрегированных префиксов B** из запросов (без `user_id`) — его задним числом не восстановить. Сам `path_epoch` строится в Phase 2 backfill'ом из RIB-архивов RIS и RouteViews с тем же разрешением 8 ч; доступность архивов за нужный период проверяет SP-07. Интервалы п. 1 остаются: это logged текущее состояние, нужное MVP (ворота «цель в RIB», IP→AS, карточки, граф), а закрытые интервалы — побочный результат того же диффа.
6. `calibration_pair` типа `path` (с 1b). Тип `geo` — с калиброванным профилем Phase 1.5 (ревизия 3); его вход — сводки измерений п. 3 с тегами probes.

**Не собирается в MVP:** события уровня updates. Архивы updates RIS (5 мин) и RouteViews (15 мин) остаются у источников `[V]` и догружаются backfill'ом в Phase 2. Отказ от updates в MVP теряет только разрешение, а не данные.

**Phase 1.5:** пакетная обработка MRT updates по watchlist каждые 15–60 мин без роли `stream` (ROUTING-11, IR-8). Объёмы — замер в SP-03 и SP-07.

**Phase 2:** интерфейс истории и time slider, backfill, RIS Live при алертах.

### 3.5. Provenance и лицензии

- **Provenance** на уровне набора и записи. Каждый ответ API несёт `meta.sources[]`, `data_as_of` по источнику, `dataset_version`, `attribution`.
- **`license_profile`** (финальный состав, INFRA-2, DATA-3, DATA-11, IR-14):
  - `license_code`, URL, редакция или дата условий, checksum текста;
  - `commercial_use`, `api_redistribution`, `share_alike`, `cite_required`, `attribution_template_id`;
  - `terminable`, `valid_until`, `purge_on_termination`, `retention_max_days`;
  - `internal_use_allowed` по режиму ∈ {`none`, `qa_only`, `pipeline`} (ревизия 1, FR-1):
    - `qa_only` — данные лежат только в изолированной QA-схеме; производные значения не покидают её, наружу выходят только агрегированные метрики качества;
    - `pipeline` — источник участвует в вычислениях prod; публичность производных значений определяет `display_scope` каждого предка;
    - PeeringDB в `commercial` до `license_grant` — `qa_only`, только при положительном заключении юриста или после письма PeeringDB; иначе — `none` (R2-3);
  - `display_scope` по режиму (`community` / `commercial`) — **множество** классов вывода ⊆ {`per_object`, `aggregate`, `bulk`} либо исключающее значение `none` или `internal`. Классы не вложены: каждый перечисляется явно; частичный grant «карточки — да, агрегаты — нет» = {`per_object`} (ревизия 4, S5-15);
  - `tile_distribution` ∈ {`static`, `api_only`, `none`};
  - `export_allowed`.
- **`license_grant`** — письменное разрешение: источник, кто выдал, оператор-получатель, ссылка на документ и хеш, дата, область (режимы, классы показа, API, экспорт), срок или условие отзыва, `review_at`.
- **Эффективная политика** = профиль ∩ действующие grants ∩ режим ∩ статус оператора (C-02). Её проверяют ETL, сборщик PMTiles, сериализаторы API, экспорт, рендер snapshot'ов и тест в CI.
- **Lineage артефактов:** `artifact_lineage(artifact_id, artifact_type, dataset_version_id)` для PMTiles, MV и snapshot'ов. В каждой `dataset_version` — `license_regime_at_collection`.
- **Lineage значений** (ревизия 1, FR-1). Производные значения, которые попадают в публичные ответы, несут `source_set` — множество `data_source_id` всех предков:
  - `hop_geo.source_set` (шаг каскада, эталон калибровки, prior);
  - `measurement_hop.ip_asn_source`;
  - `org_group.source_set`;
  - метки IXP на hop'ах;
  - узлы геометрии (`geo_source`).

  Правило: класс вывода ∈ ∩ разрешённых классов всех предков. Источники `none`/`internal` в этом пересечении дают пустое множество — значение не публикуется. Проверка двойная:
  1. при вычислении: каскад геолокации, IP→AS и группировка организаций запускаются только на источниках с `pipeline` и публичным `display_scope` в текущем режиме, поэтому результат не зависит от непубличных источников;
  2. при сериализации: значение с недопустимым `source_set` заменяется на `null` + `SOURCE_NOT_DISPLAYABLE` (fail-closed), событие пишется в audit.

  Fitness-тесты — раздел 2.6. При отзыве источника lineage значений находит затронутые измерения и snapshot'ы так же, как `artifact_lineage` — артефакты.
- **Атрибуция** генерируется по видимым слоям из манифеста. Нормативный перечень требований — infra §D.4 (RIS: логотип, ссылка, boilerplate; OSM: © и /copyright; DB-IP: ссылка на страницах с результатами; CAIDA: цитирование и отчёт о публикациях). В PNG-экспорте атрибуция впечатывается в изображение (INFRA-8).
- **Отзыв:**
  - тайлы снимаются ≤ 4 ч: манифест → удаление из R2 → purge по URL → проверка;
  - полное отключение источника ≤ 1 рабочий день;
  - бэкапы с данными отозванного источника живут не дольше срока хранения бэкапов — 14 дней `[E]`; после любого restore runbook повторяет удаление по реестру отозванных источников до открытия трафика (ревизия 4, S5-65);
  - `policy_epoch` растёт при каждом пересчёте эффективной политики; ETag, `meta.policy_epoch` и ключ слоя кеша L1 включают его (ревизия 4, S5-50).

### 3.6. Объёмы `[E]`

| Что | Объём | Основание |
|---|---|---|
| PG, постоянные данные за 5 лет | ≈ 20–35 ГБ | data §3.6.3, DATA-5 |
| RIB-вид, UNLOGGED | ≈ 7–8 ГБ на версию; при смене версии — до 2 версий одновременно | 60 IPv4 × 1,094 млн + 40 IPv6 × 0,270 млн ≈ 76,5 млн строк (ROUTING-1) |
| `route_snapshot` | ≈ 20–50 КБ на штуку; 10⁵ → 2–5 ГБ | DATA-2 |
| MRT-кеш в object storage | ≈ 20–90 ГБ (срок ≤ 72 ч) | DATA-6; отбор коллекторов в SP-03 |
| WAL-архив | Без RIB-вида: порядок постоянных изменений | ROUTING-1: logged-вариант дал бы ≥ 20 ГБ WAL в сутки |

---

## 4. API

### 4.1. Принципы

1. **Стиль.** REST, префикс `/v1`, OpenAPI 3.1, контракт первым. Frontend генерирует типы из схемы. Публичный API Phase 3 использует тот же контракт.
2. **Wire-формат** — `snake_case`. Enum `kind`: `logical_observed`, `logical_inferred` (Phase 2), `measured`, `physical_inferred` (зарезервирован). Таблица соответствия внутренним именам — в OpenAPI (BACKEND-6, FRONTEND-1). Маршруты — discriminated union (`oneOf` + `discriminator: kind`).
3. **Конверт.** Успешный ответ — `{data, meta, links}`. В `meta`: `dataset_version`, `data_as_of` по источникам, `sources[]`, `attribution`. Неприменимые метрики — `null` + машинный `reason_code`. Локализация — на клиенте.
4. **Ошибки** — RFC 9457 `application/problem+json` с расширениями `code`, `request_id`, `retry_after`, `provider`. Поле `code` берёт значение из объединения двух словарей: доменный каталог `reason_code` (§4.4, владелец — архитектор) и транспортные коды (`VALIDATION_ERROR`, `RATE_LIMITED`, `AUTH_REQUIRED`, `SERVICE_READ_ONLY` и др., владелец — `07-api-design.md`). Элементы данных несут только `reason_code` (ревизия 4, S5-53).
5. **Версионирование.** `/v1` меняется только аддитивно. Ломающие изменения — `/v2`, старая версия поддерживается параллельно.
6. **Пагинация** — курсорная. Списки по данным уровня B/C анонимам не отдаются целиком (D-29).
7. **Идемпотентность.** `Idempotency-Key` обязателен на `POST`, которые создают ресурс или тратят квоту: `measurements`, `snapshots`, `opt-out-requests`. Читающий `POST /v1/routes/compare`, `POST /v1/measurements/{id}/hide` и `/auth/*` — без ключа (ревизия 4, S5-54); хранилище — PG `idempotency_key (key, user_id, request_hash, response, expires_at)`. **Ревизия 4, ч. 2 (S6-17):** на `POST /v1/snapshots` ключ **необязателен** — повтор создаёт второй snapshot, это безвредно, лимит на IP и аккаунт сохраняется; обязателен он только на `measurements` и `opt-out-requests`. `POST /v1/snapshots/{snap_id}/hide` — без ключа.
8. **Асинхронные операции.** `202 Accepted` + `Location`, затем SSE (`/events`, replay по `Last-Event-ID` из `measurement_event`) с обязательным polling-fallback.
9. **Кеширование** по классам ответов:
   - публичные GET — CDN-TTL только в `Cloudflare-CDN-Cache-Control: max-age=60–300, stale-while-revalidate=60, stale-if-error=14400`; браузеру — `Cache-Control: public, max-age=0` + сильный ETag (`release_id`, `policy_epoch`, нормализованный запрос). **`s-maxage` не используется:** на Cloudflare он отключает `stale-while-revalidate` и `stale-if-error` `[V]`. Always Online выключен по той же причине `[V]`. Cache Rules «eligible for cache» — для публичных `/v1/*` GET. `stale-if-error` ≤ 4 ч — не дольше SLA снятия тайлов (ревизия 4, S5-30);
   - карточки данных уровня B/C — `private, max-age=60` + ETag, CDN их не кеширует: потолок уникальных объектов считается на origin (ревизия 4, S5-49);
   - персональные и измерительные — `private, no-store`;
   - snapshot'ы — иммутабельно содержимое (закреплённый `release_id`), а не срок в CDN: политика применяется при каждом чтении; `Cache-Control: public, max-age=300` + `Cloudflare-CDN-Cache-Control: max-age=3600, stale-if-error=14400` + ETag (`snap_id`, `policy_epoch`); при отзыве — purge по `artifact_lineage` (ревизия 4, S5-51).
10. **Единый origin.** Cloudflare маршрутизирует на origin ровно `/v1/*`, `/auth/*`, `/readyz`, `/health/data`; остальное — статика Pages. `/healthz`, `/metrics` и admin наружу не маршрутизируются (ревизия 4, S5-52). CORS не нужен. CSRF: токен + проверка `Origin` (BACKEND-7). **Ревизия 4, ч. 2 (S6-17):** `X-CSRF-Token` нужен только запросам с сессионной cookie (с 1b; токен выдаёт `GET /v1/me`). Анонимные `POST` (`/v1/snapshots`, `/v1/routes/compare`) защищаются без токена: `Origin` равен origin приложения, `Content-Type: application/json`, отказ при `Sec-Fetch-Site: cross-site` — без сессии подделывать нечего. **IP клиента (S6-24):** Worker-маршрутизатор и Tunnel-hostname — в одной зоне Cloudflare; в same-zone подзапросах `CF-Connecting-IP` равен IP клиента `[V]`; Worker не меняет `x-real-ip` и `CF-Connecting-IP`; Tunnel-hostname принимает только запросы с секретным заголовком Worker (правило WAF + middleware `api`, ротация раз в квартал); `X-Forwarded-For` клиента игнорируется.
11. **Стоимость запросов.** Веса стоимости для `routes` и `compare` выше, чем для карточек; потолки размера тела и числа маршрутов (SECURITY-12).
12. **Документация** — по стандарту заказчика для FastAPI:
    - метаданные: `title`, RU-`description`, `version`, `openapi_tags`, `contact`, `license_info`;
    - у каждого эндпоинта: `summary`, docstring, `response_model`, `response_description`, коды ошибок с примерами;
    - `Field(description, examples)`;
    - схемы безопасности (cookie-сессия, `bearerAuth` / `apiKeyAuth`);
    - README на русском.

### 4.2. Группы эндпоинтов

| Группа | Эндпоинты | Назначение | Кеш | Ограничения | Фаза |
|---|---|---|---|---|---|
| Search | `GET /v1/search?q=&types=` | Омнипоиск: AS, IP, prefix, город, IXP (по `display_scope`), имя AS или группа организации | CDN 60 с | Длина запроса, вес стоимости | 1a |
| Endpoints | `GET /v1/endpoints/resolve?q=` | Разрешение ввода в effective endpoint (AS, prefix, IP) и подсказки для города или объекта карты (D-27); `purpose=measured` — адрес B для prefix/ASN по правилу TargetPolicy (ревизия 4, S5-55) | короткий | Hostname резолвится сервером | 1a |
| ASN | `GET /v1/asns/{asn}`, `/neighbors`, `/prefixes`, `/org-group` | Карточка AS: соседи с `position_stats` и upstream-кандидатами; без `rel_type` в MVP | CDN 300 с | — | 1a |
| Prefix / IP | `GET /v1/prefixes/{network}/{length}` (CIDR двумя сегментами пути, без `%2F`; ревизия 4), `GET /v1/ips/{ip}` | LPM, origin, видимость у peer'ов, ROV-статус (informational, по снимку VRP на дату), гео конечной точки с precision | CDN 60 с | IP в логах маскируется | 1a |
| Catalog | `GET /v1/ixps/{id}`, `/facilities/{id}`, `/cables/{id}` | Карточки объектов | `private, max-age=60` + ETag, без CDN (ревизия 4, S5-49) | `display_scope`; без контактов; анонимам — потолок уникальных объектов B/C в сутки, считается на origin | 1a, по гейтам C-04 и C-07′ |
| Map | канонический `current.json` в R2 (читает SPA); `GET /v1/map/layers` — та же запись в конверте API (ревизия 4, S5-32) | Манифест: PMTiles-классы, версии, атрибуция, `available`, «неполные данные», `data_as_of` | 60 с + SWR 60 с + `stale-if-error` 4 ч | — | 1a |
| Routes | `GET /v1/routes?a=&b=&kinds=&at=&vantage=` → `RouteSet`; `GET /v1/routes/{route_id}` | Детерминированный расчёт. `route_id` обратим (ревизия 4, S5-47): логический — `r1.<base64url(канонический spec + ключ элемента)>.<release_id>`, измеренный — `m.<measurement_id>.<result_index>`; хранилища спецификаций нет; если выпуск удалён — пересчёт на текущем и `meta.superseded_route_id`. Элементы `ready / pending(measurement_id) / unavailable(reason_code)`. Ответ одинаков для всех (S5-48): `measured` — `ready` только для курируемых целей, иначе `unavailable(MEASUREMENT_NOT_REQUESTED)` + `links.measure` | CDN 60 с + ETag | Вес стоимости; анонимам доступно | 1a |
| Compare | `GET /v1/routes/compare?ids=` (≤ 8) или `POST /v1/routes/compare` (спецификации) | Метрики на общей гранулярности, `projections[]`, `shared`, `alignment`, окно `observed_at` | GET кешируется, если нет `m.`-идентификаторов; с ними — только для вошедших, `private, no-store` (ревизия 4) | ≤ 8 маршрутов, лимит тела | 1a (уровень AS), 1b (IXP и город для измеренных) |
| Snapshots | `POST /v1/snapshots`, `GET /v1/snapshots/{snap_id}`; `POST /v1/snapshots/{snap_id}/hide` (1b, только автор; ревизия 4, ч. 2) | Permalink: самодостаточный иммутабельный снимок; OG-карточка. **S6-22:** `author_user_id` (nullable) — если создал вошедший пользователь; snapshot с `measured` некурируемых целей создаёт только вошедший пользователь, `measured` в нём видят только вошедшие (S5-57); скрытый — 404; удаление аккаунта удаляет его snapshot'ы; скрытие по жалобе — админ (`abuse@`) | иммутабелен | ≥ 128 бит энтропии; лимит на IP и аккаунт; TTL неиспользуемых `[E]` 12 мес.; `Idempotency-Key` необязателен (S6-17) | 1a |
| Measurements | `POST /v1/measurements` → 202; `GET /v1/measurements/{id}`; `GET /v1/measurements/{id}/events` (SSE); `POST /v1/measurements/{id}/hide` | Асинхронные измерения; «скрыть у нас» вместо `DELETE` (SECURITY-2) | `private, no-store` | Только аутентифицированные; IP-литерал; согласие; квоты; `Idempotency-Key` | 1b |
| Me / Auth | `GET /v1/me` (с `sessions[]` — создана, последняя активность, класс устройства, страна, без IP; ревизия 4, ч. 2), `GET /v1/me/quota`, `GET /v1/me/measurements` (ревизия 4: «мои измерения», DSAR); `DELETE /v1/me` (удаление аккаунта, повторный вход не старше 10 мин `[E]`; S6-23); `/auth/login`, `/auth/callback`, `/auth/logout` (`scope=all` — «выйти везде», S6-23) | OIDC + PKCE (Google); OAuth 2.0 + PKCE (GitHub; личность — `GET /user`, ключ — числовой `id`; S6-05); `state` хранит возвратный URL (FRONTEND-9). Экспорт и прочие запросы DSAR — вручную через `privacy@`, ≤ 30 сут. `[E]` | `no-store` | — | 1b |
| Sources | `GET /v1/sources`, `GET /v1/sources/{id}` | Версии, свежесть, лицензии, атрибуция | CDN 300 с | — | 1a |
| Opt-out | `POST /v1/opt-out-requests` | Заявки владельцев целей | `no-store` | Turnstile, ручная проверка | 1b |
| Health / Admin | `/healthz`, `/readyz` (доступность БД; без RIB-версии маршруты отвечают `DATA_REBUILDING`, FR-13), `/health/data`, `/metrics` (внутренний), admin kill-switch (внутренний) | Эксплуатация | — | Не публикуются в публичной схеме | 1a |
| History / Events | `GET /v1/asns/{asn}/history`, `/prefixes/{cidr}/history`, `/v1/events/stream` | История и изменения | — | — | Phase 2 |
| Map objects | `GET /v1/map/objects?bbox=&z=` | Выборка для области | — | `z ≥ 5`, площадь bbox, ≤ 500 mobile / ≤ 2 000 desktop с курсором, без слоёв B/C (GEOSPATIAL-2, PERFORMANCE-8) | Phase 2 |
| Topology / Alternatives | `GET /v1/network/topology`, `GET /v1/routes/alternatives` (`logical_inferred` top-k) | Анализ | — | Потолок Low | Phase 2 |
| Platform | `/v1/projects`, `/v1/shares`, `/v1/api-keys`, `/v1/usage`, `POST /v1/analysis/dependency` (асинхронно) | Платформа и API | — | После лицензионного гейта | Phase 3 |

Соответствие примерам ТЗ §5.5:
- `POST /api/v1/routes/trace` → `POST /v1/measurements`;
- `GET /api/v1/routes` → `GET /v1/routes`;
- `GET /api/v1/as/{asn}` → `GET /v1/asns/{asn}`;
- `map/objects`, `network/topology`, `network/history` → Phase 2.

### 4.3. Жизненный цикл измерения

Статусы: `queued → running → partial → finished | failed | expired | rejected`.
- `rejected` — только отказ после приёма: повторная проверка при отправке, kill-switch, отказ провайдера. Отказ при приёме (политика целей, opt-out, квота, лимит на цель) — синхронный Problem без ресурса: 403, 422 или 429 (ревизия 4, S5-56);
- `expired`: TTL в очереди истёк, MC возвращены. **Ревизия 4, ч. 2 (S6-27):** TTL — 90 с `[E]` (было 2–5 мин): приём идёт только при оценке ожидания ≤ 60 с, TTL страхует ошибку оценки.

Каждый переход пишется в `measurement_event` и сопровождается `NOTIFY`. Параметры SSE (DEVOPS-4, FRONTEND-9):
- heartbeat каждые 15–20 с;
- `Cache-Control: no-store`, `X-Accel-Buffering: no`;
- максимальная жизнь потока 5 мин, затем reconnect по `Last-Event-ID`;
- ≤ 3 потоков на пользователя, лимит на IP;
- на mobile по умолчанию — polling.

### 4.4. Каталог `reason_code` (начальный)

`TARGET_NOT_IN_RIB`, `NO_PROBE_WITHIN_LEVEL`, `LEVEL_REQUIRES_EXPLICIT_CHOICE`, `QUOTA_EXHAUSTED`, `PROVIDER_BUDGET_EXHAUSTED`, `POLICY_DENIED`, `TARGET_OPTED_OUT`, `SOURCE_NOT_DISPLAYABLE`, `KIND_NOT_APPLICABLE`, `ENDPOINT_AMBIGUOUS`, `ENDPOINT_NEEDS_NETWORK_CHOICE`, `GEO_RADIUS_TOO_LARGE`, `TIME_WINDOW_MISMATCH`, `PROVIDER_UNAVAILABLE`, `DATA_REBUILDING`, `GEO_PROBE_POSITION_UNVERIFIED`, `GEO_METHOD_NOT_VALIDATED`.

Добавлено в ревизии 3 (R3-8):
- `DATA_REBUILDING` — текущей версии RIB-вида нет, маршруты временно недоступны, остальные функции работают (FR-13, D-26);
- `GEO_PROBE_POSITION_UNVERIFIED` — у hop'а нет диска, потому что позиция probe не проверена: probe не якорь по тегу облачного региона (раздел 5.6, профиль MVP);
- `GEO_METHOD_NOT_VALIDATED` — у hop'а нет позиции, потому что пара (`method`, `hop_class`) не допущена или hop вне области валидности метода. Действует с калиброванным профилем Phase 1.5.

`GEO_RADIUS_TOO_LARGE` получает hop, у которого **радиус диска** (100 км × RTT_min + U_anchor) > 300 км, то есть RTT_min > 2 мс при U_anchor = 100 км (ревизия 4, ч. 2, S6-30, S6-15; до неё здесь стояло «RTT-граница > 300 км», что расходилось с §5.6).

Добавлено в ревизии 4 (реестр 10.15):
- `ENDPOINT_UNRESOLVABLE` — hostname не резолвится или резолвер недоступен (FR-7); HTTP 422 (S5-53);
- `ENDPOINT_NOT_POSITIONED` — метрика или геометрия требует позиции конечной точки, а её нет: ASN, prefix без единого города, geo-IP только до страны (RTT_lb, логическая дуга; S5-06, S5-66);
- `NO_VANTAGE_FOR_SUBSTITUTION` — pfx(B) есть в RIB, но ни один уровень S0–S4 не дал пути (S5-06);
- `MEASUREMENT_NOT_REQUESTED` — элемент `measured` в `RouteSet`: измерение для этой спецификации не запрашивалось; ответ содержит `links.measure` (S5-48);
- `TARGET_RATE_LIMITED` — глобальный лимит на цель; HTTP 429 + `Retry-After` до конца окна, без раскрытия порога (S5-53).

Транспортные коды Problem (`VALIDATION_ERROR`, `RATE_LIMITED`, `AUTH_REQUIRED`, `SERVICE_READ_ONLY` и др.) — отдельный словарь `07-api-design.md` §4.4 (§4.1 п. 4).

---

## 5. Маршруты и алгоритмы

### 5.1. Модель маршрута (конверт `PathObservation`)

| Поле | Содержание |
|---|---|
| `kind` | `logical_observed` / `logical_inferred` / `measured` / `physical_inferred` |
| `granularity` | IP / router / AS / IXP / city / facility |
| `source_endpoint`, `destination_endpoint` | `{requested, effective, resolution_method, substitution}` (D-27) |
| `vantage_point` | Провайдер; для BGP — `peer_id`, коллектор; для Globalping — `measurement_id` + индекс результата + location, `asn`, `network`, `tags` (без `probe_id`, ROUTING-7), `position_basis` ∈ {`cloud_region`, `declared`; `landmark` — с Phase 1.5} (ревизия 3, раздел 5.6); `level` (L0–L5 или S0–S4); `method` |
| `observed_at` / `valid_as_of` | У каждого peer — своё время дампа коллектора |
| `direction`, `dst_prefix_matched` | Направление; какой префикс B виден у peer (ROUTING-9) |
| `provenance[]` | Источник, `dataset_version`, `license_profile`, атрибуция |
| `confidence` | Достоверность наблюдения: `score`, `level`, `weakest` (значение и позиция), `coverage`, `basis[]` |
| `representativeness` | `{level, score, substituted_from, cap}` — насколько это путь из A |
| `final_level`, `evidence_class` | Итоговый уровень = min(уровень наблюдения, потолок репрезентативности); класс доказательства («измерено из X», «наблюдалось у peer Y», «гипотеза») |
| `geo_projection` | Только у `measured`: узлы-hop'ы с `radius_km`, `method`, `confidence` и сегменты с `geometry_kind` |
| `flags` | `flow_stable`, `prepending_removed`, `as_set_present` и т. п. |

Геометрию API отдаёт как узлы (`pos`, `geo_precision`, `accuracy_radius_m`, `geo_source`, `anchor_kind`) и сегменты со ссылками на узлы и `geometry_kind` ∈ {`schematic`, `great_circle`, `area`, `sea_abstract`, `cable_candidate`}. Densify, антимеридиан и упрощение по zoom делает клиентский worker (FRONTEND-3).

### 5.2. Типы маршрутов и что в MVP

| `kind` / представление | Смысл | MVP | Визуальная семья |
|---|---|---|---|
| `logical_observed` | BGP-путь, наблюдаемый у peer коллектора, с подстановкой S0–S4 | **1a** | Логическая: схематичная дуга (D-30) |
| `measured` | Traceroute или MTR через Globalping; поле `geo_projection` | **1b** | Измеренная |
| `logical_inferred` | Инферированные top-k кандидатов, потолок Low | Phase 2 (Phase 1.5 за флагом по условиям C-10) | Логическая + модификатор `inferred`: бейдж «?», потолок прозрачности |
| `physical_inferred` | Кабельные кандидаты | Phase 1.5 (C-04 = лицензия + SP-05) | Физическая |
| `projection` | Представление в `compare`: `source_kind`, `source_id`, `method`, `lossy: true`. Не `kind` маршрута, на карте отдельно не рисуется | **1a** | — |

Правило: маршруты разных `kind` сравниваются только через `projection` на общей гранулярности. Гибридных линий без пометки нет.

### 5.3. Разрешение конечных точек

- **A.** IP, prefix, ASN или hostname (резолв на сервере с проверкой **всех** A/AAAA) → AS(A) по LPM нашей RIB. Город, страна или объект карты для A допустимы только при выборе probe по городу (`MEASURED`). Для логического пути UI просит выбрать сеть.
- **B для `measured`:** только IP-литерал. Если B — prefix или ASN, адрес предлагает `GET /v1/endpoints/resolve?purpose=measured` по правилу TargetPolicy (SP-09), пользователь подтверждает; `POST /v1/measurements` принимает только литерал и перепроверяет TargetPolicy (ревизия 4, S5-55). Hostname разрешается сервером, провайдеру уходит литерал (SECURITY-10, IR-3).
- **B для `logical_observed`:**
  - IP или prefix → pfx(B) по LPM;
  - ASN → префиксы этой origin-AS; показывается выбранный пользователем или наиболее крупный покрывающий префикс, с пометкой.
- **Город или объект карты как B** автоматически не разрешается. UI предлагает выбрать конкретную сеть (`ENDPOINT_NEEDS_NETWORK_CHOICE`). Курируемый список целей — Phase 1.5. Так нет скрытого выбора «какого-нибудь IP в городе» (IR-3, приватность).
- **Позиция конечной точки на карте** (ревизия 4, S5-66; FR-6): IP — город DB-IP Lite (`geo_source = dbip_lite`, `geo_precision = city`, `anchor_kind = endpoint_geoip`, подпись «по geo-IP, не проверено»); prefix — только если весь префикс покрыт одной записью DB-IP с одним городом; ASN и geo-IP уровня страны — без позиции (`pos = null`). Логическая дуга рисуется, только если позиция есть у обоих концов (D-30).

### 5.4. Логический путь: подстановка S0–S4 (D-27)

| Уровень | `method` | Условие | Стартовый B `[E]` | Потолок итогового уровня |
|---|---|---|---|---|
| S0 | `BGP_SELF` | AS(A) — peer коллектора в RIB-виде | 0,90 | Нет |
| S1 | `OBSERVED_SUFFIX` | AS(A) стоит транзитом в наблюдаемом пути к pfx(B) → суффикс от A до origin | 0,85 | High |
| S2 | `NEIGHBOR_VIEW` | AS(A) — наблюдаемый stub. Показан наблюдаемый путь upstream-кандидата U (сам на уровне S0/S1) | 0,70 при одном U | Medium (при нескольких U — набор путей всех U без выбора) |
| S3 | `NEAREST_PEER` | S0–S2 недоступны → пути peer'ов той же страны или региона, баннер «показан путь из AS X, не из A» | 0,90 (ревизия 4: путь X наблюдался у X) | Low |
| S4 | `COMMON_TAIL` | Только общий для ≥ 50% peer'ов хвост к B | 0,85 (ревизия 4: наблюдаемый суффикс, как S1) | Speculative |

**S2 в отображении.** AS(A) не вписывается в AS-цепочку U. Ребро A–U рисуется отдельным сегментом-«присоединением» со статусом «наблюдаемая смежность; выбор A не наблюдался» (IR-6).

**Алгоритм ответа:**
1. LPM по `rib_prefix_v{N}` → покрывающие префиксы B (обычно 1–3).
2. Для каждого peer берётся самый специфичный префикс из присутствующих у него: more-specific виден не всем.
3. Join с `as_path_v{N}`.
4. Prepending и AS_SET помечаются; сравнение — без prepending.
5. Выбор S-уровня.
6. Сборка `RouteSet`.

Оговорки в `basis[]`: региональные политики и hot-potato у A, add-path у коллектора. Если pfx(B) есть в RIB, но ни один уровень S0–S4 пути не дал, — `NO_VANTAGE_FOR_SUBSTITUTION` (ревизия 4).

**Метрика SP-03:** доля пар (AS(A), pfx(B)) реалистичной выборки, закрываемых S0–S2, — на наборе путей и на всех full-feed peer'ах.

### 5.5. Измеренный путь: провайдеры и политика

**Сопоставление уровней L0–L5 с провайдерами** (IR-9, ROUTING-7):

| Уровень | Критерий (routing §B.1) | Globalping | Atlas (Phase 2) |
|---|---|---|---|
| L0 | Тот же /24 или /48 | **Недоступен**: IP probe не отдаётся `[V]` | Да |
| L1 | Та же origin AS + тот же город | `asn` + `city` | Да |
| L2 | Та же origin AS | `asn` | Да |
| L3 | Sibling (группа opaque-id) или единственный upstream-кандидат | `asn` из списка | Да |
| L4 | Тот же город или страна + общий upstream-кандидат | `city`/`country` + `asn` | Да |
| L5 | Та же страна, eyeball-сеть | `country` + `tags` | Да |

**Политика:**
- По умолчанию подбор **до L3**. L4–L5 — только по явному выбору пользователя, с подписью «региональная выборка» (IR-3). При равном уровне L предпочитается probe-якорь (тег облачного региона): репрезентативность не снижается, диски появляются чаще (ревизия 4, IR15-1).
- Пресет — **MTR** (`packets` 5–10), **3 probes**. Отдельный ping — только если последний hop недостижим (ROUTING-8). Таймаут ≤ 30 с при 30 hop'ах и стабильность flow проверяются в SP-02 `[U]`.
- **Ворота TargetPolicy** (security §5.1), все в enforcing-режиме с первого дня, кроме sweep-эвристик (shadow 2–4 недели):
  - канонизация;
  - deny-list по диапазонам IANA (не `is_private`, CVE-2024-4032 `[V]`);
  - allowlist v6 `2000::/3`;
  - «цель покрыта префиксом из нашей RIB» — по logged `prefix_origin` (открытые интервалы последнего снимка), а не по UNLOGGED RIB-виду: ворота работают и при `DATA_REBUILDING`; `prefix_origin` старше 24 ч — fail-closed, 503 `DATA_REBUILDING` (ревизия 4, S5-62);
  - opt-out;
  - глобальные лимиты на цель: ≤ 6/ч на IP, ≤ 30/ч на /24, ≤ 200/ч на ASN `[E]` (ревизия 4, ч. 2: на ASN — ≤ 30% ёмкости ≈ 35/ч, считаются только обращения к провайдеру, ворота стоят после кеша — см. «Порядок ворот» ниже); превышение — 429 `TARGET_RATE_LIMITED` с `Retry-After` до конца окна; sweep-эвристики — 403 `POLICY_DENIED` без `Retry-After` (ревизия 4, S5-53);
  - квоты MC на пользователя;
  - для непроверенных пользователей (аккаунт в карантине) — запрет целей, похожих на абонентские; рабочее определение — `11-security.md` §4.10, калибровка в shadow в SP-09 (ревизия 4, S5-76).

  **Порядок ворот (ревизия 4, ч. 2; S6-20, S6-21, S6-16)** — от дешёвых к дорогим, любой отказ пишется в audit:
  0. допуск: сессия, CSRF, Turnstile, `Idempotency-Key`, kill-switch выключен;
  1. канонизация (только IP-литерал);
  2. deny-list IANA, allowlist IPv6;
  3. цель в RIB (`prefix_origin`, fail-closed);
  4. opt-out;
  5. **«похожий на абонентский»** — только для непроверенных: origin AS — stub по `as_adjacency` (нет downstream) **и** префикс вне списка известных инфраструктурных диапазонов (LAN IXP из IX-F, курируемые цели, диапазоны облаков и хостеров E3 — если SP-01 допускает их внутреннее использование) → 403 `POLICY_DENIED`. **PTR не используется:** DNS в синхронном приёме нет (S5-19); проверка — два индексных запроса;
  6. квоты пользователя и антисибил → 429 `QUOTA_EXHAUSTED`; попадание в кеш считается в уникальных целях (S5-57);
  7. sweep-детектор (shadow, затем enforce) → 403 `POLICY_DENIED`;
  8. **кеш:** свежий результат с согласием → 200 без вызова провайдера; глобальный лимит цели **не расходуется**;
  9. **лимиты на цель — считают только обращения к провайдеру:** ≤ 6/ч на IP, ≤ 30/ч на /24, на ASN цели — ≤ 30% часовой ёмкости измерений платформы (≈ 35 измерений/ч при 350 тестах/ч и 3 probes; при custom limits масштабируется) `[E]` → 429 `TARGET_RATE_LIMITED` + `Retry-After`. Прежнее «≤ 200/ч на ASN» превышало саму ёмкость (≈ 116/ч) и не срабатывало;
  10. ёмкость: бюджет провайдера и admission control → 503 `PROVIDER_BUDGET_EXHAUSTED` + `Retry-After`.

  `worker-measure` перед вызовом провайдера повторяет ворота 1–5 и kill-switch.
- **Ёмкость** (BACKEND-3, PERFORMANCE-1, SECURITY-1):
  - часовой токен-бакет, синхронизированный с `GET /v1/limits` `[V]`;
  - платформа ≤ 70% лимита (≈ 350 тестов/ч);
  - пользователь ≤ ~5% часового лимита провайдера;
  - 429 провайдера → немедленное снижение;
  - admission control при ожидании > 60 с: позиция в очереди или честный отказ;
  - SLO: p95 ожидания ≤ 2 мин при нагрузке не выше плановой;
  - **ревизия 4, ч. 2 (S6-27):**
    - SLO — **сквозной**: p95 от 202 до терминального статуса ≤ 2 мин; составляющие — ожидание в очереди (гистограмма `measurement_queue_wait_seconds`) ≤ 60 с, тест провайдера ≤ 40 с, обработка ≤ 20 с;
    - лимитер **сглаживающий**: GCRA со скоростью 350 тестов/ч (одно измерение из 3 probes в ≈ 31 с) и пачкой ≤ 30 тестов `[E]` вместо пакетного часового бакета; в любом часовом окне ≤ 380 тестов < 500 `[V]`; синхронизация с `GET /v1/limits` и реакция на 429 провайдера сохраняются;
    - admission control: оценка ожидания = недостающие токены / скорость; > 60 с → 503 `PROVIDER_BUDGET_EXHAUSTED` + `Retry-After`; иначе приём с позицией; TTL в очереди — 90 с;
    - триггер №3 — доля отказов admission control > 5% попыток за 7 суток при плановой нагрузке или p95 `measurement_queue_wait_seconds` > 60 с;
  - **системные тесты геолокации** (ревизия 2, R2-1): E5, классификация `ixp_member_locality`, проверка позиций probe и целевые эталонные ping'и (раздел 5.6). **С ревизии 3 в MVP системных тестов нет:** якорь определяется по метаданным результата, RTT-граница — по тому же MTR. Под-бакет включается в Phase 1.5 вместе с калиброванным профилем, и только после двух условий (R3-7):
    - **профиль системной политики целей:**
      - цели — только адреса, уже наблюдавшиеся в измерениях, и собственные ориентиры;
      - opt-out соблюдается;
      - лимиты на цель — как у пользователей;
      - audit с идентификатором задачи;
      - явное исключение из ворот «цель в RIB» для LAN IXP из allowlist;
      - владелец — security (SP-09);
    - **пункт о системных измерениях в письме Globalping** (§6.3).
    - Отдельный под-бакет — ≤ 5% платформенной ёмкости `[E]`: ≈ 12,6 тыс. из ≈ 252 тыс. тестов в месяц (350 в час × 720 ч).
    - Ожидаемый расход ≈ 3–11 тыс. тестов в месяц `[E]`, то есть ≈ 1–4,5%. По тарифу $1 за 4 000 тестов `[V]` это ≈ $1–3 в месяц.
    - Запуск только вне пика. При 429 этот под-бакет снимается первым.
    - При исчерпании под-бакета классы остаются `undetermined`, а проверки откладываются. Отказ консервативный: шаг каскада не применяется.
- **Кеш результата** — по точному каноническому IP + пресету + селектору probes, TTL 15–60 мин. Результат старше 30 мин показывается с возрастом. Для целей из opt-out кеш не отдаётся. /24 — только единица подсчёта лимитов (SECURITY-3). Попадание в кеш провайдера не вызывает и MC не тратит, но считается в лимите уникальных целей пользователя в сутки (ревизия 4, S5-57).
- **Ledger:** двухфазный `reserve → settle/refund`, идемпотентный по `Idempotency-Key` и `measurement_id`. Резерв создаётся в той же транзакции, что и измерение.
- **Нормализация:**
  - **IP→AS для hop'а** (ревизия 1, FR-1) — первое применимое правило:
    1. адрес из LAN IXP, входящего в IX-F allowlist, → ASN участника по `connection_list[].vlan_list[].ipv4|ipv6.address` → `asnum` `[V]` (`ip_asn_source = ixf`). Это и есть «коррекция IP→AS» для IXP-hop'ов: LAN-префикс IXP в RIB либо не анонсирован, либо анонсирован AS самого IXP;
    2. наша RIB — `prefix_origin` выпуска данных на момент завершения (`rib`; ревизия 4: logged-таблица, работает и при `DATA_REBUILDING`);
    3. iptoasn для неанонсируемых (`iptoasn`).

    PeeringDB `netixlan` (`pdb`) — только после `license_grant`. До него адрес из LAN IXP вне allowlist **неотличим** от обычного: других публичных источников LAN-префиксов в MVP нет (PCH исключён, IXPDB и CAIDA — уровень B). Такой hop получает ASN из RIB (часто — ASN самого IXP) или из iptoasn. Разметка `asn` Globalping не используется. IPinfo к hop'ам не применяется (ROUTING-14).

    **Правило «неподтверждённая AS hop'а»** (ревизия 2, R2-2; сужено в ревизии 3, R3-6) — только на публичных данных, без `qa_pdb`, поэтому тест невмешательства не нарушается. AS hop'а считается неподтверждённой, если одновременно:
    - она не смежна в `as_adjacency` ни с AS предыдущего, ни с AS следующего hop'а с известной AS;
    - она занимает в измеренном пути один непрерывный отрезок длиной в один hop;
    - это не AS probe (AS(A)) и не origin AS префикса цели. Связь eyeball-сети с CDN или контент-сетью цели часто прямая и коллекторам невидима: большая часть p2p-связей в публичных BGP-данных не видна `[S]` (Ager et al., SIGCOMM 2012; Giotsas, Zhou, INFOCOM 2013).

    Последствия:
    - **Классический шаблон IXP и third-party** — последовательность A–X–B, где A и B смежны в `as_adjacency` или совпадают. Hop X получает пониженный M, **исключается из AS-выравнивания** (общие AS, Jaccard, LCS), а в `basis[]` пишется флаг `UNCONFIRMED_HOP_AS`. Это ловит ASN IXP, который анонсирует свой LAN, и типичные ошибки third-party-адресов.
    - **Остальные неподтверждённые hop'ы** получают только пониженный M и тот же флаг, но из выравнивания не исключаются.

    **Граничные случаи** (ревизия 4, S5-05): если с одной из сторон нет hop'а с известной AS (начало или конец трассы), правило к hop'у не применяется; соседство и непрерывность считаются по ответившим hop'ам с известной AS — `*` и hop'ы без AS пропускаются и отрезок не разрывают.

    Долю таких hop'ов меряет SP-05. Агрегат в `qa_pdb` (11.2 №24) остаётся внутренним;
  - `flow_stable` по повторам; при подозрении на ECMP понижаются B и M для рёбер hop→hop.
- **Прозрачность и приватность:**
  - явное согласие «запрос и результат публичны у провайдера и не могут быть удалены нами» записывается в audit;
  - метки в измерении нет (в Globalping нет такого поля `[V]`); для Atlas — случайный nonce на измерение;
  - связь с пользователем — только во внутренней таблице, ≤ 12 мес. `[E]`, затем обнуляется; удаление аккаунта обнуляет её сразу; бессрочная сводка — без `user_id` (IR-11, ROUTING-7, DATA-10; ревизия 4, S5-74);
  - ссылка на измерение Globalping — «первоисточник, хранится ограниченно» (≈ 6 мес. `[V]`);
  - видимость (FR-12; ревизия 4, S5-57): результат виден вошедшим пользователям; анонимам — только измерения курируемых целей (≈ 20–50 общеизвестных целей `[E]`, список ведёт product; запускают вошедшие пользователи, системных измерений в MVP нет). «Мои измерения» — `GET /v1/me/measurements`.
- **Kill-switch** на провайдера, суточный и часовой бюджет кредитов с алертами, отдельные аккаунты для prod и staging.

### 5.6. Геопроекция измеренного пути и физический путь

**Два профиля геопроекции** (ревизия 3, R3-1, R3-2; ТЗ §12 п. 3 «не усложнять MVP»):
- **Профиль MVP** (1b) — ниже. Каждый диск в нём верен по физике, а не по калибровке. Эталон, калибровка и системные тесты не нужны.
- **Калиброванный профиль** — каскад, gate G1.5-geo и п. 1–8 этого раздела с поправками R3. Это пакет работ **Phase 1.5 «Геокалибровка»** (≈ 2–2,6 ИМ `[E]`, разделы 7.6 и 7.7). В MVP он не исполняется.

Сравнение вариантов и причина выбора — раздел «Ревизия 3».

**Профиль MVP** (ревизия 3). Работает только на источниках, допустимых для публичного вывода; результат несёт `source_set` (раздел 3.5, FR-1).

1. **Probe-якорь.** Позиция probe считается проверенной (`position_basis = cloud_region`), только если одновременно:
   - в результате измерения у probe есть системный тег облачного региона (`aws-…`, `gcp-…`, `azure-…`, `oci-…`) и тег провайдера. Globalping присваивает их автоматически, и они приходят в объекте `probe` результата `[V]` («Метод», п. 8). Принимаются только теги, точно совпадающие с кодом региона из списка провайдера. Пользовательские теги содержат имя GitHub-пользователя или организации `[V]`, поэтому с ними не путаются `[E]`;
   - `asn` probe входит в список AS этого провайдера. Список ведётся вместе с таблицей регионов и сверяется с origin-AS префиксов провайдера в нашей RIB;
   - заявленный город probe лежит не дальше U_anchor от метро региона.

   **Позиция якоря** — метро региона по таблице «код региона → город». Таблица ведётся вручную по документации провайдеров: ≈ 100–150 строк, это факты, а не база данных `[E]`.

   **U_anchor = 100 км.** Зоны доступности AWS одного региона лежат в пределах 100 км друг от друга `[V]`. Для GCP, Azure и OCI это `[E]`, проверяется в SP-05. Local Zones и Wavelength могут нести код родительского региона `[U]` (11.2 №31) — такие probes отсекает проверка согласованности города.

   **Остальные probes** — «заявленная позиция» (`position_basis = declared`). Их город — geo-IP или ручная правка владельца в пределах страны `[V]`. Заявленная позиция не служит основанием ни одного диска.
2. **Диск hop'а — только физическая граница** (`radius_basis = rtt_bound`):
   - центр — позиция probe-якоря;
   - радиус = 100 км × RTT_min до hop'а из того же MTR + U_anchor (граница для волокна, ≈ 2/3 c `[E]`);
   - диск рисуется, только если радиус ≤ 300 км `[E]`; иначе `GEO_RADIUS_TOO_LARGE`.

   Задержка обработки ICMP, асимметрия и MPLS-туннели только увеличивают RTT, поэтому граница остаётся верхней `[E]`. Калибровки и эталона это основание не требует: при верной позиции probe диск верен по построению. `k_m` не применяется.
3. **IXP.** Если адрес hop'а — из LAN IXP, входящего в IX-F allowlist:
   - hop получает подпись «адрес из LAN IXP X; площадки: город(а)»;
   - на карте подсвечивается объект IXP (мультиточка площадок; `anchor_kind = ixp_fabric`, `geometry_kind = schematic`, confidence ≤ Medium: возможны third-party-адреса `[E]`);
   - **сам hop в город IXP не ставится**: роутер участника может стоять далеко. У крупнейших IXP удалённые участники — ≈ 40% `[S]`.

   Классификация `local` / `remote` для этого не нужна. Позиция hop'а — только по п. 2.

   **Ревизия 4, ч. 2 (S6-29):** диск `rtt_bound` от probe-якоря — физическая граница для любого hop'а, поэтому hop из LAN IXP получает диск по п. 2 **на общих основаниях** (центр — метро якоря, не город IXP) вместе с подписью IXP. Исключений по `hop_class` нет. Запрещена только позиция в городе IXP. «Цена C» в разделе «Ревизия 3» (п. 2) читается как «без позиции в городе IXP».
4. **rDNS** в MVP не позиционирует. В списке hop'ов показывается сырой PTR — факт без нашего разбора. PTR берётся из результата Globalping (`hops[].resolvedHostname` `[V]`), собственных DNS-запросов `worker-measure` не делает (ревизия 4, S5-19). Hoiho и IPmap — после писем, в калиброванном профиле.
5. **DB-IP Lite** для hop'ов — только текстовая подпись страны «по geo-IP, не проверено», без точки на карте.
6. **Hop без диска** остаётся в списке:
   - подпись «≤ N км от probe (по RTT)»; она верна и при непроверенной позиции probe, потому что расстояние относительное;
   - `reason_code` — `GEO_PROBE_POSITION_UNVERIFIED` или `GEO_RADIUS_TOO_LARGE`.
7. **Карта:**
   - probe с подписью «позиция проверена по облачному региону» или «заявленная позиция, не проверена»;
   - диски `rtt_bound`;
   - подсвеченные IXP;
   - точка B — по правилу конечных точек D-22, с подписью «по geo-IP».

   Позиционированные элементы соединяются по порядку прохождения схематичной пунктирной линией «порядок прохождения, не трасса». Межконтинентальный участок — абстрактная дуга (D-30). **Областей в MVP нет.** Диски одного probe концентричны, и область между ними ничего не добавляет. Области возвращаются с калиброванным профилем, где у дисков независимые центры. Это ступень 4 лестницы сокращений, применённая по построению (раздел 7.7).
8. **Системных тестов нет.** Якорь определяется по метаданным результата, граница — по RTT того же MTR. Кеш `probe_position_check` и классификация `ixp_member_locality` в MVP не нужны.

**Gate MVP — G0-5** (ревизия 3; раздел 7.1). Проверяются три условия:
- системные теги облачного региона и провайдера приходят в результатах MTR `[V]`;
- таблица «регион → метро» составлена и сверена с заявленными городами probes из `GET /v1/probes`;
- контрактный тест профиля зелёный (раздел 2.6).

Если все три выполнены — режим «диски у probes-якорей + подписи IXP», иначе — режим «список»: hop'ы без дисков, на карте — probe, IXP и B.

Покрытие условием прохождения не является. Отчёт SP-05 о нём задаёт ожидания UX 1b и вход в Phase 1.5:
- доля probes-якорей по странам и метро в `GET /v1/probes`;
- доля hop'ов реальных трасс с диском;
- доля трасс с подписью IXP;
- K5 — доля измерений, у которых probe, выбранный по умолчанию (до L3), — якорь, на эталонных сценариях SP-10 и выборке реалистичных A (eyeball- и корпоративные сети); доля hop'ов с диском и доля трасс без диска — отдельно на этой выборке (ревизия 4, IR15-1). В UX и маркетинге 1b «путь на карте» не обещается: «список hop'ов с подсказками; диски — где есть облачный якорь».

**Ревизия 4, ч. 2 (S6-13, S6-32, S6-33).** G0-5 переносится на середину 1a (S6-37) и получает фальсифицируемую часть: **K5 ≥ 20%** `[E]` на эталонных сценариях SP-10 — вход решения об объёме UX дисков в 1b (не о профиле). K5 < 20% → UX 1b строится вокруг списка hop'ов, для дисков — только отрисовка и легенда, остаток UX-работ профиля (≈ 0,25 ИМ) уходит в буфер. K5 вместе с K2 и K4 на той же выборке входит в критерий выхода 1b (отчёт о покрытии) и во вход решения о раннем старте «Геокалибровки». Триггер условия №29 — K5 по запросам `measured` за первые 30 дней публичного периода < 50% (вместо «метро из топ-30»).

---

Дальше в этом разделе — **калиброванный профиль Phase 1.5**. Он включается в проде только по gate G1.5-geo.

**Каскад геолокации hop'а калиброванного профиля** (D-22; Phase 1.5 с ревизии 3). Каскад вычисляется **только на источниках, допустимых для публичного вывода** в текущей эффективной политике (`pipeline` и публичный `display_scope`). Результат несёт `source_set` (раздел 3.5, FR-1). RTT-feasibility — **фильтр для всех шагов**: не дальше ≈ 100 км на 1 мс RTT_min от probe с **проверенной** позицией (п. 6 ниже; ревизия 2, R2-1). Probe без проверенной позиции ограничений не даёт: его позиция — geo-IP или ручная правка владельца `[V]`. Шаги (ревизия 2 — шаги 1 и 2; ревизия 3 — формулы шагов 1 и 2, шаг 3):
1. **IXP LAN** — LAN-префиксы и площадки из IX-F export IXP, входящих в allowlist (`method = ixp_lan_ixf`).
   - Шаг применяется **только к адресу участника с классом `local`** в кеше `ixp_member_locality` (п. 7). Класс `remote` или `undetermined` → шаг неприменим, hop идёт к шагу 2.
   - Центр — площадки IXP (мультиточка, точность `metro`; GEOSPATIAL-5).
   - Радиус — **физическая граница** (`radius_basis = rtt_bound`; формула исправлена в ревизии 3, R3-5): max(разнесение площадок `switch[].city`/`colo`; d(позиция probe, ближайшая площадка) + 100 км × RTT_min до адреса от проверенного probe в городе IXP + U_probe). Граница отсчитывается от probe, а центр стоит на площадках, поэтому расстояние от probe до площадки входит в радиус. U_probe — вычисленная неопределённость позиции probe (п. 6), а не константа 50 км. Удалённый участник, который стоит в пределах τ_hit от города IXP, этой границей покрыт. Одиночный порог RTT пропускает часть удалённых участников как «локальных» (18% при 1 мс `[S]`, раздел «Метод», п. 7). Поэтому радиус 25 км «по площадкам» без RTT-границы не рисуется.
   - `k_m` к шагу не применяется: радиус и так задан физикой RTT.
   - PeeringDB `ixpfx`/`ixfac` (`method = ixp_lan_pdb`) — только после `license_grant` или заключения юриста по G0-1 для оператора-НКО или исследовательского проекта. До этого PeeringDB существует только в `qa_pdb`.
2. RTT-близость к probe **с проверенной позицией**: радиус = 100 км × RTT_min + U_probe (ревизия 3, R3-5). То же основание `rtt_bound`, что в профиле MVP, но probe может быть якорем и по ориентирам (п. 6).
3. rDNS-хинты (собственные regex; Hoiho — после подтверждения условий). **Допуск на уровне правила** (ревизия 3, R3-2). Правило — домен оператора плюс шаблон кода города. Оно позиционирует hop только после ≥ m определённых исходов E5 или E2 без грубых промахов, m ≈ 5–10 `[E]`. До этого hop идёт к следующему шагу или получает подпись страны. Правило с ≥ 2 грубыми промахами на эталоне `[E]` отключается целиком (п. 3). Целевые ping'и E5 (п. 8) идут в первую очередь по правилам без доказательств.
4. RIPE IPmap — после письма RIPE NCC.
5. DB-IP Lite — только prior, никогда не единственный источник точки.

Шаг применяется к hop'у, только если пара (`method`, `hop_class`) допущена по G1.5-geo или непрерывной проверке (п. 2–3, 8). Иначе hop идёт к следующему шагу или остаётся без позиции (`GEO_METHOD_NOT_VALIDATED`).

**Область валидности** (ревизия 3, R3-2). Позиция метода в городе, где нет ни одного эталона этого класса, уверенным диском не рисуется: hop идёт к следующему шагу. В отчёте — доля hop'ов трасс вне области валидности по каждой паре.

Классы hop'ов `hop_class` (R2-1):
- `ixp_lan` — адрес в LAN IXP из IX-F allowlist;
- `dc_cloud` — адрес из диапазонов E3;
- `access` — hop в AS probe с RTT_min ≤ 5 мс `[E]` от него;
- `backbone` — остальные.

Всегда хранятся `method`, `hop_class`, `radius_raw_km`, итоговый `radius_km`, `radius_basis` ∈ {`calibrated`, `rtt_bound`, `gross_floor`}, `calibration_version`, `source_set`, `confidence`. Везде ниже — в правилах отрисовки, в G0-5 и в факторе G — используется **итоговый** `radius_km`.

**Правила отрисовки** (D-30):
- hop — диск радиуса `radius_km`;
- соединяющая «область, не трасса» (полупрозрачная полоса, свёрнута по умолчанию) — только для наземных сегментов, где радиусы обоих концов ≤ 300 км `[E]`. Только в калиброванном профиле: в профиле MVP областей нет (ревизия 3);
- морские участки — абстрактная дуга с подписью «межконтинентальный участок, кабель не определён», confidence ≤ Low;
- landing points не синтезируются;
- в сравнении — только «длина по большой окружности (нижняя оценка)», `ST_Length(geography)` на сервере.

**Gate калиброванного профиля G1.5-geo: правильность, затем точность** (ревизия 1, FR-2; методика исправлена в ревизии 2, R2-1, и в ревизии 3, R3-1…R3-5). До ревизии 3 это был G0-5 в SP-05; с ревизии 3 методика исполняется в Phase 1.5, а G0-5 проверяет профиль MVP (выше). Заявленный радиус сам по себе ничего не доказывает. Поэтому сначала проверяется, лежит ли эталонная позиция hop'а внутри заявленного диска (или нет ли грубой ошибки), и только потом считаются доли радиусов. Единица проверки — пара (`method`, `hop_class`): эталон на облачных адресах не доказывает правильность того же метода на магистральных роутерах.

**1. Эталонный набор** `geo_reference` строится в SP-05 только на коммерчески переносимых источниках. Коэффициенты калибровки — производные значения эталона, поэтому его предки проходят тест lineage (раздел 2.6). CAIDA, PeeringDB и IPmap эталоном не служат. Набор стратифицирован по `hop_class`.

| Класс | Эталон | Позиция и `r_ref` `[E]` | Проверка радиуса (`r_ref` ≤ 0,5 · радиуса) | Проверка грубых ошибок (`r_ref` ≤ 250 км) |
|---|---|---|---|---|
| E1 | Адреса LAN одноплощадочных IXP из IX-F allowlist (один `switch[].city`), **прошедшие E5 как локальные** (ревизия 2). Без этого фильтра E1 эталоном не считается: ≈ 40% участников крупнейших IXP — удалённые `[S]` | Город площадки; `r_ref` = max(метро ≈ 25–50 км; 100 км × RTT_min + U_probe) по адресу (ревизия 3, R3-4). Статус «локальный» доказывает только расстояние ≤ 100 км × τ_hit + U_probe, а не метро | rDNS, RTT-близость, DB-IP prior на классе `ixp_lan` — при радиусе ≥ 2 · `r_ref` этого адреса | rDNS, RTT-близость, DB-IP prior. **Шаг IXP LAN не проверяет**: источник тот же |
| E2 | Hop с RTT_min ≤ 0,5–1 мс от **проверенного** probe (п. 6) — **не** того probe, чей RTT использован в каскаде | Позиция probe; 50–100 км + U_probe (≤ 100 км, п. 6; ревизия 3) → ≈ 100–200 км | Только радиусы ≥ 2 · `r_ref` ≈ 200–400 км: DB-IP prior, откалиброванные радиусы такого масштаба. **IXP LAN и rDNS городского уровня радиусом не проверяет** (исправлено в ревизии 2) | Все методы, включая IXP LAN и rDNS |
| E3 | Адреса из опубликованных диапазонов облачных регионов и хостеров с объявленным городом ДЦ; без диапазонов с регионом `GLOBAL` и anycast; условия использования файлов — SP-01 `[U]` | Город региона; ≈ 50 км | rDNS, RTT-близость, DB-IP prior на классе `dc_cloud` — при радиусе ≥ 100 км | rDNS, RTT-близость, DB-IP prior. IXP LAN неприменим: облачные адреса не лежат в LAN IXP |
| E4 | rDNS-хинт, подтверждённый RTT-ограничениями от ≥ 2 проверенных probes | Город хинта; радиус пересечения дисков | DB-IP prior, RTT-близость | IXP LAN (по rDNS интерфейса участника), RTT-близость, DB-IP prior. **rDNS не проверяет**: источник тот же |
| **E5** (ревизия 2) | **Проверка согласованности по RTT.** Адрес hop'а пингуется из ≥ 2 проверенных probes `datacenter-network` в заявленном городе (предпочтительно с тегом облачного региона `[V]`). Если адрес не отвечает (LAN IXP часто не маршрутизируется глобально `[U]`), используется RTT этого адреса как hop'а в MTR из тех же probes к префиксу его AS. Те же probes вызываются через `id` измерения в `locations` `[V]` | **Попадание** — RTT_min ≤ τ_hit хотя бы от одного probe; **промах** — RTT_min ≥ τ_miss от всех, при ≥ 2 probes из разных AS (ревизия 3, R3-3); между порогами или без ответа — «не определено», в n не входит | **Радиус не проверяет.** В отчёте SP-05 называется «проверка грубых ошибок», а не «проверка радиуса 25 км» | IXP LAN, rDNS городского уровня; для остальных методов — дополнительный класс |

**Пороги E5.**
- τ_hit — стартово ≈ 1 мс (≈ 100 км) `[E]`. Калибруется в SP-05 по E3: 95-й перцентиль RTT_min от проверенных DC-probes до адресов ДЦ того же города; потолок — 2 мс.
- τ_miss ≈ 10 мс `[E]`.
- E5 проверяет **расстояние**, а не статус remote peering. Одиночный порог RTT классифицирует remote peering с ошибками (раздел «Метод», п. 7 `[S]`). Но удалённый участник в пределах τ_hit от города IXP для геопроекции — не грубая ошибка, и его покрывает физическая граница радиуса шага 1.
- **Промахи двух видов** (ревизия 3, R3-3). RTT даёт только **верхнюю** границу расстояния (GEOSPATIAL-5). Поэтому промах E5 возникает и при правильной позиции: tromboning через другой город или медленная обработка ICMP.
  - **Доказанный промах:** проверенный probe в городе Y видит hop с 100 км × RTT_min < расстояние (X, Y) − (U_probe + `r_ref`), или попадание ≤ τ_hit у города, удалённого от заявленного X более чем на 500 км.
  - **Подозреваемый промах** — всё остальное, что выше τ_miss.
  - Доказанные и подозреваемые промахи отчитываются раздельно. Порог проверки грубых ошибок считается по доказанным промахам, анализ чувствительности — по подозреваемым.

**Правило независимости:** эталон не строится из того же наблюдения или источника, что и проверяемое значение. Для `ixp_lan_ixf` (ревизия 2):
- E5 выполняется **непересекающимся** набором probes и не раньше чем через 7 дней после классификации `ixp_member_locality`. Так проверяется воспроизводимость класса `local`, а не тот же результат повторно;
- независимые проверки IXP LAN — E2 и E4;
- **с ревизии 3 (R3-3)** для `ixp_lan_ixf` действуют иные правила:
  - условие допуска — проверка позиций probe (п. 6) и E2/E4;
  - воспроизводимость по E5 — мониторинговая метрика, а не условие допуска;
  - предел «не определено» ≤ 25% к этой паре не применяется.

  Гарантия шага 1 физическая (`rtt_bound` от проверенного probe). LAN IXP часто не маршрутизируется глобально, поэтому непересекающийся набор probes редко видит адрес, и доля «не определено» была бы недостижимо высокой.

**Правило пригодности:**
- для проверки радиуса эталон учитывается, только если `r_ref` ≤ 0,5 · проверяемого радиуса — иначе проверка вырождается;
- для проверки грубых ошибок — если `r_ref` ≤ 250 км, половина порога грубой ошибки 500 км `[E]`.

**2. Две проверки** (ревизия 2) — для каждой пары (`method`, `hop_class`) отдельно, n ≥ 100 эталонных hop'ов **на hold-out**, отчёт с 95% интервалом Wilson.

- **Проверка радиуса** — если для пары есть пригодный класс E1–E4.
  - Метрика — доля эталонов внутри диска: расстояние от центра hop'а до эталона ≤ проверяемого радиуса.
  - До калибровки проверяется `radius_raw_km`, после неё — `k_m · radius_raw_km`.
  - Порог — **≥ 90%** `[E]`.
  - Итоговый радиус — откалиброванный (`radius_basis = calibrated`).
- **Проверка грубых ошибок** — если пригодного для радиуса класса нет: радиус меньше 2 · `r_ref` всех доступных классов. Это IXP LAN и rDNS городского уровня.
  - Метрика — доля эталонов **без грубой ошибки** среди определённых. Без грубой ошибки — это попадание E5 или расстояние до E2/E4 ≤ `r_gross` + `r_ref` (≈ 300 км `[E]`). Порог согласован с рисуемым радиусом (ревизия 3, R3-2): масштаб 150 км не подтверждается исходом с ошибкой 150–500 км.
  - Порог 500 км `[E]` остаётся метрикой грубых ошибок в отчёте. Пара, которая проходит только при 500 км, подтверждает лишь масштаб 500 км и исключается: метод такого масштаба hop не позиционирует (п. 3).
  - Порог — **≥ 95%** `[E]`. Он строже, чем у проверки радиуса: грубая ошибка означает «не тот город или континент», а не «диск шире».
  - Доля «не определено» у E5 — ≤ 25% `[E]`, иначе проверка считается несостоявшейся: промежуточные ошибки (≈ 150–500 км) не должны прятаться в неопределённых.
  - Итоговый радиус — не меньше масштаба, который проверка подтверждает:
    - для `ixp_lan_ixf` — физическая граница шага 1 (`rtt_bound`);
    - для остальных — max(`radius_raw_km`, `r_gross`), где `r_gross` = 100 км × τ_hit + U_probe ≈ 150–200 км `[E]` (`radius_basis = gross_floor`; U_probe вместо константы 50 км — ревизия 3).

  Так rDNS городского уровня без пригодного эталона рисуется диском ≈ 150–200 км, а не 25 км — только после допуска правила (шаг 3) и внутри области валидности. Это всё ещё попадает в долю «≤ 200 км» G1.5-geo.
- **Без состоявшейся проверки** (n на hold-out < 100 или доля «не определено» > 25%, кроме `ixp_lan_ixf`) пара **не позиционирует** hop: hop идёт к следующему шагу каскада. Это исключение одной пары, а не всего метода: например, rDNS может быть исключён на `backbone` и работать на `dc_cloud`.

**3. Калибровка и hold-out** (ревизия 2).
- **Разбиение.** Эталон делится на `fit` и `holdout` (≈ 50/50 `[E]`) **группами** — IXP, /24 или /48, город, — чтобы один роутер или одна площадка не попали в обе части. Для пар rDNS — **группами по правилу** (домен оператора + шаблон; ревизия 3, R3-2): так hold-out меряет перенос на правила, которых не было в подборе. Разбиение фиксируется версией эталона.
- **`k_m`** подбирается **только на `fit`**: наименьший множитель в диапазоне [max(1; 2 · `r_ref` / `radius_raw_km`); 3] `[E]`, при котором доля попаданий достигает 90%.
  - Нижняя граница делает эталон пригодным по правилу пригодности.
  - Верхняя граница не даёт множителю «лечить» грубые ошибки. `k_m` исправляет только **систематическое занижение** радиуса.
  - Грубые ошибки ловятся тестами уровня hop'а:
    - классификация `local` / `remote` для IXP LAN (п. 7);
    - правило rDNS (regex на домен оператора) с ≥ 2 грубыми промахами на эталоне `[E]` отключается целиком: ошибки rDNS систематичны по правилу (неверно разобранный код города);
    - RTT-feasibility от всех проверенных probes, видевших hop.
- **Где считается правильность.** Правильность, G1.5-geo (до ревизии 3 — G0-5) и регрессия в CI считаются **только на `holdout`**. На выборке подбора `k_m` порог 90% выполняется по построению. Если эталона на пару меньше 200 — групповая 5-fold кросс-валидация; отчитывается out-of-fold доля.
- **Пара не участвует** в позиционировании, если:
  - n на hold-out < 100;
  - порог не достигается при `k_m` ≤ 3;
  - или откалиброванный медианный радиус > 500 км `[E]`.
- `k_m` сохраняется в `geo_method_calibration` на пару и версию.

**4. Стратификация и покрытие** (ревизия 2). Отчёт SP-05 — по каждой паре (`method`, `hop_class`):
- n на hold-out, доля, интервал Wilson, уровень проверки, доля «не определено» E5;
- **список непокрытых пар** и доля реальных hop'ов трасс SP-05, которые в них попадают — эти hop'ы идут к следующему шагу каскада;
- для `ixp_lan_ixf` отдельно — доля адресов участников с ответом на ping или видимых в MTR из города IXP и распределение классов `local` / `remote` / `undetermined`. Эта доля задаёт покрытие шага 1 (11.2 №28).

**5. Метрика точности** — доля hop'ов с итоговым `radius_km ≤ 200` (отчитываются также 100 и 300 км). Считается по реальным трассам — с ревизии 3 по трассам, накопленным в 1b, и измерениям Phase 1.5. Hop, которому ни одна допущенная пара не дала позицию, считается «без позиции». Таблица ниже задаёт режим **калиброванного профиля** (G1.5-geo). Если gate не пройден, остаётся профиль MVP — а не режим «список».

| Доля (по итоговым радиусам допущенных пар) | Что показываем |
|---|---|
| ≥ 50% | Диски + области |
| 30–50% | Только диски |
| < 30%, или ни одна пара не допущена | Калиброванный профиль не включается, остаётся профиль MVP (ревизия 3). До ревизии 3 — «геопроекции на карте нет: hop'ы списком с городом или страной» |

**6. Проверка позиций probe** (ревизия 2; заменена в ревизии 3, R3-1). Город probe Globalping определяется geo-IP (MaxMind, IPinfo, Fastly) `[S]` или **вручную владельцем** в пределах страны `[V]` («Метод», п. 8). Отсутствие нарушений скорости света по ориентирам на других континентах город не доказывает. Условие «≤ 100 км × RTT_min» выполняется в любой точке диска такого радиуса, и ошибка в 200–800 км проходит. Пример: probe заявлен во Франкфурте, а стоит в Амстердаме; ориентир в Лондоне при RTT ≈ 7 мс даёт допуск 700 км `[E]`.

Поэтому probe используется в E2, E5, классификации `ixp_member_locality`, шаге 2 каскада и RTT-фильтре, только если он **якорь** — по одному из двух оснований:
- **(а) тег облачного региона** — правило профиля MVP, п. 1; U_probe = U_anchor = 100 км;
- **(б) положительное доказательство города:** RTT_min ≤ 1 мс хотя бы до одного ориентира с известной позицией **в заявленном метро** — ≤ 100 км по физике, без калибровки.
  - U_probe вычисляется, а не задаётся константой: это радиус области пересечения дисков 100 км × RTT_min + `r_ref` ориентира вокруг всех пропингованных ориентиров (constraint-based geolocation `[S]`).
  - Probe с U_probe > 100 км `[E]` не используется.
  - Ориентиры:
    - собственные серверы NetScope;
    - адреса E3 — после ответа SP-01;
    - парк ориентиров (§8.1) — только по условию пересмотра №29.

U_probe подставляется во все формулы вместо прежней константы 50 км: радиус шагов 1 и 2, `r_ref` E1 и E2, `r_gross`.

Остальные правила проверки:
- **Проверка по ≥ 6 ориентирам** на разных континентах (нет нарушений скорости света) остаётся **фильтром грубых ошибок**, но позицию не доказывает и якорем probe не делает.
- **Согласованность с другими probes города** (≤ 5 мс) снята как недостаточная: 5 мс ≈ 500 км `[E]`.
- **Облачный тег против города.** Если заявленный город противоречит региону облачного тега, probe исключается.

Уникальных ID у probes нет `[V]`. Результат проверки по основанию (б) кешируется в `probe_position_check` по кортежу метаданных на 30 дней. Повторный вызов тех же probes идёт через `id` измерения в `locations` `[V]`. **Если в кортеже несколько probes с разными профилями RTT до ориентиров, кортеж считается непроверенным** (R3-1). Основанию (а) кеш не нужен: тег приходит в каждом результате.

**7. Классификация участников IXP в проде** (`ixp_member_locality`, ревизия 2; с ревизии 3 — Phase 1.5, в профиле MVP не нужна). Для адреса участника из IX-F allowlist:
- **`local`** — RTT_min ≤ τ_hit хотя бы от одного проверенного DC-probe в городе IXP. Способы: ping; MTR к префиксу AS участника, если адрес не отвечает на ping; пассивно — из любого измерения, где проверенный probe в городе IXP видел адрес с таким RTT. Для многогородских IXP проверка идёт по каждому городу площадок; центр позиции — город попадания;
- **`remote`** — RTT_min ≥ τ_miss от всех (≥ 2) таких probes;
- **`undetermined`** — всё остальное: нет ответа, нет проверенного DC-probe в городе, RTT между порогами.

Как работает кеш:
- срок действия записи — 30 дней, обновление — раз в месяц;
- при первом появлении адреса hop получает `undetermined`, классификация ставится в очередь под-бакета системных тестов (раздел 5.5);
- старые измерения не пересчитываются: нормализация фиксируется на момент завершения.

Шаг 1 каскада применяется только к `local`.

**8. Непрерывная проверка — с включения калиброванного профиля** (ревизия 1; поведение при малом n — ревизия 2; до ревизии 3 — «с 1b»). В MVP поток `calibration_pair` типа `geo` не пишется. Сводки `measurement_hop` (RTT_min по hop'ам) и `vantage_point` с тегами probe хранятся бессрочно (раздел 3.1) и служат входом эталона Phase 1.5. Отдельного сбора в MVP не нужно.
- **Что пишется.** Для каждого hop'а с независимым эталоном E1–E5 — `calibration_pair` с `pair_kind = geo`: `method`, `hop_class`, `check_kind`, `radius_raw_km`, `radius_km`, `calibration_version`, класс эталона, `r_ref`, расстояние или исход E5, попадание.
- **Еженедельная задача** считает долю по каждой паре (`method`, `hop_class`) на окне 30 дней. В расчёт идут только записи `calibration_pair`, не участвовавшие в подборе действующей `calibration_version`. Записи, собранные после подбора версии, — out-of-sample по построению.
- **При n < 100 за 30 дней:**
  - окно расширяется до **90 дней**;
  - запускаются **целевые эталонные ping'и** E5 по hop'ам этой пары из свежих измерений: ≈ 300–600 тестов в месяц `[E]` — меньше 0,3% платформенной ёмкости ≈ 252 тыс. тестов в месяц, в пределах под-бакета раздела 5.5;
  - пара рисуется дисками, только если n ≥ 100 набрано за ≤ 90 дней. Иначе шаг для этой пары не применяется (hop идёт к следующему шагу), а владельцу (geospatial) уходит алерт.
- **При доле ниже порога своей проверки и n ≥ 100:**
  - алерт;
  - новая версия `k_m`: подбирается на окне и проверяется на следующем окне. Применяется к новым измерениям, старые сохраняют свою `calibration_version`;
  - если `k_m` выходит за предел п. 3 или проверка грубых ошибок не проходит, пара отключается конфигурацией.

**Phase 1.5 — кабельные кандидаты (`physical_inferred`).** Условия (ревизия 4, S5-04): C-04 = лицензия; **калиброванный профиль включён (G1.5-geo пройден)** — скорингу нужны позиции обоих концов морского сегмента, а профиль MVP позиционирует hop'ы только в пределах ≈ 1–2 мс от якоря; top-1 ≥ 60–70% `[E]` на эталоне Phase 1.5 (`geo_reference`, hold-out) с латентной проверкой; UX-проверка пройдена. SP-05 эталон не строит. Метод — Nautilus-подобный скоринг (routing §B.4); потолок Low.

### 5.7. Confidence Score (D-21)

**Ревизия 4, ч. 2 (S6-41): в MVP Confidence Score — порядковая шкала по таблице правил, без численного индекса.** Веса `[E]`, T½ и пороги score без калибровки (она — Phase 2) дают ложную точность; честность в UI держат класс доказательства и репрезентативность. ТЗ §6 требует Confidence Score «где это технически оправдано» — в MVP оправдан порядковый уровень.

| Шаг | Правило MVP |
|---|---|
| База уровня наблюдения | S0, S1 и `measured` — High; S2 — Medium; S3 — Low; S4 — Speculative |
| Флаги маршрута | MOAS у префикса B или AS_SET → ≤ Medium; данные RIB-вида старше 10 ч → на ступень ниже; `measured` старше 30 мин — подпись возраста |
| Элементные флаги | `UNCONFIRMED_HOP_AS`, подозрение на ECMP для рёбер hop→hop → элемент ≤ Low и указан в `weakest`; уровень маршрута не понижают |
| Потолок по типу | `logical_inferred`, гео-гипотезы, кабельные кандидаты, морские участки — ≤ Low (как ниже) |
| Итог | `final_level` = min(уровень наблюдения, потолок репрезентативности из таблицы ниже) |

API в MVP: `confidence {level, observation_level, weakest, coverage, basis[]}`, `representativeness {level, substituted_from, cap}` — **без `score`**. Числовой индекс ниже (факторы B, F, A, M, G; значения S5-02, S5-03, S5-07) включается в Phase 2 после калибровки по `calibration_pair` типа `path` (ECE < 0,05) — аддитивным изменением `/v1`. Confidence узла `geo_projection` в MVP — основание и радиус (`rtt_bound`, ≤ 300 км), без числа.

Дальше — **числовой индекс Phase 2** (до ревизии 4, ч. 2 — MVP):

- **Элемент.** c_e = взвешенное геометрическое среднее факторов (routing §C). Стартовые веса `[E]`: w_B 0,35, w_F 0,15, w_A 0,20, w_G 0,15, w_M 0,15.
  - B — тип наблюдения;
  - F — свежесть, F = max(0,3; 2^(−age/T½)); T½ для RIB-вида и `as_adjacency` — 24 ч `[E]` (F(10 ч) ≈ 0,75, без «пилы» внутри цикла ingest), для `measured` — по routing §C; калибровка T½ — Phase 2 (ревизия 4, S5-07);
  - A — согласованность источников, Beta-среднее;
  - G — точность геолокации, 1/(1 + r/50 км), где r — **итоговый** `radius_km` (раздел 5.6, FR-2, R2-1, R3-1, R3-2):
    - **в профиле MVP** (ревизия 3) r — только физическая граница `rtt_bound` от probe-якоря (`position_basis = cloud_region`), ≤ 300 км. Радиус не меньше U_anchor = 100 км, поэтому при r ≈ 100–300 км G ≈ 0,14–0,33 — низкий вклад, как и должно быть при грубой, но верной позиции;
    - **в калиброванном профиле Phase 1.5** — радиус пары (`method`, `hop_class`), прошедшей свою проверку по G1.5-geo: откалиброванный (`calibrated`), физическая граница по RTT (`rtt_bound`) или нижняя граница проверки грубых ошибок (`gross_floor`). `gross_floor` допустим, только если порог попадания согласован с рисуемым радиусом (≤ `r_gross` + `r_ref`), правило rDNS допущено, а hop лежит в области валидности (R3-2).

    Заявленный, непроверенный радиус в G не попадает. У hop'а без позиции G в среднее не входит, причина (`reason_code`) пишется в `basis[]`.

    **Ревизия 4 (S5-03):** G входит только в confidence узла `geo_projection` (позиции hop'а) и **не входит** в c_e элемента для `score` маршрута: верная грубая позиция не должна понижать достоверность наблюдения. Веса элемента маршрута без G перенормированы: w_B 0,41, w_F 0,18, w_A 0,23, w_M 0,18 `[E]`. Точность позиции показывается подписью радиуса и confidence узла;
  - M — однозначность IP→AS.

  **Потолок по типу:** `logical_inferred`, гео-гипотезы, кабельные кандидаты и морские участки не выше Low.
- **Репрезентативность** (ROUTING-3, IR-3) **не входит в среднее**. Это потолок итогового уровня:

  | Уровень | Потолок |
  |---|---|
  | L0 / S0 | Нет |
  | L1 / S1 | High |
  | L2 / S2 (один U) | Medium |
  | L3 / S2 (несколько U) | Medium |
  | L4 / L5 / S3 | Low |
  | S4 | Speculative |

- **Маршрут:**
  - `score` — взвешенное геометрическое среднее элементов;
  - `weakest` — значение и позиция;
  - `coverage`;
  - `level` ∈ High (≥ 0,80) / Medium (0,50–0,79) / Low (0,20–0,49) / Speculative (< 0,20), с понижением при `weakest < 0,2`;
  - `basis[]` — разложение «почему такой score».
- **UI** (IR-17, FRONTEND-11):
  - главная подпись — класс доказательства и точность (радиус);
  - две строки: «Достоверность наблюдения» и «Насколько это путь из A»;
  - числовой score — только в пояснении, как «индекс достоверности (не вероятность)»;
  - уровень берётся из API, клиент его не пересчитывает;
  - Speculative скрыт по умолчанию: маршрут уровня Speculative (в том числе S4) — свёрнутая строка «есть гипотеза уровня Speculative, скрыта» с кнопкой показа; на карте — только после раскрытия (ревизия 4, S5-67); методика публикуется.
- **Калибровка.** Phase 2, isotonic regression на `calibration_pair` (собственные измерения пишутся с 1b). В `commercial` калибровать на данных Atlas нельзя без разрешения (ROUTING-12). Цель — ECE < 0,05 `[E]`.

### 5.8. Сравнение маршрутов

- **Проекции.** Только через `projection` на общей гранулярности. Между логическим и измеренным путём надёжна **только AS** (ROUTING-9). IXP и город для логического пути — гипотезы с потолком Low. В MVP «общие IXP и города» сравниваются только между измеренными путями.
- **Метрики:**
  - число AS и hop'ов;
  - RTT min/p50 — для измеренных;
  - RTT_lb (нижняя граница по расстоянию) — для логических;
  - общие AS / IXP / города;
  - Jaccard;
  - LCS-выравнивание.
- **Где считается.** Выравнивание (LCS/Myers с удалением prepending, AS_SET, route server'ами и свёрткой siblings по группе opaque-id) считает **backend**. Клиент только рисует; локальный расчёт допустим лишь для hover (FRONTEND-3).
- **IP-уровень** — только «измеренный против измеренного», после 2–3 повторов для выявления «ромбов» ECMP и со штрафом confidence (IR-9).
- **Время.** `compare` несёт окно `observed_at`. Предупреждение `TIME_WINDOW_MISMATCH` (IR-18): для пары одного `kind` — при разнице > 6 ч `[E]`; для пары `logical_observed` ↔ `measured` — > 16 ч `[E]` (цикл RIB-вида 8 ч + допуск staleness 2 ч + 6 ч); калибровка — SP-08 (ревизия 4, S5-12).
- **Фазы.** 1a — уровень AS (число, общие AS, Jaccard, LCS); 1b — IXP и город для измеренных, RTT.
- **Метрики ТЗ «длина, доступность, стабильность»** (ревизия 4, ч. 2, S6-18):
  - **доступность** — 1b, только `measured`: в результате `reached` (последний hop — цель) и `dst_loss_pct` последнего hop'а из MTR; в `compare.metrics` — `reached_share`;
  - **физическая длина** — Phase 1.5 с калиброванным профилем: `distance_lb_km` — нижняя оценка по большой окружности через позиционированные элементы (`ST_Length(geography)`); в 1a/1b не отдаётся;
  - **стабильность** — Phase 2 (история, повторные измерения); `originated_at` в `PathObservation` — тоже Phase 2.

  Новые поля — аддитивное изменение `/v1`.
- **Гранулярность «город» для `measured` в 1b** (ревизия 4, S5-01) — только элементы с явным основанием: метро probe-якоря (`position_basis = cloud_region`); город площадки **одноплощадочного** IXP из IX-F (один `switch[].city`) с подписью «город IXP, не позиция роутера» — у многоплощадочного IXP элемент только сам IXP; город точки B по DB-IP с подписью «по geo-IP». Город hop'а по DB-IP, rDNS или заявленной позиции probe элементом не является (контрактный тест профиля, §2.6).

### 5.9. Отношения AS и инференс (C-03 = B+)

- **MVP:**
  - `as_adjacency` из топологического набора всех peer'ов RIS и RouteViews (раз в сутки; при SP-03 > 2 ч — реже или на эфемерной VM);
  - `position_stats`;
  - наблюдаемый stub и его upstream-кандидаты;
  - transit degree для LOD.

  Cone и `rel_type` не показываются.
- **Phase 1.5** (ревизия 1, FR-3; было «Phase 1» без места в плане): собственный инференс по методу AS-Rank / serial-1 работает в shadow-режиме. Он не меняет показываемые пути и метки и сравнивается с CAIDA в `qa_caida`. Объём — ≈ 1–1,75 ИМ `[E]` (3–5 инженеро-недель + 1–2 недели валидации, оценка routing в C-03), первые 1,5–2 мес. Phase 1.5. Если SP-03 покажет охват S0–S2 < 50% (условие пересмотра №11), работа поднимается в 1b за счёт ступеней 1–2 лестницы сокращений (раздел 7.7).
- **Phase 2:** публичные типы с меткой «inferred», если QA показал согласие c2p ≥ ≈ 90% `[E]` (p2p меряется отдельно); customer cone; `logical_inferred` с valley-free и потолком Low.
- **CAIDA:**
  - изолированный QA: без обучающей разметки, без join с prod, только агрегированные метрики;
  - публикация метрик согласия — с цитированием и отчётом в CAIDA;
  - оверлей — только в карточке одной AS по письменному разрешению для этого оператора; никогда в PMTiles и bulk; в `commercial` выключен до лицензии UC San Diego OIC.

### 5.10. Изменения маршрутов, альтернативы, точки отказа

| Функция | Фаза | Как |
|---|---|---|
| Детектор изменений | Phase 2 | Path epochs по watchlist; updates — пакетно с Phase 1.5; RIS Live — при алертах < 15 мин |
| Альтернативные маршруты | Phase 2 | `logical_inferred` top-k (valley-free по собственным отношениям), потолок Low |
| Точки отказа | Phase 3 | Название — **«наблюдаемая зависимость и концентрация путей»**: доля наблюдаемых путей через X (в духе AS hegemony), what-if только по наблюдаемым путям, метка «нижняя граница связности». Формулировка «единственная точка отказа» не используется. Кабельный what-if — только при лицензированном слое и с потолком confidence (IR-19) |

---

## 6. Источники данных

### 6.1. Источники по фазам и лицензионным уровням

Уровни: **A** — брать сразу (условия соблюдаются атрибуцией); **B** — нужно письменное разрешение; **C** — платные; «Исключить», «Отложить». Нормативный реестр условий — infra §C и §D.3 плюс эта таблица (INFRA-12).

| Источник | Уровень | Условия | Использование | Публичный показ с фазы |
|---|---|---|---|---|
| RIPE RIS MRT | A | Коммерция разрешена по умолчанию, атрибуция (логотип, ссылка, boilerplate); разрешение **отзывное** `[V]` | RIB-вид, смежность, origin | 1a |
| RouteViews MRT | A | CC BY 4.0 + Commercial Terms, атрибуция, отзывно `[V]`; текст страниц и футер — BY `[V]` (перепроверка Stage 5), на BY-SA ведёт одна ссылка — SP-01; профиль — `share_alike = false` (ревизия 4) | То же | 1a |
| RIS Live | A | Условия RIS; аутентификация «may change» `[V]` | — | Phase 2 |
| RIPEstat | B | Коммерция, перераспространение и комбинирование — по письму (ст. 3.3) `[V]` | Только dev и прототип | — |
| RIR extended delegated stats | A после проверки SP-01 (FR-14) | Условия RIR `[U]` | Группы opaque-id; страна регистрации — только справочно | 1a, если SP-01 подтвердил условия; иначе без группировки |
| RDAP | A после проверки SP-01 (FR-14) | Условия и rate limits RIR `[U]` | Имена организаций (кеш) | 1a, если SP-01 подтвердил условия; иначе имя AS из iptoasn |
| iptoasn | A | PDDL | Имена AS; fallback IP→AS | 1a |
| BGPKIT Broker, публичный API (ревизия 4, S5-16) | Инструмент | Индекс метаданных MRT; данные остаются под условиями RIS и RouteViews. Условия `api.bgpkit.com` `[U]` — SP-01. `license_profile`: метаданные, `display_scope = none` | Индекс файлов MRT (D-12) | Не показывается; запасной путь — self-host Broker (MIT) или листинги архивов RIS и RouteViews |
| RPKI VRP (5 TAL) | A с оговоркой | ARIN TAL → ARIN RPA принимает юрлицо. ROV в UI — informational; API-выгрузка VRP — после юриста; `license_profile` на каждый TAL (INFRA-6, ROUTING-14). **Получение (ревизия 4, S5-31):** суточный снимок архива RIPE NCC `ftp.ripe.net/rpki/<tal>.tal/YYYY/MM/DD/` (`roas.csv.xz` или `output.json.xz` Routinator, `.sha256`) — все 5 TAL `[V]`; условия архива и применимость ARIN RPA к VRP, валидированным третьей стороной, — SP-01 `[U]`; ветка — собственный relying party (условие №36) | ROV-статус «по снимку VRP на дату D» (`rpki_vrp`) | 1a |
| GeoNames | A | CC BY 4.0 | Города, поиск, `name_ru` | 1a |
| Natural Earth | A | PD | Страны | 1a |
| DB-IP Lite | A | CC BY, ссылка на страницах с результатами | Гео конечных точек; prior для hop'ов | 1a |
| OSM / Protomaps basemap | A | ODbL Produced Work, видимая атрибуция OSM; условия получения сборки — `[U]` (SP-01, SP-04) | Подложка | 1a |
| Nominatim (публичный) | A | ODbL; ≤ 1 запрос/с, разово, backend | Только отдельная таблица, без join к слоям PeeringDB и TeleGeography (INFRA-9) | — |
| Wikidata | A | CC0 | Справочно; кабели — только в варианте B C-04 | — |
| **Globalping** | **B** | ToS §4 — reuse по письменному разрешению в любом режиме; §3 — результаты публичны; §5, §6.3 — без обхода лимитов `[V]` | `measured` | 1b после G0-2 |
| PeeringDB | B | AUP: «Internet operational purposes approved by PeeringDB»; «any other commercial application» исключено; bulk — по одобрению. Вне одобренных целей без разрешения запрещены воспроизведение, **хранение в retrieval system** и передача `[V]` (перепроверено 2026-12-15, R2-3). QA как «Internet research and analysis» — толкование, а не разрешение | **C-07′ (ревизия 1, FR-1; R2-3).** До `license_grant` (или заключения юриста по G0-1 для оператора-НКО или исследовательского проекта): `internal_use_allowed = qa_only` — только dev, staging без публичного доступа и QA в `qa_pdb`. И только при **положительном** заключении юриста о QA-использовании или после письма PeeringDB. QA-агрегаты по PeeringDB не публикуются; в фикстурах — синтетические записи. Производные PeeringDB (гео hop'а `ixp_lan_pdb`, коррекция IP→AS по `netixlan`, группы `org`, ASN route server'ов) в публичных ответах **не участвуют**. После grant — `pipeline` в объёме grant | По классам, перечисленным в grant (C-07′) |
| IX-F export (по IXP) | B / allowlist | Условия у каждого IXP свои `[S]`; в схеме полей лицензии нет `[V]` | Публичный слой IXP; LAN-префиксы и адреса участников → метки, гео и IP→AS hop'ов; ASN route server'ов (`services[].type = ixrouteserver`) `[V]`; ≤ 35% IXP `[E]` | 1a, после проверки условий каждого IXP |
| IXPDB (Euro-IX) | B | Условия `[U]`; связь с PeeringDB `[U]` (`pdb_id` в записях) | Индекс IX-F | По письму |
| CAIDA AS-rel, AS2Org, Hoiho, ITDK | B | Public AUA: copy/modify/use, «no implied licenses», цитирование и отчёт `[V]` | QA (`qa_caida`) | Оверлей — по письму (раздел 5.9) |
| RIPE Atlas | B | Ст. 4.5 — коммерческое использование данных по разрешению; ст. 3.1 — цели `[V]`. Кредиты: членство, спонсорство, перевод, ваучер (INFRA-11) | — | Phase 2 |
| RIPE IPmap | B | Явного права на перераспространение нет (ст. 3.5) `[V]` | Каскад гео | По письму |
| TeleGeography Geocoded Data | C | Только платная годовая лицензия; публичные JSON и GitHub-копии запрещены `[V]` | Кабели, landing points; возможно, Data Center и IX | 1b при G0-6 |
| MaxMind / IPinfo (платные) | C | По бюджету | — | — |
| IPinfo Lite | Исключён из MVP | CC BY-SA: риск производной базы (DATA-9) | — | Возврат по замеру |
| IP2Location LITE, CC BY-SA-базы DB1, DB11, ASN (ревизия 4, S5-22) | Исключён из MVP | То же основание, что у IPinfo Lite: share-alike производной базы | — | Возврат — только через пересмотр |
| MaxMind GeoLite | Отложить | «internal business purposes» `[V]` | — | — |
| Cloudflare Radar API (NC), PCH (NC-SA), публичные JSON submarinecablemap и GitHub-копии, Infrapedia, ITU BBmaps, IP2Location LITE вне CC, скрейпинг HTML HE и bgp.tools | Исключить | NC и NC-SA исключены **в любом режиме** (INFRA-10) | — | — |
| AfTerFibre | Отложить | До юридической оценки | — | — |

**Таблица «функция MVP → источник → запасной путь»** (INFRA-3):

| Функция | Источник | Запасной путь |
|---|---|---|
| Логический путь | RIS + RouteViews (A) | Отзыв одного — работа на втором |
| Имя AS | iptoasn | — |
| Организация | Группа opaque-id + имя из RDAP (после SP-01) | Имя AS из iptoasn; PeeringDB `org` — только после grant (C-07′) |
| Siblings для L3 и сравнения | Группа opaque-id (внутри одного RIR) | Без группировки между RIR |
| Соседи и якоря LOD | `as_adjacency`, `position_stats`, transit degree | — |
| Слой IXP | IX-F allowlist («неполно») | PeeringDB после grant; при отказе — решение до Phase 1 (G0-9) |
| Слой facility | PeeringDB после grant | TeleGeography Data Center при лицензии; иначе слоя нет |
| Кабели | TeleGeography (C-04) | Нет (C) |
| `measured` | Globalping (письмо) | Урезанный MVP «BGP-атлас» (раздел 7.5) |
| IP→AS hop'ов | IX-F allowlist (IXP LAN) → RIB → iptoasn | PeeringDB `netixlan` после grant |
| Гео hop'ов | **MVP (ревизия 3):** RTT-граница от probe-якоря (системный тег облачного региона Globalping) + подпись IXP из IX-F без позиции роутера; rDNS — сырой PTR; DB-IP — страна текстом. **Phase 1.5 (G1.5-geo):** RTT + IX-F (только адреса участников с классом `local`) + rDNS с допуском правил + DB-IP prior; радиусы проверены по эталону — проверка радиуса или грубых ошибок по парам (`method`, `hop_class`) (FR-2, R2-1, R3-2) | IPmap, Hoiho — после писем; PeeringDB — после grant |

### 6.2. Лицензионный режим продукта (C-02)

1. **Форма запуска** — без платных тарифов, рекламы, страницы тарифов и листа ожидания платного плана. Лендинг раннего доступа к бесплатной бете допустим.
2. **Дисциплина источников — коммерческая с первого дня.** Ядро MVP работает на переносимом наборе: RIS, RouteViews, уровень A, IX-F по allowlist, собственный инференс, Globalping по письму. Источники, допустимые только некоммерчески, — за флагами; включаются по `license_grant`, где описаны реальный оператор и его будущий коммерческий путь. **Дисциплина распространяется на производные значения** (ревизия 1, FR-1): источник с `internal_use_allowed ≠ pipeline` или непубличным `display_scope` не может быть предком публичного значения — позиции hop'а, ASN hop'а, группы организаций, калибровочного коэффициента. Механизм — lineage значений (раздел 3.5) и тест невмешательства (раздел 2.6).
3. **Оператор и юрисдикция** — gate G0-1. Если оператор — НКО или исследовательский проект, community-толкования допускаются по заключению юриста.
4. **Лицензионный гейт перехода к платным функциям** (PRODUCT-6):
   - у каждого источника платной функции есть коммерческий grant;
   - есть юридическое заключение;
   - ToS и политика приватности обновлены.

   Платные функции строятся на собственной добавленной ценности: сохранённые сценарии, история, шаринг, API-квоты. Это не перепродажа данных источников. Донаты и гранты в `community` — только после проверки юристом по каждому источнику. **Пожертвования без привязки к функциям — тоже только после заключения юриста** (считается ли приём пожертвований коммерческим использованием по условиям RIS и Globalping); до него кнопки нет (ревизия 4, S5-72).
5. С MVP хранятся `license_regime_at_collection`, lineage и `purge_on_termination`. NC и NC-SA исключены в любом режиме. Режимы `community` и `commercial` — конфигурация, а не форк. Источник отключается без изменения кода ядра.

### 6.3. Письма и проверки Phase 0 (SP-01)

| Адресат | Что спросить | Что блокирует | Gate |
|---|---|---|---|
| Globalping Limited (legal@globalping.io; OAuth — d@globalping.io) | Показ результатов в продукте, в том числе будущем платном; раскрытие модели «пользователи запускают измерения через наш аккаунт»; custom limits и кредиты на юрлицо; реализация traceroute (Paris или flow-id); контакт для инцидентов и порядок блокировки; OAuth для Phase 2.<br>**Ревизия 3 (R3-1, R3-7):**<br>(а) метаданные probes — системные теги облачного региона и провайдера, город — служат основанием позиции на публичной карте с 1b;<br>(б) с Phase 1.5 — **системные измерения** NetScope: ping и MTR из probes к ориентирам, к адресам hop'ов и интерфейсам участников IXP. Объём — не больше потолка ≤ 5% ёмкости ≈ 12,6 тыс. тестов в месяц (оценки ≈ 3–11 и ≈ 4–13 тыс. — 11.2 №30; ревизия 4, S5-39). Их результаты и метаданные probes — эталон и коэффициенты для публичного вывода;<br>(в) как назначается тег облачного региона (диапазоны провайдера; Local Zones) и может ли владелец probe его менять.<br>**Ревизия 4 (S5-20, IR15-8):**<br>(г) хранение результатов в NetScope: сырьё 90 дней, сводка без `user_id` — бессрочно; показ другим пользователям NetScope;<br>(д) форма атрибуции;<br>(е) два серверных аккаунта — prod и staging (staging — только тесты, минимальный трафик), чтобы это не читалось как обход лимитов ToS §5;<br>(ж) допустимость R&D-измерений SP-05 (≈ 2–5 тыс. тестов) до разрешения; результаты внутренние и до G0-2 не публикуются.<br>Копия ToS с датой и хешем сохраняется в SP-01 | `measured`; (а) — диски профиля MVP; (б) — калиброванный профиль Phase 1.5 | **G0-2** (до старта 1b) |
| PeeringDB (письмо — в первый день Phase 0) | (1) QA- и dev-использование в изолированной схеме; (2) внутренняя обработка в prod для этого оператора, **включая производные значения в публичных ответах**: метка IXP на hop'е, позиция hop'а по `ixpfx`/`ixfac`, коррекция IP→AS по `netixlan`, группы `org`, ASN route server'ов; (3) классы `per_object`, `aggregate`, `bulk` (PMTiles); (4) гипотезы точек стыка | Любое использование PeeringDB вне `qa_pdb`: слои IXP и facility, метки и гео hop'ов вне IX-F allowlist (C-07′) | G0-9 |
| Публичные списки IP-диапазонов облаков и хостеров | Допустимость использования как эталона геолокации (E3) и как ориентиров для проверки probe. Кандидаты — также geofeed'ы хостеров по RFC 8805: они выпускаются для геолокации `[E]` | **MVP не блокирует** (ревизия 3, R3-1): якоря MVP — по системному тегу Globalping, а не по файлам провайдеров. В Phase 1.5 — класс эталона E3, калибровка τ_hit и ориентиры основания (б) проверки probe. Без E3 проверенных probes, кроме облачных, нет, а значит нет E1, E2, E4, E5 и классификации. Прежний запасной путь «E1, E2, E4, E5 со стартовым τ_hit» (R2-1) не работал. Запасной путь теперь другой: парк ориентиров (§8.1, условие №29), иначе калиброванный профиль только на облачных якорях | G1.5-geo (до ревизии 3 — G0-5) |
| Euro-IX / IXPDB (ixpdb-admin@euro-ix.net) | Условия API; происхождение данных и связь с PeeringDB | Запасной путь для IXP | G0-9 |
| IXP из allowlist (IX-F) | Условия использования export по каждому IXP | Слой IX-F | До 1a |
| TeleGeography | Цена в год и пакет с Data Center и IX; публичные векторные тайлы; карточки через API; режимы; атрибуция; лимит MAU; срок; граф кандидатов | Кабели | **G0-6** (неделя 6) |
| RIPE NCC | Atlas: коммерческое использование (ст. 4.5) для этого оператора; IPmap (ст. 3.5); при необходимости RIPEstat в prod | Atlas (Phase 2), IPmap в каскаде | Не блокирует MVP |
| CAIDA (data-info@caida.org) | AS-rel, AS2Org, Hoiho, ITDK: (а) показ по одной AS с цитированием; (б) bulk, API, тайлы; (в) путь в commercial (OIC) | Оверлей CAIDA, Hoiho | Не блокирует MVP |
| ARIN (routing.security@arin.net) | RPA: публичный показ ROV-статуса в продукте, в том числе платном; применимость RPA к VRP ARIN из архива RIPE NCC (ревизия 4) | ROV-статус в публичном продукте | До публичной беты |
| RouteViews | Подтвердить BY (текст BY `[V]`, расходится одна ссылка) | Атрибуция | Не блокирует |
| RIR (5), ревизия 4 | Условия extended delegated stats и RDAP для группировки и имён (FR-14) | Группы opaque-id, имена организаций | До 1a |
| bgp.tools, ревизия 4 | Условия `asns.csv` (D-28) | Кандидат имён AS | Не блокирует |
| RIPE NCC (архив RPKI), ревизия 4 | Условия использования суточного архива VRP `ftp.ripe.net/rpki` в публичном продукте | ROV-статус (иначе свой RP, условие №36) | До публичной беты |
| BGPKIT, ревизия 4 | Условия публичного API Broker | Индекс MRT (иначе self-host) | До 1a |
| Protomaps | Условия получения сборки и fair use `[U]` | Подложка | G0-4 |
| Юрист | Заключение: оператор, режим C-02, ToS NetScope, политика приватности, DPIA, 152-ФЗ и GDPR, RPA; смета. **Ревизия 4 (IR15-7):** договор и график — до старта Phase 0; очерёдность: оператор (G0-1a) → Globalping, PeeringDB и допустимость R&D SP-05 → ToS, приватность, DPIA, сроки хранения (связь «пользователь — измерение» 12 мес., бэкапы 14 дней) → ARIN RPA и архив VRP → пожертвования; заключения для 1b — к середине 1a | Публичный запуск | **G0-1, G0-7** |

**Обязательно до публичной беты** — без этого соответствующая функция не выходит:
- письмо Globalping (иначе нет `measured`);
- заключение юриста и опубликованные ToS, политика приватности, opt-out, `abuse@`, `security.txt`;
- принятие ARIN RPA юрлицом;
- лицензия TeleGeography — если показываются кабели;
- `license_grant` PeeringDB — если показываются слои PeeringDB **или производные из него значения** (FR-1);
- условия каждого IXP — для IX-F-слоя.

---

## 7. MVP и фазы

### 7.1. Phase 0 — spikes и gates (8 недель `[E]`, ревизия 1)

**Статус кода spike'ов** (ревизия 1, FR-3). Gates G0-4, G0-5 и G0-10 нельзя пройти на одноразовых прототипах: им нужны ingest набора путей, RIB-вид, S0–S4, `GET /v1/routes`, каскад геолокации, SPA с картой и Worker. Поэтому:
- **SP-03, SP-04, SP-05 — walking skeleton**: тонкий сквозной срез по стандартам prod (CI, тесты, ревью, миграции D-25, fitness-функции раздела 2.6). Этот код — **первая итерация 1a/1b**. Его объём (≈ 3–3,5 ИМ `[E]`) переносится из 1a в Phase 0 и не считается дважды (раздел 7.7);
- SP-02, SP-06, SP-07, SP-08 — исследовательский код, который выбрасывается. В 1a переходят только параметры и выводы;
- Phase 0 удлиняется с 6 до **8 недель**: 6 недель × 4 FTE не вмещают walking skeleton вместе с остальными spike'ами (оценка ≈ 6–7 ИМ против ёмкости ≈ 5,6 ИМ `[E]`). Сроки gate'ов с внешней зависимостью не сдвигаются: G0-6 — по-прежнему неделя 6.

**Ревизия 4, ч. 2 (S6-37, S6-34, S6-08).**
- **Walking skeleton Phase 0 — SP-03 и SP-04** (зачёт в 1a ≈ 2,5–2,75 ИМ). **SP-02 и SP-05** уходят с критического пути Phase 0 в первую половину 1a; G0-3 и G0-5 — на контрольной точке «середина 1a». Код SP-05 — основа 1b. Это снимает перегрузку роли routing в Phase 0. Phase 0 остаётся 8 недель (внешние gate'ы); освободившееся (≈ 1–1,25 ИМ) — «запас Phase 0» и ранние работы 1a.
- **T0 и чек-лист дня 0.** Все сроки плана считаются от T0 — дня, когда выполнено:
  1. оператор (юрлицо) и юрисдикция — G0-1a;
  2. владельцы аккаунтов и биллинга на юрлицо оператора: Hetzner (Robot), DigitalOcean, Cloudflare, GitHub (организация), Globalping (prod; staging — по пункту (е) письма G0-2);
  3. DPA с субпроцессорами подписаны оператором;
  4. договор с юристом заключён (IR15-7);
  5. команда укомплектована по составу §7.7 (имя на каждой роли);
  6. заказчик подтвердил последовательность «атлас сначала» (S6-37) и бюджет, включая порядок затрат на юриста (≈ $12–50 тыс. `[E]`, вне потолка, лимит — G0-7).

  Без п. 1–5 Phase 0 не стартует: T0 сдвигается. Резервный путь ревизии 4 «письма с пометкой "оператор будет подтверждён"» отменён — аккаунты, биллинг и DPA требуют юрлица. Лендинг SP-10 — после G0-1a и уведомления о приватности от юриста.
- **Стенд G0-10 и G0-4** — prod-хосты (2 × AX42, S6-01), закупка в неделю 2–3, полный набор 60 + 40 сессий; Cloudflare — staging-зона.

| Spike | Содержание | Выход |
|---|---|---|
| SP-01 | Письма и юрист (раздел 6.3). Письмо PeeringDB — в первый день | Ответы, заключение, смета |
| SP-02 | Экономика и поведение измерений: пиковый час (доля 10–15% `[E]`), реальное число тестов на сценарий, MTR (таймаут, стабильность hop'ов, `flow_stable`), custom limits. **Ревизия 4, ч. 2:** первая половина 1a; проверка модели очереди и сглаживающего лимитера (S6-27) | Параметры ёмкости, пресет |
| SP-03 (walking skeleton) | BGP-загрузка: RIB-вид (60/40 сессий — объём, `COPY`, p95), топологический набор (CPU, время, трафик), метрика охвата S0–S2, отбор vantage, объёмы MRT и updates для Phase 1.5, p95 psycopg на горячем пути. Сквозной путь ingest → RIB-вид → S0–S4 → `GET /v1/routes` | Параметры D-26, D-12; код — основа 1a |
| SP-04 (walking skeleton) | Клиент и edge: FPS и JS на целевом mobile, Worker PMTiles (hit ratio, p95 edge), глифы и кириллица, антимеридиан (`ST_Segmentize` + `ST_WrapX`). Нагрузочный тест всплеска 200 RPS **одновременно с окном ingest**, включая путь проверки лимита (триггеры C-06). SSE через Tunnel | Бюджеты D-24, решение по Valkey; оболочка SPA, карта и стенд нагрузки — основа 1a |
| SP-05 (walking skeleton) | **С ревизии 3 — профиль геопроекции MVP** (раздел 5.6) по реальным измерениям Globalping:<br>• нормализация IP→AS (D-11, включая суженное правило «неподтверждённая AS hop'а», R3-6);<br>• правило probe-якоря: системные теги облачного региона в результатах, таблица «регион → метро», сверка с городами из `GET /v1/probes`;<br>• диски `rtt_bound`, подписи IXP, список hop'ов с `reason_code`;<br>• контрактный тест профиля;<br>• отчёт о покрытии: доля якорей по странам и метро, доля hop'ов с диском, доля трасс с IXP.<br>Целевые измерения ≈ 2–5 тыс. тестов `[E]` — до G0-2 только как внутренние R&D (вопрос (ж) письма Globalping); в отчёт входит K5 (ревизия 4, IR15-1, IR15-8).<br>Эталон E1–E5, hold-out, `k_m`, проверка probe по ориентирам, калибровка τ_hit и классификация участников IXP перенесены в Phase 1.5 «Геокалибровка» (R3-1, R3-2).<br>**Ревизия 4, ч. 2:** первая половина 1a (S6-37); контрактный тест — по §2.6 с золотым набором (S6-31); порог K5 (S6-13) | Режим геопроекции MVP, таблица «регион → метро», отчёт о покрытии — вход Phase 1.5; код — основа 1b |
| SP-06 | Кабели без TeleGeography: покрытие топ-50 в OSM и Wikidata (2–3 дня) | Допустимость B для C-04 (ожидается — нет) |
| SP-07 | История: объёмы диффов и эпох watchlist; updates для Phase 1.5 | Параметры D-06 |
| SP-08 | Семантика сравнения: гранулярность, правила выравнивания, окно времени | Контракт `compare` |
| SP-09 | TargetPolicy + DPIA + opt-out + стартовые лимиты Free. Ведёт владелец безопасности (раздел 7.7) вместе с юристом | Политика целей |
| SP-10 | Продуктовая валидация (без инженеров): 10–20 интервью, лендинг раннего доступа, 3–5 эталонных сценариев A→B (PRODUCT-1) | Эталонный набор запросов |
| SP-11 | Инфраструктура: доступность Hetzner CPX, образ PG 18 + PostGIS 3.7 (или 3.6), Object Lock у Hetzner OS / R2 / B2, Cloudflare Tunnel, egress-proxy, доступ CI. Ревизия 4: RAM data-VM; почасовые VM при недоступности CPX (условие №16); SSH через Cloudflare Access и Kamal `ssh.proxy_command`; сборка pytricia из sdist и glibc ≥ 2.38 (условие №15); proxy в pgBackRest `[U]`. **Ревизия 4, ч. 2 (S6-01):** заказ 2 × AX42 в одном парке (неделя 1–2), vSwitch или WireGuard, bootstrap выделенных хостов (`host-baseline.sh`), аккаунт DigitalOcean (EU) для staging, restore-test и DR; проверка IP клиента через Worker (S6-24) | Готовый стенд; prod-хосты — стенд G0-10 и G0-4 |

**Gates (go/no-go):**

| Gate | Условие | При невыполнении |
|---|---|---|
| G0-1 | Заказчик зафиксировал оператора, юрисдикцию, рынок РФ, горизонт монетизации. **Ревизия 4 (S5-14, IR15-2):** **G0-1a** — оператор и юрисдикция — до старта Phase 0, не позднее конца недели 1; **G0-1b** — рынок РФ и горизонт монетизации — не позднее недели 8. G0-1 — условие публичного `measured` наравне с G0-2. **Ревизия 4, ч. 2 (S6-08):** G0-1a — предусловие T0 (чек-лист дня 0), а не gate недели 1 | Дисциплина источников коммерческая. Публичная регистрация закрыта до решения по РФ. RU-интерфейс публично не включается. G0-1a нет → T0 сдвигается (ревизия 4, ч. 2; путь «письма с пометкой "оператор будет подтверждён"» отменён). G0-1b нет к старту 1b → `measured` — закрыто по инвайтам, публичным остаётся атлас (S6-37) |
| G0-2 | Письменное разрешение Globalping | Урезанный MVP «BGP-атлас» (раздел 7.5) |
| G0-3 | SP-02: p95 ожидания ≤ 2 мин при плановом пике в пределах 70% бюджета, или одобрен бюджет кредитов. **Ревизия 4, ч. 2:** середина 1a; ожидание — сквозное (S6-27), проверяется модель очереди со сглаживающим лимитером | Пресет и лимиты урезаются; запрос custom limits — блокер публичного `measured` |
| G0-4 | SP-04: FPS и JS в бюджетах D-24; тайлы через Worker — hit ≥ 90%, p95 edge ≤ 100 мс. **Единая редакция (ревизия 4, ч. 2, S6-09) — 06, 16, 10, 04 ссылаются на неё:**<br>1. FPS (медиана / p5), JS (критический ≤ 180 КБ gz; до первого кадра ≤ 700 / 800 КБ gz) и память вкладки (mobile ≤ 250 МБ) по D-24 на устройствах: desktop — ноутбук среднего класса со встроенной графикой (Chrome); mobile — iPhone SE 2-го или 3-го поколения (Safari) и Android среднего класса 2022–2023 (Chrome) `[E]`;<br>2. тайлы через Worker: hit ≥ 90% по счётчикам Worker (S6-25) и p95 edge ≤ 100 мс на синтетике S-tiles — генератор из ≥ 3 регионов, модель запросов — Zipf по тайлам записанных треков viewport'ов с распределением zoom 16 §2 `[E]`.<br>Стенд — prod-хосты и staging-зона Cloudflare. p95 классов API в окне ingest — G0-10, p95 GCRA — условие №5 | План Б для тайлов (региональные файлы < 512 МБ или Bunny); деградация mobile |
| G0-5 | **С ревизии 3 — профиль MVP** (раздел 5.6):<br>• системные теги облачного региона и провайдера приходят в результатах MTR `[V]`;<br>• таблица «регион → метро» составлена и сверена с заявленными городами probes;<br>• контрактный тест профиля зелёный.<br>Покрытие отчитывается, но условием не является.<br>Прежняя методика G0-5 (пары на hold-out, FR-2, R2-1) — gate **G1.5-geo** калиброванного профиля в Phase 1.5 (раздел 7.6).<br>**Ревизия 4, ч. 2 (S6-13):** середина 1a; порог K5 ≥ 20% `[E]` — вход решения об объёме UX дисков 1b | Режим «список»: hop'ы без дисков; на карте — probe, IXP и B. Доля трасс без единого диска — в `15-risks-and-limitations.md`. K5 < 20% → UX 1b вокруг списка hop'ов, для дисков — только отрисовка и легенда |
| G0-6 | Котировка и права TeleGeography в лимите заказчика к неделе 6 | C-04 = C |
| G0-7 | Смета юриста и лимит на лицензии утверждены (IR-20) | Лицензионные функции не планируются. **Ревизия 4, ч. 2 (S6-11):** без утверждённой сметы невозможно подтвердить ToS и приватность → **любой публичный запуск (атлас и `measured`) заблокирован** до утверждения; закрытая бета 1a и разработка продолжаются. G0-6 оценивается в пределах лимита G0-7 (зависимость G0-7 → G0-6) |
| G0-8 | SP-10: ≥ 5 интервьюируемых подтверждают сценарий «A→B + почему + насколько уверены» как повторяющийся. Выборка (ревизия 4, S5-73): ≥ 10 интервью; ≥ 3 на каждый основной сегмент; ≥ ⅓ респондентов платят за аналоги; не только круг команды. Ревизия 4, ч. 2 (S6-02): в сценарий интервью входит вопрос о карте без площадок PeeringDB и кабелей (слой OSM «неполно») | Пересмотр объёма 1a (не остановка) |
| G0-9 | `license_grant` PeeringDB или продуктовое решение о слое IXP | Слой IXP, метки и IP→AS IXP-hop'ов только из IX-F («неполно») или без слоя; PeeringDB — в `qa_pdb`, только если её наполнение разрешено (R2-3), иначе не хранится. Вход решения (ревизия 4, S5-13): M3 > 10% `[E]` → эскалация grant PeeringDB на контрольной точке №1. Слой A не пуст при любом исходе: класс `open-osm-*` (S6-02). Если отрицательны G0-6 и G0-9 (и G0-2 ещё нет) — на контрольной точке №1 product и заказчик решают go / pivot по позиционированию «атлас + маршруты» |
| G0-10 | SP-03: RIB-вид ≤ 10 ГБ на версию, сборка ≤ 30 мин, p95 логического маршрута ≤ 500 мс — на walking skeleton. **Ревизия 4 (S5-68):** p95 БД-части ≤ 50 мс **в окне сборки** новой версии (две версии одновременно, нагрузка по профилю SP-04) на целевом классе data-VM.<br>**Единая редакция (ревизия 4, ч. 2, S6-09, S6-26) — 06, 16, 10, 04 ссылаются на неё.** Стенд — prod-хосты AX42, полный набор 60 + 40 сессий:<br>1. RIB-вид ≤ 10 ГБ на версию (предупреждение 9 ГБ);<br>2. сборка ≤ 30 мин — от начала скачивания набора путей до смены UNLOGGED-указателя; рабочая цель и предупреждение — 25 мин;<br>3. p95 БД-части логического маршрута ≤ 50 мс в окне сборки (две версии одновременно);<br>4. p95 `GET /v1/routes` ≤ 500 мс при профиле S-burst+ingest: 200 RPS на origin по смеси 16 §2.4 в окне сборки.<br>Граф (≤ 300 МБ на процесс, p95 операции ≤ 100 мс, загрузка ≤ 10 с) меряется в SP-03, но это условие №22, а не G0-10 | Настройка памяти и окна сборки → сокращение сессий до 40–60 или (peer, origin AS) + исключения. Ветка data-VM 32 ГБ (условие №38) при 64 ГБ AX42 не нужна (S6-01) |

**Сроки gate'ов** (ревизия 4, S5-71): G0-1a — неделя 1; G0-7 — неделя 2; G0-3 — неделя 5; G0-6 и G0-8 — неделя 6; G0-10 — неделя 7; G0-1b, G0-4, G0-5 и G0-9 — неделя 8 (контрольная точка №1); G0-2 — до старта 1b (письмо — неделя 1).

**Сроки gate'ов, ревизия 4, ч. 2 (действуют):** G0-1a — предусловие T0 (день 0); G0-7 — неделя 2; G0-6 и G0-8 — неделя 6; G0-10 — неделя 7; G0-1b, G0-4 и G0-9 — неделя 8 (контрольная точка №1); **G0-3 и G0-5 — середина 1a** (контрольная точка №2); G0-2 — до старта 1b (письмо — день 1).

### 7.2. Phase 1a — закрытая бета (≈ 2,5–3 мес. `[E]` после зачёта walking skeleton)

**Ревизия 4, ч. 2 (S6-37, S6-34, S6-36): 1a заканчивается публичным атласом.** Длительность — P50 ≈ 4 мес., P80 ≈ 4,5 мес. от конца Phase 0 `[E]`; внутри — закрытая бета (Access или инвайты), в конце — первый публичный релиз «атлас» (логические маршруты S0–S4, сравнение AS, карточки, карта со слоем OSM, snapshot'ы). Добавлено к содержанию ниже:
- **слой OSM** `open-osm-*` — ЦОД и станции высадки кабелей, ODbL, «неполно» (S6-02);
- **SP-02 и SP-05** — первая половина 1a, G0-3 и G0-5 — середина 1a (подготовка `measured`; код SP-05 — основа 1b);
- **публичный периметр к концу 1a:** ToS и политика приватности для сервиса только на чтение (подтверждены юристом), страница «Источники и атрибуция» с выборкой OSM, L0, класс лимитов B/C и детектор перебора (shadow с начала периметра), `abuse@`, `security.txt`, дежурство в рабочие часы (S6-04);
- QA данных 0,25 FTE — с начала 1a (S6-42);
- сокращения S6-40 (`path_epoch` — Phase 2), S6-41 (confidence — таблица правил), S6-43 (RU-каталог после заморозки и G0-1b, авторежим экономии по замерам, поэтапные fitness-функции).

**Содержание** (первая итерация — код SP-03 и SP-04):
- **Карта** (Mercator): basemap; страны, города; слой IXP по G0-9; слой OSM — ЦОД и станции высадки (ревизия 4, ч. 2); кабели — если G0-6 пройден и лицензия подписана до заморозки 1a, иначе в 1b. **Заморозка 1a** — контрольная точка «середина 1a»: после неё объём 1a не расширяется (ревизия 4, S5-71).
- **Омнипоиск:** AS, IP, prefix, город, IXP, имя AS или группа организации.
- **Карточки:**
  - AS: соседи с `position_stats`, upstream-кандидаты, префиксы, ROV informational;
  - prefix и IP;
  - объекты по `display_scope`.
- **Логический маршрут:** `logical_observed` с подстановкой S0–S4, контрактом конечных точек и репрезентативностью.
- **Несколько маршрутов:** до 8 на desktop и 5 на mobile; в UI по умолчанию 3; цвет, номер-бейдж, паттерн по семье (FRONTEND-10).
- **Сравнение** на уровне AS: число AS, общие AS, Jaccard, LCS на backend.
- **Панели:** provenance, confidence (класс доказательства, две строки), `data_as_of`.
- **Фильтры:** по `kind`, уровню confidence, слоям.
- Страница «Источники и атрибуция»; permalink-snapshot'ы с текстовой OG-карточкой.
- **Язык:** EN; RU-каталог готов, публично включается по G0-1. Ревизия 4, ч. 2 (S6-43): строки извлекаются Lingui с первого дня; перевод RU — после заморозки 1a и только если G0-1b включает RU-интерфейс.
- **Mobile:** поиск, карточки, одиночный A→B, просмотр permalink и сравнений. Редактирование набора маршрутов — desktop-first.
- Сбор истории без интерфейса.
- Лицензионный механизм (D-29), наблюдаемость, базовая безопасность, обезличенная продуктовая аналитика.

**Критерии выхода:**
- 100% маршрутов с `kind`, provenance, confidence и representativeness;
- тест реестра лицензий на уровне значений, тест невмешательства и тест отзыва зелёные (FR-1);
- NFR 1a из D-24 выполнены;
- данные свежее 10 ч в 95% времени.

**Критерии выхода 1a — публичный атлас (ревизия 4, ч. 2), дополнительно:**
- **правильность ядра** (S6-42): 3–5 эталонных сценариев SP-10 и выборка ≈ 50 карточек AS (соседи, upstream-кандидаты, группа организации) сверены с независимым публичным видом (looking glass'ы; RIPEstat — только dev); расхождения записаны в `15-risks-and-limitations.md`; порог задают product и routing на контрольной точке «середина 1a»;
- T0 выполнен (G0-1a), G0-7 утверждён; ToS и приватность для сервиса только на чтение подтверждены юристом; атрибуция, включая ODbL для OSM;
- учения RB-05 (PITR), RB-06 (DR, полный — один раз до атласа) и RB-07 (отзыв и снятие тайлов ≤ 4 ч) проведены; остальные runbook'и — настольный разбор (S6-03);
- класс лимитов B/C и детектор перебора работают (enforce или shadow с отчётом), L0 настроен; `abuse@`, `security.txt`;
- тесты лицензий на уровне значений, невмешательства и отзыва зелёные (как выше).

### 7.3. Phase 1b — публичная бета (≈ 2,5–3 мес. `[E]`)

**Ревизия 4, ч. 2 (S6-37, S6-36): 1b — второй публичный релиз, `measured`.** Атлас уже публичен с конца 1a. Длительность — P50 ≈ 3,25 мес., P80 ≈ 3,75 мес. `[E]`. `measured` сначала работает по инвайтам (нужен G0-2: ToS Globalping §4 требует письма в любом режиме), публично — после G0-1b и юридических артефактов измерений. DSAR-минимум (S6-23): `sessions[]` в `GET /v1/me`, «выйти везде», `DELETE /v1/me`, `POST /v1/snapshots/{snap_id}/hide`; экспорт — вручную через `privacy@`.

**Содержание:**
- аккаунты (OIDC + PKCE для Google; OAuth 2.0 + PKCE для GitHub — ревизия 4, ч. 2, S6-05), квоты Free, Turnstile;
- `measured` через Globalping: MTR, 3 probes, очередь с позицией, согласие, SSE и polling;
- геопроекция по **профилю MVP** и G0-5 (ревизия 3; первая итерация — код SP-05):
  - диски `rtt_bound` у probes-якорей;
  - подписи IXP;
  - список hop'ов с подписями «≤ N км от probe», PTR и страной по geo-IP;
- сравнение: IXP и город для измеренных, RTT;
- `calibration_pair` типа `path`. Тип `geo`, еженедельная метрика правильности геолокации, классификация `ixp_member_locality`, проверка probe по ориентирам и под-бакет системных тестов перенесены в Phase 1.5 «Геокалибровка» (ревизия 3; было FR-2, R2-1);
- opt-out;
- кабели — при G0-6;
- первый успех без аккаунта: примеры популярных пар, кешированные измерения с возрастом, вход в одну кнопку с возвратом в состояние (PRODUCT-9); анонимам — только измерения курируемых целей (ревизия 4, S5-57).

**Критерии выхода (публичный запуск):**
- G0-2 и G0-1 пройдены (G0-1 — условие публичного `measured`, ревизия 4);
- опубликованы и подтверждены юристом ToS (запрет сканирования, attestation «имею право измерять», право блокировки), политика приватности с реестром субпроцессоров, «Как мы измеряем» и opt-out, `abuse@`, `security.txt` (SECURITY-14);
- kill-switch проверен учением;
- sweep-детектор отработал 2–4 недели в shadow;
- контрактный тест профиля геопроекции MVP зелёный: ни одного диска без основания `rtt_bound` от probe-якоря, ни одного hop'а LAN IXP в городе IXP, ни одной позиции по rDNS или DB-IP (ревизия 3, R3-1, R3-2);
- отчёт о покрытии профиля MVP по первым неделям 1b — доля трасс с дисками и с подписями IXP — записан в `15-risks-and-limitations.md` и служит входом G1.5-geo. Прежние критерии по парам (`method`, `hop_class`) на hold-out (FR-2, R2-1) — критерии G1.5-geo;
- владелец безопасности подписал security-критерии выхода (раздел 7.7), включая самооценку по OWASP ASVS уровня 1; внешний пен-тест — до Phase 3 (ревизия 4, S5-75);
- SLO ожидания измерения выполняется;
- продуктовые метрики собираются (раздел 7.4).

**Ревизия 4, ч. 2 — замены и дополнения критериев выхода 1b:**
- п. «sweep-детектор отработал 2–4 недели в shadow» **заменён** (S6-39): прогон синтетических сценариев sweep и абьюза (AB-2 и др., `11-security.md` §3.5) на записанных и сгенерированных потоках событий без вызова провайдера; shadow продолжается после запуска, enforce — по данным (Phase 1.5). На закрытой бете (≤ 50 пользователей Access `[V]`) shadow ничего не показывает;
- п. «SLO ожидания измерения выполняется» **заменён** (S6-39): модель очереди проверена в SP-02 (G0-3), сглаживающий лимитер, admission control и kill-switch работают; сквозной SLO (S6-27) меряется первые 30 дней публичного периода, нарушение — ticket и пересмотр лимитера;
- отчёт о покрытии включает K5 и K2, K4 на выборке K5 (S6-32);
- контрактный тест профиля — в редакции S6-31 (правильность радиуса и центра, золотой набор);
- учение kill-switch RB-08 проведено (до публичного `measured`);
- DSAR-минимум работает (S6-23), DPIA завершена, процесс `privacy@` описан.

Список «не снимается никогда» (раздел 7.7) не меняется.

### 7.4. Продуктовые метрики MVP (PRODUCT-1, PRODUCT-10)

Метрики:
- время до первого маршрута ≤ 60 с;
- доля сессий с построенным маршрутом;
- доля повторных сессий за 14 дней;
- доля маршрутов с измерением;
- воронка «поиск → маршрут → измерение → permalink».

Метрики считаются по собственным обезличенным событиям, без сторонних трекеров и без идентификаторов.

**Ревизия 4 (S5-73, S5-72):** окно удержания — 14 дней (28 дней — дополнительно в отчёте). Пороги `02-market-research.md` §12 — ориентиры `[E]`; утверждаются на контрольной точке «середина 1a» по базовому уровню закрытой беты. Критерий выхода 1b — сбор метрик; их уровни — вход решения о раннем старте «Геокалибровки» (риск №8). Конверсия в платные планы (Phase 3) — агрегатами и когортами по дате регистрации, без идентификаторов в событиях.

### 7.5. Урезанный MVP «BGP-атлас» (если G0-2 не пройден)

Остаются `logical_observed` с S0–S4, сравнение на уровне AS, карточки, карта, сбор истории без интерфейса (интерфейс истории — Phase 2; FR-11). `measured` и геопроекция отключены флагом и включаются после письма. Позиционирование — «наблюдаемые BGP-пути с честной подстановкой». Архитектура не меняется.

**Ревизия 4, ч. 2 (S6-37): атлас — первый публичный релиз по базовому плану**, в конце 1a, а не запасной вариант конца 1b. Если заказчик на дне 0 отказывается от «атласа сначала», действует прежняя последовательность (1a закрытая → 1b публичная с `measured`), но в ветках «нет G0-2», «нет G0-1b к старту 1b» и «буфер P80 исчерпан» атлас всё равно публикуется в конце 1a.

### 7.6. Последующие фазы

| Фаза | Содержание | Зависимости |
|---|---|---|
| **Phase 1.5** (≈ 3–4 мес., ревизия 1; срок уточнён в ревизии 3) | **Shadow-инференс AS-Rank / serial-1 + QA против CAIDA** (≈ 1–1,75 ИМ, первые 1,5–2 мес.; раздел 5.9, FR-3).<br>**«Геокалибровка»** (ревизия 3, ≈ 2–2,6 ИМ `[E]`, владелец — geospatial 0,5 FTE с мес. 1; routing подключается с мес. 2, после shadow-инференса (ревизия 4); первые 2–3 мес.): калиброванный профиль раздела 5.6 с поправками R3-1…R3-5:<br>• эталон E1–E5 с hold-out и `k_m`;<br>• проверка probe по основанию (б) и U_probe;<br>• допуск правил rDNS и область валидности;<br>• классификация `ixp_member_locality`;<br>• области;<br>• `calibration_pair` типа `geo` и непрерывная проверка;<br>• под-бакет системных тестов с профилем системной политики целей (R3-7);<br>• парк ориентиров — по условию №29.<br>**Gate G1.5-geo** — проверки пар на hold-out (раздел 5.6, п. 1–5). Пройден — калиброванный профиль включается конфигурацией; не пройден — остаётся профиль MVP.<br>Остальное: пакетные MRT updates по watchlist (15–60 мин); SEO-оболочка `/as/{asn}`, `/ix/{id}`; экспорт GeoJSON, CSV, PNG через `export_allowed`; OG-миниатюры карты; кабельные кандидаты (только после G1.5-geo, условия раздела 5.6, ревизия 4); `logical_inferred` за флагом — не раньше завершения QA shadow-инференса (условия C-10); гипотезы точек стыка (после grant PeeringDB, потолок Low); курируемые цели для B-города; пункты 1b, снятые лестницей сокращений | SP-03, SP-07, C-03, C-04, C-07′; для «Геокалибровки» — отчёт о покрытии профиля MVP, ответ SP-01 по E3, пункт (б) письма Globalping (§6.3) |
| **Phase 2** (≈ 5–7 мес.) | Интерфейс истории и time slider; backfill; детектор изменений; RIS Live — при алертах; публичные типы отношений и customer cone (после QA); `logical_inferred` и k-альтернативы; latency-сравнение и периодические измерения; адаптер Atlas (после разрешения и кредитов); OAuth per-user Globalping как opt-in (триггеры C-01); слой агрегированных связей (`agg-*.pmtiles`, ранг + `minzoom`, только через общие IXP/facility); deck.gl и globe по PoC; Martin; `map/objects` с ограничениями; сохранённые проекты | Письма, QA инференса, PoC |
| **Phase 3** (≈ 6–9 мес.; ревизия 4, ч. 2 — ≈ 8,5–13 мес.) | Наблюдаемая зависимость и концентрация путей; публичный API с ключами и учётом использования; платные тарифы (по лицензионному гейту; срок — условие, а не дата: гейт + горизонт монетизации G0-1b; сущности плана, подписки и биллинга, лимиты платных планов и SLA — через ADR до гейта; ревизия 4); расширенная историческая аналитика; ClickHouse по порогам; собственные probes — только через отдельный ADR | Лицензионный гейт, юраудит |

**Длительности после публичной беты (ревизия 4, ч. 2, S6-04, S6-14):** с KTLO ≈ 20% и коэффициентом доступности 0,88 Phase 1.5 — ≈ 4–6 мес., Phase 2 — ≈ 7–10 мес., Phase 3 — ≈ 8,5–13 мес. `[E]`; платные функции — не раньше ≈ 20–26 мес. от T0 и только по лицензионному гейту и G0-1b.

### 7.7. Оценка сроков и команды `[E]`

**Ревизия 4, часть 2 — пересчёт (действует; таблица и выкладки ниже — история ревизий 1–4).** Основание: S6-34 (сметы по работам), S6-35 (доступность), S6-36 (P50/P80), S6-03 (devops), S6-04 (KTLO), S6-37 («атлас сначала»), S6-42 (QA с 1a).

**Модель.** ИМ — календарные (оплачиваемые) человеко-месяцы, база стоимости. Ёмкость для работ = мес. × FTE (без 0,5 техлида) × a × (1 − KTLO); a ≈ 0,88 `[E]` (отпуска, праздники, больничные; июнь–август — 0,85); KTLO ≈ 5% в 1a, ≈ 10–15% после публичного атласа, ≈ 20% после публичного `measured`. Оценки работ — продуктивные ИМ по таблице работ и ролей `12-mvp-roadmap.md` §6–§7 (черновик — аудит SKP-01 §3.2); на контрольной точке №1 калибруются по фактической скорости walking skeleton.

| Этап | Длительность (P50 / P80) | Команда, FTE инженеров | Работы, продуктивные ИМ (P50 / P80) | ИМ календарные (P50 / P80) |
|---|---|---|---|---|
| Phase 0 | 8 недель | 4,5 (как ниже); skeleton — SP-03 и SP-04 | ≈ 4,5–5,5 + «запас Phase 0» | ≈ 8,3 |
| Phase 1a → публичный атлас | ≈ 4 / ≈ 4,5 мес. | **5,75:** архитектор/техлид 1,0 (0,5 код в составе backend/data + 0,5 техлид), backend/data 1,0, routing 1,0, frontend 1,5, devops 0,75 + безопасность 0,25, QA данных 0,25; product 0,5, дизайнер 0,5 — вне ИМ | ≈ 17,5 / ≈ 19,5 (включая SP-02, SP-05, слой OSM, публичный периметр; за вычетом S6-40, S6-41, S6-43 и зачёта skeleton ≈ 2,5–2,75) | ≈ 23 / ≈ 25,5 |
| Phase 1b → публичный `measured` | ≈ 3,25 / ≈ 3,75 мес. | те же 5,75; дизайнер 0,25 вне ИМ | ≈ 13 / ≈ 14,5 | ≈ 19 / ≈ 21,5 |
| **Публичный атлас от T0** | **≈ 6 / ≈ 6,5 мес.** | — | — | — |
| **Публичный `measured` от T0** | **≈ 9–9,5 / ≈ 10 мес.** | — | — | **≈ 50 / ≈ 55** |
| Phase 1.5 | ≈ 4–6 мес. | 4 | ≈ 11–16,6 | ≈ 16–24 |
| Phase 2 | ≈ 7–10 мес. | 4–5 | ≈ 20–35 | ≈ 28–50 |
| Phase 3 | ≈ 8,5–13 мес. | 5–6 | ≈ 30–54 (S6-14: верх 54, а не 50) | ≈ 43–77 |

**Деньги команды** при допущении 8–12 тыс. USD за ИМ: до публичного `measured` ≈ $0,40–0,66 млн (P50 нижней ставки — P80 верхней); Phase 1.5 ≈ $0,13–0,29 млн. С 3 инженерами (+ 0,25 безопасность) — ≈ 13,5–15 мес. до публичного `measured` (P50–P80).

**Рост против ревизии 4, ч. 1** (37–45 ИМ, 8–9,5 мес.): техлид 0,5 FTE в 1a/1b считается (≈ +3,6 ИМ), devops +0,25 (≈ +1,8), QA данных с 1a (≈ +1), коэффициент a (≈ +5), KTLO (≈ +1,5), переоценка 1a по работам (≈ +3); сокращения S6-40, S6-41, S6-43 (≈ −1,25…−2,5).

**Буфер вместо «резерва 15–20%» (S6-36).** Заказчику называются P50 и P80 от T0. Буфер — разница P50→P80 (≈ 0,75 мес. ≈ 5 ИМ); его расход ведётся поимённо в `12-mvp-roadmap.md` §10.5 (lineage, devops, routing, отпуска, переделки, разрыв оценки 1a). Контрольные точки сравнивают факт с траекторией P50; отставание за траекторию P80 → ступени лестницы сокращений по порядку; буфер исчерпан → пересмотр объёма и срока с заказчиком. Лестница и список «не снимается никогда» не меняются.

**Дежурства (S6-04).** SLA нет (S5-38), поэтому дежурство — в рабочие часы (пн–пт) по недельной ротации devops → backend → архитектор; вне часов — best effort, работает автоматика (kill-switch `measured` по алертам бюджета и аномалий, CDN `stale-if-error` ≤ 4 ч, карта из R2, read-only по флагу). Канал безопасности `measured` (жалоба провайдера, `abuse@` с признаками атаки) — оповещение владельца безопасности и devops круглосуточно, цель реакции ≤ 12 ч `[E]`, первое действие — kill-switch. Круглосуточное дежурство — только с платным SLA (Phase 3, ADR о HA).

---

Таблица пересчитана в ревизии 1 (FR-3): Phase 0 — 8 недель с walking skeleton, явный владелец безопасности, резерв, shadow-инференс размещён в Phase 1.5.

| Этап | Длительность | Команда | Инженеро-месяцы |
|---|---|---|---|
| Phase 0 | 8 недель | Архитектор / техлид 1, backend/data 1, routing 1, frontend 0,75, devops 0,5 + владелец безопасности 0,25 (= 4,5 FTE инженеров); роль geospatial (ревью SP-05, таблица «регион → метро») — архитектор, ≈ 0,2 ИМ из запаса Phase 0 (ревизия 4); product 0,5; юрист — часы | ≈ 7,5–8,5; из них walking skeleton SP-03/04/05 ≈ 3–3,5 — первая итерация 1a/1b |
| Phase 1a | 2,5–3 мес. | backend/data 1,5 (включая архитектора/техлида 0,5 — ревизия 4), routing 1, frontend 1,5, devops 0,5 + безопасность 0,25 (= 4,75 FTE инженеров); product 0,5; дизайнер 0,5 | ≈ 12–14 |
| Phase 1b | 2,5–3 мес. | Те же 4,75 FTE (архитектор/техлид — внутри backend/data); QA данных 0,25; дизайнер 0,25 вне ИМ инженеров (ревизия 4); юрист — часы | ≈ 12,5–15 |
| **До публичной беты, база** | **≈ 7–8 мес.** | — | **≈ 32–37,5** (из них Phase 1 с зачтённым skeleton ≈ 27,5–32,5) |
| Резерв 15–20% | + 1–1,5 мес. | Та же команда | + 5–7,5 |
| **До публичной беты с резервом — срок для заказчика и roadmap** | **≈ 8–9,5 мес.** | — | **≈ 37–45** |
| Phase 1.5 | ≈ 3–4 мес. (ревизия 3; было 2,5–3,5) | 4 FTE, из них geospatial 0,5 в первые 2–3 мес. (ревизия 4) | ≈ 11–16,6, включая shadow-инференс и QA CAIDA ≈ 1–1,75 и «Геокалибровку» ≈ 2–2,6 (ревизия 3) |
| Phase 2 | 5–7 мес. | 4–5 FTE | ≈ 20–35 |
| Phase 3 | 6–9 мес. | 5–6 FTE | ≈ 30–50 |

**Как получены числа** `[E]`:
- **Phase 0:** ёмкость — 8 недель ≈ 1,85 мес. × 4,5 FTE ≈ 8,3 ИМ. Работы:
  - walking skeleton ≈ 3,5–4 ИМ (SP-03 ≈ 1,5; SP-04 ≈ 1–1,25; SP-05 с эталонным набором ≈ 1–1,25). В 1a/1b зачитывается ≈ 3–3,5 ИМ; остальное — измерительная обвязка spike'ов;
  - SP-02 ≈ 0,5; SP-07 и SP-08 ≈ 0,5; SP-09 ≈ 0,25–0,5; SP-11 ≈ 0,5; техлид и письма ≈ 0,5–1.

  Итого ≈ 6–7 ИМ. Запас внутри Phase 0 (≈ 10–15%) уходит на ожидание внешних ответов. С ревизии 3 SP-05 ≈ 0,5–0,75 ИМ, работы Phase 0 — ≈ 5,5–6,5 ИМ; освободившиеся ≈ 0,5 ИМ — запас против перегрузки роли routing (ниже). **Ревизия 4 (S5-71):** остаток ёмкости ≈ 1,8–2,8 ИМ (8,3 − 5,5…6,5) назван **«запас Phase 0»**: в нём ожидание внешних ответов (10–15%), ≈ 0,5 ИМ против перегрузки routing, SP-06 ≈ 0,1 ИМ и роль geospatial у архитектора ≈ 0,2 ИМ. Расход показывается на контрольной точке №1; база не меняется.
- **Phase 1a:** прежние 13,5–16 ИМ минус зачтённый skeleton (≈ 3–3,5) плюс владелец безопасности (≈ 0,6–0,75) ≈ 11–13,25 ИМ. При 4,75 FTE это 2,3–2,8 мес.; округлено вверх до 2,5–3 мес. и 12–14 ИМ.
- **Phase 1b:** 5 FTE (4,75 + QA данных 0,25) × 2,5–3 мес.
- **Рост базы против первой редакции Stage 4** (30–35 → 32–37,5 ИМ): владелец безопасности (≈ +1,9 ИМ за 7–8 мес.) и ≈ +0,5 ИМ, которые ревизия 1 отвела эталонному набору SP-05; после ревизии 3 это запас Phase 0 против перегрузки роли routing (синхронизировано в ревизии 4). Shadow-инференс (1–1,75 ИМ) лежит вне пути к публичной бете.
- **Работы ревизий, которые идут из резерва** (ревизия 2). В `12-mvp-roadmap.md` показываются отдельными строками, чтобы резерв не расходовался незаметно:
  - lineage значений с двойной проверкой и тест невмешательства — ≈ 0,5–1 ИМ `[E]` (оценка рецензента R2);
  - методика R2-1 — ≈ 0,5 ИМ `[E]`: E5, проверка probe, hold-out и стратификация в SP-05 ≈ 0,25; классификация `ixp_member_locality`, под-бакет системных тестов и поведение при n < 100 в 1b ≈ 0,25.

  Итого ≈ 1–1,5 ИМ — это ≈ 13–30% резерва (5–7,5 ИМ). Срок для заказчика не меняется.

  **С ревизии 3** строка «методика R2-1» уходит из резерва MVP в пакет Phase 1.5 «Геокалибровка». Из резерва остаётся только lineage ≈ 0,5–1 ИМ — ≈ 7–20% резерва (0,5 / 7,5 ≈ 7%; 1 / 5 = 20%).
- **Ревизия 3: профиль геопроекции MVP и пакет «Геокалибровка»** `[E]`.
  - **Сокращение работ MVP** ≈ 1,75–2,25 ИМ:
    - Phase 0: SP-05 ≈ 1–1,25 → ≈ 0,5–0,75 ИМ, то есть −0,5. Эталон E1–E5, hold-out, проверка probe по ориентирам, калибровка τ_hit и классификация участников IXP уходят в Phase 1.5;
    - 1b: области (≈ 0,5–1, ступень 4 лестницы), `calibration_pair` типа `geo` с непрерывной проверкой и классификация в под-бакете (≈ 0,25) — ≈ −0,75–1,25;
    - резерв: строка R2-1 — −0,5.
  - **Срок и ИМ до публичной беты не меняются.** Освобождённое не вычитается из базы, а распределяется так:
    - ≈ 0,5 ИМ в Phase 0 снимают перегрузку роли routing. По оценке рецензента R3 (§7), SP-03 + SP-05 + SP-02 ≈ 3,25–3,5 ИМ ложились на ≈ 3,7 ИМ ёмкости routing и backend/data за 1,85 мес. и были главным риском расписания Phase 0;
    - ≈ 0,25–0,5 ИМ в 1b уходят на UX честного профиля: подписи основания, список hop'ов с RTT-расстоянием, подсветка IXP, таблица «регион → метро»;
    - ≈ 0,25–1 ИМ в 1b и 0,5 ИМ строки R2-1 остаются запасом, видимым на контрольных точках.

    Зачёт walking skeleton в 1a/1b (≈ 3–3,5 ИМ) не меняется. Кодом 1b остаются нормализация, профиль MVP и интерфейс геопроекции; сокращается эталонная и калибровочная обвязка SP-05.
  - **Пакет Phase 1.5 «Геокалибровка»** ≈ 2–2,6 ИМ:
    - эталон, hold-out и `k_m` ≈ 0,75;
    - классификация, под-бакет и непрерывная проверка ≈ 0,5;
    - поправки R3-1…R3-5 ≈ 0,15–0,25 (оценка рецензента);
    - области ≈ 0,5–1;
    - профиль системной политики целей и парк ориентиров (если нужен) ≈ 0,1.

    Phase 1.5: ≈ 9–14 → ≈ 11–16,6 ИМ. При 4 FTE это ≈ 2,75–4,15 мес., округлено до ≈ 3–4 мес. Это после публичной беты, поэтому срок для заказчика не меняется.
  - **Деньги:** в MVP инфраструктура не растёт, системных тестов нет. В Phase 1.5 — под-бакет ≈ $1–3 в месяц и, только по условию №29, парк ориентиров ≈ $50–100 в месяц (§8.1).
- **Сверка с независимыми оценками.** IR-12: 22–31 ИМ на Phase 1 по полному объёму черновика. FR-3: ≈ 24–32 ИМ на Phase 1 и ≈ 35–42 ИМ с резервом. Наша Phase 1 с зачтённым skeleton — ≈ 27,5–32,5 ИМ. Верхний край выше из-за владельца безопасности и эталона SP-05.
- **С 3 инженерами** (+ 0,25 безопасность) — ≈ 10–11,5 мес. базово и ≈ 11,5–14 мес. с резервом.
- **Ревизия 4: деньги команды** `[E]` (S5-72, S5-71). Ставка ИМ — **допущение 8–12 тыс. USD за ИМ** (полная стоимость инженера; заказчик подставляет свою): до публичной беты с резервом 37–45 ИМ ≈ $0,30–0,54 млн; Phase 1.5 (11–16,6 ИМ) ≈ $0,09–0,20 млн. Вне ИМ инженеров: product 0,5 FTE; дизайнер 0,5 FTE в 1a и **0,25 FTE в 1b** (≈ 0,6–0,75 человеко-мес., UX честного профиля); юрист — по смете G0-7. Сроки и ИМ ревизия 4 не меняет.

**Резерв.** Срок для заказчика и `12-mvp-roadmap.md` — с резервом: ≈ 8–9,5 мес. и ≈ 37–45 ИМ. Резерв заранее по задачам не распределяется; его расход виден на контрольных точках. **Заменено ревизией 4, ч. 2 (S6-36):** P50/P80 и буфер — в начале раздела.

**Контрольные точки:** конец Phase 0 (gates), середина и конец 1a, середина 1b. Правила:
- отставание ≤ 2 недель покрывается резервом;
- отставание > 2 недель — применяются следующие по порядку ступени лестницы, суммарно не меньше отставания. Решают архитектор и product, решение записывается в журнал;
- к концу 1a израсходовано > 50% резерва — ступени 1–3 применяются заранее;
- резерв исчерпан — объём пересматривается с заказчиком, вплоть до публичного запуска в форме «BGP-атлас» (раздел 7.5) с `measured` в закрытом режиме.

**Лестница сокращений 1b** (утверждена заранее; первой снимается ступень 1; снятое переходит в Phase 1.5):

| Ступень | Что снимается из 1b | Экономия `[E]` | Чем покрыта функция |
|---|---|---|---|
| 1 | Кабели в 1b, даже при пройденном G0-6 | ≈ 1–1,5 ИМ | Кабели — Phase 1.5; лицензия не теряется |
| 2 | Сравнение IXP/город и RTT для измеренных | ≈ 1 ИМ | AS-уровень сравнения из 1a |
| 3 | SSE | ≈ 0,5 ИМ | Polling, как на mobile |
| 4 | «Области» геопроекции | ≈ 0,5–1 ИМ | **Применена ревизией 3 по построению:** в профиле MVP областей нет, они — в Phase 1.5 «Геокалибровка». Экономия учтена в оценке 1b; в запас лестницы ступень больше не входит |
| 5 | Кешированные пользовательские измерения в «первом успехе без аккаунта» | ≈ 0,5 ИМ | Курируемые примеры: логические маршруты и курируемые цели. Заодно снимается вопрос FR-12 |
| 6 | Несколько маршрутов и сравнение на mobile | ≈ 1 ИМ | Mobile: поиск, карточки, одиночный A→B, просмотр permalink |
| | **Итого** | **≈ 4–4,5 ИМ ≈ 0,85–0,95 мес. команды** — ступени 1–3, 5–6. До ревизии 3 — ≈ 4,5–5,5 ИМ | |

**Не снимается никогда:**
- TargetPolicy в enforcing-режиме, согласие и audit, ledger;
- kill-switch и его учение;
- квоты, Turnstile и антисибил, opt-out;
- юридические артефакты;
- тесты лицензий, невмешательства и отзыва;
- `calibration_pair` типа `path`; контрактный тест профиля геопроекции MVP: ни одного диска без проверяемого основания (ревизия 3). Метрика правильности геолокации — с калиброванным профилем Phase 1.5, и там она тоже не снимается;
- provenance, confidence и representativeness в каждом ответе.

**Владелец безопасности** (ревизия 1, FR-3). Явная роль с Phase 0 до публичной беты:
- **Кто:** devops-инженер, ставка 0,5 → 0,75 FTE (+0,25 FTE на безопасность). Если у него нет профиля AppSec — внешний консультант 0,25 FTE с той же зоной. **Ревизия 4, ч. 2 (S6-03):** в 1a/1b devops-инженер — 1,0 FTE (0,75 эксплуатация + 0,25 безопасность).
- **Зона:** SP-09 (TargetPolicy, DPIA вместе с юристом, opt-out, лимиты Free); антисибил и квоты; egress и сетевые политики; audit и WORM-выгрузка; секреты и цепочка поставок; учение kill-switch; `security.txt` и приём `abuse@`.
- **Обязательное ревью** изменений TargetPolicy, ledger, identity, egress и сериализаторов с проверкой `source_set`.
- **Право** блокировать выход 1b по security-критериям (раздел 7.3).

---

## 8. Инфраструктура, безопасность, производительность

### 8.1. Инфраструктура и бюджет `[E]`

**Ревизия 4, часть 2 (S6-01, S6-38) — действующий бюджет.** Вся линейка Hetzner Cloud недоступна `[V]`; таблица ниже под ней — история (Hetzner Cloud).

| Статья | MVP, USD/мес | Основание |
|---|---|---|
| Prod: 2 × Hetzner AX42 в одном парке (app-хост, data-хост), vSwitch | ≈ 222 (2 × €99, курс 1,12); разово ≈ 110 (2 × €49 setup) | `[V]`, Method п. 10 |
| Staging — DigitalOcean Basic 4 vCPU / 8 ГиБ, 24/7 | ≈ 48 | `[V]`; VM оплачивается, пока существует, в любом состоянии (у Hetzner — `[V]` по аудиту SKP-05, у DO — `[S]`), а «деплой после merge» требует работающей VM — 24/7 проще ежедневного пересоздания |
| Restore-test еженедельно на DO (он же репетиция DR) | ≈ 2–5 | Посекундная тарификация DO `[V]` |
| Эфемерная ingest-VM | 0 | Не нужна при 64 ГБ (условие №18 — вынос на отдельный хост, ADR) |
| Hetzner Object Storage (repo1, MRT-кеш ≤ 72 ч) | ≈ 7 | €6,49 = 1 ТБ хранения + 1 ТБ egress (аудит SKP-05 `[V]`) |
| Второй провайдер (repo2, невосстановимые объекты, WORM-выгрузка audit) | ≈ 3 | Как раньше |
| Cloudflare: Worker $5, R2, Tunnel, Turnstile; второе правило rate limiting — Pro ≈ $20–25 `[E]` | ≈ 6–31 | Как раньше + аудит SKP-05 |
| Наблюдаемость: Grafana Cloud Free; Sentry Team $26–29 (Developer — один пользователь); Healthchecks Business $20 при > 20 проверок; VPS uptime-пробника на DO | ≈ 30–55 | `[V]`, Method п. 10 |
| Домены, зона тайлов | ≈ 2 | — |
| **Инструменты разработки и SaaS** (новая строка): GitHub Team $4 × 6–7; минуты Actions сверх 3 000; почта `abuse@`, `security@`, `privacy@` | ≈ 30–58 | GitHub — `[V]` по аудиту SKP-05; почта — `[E]` |
| Overlay | 0 | SSH через Cloudflare Access (S5-70); ветка №40 — только платный Tailscale: Personal — «non-commercial» (`[V]` по аудиту SKP-05) |
| **Сумма строк** | **≈ 350–430** | — |
| **Итого инфраструктура (D-20)** | **≈ 350–470** | Запас ≈ 10% на рост цен и мелкие статьи. Рост (50–100k MAU) — ≈ 800–1 200 `[E]` |
| Пороги | Предупреждение — > 1,5 × 470 ≈ 700; пересмотр — > 2× оценки или > €1 500 (условие №19); потолок ≤ €0,075 на MAU — при MAU ≥ ≈ 6 тыс. (350–470 USD ≈ €312–420) | — |
| Юрист и лицензии | Вне потолка, лимит заказчика (G0-6, G0-7); ориентир затрат на юриста ≈ $12–50 тыс. `[E]` — вход C3 и чек-листа дня 0 | Аудит SKP-05 |
| Ветка «всё на DO» (условие №16) | ≈ 270–370 | app Basic 4/8 $48, data Basic 8/16 $96 или GP 4/16 $126 `[V]`, VPC; DR — третий провайдер (OVH или Vultr) `[U]`; ветка памяти data-VM — GP 8/32 $252 `[V]` |

**Ключевые решения платформы (S6-01).** App и data — всегда в одной площадке (RTT < 1 мс); разнос app и data по провайдерам запрещён: 10–30 мс на запрос ломают бюджеты p95 `[E]`. Приватная связь — vSwitch Hetzner `[U]` (11.2 №38), запасной — WireGuard между двумя хостами; PG слушает только её, TLS. Периметр хостов — nftables и firewall Robot; входящих портов нет (Tunnel, SSH через Access). IaC: OpenTofu — DO (staging, restore-test, DR), Cloudflare, бакеты; выделенные хосты — версионируемый bootstrap (installimage + `host-baseline.sh`); провайдер Robot в OpenTofu не требуется (11.2 №40). DR — DigitalOcean (RB-06), еженедельный restore-test проходит тот же путь. Prod-хосты закупаются в неделю 2–3 Phase 0 и служат стендом G0-10 и G0-4.

**История (до ревизии 4, ч. 2):**

| Статья | MVP, USD/мес | Основание |
|---|---|---|
| Hetzner: app-VM, data-VM, staging почасово, бэкапы VM (+20%) | ≈ 100–140 | devops §3.10 + запас 20–30%: цены подняты дважды в 2026 `[V]` |
| Эфемерная ingest-VM (по триггеру) | 0–20 | Почасовая оплата |
| Hetzner Object Storage (repo1, MRT-кеш ≤ 72 ч) | ≈ 5–15 | Цены — `[U]` |
| Второй провайдер (repo2, невосстановимые объекты, WORM-выгрузка audit) | ≈ 3–5 | DEVOPS-7, DEVOPS-11 |
| Cloudflare: Worker PMTiles $5, R2 (хранение < $1, Class B сверх 10 млн — $0,36/млн `[V]`), Tunnel, Turnstile | ≈ 5–30 | DEVOPS-2 |
| Наблюдаемость: Grafana Cloud Free, Sentry 0–29, Healthchecks, внешний uptime | ≈ 0–40 | devops §3 |
| Домены, зона тайлов | ≈ 2 | — |
| Парк ориентиров геолокации (ревизия 3, R3-1): ≈ 10–15 минимальных VM у 2–3 провайдеров в крупных метро разных континентов | **0 в MVP**; ≈ 50–100 в Phase 1.5 — только по условию пересмотра №29 `[E]` (оценка рецензента R3) | В профиле MVP якоря задаёт тег облачного региона Globalping, ориентиры не нужны. Парк — запасной путь калиброванного профиля, если SP-01 не разрешил E3, а облачных якорей мало |
| **Итого инфраструктура** | **≈ 160–260** | Сумма строк выше ≈ 115–252 (парк ориентиров в MVP — 0). Разница — явный запас на рост цен Hetzner и неучтённые мелкие статьи (FR-11). В Phase 1.5 при включённом парке сумма строк — ≈ 165–352. Тогда итог Phase 1.5 — ≈ 210–360 (ревизия 3); до потолка далеко. Рост (50–100k MAU) — ≈ 650–1 000 |
| Измерения Globalping (сверх бесплатной квоты — $1 за 4 000 тестов `[V]`) | ≈ 0–50 | Отдельная строка предоплаты на всплески (IR-2). Системных тестов геолокации в MVP нет (ревизия 3). В Phase 1.5 — под-бакет ≈ $1–3 в месяц в пределах этой строки |
| Лицензии данных и юрист | Вне потолка, **с лимитом заказчика** (G0-6, G0-7) | TeleGeography `[U]`; MaxMind Commercial $5–10 тыс./год `[V]` |
| Потолок инфраструктуры | ≤ €1 500/мес; ≤ €0,075 на MAU — только при MAU ≥ ≈ 3 тыс. (ниже он нарушается по построению: 160–260 USD ≈ €143–232 / 0,075 ≈ 1,9–3,1 тыс. MAU; ревизия 4, S5-72) | Сигнал пересмотра — превышение оценки в 2× |
| Условные ветки ревизии 4 (в базу и итог не входят) | 0 в базе | data-VM с 32 ГБ при провале G0-10 в окне сборки — ≈ +30–60 `[E]`, цена `[U]` (условие №38); собственная сборка basemap при отказе Protomaps — ≈ 5–20 за квартальную сборку на эфемерной VM `[E]` (условие №37); Tailscale при провале SSH через Cloudflare Access — тариф `[U]` (условие №40); relying party RPKI — +0,75 ГБ RAM app-VM, без денег (условие №36) |
| Команда | Доминирующая статья (раздел 7.7) | — |

**Ключевые инфраструктурные решения** (D-15, D-25):
- Docker Compose (dev) и Kamal 2.x (staging, prod) на двух VM Hetzner (HEL или FSN); PG с pgBackRest в одном кастомном образе — accessory вне цикла `kamal deploy` (ревизия 4). **Ревизия 4, ч. 2 (S6-01):** вместо двух VM Hetzner Cloud — два выделенных сервера AX42 в одном парке; staging, restore-test и DR — DigitalOcean; «приватная сеть между VM» ниже — vSwitch или WireGuard.
- Сеть:
  - origin без входящих портов (Cloudflare Tunnel; запасной вариант — Authenticated Origin Pulls + allowlist с автообновлением);
  - `CF-Connecting-IP` доверяется только от Cloudflare;
  - приватная сеть между VM, PG слушает только её, TLS;
  - SSH — через Cloudflare Access поверх того же Tunnel (app-VM; data-VM — по приватной сети), Kamal — `ssh.proxy_command` с `cloudflared access ssh` (опция Kamal `[V]`, связка `[E]`); CI — service token Access; запасной вариант — Tailscale (условие №40; ревизия 4, S5-70);
  - egress — через forward-proxy Squid с allowlist доменов на роль; не-HTTP исключения — только `cloudflared` и pgBackRest (ревизия 4, S5-31).
- Ресурсы: `mem_limit` и `cpus` на каждый контейнер, `oom_score_adj`, алерт на свободное место в рабочем каталоге ingest.
- Бэкапы: pgBackRest repo1 + repo2 у разных провайдеров; класс невосстановимых объектов; еженедельный автоматический restore-test на эфемерной VM, заодно проверяющий доступность сток-размеров (ревизия 4, ч. 2, S6-03: VM — на DigitalOcean, restore-test одновременно служит репетицией DR; полное учение RB-06 — один раз до публичного атласа, затем раз в квартал). Хранение — 14 дней `[E]`; ключ data-VM к repo2 без права delete, `expire` repo2 — ежемесячный job CI с отдельным ключом; Object Lock — если поддерживается (SP-11). После restore runbook повторяет удаление отозванных источников (ревизия 4, S5-65, S5-70).
- Пулер: слушатели `LISTEN/NOTIFY` и воркеры procrastinate подключаются к PG напрямую или через session-пул; transaction-pooling для них запрещён (BACKEND-12). Бюджет соединений: пулы `api` (≤ 20 на процесс) + процессы воркеров + слушатели.

### 8.2. Надёжность

| Параметр | Цель MVP | Предел |
|---|---|---|
| RPO | ≤ 15 мин (WAL, `archive_timeout=60s`) | ≤ 24 ч |
| RTO | ≤ 4 ч (runbook DR на втором провайдере — OVH или DO — из образа и repo2; IaC пересоздаёт окружение < 1 ч) | ≤ 8 ч |
| Деградация | Карта работает без origin: манифест `current.json` и тайлы — из R2 через CDN; закешированные публичные ответы — до 4 ч (`stale-if-error`); поиск, новые маршруты, измерения и вход недоступны — баннер «сервис данных недоступен». Read-only — флаг: изменяющие запросы → 503 `SERVICE_READ_ONLY`, kill-switch измерений включается автоматически; `measured` выключается kill-switch'ем (ревизия 4) | — |
| Доступность (ревизия 4, S5-38) | Внутренний SLO origin API — **99,0% за 30 дней** `[E]`; не публикуется, SLA нет | — |
| Свежесть | Staleness BGP ≤ 10 ч в 95% времени; `data_age_seconds` по каждому источнику | — |

**Доступность (ревизия 4, S5-38, IR15-4).** **SLA в MVP нет** и до Phase 3 не обещается; платный SLA — только после ADR о HA (второй app-узел, реплика PG). Внутренняя цель — 99,0% за 30 дней для origin API `[E]`, выведена из RTO: один инцидент уровня DR ≤ 4 ч ≈ 0,56% простоя + ≈ 3 ч прочих инцидентов ≈ 0,44%. Предложения Stage 2 (99,5% для API, 99,9% для тайлов) отклонены: 99,5% несовместимо с RTO 4 ч при ежемесячном DR-инциденте, а архитектура из двух VM и одного экземпляра под Kamal от такой частоты не защищает. SLI — доля ответов `/v1/*` origin без 5xx (503 `DATA_REBUILDING` и read-only считаются ошибками) и доля успешных проверок внешнего пробника `/readyz`. Алерты — multiwindow burn rate по `SLO_AVAIL_TARGET = 0,99`: page — 14,4× за 1 ч и за 5 мин; ticket — 6× за 6 ч и за 30 мин `[S]` (Google SRE Workbook); статические пороги `10-infrastructure-devops.md` остаются страховкой. Свежесть — ticket при `data_age` > 10 ч, page при > 16 ч; RPO — алерт при отставании архива WAL > 15 мин. У карты (R2 и CDN) своей цели нет: это зависимость от Cloudflare.

**Дежурство (ревизия 4, ч. 2, S6-04).** Page-алерты доставляются дежурному в рабочие часы (пн–пт); вне их — best effort, без обязательства времени реакции. RTO ≤ 4 ч и SLO 99,0% — цели в рабочие часы; инцидент вне часов, нарушивший SLO, — сигнал пересмотра режима по первым 90 дням публичного периода. Круглосуточно оповещается только канал безопасности `measured` (цель реакции ≤ 12 ч `[E]`, первое действие — kill-switch). Подробно — §7.7.

### 8.3. Безопасность и приватность (D-17, D-31)

- **Владелец безопасности** (ревизия 1, FR-3): devops-инженер +0,25 FTE или внешний консультант 0,25 FTE. Зона, обязательное ревью и право блокировать выход 1b — раздел 7.7.
- **Измерения:**
  - платформа сама пакетов в чужие сети не шлёт;
  - только аутентифицированные пользователи;
  - IP-литерал;
  - ворота TargetPolicy в enforcing-режиме;
  - справедливая доля и admission control;
  - согласие на публичность.
- **Аутентификация.** OIDC + PKCE; серверные сессии в PG; cookie `__Host-`, `SameSite=Lax`; CSRF — токен + `Origin`; magic link — опционально, лимиты в PG (fail-closed). **Ревизия 4, ч. 2:** Google — OIDC + PKCE (`iss`, `aud`, `exp`, `nonce`, `email_verified`); GitHub — OAuth 2.0 + PKCE, личность — `GET /user` через egress-proxy, ключ — числовой `id`, email — `GET /user/emails` (primary и verified), `nonce`/`iss`/`aud` неприменимы (S6-05). CSRF-токен — только при сессии; анонимные `POST` — `Origin`, `Content-Type`, `Sec-Fetch-Site` (S6-17). IP клиента — `CF-Connecting-IP` same-zone через Worker, Tunnel-hostname закрыт секретным заголовком (S6-24). Самообслуживание DSAR — `sessions[]`, «выйти везде», `DELETE /v1/me`; экспорт — `privacy@` ≤ 30 сут. (S6-23). API keys: SHA-256, scopes, префикс; механизм есть, публичный API — Phase 3.
- **Антисибил Free** (стартовые значения `[E]`, калибруются в shadow):
  - 2 активных измерения;
  - ≤ 10 измерений в сутки;
  - ≤ 5 уникальных целей в сутки;
  - ≤ 3 probes на измерение;
  - карантин нового аккаунта 24–72 ч: ≤ 3 измерения в сутки;
  - Turnstile на регистрации и запуске (тарифные ограничения `[U]`);
  - минимальный возраст и активность GitHub-аккаунта;
  - блок одноразовых доменов;
  - расширение лимитов — только по ADR.
- **Rate limiting:**
  - L0 — правила Cloudflare;
  - L1 — in-process префильтр;
  - L2 — GCRA в PG UNLOGGED;
  - L3 — квоты и ledger в PG;
  - L4 — бюджеты к провайдерам в PG;
  - класс лимитов «данные уровня B/C» для анонимов;
  - детектор перебора `id` и обхода bbox (shadow, затем enforce);
  - запрет автоматизированного извлечения в ToS.
- **Изоляция:**
  - ключи провайдеров — только в `worker-measure`;
  - отдельные docker-сети на роль;
  - роль БД на runtime-роль; внутри `api` — пулы или `SET LOCAL ROLE` (FR-15(а), синхронизировано в ревизии 4);
  - egress: прямого выхода нет ни у одного контейнера; HTTP(S) — через Squid с allowlist на роль; не-HTTP исключения — `cloudflared` и pgBackRest (ревизия 4, S5-31);
  - контейнеры non-root и read-only;
  - разбор MRT и дампов — с лимитами размера, времени и памяти (cgroup), memory-safe парсер на Rust.
- **Аудит.**
  - События: каждый `deny` политики, каждый запуск со ссылкой на согласие, kill-switch, смена лимитов.
  - Append-only, HMAC-псевдоним IP + префикс.
  - Суточная выгрузка во второй репозиторий без права delete; Object Lock — проверка в SP-11 `[U]`.
- **Приватность:**
  - IP маскируется в access-логах до отправки в Alloy (IPv4 до /24, IPv6 до /48 или HMAC);
  - Sentry — без `send_default_pii`, query string и заголовки вычищаются;
  - RUM — без cookie и идентификаторов, только агрегаты по классу устройства и стране;
  - реестр субпроцессоров: Cloudflare (включая Access), Grafana Labs, Sentry, Hetzner, провайдеры измерений, GitHub (CI, GHCR), Healthchecks, провайдер uptime-пробника, второй провайдер бэкапов, DoH-резолвер, OIDC-провайдеры (GitHub, Google) (ревизия 4, S5-70); + DigitalOcean (staging, restore-test, DR, uptime-пробник), почтовый провайдер `abuse@`/`security@`/`privacy@` (ревизия 4, ч. 2, S6-01, S6-38);
  - snapshot: `author_user_id` для вошедших; при удалении аккаунта его snapshot'ы удаляются (ревизия 4, ч. 2, S6-22);
  - DPIA — в SP-09; сроки хранения: связь «пользователь — измерение» ≤ 12 мес., бессрочная сводка без `user_id`, бэкапы 14 дней (ревизия 4, S5-74, S5-65);
  - `poc` PeeringDB не хранится.
- **Юрисдикция:** решение заказчика по рынку РФ (G0-1). До него публичная регистрация закрыта, RU-интерфейс публично не включается. Если рынок РФ входит в целевой — пересмотр D-15 (хостинг ПДн).
- **Цепочка поставок:** SOPS + age, gitleaks, Renovate, OSV/Trivy, SBOM.

### 8.4. Производительность — NFR и бюджеты (D-24) `[E]`

Все числа калибруются в SP-04 и PoC.

| Класс | Метрика | Desktop | Mobile |
|---|---|---|---|
| Нагрузка | Обычный пик | ≈ 15 API RPS, ≈ 94 тайла/с на CDN | — |
| Нагрузка | Всплеск (проектная точка) | 1 000 сессий, 200 API RPS **на origin** (после промахов CDN; ревизия 4), 3 000 тайлов/с, ≥ 95% из CDN (ожидание, не порог — ревизия 4, ч. 2), без ручного масштабирования | — |
| Backend | p95 карточки / логического маршрута / приёма измерения / поиска | ≤ 200 / ≤ 500 / ≤ 300 / ≤ 100 мс | — |
| Backend | p95 проверки лимита (PG GCRA) | ≤ 5 мс (триггер Valkey) | — |
| Backend (ревизия 4, по `16-performance-and-capacity.md` §3.1) | p95 `compare` холодный / тёплый; доставка события NOTIFY → SSE; `/readyz`; `/v1/map/layers` на origin | ≤ 1 000 / ≤ 300 мс; ≤ 1 с; ≤ 100 мс; ≤ 100 мс | — |
| Измерения | p95 ожидания результата при плановой нагрузке (ревизия 4, ч. 2, S6-27: сквозное, от 202 до терминального статуса; очередь ≤ 60 с) | ≤ 2 мин | — |
| Тайлы | p95 с edge / холодный | ≤ 100 / ≤ 300 мс; hit ≥ 90% (ревизия 4, ч. 2, S6-25: единственный порог G0-4, алерта A22 и условия №17; ≥ 95% в P2 — ожидание расчёта; источник — счётчики Worker в Workers Analytics Engine, Cache Analytics запросы Cache API не видит `[V]`) | — |
| Тайлы (Phase 2, агрегаты) | p95 размера тайла | ≤ 200 КБ gz | — |
| Клиент | LCP p75 (оболочка) | ≤ 2,5 с | ≤ 2,5 с |
| Клиент | INP | ≤ 200 мс | ≤ 200 мс |
| Клиент | Критический JS (оболочка и поиск, без карты) | ≤ 180 КБ gz | ≤ 180 КБ gz |
| Клиент | JS до первого кадра карты, включая worker MapLibre (≈ 297 + 147 КБ gz `[V]`) и критический JS (180 КБ входят в этот бюджет; ревизия 4) | ≤ 800 КБ gz | ≤ 700 КБ gz |
| Клиент | Время до интерактивной карты | ≤ 2,5 с | ≤ 5 с |
| Клиент | FPS: медиана / p5 | ≥ 55 / ≥ 40 | ≥ 40 / ≥ 30 |
| Клиент | Память вкладки | — | ≤ 250 МБ |
| Клиент | Трафик первой загрузки | ≤ 1,5 МБ | ≤ 1,2 МБ |
| Клиент | Построение маршрута | ≤ 1,2 с | ≤ 2 с |
| Клиент | Режим экономии | При frame time p95 > 28 мс в течение 2 с (порог 25 мс для desktop — решение SP-04, ревизия 4) | то же |

**Лимиты линий (одна таблица, FRONTEND-5):**

| Класс линий | Desktop: цель / стресс | Mobile: цель / стресс |
|---|---|---|
| Пользовательские маршруты (~500 вершин каждый) | 8 / 10 | 5 / 8 |
| Агрегаты связей по LOD (Phase 2: ранг + `minzoom`) | top-N 300 в viewport; soft/hard 2 000 / 5 000 | top-N 150; 500 / 1 500 |
| Прочие линейные фичи (кабели и т. п.) | ≤ 5 000 видимых / 50 000 | ≤ 1 500 / 10 000 |

Лимит пользовательских маршрутов считается по нарисованным линиям (`route_id`): измерение с 3 probes — до 3 линий; сверх лимита результаты остаются в панели свёрнутыми (ревизия 4, S5-67).

Уровни деградации клиента — три (FRONTEND-10):
- full;
- reduced: DPR ≤ 2, упрощённые слои;
- table-only: нет WebGL2 или потерян контекст.

---

## 9. Реестр решений D-01…D-31

Статусы относительно черновика: **без изменений**, **уточнено** (суть та же, добавлены обязательные детали), **изменено** (суть решения другая), **новое**. Подробности — в разделах 1–8. Здесь — финальный текст и основания. Пометка **R1** — решение уточнено ревизией 1 по замечаниям FR-1…FR-3 (раздел «Ревизия 1»). Пометка **R2** — решение уточнено ревизией 2 по замечаниям R2-1…R2-6 (раздел «Ревизия 2»). Новых решений ревизия 2 не вводит. Пометка **R3** — решение уточнено ревизией 3 по замечаниям R3-1…R3-8 (раздел «Ревизия 3»). Новых решений ревизия 3 тоже не вводит: меняется состав MVP внутри D-22 и D-19. Пометка **R4** — решение уточнено ревизией 4 по замечаниям Stage 5 (реестр 10.15, раздел «Ревизия 4»). Новых решений ревизия 4 не вводит: она закрывает пробелы контрактов, данных, egress и плана внутри существующих D-xx. Пометка **R4.2** — решение уточнено или изменено ревизией 4, часть 2, по замечаниям финального аудита Stage 6 (реестр 10.16). Новых D-xx она тоже не вводит; существенно меняются D-15 (площадка), D-19 («атлас сначала»), D-20 (бюджет, срок, ИМ) и D-21 (таблица правил в MVP).

### Сводка

| ID | Тема | Статус | Связанные C |
|---|---|---|---|
| D-01 | Архитектурный стиль и модули | уточнено; R4 (S5-31, S5-35) | — |
| D-02 | Runtime-роли | изменено; R4 (S5-31, S5-70); R4.2 (S6-01, S6-07) | C-06, C-09 |
| D-03 | Backend: язык, фреймворк, драйвер | изменено; R4 (S5-24, S5-27) | — |
| D-04 | Фоновые задачи и очереди | изменено; R4 (S5-28, S5-36, S5-43) | C-06 |
| D-05 | Кеширование и rate limiting | изменено; R4 (S5-30, S5-49, S5-50, S5-69); R4.2 (S6-28) | C-06 |
| D-06 | Хранилище по классам данных | изменено; R4 (S5-26, S5-60, S5-61, S5-63, S5-65); R4.2 (S6-02, S6-22, S6-31, S6-40) | C-03, C-09 |
| D-07 | Работа с графом | изменено; R4 (S5-33, S5-69) | C-03, C-10 |
| D-08 | Тайловый конвейер и базовая карта | изменено; R4 (S5-15, S5-18, S5-32); R4.2 (S6-02, S6-25) | C-04, C-07′, C-08 |
| D-09 | Frontend и рендеринг карты | изменено; R4 (S5-67); R4.2 (S6-41, S6-43) | C-08 |
| D-10 | Каноническая модель маршрута | изменено; R1 (FR-1); R4 (S5-62: IP→AS по `prefix_origin`) | C-05, C-10 |
| D-11 | Провайдеры и политика измерений | изменено; R1 (FR-1); R2 (R2-1, R2-2); R3 (R3-6, R3-7); R4 (S5-05, S5-19, S5-20, S5-53, S5-56, S5-57, S5-62, S5-76, IR15-1); R4.2 (S6-16, S6-20, S6-21, S6-27) | C-01, C-07′ |
| D-12 | Загрузка BGP-данных | изменено; R1 (FR-1); R4 (S5-08, S5-16) | C-09, C-07′ |
| D-13 | Источники по лицензионным уровням | изменено; R1 (FR-1); R2 (R2-3); R4 (S5-22, S5-23, S5-31); R4.2 (S6-02) | C-02, C-04, C-07′ |
| D-14 | Лицензионный режим продукта | изменено; R4 (S5-72) | C-02 |
| D-15 | Развёртывание, сеть, DR | изменено; R4 (S5-31, S5-65, S5-70, IR15-5); R4.2 (S6-01, S6-03, S6-06, S6-24) | — |
| D-16 | Наблюдаемость | уточнено; R4 (S5-38, S5-43, S5-70); R4.2 (S6-04, S6-25, S6-27, S6-38) | — |
| D-17 | Базовая безопасность | изменено; R1 (FR-3); R4 (S5-75); R4.2 (S6-03, S6-05, S6-17, S6-20, S6-23, S6-24) | C-02, C-06 |
| D-18 | Стиль API и группы эндпоинтов | изменено; R4 (S5-47…S5-57, S5-59); R4.2 (S6-17, S6-18, S6-22, S6-23) | C-07′ |
| D-19 | Состав MVP и фазы | изменено; R1 (FR-3); R3 (R3-1, R3-2: «Геокалибровка» — Phase 1.5); R4 (S5-04, S5-14, S5-71, S5-73, IR15-2); R4.2 (S6-08…S6-11, S6-13, S6-37, S6-39, S6-42, S6-43) | все |
| D-20 | Бюджет | изменено; R1 (FR-3); R3 (R3-1: Phase 1.5, парк ориентиров по условию); R4 (S5-42, S5-68, S5-71, S5-72: ставка ИМ, потолок на MAU, ветки); R4.2 (S6-01, S6-03, S6-04, S6-14, S6-34…S6-36, S6-38) | C-04 |
| D-21 | Confidence Score | изменено; R1 (FR-2); R2 (R2-1, R2-2); R3 (R3-1, R3-2); R4 (S5-02, S5-03, S5-07); R4.2 (S6-41: таблица правил в MVP) | C-10, C-05 |
| D-22 | Геолокация hop'ов и IP | изменено; R1 (FR-1, FR-2); R2 (R2-1); R3 (R3-1…R3-5); R4 (S5-01, S5-19, IR15-1); R4.2 (S6-13, S6-29, S6-31…S6-33) | C-05, C-07′ |
| D-23 | Поиск | уточнено; R1 (FR-1); R4 (S5-43) | C-03, C-07′ |
| D-24 | NFR и fitness functions | изменено; R4 (S5-67, S5-69); R4.2 (S6-09, S6-25, S6-27) | C-08 |
| D-25 | CI/CD, окружения, миграции | новое; R4 (S5-27, S5-70); R4.2 (S6-01, S6-06, S6-43) | — |
| D-26 | Хранилище наблюдаемых путей (RIB-вид) | новое; R2 (R2-4: `/readyz`, FR-13); R4 (S5-08, S5-33, S5-62, S5-68, S5-69); R4.2 (S6-09, S6-26) | C-10 |
| D-27 | Конечные точки и подстановка | новое; R4 (S5-55, S5-66) | C-10, C-01 |
| D-28 | AS→организация и имена | новое; R1 (FR-1, FR-14) | C-03, C-07′ |
| D-29 | Лицензионный механизм | новое; R1 (FR-1); R4 (S5-15, S5-50, S5-65, IR15-3); R4.2 (S6-02) | C-02, C-07′ |
| D-30 | Геометрия на карте | новое; R1 (FR-1, FR-2); R2 (R2-1; R2-4: `link_geo_hint`, FR-4); R3 (R3-2: подписи профиля MVP); R4 (S5-66, S5-67); R4.2 (S6-29, S6-31) | C-05, C-07′ |
| D-31 | Приватность и юрисдикция | новое; R4 (S5-57, S5-74, S5-76); R4.2 (S6-20, S6-22, S6-23) | C-02 |

### D-01. Архитектурный стиль и модули — *уточнено*

- **Решение.** Modular monolith, контексты BC1–BC11 (раздел 2.2) как Python-пакеты.
  - Модуль владеет своей схемой; чужие данные — только через публичный интерфейс или read-модель.
  - **Роль БД — на runtime-роль; внутри `api` — пулы или `SET LOCAL ROLE`** (FR-15(а); синхронизировано в ревизии 4).
  - Между ролями — только очередь procrastinate и `NOTIFY`. Outbox не нужен: defer транзакционный (D-04).
  - Прямого выхода в интернет нет ни у одного контейнера: HTTP(S) — только через egress-proxy с allowlist на роль; к источникам данных — только `ingest`, к провайдерам измерений — только `integrations`; не-HTTP исключения — `cloudflared` и pgBackRest (ревизия 4).
  - Границы проверяют архитектурные тесты в CI.
- **Отклонено:** микросервисы; serverless; «всё в одном процессе».
- **Возражения:** SECURITY-9.

- **R4 (ревизия 4; S5-31, S5-35).** Egress: прямого выхода нет ни у одного контейнера; HTTP(S) — через Squid с allowlist доменов на роль (источники — `ingest`, провайдеры — `integrations`, платформенные вызовы — роль, которой они нужны: OIDC, Turnstile, DoH и Sentry у `api`); не-HTTP исключения — `cloudflared` и pgBackRest; новое исключение — только ADR. Роль БД — на runtime-роль (FR-15(а)).

### D-02. Runtime-роли — *изменено*

- **Решение.** Роли из раздела 2.3:
  - `api` — **один контейнер, N процессов uvicorn**;
  - `worker-ingest` — регистрирует периодические задачи;
  - `worker-measure` — единственная роль с ключами провайдеров, изолированная сеть;
  - `egress-proxy`, `cloudflared`, `kamal-proxy`, `alloy`.

  Роль `scheduler` убрана. `stream` и `martin` — Phase 2. `valkey` — по триггеру C-06.
  - На каждый контейнер — `mem_limit`, `cpus`, `oom_score_adj`.
  - Для тяжёлого ingest — `concurrency=1`, окна вне пика, триггер выноса на эфемерную VM (раздел 2.3).
  - *Упрощено решением владельца 2026-12-17 (17 §4, шаг 1):* `heavy` и `light` — один процесс воркера; `concurrency=1` тяжёлых задач — общей блокировкой procrastinate.
- **Обоснование.**
  - Kamal делает zero-downtime с одним экземпляром `[V]`.
  - Две реплики на одной VM не дают HA.
  - Периодические задачи procrastinate дедуплицируются между воркерами `[V]`.
- **Отклонено:** `api` ×2 ради деплоя; отдельный `scheduler`; общий воркер с ключами.
- **Возражения:** DEVOPS-3, DEVOPS-6, BACKEND-8, BACKEND-9, PERFORMANCE-4, SECURITY-9.

- **R4 (ревизия 4; S5-31, S5-70).** Роли `rpki-rp` в MVP нет (VRP — суточный архив RIPE NCC; ветка — условие №36). `postgres` — один контейнер с pgBackRest в кастомном образе. Деплой Kamal в окна ingest запрещён; условие №18 меряется вне окон деплоя.
- **R4.2 (ревизия 4, часть 2; S6-01, S6-07).** Роли размещаются на двух выделенных AX42 (app-хост, data-хост, по 64 ГБ). Эфемерной ingest-VM в базе нет; по триггеру №18 `worker-ingest` выносится на отдельный хост в той же площадке (ADR). Бюджеты памяти 10 §3.2 и 16 §4.6 — по одному списку контейнеров, без `rpki-rp`.

### D-03. Backend: язык, фреймворк, драйвер — *изменено*

- **Решение.**
  - Python 3.14 (запасной 3.13; минор фиксируется в Phase 0 по wheels).
  - FastAPI 0.168.x, Pydantic 2.14.x.
  - **SQLAlchemy 2.1.x + psycopg 3.3.x (async) — единственный драйвер.**
  - httpx.
  - Rust — только как зависимость (bgpkit-parser).
  - Тонкие собственные клиенты провайдеров. `cousteau`, `sagan`, `igraph` не используются.
  - LGPL-зависимости (psycopg, pytricia) — в реестре лицензий.
- **Обоснование.** Transactional defer procrastinate работает только через psycopg-коннекторы `[V]`. Один драйвер — один бюджет соединений. Производительность psycopg на горячем пути мерится в SP-03 — при нагрузке ≈ 15–200 RPS она некритична `[E]`.
- **Отклонено:** asyncpg; Go, Rust или Node для backend.
- **Возражения:** BACKEND-1.

- **R4 (ревизия 4; S5-24, S5-27).** Минор Python: pytricia — из sdist в builder-стадии, базовый образ с glibc ≥ 2.38; 3.13 — только при сбое сборки или импорта в SP-11 (условие №15). Реестр лицензий зависимостей: + PostGIS (GPL-2.0-or-later), GEOS (LGPL-2.1), PROJ (MIT); кастомный образ PG — приватный.

### D-04. Фоновые задачи и очереди — *изменено*

- **Решение.**
  - procrastinate на PG; очереди `ingest`, `tiles`, `measure-globalping`, `compute`, `default` (`measure-atlas` — Phase 2).
  - Запись бизнес-данных и defer — **в одной транзакции psycopg**.
  - Периодические задачи регистрирует `worker-ingest`. Загрузки — идемпотентные `run(source, partition_key)`, доступные и как CLI; состояние — `ingest_run` + `pg_advisory_lock`.
    - *Упрощено решением владельца 2026-12-17 (17 §4, шаг 1):* журнала `ingest_run` нет — состояние в `dataset_version` и `rib_version`, блокировка `pg_try_advisory_lock` без ожидания.
  - Опрос провайдера — цепочка коротких задач `schedule_in` с таймаутом ≥ таймаут probe + 10 с.
  - Регулярная очистка завершённых задач; метрика возраста самой старой задачи.
  - Прогресс — `measurement_event` + `NOTIFY` (в уведомлении только id). **SSE fan-out — только через `NOTIFY`**: один listener на процесс.
  - Слушатели подключаются к PG напрямую или через session-пул.
  - Брокеров нет. Dagster и Temporal — по триггерам.
- **Возражения:** BACKEND-1, BACKEND-5, BACKEND-9, BACKEND-12, BACKEND-13, DEVOPS-12, PERFORMANCE-7.

- **R4 (ревизия 4; S5-28, S5-36, S5-43).** `compute` (пересчёт политики и lineage, эпохи watchlist, агрегаты счётчиков, обнуление связи «пользователь — измерение») и `default` (housekeeping) исполняет `worker-ingest`; синхронизацию бюджета провайдера — `worker-measure`. Триггеры: брокер — условие №31; Dagster и Temporal — №32.

### D-05. Кеширование и rate limiting (C-06 = A′) — *изменено*

- **Решение.**
  - **L0 — CDN/HTTP:**
    - тайлы иммутабельны; манифест — канонический `current.json` в R2, 60 с + SWR + `stale-if-error` ≤ 4 ч (ревизия 4);
    - публичные GET — CDN-TTL 60–300 с только в `Cloudflare-CDN-Cache-Control` (+ SWR, `stale-if-error` ≤ 4 ч), браузеру — `max-age=0` + ETag по `release_id` и `policy_epoch`; `s-maxage` не используется (ревизия 4);
    - персональные и измерительные ответы — `private, no-store`.
  - **L1 — in-process** LRU/TTL 1–60 с.
  - **L2 — PG:**
    - `rate_limit_gcra` (UNLOGGED, атомарный UPSERT);
    - `external_response_cache` + single-flight через `pg_advisory_xact_lock`, stale-if-error;
    - маршруты — детерминированный `route_id` + HTTP-кеш.
  - Порты `Cache` и `RateLimiter` с контрактными тестами.
  - **Valkey 9.2.x — только по триггерам SP-04**:
    - p95 проверки лимита > 5 мс;
    - CPU PG > 60%;
    - насыщение пула соединений;
    - origin > 500 RPS;
    - больше одного app-хоста при p95 route/compare выше бюджета.

    При включении Valkey: Lua GCRA; счётчики и кеш — разные инстансы или `noeviction` для счётчиков; Valkey не источник истины; ACL, пароль, приватная сеть, без персистентности; сессии и логины остаются в PG.
  - Инвалидация — сменой версии. **Purge по URL — только для снятия лицензионного контента** (D-29).
  - Дедуп измерений — по точному IP (D-11).
- **Отклонено:** Valkey с MVP; Redis 8 (RSAL/SSPL/AGPL `[V]`); Dragonfly (DSAL); Redis для тайлов.
- **Возражения:** IR-15, BACKEND-5, DEVOPS-12, PERFORMANCE-7, SECURITY-3, SECURITY-8.

- **R4 (ревизия 4; S5-30, S5-49, S5-50, S5-69).** Слой кеша L0: CDN-TTL — только в `Cloudflare-CDN-Cache-Control` (`max-age`, `stale-while-revalidate`, `stale-if-error` ≤ 4 ч), браузеру — `Cache-Control: public, max-age=0` + ETag; `s-maxage` и Always Online не используются `[V]`. Карточки B/C — `private, max-age=60`, лимит считается на origin. ETag и ключ слоя L1 включают `policy_epoch`. «Насыщение пула» — ожидание соединения p95 > 50 мс или ≥ 90% занятости 5 мин `[E]`.
- **R4.2 (ревизия 4, часть 2; S6-28).** Триггер Valkey «CPU PG > 60%» меряется только вне окон ingest (или по доле запросов `api` в `pg_stat_statements`): Valkey не снижает CPU сборки индексов. Основные триггеры — p95 GCRA > 5 мс и насыщение пула. Арифметика 16 §4.1 исправлена: 15–20% + 12–25% = 27–45%, а не 40–70%.

### D-06. Хранилище по классам данных — *изменено*

- **Решение.**
  - PostgreSQL 18 + PostGIS 3.7.x (запасной 3.6.x; образ проверяется в Phase 0) + object storage.
  - **Без pg_partman и h3-pg в MVP.** H3 при необходимости — в Python или h3-js.
  - Классы данных — таблица раздела 3.1:
    - RIB-вид — D-26;
    - `as_adjacency` и `as_rel` раздельно, с санитизацией;
    - самодостаточный `route_snapshot`;
    - `hop_geo`;
    - `geom_display`;
    - класс невосстановимых объектов;
    - MRT-кеш ≤ 72 ч;
    - `poc` PeeringDB не хранится.
  - История — раздел 3.4.
- **Отклонено:** Neo4j CE, Memgraph; TimescaleDB; ClickHouse в MVP; PG 19 сейчас; ip4r; отдельная гео-БД.
- **Возражения:** DATA-2, DATA-5, DATA-6, DATA-7, DATA-8, DATA-12, INFRA-7, DEVOPS-7, GEOSPATIAL-8, IR-8.

- **R4 (ревизия 4; S5-26, S5-60, S5-61, S5-63, S5-65).** `btree_gist` — только по `bigint`/`int` и диапазонам; интервальные таблицы ключуются `prefix_id bigint`. `prefix_origin.valid` — `tstzrange`. Ключ hop'а — (`measurement_id`, `result_index`, `hop_idx`). Новые сущности: `rpki_vrp`, `ip_geo_dbip`, `cloud_region_metro`, `data_release`, `license_policy_state`; `path_epoch` хранит путь. Бэкапы — 14 дней `[E]`.
- **R4.2 (ревизия 4, часть 2; S6-40, S6-22, S6-31, S6-02).** `path_epoch` — Phase 2 (backfill из RIB-архивов); в MVP — журнал агрегированных префиксов B без `user_id`. Интервалы `prefix_origin` и `as_adjacency` остаются. `route_snapshot.author_user_id` (nullable). `cloud_region_metro.u_anchor_km` (по умолчанию 100); CHECK на `hop_geo` для профиля MVP. Объекты OSM — отдельная таблица или класс источника с `license_profile` ODbL, без слияния с PeeringDB и TeleGeography.

### D-07. Работа с графом — *изменено*

- **Решение.**
  - Графовой БД нет. Граф AS строится из `as_adjacency` (топологический набор) в памяти каждого процесса `api` — rustworkx или компактный CSR на массивах, выбор по RSS в SP-03 (ревизия 4), — с ключом `graph_version`; перезагружается только при смене `graph_version`. NetworkX — только офлайн.
  - **Назначение в MVP:**
    - соседи и `position_stats`;
    - stub-детекция и upstream-кандидаты;
    - transit degree;
    - подбор уровней L3/L4.
  - **Сборкой наблюдаемых путей граф не занимается** — это D-26.
  - Cone, valley-free инференс и k-альтернативы — Phase 2. Зависимость и концентрация путей — Phase 3.
  - **Смена версии:**
    - версия фиксируется в начале запроса;
    - новый граф загружается в фоне, ссылка подменяется атомарно;
    - `current_dataset_version` обновляется по `NOTIFY` или таймеру 30 с;
    - в `meta` — `dataset_version` и `data_as_of`;
    - версии манифеста PMTiles и API публикуются связанно;
    - двойной RSS во время подмены учтён в лимитах.
  - Бюджет: ≤ 300 МБ на процесс, p95 операции ≤ 100 мс. При превышении граф выносится в отдельную роль.
- **Отклонено:** Neo4j/Memgraph; NetworkX на горячем пути; igraph (GPL); предрасчёт all-pairs.
- **Возражения:** ROUTING-1, ROUTING-4, IR-6, BACKEND-11, PERFORMANCE-10.

- **R4 (ревизия 4; S5-33, S5-69).** Формулировка: «граф AS в памяти каждого процесса `api` — rustworkx (≈ 20–80 МБ `[E]`) или компактный CSR на массивах; выбор по RSS в SP-03». Перезагрузка — только при смене `graph_version`, а не каждой RIB-версии.

### D-08. Тайловый конвейер и базовая карта — *изменено*

- **Решение.**
  - **PMTiles на лицензионный класс:**
    - `base-*` — Protomaps, ODbL Produced Work;
    - `open-*` — Natural Earth, GeoNames;
    - `ixf-*` — IX-F allowlist;
    - `pdb-*` — только при `display_scope = bulk`;
    - `cables-<src>-*` — по лицензии;
    - `agg-*` — Phase 2.
  - Сборщик читает эффективную политику и **отказывается** собирать класс, если режим не допускает источник. В тайлах — минимум свойств. Агрегаты не содержат координат facility из PeeringDB.
  - **Манифест** `/v1/map/layers` перечисляет файлы, версии, `license_profile_id`, атрибуцию, `available`, пометку «неполные данные». Старые версии хранятся ≥ 7 суток, кроме снятых.
  - **Basemap:**
    - выборка Protomaps z0–10 (+z11–12 для регионов), maxZoom 12;
    - через **Cloudflare Worker** (pmtiles + Cache API), отдельный домен тайлов;
    - оверлеи < 512 МБ — из R2 за CDN напрямую;
    - OpenFreeMap — только dev;
    - глифы, спрайты и кириллица — свои (SP-04).
  - **Снятие** — ≤ 4 ч: исключение из манифеста, удаление из R2, purge по URL.
  - **Phase 2 — агрегаты:**
    - вес в свойствах;
    - пороги Tippecanoe по zoom (`--maximum-tile-features`, `-pf`, `-pk`) и `minzoom` по рангу;
    - на малых zoom — только страна↔страна;
    - связи выбранного объекта — через API (cap 300 / 100).
  - Martin — Phase 2.
  - Go/no-go — G0-4. План Б — региональные файлы < 512 МБ или Bunny.
- **Отклонено:** единый overlay; Martin в MVP; тайлы OSMF; MapTiler/Stadia/CARTO; GeoJSON по viewport для больших слоёв.
- **Возражения:** GEOSPATIAL-1, GEOSPATIAL-3, GEOSPATIAL-7, INFRA-1, DEVOPS-1, DEVOPS-2, PERFORMANCE-2, PERFORMANCE-3, FRONTEND-7, IR-14.

- **R4 (ревизия 4; S5-15, S5-18, S5-32).** Канонический манифест — `current.json` в R2: SPA читает его через CDN, карта работает без origin; `/v1/map/layers` — та же запись в конверте API. `pdb-*` — при `bulk` ∈ `display_scope`. Ветка «Protomaps не подтверждает условия» — собственная квартальная сборка (условие №37).
- **R4.2 (ревизия 4, часть 2; S6-02, S6-25).** Новый класс PMTiles `open-osm-*` (ЦОД и станции высадки из OSM, ODbL, «неполно») — с 1a, при любом исходе G0-6 и G0-9. Hit ratio тайлов считается счётчиками Worker в Workers Analytics Engine (сэмплирование ≤ 1% `[E]`, цена `[U]`): Cache API не виден в Cache Analytics, не реплицируется и несовместим с tiered cache `[V]`. В SP-04 сравнивается вариант без Cache API (кеш перед Worker или `fetch` с `cf.cacheTtl` к R2) `[U]`. Порог hit — 90%.

### D-09. Frontend и рендеринг карты — *изменено*

- **Решение.**
  - React 19 + TypeScript strict + Vite 8 SPA.
  - Состояние: TanStack Query + Router (URL — источник состояния) + Zustand vanilla.
  - Карта: MapLibre GL JS 6.22.x, нативные слои. Маршруты — один GeoJSON-source + фиксированный набор слоёв, `updateData`, `feature-state`. Интерфейс `LayerAdapter`.
  - **Визуальная грамматика:**
    - цвет — маршрут, плюс номер-бейдж;
    - паттерн — **три семьи** (логическая, измеренная, физическая) и модификатор `inferred`;
    - прозрачность — уровень;
    - enum типов генерируется из OpenAPI.
  - **MVP — только Mercator.** Globe и deck.gl (ленивый чанк) — Phase 2 по триггерам C-08.
    - *Изменено решением владельца 2026-12-16 (17 §4):* по умолчанию глобус — встроенная проекция `globe` MapLibre 6.22; Mercator — переключателем; deck.gl — по-прежнему по C-08.
  - Лимит 8 маршрутов на desktop и 5 на mobile, в UI по умолчанию 3. Три уровня деградации.
  - **i18n:** Lingui с каталогами EN и RU. RU публично включается после G0-1. WCAG 2.2 AA для панелей; табличная альтернатива карте.
  - **URL:** `a`, `b`, `kinds`, `at`, `vantage` + сериализованный выбор; измерения — `/m/{id}`; snapshot закрепляет версию.
  - Клиент не пересчитывает `level`.
  - JS-бюджеты — D-24. SEO-оболочка — Phase 1.5.
- **Отклонено:** Next.js / TanStack Start в MVP; Mapbox GL; Cesium; Leaflet/OpenLayers; kepler.gl; globe.gl; отдельный source на маршрут.
- **Возражения:** FRONTEND-1, FRONTEND-8, FRONTEND-9, FRONTEND-10, FRONTEND-11, SECURITY-7.

- **R4 (ревизия 4; S5-67).** Лимит 8/5 — по нарисованным линиям (`route_id`); схема URL 09 (`a2/b2/kinds2/m2/c/off/sel`) утверждена, `ui_state` snapshot'а ≤ 8 КБ `[E]`; маршрут уровня Speculative (в том числе S4) — свёрнутая строка с кнопкой показа.
- **R4.2 (ревизия 4, часть 2; S6-41, S6-43).** Прозрачность и скрытие маршрутов — по уровню из API (таблица правил), без порогов score. Авторежим экономии по frame time — только если замеры SP-04 на устройствах G0-4 покажут нужду; обязательны `table-only` и fallback без WebGL2. Строки Lingui извлекаются с первого дня, перевод RU — после заморозки 1a и G0-1b.

### D-10. Каноническая модель маршрута — *изменено; R1*

- **Решение.**
  - Конверт `PathObservation` (раздел 5.1).
  - Значения `kind` (раздел 5.2):
    - `logical_observed` — 1a;
    - `measured` — 1b, с полем `geo_projection`;
    - `logical_inferred` — Phase 2;
    - `physical_inferred` — зарезервирован, Phase 1.5.
  - **`projection` — представление в `compare`, не `kind`.**
  - Правила:
    - сравнение — только через `projection`;
    - гибридных линий нет;
    - общая гранулярность логического и измеренного пути — только AS;
    - IP→AS для `measured` — по правилу D-11: IXP LAN из IX-F allowlist → RIB (с ревизии 4 — logged `prefix_origin` выпуска данных, S5-62) → iptoasn; у hop'а хранится `ip_asn_source` (R1, FR-1).
  - Поля `representativeness`, `final_level`, `evidence_class`, `direction`, `dst_prefix_matched`, окно `observed_at`. У Globalping `vantage_point` без `probe_id`.
  - В API — discriminated union, wire-формат `snake_case`.
- **Отклонено:** единый `Route` без типа; несвязанные модели без общего конверта; базовый «физический путь» как `physical_inferred`.
- **Возражения:** FRONTEND-1, FRONTEND-6, GEOSPATIAL-6, ROUTING-7, ROUTING-9, IR-5, IR-18, PRODUCT-4.

### D-11. Провайдеры и политика измерений (C-01 = A) — *изменено; R1; R2; R3*

- **Решение.**
  - Платформа сама пакеты не шлёт.
  - **Globalping:**
    - серверный аккаунт, отдельные для prod и staging;
    - уровень B, письмо — gate G0-2;
    - пресет **MTR с 3 probes**;
    - только аутентифицированные пользователи;
    - B — только IP-литерал;
    - ворота TargetPolicy в enforcing-режиме, sweep-эвристики — в shadow (раздел 5.5).
  - **Ёмкость:**
    - часовой бюджет ≤ 70% лимита;
    - доля пользователя ≤ ~5%;
    - admission control;
    - TTL в очереди 2–5 мин;
    - двухфазный ledger, fail-closed через PG;
    - кеш по точному IP;
    - под-бакет системных тестов геолокации ≤ 5% платформенной ёмкости, только вне пика, снимается первым при 429 (R2-1; раздел 5.5). **С ревизии 3 — Phase 1.5:** в MVP системных тестов нет. Под-бакет включается только вместе с профилем системной политики целей и пунктом о системных измерениях в письме Globalping (R3-7).
  - **Обработка:** опрос цепочкой задач; нормализация по `dataset_version` на момент завершения; `flow_stable`.
  - **IP→AS для hop'ов** (R1, FR-1) — первое применимое правило:
    1. адрес LAN IXP из IX-F allowlist → ASN участника из IX-F export (`ixf`);
    2. наша RIB — `prefix_origin` выпуска данных на момент завершения (`rib`; ревизия 4: logged-таблица, работает и при `DATA_REBUILDING`);
    3. iptoasn (`iptoasn`).

    PeeringDB `netixlan` (`pdb`) — только после `license_grant` PeeringDB (или заключения юриста по G0-1 для оператора-НКО или исследовательского проекта). `ip_asn_source` входит в `source_set` значения. Разметка `asn` Globalping и IPinfo не используются.

    **Неподтверждённая AS hop'а** (R2, R2-2). Без PeeringDB адрес LAN IXP вне allowlist не распознаётся, поэтому правило «понизить M для таких hop'ов» невыполнимо. Вместо него — эвристика на публичных данных: AS hop'а не смежна в `as_adjacency` с AS соседних hop'ов и занимает один непрерывный отрезок длиной в один hop. **Сужено в R3 (R3-6):** AS probe и origin AS префикса цели не помечаются, потому что их p2p-связи коллекторам часто невидимы `[S]`. Из AS-выравнивания hop исключается только по шаблону A–X–B, где A и B смежны или совпадают. В остальных случаях — только пониженный M. Флаг в `basis[]` — `UNCONFIRMED_HOP_AS` (раздел 5.5).
  - **Приватность:**
    - без метки в Globalping;
    - в Atlas — случайный nonce на измерение;
    - согласие на публичность пишется в audit;
    - `hide` вместо `DELETE`.
  - `credentials per measurement` и `provider_account_id` закладываются сразу — для варианта B в Phase 2.
  - **Atlas:** в MVP только интерфейс и контрактные тесты. Реализация — Phase 2, после разрешения и при названном источнике кредитов (членство, спонсорство, перевод, ваучер).
  - Собственные probes — только через отдельный ADR.
  - Триггеры перехода к B — раздел 11.
- **Отклонено:**
  - синхронные и анонимные измерения;
  - собственные probes; измерения из браузеров;
  - типы `http`, `dns` и произвольные параметры;
  - адаптер Atlas в MVP;
  - дедуп по /24;
  - связываемые метки пользователя (хеш или HMAC);
  - понижение M «для hop'ов LAN IXP вне allowlist» по `qa_pdb` — нарушило бы тест невмешательства (R2-2).
- **Возражения:** IR-2, IR-9, IR-10, IR-16, ROUTING-7, ROUTING-8, ROUTING-13, BACKEND-3, BACKEND-4, BACKEND-13, PERFORMANCE-1, PRODUCT-3, PRODUCT-7, SECURITY-1, SECURITY-2, SECURITY-3, SECURITY-10, DATA-10, INFRA-11, FR-1, R2-1, R2-2, R3-6, R3-7.

- **R4 (ревизия 4; S5-05, S5-19, S5-20, S5-53, S5-56, S5-57, S5-62, S5-76, IR15-1).** «Цель в RIB» и IP→AS — по logged `prefix_origin`; лимиты на цель — 429 `TARGET_RATE_LIMITED`; отказ при приёме — синхронный Problem, `rejected` — только после приёма; при равном уровне L — probe-якорь; PTR — из результата Globalping; граничные случаи `UNCONFIRMED_HOP_AS` — консервативно; письмо G0-2 дополнено пунктами (г)–(ж); видимость `measured`, кеш и «мои измерения» — §5.5; запрет абонентских целей для непроверенных — SP-09.
- **R4.2 (ревизия 4, часть 2; S6-16, S6-20, S6-21, S6-27).** Порядок ворот: …opt-out → **абонентские (без PTR)** → квоты → sweep → **кеш → лимиты на цель** → бюджет; лимиты на цель считают только обращения к провайдеру; лимит на ASN — ≤ 30% часовой ёмкости (≈ 35 измерений/ч). Сглаживающий лимитер (GCRA 350 тестов/ч, пачка ≤ 30), admission при оценке ожидания > 60 с, TTL очереди 90 с, сквозной SLO p95 ≤ 2 мин; триггер №3 — доля отказов admission > 5% или p95 ожидания в очереди > 60 с. `worker-measure` повторяет ворота 1–5.

### D-12. Загрузка BGP-данных (C-09 = A) — *изменено; R1*

- **Решение.**
  - MRT из RIS и RouteViews пакетно через bgpkit-parser (индекс — BGPKIT Broker; BGPStream — запасной).
  - *Упрощено решением владельца 2026-12-17 (17 §4, шаг 1):* запасной источник набора путей при сбое цикла не подключён — до 3 повторов через 15 мин.
  - **Два набора:**
    - **набор путей** — стартово 60 IPv4 + 40 IPv6 full-feed сессий (SP-03). Даёт RIB-вид не реже раза в 8 ч, staleness ≤ 10 ч;
    - **топологический набор** — все peer'ы всех коллекторов. Даёт `as_adjacency` раз в сутки; реже или на эфемерной VM, если SP-03 покажет > 2 ч.
  - **Санитизация до записи:**
    - AS_SET и prepending;
    - специальные ASN по реестру IANA: 0, 23456, 64496–64511, 65536–65551, 64512–65534, 4200000000–4294967294, 65535, 4294967295 (AS112 не исключается) `[V]`;
    - нераспределённые IANA ASN (bogon ASN по реестру IANA AS Numbers). На 2026-12-15 все ASN ≥ 2³¹ нераспределены или зарезервированы `[V]`, поэтому `as_path_v{N}.asns int[]` безопасен; валидация публикации требует 0 ASN ≥ 2³¹ (ревизия 4, S5-08; условие №39);
    - метки poisoning и leak;
    - ASN route server'ов IXP — из IX-F allowlist: участники, у подключений которых `services[].type = ixrouteserver` `[V]`; PeeringDB — после grant (R1, FR-1);
    - порог видимости: ≥ 2 peer'а или ≥ N суток.
  - Атомарная публикация — D-26. MRT-кеш ≤ 72 ч.
  - **Updates по watchlist — Phase 1.5.** RIS Live — Phase 2, только при алертах; `?client=` и поле токена закладываются сразу.
  - RIPEstat — только dev. Атрибуция RIS и RouteViews генерируется для UI, API, экспорта и отчётов.
- **Отклонено:** RIPEstat как backend; bgp.tools и HE как основа; стриминг с первого дня; хранение сырых updates; суточная загрузка RIB.
- **Возражения:** ROUTING-5, ROUTING-11, DATA-6, IR-8, FR-1.

- **R4 (ревизия 4; S5-08, S5-16).** Санитизация отбрасывает нераспределённые IANA ASN (bogon ASN): на 2026-12-15 все ASN ≥ 2³¹ нераспределены или зарезервированы `[V]`, поэтому `asns int[]` безопасен (условие №39). BGPKIT Broker — `license_profile` «метаданные», условия `[U]` — SP-01, запасной путь — self-host.

### D-13. Источники по лицензионным уровням — *изменено; R1; R2*

- **Решение.** Таблица раздела 6.1 и таблица «функция → источник → запасной путь»:
  - **Globalping — уровень B** (в обоих режимах);
  - **IPinfo Lite исключён** из MVP;
  - RPKI — уровень A с оговоркой ARIN RPA;
  - IX-F — только allowlist по IXP; это единственный источник публичной разметки IXP-hop'ов и коррекции IP→AS до grant PeeringDB;
  - **PeeringDB — C-07′ (R1, FR-1; R2, R2-3).** До `license_grant` (или заключения юриста по G0-1 для оператора-НКО или исследовательского проекта) — `internal_use_allowed = qa_only`: dev, закрытый staging и QA в `qa_pdb`. Наполнение `qa_pdb` — только при **положительном** заключении юриста о QA-использовании или после письма PeeringDB: AUP вне одобренных целей запрещает и хранение в retrieval system `[V]`. Производные значения в публичные ответы не попадают. QA-агрегаты по PeeringDB до grant не публикуются. Фикстуры тестов — синтетические записи. После grant — `pipeline` и классы показа в объёме grant;
  - RIR extended stats и RDAP — «A после проверки SP-01» (FR-14);
  - OSM не используется как источник IXP;
  - IXPDB — по письму;
  - NC и NC-SA исключены в любом режиме.

  Блокировка в ETL и эффективная политика — D-29.
- **Отклонено:** стратегия референса один в один (Radar, TeleGeography, PeeringDB, CAIDA); единая слитая БД без провенанса; внутренняя обработка PeeringDB в prod до grant — исходная редакция C-07 (FR-1).
- **Возражения:** IR-2, INFRA-3, INFRA-4, INFRA-5, INFRA-6, INFRA-12, PRODUCT-8, DATA-9, ROUTING-14, FR-1, FR-14, R2-3.

- **R4 (ревизия 4; S5-22, S5-23, S5-31).** RPKI VRP — суточный архив RIPE NCC (5 TAL) через egress-proxy; условия — SP-01, ветка — свой RP (условие №36). IP2Location LITE (CC BY-SA) исключён, как IPinfo Lite. RouteViews — BY `[V]`.
- **R4.2 (ревизия 4, часть 2; S6-02).** OSM `telecom=data_center` (≈ 4,9 тыс.) и станции высадки кабелей из OSM (≈ 62) — уровень A, ODbL, отдельный класс `open-osm-*` (collective database): построчно с PeeringDB, TeleGeography и IX-F не сливаются; share-alike — только на производную выборку OSM, она или способ её получения публикуются на странице «Источники» `[S]`; обязательства подтверждает юрист в SP-01 (11.2 №41).

### D-14. Лицензионный режим продукта (C-02 = синтез) — *изменено*

- **Решение.** Раздел 6.2:
  - запуск без монетизации;
  - коммерческая дисциплина источников с первого дня;
  - оператор и юрисдикция — gate G0-1;
  - лицензионный гейт перехода к платным функциям;
  - `license_regime_at_collection` и lineage;
  - NC исключены.

  Режимы — конфигурация, а не форк. **Юридическое заключение — в Phase 0.** Повторный аудит — перед гейтом и перед публичным API.
- **Отклонено:** чисто некоммерческий запуск как правовое основание для коммерческого оператора; коммерческий запуск с «расчищенным» Globalping; два контура (C); «сначала сделать, потом разбираться».
- **Возражения:** IR-1, INFRA-10, PRODUCT-6.

- **R4 (ревизия 4; S5-72).** Пожертвования — только после заключения юриста. Срок платных функций — условие (лицензионный гейт + G0-1b), а не дата; SLA и сущности подписки — ADR до гейта (Phase 3).

### D-15. Развёртывание, сеть, DR — *изменено*

- **Решение.** Разделы 8.1 и 8.2:
  - Hetzner: 2 VM + staging и эфемерная ingest-VM почасово; Compose (dev) + Kamal 2.x (staging, prod);
  - **Cloudflare Tunnel** (запасной вариант — AOP + allowlist), `CF-Connecting-IP` только от Cloudflare;
  - приватная сеть, PG только в ней, TLS;
  - SSH через Cloudflare Access поверх Tunnel; CI — service token Access (ревизия 4; ветка — Tailscale, условие №40);
  - egress-proxy;
  - ресурсные лимиты;
  - pgBackRest repo1 и repo2 у разных провайдеров; класс невосстановимых объектов;
  - RPO ≤ 15 мин и RTO ≤ 4 ч (пределы — 24 ч и 8 ч); runbook DR на втором провайдере; IaC (OpenTofu или Ansible — Stage 5);
  - до закупки проверить доступность CPX; запасные варианты — другие x86-классы Hetzner Cloud, затем AX42 или DO (условие №16, ревизия 4).
- **Отклонено:** Kubernetes/ArgoCD; PaaS; AWS/GCP; managed PG; одна VM «на всё» (кроме закрытой беты); allowlist IP Cloudflare без mTLS.
- **Возражения:** DEVOPS-5, DEVOPS-6, DEVOPS-7, DEVOPS-8, BACKEND-7, BACKEND-8, BACKEND-12, PERFORMANCE-4, SECURITY-5, SECURITY-9.

- **R4 (ревизия 4; S5-31, S5-65, S5-70, IR15-5).** SSH — Cloudflare Access через тот же Tunnel, Kamal `ssh.proxy_command`, CI — service token (ветка — Tailscale, условие №40). Compose — dev, Kamal — staging и prod. Бэкапы — 14 дней; `expire` repo2 — job CI с отдельным ключом. CPX недоступны → другие классы Hetzner Cloud, затем DO (условие №16).
- **R4.2 (ревизия 4, часть 2; S6-01, S6-03, S6-24, S6-06).** Вся линейка Hetzner Cloud недоступна `[V]` → prod — **2 × AX42 в одном парке** (HEL1 или FSN1), связь — vSwitch `[U]` или WireGuard; staging 24/7, еженедельный restore-test (он же репетиция DR) и DR — **DigitalOcean**; app и data — всегда в одной площадке. IaC — OpenTofu + cloud-init (ратифицировано): DO, Cloudflare, бакеты; выделенные хосты — bootstrap-скрипт. Учения: RB-05, RB-06, RB-07 — до публичного атласа, RB-08 — до публичного `measured`; полный RB-06 — затем раз в квартал; прочие runbook'и — настольный разбор. IP клиента — `CF-Connecting-IP` same-zone через Worker, Tunnel-hostname закрыт секретным заголовком. Ветка — всё на DO (условие №16).

### D-16. Наблюдаемость — *уточнено*

- **Решение.**
  - OTel + Alloy → Grafana Cloud Free; Sentry без PII; Healthchecks (heartbeat и dead man's switch).
  - **Внешний uptime-пробник** в другой сети на `/readyz` и `/health/data`; канал on-call и эскалация.
  - **Метрики:**
    - `data_age_seconds` и SLO свежести;
    - очереди и возраст самой старой задачи;
    - по провайдеру: лимиты, breaker, кредиты, ledger;
    - CDN hit;
    - p95 API в окно ingest;
    - p95 проверки лимита;
    - RUM агрегатами (LCP/INP/CLS, FPS, потеря WebGL-контекста).
  - **Кардинальность:** без `user_id`, IP, `asn` и `prefix` в лейблах; лимит серий — в алерт; сэмплинг трейсов.
  - IP маскируется до отправки.
- **Отклонено:** SigNoz; self-host Sentry; наблюдаемость «потом».
- **Возражения:** DEVOPS-10, PERFORMANCE-9, SECURITY-6.

- **R4 (ревизия 4; S5-38, S5-43, S5-70).** SLA нет; внутренний SLO origin API 99,0% за 30 дней; multiwindow burn-rate алерты (§8.2). Heartbeat'ы — ≤ 20 проверок. Условие пересмотра — №33.
- **R4.2 (ревизия 4, часть 2; S6-04, S6-25, S6-27, S6-38).** Дежурство — рабочие часы + best effort; круглосуточно — только канал безопасности `measured` (§7.7, §8.2). Метрики: hit тайлов — Workers Analytics Engine; `measurement_queue_wait_seconds` и доля отказов admission control. Sentry — Team (Developer — один пользователь `[V]`); Healthchecks — Business при > 20 проверок `[V]`.

### D-17. Базовая безопасность — *изменено; R1*

- **Решение.** Раздел 8.3 и чек-лист security §14 п. 1–26:
  - сессии и квоты — в PG;
  - стартовые лимиты Free и Turnstile;
  - rate limiting L0–L4;
  - класс лимитов для данных B/C;
  - изоляция ролей и сетей;
  - append-only audit + суточная WORM-выгрузка;
  - юридические артефакты — критерий выхода 1b;
  - **владелец безопасности** (R1, FR-3) — явная роль с Phase 0 до публичной беты: devops-инженер +0,25 FTE или внешний консультант 0,25 FTE. Ведёт SP-09, делает обязательное ревью TargetPolicy, ledger, identity, egress и сериализаторов `source_set`, имеет право блокировать выход 1b по security-критериям (раздел 7.7).
- **Отклонено:** JWT в localStorage; пароли; анонимные измерения с лимитом по IP; общий воркер с ключами; безопасность «распределённо, без владельца» (FR-3).
- **Возражения:** IR-10, SECURITY-4, SECURITY-8, SECURITY-9, SECURITY-13, FR-3.

- **R4 (ревизия 4; S5-75).** В MVP — самооценка по OWASP ASVS уровня 1 в составе security-критериев выхода 1b; внешний пен-тест — до Phase 3 или после инцидента безопасности.
- **R4.2 (ревизия 4, часть 2; S6-05, S6-17, S6-23, S6-24, S6-03, S6-20).** Аутентификация — OIDC + PKCE (Google), OAuth 2.0 + PKCE (GitHub; `GET /user`, числовой `id`) `[V]`. CSRF-токен — только при сессии; анонимные `POST` — `Origin`, `Content-Type`, `Sec-Fetch-Site`. DSAR-минимум: `sessions[]`, «выйти везде», `DELETE /v1/me`; экспорт — `privacy@`. Механизм IP клиента через Worker определён и проверяется в SP-04/SP-11. Владелец безопасности — devops-инженер 1,0 FTE (0,75 + 0,25) в 1a/1b. Абонентские цели для непроверенных — ворота TargetPolicy без PTR.

### D-18. Стиль API и группы эндпоинтов — *изменено*

- **Решение.** Раздел 4:
  - **канонический `GET /v1/routes`**, детерминированный `route_id`, `RouteSet` со статусами;
  - `compare` через GET (по id) или POST (по спецификациям);
  - `snapshots`; `measurements/{id}/hide`;
  - `map/objects` — в Phase 2 с ограничениями;
  - единый origin;
  - `Idempotency-Key` в PG;
  - параметры SSE;
  - каталог `reason_code`;
  - веса стоимости запросов.
- **Отклонено:** GraphQL в MVP; WebSocket-only; отдельный внутренний API; `POST /v1/routes/query` как основной способ чтения.
- **Возражения:** BACKEND-6, BACKEND-7, BACKEND-10, BACKEND-11, FRONTEND-3, FRONTEND-7, FRONTEND-9, GEOSPATIAL-2, PERFORMANCE-8, DEVOPS-4, SECURITY-11, SECURITY-12, IR-18.

- **R4 (ревизия 4; S5-47…S5-57, S5-59).** Обратимый `route_id` без хранилища; `GET /v1/routes` одинаков для всех, `measured` — `ready` (курируемые цели) или `unavailable(MEASUREMENT_NOT_REQUESTED)`; `Idempotency-Key` — только на создающих POST; маршрутизация origin — `/v1/*`, `/auth/*`, `/readyz`, `/health/data`; транспортные коды — отдельный словарь; `GET /v1/prefixes/{network}/{length}`; `GET /v1/me/measurements`. Связанное решение — C-07′.
- **R4.2 (ревизия 4, часть 2; S6-17, S6-18, S6-22, S6-23).** `Idempotency-Key` на `POST /v1/snapshots` — необязателен. Новые эндпоинты 1b: `POST /v1/snapshots/{snap_id}/hide`, `DELETE /v1/me`, `/auth/logout` с `scope=all`; `sessions[]` в `GET /v1/me`. Метрики `compare`: `reached_share` и `PathObservation.metrics.reached`, `dst_loss_pct` — 1b; `distance_lb_km` — Phase 1.5; стабильность и `originated_at` — Phase 2 (аддитивно).

### D-19. Состав MVP и фазы — *изменено; R1; R3*

- **Решение.** Раздел 7:
  - Phase 0 — **8 недель** (R1), SP-01…SP-11, gates G0-1…G0-10. **SP-03, SP-04, SP-05 — walking skeleton** по стандартам prod и первая итерация 1a/1b; их ИМ (≈ 3–3,5) перенесены из 1a. Остальные spike'и — одноразовый код (FR-3);
  - Phase 1a — закрытая бета, ≈ 2,5–3 мес.;
  - Phase 1b — публичная бета, ≈ 2,5–3 мес.;
  - до публичной беты — ≈ 7–8 мес. базово и **≈ 8–9,5 мес. с резервом 15–20%**. Срок для заказчика — с резервом;
  - **контрольные точки и утверждённая лестница сокращений 1b** (6 ступеней, ≈ 4,5–5,5 ИМ; ступень 4 применена ревизией 3 по построению, остаток ≈ 4–4,5 ИМ) и список неснимаемого (раздел 7.7);
  - **shadow-инференс C-03 и QA против CAIDA — Phase 1.5**, ≈ 1–1,75 ИМ. При охвате S0–S2 < 50% поднимается в 1b за счёт ступеней 1–2;
  - **геопроекция MVP — физический профиль** (R3, R3-1, R3-2; раздел 5.6):
    - диски — только RTT-граница от probe-якоря по тегу облачного региона;
    - IXP — подпись без позиции роутера;
    - G0-5 проверяет профиль, а не калибровку;
  - **«Геокалибровка» — Phase 1.5**, ≈ 2–2,6 ИМ, gate G1.5-geo: эталон, калибровка, классификация IXP, проверка probe по ориентирам, допуск правил rDNS, области, системные тесты. Phase 1.5 — ≈ 3–4 мес.;
  - Phase 1.5, Phase 2, Phase 3;
  - запасной урезанный MVP «BGP-атлас»;
  - продуктовые метрики.

  **Слой агрегированных связей — Phase 2.**
- **Отклонено:** разработка без Phase 0; полная физическая реконструкция в MVP; история только с Phase 2; агрегаты связей в MVP; одноразовые spike'и под gates G0-4, G0-5, G0-10 (двойной счёт работ, FR-3); точечная оценка без резерва (FR-3); методика геокалибровки внутри MVP без отдельного места в плане, бюджете и gate'ах (R3, ТЗ §12 п. 3).
- **Возражения:** IR-4, IR-5, IR-12, IR-19, PRODUCT-1, PRODUCT-2, PRODUCT-5, PRODUCT-9, PRODUCT-10, SECURITY-14, INFRA-3, FR-3, R3-1, R3-2.

- **R4 (ревизия 4; S5-04, S5-14, S5-71, S5-73, IR15-2).** G0-1a — неделя 1, G0-1b — неделя 8; G0-1 — условие публичного `measured`. Сроки всех gate'ов — §7.1. Заморозка 1a — середина 1a. Кабельные кандидаты — только после G1.5-geo. Ставки: архитектор/техлид — внутри backend/data в 1a/1b; дизайнер 0,25 FTE в 1b; роль geospatial — архитектор в Phase 0 (≈ 0,2 ИМ из запаса), 0,5 FTE в Phase 1.5. Сроки и ИМ не меняются.
- **R4.2 (ревизия 4, часть 2; S6-08, S6-09, S6-10, S6-11, S6-13, S6-37, S6-39, S6-42, S6-43).** **«Атлас сначала»:** 1a заканчивается публичным атласом, 1b — публичным `measured`; SP-02 и SP-05 — первая половина 1a, G0-3 и G0-5 — середина 1a; walking skeleton Phase 0 — SP-03 и SP-04. G0-1a — предусловие T0 (чек-лист дня 0). Ветка G0-7 блокирует любой публичный запуск; утверждение «ветки план не меняют» верно для всех gate'ов, кроме G0-7. Единые тексты G0-4 и G0-10 — §7.1. Решения по контракту маршрута приняты в ревизии 4 до T0 (S6-10). G0-5 — порог K5 для объёма UX дисков. Критерии выхода: в 1a — правильность ядра (QA данных 0,25 FTE с 1a); в 1b — синтетические сценарии sweep вместо shadow 2–4 недели, модель очереди вместо «SLO выполняется». RU-каталог — после заморозки и G0-1b; fitness-функции — поэтапно. Сроки — §7.7 (P50/P80).

### D-20. Бюджет — *изменено; R1; R3*

- **Решение.** Разделы 8.1 и 7.7:
  - инфраструктура MVP ≈ 160–260 USD/мес `[E]`, рост — ≈ 650–1 000;
  - измерения ≈ 0–50 USD/мес + отдельная строка предоплаты кредитов;
  - **лицензии и юрист — с лимитом заказчика как gate** (G0-6, G0-7);
  - потолок ≤ €1 500/мес; ≤ €0,075 на MAU — только при MAU ≥ ≈ 3 тыс. (ревизия 4);
  - команда до публичной беты (R1, FR-3) — ≈ 32–37,5 ИМ базово, **≈ 37–45 ИМ с резервом 15–20%**. Phase 1 с зачтённым walking skeleton — ≈ 27,5–32,5 ИМ. Включены владелец безопасности 0,25 FTE и ≈ 0,5 ИМ, которые ревизия 1 отвела эталонному набору SP-05; после ревизии 3 это запас Phase 0 против перегрузки роли routing (синхронизировано в ревизии 4). Shadow-инференс (≈ 1–1,75 ИМ) — в Phase 1.5;
  - **ревизия 3 (R3-1, R3-2):** срок и ИМ до публичной беты не меняются (≈ 8–9,5 мес., ≈ 37–45 ИМ с резервом):
    - работы MVP по геолокации сокращаются на ≈ 1,75–2,25 ИМ — запас Phase 0 против перегрузки роли routing, UX честного профиля и видимый запас 1b (раздел 7.7);
    - из резерва на работы ревизий остаётся только lineage ≈ 0,5–1 ИМ;
    - Phase 1.5 — ≈ 3–4 мес. и ≈ 11–16,6 ИМ, включая «Геокалибровку» ≈ 2–2,6 ИМ;
    - инфраструктура MVP не меняется. В Phase 1.5 — парк ориентиров ≈ $50–100 в месяц только по условию №29 и под-бакет системных тестов ≈ $1–3 в месяц (§8.1).
- **Отклонено:** managed-облака на MVP; бюджет без строки под лицензии; бюджет команды без резерва; парк ориентиров в MVP — его не требует физический профиль (R3-1).
- **Возражения:** IR-12, IR-20, DEVOPS-11, DATA-6, FR-3, R3-1.

- **R4 (ревизия 4; S5-42, S5-68, S5-71, S5-72).** Бюджет, срок и ИМ до публичной беты не меняются. Добавлены: ставка ИМ — допущение 8–12 тыс. USD (с резервом ≈ $0,30–0,54 млн `[E]`); дизайнер 0,25 FTE в 1b вне ИМ инженеров; потолок на MAU — при MAU ≥ ≈ 3 тыс.; условные ветки §8.1 (data-VM 32 ГБ ≈ +$30–60/мес, сборка basemap ≈ $5–20 за квартал) в базу не входят.
- **R4.2 (ревизия 4, часть 2; S6-01, S6-03, S6-04, S6-14, S6-34, S6-35, S6-36, S6-38).** **Срок, ИМ и бюджет меняются.** Инфраструктура ≈ 350–470 USD/мес `[E]` (2 × AX42, staging DO 24/7, полная наблюдаемость, строка «Инструменты разработки и SaaS»), разово ≈ $110; потолок на MAU — при MAU ≥ ≈ 6 тыс. Команда в 1a/1b — 5,75 FTE инженеров (техлид 0,5 считается, devops 1,0 с безопасностью, QA данных с 1a). Модель — ёмкость × a (0,88) × (1 − KTLO). Публичный атлас — ≈ 6 / 6,5 мес. (P50/P80) от T0; публичный `measured` — ≈ 9–9,5 / 10 мес.; ≈ 50 / 55 ИМ; ≈ $0,40–0,66 млн. Phase 1.5 — ≈ 4–6 мес., 16–24 ИМ; Phase 2 — ≈ 7–10 мес.; Phase 3 — ≈ 8,5–13 мес., 43–77 ИМ; платные функции — не раньше ≈ 20–26 мес. от T0. Резерв 15–20% заменён буфером P50→P80. Ветка data-VM 32 ГБ снята (64 ГБ).

### D-21. Confidence Score — *изменено; R1; R2; R3*

- **Решение.** Раздел 5.7:
  - элемент — взвешенное геометрическое среднее B, F, A, G, M с потолком по типу;
  - **фактор G считается по итоговому `radius_km`** (R1, FR-2; R2, R2-1; R3, R3-1, R3-2):
    - **в MVP** — только физическая граница `rtt_bound` от probe-якоря (тег облачного региона), ≤ 300 км;
    - **в калиброванном профиле Phase 1.5** — радиус пары (`method`, `hop_class`), прошедшей свою проверку по G1.5-geo. Это откалиброванный радиус (проверка радиуса ≥ 90%), физическая граница по RTT или нижняя граница проверки грубых ошибок ≈ 150–200 км (проверка ≥ 95%). Последняя — только при пороге попадания ≤ `r_gross` + `r_ref`, допущенном правиле rDNS и внутри области валидности.

    Заявленный, непроверенный радиус в G не попадает;
  - **M** понижается для hop'а с флагом `UNCONFIRMED_HOP_AS` (R2, R2-2; D-11);
  - **репрезентативность — потолок итогового уровня**, в среднее не входит;
  - у маршрута — `score`, `weakest`, `coverage`, `level`, `basis[]`;
  - в UI — класс доказательства, две строки, «индекс достоверности (не вероятность)»;
  - уровень берётся из API;
  - `calibration_pair` типа `path` пишется с 1b — для калибровки score (Phase 2). Тип `geo` — для еженедельной метрики правильности геолокации, с включения калиброванного профиля в Phase 1.5 (R3; раздел 5.6).
- **Отклонено:** бинарный флаг; ML-модель в MVP; «минимум» как единственная агрегация; репрезентативность внутри среднего; G по заявленному радиусу без проверки правильности (FR-2); G по «структурному» радиусу 25 км, который ни один эталон не проверяет (R2-1); G по радиусу `gross_floor` ≈ 150 км, подтверждённому только на масштабе 500 км (R3-2); G по RTT-границе от probe с заявленной, непроверенной позицией (R3-1).
- **Возражения:** ROUTING-3, ROUTING-12, IR-3, IR-17, FRONTEND-11, FR-2, R2-1, R2-2, R3-1, R3-2.

- **R4 (ревизия 4; S5-02, S5-03, S5-07).** Стартовый B: S3 — 0,90, S4 — 0,85. G — только в confidence узла `geo_projection`, в `score` маршрута не входит (веса без G: w_B 0,41, w_F 0,18, w_A 0,23, w_M 0,18). T½ для RIB-вида — 24 ч `[E]`.
- **R4.2 (ревизия 4, часть 2; S6-41).** **В MVP — порядковая шкала по таблице правил (§5.7)**, без численного индекса: база по классу доказательства, флаги маршрута (MOAS, AS_SET, устаревание > 10 ч), элементные флаги понижают элемент, а не маршрут, итог — min с потолком репрезентативности. API без `score`. Числовой индекс (значения R4 выше) — Phase 2 после калибровки по `calibration_pair` типа `path`, аддитивно. Отклонение ««минимум» как единственная агрегация» сохраняется по смыслу: элементные флаги маршрут не обрушивают.

### D-22. Геолокация hop'ов и IP — *изменено; R1; R2; R3*

- **Решение.**

  **Профиль MVP** (R3, R3-1, R3-2; раздел 5.6; ТЗ §12 п. 3). Каждое основание диска верно по физике, калибровки и эталона не требуется:
  - **probe-якорь** — системный тег облачного региона и провайдера Globalping `[V]` + ASN провайдера по нашей RIB + заявленный город в пределах U_anchor = 100 км от метро региона. Позиция — метро региона, U_anchor — 100 км (AWS `[V]`; остальные провайдеры — `[E]`). Остальные probes — «заявленная позиция»: geo-IP или ручная правка владельца `[V]`; основанием диска она не служит;
  - **диск** — только `rtt_bound` с центром в позиции якоря: 100 км × RTT_min + U_anchor, ≤ 300 км;
  - **IXP LAN** (IX-F allowlist) — подпись и подсветка IXP, hop в город IXP не ставится;
  - **rDNS** — сырой PTR; **DB-IP** — страна текстом;
  - **без областей, системных тестов, эталона и калибровки**;
  - G0-5 проверяет теги, таблицу «регион → метро» и контрактный тест; покрытие отчитывается.

  **Калиброванный профиль** — Phase 1.5 «Геокалибровка», gate G1.5-geo. Это каскад раздела 5.6 (ниже, с поправками R3):
  - каскад работает **только на источниках, допустимых для публичного вывода**; результат несёт `source_set` (R1, FR-1);
  - **RTT-фильтр ко всем шагам** — только по probes с проверенной позицией (R2);
  - IXP LAN — точность `metro`, IXP как мультиточка. Источник — **только IX-F allowlist** (`ixp_lan_ixf`). PeeringDB (`ixp_lan_pdb`) — после `license_grant` (C-07′), до него — только `qa_pdb`. **Только для адреса участника с классом `local`** (кеш `ixp_member_locality`, обновление раз в месяц); `remote` или `undetermined` → шаг неприменим. Радиус — физическая граница по RTT от проверенного probe в городе IXP, без `k_m` (R2, R2-1): max(площадки; d(probe, площадка) + 100 км × RTT_min + U_probe) (R3-5);
  - RTT-близость — только к probe с проверенной позицией: 100 км × RTT_min + U_probe (R3-5);
  - rDNS — только правило, допущенное после ≥ m ≈ 5–10 определённых исходов без грубых промахов, и только внутри области валидности (R3-2). Правило с ≥ 2 грубыми промахами на эталоне отключается целиком;
  - IPmap и Hoiho — после писем;
  - DB-IP — только prior.

  **Правильность и калибровка калиброванного профиля** (R1, FR-2; методика исправлена в R2, R2-1, и в R3, R3-1…R3-5; исполняется в Phase 1.5):
  - эталонный набор E1–E5 только на переносимых источниках, стратифицированный по `hop_class`. E1 — только локальные участники (прошедшие E5), `r_ref` E1 = max(метро; 100 км × RTT_min + U_probe) (R3-4). **E5** — проверка согласованности по RTT из ≥ 2 проверенных DC-probes в заявленном городе: попадание ≤ τ_hit ≈ 1 мс (калибруется по E3, потолок 2 мс), промах ≥ τ_miss ≈ 10 мс от всех при ≥ 2 probes из разных AS, между — «не определено». Промахи делятся на доказанные (нарушение скорости света) и подозреваемые; порог — по доказанным (R3-3);
  - единица проверки — пара (`method`, `hop_class`):
    - **проверка радиуса** (E1–E4 по правилу пригодности) — ≥ 90%;
    - **проверка грубых ошибок** — ≥ 95% при доле «не определено» ≤ 25%. Без грубой ошибки — попадание E5 или расстояние до E2/E4 ≤ `r_gross` + `r_ref` ≈ 300 км. Порог 500 км — только метрика отчёта (R3-2). Радиус не меньше подтверждённого масштаба: `rtt_bound` или `r_gross` = 100 км × τ_hit + U_probe ≈ 150–200 км;
    - для `ixp_lan_ixf` условие допуска — проверка позиций probe и E2/E4; воспроизводимость по E5 — мониторинг (R3-3);
  - `k_m` ∈ [max(1; 2 · `r_ref` / `radius_raw_km`); 3] подбирается на `fit`. Правильность, G1.5-geo и регрессия в CI — **только на групповом hold-out** при n ≥ 100; для rDNS — группы по правилу (R3-2);
  - **позиция probe** (R3-1): probe — якорь по тегу облачного региона или по положительному доказательству города (RTT_min ≤ 1 мс до ориентира в заявленном метро). U_probe вычисляется пересечением дисков вокруг ориентиров; probe с U_probe > 100 км не используется. Кортеж метаданных с разными профилями RTT — непроверенный. Проверка по ≥ 6 ориентирам — только фильтр грубых ошибок;
  - с включения калиброванного профиля — поток `calibration_pair` типа `geo` и еженедельная проверка по парам. При n < 100 за 30 дней окно расширяется до 90 дней и запускаются целевые эталонные ping'и. Пара рисуется дисками только при n ≥ 100 за ≤ 90 дней;
  - системные тесты — под-бакет ≤ 5% ёмкости (D-11) с профилем системной политики целей (R3-7);
  - G1.5-geo и правила отрисовки D-30 работают по итоговому `radius_km` допущенных пар. Не пройден G1.5-geo — остаётся профиль MVP.

  Конечные точки: DB-IP Lite (город) + собственная RIB (ASN). IPinfo Lite не используется. MaxMind GeoLite — не в публичном контуре. `hop_geo` — часть результата измерения. IP→AS для hop'ов — по правилу D-11 (IX-F для IXP LAN → своя RIB → iptoasn); `netixlan` PeeringDB — только после grant.
- **Отклонено:** GeoLite City как основной; IPmap и Hoiho в prod без подтверждения условий; IXP LAN без RTT-проверки; IXP LAN из PeeringDB «внутренне» до grant с публичным результатом (FR-1); режим геопроекции по одному заявленному радиусу (FR-2); CAIDA, PeeringDB и IPmap как эталон калибровки. Ревизия 2 (R2-1):
  - E1 без фильтра локальности;
  - `k_m` как средство против грубых ошибок;
  - правильность на той же выборке, на которой подобран `k_m`;
  - радиус IXP LAN 25 км «по площадкам» без RTT-границы;
  - классификация remote peering одним порогом RTT как доказательство позиции;
  - позиция probe Globalping без проверки.

  Ревизия 3 (R3-1, R3-2):
  - отсутствие нарушений скорости света по ориентирам на других континентах как доказательство города probe;
  - константа 50 км как неопределённость позиции probe;
  - заявленная позиция probe (geo-IP или ручная правка владельца) как основание диска;
  - зачёт исхода E2/E4 с ошибкой до 500 км при рисуемом радиусе ≈ 150 км;
  - правила rDNS, не встретившиеся в эталоне, без допуска;
  - эталон, калибровка, проверка probe по ориентирам и системные тесты **внутри MVP** без отдельного места в плане, бюджете и gate'ах (ТЗ §12 п. 3);
  - парк ориентиров в MVP — физическому профилю он не нужен (условие №29 для Phase 1.5).
- **Возражения:** GEOSPATIAL-5, ROUTING-10, ROUTING-14, DATA-9, DATA-12, FR-1, FR-2, R2-1, R3-1, R3-2, R3-3, R3-4, R3-5.

- **R4 (ревизия 4; S5-01, S5-19, IR15-1).** Гранулярность «город» в сравнении 1b — метро якоря, город одноплощадочного IXP, город B по geo-IP; город hop'а — никогда. PTR — из `hops[].resolvedHostname` Globalping. K5 — в отчёте SP-05.
- **R4.2 (ревизия 4, часть 2; S6-13, S6-29, S6-31, S6-32, S6-33).** Hop из LAN IXP получает диск `rtt_bound` от якоря на общих основаниях; в городе IXP — никогда. Контрактный тест проверяет точное значение радиуса и центр (§2.6). G0-5 — середина 1a, порог K5 ≥ 20% для объёма UX дисков; K5 — в критерии выхода 1b и во входе раннего старта «Геокалибровки»; триггер №29 — K5 < 50% по prod-запросам.

### D-23. Поиск — *уточнено; R1*

- **Решение.**
  - `pg_trgm` + префиксные индексы по именам AS, группам организаций, IXP и facility (по `display_scope`).
  - GeoNames: cities5000 — автокомплит; cities500/1000 — привязка; `name_ru` из `alternateNamesV2` с триграммным индексом.
  - IP и prefix — через LPM.
  - Классификация ввода на клиенте, квалификаторы (`asn:` и т. п.).
  - «Организация» в MVP — группа opaque-id или имя AS.
  - **Nominatim** — только backend, разово, ≤ 1 запрос/с; результаты — в отдельной таблице ODbL. Координаты facility берутся из PeeringDB как есть — после grant (C-07′); metro — по GeoNames ID. До grant IXP и facility ищутся только по IX-F allowlist.
- **Отклонено:** Elasticsearch/OpenSearch; Photon; Pelias; Nominatim self-host.
- **Возражения:** GEOSPATIAL-9, INFRA-9, DATA-4.

- **R4 (ревизия 4; S5-43).** Условие пересмотра — №35.

### D-24. NFR и fitness functions — *изменено*

- **Решение.** Раздел 8.4:
  - две проектные точки нагрузки;
  - задержки backend;
  - SLO ожидания измерения;
  - бюджеты тайлов;
  - **две метрики JS** — критический ≤ 180 КБ gz; до первого кадра карты ≤ 700 КБ на mobile и ≤ 800 КБ на desktop;
  - время до интерактивной карты, FPS, память, трафик, построение маршрута;
  - режим экономии;
  - одна таблица лимитов линий.

  Fitness functions — раздел 2.6. Все числа `[E]`, калибруются в SP-04.
- **Отклонено:** цели «как можно быстрее»; единый лимит линий; бюджет initial JS 500 КБ на mobile вместе с картой (несходим: MapLibre main + worker ≈ 444 КБ gz `[V]`).
- **Возражения:** FRONTEND-4, FRONTEND-5, PERFORMANCE-2, PERFORMANCE-3, PERFORMANCE-6, SECURITY-12.

- **R4 (ревизия 4; S5-67, S5-69).** 200 API RPS — на origin. Бюджеты 16 §3.1 приняты (`compare` ≤ 1 000 / ≤ 300 мс; событие ≤ 1 с; `/readyz` ≤ 100 мс). Критический JS входит в 700/800 КБ; ленивые чанки после первого кадра; size-limit предупреждает при запасе < 30 КБ. Пороги `[E]`: второй app-узел — CPU `api` ≥ 70% на ядро устойчиво; Martin — пересборка `agg-*` > 30 мин или тайл > 200 КБ gz.
- **R4.2 (ревизия 4, часть 2; S6-09, S6-25, S6-27).** Единый текст G0-4 (устройства, модель тайловых запросов, распределённый генератор) — §7.1. Hit ≥ 90% — единственный порог; ≥ 95% в P2 — ожидание. SLO измерений — сквозной (от 202 до терминального статуса).

### D-25. CI/CD, окружения, миграции — *новое*

- **Решение.**
  - GitHub Actions → GHCR → Kamal.
  - Окружения: dev (локальный compose), staging (почасовая VM), prod. GitHub Environments с required reviewers. CI подключается эфемерным ключом overlay-сети.
  - **Миграции expand/contract** — отдельный one-off контейнер с `lock_timeout` и advisory lock. Откат кода без отката схемы. Smoke-тест миграции на восстановленной копии из еженедельного restore-test.
  - Кастомный образ PG 18 + PostGIS с пином по digest, сборка в CI: официальные образы могут отставать `[U]`.
  - PG и pgBackRest — accessories с явной процедурой апгрейда.
  - gitleaks, OSV/Trivy, SBOM; Renovate с e2e-смоуком (MapLibre 6.x).
  - Fitness functions раздела 2.6 обязательны.
- **Возражения:** DEVOPS-9.

- **R4 (ревизия 4; S5-27, S5-70).** Образ PG (с pgBackRest) — приватный в GHCR; PostGIS, GEOS, PROJ — в реестре лицензий. `expire` repo2 — ежемесячный job CI с отдельным ключом (GitHub Environment с required reviewers).
- **R4.2 (ревизия 4, часть 2; S6-01, S6-06, S6-43).** Staging — DigitalOcean 24/7; IaC — OpenTofu + cloud-init (ратифицировано), выделенные prod-хосты — bootstrap-скрипт. Fitness-функции вводятся поэтапно: FF-01…FF-05, FF-10, FF-14, FF-16 — Phase 0; FF-06, FF-07, FF-11…FF-13 — к середине 1a; FF-08 — к 1b.

### D-26. Хранилище наблюдаемых путей (RIB-вид) — *новое; R2*

- **Решение.**
  - **Таблицы:** `vantage_peer`. На каждую `dataset_version` — **отдельные UNLOGGED-таблицы**:
    - `rib_view_v{N}(peer_id smallint, prefix cidr, path_id int, originated_at timestamptz, flags smallint)`;
    - `as_path_v{N}(path_id, asns int[])` — ASN < 2³¹ гарантирует санитизация D-12 (ревизия 4);
    - `rib_prefix_v{N}(prefix)` с GiST `inet_ops`.

    Таблицы, а не партиции: PG 18 запрещает UNLOGGED для секционированных таблиц `[V]`.
  - **Публикация:**
    1. `COPY`;
    2. построение индексов и `ANALYZE` (ревизия 4);
    3. валидация: объём относительно предыдущей версии, число peer'ов, checksum;
    4. смена UNLOGGED-указателя `current_rib_version` и запись выпуска `data_release` в одной транзакции (ревизия 4);
    5. `NOTIFY`.

    Предыдущая версия живёт, пока на неё есть закреплённые запросы (не меньше 10 мин `[E]`), затем `DROP`.
  - **Свойства UNLOGGED:** не пишется в WAL, не реплицируется, не попадает в бэкап pgBackRest, очищается после сбоя `[V]`. Отсюда:
    - пока текущей версии нет, маршруты отвечают `DATA_REBUILDING`, а остальные функции работают. `/readyz` проверяет БД, а не RIB-вид (FR-13; исправлено в ревизии 2, R2-4);
    - пересборка — из MRT-кеша (≤ 72 ч) или свежей загрузки;
    - RPO к этим производным данным не применяется.
  - **Где используется:** запрос путей к B (раздел 5.4); сценарий «мой префикс глазами мира». «Цель в RIB» (TargetPolicy) и IP→AS для hop'ов с ревизии 4 берутся из logged `prefix_origin` и работают при `DATA_REBUILDING`.
  - **Бюджет G0-10:** ≤ 10 ГБ на версию, сборка ≤ 30 мин, p95 БД-части ≤ 50 мс `[E]` — в том числе в окне сборки новой версии (ревизия 4). Лестница отступления при превышении:
    1. сократить набор до 40–60 сессий;
    2. перейти на (peer, origin AS) + исключения для префиксов с расходящимися путями, с `n_alt_paths` в ответе;
    3. держать горячий индекс в памяти.
- **Отклонено:**
  - logged-таблицы — ≥ 20 ГБ WAL в сутки `[E]`;
  - Parquet + индекс в памяти каждого процесса `api` — дороже по памяти; запасной вариант;
  - (peer, origin AS) по умолчанию — теряет more-specific и TE;
  - сборка путей обходом графа — это инференс.
- **Возражения:** ROUTING-1, IR-7, BACKEND-2, DATA-1, PERFORMANCE-5, FR-13, R2-4.

- **R4 (ревизия 4; S5-08, S5-33, S5-62, S5-68, S5-69).** Указатель `current_rib_version` — UNLOGGED-singleton: после краха или restore — `DATA_REBUILDING` без дополнительных проверок; реестр `rib_version` сверяется при старте `worker-ingest` (`lost`, удаление `building`). `ANALYZE` — в публикации. G0-10 меряет p95 БД-части в окне сборки. «Цель в RIB» и IP→AS — из `prefix_origin`. Выпуск `data_release` фиксирует версии.
- **R4.2 (ревизия 4, часть 2; S6-09, S6-26).** «Сборка» (G0-10, условие №6, RTO) — от начала скачивания набора путей до смены UNLOGGED-указателя; порог 30 мин, цель и предупреждение 25 мин; бюджет `[E]`: скачивание ≤ 5, разбор и `COPY` конвейером ≤ 13, индексы ≤ 5, `ANALYZE` + валидация + указатель ≤ 2 мин. Единый текст G0-10 — §7.1; стенд — prod-хосты AX42 (64 ГБ), ветка data-VM 32 ГБ (№38) снята.

### D-27. Конечные точки и подстановка — *новое*

- **Решение.**
  - Контракт `source_endpoint` и `destination_endpoint` — `{requested, effective, resolution_method, substitution}` (раздел 5.3).
  - **S0–S4** для логического пути и **L0–L5** для измерения: карта возможностей провайдеров и потолки (разделы 5.4, 5.5).
  - `measured` по умолчанию до L3; L4–L5 — по явному выбору.
  - S2 отображается присоединением A–U отдельным сегментом.
  - Город или объект карты как B не разрешается автоматически.
  - Машинные `reason_code`.
  - Метрика охвата S0–S2 — в SP-03.
  - Соединитель A→vantage — отдельный слой «подстановка», в метрики не входит. Заголовок — «Путь из <vantage>, не из A».
- **Возражения:** IR-3, IR-6, IR-9, ROUTING-2, ROUTING-4, FRONTEND-2.

- **R4 (ревизия 4; S5-55, S5-66).** Адрес B для prefix/ASN — через `resolve?purpose=measured`. `pos` конечных точек: IP — город DB-IP, prefix — только при одном городе на весь префикс, ASN — нет.

### D-28. AS→организация и имена — *новое; R1*

- **Решение.**
  - Ключ сущности — `asn`. `as_name` — из iptoasn, с provenance.
  - **Группы держателей** — opaque-id из extended delegated stats RIR. Только внутри одного RIR; группировка пересчитывается по каждому файлу, потому что значение не обязано сохраняться между версиями `[S]`. Ввод поля подтверждён анонсом RIPE NCC 2015 г. `[V]`.
  - Имя группы — из RDAP (кеш, rate limits) после проверки условий RIR в SP-01. До проверки или при отрицательном исходе группа подписывается именем AS из iptoasn (R1, FR-14). Те же условия — для opaque-id из extended stats.
  - **PeeringDB `org` — только после `license_grant`** (C-07′, R1, FR-1). До него — только в `qa_pdb` для QA охвата группировки. Группы `org_group`, которые видит пользователь (L3, свёртка siblings в сравнении, поиск), строятся без PeeringDB: `org_group.source_set` не содержит непубличных источников.
  - CAIDA AS2Org — только QA охвата.
  - `external_id` и `entity_claim` создаются пустыми; кластеризация организаций — Phase 2.
  - `asns.csv` bgp.tools — кандидат, условия проверяются в SP-01 `[U]`; до проверки не используется.
- **Отклонено:** PeeringDB `org` «внутренне сразу» с публичным результатом (FR-1).
- **Возражения:** IR-13, DATA-4, INFRA-3, ROUTING-4, FR-1, FR-14.

### D-29. Лицензионный механизм — *новое; R1*

- **Решение.** Раздел 3.5:
  - поля `license_profile`: `display_scope` по режиму, `tile_distribution`, `export_allowed`, `retention_max_days`, `terminable`, `valid_until`, `purge_on_termination`, `internal_use_allowed` ∈ {`none`, `qa_only`, `pipeline`} по режиму (R1), `cite_required`, `attribution_template_id`;
  - `license_grant`;
  - эффективная политика проверяется в ETL, тайлах, API, экспорте и snapshot'ах;
  - `artifact_lineage`; runbook отзыва (≤ 4 ч для тайлов, ≤ 1 рабочий день полностью) с тестом в CI; правило для бэкапов;
  - **lineage на уровне значений** (R1, FR-1): `source_set` у `hop_geo`, `ip_asn_source` у hop'а, `org_group.source_set`, метки IXP, `geo_source` узлов. Правило: класс вывода ∈ ∩ разрешённых классов всех предков. Предок с `display_scope ∈ {none, internal}` запрещает публикацию значения. Двойная проверка — при вычислении (каскады работают только на публичных источниках) и при сериализации (fail-closed, `SOURCE_NOT_DISPLAYABLE`, audit);
  - **fitness-тесты** (раздел 2.6): тест реестра лицензий на уровне значений и **тест невмешательства** — публичные выходы побайтно совпадают с непубличными источниками в фикстуре и без них;
  - атрибуция по видимым слоям; infra §D.4 — нормативное приложение;
  - экспорт: PeeringDB и уровень C — никогда целиком; ShareAlike — с указанием лицензии; PNG — с атрибуцией в изображении;
  - публикации по CAIDA — с уведомлением CAIDA;
  - для анонимов — потолок уникальных объектов B/C в сутки, детектор перебора;
  - поля PeeringDB отдаются без контактов (после grant); ToS запрещает автоматизированное извлечение.
- **Отклонено:** тест реестра лицензий только по полям источника — он не ловит производные значения (FR-1).
- **Возражения:** INFRA-2, INFRA-8, DATA-3, DATA-11, IR-14, BACKEND-10, SECURITY-11, DEVOPS-1, FR-1.

- **R4 (ревизия 4; S5-15, S5-50, S5-65, IR15-3).** `display_scope` — множество классов без вложенности. `policy_epoch` — в ETag, `meta`, ключе слоя L1. Тест отзыва проходит и путь доставки (CI + учения через edge). Бэкапы с отозванными данными — ≤ 14 дней, после restore удаление повторяется.
- **R4.2 (ревизия 4, часть 2; S6-02).** Слой OSM `open-osm-*` — отдельный класс с `license_profile` ODbL (collective database): тест lineage запрещает предков PeeringDB и TeleGeography в его значениях; атрибуция «© OpenStreetMap contributors» и выборка (или способ её получения) — на странице «Источники».

### D-30. Геометрия на карте — *новое; R1; R2; R3*

- **Решение.**
  - **Логический путь:**
    - схематичная приподнятая дуга A–B, промежуточные AS — равномерно, подпись «схема, не география»;
    - основное представление — панель AS-цепочки;
    - S2 — сегмент-«присоединение»;
    - **запрещённые якоря:** штаб-квартира, страна регистрации, центроид присутствия AS;
    - гипотеза точек стыка — Phase 1.5 после grant PeeringDB (C-07′), потолок Low.
  - **Измеренный путь** — правила геопроекции из раздела 5.6. Диски и пороги областей (≤ 300 км) — по **итоговому** `radius_km` пар (`method`, `hop_class`), прошедших свою проверку (R1, FR-2; R2, R2-1). Подпись диска называет основание радиуса: «проверено по эталону», «граница по RTT», «проверены только грубые ошибки». Узлы несут `geo_source` / `source_set` без непубличных источников (R1, FR-1).

    **Профиль MVP** (R3, R3-1, R3-2; раздел 5.6):
    - единственная подпись диска — «граница по RTT от probe с проверенной позицией (облачный регион)»;
    - probe подписывается «позиция проверена по облачному региону» или «заявленная позиция, не проверена»;
    - hop LAN IXP — подсветка объекта IXP с подписью «адрес из LAN IXP X», без точки hop'а в городе IXP;
    - позиционированные элементы соединяются пунктиром «порядок прохождения, не трасса»;
    - областей нет.

    Подписи «проверено по эталону» и «проверены только грубые ошибки» появляются с калиброванным профилем Phase 1.5 (G1.5-geo).
  - **Клиентские дуги:** API отдаёт узлы; densify great-circle с шагом ≈ 1° в worker. Приём «долгота ±360°» допустим только для GeoJSON-source, не для MVT.
  - **Серверные дуги** (кабели; агрегаты в Phase 2):
    - `ST_Segmentize(geography)` + явный разрез по 180° (`ST_WrapX` / `ST_Split`) до записи в GeoJSONSeq;
    - полигоны через ±180° разрезаются;
    - `geom_display` строится при ingest.
  - **Длины** — `ST_Length(geography)` на сервере. **Области** — геодезический буфер в `geography`.
  - **Тестовый набор антимеридиана** в CI: Фиджи–Самоа, Токио–Лос-Анджелес, Окленд–Гонолулу, полярная пара. Визуальная регрессия: Mercator; globe — Phase 2.
  - **Агрегированные связи** (Phase 2) — только через общий IXP или facility, как `link_geo_hint` (`geometry_kind = schematic`, `evidence` ∈ {`shared_ixp`, `shared_facility`}) с потолком Low; `projection` — только представление в `compare` (FR-4; исправлено в ревизии 2, R2-4); **никогда** по стране регистрации.
- **Возражения:** ROUTING-6, ROUTING-10, GEOSPATIAL-4, GEOSPATIAL-6, INFRA-13, IR-4, IR-5, FRONTEND-6, PRODUCT-4, DATA-12, FR-1, FR-2, FR-4, R2-1, R2-4, R3-1, R3-2.

- **R4 (ревизия 4; S5-66, S5-67).** Логическая дуга рисуется, только если у обоих концов есть `pos`; иначе — маркеры доступных концов и панель AS-цепочки. Диск — по `hops[].geo.radius_km`; `accuracy_radius_m` якоря диском не рисуется (подпись).
- **R4.2 (ревизия 4, часть 2; S6-29, S6-31).** IXP-hop рисуется диском `rtt_bound` от якоря (если радиус ≤ 300 км) и подписью IXP; точки в городе IXP нет. Слой OSM — точки с подписью «OSM, неполно».

### D-31. Приватность и юрисдикция — *новое*

- **Решение.**
  - **Юрисдикция.** Оператор, юрисдикция и рынок РФ — gate G0-1. До решения регистрация закрыта, RU публично не включается. Если рынок РФ целевой — пересмотр D-15 (ч. 5 ст. 18 152-ФЗ `[S]`).
  - **Минимизация данных:**
    - HMAC-псевдоним IP + префикс в audit;
    - маскирование IP в логах;
    - Sentry без PII;
    - RUM агрегатами;
    - реестр субпроцессоров;
    - сроки хранения;
    - DSAR с честным ограничением «у провайдера не удаляется».
  - **Измерения:** случайный nonce вместо псевдонима пользователя; явное согласие на публичность; DPIA и политика целей в SP-09 — запрет трассировки адресов, похожих на абонентские, для непроверенных пользователей.
  - `poc` PeeringDB не хранится, контакты не отдаются.
- **Возражения:** IR-11, SECURITY-2, SECURITY-6, SECURITY-7, INFRA-7.
- **R4 (ревизия 4; S5-57, S5-74, S5-76).** Бессрочная сводка измерения — без `user_id`; связь «пользователь — измерение» ≤ 12 мес., удаление аккаунта обнуляет её сразу; «мои измерения» — и для DSAR. «Похожий на абонентский адрес» и «непроверенный пользователь» — рабочие определения `11-security.md` §4.10, калибровка в SP-09.
- **R4.2 (ревизия 4, часть 2; S6-20, S6-22, S6-23).** «Похожий на абонентский» — без PTR: stub-AS по `as_adjacency` и префикс вне известных инфраструктурных диапазонов; ворота 5 TargetPolicy. Snapshot'ы автора удаляются вместе с аккаунтом. DSAR — самообслуживание (сессии, выход везде, удаление аккаунта, «мои измерения», hide) + `privacy@` для экспорта, ≤ 30 сут. `[E]`.

---

## 10. Реестр возражений (169)

Итог: **принято — 157, частично — 12, отклонено — 0.** Состав:
- 140 возражений рецензий Stage 3 (129 / 11 / 0);
- 15 замечаний FR-1…FR-15 независимой проверки Stage 4 (15 / 0 / 0, раздел 10.12, ревизия 1);
- 6 замечаний R2-1…R2-6 второго раунда проверки (6 / 0 / 0, раздел 10.13, ревизия 2);
- 8 замечаний R3-1…R3-8 третьего раунда проверки (7 / 1 / 0, раздел 10.14, ревизия 3).

Отдельно от этого итога — **реестр 10.15 (ревизия 4)**: замечания авторов Stage 5 к утверждённым решениям S5-01…S5-76 и замечания IR15-1…IR15-8 независимой оценки `15-risks-and-limitations.md`. Это не возражения рецензий, поэтому в число 169 они не входят. Так же отдельно — **реестр 10.16 (ревизия 4, часть 2)**: замечания финального аудита Stage 6 S6-01…S6-43 (37 / 3 / 0, закрыто ревизией 4 — 3).

По severity: blocker — 5, major — 84 (78 Stage 3 + 3 FR + 1 R2 + 2 R3), minor — 78 (57 + 12 + 4 + 5), nit — 2 (R2-6, R3-8).

Отклонённых целиком нет: каждое возражение указывало на реальный дефект черновика. Где предложенное лечение не принято, возражение помечено «частично», и причина указана. Таких позиций 12: ROUTING-11, INFRA-3, BACKEND-2, DATA-1, DATA-8, PERFORMANCE-5, PRODUCT-2, PRODUCT-3, PRODUCT-8, PRODUCT-10, SECURITY-2, R3-1.

**Приоритет:** если текст разделов 1–9 расходится с реестрами 10.12–10.15 или с разделами «Ревизия 1/2/3/4», действуют реестры и ревизии; из двух ревизий — более поздняя (R4 > R3 > R2 > R1). Это правило переносится в README Stage 5 (R2-4).

### 10.1. Независимая рецензия (IR, 20)

| ID | От кого | Severity | Суть | Решение | Обоснование |
|---|---|---|---|---|---|
| IR-1 | independent | blocker | Режим `community` не даёт правового основания; оператор не определён; данные `community` загрязнят `commercial` | принято | C-02 — синтез: дисциплина источников коммерческая, оператор и юрисдикция — G0-1, `license_regime_at_collection` и lineage, юридическое заключение в Phase 0 → D-14, D-29 |
| IR-2 | independent | blocker | Единственный провайдер MVP (Globalping) требует письма на reuse (ToS §4); в D-13 Globalping одновременно в A и B | принято | Globalping → уровень B; письмо — go/no-go G0-2; запасной MVP «BGP-атлас»; строка предоплаты кредитов → D-11, D-13, D-19, D-20 |
| IR-3 | independent | blocker | Конечные точки не определены; репрезентативность не входит в confidence; `MEASURED` до L5 подписан как «Измерено» | принято | Контракт `{requested, effective, resolution_method, substitution}`; репрезентативность — потолок итогового уровня; `measured` по умолчанию до L3, L4–L5 по явному выбору; геометрия начинается в эффективном vantage → D-27, D-21 |
| IR-4 | independent | major | «Агрегированные связи top-N» рисуют логическую смежность как географию | принято | Слой → Phase 2; дуги только через общий IXP или facility как `link_geo_hint` (`geometry_kind = schematic`, `evidence` ∈ {`shared_ixp`, `shared_facility`}) ≤ Low; `projection` — только представление в `compare` (FR-4, R2-4; строка исправлена в ревизии 3, R3-8); никогда по стране регистрации → D-19, D-30 |
| IR-5 | independent | major | Физический путь без источников B почти весь низкоточный; SP-05 не go/no-go | принято | SP-05 — G0-5 с тремя режимами; области только при радиусах ≤ порога; имя «геопроекция измеренного пути» → D-10, D-30. R1: G0-5 дополнен метрикой правильности ≥ 90% по `method` и калибровкой радиусов (FR-2) → D-22. R2: проверка радиуса и грубых ошибок по парам (`method`, `hop_class`) на hold-out (R2-1). R3: в MVP — физический профиль (диск только `rtt_bound` от probe-якоря), G0-5 проверяет профиль; методика пар — gate G1.5-geo в Phase 1.5 (R3-1, R3-2) |
| IR-6 | independent | major | Подстановка vantage не задана и скрыто требует инференса; cone без p2c | принято | S0–S4 с метками; AS(A) не вписывается в путь (S2 — отдельный сегмент); метрика охвата в SP-03; cone → Phase 2 → D-27, D-07 |
| IR-7 | independent | major | Хранение текущей RIB не спроектировано; WAL и объёмы | принято | Вариант (б): UNLOGGED-таблицы на версию, вне WAL и бэкапа `[V]`; замеры в SP-03 → D-26 |
| IR-8 | independent | major | «Сбор истории с MVP» узкий; watchlist не определён | принято | Политика watchlist; разрешение истории в UI; пакетные updates — Phase 1.5 (как и предлагал IR) → D-06, D-12 |
| IR-9 | independent | major | Возможности Globalping не совпадают с дизайном: нет L0 и Paris | принято | Матрица L0–L5 × провайдер (L0 — только Atlas); сравнение на AS, IXP, городе; IP-уровень — со штрафом и после повторов; вопрос о Paris — в письме и SP-02 → D-11, D-27 |
| IR-10 | independent | major | Все пользователи на одном аккаунте; анти-sweep только в shadow | принято | Лимиты на цель, /24 и ASN — enforce с первого дня, в shadow только sweep-эвристики; возраст аккаунта; раздельные аккаунты prod и staging; runbook; OAuth — Phase 2 → D-11, D-17 |
| IR-11 | independent | major | Связываемая метка, публикация целей, RU против «без РФ», юрисдикция | принято | Случайный nonce на измерение; DPIA в SP-09; юрисдикция и рынок РФ — G0-1 → D-31 |
| IR-12 | independent | major | Сроки MVP недооценены на 25–50% | принято | И сокращение (1a/1b, агрегаты → Phase 2, Atlas → интерфейс, 8/5 маршрутов, AS-уровень сравнения в 1a, EN первым), и срок ≈ 7–8 мес. базово, ≈ 8–9,5 мес. с резервом (R1; синхронизировано в ревизии 4); юрист, дизайнер, QA данных → D-19, D-20. R1: Phase 0 — 8 недель с walking skeleton, резерв 15–20% (≈ 8–9,5 мес., ≈ 37–45 ИМ), лестница сокращений, владелец безопасности (FR-3) |
| IR-13 | independent | major | Нет источника AS→организация при C-03 = B | принято | D-28: opaque-id RIR + RDAP + имена iptoasn; CAIDA AS2Org — только QA. R1: PeeringDB `org` — только после grant (C-07′, FR-1); RDAP и opaque-id — после проверки условий в SP-01 (FR-14) |
| IR-14 | independent | major | Статические тайлы — bulk для всех ограниченных источников; иммутабельный кеш не отозвать | принято | `tile_distribution` и `display_scope`; PMTiles на лицензионный класс; runbook снятия с purge по URL; вопрос TeleGeography о тайлах → D-08, D-29 |
| IR-15 | independent | minor | Обоснование Valkey (Kamal, fan-out) неверно | принято | C-06 = A′ (PG UNLOGGED, Valkey по триггерам) → D-05 |
| IR-16 | independent | minor | Адаптер Atlas в MVP при Atlas в Phase 2 | принято | В MVP — только интерфейс и контрактные тесты → D-11 |
| IR-17 | independent | minor | Шкала confidence читается как точность | принято | Главная подпись — класс доказательства и радиус; score — в пояснении «индекс достоверности (не вероятность)»; методика публикуется → D-21 |
| IR-18 | independent | minor | Сравнение без согласования по времени | принято | Окно `observed_at` в `projection` и `compare`; предупреждение при разнице > 6 ч `[E]` → D-10, D-18 |
| IR-19 | independent | minor | Формулировка «точек отказа» | принято | «Наблюдаемая зависимость и концентрация путей»; what-if только по наблюдаемым путям → D-19 (Phase 3) |
| IR-20 | independent | minor | Нет ограничителя на лицензионные и юридические расходы | принято | G0-6 и G0-7: котировка TeleGeography и смета юриста в лимите; превышение → C-04 = C → D-20 |

### 10.2. Routing (15)

| ID | От кого | Severity | Суть | Решение | Обоснование |
|---|---|---|---|---|---|
| ROUTING-1 | routing | blocker | Нет RIB-вида; «сборка наблюдаемых путей по графу» выдаёт инференс за наблюдение | принято | D-26: UNLOGGED-таблицы на версию (peer, prefix) + `as_path` + `rib_prefix`, указатель, `DROP`, `/readyz`; формулировка удалена из D-07 |
| ROUTING-2 | routing | major | «Подстановка ближайшего vantage» не определена; нужны S0–S4 | принято | S0–S4 закреплены; уточнение: в S2 AS(A) — отдельный сегмент-присоединение, а не часть AS-цепочки (согласовано с IR-6) → D-27 |
| ROUTING-3 | routing | major | Confidence смешивает достоверность наблюдения и репрезентативность для A | принято | `representativeness` + потолок итогового уровня, не в среднем; две строки в UI → D-21 |
| ROUTING-4 | routing | major | Cone, L3/L4, upstream/downstream и якоря требуют типов отношений | принято | `position_stats`, наблюдаемые stub и upstream-кандидаты, opaque-id, transit degree; cone → Phase 2 → D-07, D-27, D-28 |
| ROUTING-5 | routing | major | `as_link` по 50–100 peer'ам неполон; нет санитизации | принято | Набор путей и топологический набор; санитизация по IANA; поля `as_adjacency`; ритм — раз в сутки (или по SP-03, на эфемерной VM) → D-12, D-06 |
| ROUTING-6 | routing | major | Нет политики геометрии логического маршрута; якорь «штаб-квартира» | принято | Схематичная дуга, панель AS-цепочки, запрещённые якоря; точки стыка — Phase 1.5 → D-30 |
| ROUTING-7 | routing | major | Реалии Globalping API: нет ID и IP probe, нет поля метки, нет Paris, срок хранения | принято | `vantage_point` без `probe_id`; L0 только через Atlas; `flow_stable`; без метки; ссылка «срок ограничен»; IP→AS только по своей RIB, без разметки `asn` Globalping (R1: для IXP LAN — сначала IX-F allowlist, FR-1) → D-10, D-11 |
| ROUTING-8 | routing | minor | MTR вместо traceroute + ping | принято | MTR (`packets` 5–10) по умолчанию, ping — только при недостижимом последнем hop; таймаут и стабильность — SP-02 → D-11 |
| ROUTING-9 | routing | minor | `PROJECTION` — представление; пин версии RIB; гранулярность сравнения | принято | `projection` с `source_kind`, `source_id`, `method`, `lossy`; IP→AS по той же `dataset_version`; логический↔измеренный — только AS; `direction`, `dst_prefix_matched` → D-10 |
| ROUTING-10 | routing | minor | Правила показа базового физического слоя | принято | Пороги сведены: области ≤ 300 км, метрика ≤ 200 км — для калиброванного профиля (G1.5-geo; R3, синхронизировано в ревизии 4), морские участки — абстрактная дуга; DB-IP только prior → D-30 |
| ROUTING-11 | routing | minor | История с MVP: пакетные MRT updates по watchlist | **частично** | Политика watchlist принята в MVP. Пакетные updates — Phase 1.5, а не MVP: объём MVP на пределе (IR-12), а потери нет — архивы остаются у источников и догружаются backfill'ом `[V]`. Объёмы меряются в SP-03 и SP-07 → D-12 |
| ROUTING-12 | routing | minor | Журнал калибровочных пар с MVP | принято | `calibration_pair` пишется с 1b; калибровка в `commercial` без Atlas → D-21 |
| ROUTING-13 | routing | minor | Ёмкость по пиковому часу; источник кредитов Atlas | принято | Часовая модель в SP-02; кредиты Atlas — членство, спонсорство, перевод, ваучер; иначе Atlas вне MVP → D-11 |
| ROUTING-14 | routing | minor | ARIN RPA; изоляция CAIDA; IP→AS только по своей RIB | принято | Оговорка RPA и письмо ARIN; схема `qa_caida` без доступа у роли `routing`; IPinfo к hop'ам не применяется → D-13, D-22, раздел 5.9 |
| ROUTING-15 | routing | minor | Маркировка «1,1% AS» и ссылки на позиции routing | принято | «~1,1% AS» — `[S]`; фазировка кабельных гипотез — Phase 1.5–2; позиция routing по C-10 учтена как пересмотренная |

### 10.3. Infra (13)

| ID | От кого | Severity | Суть | Решение | Обоснование |
|---|---|---|---|---|---|
| INFRA-1 | infra | major | Один оверлей PMTiles смешивает лицензионные классы | принято | Файл на класс; манифест с `license_profile_id` и атрибуцией; отключение — исключение файла → D-08 |
| INFRA-2 | infra | major | Флаги `license_profile` не выражают «только внутреннее», grants и сроки хранения | принято | `display_scope`, `retention_max_days`, `attribution_template_id`, `export_allowed`; `license_grant`; эффективная политика → D-29 |
| INFRA-3 | infra | major | Функции MVP без лицензионно чистой родословной (агрегаты, якоря, организация, L3) | **частично** | Таблица «функция → источник → запасной путь» принята (раздел 6.1). Не приняты: агрегаты страна↔страна по геолокации адресного пространства (слой уходит в Phase 2, IR-4) и внутреннее использование AS2Org для L3 (вместо него opaque-id, D-28). Якоря — transit degree → D-19, D-28 |
| INFRA-4 | infra | major | Запасной путь «IX-F + OSM» переоценён и сам не чист | принято | Письмо Euro-IX/IXPDB; IX-F только по allowlist (≤ 35%); OSM не источник IXP (25 объектов `[V]`); решение о слое до Phase 1 (G0-9) → D-13 |
| INFRA-5 | infra | major | Лицензия TeleGeography не проверена на публичную раздачу геометрии | принято | Перечень вопросов в SP-01; «только внутреннее» или цена вне лимита → C-04 = C → D-13 |
| INFRA-6 | infra | minor | RPKI VRP в уровне A без оговорки ARIN RPA | принято | RPA принимает юрлицо; ROV в UI — informational; API-выгрузка VRP — после юриста; профиль на каждый TAL → D-13 |
| INFRA-7 | infra | minor | Сырые снимки PeeringDB без исключения `poc` | принято | `poc` не синхронизируется и не хранится; `retention_max_days` → D-06, D-31 |
| INFRA-8 | infra | minor | Атрибуция и экспорт не нормированы | принято | infra §D.4 — нормативное приложение; атрибуция по видимым слоям; `export_allowed`; PNG с атрибуцией; уведомление CAIDA → D-29 |
| INFRA-9 | infra | minor | Nominatim может слить ODbL с данными PeeringDB | принято | Координаты PeeringDB как есть; metro по GeoNames ID; Nominatim — отдельная таблица без join → D-23 |
| INFRA-10 | infra | minor | Режим `community` не должен открывать NC-источники | принято | NC и NC-SA исключены в любом режиме → D-14 |
| INFRA-11 | infra | minor | Кредиты Atlas «собственные» без источника | принято | Членство, спонсорство, перевод, ваучер; probe на своих VM — только ADR → D-11 |
| INFRA-12 | infra | minor | Таблица лицензий §1.2 неполна; риск R7 | принято | Нормативный реестр — infra §C/§D.3 + раздел 6.1; риск R7 (законы о картах критической инфраструктуры) — в разделе 11, владелец — юрист |
| INFRA-13 | infra | minor | «Коридоры» над морем читаются как кабель | принято | Морские участки — абстрактная дуга с подписью, ≤ Low; landing points не синтезируются → D-30 |

### 10.4. Backend (13)

| ID | От кого | Severity | Суть | Решение | Обоснование |
|---|---|---|---|---|---|
| BACKEND-1 | backend | major | «Запись и задача в одной транзакции» несовместима с asyncpg | принято | Выбран вариант 2 из предложенных: psycopg 3 async во всём приложении, defer на том же соединении `[V]`. Outbox — запасной вариант. Довод outbox («не привязывать API к драйверу очереди») уступает простоте одного драйвера и одного бюджета соединений → D-03, D-04 |
| BACKEND-2 | backend | major | Нет хранилища наблюдаемых путей; предложено `observed_route` на (peer, origin AS) | **частично** | Хранилище принято (D-26). Гранулярность по умолчанию — (peer, prefix): точнее при more-specific и TE, а UNLOGGED снимает проблему WAL. (peer, origin) + исключения — ступень отступления по SP-03 → D-26 |
| BACKEND-3 | backend | major | Бюджет считается в сутках, а упирается в час | принято | Часовой токен-бакет по `/v1/limits`, реакция на 429, доля пользователя, admission control, TTL, двухфазный ledger; fail-closed через PG → D-11 |
| BACKEND-4 | backend | minor | Метка `netscope:<hash>` для Globalping нереализуема | принято | Связь — только у нас (`measurement.user_id`, `provider_measurement_id`); в Atlas — случайный nonce → D-11 |
| BACKEND-5 | backend | major | Два механизма SSE fan-out; Valkey обоснован неточно; `redis-cell` на Valkey `[U]` | принято | SSE — только `NOTIFY`; узкая роль Valkey (Lua GCRA, не источник истины, раздельные инстансы) — спецификация адаптера при срабатывании триггеров C-06 → D-04, D-05 |
| BACKEND-6 | backend | major | Контракт маршрутов недоопределён и расходится с frontend | принято | Канонический GET, детерминированный `route_id`, `RouteSet` со статусами, `compare` по id или спецификациям, enum `snake_case` с таблицей соответствия, `Idempotency-Key` в PG → D-18 |
| BACKEND-7 | backend | major | Cookie `__Host-` при разных origin SPA и API | принято | Единый origin через маршрутизацию Cloudflare; `SameSite=Lax`, CSRF-токен + `Origin`; SSE `no-store` → D-15, D-18 |
| BACKEND-8 | backend | major | Нагрузка ingest и tiles на одной app-VM с API | принято | Лимиты контейнеров, `concurrency=1`, окна, `COPY`, триггер выноса на эфемерную VM → D-02, D-15 |
| BACKEND-9 | backend | minor | Лишняя роль `scheduler`; очистка очереди | принято | Периодику регистрирует `worker-ingest`; очистка задач; метрика возраста → D-02, D-04 |
| BACKEND-10 | backend | minor | Массовая выдача через обычные эндпоинты | принято | `display_scope` в сериализаторах; лимиты B/C для анонимов; детектор обхода; тест в CI → D-29, D-18 |
| BACKEND-11 | backend | minor | Протокол смены `dataset_version` | принято | Пин версии в запросе, фоновая загрузка графа, атомарная подмена, `NOTIFY` или таймер 30 с, связанная публикация с манифестом → D-07 |
| BACKEND-12 | backend | minor | Пулер и `LISTEN/NOTIFY` | принято | Слушатели — напрямую или через session-пул; бюджет соединений; один драйвер упрощает расчёт → D-04, D-15 |
| BACKEND-13 | backend | minor | Модель получения результатов Globalping | принято | Цепочка задач `schedule_in`, таймаут ≥ probe + 10 с, события при каждом изменении, нормализация по версии на момент завершения → D-11 |

### 10.5. Data (12)

| ID | От кого | Severity | Суть | Решение | Обоснование |
|---|---|---|---|---|---|
| DATA-1 | data | major | Нет хранилища AS-путей и механизма атомарной публикации | **частично** | Приняты `vantage_peer`, интернирование `as_path`, указатель версии и удаление старых версий. LIST-партиции заменены отдельными таблицами: PG 18 запрещает UNLOGGED для секционированных таблиц `[V]`. Гранулярность (peer, origin) — ступень отступления, а не умолчание → D-26 |
| DATA-2 | data | major | `route_snapshot` со ссылками на удалённые версии невоспроизводим | принято | Самодостаточный снимок (`jsonb` + provenance + `license_profile`), срок хранения, purge при отзыве → D-06 |
| DATA-3 | data | major | В `license_profile` нет срока, отзыва и lineage | принято | `terminable`, `valid_until`, `purge_on_termination`, `cite_required`; `artifact_lineage`; runbook и тест отзыва в CI; правило для бэкапов → D-29 |
| DATA-4 | data | major | Не определены источники имён AS и сущностный ключ | принято | Ключ `asn`; `as_name` из iptoasn; `external_id` и `entity_claim` пустыми; «организация» в MVP — группа opaque-id или имя AS → D-28 |
| DATA-5 | data | major | Состав «истории без интерфейса» не определён | принято | Раздел 3.4: что собирается, что нет, разрешение 8 ч; пересчёт объёмов → D-06 |
| DATA-6 | data | minor | Объём MRT при 50–100 peer'ах недооценён | принято | MRT-кеш ≤ 72 ч; отбор коллекторов в SP-03; строка бюджета → D-06, D-20 |
| DATA-7 | data | minor | `as_link` смешивает наблюдение и вывод, не кодирует направление | принято | `as_adjacency` + `as_rel` с направленным enum; фильтры (AS_SET, private, AS_TRANS, RS IXP) → D-06, D-12 |
| DATA-8 | data | minor | Лишние pg_partman и h3-pg; PostGIS 3.6.x по умолчанию | **частично** | pg_partman и h3-pg убраны. PostGIS: целевая 3.7.x при проверке образа в Phase 0 (к публичному запуску версии будет ≈ 9 мес.), 3.6.x — запасная. Довод о незрелости снимается сроками → D-06 |
| DATA-9 | data | minor | IPinfo Lite избыточен и несёт ShareAlike | принято | Исключён из MVP, возврат — по замеру качества → D-13, D-22 |
| DATA-10 | data | minor | Метка измерения; `provider_account_id` | принято | Случайный непрозрачный id; `provider`, `provider_account_id`, `credits_cost`; ledger — только в PG → D-11 |
| DATA-11 | data | major | Для C-07 = C нужны раздельные флаги «обрабатывать» и «показывать» | принято | `internal_use_allowed` / `display_scope`; проверки в тайлах, API, экспорте, snapshot'ах; зеркало PeeringDB по API-ключу и `?since=`; архив PeeringDB у CAIDA не используется → D-29. R1: `internal_use_allowed` ∈ {`none`, `qa_only`, `pipeline`}; до grant зеркало только в `qa_pdb`; lineage значений и тест невмешательства (FR-1) |
| DATA-12 | data | minor | Интерфейс с geospatial: антимеридиан, `hop_geo` | принято | `geom_display`; `hop_geo` — часть результата измерения → D-06, D-30 |

### 10.6. DevOps (13)

| ID | От кого | Severity | Суть | Решение | Обоснование |
|---|---|---|---|---|---|
| DEVOPS-1 | devops | major | Единый overlay ломает лицензионные гарантии; для снятия нужен purge | принято | PMTiles по группам; снятие ≤ 4 ч (манифест, purge по URL, удаление из R2, проверка) → D-08, D-29 |
| DEVOPS-2 | devops | major | Basemap > 512 МБ не кешируется без Worker | принято | Worker PMTiles — компонент MVP; отдельный домен тайлов; бенчмарк — G0-4; запасные — региональные файлы или Bunny → D-08 |
| DEVOPS-3 | devops | major | «api ≥ 2 реплик ради zero-downtime» неверно | принято | `api` — один контейнер, N процессов uvicorn; SSE переподключается по `Last-Event-ID` при дренировании → D-02 |
| DEVOPS-4 | devops | major | SSE через Cloudflare и kamal-proxy без эксплуатационных параметров | принято | Heartbeat 15–20 с, `no-store`, `X-Accel-Buffering: no`, максимум 5 мин, лимиты потоков, тест в SP-04 → D-18 |
| DEVOPS-5 | devops | major | Сеть и egress описаны нереализуемо | принято | CI — эфемерный overlay-ключ; origin — Tunnel (или AOP); forward-proxy с allowlist; приватная сеть, PG только в ней, TLS → D-15, D-17 |
| DEVOPS-6 | devops | major | Ресурсная изоляция на app-VM не определена | принято | `mem_limit`, `cpus`, `oom_score_adj`; алерт на диск; размер VM — по SP-03; запасной вариант AX42 → D-15 |
| DEVOPS-7 | devops | major | Невосстановимые объекты вне PG не защищены | принято | Класс невосстановимых объектов, второй провайдер без права delete, restore-test с checksum, копия ключа вне инфраструктуры → D-15 |
| DEVOPS-8 | devops | major | RTO и RPO не согласованы; DR зависит от наличия VM | принято | Цели — RPO ≤ 15 мин, RTO ≤ 4 ч; пределы — 24 ч и 8 ч; runbook DR на втором провайдере; IaC < 1 ч → D-15 |
| DEVOPS-9 | devops | major | Нет решения по CI/CD, окружениям и миграциям | принято | Новое решение D-25 |
| DEVOPS-10 | devops | minor | Нет внешнего мониторинга и маршрутизации алертов | принято | Внешний uptime, dead man's switch, on-call, кардинальность, сэмплинг → D-16 |
| DEVOPS-11 | devops | minor | Бюджет занижен в нескольких строках | принято | Строки Worker, repo2, домен и зона тайлов, запас на цены Hetzner → D-20 |
| DEVOPS-12 | devops | minor | SSE fan-out через Valkey дублирует `NOTIFY` | принято | Только `NOTIFY` → D-04 |
| DEVOPS-13 | devops | minor | На диаграмме нет эксплуатационных компонентов | принято | Worker, GHCR и CI, приватная сеть, uptime, repo2, egress-proxy, эфемерная VM — раздел 2.5 |

### 10.7. Frontend (11)

| ID | От кого | Severity | Суть | Решение | Обоснование |
|---|---|---|---|---|---|
| FRONTEND-1 | frontend | major | Пять `kind`, три визуальные семьи, словари расходятся | принято | `projection` — не `kind`; три семьи + модификатор `inferred`; единый enum из OpenAPI → D-10, D-09 |
| FRONTEND-2 | frontend | major | Подстановка vantage не описана в контракте и UI | принято | `substitution` в контракте конечных точек; соединитель-«подстановка»; заголовок «не из A»; пустые состояния по `reason_code` → D-27 |
| FRONTEND-3 | frontend | major | Форма ответа маршрутов и сравнения не определена; `POST /query` не кешируется | принято | Узлы + сегменты с `geometry_kind`, densify на клиенте; `null` + `reason_code`; канонический GET; выравнивание на backend → D-18, D-30 |
| FRONTEND-4 | frontend | major | Бюджет initial JS ≤ 500 КБ несходим с MapLibre (≈ 444 КБ) | принято | Две метрики: критический ≤ 180 КБ; до карты ≤ 700 КБ mobile и ≤ 800 КБ desktop → D-24 |
| FRONTEND-5 | frontend | major | Три несовместимых набора лимитов на связи | принято | Одна таблица (маршруты / агрегаты по LOD / прочие линии × desktop/mobile × цель/стресс); top-N — через ранг и `minzoom` → D-24 |
| FRONTEND-6 | frontend | major | Базовая «физическая» форма как `PHYSICAL_INFERRED` вводит в заблуждение | принято | Нет отдельного маршрута; ореолы hop'ов и «область, не трасса»; длина — нижняя оценка; `kind` и `geometry_kind` зарезервированы → D-10, D-30 |
| FRONTEND-7 | frontend | major | Гейтинг слоёв и атрибуции не специфицирован; `map/objects` дублирует тайлы | принято | Манифест — единственный источник для UI; старые версии ≥ 7 суток; `map/objects` — вне MVP → D-08, D-18 |
| FRONTEND-8 | frontend | minor | Globe в MVP или в Phase 2 — противоречие | принято | MVP — только Mercator → D-09 |
| FRONTEND-9 | frontend | minor | URL-состояние и permalink не определены; OIDC сбрасывает состояние | принято | Спецификация в URL, `/m/{id}`, snapshot закрепляет версию, `state` OIDC хранит возвратный URL, heartbeat SSE, polling на mobile → D-18, D-09 |
| FRONTEND-10 | frontend | minor | 10 маршрутов неразличимы по цвету; уровни деградации | принято | 8 / 5 + номер-бейдж + паттерн; по умолчанию 3; три уровня деградации → D-09 |
| FRONTEND-11 | frontend | minor | Клиент не должен пересчитывать `level` | принято | Уровень и слабейшее звено — из API; контрактный тест → D-21 |

### 10.8. Geospatial (9)

| ID | От кого | Severity | Суть | Решение | Обоснование |
|---|---|---|---|---|---|
| GEOSPATIAL-1 | geospatial | blocker | Один `overlay.pmtiles` смешивает лицензии; нельзя отключать и публиковать раздельно | принято | Файл на лицензионный профиль, сборщик проверяет политику, агрегаты без координат facility PeeringDB → D-08 |
| GEOSPATIAL-2 | geospatial | major | `GET /v1/map/objects` обходит лицензионный контроль | принято | Вне MVP; в Phase 2 — `z ≥ 5`, площадь bbox, без B/C, только поля карточки → D-18 |
| GEOSPATIAL-3 | geospatial | major | R2 за CDN не работает для крупных PMTiles без Worker | принято | Worker для basemap, оверлеи < 512 МБ — напрямую; hit ratio — в PoC → D-08 |
| GEOSPATIAL-4 | geospatial | major | Нет решения по геодезическим дугам и антимеридиану | принято | Новое решение D-30: клиентский densify, серверная сегментация и разрез, тестовый набор в CI |
| GEOSPATIAL-5 | geospatial | major | IXP LAN первым шагом даёт ложную точность | принято | RTT-фильтр ко всем шагам; IXP — мультиточка, `metro`, радиус по площадкам → D-22. Ревизия 2 (R2-1): шаг только для адресов участников с классом `local` (RTT из города IXP); радиус — max(площадки; RTT-граница); проверка грубых ошибок E5 на hold-out ≥ 95%. Ревизия 3: в MVP hop LAN IXP в город IXP не ставится вовсе — только подпись IXP и подсветка объекта; шаг IXP LAN — в калиброванном профиле Phase 1.5 с формулой радиуса R3-5 и условием допуска R3-3 |
| GEOSPATIAL-6 | geospatial | major | «Коридор» как `PHYSICAL_INFERRED` вводит в заблуждение | принято | `geo_projection` у `measured`; `physical_inferred` — только с кабельными кандидатами; порог 300 км; буфер в `geography` → D-10, D-30 |
| GEOSPATIAL-7 | geospatial | minor | Basemap z0–10, maxZoom, условия Protomaps | принято | maxZoom 12; условия сборки — SP-01 и SP-04; глифы и кириллица — SP-04 → D-08 |
| GEOSPATIAL-8 | geospatial | minor | Зрелость PostGIS 3.7.0 | принято | Проверка 3.7.x в Phase 0, 3.6.x — запасной; h3-pg не блокирует (в MVP его нет) → D-06 |
| GEOSPATIAL-9 | geospatial | minor | cities15000 пропускает малые города; RU-названия | принято | cities5000 — автокомплит; cities500/1000 — привязка; `name_ru` из `alternateNamesV2` → D-23 |

### 10.9. Performance (10)

| ID | От кого | Severity | Суть | Решение | Обоснование |
|---|---|---|---|---|---|
| PERFORMANCE-1 | performance | major | Ограничение Globalping — 500 тестов в час, а не 12 000 в сутки | принято | Часовая ёмкость, ≤ 70%, admission control при ожидании > 60 с, замер в SP-02, custom limits — блокер публичной беты (G0-3) → D-11 |
| PERFORMANCE-2 | performance | major | «Top-N на сервере» не реализуем на статическом PMTiles | принято | Механизм для Phase 2 (слой агрегатов вынесен, IR-4): ранг, пороги Tippecanoe, страна↔страна на малых zoom, связи объекта — через API; критерии PoC → D-08, D-24 |
| PERFORMANCE-3 | performance | major | Кеш Cloudflare для крупных PMTiles | принято | Блокирующий PoC (G0-4); план Б; бюджет тайла p95 ≤ 100 мс с edge, ≤ 300 мс холодный → D-08, D-24 |
| PERFORMANCE-4 | performance | major | Конкуренция ingest и API на app-VM | принято | cgroup-лимиты, `nice`, окна, отдельная метрика p95 в окно ingest, триггер выноса (> 1,5× или RSS > 75%) → D-02, D-15 |
| PERFORMANCE-5 | performance | major | Хранение наблюдаемых путей не определено; предложено (peer, origin) | **частично** | Хранилище принято (D-26); гранулярность (peer, origin) и горячий индекс в памяти — ступени отступления по SP-03, умолчание — (peer, prefix) в UNLOGGED |
| PERFORMANCE-6 | performance | major | NFR неполны: нет готовности карты, FPS, памяти | принято | Добавлены время до интерактивной карты, FPS, память, трафик, построение маршрута, режим экономии → D-24 |
| PERFORMANCE-7 | performance | minor | Два механизма fan-out SSE; бюджет соединений | принято | Только `NOTIFY`; бюджет соединений PG → D-04, D-15 |
| PERFORMANCE-8 | performance | minor | `map/objects` с потолком 5 000 тяжёл для mobile | принято | В более строгой форме: эндпоинт вне MVP; в Phase 2 — ≤ 500 mobile и ≤ 2 000 desktop с курсором → D-18 |
| PERFORMANCE-9 | performance | minor | Кардинальность метрик в Grafana Cloud Free | принято | RUM агрегатами, без session-меток; лимит серий — в алерт → D-16 |
| PERFORMANCE-10 | performance | minor | Якоря LOD без CAIDA | принято | Transit degree, число наблюдающих peer'ов, присутствие на IXP (из IX-F allowlist; по PeeringDB — после grant, C-07′); PoC 3 на CAIDA — только QA → D-07, D-08 |

### 10.10. Product (10)

| ID | От кого | Severity | Суть | Решение | Обоснование |
|---|---|---|---|---|---|
| PRODUCT-1 | product | major | В Phase 0 нет продуктовой валидации | принято | SP-10 (интервью, лендинг раннего доступа, эталонные сценарии), G0-8, продуктовые метрики MVP → D-19 |
| PRODUCT-2 | product | major | Объём MVP избыточен; 1a/1b; mobile — только просмотр | **частично** | Разделение 1a/1b, 3 маршрута по умолчанию и AS-уровень сравнения в 1a приняты. Mobile не сведён к «просмотру карты и permalink»: ТЗ требует особого внимания к mobile, поэтому на mobile — поиск, карточки, одиночный A→B, просмотр permalink и сравнений. Редактирование набора маршрутов — desktop-first → D-19 |
| PRODUCT-3 | product | major | Квота в часах; очередь, кеш, 3 probes | **частично** | Часовой бюджет, SLO p95 ожидания ≤ 2 мин, честная очередь, пресет 3 probes приняты. Отклонено: показ «последнего результата для (AS, /24)» — /24 не ключ результата (SECURITY-3); кнопка «6 probes» — вне MVP (лимит Free ≤ 3) → D-11 |
| PRODUCT-4 | product | major | «Три слоя», а физический слой — коридор-гипотеза | принято | Не называть «физическим путём»; область, а не линия; лендинг не обещает кабели → D-10, D-30 |
| PRODUCT-5 | product | major | У решения по кабелям нет даты и бюджета | принято | G0-6 на неделе 6 с тремя исходами; кабели в MVP — условно → D-19 |
| PRODUCT-6 | product | major | Нет плана монетизации и гейта перехода | принято | Лицензионный гейт, платная ценность — собственная, донаты — после юриста → D-14 |
| PRODUCT-7 | product | minor | Atlas «реализуется» и «Phase 2» одновременно | принято | В MVP только интерфейс; приоритет — custom limits Globalping → D-11 |
| PRODUCT-8 | product | minor | Globalping одновременно в уровнях A и B | **частично** | Дублирование снято. Но статус — B в **обоих** режимах, а не «A для community»: ToS §4 требует письма на reuse независимо от режима (IR-2, подтверждено infra в дебатах C-02) → D-13 |
| PRODUCT-9 | product | minor | Регистрация до первого измерения отсекает «первый успех» | принято | Примеры популярных пар, кешированные измерения с возрастом, вход в одну кнопку с возвратом в состояние → D-19 |
| PRODUCT-10 | product | minor | Нет OG-превью и метрик использования | **частично** | Обезличенные продуктовые события — MVP. OG в MVP — текстовая карточка (A→B, число AS, дата). Миниатюра карты — Phase 1.5 ради сокращения объёма (IR-12) → D-19 |

### 10.11. Security (14)

| ID | От кого | Severity | Суть | Решение | Обоснование |
|---|---|---|---|---|---|
| SECURITY-1 | security | major | Общий серверный токен — одна точка отказа и один потолок | принято | Доля пользователя ≤ ~5% в час, платформа ≤ 70%, реакция на 429, раскрытие модели в запросе custom limits, credentials per measurement → D-11 |
| SECURITY-2 | security | major | Метка в публичном измерении; согласие; `DELETE` вводит в заблуждение | **частично** | Пп. 2–3 приняты: явное согласие с записью в audit; `hide` вместо `DELETE`, ограничение описано в OpenAPI и политике. П. 1 (HMAC-метка) заменён случайным nonce на измерение: HMAC остаётся стабильным связываемым псевдонимом (IR-11, DATA-10). В Globalping поля метки нет → D-11, D-31 |
| SECURITY-3 | security | major | Дедупликация результата по /24 некорректна | принято | Ключ — точный IP + пресет + селектор; /24 — только единица лимитов; opt-out не отдаётся → D-05, D-11 |
| SECURITY-4 | security | major | Без платёжного сигнала лимиты Free не названы | принято | Стартовые значения `[E]`, Turnstile, возраст аккаунта, блок одноразовых доменов, расширение — по ADR → D-17 |
| SECURITY-5 | security | major | «Только IP Cloudflare на 443» не защищает origin | принято | Cloudflare Tunnel (или AOP + allowlist); `CF-Connecting-IP` только от Cloudflare → D-15 |
| SECURITY-6 | security | major | «IP не хранится» против логов, Sentry, Grafana и RUM | принято | Маскирование до Alloy, Sentry без PII, RUM агрегатами, реестр субпроцессоров → D-16, D-31 |
| SECURITY-7 | security | major | RU-интерфейс противоречит «без таргетинга РФ» | принято | Решение заказчика (G0-1); до него регистрация закрыта и RU публично не включается → D-31, D-09 |
| SECURITY-8 | security | major | Что лежит в Valkey, где сессии, режимы отказа | принято | Сессии и MC — в PG; Valkey в MVP нет; правила ACL и отказов — для адаптера по триггеру → D-05, D-17 |
| SECURITY-9 | security | major | Egress-allowlist и изоляция на одной VM не реализуемы одним заявлением | принято | Forward-proxy + nftables, сети на роль, роли БД на модуль, лимиты парсеров → D-02, D-15, D-17 |
| SECURITY-10 | security | minor | Hostname и TOCTOU | принято | Провайдеру уходит только IP-литерал; hostname резолвится сервером с проверкой всех A/AAAA; «резолв на probe» — отдельный ADR → D-11 |
| SECURITY-11 | security | major | Bulk-выгрузка возможна через API, не только через PMTiles | принято | Класс лимитов B/C, детектор перебора, поля без контактов, запрет в ToS → D-29, D-18 |
| SECURITY-12 | security | minor | Расходные эндпоинты анонимов, ёмкость SSE, `snap_id` | принято | Веса стоимости, лимиты compare и тела, ≤ 3 SSE на пользователя, `snap_id` ≥ 128 бит, иммутабельность, TTL неиспользуемых → D-18, D-24 |
| SECURITY-13 | security | minor | Audit без WORM; состав событий | принято | События deny, запуска, kill-switch, лимитов; суточная выгрузка без delete; Object Lock — проверка в SP-11 → D-17 |
| SECURITY-14 | security | minor | Нет юридических артефактов в критериях выхода | принято | ToS, политика приватности, opt-out, `abuse@`, `security.txt`, учения kill-switch, shadow sweep — критерий выхода 1b → D-19 |

### 10.12. Независимая проверка Stage 4 (FR, 15) — ревизия 1

Источник — `stage4/independent-review-final.md` (вердикт: approved, blocker'ов нет). Major FR-1…FR-3 закрыты правкой этого документа. Minor FR-4…FR-15 приняты. По рекомендации рецензента (§8) они исправляются при написании документов Stage 5; FR-14 исправлен сразу, потому что затрагивает ту же лицензионную цепочку, что и FR-1.

| ID | От кого | Severity | Суть | Решение | Обоснование и где исправлено |
|---|---|---|---|---|---|
| FR-1 | independent | major | PeeringDB «внутренне сразу» даёт публичные производные (гео hop'а, коррекция IP→AS, `org`) вопреки дисциплине C-02; тест реестра ловит только поля; D-11 противоречит §6.1 | принято | C-07′: до `license_grant` (или заключения юриста по G0-1 для оператора-НКО или исследовательского проекта) PeeringDB — `qa_only` в `qa_pdb`, и только если юрист не возражает. Публичная разметка IXP-hop'ов, IP→AS и ASN route server'ов — из IX-F allowlist `[V]`. Lineage значений (`source_set`), тест на уровне значений и тест невмешательства. Тексты согласованы: разделы 2.2, 2.4, 2.6, 3.1, 3.2, 3.4, 3.5, 5.5, 5.6, 6.1–6.3, 7.1; D-10, D-11, D-12, D-13, D-22, D-23, D-28, D-29 |
| FR-2 | independent | major | G0-5 и фактор G меряют заявленный радиус, а не правильность | принято | Эталонный набор E1–E4 на переносимых источниках с правилами независимости и пригодности; правильность ≥ 90% по каждому `method` при n ≥ 100 `[E]`; калибровка `k_m`; G0-5 и G — по откалиброванному радиусу; `calibration_pair` типа `geo` и еженедельная проверка с 1b; регрессия в CI → раздел 5.6, 5.7, 2.6, 7.1, 7.3; D-21, D-22. Остаток (методика непроверяема для IXP LAN и rDNS, E1 загрязнён remote peering, нет hold-out) закрыт в ревизии 2 — R2-1, раздел 10.13. В ревизии 3 методика с поправками R3 перенесена в Phase 1.5 (G1.5-geo). В MVP заявленный радиус по-прежнему не рисуется: диск — только физическая граница от probe-якоря (R3-1, R3-2, раздел 10.14) |
| FR-3 | independent | major | План без резерва; Phase 0 фактически содержит раннюю 1a/1b; shadow-инференс не размещён; нет владельца безопасности | принято | Сделано и то, и другое из альтернативы п. 1: SP-03/04/05 — walking skeleton и первая итерация 1a/1b (≈ 3–3,5 ИМ перенесены), Phase 0 — 8 недель. Shadow-инференс + QA CAIDA — Phase 1.5, ≈ 1–1,75 ИМ. Резерв 15–20% (≈ 8–9,5 мес., ≈ 37–45 ИМ) **и** лестница сокращений из 6 ступеней с контрольными точками. Владелец безопасности 0,25 FTE → раздел 7.1, 7.7, 5.9, 8.3; D-17, D-19, D-20 |
| FR-4 | independent | minor | Термин `projection` перегружен: представление в `compare` и дуги агрегатов Phase 2 | принято | Дуги агрегатов переименовываются в `link_geo_hint` (`geometry_kind = schematic`, `evidence` ∈ {`shared_ixp`, `shared_facility`}, ≤ Low); `projection` — только в `compare` → Stage 5: `08-network-routing-engine.md`, `06-database-design.md`. В этом документе (§3.1, D-30) исправлено в ревизии 2 (R2-4) |
| FR-5 | independent | minor | Уровень L не определён для A = город в `measured` | принято | Уровень «город A, сеть не задана» = L4, потолок Low, подпись «региональная выборка», явный выбор пользователя → Stage 5: `08-network-routing-engine.md`, `07-api-design.md` |
| FR-6 | independent | minor | Геометрия логического пути для ASN и prefix как конечных точек и для S3/S4; страна peer'а в S3 | принято | ASN-конец — без точки на карте; для S3/S4 дуга начинается со схематичного узла vantage с пунктиром; страна peer'а — по местоположению коллектора или гео `peer_ip`, не по RIR → Stage 5: `09-frontend-map-architecture.md`, `08-network-routing-engine.md` |
| FR-7 | independent | minor | DNS-резолв в синхронном пути `api` мимо egress-политики | принято | Фиксированный рекурсивный резолвер или DoH через egress-proxy, таймаут, кеш, лимиты на пользователя и IP, отказ через `reason_code` → Stage 5: `07-api-design.md`, `11-security.md` |
| FR-8 | independent | minor | Нет коннектора procrastinate для SQLAlchemy поверх psycopg 3 `[V]` | принято | В SP-03 проверить передачу `AsyncConnection` из сессии (`driver_connection`) в `configure(connection=…)`: владение транзакцией, пул. Запасной вариант — чистый psycopg в пути приёма измерения → SP-03; Stage 5: `05-system-architecture.md` |
| FR-9 | independent | minor | Механизм закрытости беты 1a не определён | принято | Cloudflare Access по allowlist или инвайт-коды; запись в реестре субпроцессоров → Stage 5: `10-infrastructure-devops.md`, `12-mvp-roadmap.md` |
| FR-10 | independent | minor | Объём `measurement_hop` не учтён (≈ 10⁷ строк за 90 дней `[E]`) | принято | Пересчитать строку объёмов; заранее решить о секционировании по месяцу или агрегации → Stage 5: `06-database-design.md`. Строка §3.1 исправлена в ревизии 2 (R2-4) |
| FR-11 | independent | minor | Текстовые расхождения: 8 ч против 24 ч для `as_adjacency`; «история» в «BGP-атласе»; сумма бюджета | принято | Исправить формулировки; запас в бюджете назвать явно → Stage 5: `06-database-design.md`, `12-mvp-roadmap.md`, `10-infrastructure-devops.md`. В этом документе (§3.1, §3.4, §7.5, §8.1) исправлено в ревизии 2 (R2-4) |
| FR-12 | independent | minor | Согласие не покрывает показ чужих измерений в NetScope; анонимам показываются пользовательские цели | принято | Расширить текст согласия («результат виден другим пользователям NetScope»); анонимам — только курируемые цели (совпадает со ступенью 5 лестницы сокращений) → Stage 5: `11-security.md`, `07-api-design.md` |
| FR-13 | independent | minor | `/readyz` целиком зависит от RIB-вида | принято | Готовность по функциям: маршруты отвечают `DATA_REBUILDING`, `/readyz` проверяет БД; код — в каталог `reason_code` → Stage 5: `07-api-design.md`, `10-infrastructure-devops.md`. В этом документе (§3.1, §4.2, D-26) исправлено в ревизии 2 (R2-4) |
| FR-14 | independent | minor | Условия RIR для opaque-id и RDAP не проверены | принято | **Исправлено в ревизии 1:** «A после проверки SP-01»; до проверки имя — из iptoasn (PDDL), без группировки при отрицательном исходе → раздел 6.1, 3.2; D-13, D-28 |
| FR-15 | independent | minor | Не назван механизм «роли БД на модуль» в одном процессе и маршрутизации единого origin | принято | (а) Стандарт — роль БД на runtime-роль; внутри `api` — отдельные пулы или `SET LOCAL ROLE`, с учётом бюджета соединений; (б) Worker-маршрут или Pages Functions — проверка в SP-11 и SP-04 вместе с cookie `__Host-` → Stage 5: `05-system-architecture.md`, `10-infrastructure-devops.md` |

### 10.13. Независимая проверка Stage 4, раунд 2 (R2, 6) — ревизия 2

Источник — `stage4/independent-review-final-r2.md`. Вердикт: approved, blocker'ов нет; FR-1 и FR-3 закрыты по существу, FR-2 — частично. Major R2-1 закрыт правкой решений, а не принят как риск. Minor R2-2, R2-3, R2-4, R2-6 исправлены сразу: это правки текста в местах, которые авторы Stage 5 берут как источник истины. R2-5 требует подтверждения ролей и назначен документам Stage 5.

| ID | От кого | Severity | Суть | Решение | Обоснование и где исправлено |
|---|---|---|---|---|---|
| R2-1 | independent | major | По правилам пригодности и независимости IXP LAN и rDNS городского уровня непроверяемы (n = 0) и должны выпасть из каскада — это противоречит шагу 1, D-22 и таблице E2. E1 загрязнён remote peering (≈ 40% участников крупнейших IXP `[S]`). `k_m` не лечит бимодальную ошибку. Правильность и CI считаются на выборке подбора `k_m`. Позиция probe — geo-IP. Поведение при n < 100 в проде не определено | принято | Сделано всё по п. 1–7 рецензента, с тремя уточнениями по первоисточникам (раздел «Метод», п. 7):<br>(а) **E5** — проверка согласованности по RTT как проверка **грубых ошибок**. Порог попадания τ_hit стартово ≈ 1 мс, а не 2 мс: он калибруется по E3, потолок 2 мс. Одиночный порог RTT пропускает удалённых участников как локальных (40% при 10 мс, 18% при 1 мс `[S]`). Поэтому E5 проверяет расстояние, а не статус remote peering;<br>(б) **радиус шага IXP LAN — физическая граница по RTT** (max(площадки; 100 км × RTT_min + неопределённость probe)), а не 25 км «по площадкам». Удалённый участник рядом с городом IXP ею покрыт; `k_m` к шагу не применяется;<br>(в) **позиции probe** проверяются по ориентирам с известной позицией, а не пингом других probes: у probes нет IP и ID в API `[V]`.<br>Кроме того:<br>• E1 — только локальные участники;<br>• классификация `ixp_member_locality` в проде (30 дней, раз в месяц; `remote` / `undetermined` → шаг 1 неприменим);<br>• две проверки — радиуса ≥ 90% и грубых ошибок ≥ 95% (не определено ≤ 25%) — на пару (`method`, `hop_class`);<br>• `k_m` ∈ [max(1; 2 · `r_ref`/`radius_raw`); 3] только на `fit`; правильность, G0-5 и CI — на групповом hold-out;<br>• отключение правил rDNS с грубыми промахами;<br>• стратификация и отчёт о покрытии;<br>• при n < 100: окно 90 дней и целевые ping'и (≈ 300–600 тестов в месяц, < 0,3%); пара рисуется только при n ≥ 100 за ≤ 90 дней — это и критерий выхода 1b;<br>• под-бакет системных тестов ≤ 5% ёмкости;<br>• трудоёмкость ≈ 0,5 ИМ из резерва.<br>→ §2.6, §3.1, §3.2, §5.5, §5.6, §5.7, §6.1, §6.3, §7.1, §7.3, §7.7; D-11, D-21, D-22, D-30; условия №7, №25, №27, №28; 11.2 №22, №25, №28–30; риск №4.<br>**Ревизия 3:** эта методика с поправками R3-1…R3-5 исполняется в Phase 1.5 «Геокалибровка» (gate G1.5-geo). В MVP — физический профиль (раздел 10.14) |
| R2-2 | independent | minor | Понижение M для hop'ов LAN IXP вне allowlist невыполнимо без PeeringDB (или нарушает тест невмешательства); ASN IXP попадает в измеренный AS-путь как ложный транзит | принято | Правило заменено эвристикой на публичных данных «неподтверждённая AS hop'а»: не смежна в `as_adjacency` с соседями и встречается один раз → пониженный M, исключение из AS-выравнивания, флаг `UNCONFIRMED_HOP_AS` → §5.5, D-11, D-21, риск №7 |
| R2-3 | independent | minor | AUP регулирует и хранение; `qa_pdb` требует положительного заключения; публикация QA-агрегатов по PeeringDB не определена; реальные записи PeeringDB в фикстуре | принято | Формулировка AUP исправлена: хранение в retrieval system запрещено вне одобренных целей `[V]`. `qa_pdb` наполняется только при положительном заключении юриста или после письма. QA-агрегаты по PeeringDB до grant не публикуются. Фикстуры — синтетические → «Метод» п. 6, §2.6, §3.1, §6.1, D-13, условие №9, 11.2 №21 |
| R2-4 | independent | minor | Тело документа противоречит реестру 10.12 по FR-4, FR-10, FR-11, FR-13 | принято | Строки исправлены сразу:<br>• FR-4 — `link_geo_hint` (§3.1, D-30);<br>• FR-10 — ≈ 10⁷ строк `measurement_hop` (§3.1);<br>• FR-11 — 8 ч / 24 ч (§3.1, §3.4), «сбор истории без интерфейса» (§7.5), явный запас бюджета (§8.1);<br>• FR-13 — `DATA_REBUILDING` и `/readyz` по БД (§3.1, §4.2, D-26).<br>Приоритет реестра 10.12 над текстом разделов — в README Stage 5 |
| R2-5 | independent | minor | C-07′ отменяет единогласное C-07 без записанного согласия routing и infra; цена — потеря разметки и коррекции IP→AS для IXP вне allowlist | принято | Решение C-07′ сохраняется: оно следует синтезу C-02. Согласие routing и infra или их особое мнение записывается в `08-network-routing-engine.md` и в документе об источниках данных Stage 5 — от имени ролей этого не сделать. Цена отчитывается в SP-05: доля IXP-hop'ов вне allowlist (11.2 №24, внутренний агрегат) и доля hop'ов с `UNCONFIRMED_HOP_AS` (публичные данные) |
| R2-6 | independent | nit | Тест невмешательства без нормализации и без правила для реестра источников | принято | Нормализация `snap_id`, `measurement_id` и временных меток; отдельное правило сравнения для `/v1/sources` и страницы атрибуции → §2.6 |

### 10.14. Независимая проверка Stage 4, раунд 3 (R3, 8) — ревизия 3

Источник — `stage4/independent-review-final-r3.md`. Вердикт: approved, blocker'ов нет; R2-1 закрыт частично, его остаток R2-1(д) — это R3-1.

**Как закрыты major.** Обе major закрыты правкой решений, а не приняты как риск. По ТЗ §12 п. 3 «не усложнять MVP» до добавления новых механизмов они сравнивались с более простым консервативным вариантом (раздел «Ревизия 3»). Выбран **физический профиль геопроекции MVP**: в нём каждый диск верен по физике. Тонкая калибровка вынесена в пакет **Phase 1.5 «Геокалибровка»**, у которого есть место в плане (§7.6), в бюджете (§7.7, §8.1) и свой gate G1.5-geo.

**Minor и nit.**
- R3-3…R3-6 и R3-8 исправлены в тексте сразу. Рецензент допускал перенос в Stage 5, но при правке §5.6 это дешевле, а тело документа не расходится с реестром (урок R2-4).
- R3-7 закрыт в части MVP. Профиль системной политики целей детализируется в Stage 5.

| ID | От кого | Severity | Суть | Решение | Обоснование и где исправлено |
|---|---|---|---|---|---|
| R3-1 | independent | major | «Проверенная» позиция probe не доказывает город:<br>• ориентиры на других континентах ловят только ошибки масштаба региона или континента, при этом в формулы входит 50 км;<br>• город может вручную задать владелец `[V]`;<br>• согласованность ≤ 5 мс ≈ 500 км;<br>• ориентиры на других континентах есть только в E3 (`[U]`, SP-01), поэтому запасной путь §6.3 «без E3» не работает;<br>• проверка привязана к кортежу метаданных, а не к probe | **частично** | **Дефект принят целиком. Лечение проще рекомендованного.**<br>**В MVP** диск рисуется только от probe-якоря:<br>• системный тег облачного региона Globalping `[V]` (рекомендация п. 3) + ASN провайдера по нашей RIB + согласованность заявленного города;<br>• позиция — метро региона, U_anchor = 100 км (AWS `[V]`);<br>• остальные probes — «заявленная позиция», основанием диска не служат.<br>Это и есть «положительное доказательство города» из п. 1 — без ориентиров и системных тестов. MVP больше не зависит от E3 (п. 4, §6.3 исправлен). 11.2 №22 дополнен ручной правкой (п. 5).<br>**Для калиброванного профиля Phase 1.5** приняты U_probe по constraint-based geolocation (п. 1) и правило кортежа (п. 6).<br>**Парк ориентиров (п. 2) в MVP не принят:** физическому профилю он не нужен. В Phase 1.5 это запасной путь по условию №29 (≈ $50–100 в месяц, строка §8.1). В этом причина «частично».<br>→ §5.6 (профиль MVP, п. 6), §5.7, §6.1, §6.3, §7.1 (SP-05, G0-5), §7.3, §7.6, §7.7, §8.1; D-19…D-22, D-30; условие №29; 11.2 №22, №31, №32 |
| R3-2 | independent | major | Проверка грубых ошибок засчитывает E2/E4 до 500 км, а рисует диск `r_gross` ≈ 150 км. Правила rDNS вне эталона применяются без проверки. Hold-out не группируется по правилу. Эталон rDNS есть только там, где есть проверенные DC-probes | принято | **В MVP закрыто строже, чем предложено:** основания `gross_floor` и позиции по rDNS в MVP нет вовсе, rDNS показывается сырым PTR.<br>**Рекомендации п. 1–4 приняты как правила калиброванного профиля Phase 1.5:**<br>• попадание E2/E4 — при расстоянии ≤ `r_gross` + `r_ref` ≈ 300 км; 500 км — только метрика отчёта;<br>• допуск правила rDNS после m ≈ 5–10 определённых исходов;<br>• hold-out группами по правилу;<br>• область валидности;<br>• пороги — в 11.2 №25.<br>→ §5.6 (шаг 3, область валидности, п. 2–3), §5.7, D-21, D-22, D-30, 11.2 №25 |
| R3-3 | independent | minor | Промах E5 не доказывает расстояние: RTT — только верхняя граница. Ограничение «не определено ≤ 25%» может отключить IXP LAN по методике | принято | **Для калиброванного профиля:**<br>• промах — только при ≥ 2 probes из разных AS;<br>• доказанные и подозреваемые промахи отчитываются раздельно, порог — по доказанным;<br>• для `ixp_lan_ixf` условие допуска — позиции probe и E2/E4, E5 — мониторинг.<br>В MVP вопрос не возникает: E5 и шаг IXP LAN не используются.<br>→ §5.6 (E5, пороги, правило независимости), D-22 |
| R3-4 | independent | minor | `r_ref` E1 после фильтра локальности занижен: ≈ 150 км, а не 25–50 км | принято | Выбран вариант 1 рецензента: `r_ref` E1 = max(метро; 100 км × RTT_min + U_probe). Эталон не сокращается, а честно сужает круг проверяемых радиусов (≥ 2 · `r_ref`) → §5.6 (таблица эталонов), D-22 |
| R3-5 | independent | minor | Формулы радиуса шагов 1 и 2 неполны | принято | Шаг 1: max(площадки; d(probe, ближайшая площадка) + 100 км × RTT_min + U_probe). Шаг 2: 100 км × RTT_min + U_probe. В MVP диск центрирован на probe (100 км × RTT_min + U_anchor), поэтому слагаемое «probe → площадка» не нужно → §5.6, D-22 |
| R3-6 | independent | minor | `UNCONFIRMED_HOP_AS` даёт ложные срабатывания на легитимных AS, включая origin AS цели; «один раз» не определено | принято | Сделано по рекомендации:<br>• AS(A) и origin AS цели не помечаются;<br>• исключение из выравнивания — только по шаблону A–X–B (A и B смежны или совпадают), иначе — только пониженный M;<br>• «один раз» — один непрерывный отрезок в один hop.<br>Правило влияет на MVP (сравнение измеренного и логического путей в 1b), поэтому исправлено сразу → §5.5, D-11 |
| R3-7 | independent | minor | Системные тесты геолокации не описаны относительно TargetPolicy и письма Globalping | принято | **В MVP системных тестов нет** (профиль MVP, п. 8).<br>**В Phase 1.5** под-бакет включается только с профилем системной политики целей:<br>• цели — наблюдавшиеся адреса и собственные ориентиры;<br>• opt-out;<br>• лимиты на цель — как у пользователей;<br>• audit с ID задачи;<br>• исключение из ворот «цель в RIB» для LAN IXP из allowlist;<br>• владелец — security (SP-09).<br>**В письмо Globalping (G0-2) уже сейчас** входят пункты о системных измерениях и их объёме и о метаданных probes как основании позиции.<br>→ §5.5, §6.3, D-11; Stage 5: `11-security.md`, `07-api-design.md` |
| R3-8 | independent | nit | Хвосты согласованности: в каталоге нет `DATA_REBUILDING` и кода для hop'а без позиции; строка IR-4 говорит `projection`; в 11.2 №22 нет ручной правки | принято | Исправлено сразу:<br>• §4.4 — `DATA_REBUILDING`, `GEO_PROBE_POSITION_UNVERIFIED`, `GEO_METHOD_NOT_VALIDATED`;<br>• строка IR-4 — `link_geo_hint`;<br>• 11.2 №22.<br>→ §4.4, 10.1, 11.2 |

### 10.15. Замечания Stage 5 (S5) — ревизия 4

Источник — `15-risks-and-limitations.md` §7 (73 замечания, сводная классификация) и §8 (IR15-1…IR15-8), `stage5/stage5-writer-issues.json` (157 записей с дублями), разделы «Замечания к утверждённым решениям» документов 00–16. **Номера S5-01…S5-73 совпадают с номерами 15 §7:** там они ошибочно названы D-01…D-73 (коллизия с реестром решений), D-07 из 15 §7 = S5-07. S5-74…S5-76 — замечания авторов, не вошедшие в 15 §7. IR15-x сохраняют номера.

**Как закрыто.** Каждое замечание класса «решение», каждое major и IR15-1…IR15-8 решены сейчас; Phase 0 получает только проверку фактов `[U]` с решением по умолчанию и веткой (условия №36–40). Принцип ТЗ §12 п. 3: из двух вариантов выбран более простой, если он честен и не нарушает лицензий и безопасности. Новых компонентов в MVP нет; один компонент убран (`rpki-rp` из `10-infrastructure-devops.md`). Замечания классов «документация» и «факт» закрыты правкой ADF или назначены документу-владельцу.

**Итог:** 84 позиции — принято 57, частично 4, уточнение 3, документация 19, закрыто 1, отклонено 0. Major: S5-01, S5-14, S5-30, S5-31 (major в 10), S5-38, S5-47…S5-50, S5-66, S5-68, S5-74, IR15-1, IR15-2 — все закрыты решениями.

| ID | Источник | Класс, severity | Суть | Решение | Обоснование, где исправлено, документ-владелец |
|---|---|---|---|---|---|
| S5-01 | 08 §20 п. 3; 00 З-00-11 | решение, major | Сравнение «по городу» для `measured` в 1b не на чем строить после R3 | принято | Элементы гранулярности «город» — только с явным основанием: метро probe-якоря; город площадки **одноплощадочного** IXP из IX-F с подписью «город IXP, не позиция роутера» (у многоплощадочного — только сам IXP); город точки B по DB-IP с подписью «по geo-IP». Город hop'а по DB-IP, rDNS или заявленной позиции probe — никогда (контрактный тест) → §5.8, D-22; 08 §11.1, 07, 09, 12 |
| S5-02 | 08 §20 п. 1 | решение, minor | Нет стартового B для S3 и S4 | частично | S3 — 0,90 (путь X наблюдался у X); S4 — 0,85 (общий хвост — наблюдаемый суффикс, как S1). Предложение 08 (0,90 для обоих) уточнено для S4; итог ограничивает потолок → §5.4, D-21; 08 |
| S5-03 | 08 §20 п. 2 | решение, minor | Фактор G немонотонен | принято | G — только в confidence узла `geo_projection`, в c_e элемента для `score` маршрута не входит; веса без G: w_B 0,41, w_F 0,18, w_A 0,23, w_M 0,18 `[E]` → §5.7, D-21; 08 §10.4, 09, 07 |
| S5-04 | 08 §20 п. 4; 00 З-00-11 | документация, minor | Условие кабельных кандидатов отстало от R3 | уточнение | Кабельные кандидаты — только после G1.5-geo; top-1 ≥ 60–70% — на эталоне Phase 1.5 (hold-out) → §5.2, §5.6, §7.6, условие №7; 08 §9.5, 12, 03, 00 |
| S5-05 | 08 §20 п. 5 | решение, minor | Граничные случаи `UNCONFIRMED_HOP_AS` | принято | Без hop'а с известной AS с одной стороны правило не применяется; соседство и непрерывность — по ответившим hop'ам с известной AS, `*` отрезок не разрывают → §5.5, D-11; 08 §8.5 (владелец), 07 |
| S5-06 | 08 §20 п. 6 | решение, minor | Нет `reason_code` для RTT_lb без позиции и пустого S0–S4 | принято | Новые коды `ENDPOINT_NOT_POSITIONED`, `NO_VANTAGE_FOR_SUBSTITUTION` → §4.4, §5.4; 07, 08 |
| S5-07 | 08 §20 п. 7 | решение, minor | T½ = 6 ч даёт «пилу» уровня | принято | T½ для RIB-вида и `as_adjacency` — 24 ч `[E]`; калибровка — Phase 2 → §5.7, D-21; 08 §10.1, 16 |
| S5-08 | 08 §20 п. 8; 06 §21 №1 | решение, minor | `asns int[]` против ASN ≥ 2³¹ | принято | `int[]` сохраняется (память data-VM, S5-68): санитизация отбрасывает нераспределённые IANA ASN; все ASN ≥ 2³¹ нераспределены или private `[V]`; валидация публикации — 0 ASN ≥ 2³¹; `bigint[]` — условие №39 → D-12, D-26; 06, 08 |
| S5-09 | 08 §20 п. 10 | документация, minor | 07 сужает `UNCONFIRMED_HOP_AS` до A–X–B | документация | Действуют §5.5 (R3-6) и 08 §8.5. Владелец правки — 07 §9.4, §9.6 |
| S5-10 | 08 §20 п. 11 | документация, minor | `hop_class = dc_cloud` в примере 07 | документация | В MVP `hop_class` ∈ {`ixp_lan`, `access`, `backbone`}, на диски не влияет; `dc_cloud` — Phase 1.5 (E3). Владелец — 07 §9.4 |
| S5-11 | 08 §20 п. 12 | документация, minor | `vantage_point.method = "mtr"` | документация | `method` — селектор подбора 08 §3.5 или S-метод; тип измерения — отдельное поле. Владелец — 07 §9.4 |
| S5-12 | 08 §21 п. 8 | решение, minor | `TIME_WINDOW_MISMATCH` частый для пары «логический ↔ измеренный» | принято | Одинаковые `kind` — 6 ч; смешанная пара — 16 ч `[E]`; калибровка — SP-08 → §5.8; 08 §11.5, 07 |
| S5-13 | 08 §18 | решение, minor | Порог эскалации M3 > 10% | принято | Вход продуктового решения G0-9, а не условие gate: M3 > 10% `[E]` → эскалация grant PeeringDB на контрольной точке №1 → §7.1, условие №9; 08 §18, 14, 15 |
| S5-14 | 03 З-1; 00 З-00-9; IR15-2 | решение, major (поднято 15) | У G0-1 нет срока; письма недели 1 | принято | G0-1a (оператор, юрисдикция) — до старта Phase 0, не позднее недели 1; G0-1b (рынок РФ, монетизация) — неделя 8. Без оператора письма уходят с пометкой «оператор будет подтверждён», grant публикационно действителен после совпадения `operator`. G0-1 — условие публичного `measured`; G0-1b нет к старту 1b → «BGP-атлас» с `measured` по инвайтам → §7.1, §7.3, D-19; 12 §5.4, 03, 15, 00 |
| S5-15 | 03 З-3; 06 §21 №10 | решение, minor | `display_scope` — одно значение или множество | принято | Множество классов ⊆ {`per_object`, `aggregate`, `bulk`} либо `none` / `internal`; вложенности нет → §3.5, D-08, D-29; 06, 11, 03 |
| S5-16 | 03 З-4 | факт, minor | BGPKIT Broker не в реестре | принято | Строка §6.1: инструмент-индекс, `license_profile` «метаданные», условия `[U]` — SP-01, запасной путь — self-host (11.2 №37) → §6.1, §6.3, D-12; 03, 15 |
| S5-17 | 03 З-2 | документация, minor | G0-9: «PeeringDB остаётся в `qa_pdb`» против R2-3 | документация | §7.1 исправлен: «в `qa_pdb`, только если наполнение разрешено, иначе не хранится». Владелец — 12 §5.4, 03 |
| S5-18 | 03 З-7 | решение, minor | Нет ветки «Protomaps не подтверждает условия» | принято | Собственная квартальная сборка basemap из OSM на эфемерной VM ≈ $5–20 `[E]`; G0-4 письмом не блокируется → D-08, условие №37; 03, 09, 10 |
| S5-19 | 03 З-8 | решение, minor | Источник сырого PTR | принято | `hops[].resolvedHostname` из результата Globalping `[V]`; своих DNS-запросов `worker-measure` нет → §5.6 п. 4, D-22; 07, 08 |
| S5-20 | 03 З-9; 11 Z-3, Z-8; 00 З-00-10 | решение, minor | Письмо Globalping: хранение, атрибуция, аккаунт staging, R&D SP-05 | принято | Пункты (г)–(ж) письма G0-2; копия ToS с датой и хешем — SP-01 → §6.3; 03, 11, 12 |
| S5-21 | 03 З-10 | документация, minor | В таблице писем нет RIR и bgp.tools | документация | Строки §6.3 добавлены. Владелец — 03 §11, 12 §5.3 |
| S5-22 | 03 З-5 | документация, minor | Статус CC-баз IP2Location LITE | документация | §6.1: исключены, как IPinfo Lite. Владелец — 14, 03 |
| S5-23 | 03 З-6 | факт | RouteViews — BY | документация | 11.2 №4 и §6.1: текст BY `[V]`, `share_alike = false`. Владелец — 15 §5.1, 03 |
| S5-24 | 04 §11 п. 1; 00 З-00-14 | документация, minor | Условие №15 неточно | уточнение | pytricia — из sdist; glibc ≥ 2.38; 3.13 — только при сбое в SP-11 → §1, D-03, условие №15; 04, 05, 10, 14 |
| S5-25 | 04 §11 п. 2; 05 §13 №8 | решение, minor | Триггер нативного ingest против G0-10 | принято | Порядок №18 → №6 → нативный сервис (условие №30); триггеры backend §3.6 отменены → §1, §2.1; 04, 05, 14, 16 |
| S5-26 | 04 §11 п. 3 | решение, minor | `btree_gist` для EXCLUDE | принято | В образе PG; только `bigint`/`int` и диапазоны; интервальные таблицы — по `prefix_id bigint` → §1, §3.1, D-06; 06, 04, 14 |
| S5-27 | 04 §11 п. 4 | решение, minor | PostGIS и GEOS вне реестра лицензий | принято | + PostGIS (GPL-2.0-or-later), GEOS (LGPL-2.1), PROJ (MIT); образ PG приватный; публичный образ или on-prem — ADR → D-03, D-25; 04, 10, 11, 14 |
| S5-28 | 04 §11 п. 5 | решение, minor | Нет условий пересмотра отклонённых технологий и триггера брокера | принято | Условия 04 §3.6, 4.6, 5.7, 6.6, 7.6 утверждены как уточнение Stage 5; брокер — условие №31 → 11.1; 04, 14 |
| S5-29 | 04; 01 | документация, minor | «161 возражение» в 01 | документация | 169 (157 / 12 / 0); замечания Stage 5 — отдельно в 10.15. Владелец — оркестратор (01) |
| S5-30 | 05 §13 №2; 00 З-00-2; 10 №10 | решение, major | `s-maxage` отключает SWR и stale-if-error `[V]` | принято | CDN-TTL — только `Cloudflare-CDN-Cache-Control` (`max-age`, SWR 60, `stale-if-error` ≤ 4 ч); браузеру — `public, max-age=0` + ETag; без `s-maxage` и Always Online; Cache Rules; поведение при недоступном origin — §8.2; проверка — SP-04 (11.2 №34) → §2.6, §4.1, §4.2, §8.2, D-05; 07 §6, 10, 16, 05, 09 |
| S5-31 | 05 §13 №1; 10 №2; 00 З-00-3; 11 Z-12 | решение, minor (в 10 — major) | Egress: вызовы `api`, RPKI RP, `cloudflared`, pgBackRest | принято | Прямого выхода нет ни у кого; HTTP(S) — Squid с allowlist на роль; не-HTTP исключения — `cloudflared`, pgBackRest. Роли `rpki-rp` нет: VRP — суточный архив RIPE NCC `[V]` через egress-proxy; ветка — RP только RRDP через proxy (условие №36) → §1, §2.1, §2.3, §2.5, §6.1, §8.3, D-01, D-02, D-13; 05, 10, 11, 14, 03, 06 |
| S5-32 | 05 §13 №3 | решение, minor | Манифест двумя способами | частично | Канонический — `current.json` в R2 (SPA читает его, карта работает без origin); `/v1/map/layers` — та же запись в конверте API. Отличие от 05: без клиентского переключения и нагрузки на origin → §2.4, §2.5, §4.2, D-08; 09, 10, 07, 05, 16 |
| S5-33 | 05 §13 №4 | решение, minor | Состав версии данных | принято | `meta.dataset_version` = `release_id` выпуска `data_release` (`rib_version`, `graph_version`, `source_versions`); справочники закрепляются в ближайшем выпуске; граф перезагружается только при смене `graph_version` → §2.4, §3.2, D-07, D-26; 06, 07, 08, 05 |
| S5-34 | 05 §13 №6 | документация, minor | Интервалы во владении BC3 и BC7 | документация | §2.2: интервалы — BC3; BC7 — `watchlist`, `path_epoch`, дифф. Владелец — 06, 05 |
| S5-35 | 05 §13 №5; 14 З-10 | документация, minor | «Роль БД на модуль» против FR-15(а) | документация | D-01, §2.2, §8.3 приведены к FR-15(а). Владелец — 14, 05, 11 |
| S5-36 | 05 §13 №7, №9 | решение, minor | Очереди `compute`, `default`; read-only | принято | Обе — `worker-ingest`; read-only — флаг, изменяющие запросы → 503 `SERVICE_READ_ONLY` → §8.2, D-04; 05, 10, 07 |
| S5-37 | 05 §13 №10 | документация, minor | BC5 (`ip_geo_dbip`) нужен в 1a | документация | §2.2 BC5 исправлен. Владелец — 06, 05 |
| S5-38 | 14 З-12; 10 №1; 00 З-00-1; 13 З-13-3; 16 №11; IR15-4 | решение, major | Цель доступности (%) не утверждена | принято | SLA в MVP нет; внутренний SLO origin API 99,0% / 30 дней `[E]` из RTO; SLI и multiwindow burn-rate алерты; 99,5% / 99,9% Stage 2 отклонены → §8.2, D-16; 10, 16, 15, 13, 14, 00, 04 |
| S5-39 | 14 З-7 | документация, minor | Три оценки системных тестов | документация | §6.3: письмо называет потолок ≈ 12,6 тыс.; 11.2 №30. Владелец — 03, 11, 16 |
| S5-40 | 14 З-1…З-3, З-5, З-6 | документация, minor | Тело ADF отстало от R3 | документация | Синхронизировано: §2.2 BC5, §2.4 п. 3.3, 10.2 ROUTING-10, «Ревизия 1» FR-2, §11.3 риск 8. Владелец — ADF (сделано) |
| S5-41 | 14 З-4 | документация, minor | IR-12: «7–8,5 мес.» | документация | 10.1 IR-12 исправлен. Владелец — ADF (сделано); 12, 00 сверяют |
| S5-42 | 14 З-8 | документация, minor | D-20 упоминает эталон SP-05 | документация | D-20 и §7.7 исправлены. Владелец — ADF (сделано); 12 |
| S5-43 | 14 З-13, З-14 | решение, minor | Нет условий пересмотра D-16, D-18, D-23; Dagster и Temporal | принято | Условия №32–35 → 11.1; 14, 04 |
| S5-44 | 14 §7 п. 6 | закрыто | R2-5: позиции routing и infra | закрыто | Записаны в 08 §18 и 03 §14 |
| S5-45 | 14 З-9 | документация, nit | Сводка §9: D-18 → C-07 | документация | Сводка исправлена (D-08, D-18 → C-07′). Владелец — 07, 14 |
| S5-46 | 14 З-11 | документация, info | Протокол DL отстал | документация | DL — исторический протокол; итоги — ADF и 14 §4. Владелец — README |
| S5-47 | 07 §16 №1; 00 З-00-5 | решение, major | Спецификацию по `route_id` негде взять | частично | `route_id` обратим, хранилища нет: `r1.<base64url(spec)>.<release_id>`, `m.<measurement_id>.<result_index>`; удалённый выпуск → пересчёт и `meta.superseded_route_id`. Отличие от 07: без таблицы `route_spec` → §4.2, D-18; 07, 06, 08, 09 |
| S5-48 | 07 §16 №2; 00 З-00-5 | решение, major | Нет статуса «не запрошено» / «анонимам недоступно» | принято | `GET /v1/routes` одинаков для всех: `measured` — `ready` (курируемые цели) или `unavailable(MEASUREMENT_NOT_REQUESTED)` + `links.measure`; «анонимам» — решение клиента; личные — `GET /v1/measurements/{id}` → §4.2, §4.4, D-18; 07, 09, 11 |
| S5-49 | 07 §16 №3; 00 З-00-5 | решение, major | Потолок B/C против CDN | принято | Карточки B/C — `private, max-age=60` + ETag, лимит на origin; счёт на edge-Worker отклонён → §4.1, §4.2, D-05, D-29; 07, 11, 16 |
| S5-50 | 07 §16 №4; IR15-3 | решение, major | ETag не инвалидируется при отзыве | принято | `policy_epoch` (BC1 `license_policy_state`) — в ETag, `meta`, ключе L1; в `route_id` не входит → §3.2, §3.5, §4.1, D-05, D-29; 07, 06, 05 |
| S5-51 | 07 §16 №5 | решение, minor | «Snapshot иммутабелен» против отзыва | принято | Иммутабельно содержимое; политика при каждом чтении; CDN 3600 с + purge по `artifact_lineage` → §4.1; 07, 06 |
| S5-52 | 07 §16 №6 | решение, minor | `/auth/*`, `/readyz`, `/health/data` вне `/v1` | принято | Маршрутизация на origin — `/v1/*`, `/auth/*`, `/readyz`, `/health/data` → §4.1 п. 10; 10, 07 |
| S5-53 | 07 §16 №7; 11 Z-2 | решение, minor | Код сбоя DNS; транспортные коды; 429 или 403 | принято | `ENDPOINT_UNRESOLVABLE` (422), `TARGET_RATE_LIMITED` (429 + `Retry-After`); sweep — 403; транспортные коды — отдельный словарь → §4.1 п. 4, §4.4, §5.5; 07, 11 |
| S5-54 | 07 §16 №8 | решение, minor | `Idempotency-Key` на читающем POST | принято | Только на создающих POST → §4.1 п. 7; 07 |
| S5-55 | 07 §16 №9 | решение, minor | Где выбирается адрес B для prefix/ASN | принято | `resolve?purpose=measured`; POST перепроверяет → §4.2, §5.3, D-27; 07, 11 |
| S5-56 | 07 §16 №10 | решение, minor | `rejected` синхронный или асинхронный | принято | При приёме — Problem без ресурса; `rejected` — после приёма → §4.3; 07, 09 |
| S5-57 | 07 §16 (FR-12); 11 Z-11 | решение, minor | Видимость snapshot с `measured`, кеш, квота, «мои измерения» | принято | Вошедшим — все; анонимам — курируемые цели; кеш-попадание не тратит MC, но считается в уникальных целях; `GET /v1/me/measurements` → §4.2, §5.5, §7.3; 07, 11, 12, 09 |
| S5-58 | 07 §16 №11 | документация, minor | Wire-значения из 08 не утверждены | документация | Перечни задаёт 08 (уточнение Stage 5); 07 ссылается и снимает `[U]`. Владелец — 08 → 07 |
| S5-59 | 07 (U-05) | факт, minor | `%2F` в пути | уточнение | `GET /v1/prefixes/{network}/{length}` — без `%2F`; U-05 снят → §4.2; 07, 15 |
| S5-60 | 06 §21 №2 | решение, minor | `prefix_origin.valid` | принято | `tstzrange`; `as_adjacency` — `daterange` → §3.1; 06 |
| S5-61 | 06 §21 №3 | решение, minor | Ключ `hop_geo` без `result_index` | принято | (`measurement_id`, `result_index`, `hop_idx`) → §3.1, §3.2, §3.3; 06, 07 |
| S5-62 | 06 §21 №4; 10 №4; 11 Z-1 | решение, minor | `current_rib_version` после краха; «цель в RIB» при `DATA_REBUILDING` | принято | UNLOGGED-singleton рядом с RIB-видом; сверка реестра `rib_version` при старте; TargetPolicy и IP→AS — по logged `prefix_origin`, > 24 ч — fail-closed (503 `DATA_REBUILDING`) → §3.1, §5.5, D-10, D-26; 06, 05, 10, 11 |
| S5-63 | 06 §21 №5–№7 | решение, minor | `path_epoch`, `rpki_vrp`, `cloud_region_metro` | принято | `path_epoch` хранит путь; сущности `rpki_vrp`, `ip_geo_dbip`, `cloud_region_metro` → §2.2, §3.2, §3.4; 06 |
| S5-64 | 06 §21 №8 | решение, minor | Направление prod → QA | принято | `SELECT` роли `ns_qa` на перечисленные prod-таблицы; обратного потока нет — проще файловой передачи → §2.2, §3.1; 06, 11 |
| S5-65 | 06 §21 №9 | решение, minor | Ротация бэкапов с `qa_pdb` и отозванными источниками | принято | Бэкапы — 14 дней `[E]`; после restore удаление повторяется; юрист против — `qa_pdb` вне prod-кластера → §3.5, §8.1; 10, 06, 11, 15 |
| S5-66 | 09 18.1; 00 З-00-5 | решение, major | У концов логической дуги нет `pos` | принято | IP — город DB-IP; prefix — при одном городе; ASN — нет; дуга — только при `pos` обоих концов → §5.3, D-27, D-30; 07, 08, 09 |
| S5-67 | 09 18.2–18.7 | решение, minor | S4 под Speculative; URL; единица лимита; 180 ⊂ 700/800 КБ; радиус узла; паттерны | принято | Свёрнутая строка; схема URL 09; лимит по линиям; 180 КБ входят; диск по `radius_km`; паттерны — SP-10 → §5.7, §8.4, D-09, D-24, D-30; 09, 07, 16, 12 |
| S5-68 | 16 №9; 00 З-00-4 | решение, major | Память data-VM; G0-10 не проверяет окно сборки | принято | G0-10: p95 БД-части ≤ 50 мс в окне сборки; `ANALYZE`; RAM — SP-11; ветка — data-VM 32 ГБ (условие №38) → §7.1, D-26; 16, 10, 06, 12 |
| S5-69 | 16 №1–8, №10; 00 З-00-7; 11 Z-9 | решение, minor | Неточные бюджеты и формулировки | принято | Граф — rustworkx или CSR; 0,3 млн — верхняя граница; 200 RPS на origin; бюджеты 16 §3.1; `ANALYZE`; пороги пула, второго узла, Martin `[E]`; Worker > $30 — сигнал плана Б → §1, §8.4, D-05, D-07, D-24, D-26; 14, 16, 05, 06, 08, 10 |
| S5-70 | 10 №3, №5–№9, №11; 11 Z-5 | решение, minor | repo2, rolling deploy, субпроцессоры, pgBackRest, прерванная сборка, Healthchecks, overlay | частично | Всё принято, кроме overlay: вместо Tailscale — SSH через Cloudflare Access по существующему Tunnel (нет нового субподрядчика и входящих портов), Tailscale — ветка №40 → §1, §2.3, §8.1, §8.3, D-15, D-25; 10, 11, 05, 16 |
| S5-71 | 12 §14 №1–№7; 00 З-00-8 | решение, minor | Запас Phase 0; ставки ролей; «заморозка 1a»; SP-05 до G0-2; сроки gate'ов | принято | «Запас Phase 0» ≈ 1,8–2,8 ИМ; geospatial — архитектор в Phase 0, 0,5 FTE в 1.5; архитектор в 1a/1b — внутри backend/data; дизайнер 0,25 в 1b; заморозка — середина 1a; SP-05 — внутренние R&D; сроки gate'ов в §7.1 → §7.1, §7.2, §7.6, §7.7, D-19, D-20; 12, 00, 13, 15 |
| S5-72 | 13 З-13-1…З-13-7, В-13-2, разд. 6.3; 00 З-00-12 | решение, minor | MAU-потолок; SLA Enterprise; подписка; пожертвования; срок платных функций; ставка ИМ | принято | Потолок на MAU — при MAU ≥ ≈ 3 тыс.; SLA, подписка и лимиты платных планов — ADR до гейта (Phase 3); пожертвования — после юриста; срок — условие G0-1b; ставка ИМ — допущение 8–12 тыс. USD `[E]` → §6.2, §7.4, §7.6, §7.7, §8.1, D-14, D-20; 13, 12, 00, 06, 07, 11 |
| S5-73 | 02 З-1, З-5 | решение, minor | Нет порогов продуктовых метрик; выборка G0-8 | принято | Окно 14 дней; пороги 02 §12 — ориентиры, утверждаются в середине 1a; G0-8 — ≥ 10 интервью с квотами → §7.1, §7.4; 02, 12 |
| S5-74 | 11 Z-4; 00 З-00-6; 06 вопрос 5 (вне 15 §7) | решение, major | Срок связи «пользователь–цель»; состав бессрочной сводки | принято | Сводка без `user_id`; связь ≤ 12 мес. `[E]`, затем обнуляется; удаление аккаунта — сразу; DPIA — SP-09 → §3.1, §3.4, §5.5, §8.3, D-31; 06, 11, 07, 15, 00 |
| S5-75 | 11 Z-6, Z-7 (вне 15 §7) | решение, minor | Ёмкость владельца безопасности; пен-тест | принято | Ёмкость — условие №26; в MVP — самооценка OWASP ASVS L1; внешний пен-тест — до Phase 3 → §7.3, D-17; 11, 12 |
| S5-76 | 11 Z-10 (вне 15 §7) | решение, minor | «Похожий на абонентский адрес», «непроверенный пользователь» | принято | Рабочие определения 11 §4.10 — база SP-09; калибровка в shadow → §5.5, D-31; 11, 07 |
| IR15-1 | 15 §8 | major | Покрытие дисками почти нулевое; метрика не покажет | принято | Решение не меняется; K5 в отчёте SP-05; при равном уровне L — probe-якорь; «путь на карте» в 1b не обещается → §5.5, §5.6, §7.1, 11.2 №32, 11.3 №8; 08, 12, 15, 09, 02, 00 |
| IR15-2 | 15 §8 | major | G0-1 блокирует публичный `measured` без срока | принято | См. S5-14 |
| IR15-3 | 15 §8 | minor | Тест отзыва через кеши | принято | Тест в CI (`policy_epoch`, ETag, `If-None-Match`, ключ L1) + учения через edge перед выходом 1a и раз в квартал → §2.6, D-29; 05, 07, 10, 11 |
| IR15-4 | 15 §8 | minor | Доступность и RTO | принято | См. S5-38 |
| IR15-5 | 15 §8 | minor | Недоступность CPX затрагивает почасовые VM | принято | Условие №16: другие x86-классы Hetzner Cloud, затем DO для staging, эфемерной VM, restore-test и DR → §1, D-15; 10, 15, 04 |
| IR15-6 | 15 §8 | minor | Единица квоты Globalping подтверждена | документация | Снять `[U]` в 16 §4.5, §12 №1; в SP-02 подтвердить, что опрос не расходует тесты. Владелец — 16 |
| IR15-7 | 15 §8 | minor | Ёмкость юриста не запланирована | принято | Договор — до старта Phase 0; G0-7 — неделя 2; очерёдность заключений; для 1b — к середине 1a → §6.3, §7.1; 12, 13, 15 |
| IR15-8 | 15 §8 | minor | SP-05 до G0-2 | принято | См. S5-20 (ж) и S5-71 п. 6; результаты — внутренние |

### 10.16. Финальный аудит Stage 6 (S6) — ревизия 4, часть 2

Источник — отчёты 11 аудиторов Stage 6 `research/stage6/audit-*.md`: замечания, требующие решения или изменения ADF. Номера S6-01…S6-43; исходный номер аудитора — в столбце «Источник». Замечания аудита, не требующие решения (документация, навигация, локальные правки документов), закрываются авторами документов и сюда не входят.

**Как закрыто.** Каждое замечание сверено с ревизией 4 (реестр 10.15): три уже закрыты ею (S6-07, S6-10, S6-32) — для них указано, что ещё не разнесено по документам. Остальные решены сейчас; Phase 0 получает только проверку фактов `[U]` с решением по умолчанию и веткой (условия №41–43, 11.2 №38–43). Принцип ТЗ §12 п. 3: из двух вариантов выбран более простой, если он честен и не нарушает лицензий и безопасности (S6-37, S6-40, S6-41, S6-43 — сокращения; S6-23 — DSAR-минимум вместо полного API). Новых компонентов в MVP нет; Hetzner Cloud заменён выделенными серверами и DigitalOcean (S6-01) — это смена площадки, а не архитектуры.

**Итог:** 43 позиции — принято 37, частично 3 (S6-23, S6-33, S6-40), закрыто 3, отклонено 0. Blocker: S6-08 (TL-01). Major: S6-01…S6-04, S6-09…S6-12, S6-17…S6-27, S6-29…S6-38 — все закрыты решениями (S6-33 — частично: другой метрикой).

| ID | Источник | Класс, severity | Суть | Решение | Обоснование, где исправлено, документ-владелец |
|---|---|---|---|---|---|
| S6-01 | IR6-01 (ir-holistic) | решение, major | Недоступна вся линейка Hetzner Cloud (CX, CAX, CPX, CCX), не только CPX | принято | Перепроверено `[V]` (Method п. 10). Prod — 2 × AX42 (64 ГБ) в одном парке, vSwitch или WireGuard; staging 24/7, restore-test (он же репетиция DR) и DR — DigitalOcean; эфемерной ingest-VM нет; app и data — всегда в одной площадке. Бюджет — S6-38. Ветка — всё на DO (№16) → §1, §2.1, §2.3, §7.1, §8.1, D-02, D-15, D-20, D-25, №16, №18, №38; 10, 00, 04, 12, 14, 15, 16, 05, 11, 13 |
| S6-02 | IR6-02 (ir-holistic) | решение, major | При G0-9 = «нет grant» и G0-6 = C слой A почти пуст; OSM отклонён без оценки | принято | Класс PMTiles `open-osm-*` (OSM `telecom=data_center` ≈ 4,9 тыс., станции высадки ≈ 62, ODbL, «неполно») — с 1a при любом исходе, ≈ 0,25–0,5 ИМ; collective database, без слияния с PeeringDB и TeleGeography; комбинированный сценарий — go/pivot на контрольной точке №1; вопрос в G0-8 → §7.1, §7.2, D-08, D-13, D-29, №43, 11.2 №41; 03, 09, 12, 15, 02, 00, 06, 14 |
| S6-03 | IR6-03 (ir-holistic) | решение, major | Эксплуатационный объём не помещается в devops 0,5 FTE | принято | Devops в 1a/1b — 1,0 FTE (0,75 + 0,25 безопасность) **и** сокращение контура: restore-test на DO = репетиция DR; полный RB-06 — до атласа, затем ежеквартально; учения RB-05…RB-07 до атласа, RB-08 до `measured`, прочие — настольный разбор; `rpki-rp`, overlay, эфемерная VM убраны → §7.2, §7.7, §8.1, D-15, D-17; 12, 10, 00, 11, 13 |
| S6-04 | IR6-04 (ir-holistic) | решение, major | KTLO и дежурства не заложены; 24/7 противоречит «SLA нет» | принято | KTLO ≈ 5% (1a), 10–15% (после атласа), 20% (после `measured`); Phase 1.5 ≈ 4–6, Phase 2 ≈ 7–10, Phase 3 ≈ 8,5–13 мес.; платные функции ≥ ≈ 20–26 мес. от T0. Дежурство — рабочие часы + best effort, автоматика вне часов; круглосуточно — только канал безопасности `measured` (≤ 12 ч `[E]`) → §7.6, §7.7, §8.2, D-16, D-20; 12, 10, 13, 00, 15 |
| S6-05 | IR6-08 (ir-holistic) | решение, minor | GitHub — не OIDC | принято | «OIDC + PKCE (Google); OAuth 2.0 + PKCE (GitHub)»: ID-токенов у GitHub нет `[V]`, PKCE с 2025-07-14 `[V]`; личность — `GET /user`, ключ — числовой `id` → §1, §4.2, §7.3, §8.3, D-17; 14, 07, 11, 00, 04 |
| S6-06 | IR6-09 (ir-holistic) | решение, minor | Выборы Stage 5 не разнесены (Squid, OpenTofu, Turf, секции) | принято | Ратифицированы: Squid; OpenTofu + cloud-init (выделенные хосты — bootstrap); `@turf/*` 7.5.1; помесячное секционирование `measurement_hop` → §1, D-15, D-25; 04, 05, 11, 14 |
| S6-07 | IR6-10 (ir-holistic) | решение, minor | Бюджет памяти app-VM конфликтует с №18 | закрыто | Закрыто S5-31 (`rpki-rp` нет, −0,75 ГБ) и S6-01 (64 ГБ, порог ≈ 48 ГБ). Не разнесено: 10 §3.2 и 16 §4.6 — один список контейнеров → §2.3, D-02, №18; 10, 16 |
| S6-08 | TL-01 (techlead) | решение, blocker | Оператор нужен в неделю 1: аккаунты, биллинг, DPA | принято | G0-1a — предусловие T0; «чек-лист дня 0» (оператор, аккаунты и биллинг на юрлицо, DPA, юрист, команда, «атлас сначала», бюджет); путь S5-14 «оператор будет подтверждён» отменён; лендинг — после G0-1a → §7.1, D-19; 12, 00, 10, 03, 15, 11 |
| S6-09 | TL-05 (techlead) | решение, major | Четыре редакции G0-10, три — G0-4 | принято | Единственный текст — ADF §7.1: G0-10 — 4 порога, стенд — prod-хосты, профиль S-burst+ingest; граф → №22, GCRA → №5. G0-4 — FPS/JS/память на перечне устройств, hit по счётчикам Worker, распределённый генератор и модель Zipf → §7.1, D-24, D-26; 12, 06, 16, 10, 04 |
| S6-10 | TL-06 (techlead) | решение, major | Решения по контракту маршрута «до 1a», а skeleton — в неделю 3 | закрыто | Закрыто 10.15: S5-02, S5-06, S5-33, S5-47, S5-58, S5-66 решены 2026-12-15, до T0. Не разнесено: сроки «до 1a» в 15 §7 и 00 З-00-5 → D-19; 15, 00, 12, 07, 08 |
| S6-11 | TL-08 (techlead) | решение, major | Ветка G0-7 неполна; зависимость G0-7 → G0-6 не показана | принято | Без сметы юриста любой публичный запуск заблокирован; закрытая бета продолжается; G0-6 — в лимите G0-7; «ветки план не меняют» — кроме G0-7 → §7.1, D-19; 12 (и `diagrams/phase0-letters-gates.mmd`), 00, 15 |
| S6-12 | TL-10 (techlead) | процесс, major | Статус ≈ 187 «уточнений Stage 5» не определён | принято | Уточнение Stage 5 действует, если не противоречит ADF (тексту, реестрам 10.12–10.16, «Ревизиям»). Ратифицированы: S6-06, UNLOGGED-указатель (S5-62), имена задач и каналов NOTIFY 05/10. Исключения: `rpki-rp` (S5-31), staging и эфемерная VM на CPX (S6-01), Tailscale как основной путь (S5-70), численный confidence в MVP (S6-41) → «Ревизия 4», ч. 2; README, 14, 05, 10 |
| S6-13 | TL-13 (techlead) | решение, minor | G0-5 не может дать «нет» | принято | G0-5 — середина 1a; порог K5 ≥ 20% `[E]` — вход объёма UX дисков 1b; ниже — UX вокруг списка hop'ов → §5.6, §7.1, D-22; 12, 08, 09 |
| S6-14 | NUM-03 (numbers) | факт, minor | Phase 3: 5–6 FTE × 6–9 мес. = 30–54, а не 30–50 | принято | Исправлено на 30–54; с KTLO и a Phase 3 — ≈ 8,5–13 мес., ≈ 43–77 ИМ → §7.6, §7.7, D-20; 00, 12, 13 |
| S6-15 | NUM-04 (numbers) | решение, minor | Два критерия `GEO_RADIUS_TOO_LARGE` | принято | См. S6-30 → §4.4; 07 |
| S6-16 | NUM-06 (numbers) | решение, minor | Лимит ASN 200/ч выше ёмкости ≈ 116/ч | принято | На ASN цели — ≤ 30% часовой ёмкости измерений (≈ 35/ч) `[E]`, масштабируется с custom limits; считаются только обращения к провайдеру; «/16 одного ASN» ≥ ≈ 1 870 ч → §5.5, D-11; 07, 11 |
| S6-17 | MODEL-03 (model) | решение, major | Анонимные POST 1a требуют CSRF-токен из `/v1/me` (1b) | принято | CSRF-токен — только при сессии; анонимные POST — `Origin`, `Content-Type`, `Sec-Fetch-Site`; `/v1/me` — 1b. `Idempotency-Key` на `POST /v1/snapshots` — необязателен (уточнение S5-54) → §4.1, D-17, D-18; 07, 09, 11 |
| S6-18 | MODEL-05 (model) | решение, major | Метрики «длина, доступность, стабильность» без wire-полей | принято | Доступность — 1b (`reached`, `dst_loss_pct`, `reached_share`); длина — Phase 1.5 (`distance_lb_km`); стабильность и `originated_at` — Phase 2; аддитивно → §5.8, D-18; 07, 08, 09, 12 |
| S6-19 | TZ-01 (mermaid-tz) | документация, major | 00 молчит о составе карты при провале G0-9 и G0-6 | принято | См. S6-02; в 00 §1 «Оговорка» и 12 §2.1 — явный состав карты MVP → §7.2; 00, 09, 12, 02 |
| S6-20 | SEC-01 (security) | решение, major | Правило «абонентские адреса» вне конвейера; требует DoH | принято | Ворота 5 TargetPolicy (только непроверенные): stub-AS по `as_adjacency` и префикс вне инфраструктурных диапазонов; без PTR (S5-19); повтор в `worker-measure` → §5.5, D-11, D-17, D-31; 11, 07, 05, 16, 06 |
| S6-21 | SEC-04 (security) | решение, major | Лимит цели стоит до кеша — DoS по цели | принято | Новый порядок ворот: кеш (8) до лимитов на цель (9); лимиты считают только обращения к провайдеру; 429 + `Retry-After` — уже S5-53 → §5.5, D-11; 11, 07, 05 |
| S6-22 | SEC-07 (security) | решение, major | У snapshot нет автора, hide и пути DSAR | принято | `author_user_id` (nullable); `POST /v1/snapshots/{snap_id}/hide` — автор (1b); snapshot с `measured` некурируемых целей — только вошедшим; удаление аккаунта удаляет snapshot'ы → §4.2, §8.3, D-06, D-18, D-31; 07, 06, 11, 09 |
| S6-23 | SEC-08 (security) | решение, major | Нет эндпоинтов DSAR и управления сессиями | частично | Самообслуживание: `sessions[]` в `/v1/me`, «выйти везде», `DELETE /v1/me`, «мои измерения», hide; экспорт и прочее — `privacy@` ≤ 30 сут. Отклонены как лишние в MVP: `/v1/me/export`, отзыв согласий отдельным API, отзыв одной сессии → §4.2, §7.3, §8.3, D-17, D-18, D-31; 07, 11, 09, 12 |
| S6-24 | SEC-10 (security) | решение, major | Путь IP клиента через Worker не определён | принято | Same-zone: `CF-Connecting-IP` = IP клиента `[V]`; Worker его не меняет; Tunnel-hostname закрыт секретным заголовком (WAF + middleware); тесты подмены в SP-04/SP-11 → §4.1, §8.3, D-15, D-17; 10, 11, 07 |
| S6-25 | PERF-04 (performance) | решение, major | Hit ratio Worker + Cache API неизмерим; пороги 90/95% | принято | Источник — Workers Analytics Engine (сэмплирование, цена `[U]`); порог 90% везде, 95% в P2 — ожидание; распределённый генератор; сравнение с кешем без Cache API (№42) → §8.4, D-08, D-16, D-24, №17, №42; 16, 10, 09, 05 |
| S6-26 | PERF-06 (performance) | решение, major | Разные определения «сборки ≤ 30 мин», нулевой запас | принято | От начала скачивания до смены указателя; порог 30, цель 25 мин; бюджет 5 + 13 (разбор и `COPY` конвейером) + 5 + 2 → §7.1, D-26, №6; 16, 06, 10 |
| S6-27 | PERF-07 (performance) | решение, major | SLO, admission, TTL и часовой бакет не согласованы | принято | SLO сквозной (p95 ≤ 2 мин, очередь ≤ 60 с); сглаживающий GCRA 350/ч, пачка ≤ 30; admission > 60 с → 503; TTL 90 с; метрика `measurement_queue_wait_seconds`; триггер №3 — доля отказов > 5% → §4.3, §5.5, §8.4, D-11, D-16, D-24, №3; 16, 07, 11, 14, 08 |
| S6-28 | PERF-09 (performance) | решение, minor | Триггер «CPU PG > 60%» ловит ingest; арифметика 40–70% | принято | 27–45%; CPU PG — только вне окон ingest или по `pg_stat_statements`; основные триггеры Valkey — p95 GCRA и пул → D-05, №5; 16, 05, 14 |
| S6-29 | GEO-01 (geospatial) | решение, major | Диск у IXP-hop'а: ADF/08 «да», 07/15 «нет» | принято | Диск `rtt_bound` от якоря — для любого hop'а, включая IXP; в городе IXP — никогда; «Цена C» п. 2 уточнена → §2.6, §5.6, D-22, D-30; 07, 08, 09, 15, 14 |
| S6-30 | GEO-02 (geospatial) | документация, major | Каталог: «RTT-граница > 300 км», алгоритм: радиус с U_anchor | принято | «Радиус (100 км × RTT_min + U_anchor) > 300 км, то есть RTT_min > 2 мс» → §4.4, выжимка §6.4; 07 |
| S6-31 | GEO-03 (geospatial) | решение, major | Контрактный тест проверяет только верхнюю границу | принято | Точное равенство радиуса формуле, центр — метро региона, RTT_min из того же MTR, золотой набор; `u_anchor_km`; CHECK в DDL → §2.6, D-06, D-22, D-30; 08, 06, 12, 05 |
| S6-32 | GEO-07 (geospatial) | решение, major | K5 не дошла до 08, 12, ADF №32, 00, 09 | закрыто | Закрыто IR15-1 (§5.6, 11.2 №32). Синхронизировано: K5 с K2/K4 — в критерии выхода 1b и во входе раннего старта «Геокалибровки». Не разнесено: 08, 12, 15, 00, 09 → §5.6, §7.3, D-22; 00, 08, 12, 15, 09 |
| S6-33 | GEO-08 (geospatial) | решение, major | Триггер №29 не вычисляется метриками | частично | Триггер — K5 по prod-запросам `measured` < 50% за первые 30 дней; «топ-30 метро» отменено. K6 не вводится: при правиле «при равном L — якорь» K5 и K6 почти совпадают → §5.6, №29, D-22; 12, 15, 08 |
| S6-34 | SKP-01 (skeptic-mvp) | решение, major | Сметы 1a/1b — ёмкость, а не работы; 1a занижена | принято | Таблица работ по ролям в 12; skeleton Phase 0 — SP-03 и SP-04; архитектор 1,0 FTE (0,5 код + 0,5 техлид, в ИМ); 1a P50/P80 ≈ 17,5 / 19,5, 1b ≈ 13 / 14,5 продуктивных ИМ; калибровка на контрольной точке №1 → §7.1, §7.7, D-20; 12, 00, 14, 13 |
| S6-35 | SKP-02 (skeptic-mvp) | решение, major | Нет отпусков и праздников в ёмкости | принято | ИМ — календарные; ёмкость = мес. × FTE × a × (1 − KTLO), a ≈ 0,88 (летом 0,85) → §7.7, D-20; 12, 00, 13, 15 |
| S6-36 | SKP-03 (skeptic-mvp) | решение, major | Резерв расписан заранее; «8–9,5 мес.» ≈ P50 | принято | P50/P80 от T0: атлас ≈ 6 / 6,5 мес., `measured` ≈ 9–9,5 / 10 мес., ≈ 50 / 55 ИМ, ≈ $0,40–0,66 млн; буфер P50→P80 вместо резерва, расход — поимённо → §7.7, D-20, №23, №24; 12, 00, 13, 15 |
| S6-37 | SKP-04 (skeptic-mvp) | решение, major | Первый публичный релиз шире ТЗ §8 и стоит на главных рисках | принято | «Атлас сначала»: публичный атлас — конец 1a, `measured` — конец 1b; SP-02, SP-05 — 1a, G0-3, G0-5 — середина 1a; подтверждение заказчика — чек-лист дня 0; при отказе прежняя последовательность, но атлас в конце 1a во всех негативных ветках → §7.1, §7.2, §7.3, §7.5, D-19; 12, 00, 14, 02, 13, 15, 11, 07, 09, 10 |
| S6-38 | SKP-05 (skeptic-mvp) | решение, major | Бюджет занижен на 20–30%; условия бесплатных тарифов нарушаются | принято | Пересчёт с S6-01: ≈ 350–470 USD/мес; Sentry Team, Healthchecks Business `[V]`; строка «Инструменты разработки и SaaS»; staging 24/7; Tailscale Personal запрещён; порог предупреждения ≈ 700; MAU-потолок — с ≈ 6 тыс.; ориентир юриста ≈ $12–50 тыс. → §8.1, D-16, D-20; 10, 00, 12, 13, 14, 15 |
| S6-39 | SKP-06 (skeptic-mvp) | решение, minor | Два критерия выхода 1b не проверить до запуска | принято | Shadow sweep 2–4 нед. → синтетические сценарии на записанных событиях; «SLO выполняется» → модель очереди SP-02 + admission + kill-switch, SLO — первые 30 дней публичного периода → §7.3, D-19; 12, 11, 00 |
| S6-40 | SKP-07 (skeptic-mvp) | решение, minor | Интервалы истории восстановимы backfill'ом | частично | `path_epoch` — Phase 2 backfill; в 1a — журнал агрегированных префиксов B. Интервалы `prefix_origin` и `as_adjacency` остаются: это logged текущее состояние MVP; S5-26, S5-60 в силе. Экономия ≈ 0,25–0,5 ИМ → §3.4, D-06; 12, 06, 05, 14 |
| S6-41 | SKP-08 (skeptic-mvp) | решение, minor | Численный confidence в MVP — ложная точность | принято | Таблица правил: база класса доказательства × флаги × потолок репрезентативности; API без `score`; числовой индекс — Phase 2 после калибровки (№41); экономия ≈ 0,25–0,5 ИМ → §5.7, D-09, D-21; 08, 09, 07, 14 |
| S6-42 | SKP-11 (skeptic-mvp) | решение, minor | В 1a нет критерия правильности ядра | принято | QA данных 0,25 FTE с 1a; критерий выхода 1a — сверка 3–5 сценариев и ≈ 50 карточек AS с независимым видом, расхождения в 15 → §7.2, §7.7, D-19; 12, 08, 15 |
| S6-43 | SKP-12 (skeptic-mvp) | решение, minor | Мелкие сокращения 1a: RU, авторежим, FF | принято | RU — после заморозки и G0-1b; авторежим — по замерам SP-04; FF-01…05, 10, 14, 16 — Phase 0; FF-06, 07, 11…13 — середина 1a; FF-08 — 1b; ≈ 0,5–1 ИМ → §7.2, D-09, D-19, D-25; 12, 09, 05 |

---

## 11. Открытые вопросы и условия пересмотра решений

### 11.1. Условия пересмотра

| # | Решение | Условие пересмотра | Как проверяется | Владелец |
|---|---|---|---|---|
| 1 | D-14 / C-02 | Оператор — НКО или исследовательский проект; либо письма RIPE NCC и PeeringDB подтверждают бесплатный сервис этого оператора; либо нужна выручка раньше | G0-1, SP-01 | Заказчик, юрист |
| 2 | D-31 / D-15 | Целевой рынок включает граждан РФ → пересмотр хостинга ПДн | G0-1 | Заказчик, security |
| 3 | D-11 / C-01 → B | Отказ в custom limits или кредитах; устойчивый пик > 350 тестов/ч дороже бюджета; требование ответственности конечных пользователей; инциденты на общем аккаунте. Измеримый сигнал (ревизия 4, ч. 2, S6-27): доля отказов admission control > 5% попыток за 7 суток при плановой нагрузке или p95 `measurement_queue_wait_seconds` > 60 с | SP-02, prod-метрики, письмо | routing, product |
| 4 | D-19 → «BGP-атлас» | Нет письменного разрешения Globalping | G0-2 | Архитектор, product |
| 5 | D-05 / C-06 → Valkey | Любой триггер SP-04 (p95 лимита > 5 мс, CPU PG > 60%, пул, origin > 500 RPS, > 1 app-хоста). Ревизия 4, ч. 2 (S6-28): CPU PG меряется только вне окон ingest или по доле запросов `api` в `pg_stat_statements` | Нагрузочный тест SP-04 во время ingest; prod-метрики | backend, performance |
| 6 | D-26 → ступени отступления | > 10 ГБ на версию, сборка > 30 мин, p95 БД-части > 50 мс. «Сборка» — от начала скачивания до смены указателя (ревизия 4, ч. 2, S6-26) | SP-03 (G0-10) | data, routing |
| 7 | D-10 / C-05 → режим геопроекции; → B | **MVP (R3):** теги облачного региона в результатах, таблица «регион → метро», контрактный тест профиля → «диски у probes-якорей + подписи IXP» или «список». **Калиброванный профиль (Phase 1.5):** проверка пар (`method`, `hop_class`) на hold-out — радиуса ≥ 90% или грубых ошибок ≥ 95% (порог попадания по R3-2), — затем доли итоговых радиусов (R1, FR-2; R2, R2-1). Для B — лицензия C-04 + G1.5-geo пройден + top-1 ≥ 60–70% на эталоне Phase 1.5 + UX (ревизия 4, S5-04) | SP-05 (G0-5); G1.5-geo, `calibration_pair` | routing, geospatial |
| 8 | C-04 → C | Нет котировки или прав к неделе 6; цена вне лимита; «только внутреннее» | G0-6 | product, infra |
| 9 | C-07′ (R1, FR-1) | `license_grant` PeeringDB → `pipeline` и классы показа в объёме grant. Оператор — НКО или исследовательский проект и юрист допускает → то же по заключению. Нет положительного заключения юриста о QA-использовании и нет письма → `qa_pdb` не наполняется (R2-3). Отказ или «хранение не одобрено» → `qa_pdb` удаляется, только IX-F. Вход решения G0-9: M3 > 10% `[E]` → эскалация grant на контрольной точке №1 (ревизия 4, S5-13) | Ответ PeeringDB (G0-9), юрист (SP-01, G0-1) | infra, юрист |
| 10 | C-03 / D-28 | CAIDA разрешает → второй источник; юрист против QA → C; QA < ≈ 90% c2p → типы не показываются | Письмо CAIDA, QA | routing, infra |
| 11 | C-10 → `logical_inferred` за флагом в конце Phase 1.5 | S0–S2 закрывают < 50% пар и shadow-инференс прошёл QA. При охвате < 50% shadow-инференс поднимается в 1b за счёт ступеней 1–2 лестницы сокращений (R1, FR-3) | SP-03, QA | routing |
| 12 | C-08 → deck.gl | < 40 FPS на mobile при 500 линиях; > 1 500 / 5 000 линий; анимированные дуги | SP-04, PoC Phase 2 | frontend, performance |
| 13 | C-09 → RIS Live | Алерты с задержкой < 15 мин становятся требованием | Продуктовое решение | product, routing |
| 14 | D-06 → PostGIS 3.6.x | Образ 3.7.x не проходит тесты или нет совместимости расширений | SP-11 | devops, data |
| 15 | D-03 → Python 3.13 | Сборка pytricia из sdist или импорт pybgpkit-parser, rustworkx, pytricia под 3.14 падают в SP-11. Базовый образ — с glibc ≥ 2.38 (wheel pybgpkit-parser `manylinux_2_38`); pytricia выпускается только sdist, поэтому отсутствие wheel само по себе условием не является (ревизия 4, S5-24) | SP-11 | backend |
| 16 | D-15 → другие классы Hetzner / AX42 / DO | CPX недоступны в нужной локации → (1) другие x86-классы Hetzner Cloud (CCX или CX) почасово для всех VM, включая staging, эфемерную ingest-VM и restore-test; (2) недоступны и они — почасовые VM DigitalOcean для staging, эфемерной VM, restore-test и DR; app- и data-VM — AX42 или DO. Строки бюджета пересчитываются (ревизия 4, IR15-5). **Ревизия 4, ч. 2 (S6-01):** вся линейка Hetzner Cloud недоступна `[V]` → база — 2 × AX42 в одном парке + DigitalOcean для staging, restore-test и DR. Ветка: 2 × AX42 в одном парке не заказать в неделю 1–2 → всё на DO (app Basic 4/8, data Basic 8/16 или GP 4/16, VPC; DR — OVH или Vultr `[U]`; ≈ 270–370 USD/мес). vSwitch недоступен → WireGuard между хостами. App и data — всегда в одной площадке | SP-11 | devops |
| 17 | D-08 → план Б тайлов | hit < 90% или p95 edge > 100 мс через Worker; hit — по счётчикам Worker в Workers Analytics Engine (ревизия 4, ч. 2, S6-25) | SP-04 (G0-4) | devops, geospatial |
| 18 | D-02 → эфемерная ingest-VM; с ревизии 4, ч. 2 — `worker-ingest` на отдельный хост в той же площадке (ADR) | p95 `api` в окно ingest > 1,5× или RSS > 75% или топологический набор > 2 ч; RSS меряется вне окон деплоя (ревизия 4). На app-хосте AX42 (64 ГБ) порог RSS ≈ 48 ГБ (S6-01, S6-07) | SP-03, prod-метрики | devops |
| 19 | D-20 → пересмотр архитектуры | Фактические расходы > 2× оценки или > €1 500/мес | Ежемесячно | Архитектор |
| 20 | D-19 → объём 1a | Продуктовая валидация не подтверждает сценарий | G0-8 | product |
| 21 | D-06 → ClickHouse | > 10⁹ строк/мес, > 300–500 ГБ, p95 аналитики > 2 с | Метрики PG | data |
| 22 | D-07 → граф в отдельной роли | RSS графа × процессы > бюджета или p95 > 100 мс | PoC 3, prod | performance |
| 23 | D-19 → ступени лестницы сокращений (R1, FR-3) | Отставание > 2 недель на контрольной точке; к концу 1a израсходовано > 50% резерва → ступени 1–3 заранее. Ревизия 4, ч. 2 (S6-36): факт сравнивается с траекторией P50; отставание за траекторию P80 → ступени по порядку; к концу 1a израсходовано > 50% буфера P50→P80 → ступени 1–3 заранее | Контрольные точки: конец Phase 0, середина и конец 1a, середина 1b | Архитектор, product |
| 24 | D-19 / D-20 → пересмотр объёма и срока с заказчиком (R1, FR-3) | Резерв 15–20% исчерпан после применения всех шагов лестницы (ревизия 4, ч. 2: буфер P50→P80 исчерпан) | Те же контрольные точки | Архитектор, product, заказчик |
| 25 | D-22 → отключение или перекалибровка пары (`method`, `hop_class`) (R1, FR-2; R2, R2-1; с ревизии 3 — только для калиброванного профиля Phase 1.5) | При n ≥ 100 на окне 30 дней (90 дней, если за 30 дней n < 100): доля проверки радиуса < 90% или проверки грубых ошибок < 95% (или «не определено» > 25%) → новая версия `k_m`; `k_m` > 3 или откалиброванный медианный радиус > 500 км → отключение. n < 100 за 90 дней с целевыми ping'ами → пара не рисуется, запись в `15-risks-and-limitations.md` | Еженедельная задача по `calibration_pair` типа `geo`, только пары вне подбора действующей версии | routing, geospatial |
| 26 | D-17 → внешний консультант по безопасности (R1, FR-3) | У devops-инженера нет профиля AppSec, или нагрузка безопасности > 0,25 FTE на двух контрольных точках подряд | Контрольные точки | Архитектор |
| 27 | D-22 → источник RTT для классификации участников IXP (R2, R2-1; с ревизии 3 — Phase 1.5) | Доля адресов участников IX-F allowlist с классом `local` < 30% `[E]`: LAN IXP не отвечает на ping и не виден в MTR, или в городах IXP нет проверенных DC-probes. Тогда — запрос к IXP allowlist о looking glass внутри IXP как точке измерения (как в методике Nomikos et al. `[S]`) по письму; иначе IXP LAN — только подпись hop'а без позиции | SP-05; ежемесячный отчёт по `ixp_member_locality` | geospatial, routing |
| 28 | D-11 → объём системных тестов геолокации (R2, R2-1; с ревизии 3 — Phase 1.5, в MVP системных тестов нет) | Расход > 5% платформенной ёмкости два месяца подряд или угроза SLO ожидания (G0-3). Тогда — классификация раз в 60 дней, целевые ping'и только для пар с n < 100, либо отдельный бюджет кредитов | Метрики под-бакета, SP-02 | routing, performance |
| 29 | D-22 / D-20 → парк ориентиров в Phase 1.5 (R3, R3-1) | В начале Phase 1.5 выполняются оба условия: SP-01 не разрешил E3 (или файлы непригодны), и probes-якоря по облачным тегам покрывают < 50% `[E]` метро из топ-30 по запросам 1b. **Ревизия 4, ч. 2 (S6-33):** второе условие — K5 по запросам `measured` за первые 30 дней публичного периода < 50% `[E]`; «топ-30 метро» отменено. Тогда — ≈ 10–15 минимальных VM у 2–3 провайдеров (≈ $50–100 в месяц, §8.1). Иначе парка нет, калиброванный профиль строится на облачных якорях и E3 | Отчёт о покрытии профиля MVP, ответ SP-01 | geospatial, devops |
| 30 | D-12 / D-02 → нативный ingest-сервис (ревизия 4, S5-25) | Только после №18 и ступеней №6: на эфемерной VM после ступеней D-26 сборка RIB-вида > 30 мин, или нужен поток RIS Live (№13). Триггеры backend §3.6 «> 15 мин» и «> 50% CPU `api`» не действуют | SP-03, prod-метрики | routing, backend |
| 31 | D-04 → брокер вместо procrastinate (ревизия 4, S5-28) | Задержка «постановка → взятие» задачи p95 > 5 с при CPU PG < 60% и свободных воркерах, или устойчиво > 1 000 задач в минуту `[E]` | Метрики очередей | backend |
| 32 | D-04 → Dagster / Temporal (ревизия 4, S5-43) | Dagster: > 15 периодических пайплайнов с зависимостями между ними или backfill по партициям истории (Phase 2). Temporal: многошаговые процессы > 1 ч с компенсациями или ручными шагами (платежи Phase 3) | Ревью архитектуры перед Phase 2 и Phase 3 | Архитектор |
| 33 | D-16 → платная наблюдаемость (ревизия 4, S5-43) | > 80% лимита серий Grafana Cloud Free две недели подряд после сокращения кардинальности, или 14 дней хранения не хватает для разбора инцидентов | Алерт по лимиту серий | devops |
| 34 | D-18 → `/v2` (ревизия 4, S5-43) | Нужно ломающее изменение контракта; `/v1` поддерживается параллельно ≥ 6 мес. `[E]` | Ревью OpenAPI | backend, Архитектор |
| 35 | D-23 → поисковый движок (ревизия 4, S5-43) | p95 поиска > 100 мс при исправных индексах или требование полнотекстового поиска → ADR о движке | prod-метрики | backend |
| 36 | D-13 → relying party `rpki-rp` (ревизия 4, S5-31) | Условия архива VRP RIPE NCC или ARIN RPA не допускают его использование, или суточной свежести мало. Тогда — Routinator (BSD-3) в отдельной сети, только RRDP (`--disable-rsync`) и через egress-proxy (`--rrdp-proxy`) `[V]`, ACL роли «CONNECT :443 к любому домену с журналом»; +0,75 ГБ RAM app-VM `[E]`; прямого выхода нет | SP-01 | infra, devops |
| 37 | D-08 → собственная сборка basemap (ревизия 4, S5-18) | Protomaps не подтверждает условия получения сборки. Тогда — квартальная сборка z0–10 (+ z11–12 по регионам) из OSM (ODbL) открытым профилем Protomaps basemap на эфемерной почасовой VM, ≈ $5–20 за сборку `[E]` | SP-01, G0-4 | geospatial, devops |
| 38 | D-26 / D-15 → data-VM с 32 ГБ (ревизия 4, S5-68; с ревизии 4, ч. 2 — только в ветке «всё на DO», S6-01) | p95 БД-части > 50 мс в окне сборки после настройки памяти и окна сборки. Тогда — data-VM следующего класса (≈ +$30–60/мес `[E]`, цена `[U]`), затем ступени №6 | SP-03 (G0-10), prod-метрики | data, devops |
| 39 | D-26 → `bigint[]` для `asns` (ревизия 4, S5-08) | IANA начинает распределять ASN ≥ 2³¹, или валидация публикации находит ASN ≥ 2³¹ после санитизации (≈ +0,3–0,4 ГБ на версию `[E]`) | Реестр IANA AS Numbers; валидация публикации | data, routing |
| 40 | D-15 → Tailscale для SSH и CI (ревизия 4, S5-70) | SSH через Cloudflare Access (Kamal `ssh.proxy_command`, service token CI) неработоспособен или тариф Zero Trust не подходит. Тариф Tailscale `[U]` | SP-11 | devops |
| 41 | D-21 → числовой индекс confidence (ревизия 4, ч. 2, S6-41) | Калибровка по `calibration_pair` типа `path` даёт ECE < 0,05 на n ≥ 1 000 пар `[E]` → числовой `score` включается аддитивно; иначе в Phase 2 остаётся таблица правил | Калибровка Phase 2 | routing |
| 42 | D-08 → способ кеширования тайлов в Worker (ревизия 4, ч. 2, S6-25) | Вариант без Cache API (кеш перед Worker или `fetch` с `cf.cacheTtl` к R2, tiered) даёт лучше hit или p95 edge при той же цене → становится основным | SP-04 (G0-4) | devops, geospatial |
| 43 | D-13 / D-29 → слой OSM `open-osm-*` (ревизия 4, ч. 2, S6-02) | Юрист в SP-01 признаёт обязательства ODbL для публичного слоя несовместимыми с режимом продукта, или выборка OSM покрывает < 50% `[E]` известных площадок топ-50 метро по проверке QA → слой снимается, функция A — по ветвям G0-6 и G0-9 с явной оговоркой (S6-19) | SP-01, QA данных | infra, product |

### 11.2. Непроверенные факты и открытые вопросы

| # | Вопрос | Статус | Где закрывается |
|---|---|---|---|
| 1 | Выполняет ли Globalping traceroute или MTR со стабильным flow-id (Paris) | `[U]` | Письмо Globalping, SP-02. До ответа IP-уровень сравнения — только после повторов и со штрафом |
| 2 | Укладывается ли MTR в таймаут ≤ 30 с при 30 hop'ах | `[U]` | SP-02 |
| 3 | Накладные расходы pybgpkit-parser; end-to-end время загрузки RIB | `[U]`/`[E]` | SP-03 |
| 4 | RouteViews: текст страниц и футер — CC BY 4.0 `[V]` (перепроверка Stage 5, 2026-12-15); на BY-SA ведёт одна ссылка главной страницы. Профиль — `share_alike = false` (ревизия 4) | `[V]`; ссылка — `[U]` | SP-01 |
| 5 | Текст действующей ARIN RPA (PDF 2023-02-13 не извлечён) | `[U]` | SP-01, юрист |
| 6 | Условия IXPDB и происхождение данных относительно PeeringDB | `[U]` | SP-01 |
| 7 | Цена и права лицензии TeleGeography | `[U]` | SP-01, G0-6 |
| 8 | Условия получения сборки Protomaps (fair use) | `[U]` | SP-01, SP-04 |
| 9 | Поддержка Object Lock у Hetzner Object Storage и R2; B2 — `[S]` | `[U]` | SP-11 |
| 10 | Тарифные ограничения Cloudflare Turnstile | `[U]` | SP-11 |
| 11 | Поведение SSE через Cloudflare Tunnel (обрыв при ~100 с простоя — практика `[S]`) | `[S]`/`[U]` | SP-04 |
| 12 | Цены Hetzner Object Storage | `[U]` | SP-11 |
| 13 | Законы отдельных юрисдикций о публикации карт критической инфраструктуры (infra R7) | `[U]` | Юрист |
| 14 | Применимость ст. 4.5 Atlas к SaaS-обёртке; понятие «commercial use» в условиях не определено | `[U]` | Письмо RIPE NCC, юрист |
| 15 | Совместимость PG 18 + PostGIS 3.7 + кастомного образа | `[U]` | SP-11 |
| 16 | Покрытие IX-F allowlist после проверки условий по каждому IXP (ожидание ≤ 35%) | `[E]` | SP-01, G0-9 |
| 17 | Доля пар, закрываемых S0–S2 | `[E]` | SP-03 |
| 18 | Семантика и стабильность opaque-id между версиями файлов RIR | `[S]` | SP-03 (сверка с CAIDA AS2Org в QA) |
| 19 | Условия `asns.csv` bgp.tools | `[U]` | SP-01 |
| 20 | Все числовые бюджеты D-24 и лимиты Free | `[E]` | SP-04, shadow-режим |
| 21 | Допускает ли PeeringDB QA- и dev-использование и производные значения в публичных ответах для этого оператора. AUP вне одобренных целей запрещает воспроизведение, хранение в retrieval system и передачу без разрешения `[V]`; QA как «Internet research and analysis» — толкование (R2-3) | `[U]` | Письмо PeeringDB, юрист (SP-01, G0-9) |
| 22 | Точность координат probe Globalping: город — geo-IP (MaxMind, IPinfo, Fastly) `[S]` **или ручная правка владельца «усыновлённого» probe в пределах страны** `[V]` (блог Globalping, 24.10.2024, обновлено 30.07.2026; R3-1, R3-8). Ревизия 3: константы 50 км больше нет. **В MVP** позиция — только у probes-якорей по тегу облачного региона, U_anchor = 100 км (AWS `[V]`; GCP, Azure, OCI — `[E]`). **В Phase 1.5** U_probe вычисляется по ориентирам. Метрики SP-05 и Phase 1.5: доля якорей по странам и метро; распределение U_probe и доля probes с U_probe ≤ 100 км по городам | `[U]` | SP-05 (якоря); Phase 1.5 (U_probe) |
| 23 | Условия использования публичных списков IP-диапазонов облаков и хостеров как эталона E3 | `[U]` | SP-01 |
| 24 | Доля IXP-hop'ов вне IX-F allowlist (цена отказа от PeeringDB до grant) | `[E]` | SP-05 агрегатом в `qa_pdb` — при положительном заключении юриста или после письма; агрегат внутренний, не публикуется (R2-3). Публичная оценка — доля `UNCONFIRMED_HOP_AS` (R2-2, R2-5) |
| 25 | Пороги калиброванного профиля (Phase 1.5):<br>• проверка радиуса 90%; проверка грубых ошибок 95% при «не определено» ≤ 25% (кроме `ixp_lan_ixf`);<br>• грубая ошибка > 500 км — метрика отчёта; попадание E2/E4 ≤ `r_gross` + `r_ref` ≈ 300 км (R3-2);<br>• допуск правила rDNS после m ≈ 5–10 определённых исходов (R3-2); промах E5 — при ≥ 2 probes из разных AS (R3-3);<br>• U_probe ≤ 100 км (R3-1); n ≥ 100 на hold-out; групповое разбиение 50/50 (для rDNS — по правилу); `k_m` ≤ 3; предел медианного радиуса 500 км (R2-1).<br>Пороги профиля MVP (R3): U_anchor = 100 км; предел диска 300 км | `[E]` | MVP: SP-05 и первые 30 дней 1b. Калиброванный профиль: G1.5-geo, пересмотр по первым 30 дням его работы (до ревизии 3 — «первые 30 дней 1b») |
| 26 | Оценки ИМ walking skeleton, резерва и ступеней лестницы сокращений; с ревизии 3 — также сокращение работ MVP (≈ 1,75–2,25 ИМ) и пакет Phase 1.5 «Геокалибровка» (≈ 2–2,6 ИМ) | `[E]` | Контрольные точки Phase 0 и 1a; для «Геокалибровки» — старт Phase 1.5 |
| 27 | Работа SQLAlchemy async + psycopg 3 с транзакционным defer procrastinate через сырой `AsyncConnection` (FR-8) | `[U]` | SP-03 |
| 28 | Доля адресов участников IX-F allowlist, которые отвечают на ping или видны в MTR из города IXP (LAN IXP часто не маршрутизируется глобально), и распределение классов `local` / `remote` / `undetermined` — покрытие шага 1 (R2-1) | `[U]` | С ревизии 3 — Phase 1.5; условие №27. В MVP шаг IXP LAN не используется |
| 29 | Параметры E5 и проверки probe: τ_hit ≈ 1 мс (потолок 2 мс), τ_miss ≈ 10 мс, `r_gross` ≈ 150–200 км (100 км × τ_hit + U_probe, R3), ≥ 6 ориентиров (с ревизии 3 — только фильтр грубых ошибок), RTT_min ≤ 1 мс до ориентира в метро как доказательство города (R3-1), граница класса `access` 5 мс, отключение правила rDNS при ≥ 2 грубых промахах (R2-1). Согласованность между probes ≤ 5 мс снята в ревизии 3 | `[E]` | С ревизии 3 — Phase 1.5 (τ_hit — по E3) |
| 30 | Объём системных тестов геолокации ≈ 3–11 тыс. в месяц и целевых эталонных ping'ов ≈ 300–600 в месяц в пределах под-бакета 5% (R2-1). Рецензент R3 даёт ≈ 4–13 тыс.; при основании (б) проверки probe нужно 1–2 ориентира вместо 6, это дешевле. Письмо Globalping называет потолок ≤ 5% ≈ 12,6 тыс. в месяц, а не оценку (ревизия 4, S5-39) | `[E]` | С ревизии 3 — Phase 1.5 (в MVP системных тестов нет); условие №28 |
| 31 | Как Globalping присваивает тег облачного региона: по диапазонам провайдера с полем region или network border group. Получают ли probes в AWS Local Zones и Wavelength код родительского региона (например, `us-west-2` для зоны в Лос-Анджелесе) | `[U]` | SP-05, письмо Globalping (§6.3); до ответа такие probes отсекает проверка согласованности города (R3) |
| 32 | Покрытие профиля MVP: доля probes-якорей среди онлайн-probes по странам и метро; доля hop'ов реальных трасс с диском `rtt_bound` ≤ 300 км; доля трасс с подписью IXP (R3) | `[E]` | SP-05 (G0-5), первые недели 1b; вход G1.5-geo и условия №29. Ревизия 4 (IR15-1): K5 — доля измерений с probe-якорем по умолчанию на эталонных сценариях SP-10 |
| 33 | Условия архива VRP RIPE NCC (`ftp.ripe.net/rpki`) для публичного продукта; применимость ARIN RPA к VRP ARIN, валидированным третьей стороной (ревизия 4) | `[U]` | SP-01, юрист; ветка — условие №36 |
| 34 | Cloudflare: работает ли `stale-if-error` при недоступном Tunnel (ошибки 52x/530); сохраняется ли сильный ETag при сжатии на edge; Cache Rules для `/v1/*` (ревизия 4) | `[U]` | SP-04 |
| 35 | Тариф Cloudflare Zero Trust для SSH через Access и связка Kamal `ssh.proxy_command` + `cloudflared access ssh` (ревизия 4) | `[U]` | SP-11; ветка — условие №40 |
| 36 | Поддержка HTTP-proxy в pgBackRest для S3-репозиториев (если есть — pgBackRest тоже через egress-proxy, исключение снимается) (ревизия 4) | `[U]` | SP-11 |
| 37 | Условия публичного API BGPKIT Broker (ревизия 4) | `[U]` | SP-01; запасной путь — self-host |
| 38 | vSwitch Hetzner для двух AX42 в одном парке (VLAN, MTU, пропускная способность) (ревизия 4, ч. 2) | `[U]` | SP-11; ветка — WireGuard между хостами |
| 39 | Цена и сэмплирование Workers Analytics Engine для счётчиков hit тайлов (ревизия 4, ч. 2) | `[U]` | SP-04 |
| 40 | Автоматизация выделенных серверов Hetzner (Robot API, installimage) и наличие провайдера OpenTofu для Robot (ревизия 4, ч. 2) | `[U]` | SP-11; до ответа — версионируемый bootstrap-скрипт |
| 41 | Обязательства ODbL для отдельного публичного слоя OSM: публикация выборки или способа её получения (ODbL п. 4.6) (ревизия 4, ч. 2) | `[S]`/`[U]` | SP-01, юрист; условие №43 |
| 42 | Кеш перед Worker или `fetch` с `cf.cacheTtl` к R2 (tiered) для PMTiles как замена Cache API (ревизия 4, ч. 2) | `[U]` | SP-04; условие №42 |
| 43 | Доступность нужных классов DigitalOcean в регионе EU и тарификация выключенных droplet'ов (ревизия 4, ч. 2) | `[S]`/`[U]` | SP-11 |

### 11.3. Главные риски проекта после Stage 4

1. **Лицензионный** — главный архитектурный драйвер. Ключевые слои (PeeringDB, кабели, Atlas, CAIDA) зависят от писем. Митигация: переносимое ядро, лицензионный механизм D-29, lineage значений и тест невмешательства (R1), gates Phase 0, запасные продуктовые конфигурации.
2. **Измерительный.** Единственный провайдер `measured` зависит от письма и делит один аккаунт на всех. Митигация: G0-2, «BGP-атлас», справедливая доля, enforce-лимиты, вариант B в Phase 2.
3. **Честность маршрута «A→B».** Без probe рядом с A пользователь видит путь из соседней точки. Митигация: S0–S4 и L0–L5, потолок по репрезентативности, явные баннеры, метрика охвата в SP-03.
4. **Точность и правильность геопроекции** на коммерчески переносимых источниках. Митигация:
   - **в MVP (ревизия 3)** — физический профиль. Диск — только RTT-граница от probe-якоря по тегу облачного региона, поэтому правильность следует из физики, а не из калибровки. IXP — подпись без позиции роутера. Остальное — список с честными подписями. Контрактный тест профиля — критерий выхода 1b;
   - **в Phase 1.5** — калиброванный профиль по G1.5-geo:
     - проверка радиуса и проверка грубых ошибок (E5) по парам (`method`, `hop_class`) на hold-out с поправками R3 (R1, R2, R3);
     - IXP LAN — только для локальных участников, радиус по RTT-границе;
     - проверка позиций probe положительным доказательством города и U_probe;
     - допуск правил rDNS и область валидности;
     - непрерывная проверка по `calibration_pair` с окном до 90 дней и целевыми ping'ами.
5. **Ресурсы app-VM и data-VM** при ingest. Митигация: cgroup-лимиты, окна, эфемерная VM по триггеру; критерий G0-10 «p95 БД-части ≤ 50 мс в окне сборки» и ветка data-VM с 32 ГБ (ревизия 4, условие №38). **Ревизия 4, ч. 2 (S6-01):** prod — 2 × AX42 по 64 ГБ; риск памяти снят, остаётся риск площадки: выделенные серверы одного парка, отказ железа — DR на DigitalOcean (RB-06, RTO ≤ 4 ч в рабочие часы).
6. **Сроки.** Митигация: 1a/1b; walking skeleton в Phase 0; срок для заказчика — с резервом 15–20% (≈ 8–9,5 мес., ≈ 37–45 ИМ); утверждённая лестница сокращений; контрольные точки (R1). **Ревизия 4, ч. 2 (S6-34…S6-37):** сметы — по работам с коэффициентом доступности и KTLO; заказчику — P50/P80 от T0 (публичный атлас ≈ 6 / 6,5 мес., публичный `measured` ≈ 9–9,5 / 10 мес.); «атлас сначала» отделяет первый публичный релиз от рисков G0-2, G0-1b и юридического контура измерений; T0 — чек-лист дня 0.
7. **Покрытие IXP до grant PeeringDB** (R1, R2). Метки, гео и IP→AS IXP-hop'ов есть только для IX-F allowlist (≤ 35% IXP `[E]`). В остальных IXP hop получает ASN IXP-префикса или iptoasn. Распознать такой hop как IXP без PeeringDB нельзя. Если его AS не подтверждается соседством в `as_adjacency`, hop получает флаг `UNCONFIRMED_HOP_AS`, пониженный M и исключается из AS-выравнивания (R2-2). Митигация:
   - письмо PeeringDB в первый день Phase 0;
   - IXPDB;
   - замер потерь в SP-05: агрегат в `qa_pdb` — только внутренний; доля `UNCONFIRMED_HOP_AS` — на публичных данных;
   - честная пометка «неполно».
8. **Покрытие геопроекции после ревизии 2** (R2-1). Строгие правила консервативны: часть hop'ов может остаться без позиции. Причины — LAN IXP не отвечает из города, нет проверенных DC-probes, у пары не набирается n ≥ 100. Отказ — диски или список, а не ложная точность. Митигация:
   - целевые ping'и и окно 90 дней;
   - условие №27 (looking glass IXP по письму);
   - пересмотр порогов: профиля MVP — по первым 30 дням 1b, калиброванного профиля — по первым 30 дням его работы (11.2 №25, №29; синхронизировано в ревизии 4);
   - перечень непокрытых пар — в `15-risks-and-limitations.md`.

   **После ревизии 3** риск сознательно смещён в продуктовую сторону. В MVP диски есть только у hop'ов в пределах ≈ 1–2 мс от облачных probes-якорей; большинство hop'ов трассы — списком. Пользователь, ждущий «путь по карте», может разочароваться. Зато ложной точности нет по построению. Митигация:
   - UX 1b строится вокруг списка hop'ов, подписей IXP и честных подписей основания;
   - отчёт о покрытии (11.2 №32) с метрикой K5 — в `15-risks-and-limitations.md`; при равном уровне L предпочитается probe-якорь (ревизия 4, IR15-1);
   - Phase 1.5 «Геокалибровка» с местом в плане и gate G1.5-geo;
   - если отчёт о покрытии и продуктовые метрики 1b (раздел 7.4) покажут, что геопроекция критична для удержания, — решение архитектора и product на контрольной точке о раннем старте «Геокалибровки» за счёт ступеней лестницы (раздел 7.7).

---

## Ревизия 1

| Поле | Значение |
|---|---|
| Дата | 2026-12-15 |
| Основание | `stage4/independent-review-final.md` (раунд 1): approved, blocker'ов нет; major — FR-1, FR-2, FR-3; minor — FR-4…FR-15 |
| Итог | **Все три major устранены правкой решений, а не приняты как риск.** Blocker'ов не было. Minor приняты: FR-14 исправлен сразу, остальные назначены документам Stage 5 (раздел 10.12) |
| Проверка фактов | WebFetch, 2026-12-15: PeeringDB AUP `[V]`; схема IX-F Member Export 1.0 `[V]` (раздел «Метод», п. 6). Context7 не понадобился: новых фактов о библиотеках правка не вводит. Serena не применялась: правится только Markdown |

| Замечание | Изменение |
|---|---|
| **FR-1** (major). PeeringDB «внутренне сразу» даёт публичные производные (гео hop'а, коррекция IP→AS, `org`) в обход дисциплины C-02; тест реестра ловит только поля; D-11 противоречит §6.1 | **C-07 → C-07′.** До `license_grant` PeeringDB (или заключения юриста по G0-1 для оператора-НКО или исследовательского проекта) — `internal_use_allowed = qa_only`: dev, закрытый staging и QA в изолированной схеме `qa_pdb` по образцу `qa_caida`, и только если юрист не возражает. Роли prod к ней доступа не имеют, наружу выходят только агрегаты (разделы 2.2, 3.1, 3.4, 3.5).<br>**Публичная разметка IXP-hop'ов, коррекция IP→AS и ASN route server'ов — только из IX-F allowlist.** Поля схемы перепроверены `[V]`: `vlan[].prefix`, `connection_list[].vlan_list[].address` → `asnum`, `services[].type = ixrouteserver` (разделы 3.2, 5.5, 5.6, 6.1; D-11, D-12, D-22).<br>**Lineage на уровне значений:** `source_set` у `hop_geo`, `ip_asn_source` у hop'а, `org_group.source_set`, метки IXP, `geo_source`. Правило «класс вывода ∈ ∩ классов всех предков»; двойная проверка — при вычислении и при сериализации (fail-closed) (раздел 3.5, D-29).<br>**Fitness-тесты:** реестр лицензий на уровне значений — ни один публичный артефакт не имеет предка с `display_scope ∈ {none, internal}`; **тест невмешательства** — публичные выходы побайтно совпадают с непубличными источниками и без них. Оба — критерий выхода 1a (разделы 2.6, 7.2).<br>**Согласованы тексты:** §6.1 (строка PeeringDB, таблица «функция → источник»), §5.6 (шаг 1), D-22, D-28 (`org` — только после grant), D-11 и D-10 (одно правило IP→AS: IX-F → RIB → iptoasn), D-13, D-23, §6.2 п. 2, §6.3 (письмо PeeringDB спрашивает о производных явно), G0-9, условие пересмотра №9, риск №7 |
| **FR-2** (major). G0-5 / SP-05 и фактор G меряют заявленный радиус, а не правильность | **Эталонный набор** `geo_reference` (E1 — одноплощадочные IXP из IX-F; E2 — RTT_min ≤ 0,5–1 мс от другого probe; E3 — опубликованные ДЦ облаков и хостеров после SP-01; E4 — rDNS, подтверждённый RTT от ≥ 2 probes) — только на коммерчески переносимых источниках, с правилами независимости и пригодности (`r_ref` ≤ 0,5 · проверяемого радиуса).<br>**Метрика правильности** — доля эталонов внутри заявленного диска, ≥ 90% `[E]` по каждому `method` при n ≥ 100, с интервалом Wilson.<br>**Калибровка:** `k_m` и `calibration_version`; метод с n < 100 или медианным радиусом > 500 км не позиционирует hop.<br>**G0-5** (после ревизии 3 — G1.5-geo калиброванного профиля): доли радиусов считаются только по прошедшим методам и по откалиброванному `radius_km`; если не прошёл ни один метод — режим «список».<br>**Фактор G** — по откалиброванному радиусу.<br>**С включения калиброванного профиля** (Phase 1.5; в редакции ревизии 1 — «с 1b», перенесено ревизией 3): `calibration_pair` типа `geo`, еженедельная проверка на окне 30 дней, алерт и пересчёт `k_m`.<br>**Регрессия в CI** — с калиброванным профилем (синхронизировано в ревизии 4).<br>→ Разделы 2.6, 3.1, 3.2, 5.6, 5.7, 7.1, 7.3; D-21, D-22; условия пересмотра №7 и №25 |
| **FR-3** (major). Phase 0 перегружен и фактически содержит раннюю 1a/1b; shadow-инференс C-03 не размещён; оценка без резерва; нет владельца безопасности | **(а) Сделано и то, и другое:** SP-03, SP-04, SP-05 объявлены walking skeleton по стандартам prod и первой итерацией 1a/1b; ≈ 3–3,5 ИМ перенесены из 1a. Phase 0 удлинён до 8 недель (ёмкость ≈ 8,3 ИМ против работ ≈ 6–7 ИМ); 1a — 2,5–3 мес. Остальные spike'и — одноразовый код. G0-6 остаётся на неделе 6.<br>**(б)** Shadow-инференс AS-Rank / serial-1 + QA CAIDA — Phase 1.5, ≈ 1–1,75 ИМ, первые 1,5–2 мес. При охвате S0–S2 < 50% поднимается в 1b за счёт ступеней 1–2 лестницы (§5.9, §7.6, условие №11).<br>**(в)** База — ≈ 7–8 мес. и ≈ 32–37,5 ИМ. **Срок для заказчика — с резервом 15–20%: ≈ 8–9,5 мес. и ≈ 37–45 ИМ.** Плюс **утверждённая лестница сокращений 1b** из 6 ступеней (≈ 4,5–5,5 ИМ), список неснимаемого и контрольные точки с правилами применения (§7.7, условия №23–24).<br>**(г)** Владелец безопасности — devops +0,25 FTE или внешний консультант 0,25 FTE: зона, обязательное ревью, право блокировать выход 1b (§7.7, §8.3, D-17, условие №26).<br>→ D-19, D-20, §0 |
| FR-4…FR-13, FR-15 (minor) | Приняты; исправляются в документах Stage 5 по таблице раздела 10.12. FR-12 дополнительно снимается ступенью 5 лестницы сокращений |
| FR-14 (minor) | Исправлен сразу: RIR extended stats и RDAP — «A после проверки SP-01»; до проверки имя — из iptoasn (§6.1, §3.2, D-13, D-28) |
| Реестры | Реестр решений: пометка R1 у D-10, D-11, D-12, D-13, D-17, D-19, D-20, D-21, D-22, D-23, D-28, D-29, D-30; новых решений нет. Реестр возражений: 155 = 144 принято + 11 частично + 0 отклонено; добавлен раздел 10.12; строки IR-5, IR-12, IR-13, DATA-11 дополнены ссылками на R1. Разделы 11.1 (условия №7, 9, 11 и новые №23–26), 11.2 (№21–27) и 11.3 (риски 1, 4, 6 и новый 7) обновлены |

**Что сознательно не менялось:**
- ядро решений C-02 и C-01, состав MVP 1a/1b и архитектура: FR-3 меняет план и бюджет команды, но не архитектуру;
- протокол `stage3/discussion-log.md`: решение C-07 там зафиксировано в редакции Stage 4, уточнение C-07′ — в этом документе.

**Остаточные риски после ревизии** — все с условием пересмотра:
- покрытие IXP до grant PeeringDB (риск №7, условие №9);
- допустимость QA-использования PeeringDB (11.2 №21);
- пороги правильности и `r_ref` — инженерные оценки (11.2 №22, №25; условие №25);
- оценки ИМ и резерва (11.2 №26; условия №23–24).

---

## Ревизия 2

| Поле | Значение |
|---|---|
| Дата | 2026-12-15 |
| Основание | `stage4/independent-review-final-r2.md` (раунд 2): approved, blocker'ов нет. Оставшийся major — **R2-1**; minor — R2-2…R2-5; nit — R2-6 |
| Итог | **Major R2-1 устранён правкой решений, а не принят как риск.** Blocker'ов нет. Minor R2-2, R2-3, R2-4 и nit R2-6 исправлены в тексте сразу. R2-5 требует записи согласия ролей и назначен документам Stage 5 (раздел 10.13) |
| Проверка фактов | Context7 — OpenAPI Globalping: повтор probes через `id` измерения, отсутствие ID у probes, теги `datacenter-network` / `eyeball-network` и облачных регионов, координаты в метаданных `[V]`. WebFetch и WebSearch — Nomikos et al., IMC 2018 (аннотация) и RIPE Labs: доля удалённых участников, точность методики, ошибки одиночного порога RTT `[S]`; PeeringDB AUP — запрет хранения в retrieval system `[V]`. Подробности — раздел «Метод», п. 7. Serena не применялась: правится только Markdown |

| Замечание | Изменение |
|---|---|
| **R2-1** (major). По правилам ревизии 1 IXP LAN и rDNS городского уровня непроверяемы (n = 0) и должны выпасть из позиционирования. Это противоречит шагу 1, D-22 и заявлению, что E2 проверяет IXP LAN. E1 загрязнён remote peering. `k_m` не лечит бимодальную ошибку. Правильность и CI — на выборке подбора `k_m`. Позиция probe — geo-IP. Поведение при n < 100 не определено | **(1) E5 — проверка согласованности по RTT**, новый класс эталона для пар без пригодного эталона радиуса. Ping из ≥ 2 проверенных DC-probes в заявленном городе; если адрес не отвечает — RTT этого адреса как hop'а в MTR из тех же probes. Попадание ≤ τ_hit (стартово ≈ 1 мс, калибруется по E3, потолок 2 мс); промах ≥ τ_miss ≈ 10 мс от всех; между — «не определено», в n не входит. В отчёте SP-05 называется «проверка грубых ошибок».<br>**Две проверки** на пару (`method`, `hop_class`): радиуса — ≥ 90%; грубых ошибок — ≥ 95% при «не определено» ≤ 25%. Радиус пары с проверкой грубых ошибок — не меньше подтверждённого масштаба (`rtt_bound` или `r_gross` ≈ 150 км). Таблица эталонов исправлена: E2 радиусом проверяет только радиусы ≥ 200–300 км; IXP LAN — только грубые ошибки (§5.6 п. 1–2).<br>**(2) E1** — только для адресов участников, прошедших E5 как локальные (§5.6 п. 1).<br>**(3) IXP LAN в проде:** кеш `ixp_member_locality` (`local` / `remote` / `undetermined`; 30 дней, обновление раз в месяц; ping, MTR или пассивно). Шаг 1 — только для `local`. Радиус — max(площадки; 100 км × RTT_min + неопределённость probe) без `k_m`. Так покрыт и удалённый участник рядом с городом IXP: одиночный порог RTT пропускает таких как «локальных» (18% при 1 мс `[S]`). `k_m` — только для систематического занижения, в диапазоне [max(1; 2 · `r_ref`/`radius_raw`); 3]. Грубые ошибки ловятся тестами уровня hop'а: классификация IXP; отключение правил rDNS с грубыми промахами; RTT-feasibility от проверенных probes (§5.6 шаг 1, п. 3, п. 7; §3.1; §3.2).<br>**(4) Hold-out:** групповое разбиение `fit` / `holdout` ≈ 50/50 (IXP, /24 или /48, город). `k_m` — на `fit`; правильность, G0-5 и регрессия в CI — на `holdout`; при < 200 эталонах на пару — групповая 5-fold кросс-валидация (§5.6 п. 3, §2.6).<br>**(5) Стратификация** по `hop_class` ∈ {`ixp_lan`, `backbone`, `access`, `dc_cloud`}; отчёт SP-05 о покрытии пар и список непокрытых (§5.6 п. 4, §7.1).<br>**(6) Проверка позиций probe:** ≥ 6 ориентиров с известной позицией, без нарушений скорости света; согласованность с другими проверенными probes города; предпочтение — probes с тегом облачного региона. Ориентиры вместо пинга probes: у probes нет IP и ID в API `[V]`. Кеш `probe_position_check` на 30 дней; RTT-фильтр и шаг 2 — только по проверенным probes (§5.6 п. 6, каскад).<br>**(7) n < 100 за 30 дней** → окно 90 дней и целевые эталонные ping'и (≈ 300–600 тестов в месяц, < 0,3% ёмкости). Пара рисуется дисками только при n ≥ 100 за ≤ 90 дней — это и критерий выхода 1b. Непокрытые пары — в `15-risks-and-limitations.md` (§5.6 п. 8, §7.3, условие №25).<br>**Ёмкость и сроки:** под-бакет системных тестов ≤ 5% (ожидаемо ≈ 1–4,5%, ≈ $1–3 в месяц) с условием пересмотра №28 (§5.5, D-11). Работы R2-1 ≈ 0,5 ИМ и lineage значений ≈ 0,5–1 ИМ — отдельными строками из резерва (§7.7).<br>→ §2.6, §3.1, §3.2, §5.5, §5.6, §5.7, §6.1, §6.3, §7.1, §7.3, §7.7; D-11, D-21, D-22, D-30; G0-5; условия №7, №25, новые №27, №28; 11.2 №22, №25, новые №28–30; риски №4 и новый №8; GEOSPATIAL-5 и FR-2 в реестре |
| **R2-2** (minor). Понижение M для hop'ов LAN IXP вне allowlist невыполнимо без PeeringDB; ASN IXP — ложный транзит в измеренном AS-пути | Эвристика на публичных данных «неподтверждённая AS hop'а»: не смежна в `as_adjacency` с AS соседних hop'ов и встречается один раз → пониженный M, исключение из AS-выравнивания, флаг `UNCONFIRMED_HOP_AS` в `basis[]`. Тест невмешательства не нарушается → §5.5, D-11, D-21, риск №7 |
| **R2-3** (minor). AUP регулирует хранение; `qa_pdb` требует положительного заключения; публикация QA-агрегатов; реальные записи в фикстуре | Формулировка AUP исправлена («Метод» п. 6, §6.1, 11.2 №21). `qa_pdb` — только при положительном заключении юриста или после письма (§3.1, D-13, условие №9). QA-агрегаты по PeeringDB до grant не публикуются. Фикстуры теста невмешательства — синтетические записи с `data_source = peeringdb` (§2.6) |
| **R2-4** (minor). Тело документа противоречит реестру 10.12 | Исправлены строки FR-4 (§3.1, D-30: `link_geo_hint`), FR-10 (§3.1: ≈ 10⁷ строк `measurement_hop`), FR-11 (§3.1, §3.4: 8 ч / 24 ч; §7.5: «сбор истории без интерфейса»; §8.1: запас назван явно), FR-13 (§3.1, §4.2, D-26: `DATA_REBUILDING`, `/readyz` по БД). Строки 10.12 дополнены отметкой. В README Stage 5 — указание, что реестр 10.12 и 10.13 имеет приоритет над текстом разделов |
| **R2-5** (minor). C-07′ отменяет единогласное C-07 без записанного согласия routing и infra | Решение C-07′ сохраняется. Согласие или особое мнение routing и infra записывается в `08-network-routing-engine.md` и в документе об источниках данных — от имени ролей этого не сделать. Цена отчитывается в SP-05: доля IXP-hop'ов вне allowlist (внутренний агрегат, 11.2 №24) и доля `UNCONFIRMED_HOP_AS` (раздел 10.13) |
| **R2-6** (nit). Тест невмешательства: нормализация | Нормализация `snap_id`, `measurement_id` и временных меток; отдельное правило сравнения для `/v1/sources` и страницы атрибуции (§2.6) |
| Реестры | Реестр решений: пометка R2 у D-11, D-13, D-21, D-22, D-26, D-30; новых решений нет. Реестр возражений: 161 = 150 принято + 11 частично + 0 отклонено; добавлен раздел 10.13; строки GEOSPATIAL-5, FR-2, FR-4, FR-10, FR-11, FR-13 дополнены. Обновлены разделы 11.1 (условия №7, №9, №25; новые №27, №28), 11.2 (№21, №22, №25; новые №28–30) и 11.3 (риски №4 и №7; новый №8) |

**Что сознательно не менялось:**
- архитектура, состав MVP 1a/1b, решения C-01, C-02, C-07′ и план сроков: R2-1 меняет методику проверки и правила каскада, а не модули и контракты. Сроки и работы ревизии покрыты резервом;
- три типа маршрута по-прежнему раздельны. Классы E5 и `ixp_member_locality` — вход геопроекции `measured`, они не дают географию логическому пути.

**Отступления от рекомендаций рецензента** — в сторону строгости:
- стартовый τ_hit ≈ 1 мс вместо ≈ 2 мс (2 мс — потолок калибровки);
- радиус IXP LAN — RTT-граница, а не 25 км;
- порог проверки грубых ошибок — 95%, с ограничением доли «не определено»;
- probes проверяются по ориентирам: пинговать другие probes API не позволяет `[V]`.

Отказ во всех случаях консервативный: диски шире или hop без позиции, но не ложная точность.

**Остаточные риски после ревизии 2** — все с условием пересмотра:
- покрытие шага IXP LAN: LAN IXP может не отвечать из города (11.2 №28; условие №27);
- пороги E5, проверки probe и обеих проверок — инженерные оценки (11.2 №25, №29; условие №25);
- объём системных тестов (11.2 №30; условие №28);
- покрытие геопроекции в целом (риск №8).

---

## Ревизия 3

| Поле | Значение |
|---|---|
| Дата | 2026-12-15 |
| Основание | `stage4/independent-review-final-r3.md` (раунд 3): approved, blocker'ов нет. Major — **R3-1, R3-2**; minor — R3-3…R3-7; nit — R3-8 |
| Итог | **Обе major устранены правкой решений, а не приняты как риск.** По ТЗ §12 п. 3 выбран более простой консервативный вариант — физический профиль геопроекции MVP. Тонкая калибровка — пакет Phase 1.5 «Геокалибровка» с местом в плане, бюджете и gate G1.5-geo. Minor R3-3…R3-6 и nit R3-8 исправлены в тексте сразу. R3-7 закрыт в части MVP: системных тестов в нём нет, пункт письма Globalping добавлен. Профиль системной политики целей детализируется в Stage 5 (раздел 10.14) |
| Проверка фактов | **Context7 — OpenAPI Globalping:** теги облачного региона и провайдера назначаются автоматически; объект `probe` результата содержит `tags`; `GET /v1/probes` без лимита `[V]`.<br>**WebFetch:** блог Globalping — владелец меняет город только в пределах страны, пользовательские теги содержат имя GitHub `[V]`; AWS — зоны доступности региона в пределах 100 км `[V]`.<br>**WebSearch:** официального описания, может ли владелец менять системные теги, не найдено → `[U]`, вопрос (в) письма Globalping.<br>Подробности — раздел «Метод», п. 8. Serena не применялась: правится только Markdown |

### Сравнение вариантов (ТЗ §12 п. 3)

Перед тем как добавлять механизмы, которые рекомендует рецензент (U_probe по ориентирам, парк ориентиров, допуск правил rDNS, область валидности, доказанные промахи), они сравнены с более простыми вариантами. Оценки `[E]`.

| Критерий | **A.** Ревизия 2 + все рекомендации R3 в MVP | **B.** Ревизия 2 минимально исправлена: без `gross_floor`, якоря только по облачным тегам, остальная методика R2 в MVP | **C. Физический профиль MVP + «Геокалибровка» в Phase 1.5 (выбран)** | **D.** Без геопроекции hop'ов в MVP: только список |
|---|---|---|---|---|
| Честность по точности | Высокая, **если** методика верна. Правильность — статистическое утверждение на hold-out: ≈ 20 порогов `[E]` и n ≥ 100 на пару. К старту 1b это ещё не набрано | Высокая для оставшихся оснований. Те же статистические допущения | **Высокая по построению.** Диск — верхняя физическая граница от probe, чья позиция задана провайдером облака `[V]`. IXP — факт адреса, rDNS — сырой факт, остальное — список. Ни одного параметра правильности `[E]`, кроме U_anchor для не-AWS | Максимальная |
| Механизмы в MVP | Эталон E1–E5, hold-out, `k_m`, стратификация, классификация IXP, проверка probe по ориентирам с U_probe, допуск правил rDNS, область валидности, доказанные промахи, непрерывная проверка с окном 90 дней, целевые ping'и, под-бакет системных тестов, системная политика целей, парк VM — **≈ 14** | Те же, кроме U_probe, допуска правил и парка, — **≈ 10**. Пользы мало: без `gross_floor` rDNS и IXP LAN не допускаются (их проверяла только проверка грубых ошибок). Машина калибровки обслуживает в основном DB-IP prior радиусом ≥ 200–300 км | Правило якоря по метаданным, таблица «регион → метро» (≈ 100–150 строк), формула RTT-границы, подписи, контрактный тест — **≈ 3**, все без статистики | 0 |
| Работы MVP | Как в ревизии 2 + R3: ≈ 2–2,6 ИМ геокалибровки внутри MVP (SP-05 и 1b) | ≈ 1,75–2,25 ИМ | **−1,75–2,25 ИМ против ревизии 2.** Срок MVP не меняется: освобождённое — запас Phase 0 и 1b (§7.7) | ≈ −2–2,5 ИМ |
| Деньги в месяц | + $50–100 (парк) + $1–3 (под-бакет) | + $1–3 | **0** | 0 |
| Внешние зависимости MVP | SP-01 (E3) или парк; письмо о системных тестах; n ≥ 100 по каждой паре за ≤ 90 дней | SP-01 (E3) — без него якорей, кроме облачных, нет; n ≥ 100 | **Только G0-2** — письмо Globalping, которое нужно и так | G0-2 |
| Риск расписания | G0-5 (неделя 8) зависит от методики и ответа SP-01; перегрузка роли routing в Phase 0 (рецензия R3, §7) | Тот же, чуть меньше | **Снят:** G0-5 проверяет теги, таблицу и тест; SP-05 ≈ 0,5–0,75 ИМ | Снят |
| Покрытие дисками в 1b | Наибольшее (rDNS, IXP, DB-IP prior), но только после набора n по паре | Среднее | **Низкое:** hop'ы в пределах ≈ 1–2 мс от облачных probes-якорей; остальные — списком (11.2 №32) | Нет |
| Закрывает R3-1 / R3-2 | Да | R3-1 — да; R3-2 — да для `gross_floor`, нет для DB-IP prior вне области валидности | **Да:** непроверенных оснований в MVP нет | Да |
| Методика калибровки | Внутри MVP, без отдельной строки | Внутри MVP | **Phase 1.5:** ≈ 2–2,6 ИМ, gate G1.5-geo, условия №25, №27–29, строка §8.1. Методика сохранена и исправлена по R3-1…R3-5 заранее | Phase 1.5 |

**Почему C:**
1. **Честность.** Правильность диска в C не зависит от инженерных порогов и размера выборки. RTT-граница верхняя по физике, позиция якоря задана провайдером облака. В A и B правильность — статистическое утверждение, которое к старту 1b ещё не проверено на прод-данных.
2. **Минимальная сложность.** C убирает из MVP около десяти механизмов и добавляет три простых, без статистики.
3. **Калибровка не превращается в исследовательский проект внутри MVP.** У неё явное место: строка Phase 1.5 (§7.6), ИМ (§7.7), деньги (§8.1, условие №29), gate G1.5-geo. Phase 1.5 начинается с уже исправленной методики. Её вход — сводки MTR 1b и отчёт о покрытии, отдельного сбора в MVP нет.
4. **Расписание.** C снимает главный риск Phase 0, который назвал рецензент (перегрузка роли routing), и зависимость G0-5 от ответа SP-01 по E3.
5. **D отвергнут:** C отличается от него на одну таблицу и одну формулу, но даёт верные по физике диски у probe и подписи IXP из данных, которые MVP и так получает (MTR, IX-F).

**Цена C:**
- покрытие дисками в MVP низкое (11.2 №32, риск №8);
- hop'ы LAN IXP остаются без позиции даже у локальных участников;
- геопроекция 1b — скорее «список hop'ов с подсказками и несколькими дисками у старта», чем карта пути.

Это сознательный обмен: честная грубость вместо непроверенной точности.

### Изменения по замечаниям

| Замечание | Изменение |
|---|---|
| **R3-1** (major). Проверка позиции probe не доказывает город; город может задать владелец; без E3 нет проверенных probes; проверка привязана к кортежу | **Профиль MVP** (§5.6):<br>• probe-якорь — системный тег облачного региона и провайдера `[V]` + ASN провайдера по RIB + заявленный город в пределах U_anchor = 100 км от метро региона;<br>• позиция — метро региона по таблице из документации провайдеров;<br>• остальные probes — «заявленная позиция» без дисков (`GEO_PROBE_POSITION_UNVERIFIED`).<br>**MVP не зависит от E3** (§6.3).<br>**Калиброванный профиль** (§5.6 п. 6):<br>• якорь по тегу или по положительному доказательству города (RTT_min ≤ 1 мс до ориентира в метро);<br>• U_probe — пересечение дисков, а не константа 50 км; U_probe > 100 км → probe не используется;<br>• кортеж с разными профилями RTT — непроверенный;<br>• ≥ 6 ориентиров — только фильтр грубых ошибок; согласованность ≤ 5 мс снята.<br>**Парк ориентиров** — Phase 1.5 по условию №29, строка §8.1 (0 в MVP).<br>**11.2 №22** — ручная правка владельца `[V]`; новые №31, №32.<br>→ §5.1, §5.6, §5.7, §6.1, §6.3, §7.1, §7.3, §7.6, §7.7, §8.1; D-19…D-22, D-30 |
| **R3-2** (major). Проверка грубых ошибок подтверждает 500 км, а рисует 150 км; правила rDNS вне эталона без проверки | **В MVP** нет ни `gross_floor`, ни позиции по rDNS (сырой PTR); контрактный тест это проверяет (§2.6).<br>**В калиброванном профиле:**<br>• попадание E2/E4 ≤ `r_gross` + `r_ref` ≈ 300 км; 500 км — метрика отчёта; пара, проходящая только при 500 км, исключается;<br>• допуск правила rDNS после m ≈ 5–10 исходов;<br>• hold-out для rDNS группами по правилу;<br>• область валидности (`GEO_METHOD_NOT_VALIDATED`);<br>• целевые ping'и — в первую очередь по правилам без доказательств.<br>→ §5.6, §5.7, D-21, D-22, D-30, 11.2 №25 |
| **R3-3** (minor). Промах E5 не доказывает расстояние; «не определено ≤ 25%» отключает IXP LAN | Промах — при ≥ 2 probes из разных AS. Доказанные и подозреваемые промахи раздельно, порог — по доказанным. Для `ixp_lan_ixf` условие допуска — позиции probe и E2/E4, E5 — мониторинг, предел 25% не применяется (§5.6, D-22) |
| **R3-4** (minor). `r_ref` E1 занижен | `r_ref` E1 = max(метро; 100 км × RTT_min + U_probe); проверяются радиусы ≥ 2 · `r_ref` (§5.6, D-22) |
| **R3-5** (minor). Формулы шагов 1 и 2 неполны | Шаг 1: max(площадки; d(probe, площадка) + 100 км × RTT_min + U_probe). Шаг 2: 100 км × RTT_min + U_probe (§5.6, D-22). Профиль MVP: 100 км × RTT_min + U_anchor с центром в probe |
| **R3-6** (minor). Ложные срабатывания `UNCONFIRMED_HOP_AS` | AS(A) и origin AS цели не помечаются; исключение из выравнивания — только по шаблону A–X–B; иначе — только пониженный M; «один раз» — один отрезок в один hop (§5.5, D-11) |
| **R3-7** (minor). Системные тесты и TargetPolicy, письмо Globalping | В MVP системных тестов нет. Под-бакет Phase 1.5 — только с профилем системной политики целей (§5.5, D-11). Письмо Globalping дополнено пунктами (а)–(в) (§6.3). Детали — `11-security.md`, `07-api-design.md` |
| **R3-8** (nit). Хвосты согласованности | §4.4: `DATA_REBUILDING`, `GEO_PROBE_POSITION_UNVERIFIED`, `GEO_METHOD_NOT_VALIDATED`; строка IR-4 — `link_geo_hint`; 11.2 №22 |
| Бюджет и сроки | **До публичной беты срок и ИМ не меняются:** ≈ 7–8 мес. и 32–37,5 ИМ базово; ≈ 8–9,5 мес. и 37–45 ИМ с резервом.<br>Работы MVP по геолокации сокращаются на ≈ 1,75–2,25 ИМ:<br>• ≈ 0,5 — запас Phase 0 против перегрузки роли routing;<br>• ≈ 0,25–0,5 — UX честного профиля;<br>• остаток — видимый запас 1b.<br>Из резерва на работы ревизий остаётся только lineage ≈ 0,5–1 ИМ (≈ 7–20%). Лестница сокращений — ≈ 4–4,5 ИМ: ступень 4 применена по построению.<br>**Phase 1.5:** ≈ 3–4 мес. и ≈ 11–16,6 ИМ, включая «Геокалибровку» ≈ 2–2,6 ИМ.<br>**Инфраструктура MVP** — без изменений. Phase 1.5 — парк ориентиров ≈ $50–100 в месяц по условию №29 и под-бакет ≈ $1–3 в месяц (§7.7, §8.1, D-19, D-20) |
| Реестры | **Реестр решений:** пометка R3 у D-11, D-19, D-20, D-21, D-22, D-30; новых решений нет.<br>**Реестр возражений:** 169 = 157 принято + 12 частично + 0 отклонено; добавлен раздел 10.14; строки IR-4, IR-5, GEOSPATIAL-5, FR-2, R2-1 дополнены.<br>**Остальное:**<br>• §0 — строка 17; «Метод» — п. 8;<br>• 11.1 — условия №7, №25, №27, №28 и новое №29;<br>• 11.2 — №22, №25, №28–30 и новые №31, №32;<br>• 11.3 — риски №4 и №8 |

**Что сознательно не менялось:**
- архитектура, модули, контракты, решения C-01, C-02, C-07′, состав 1a, срок и ИМ до публичной беты;
- три типа маршрута по-прежнему раздельны. Тег облачного региона и подпись IXP — входы геопроекции `measured`; логический путь географию из них не получает;
- схема `hop_geo` (`radius_basis` ∈ {`calibrated`, `rtt_bound`, `gross_floor`}) и таблицы калибровки: в MVP используется только `rtt_bound`, остальное заполняется в Phase 1.5;
- методика ревизий 1 и 2 **не удалена**. Она переведена в калиброванный профиль Phase 1.5 и исправлена по R3-1…R3-5, чтобы Phase 1.5 начинался с корректного текста.

**Отступления от рекомендаций рецензента:**
- R3-1 и R3-2 в MVP закрыты **не добавлением механизмов, а удалением непроверенных оснований**. Механизмы рецензента приняты для Phase 1.5 (ТЗ §12 п. 3);
- парк ориентиров — не в MVP, а в Phase 1.5 по условию №29;
- hop LAN IXP в MVP не позиционируется вовсе, даже как `local`. Это строже рекомендации: классификация участников и E5 для MVP не нужны;
- R3-3…R3-6 исправлены сразу, а не при написании Stage 5: тело документа не должно расходиться с реестром (урок R2-4).

Отказ во всех случаях консервативный: hop без диска или в списке, но не ложная точность.

**Указания для Stage 5:**
- `08-network-routing-engine.md` описывает оба профиля и gate G1.5-geo;
- `12-mvp-roadmap.md` — строка Phase 1.5 «Геокалибровка» (≈ 2–2,6 ИМ) с владельцем (geospatial) и исполнителем (routing) и строка SP-05 профиля MVP с исполнителем (routing; ревью — geospatial и архитектор). Рецензент R3 (§7) просил назвать исполнителя геолокационной части SP-05 явно;
- `15-risks-and-limitations.md` — отчёт о покрытии профиля MVP (11.2 №32) и цена C (выше);
- README Stage 5 — приоритет реестров 10.12–10.14 над текстом разделов.

**Остаточные риски после ревизии 3** — все с условием пересмотра или местом в плане:
- низкое покрытие дисками в MVP — риск №8, 11.2 №32, ранний старт «Геокалибровки» по контрольной точке;
- присвоение тега облачного региона (Local Zones, правка системных тегов) — 11.2 №31, письмо Globalping (в);
- U_anchor для GCP, Azure и OCI — `[E]`, SP-05 (11.2 №22, №25);
- оценка пакета «Геокалибровка» и Phase 1.5 — `[E]` (11.2 №26);
- парк ориентиров — условие №29.

---

## Ревизия 4

| Поле | Значение |
|---|---|
| Дата | 2026-12-15 (Stage 6) |
| Основание | Замечания авторов Stage 5 к утверждённым решениям: `15-risks-and-limitations.md` §7 (73 замечания, сводная классификация) и §8 (IR15-1…IR15-8); `stage5/stage5-writer-issues.json` (157 записей с дублями); разделы «Замечания к утверждённым решениям» документов 00–16; места ADF, отставшие от R3 (`stage4/handoff-digest.md` §0, §10) |
| Итог | **Все major закрыты решениями, а не перенесены в Phase 0.** Где нужен внешний факт, принято решение по умолчанию и описана ветка (условия №36–40). Реестр 10.15: 84 позиции — принято 57, частично 4, уточнение 3, документация 19, закрыто 1, отклонено 0. Тело документа синхронизировано с ревизией 3. Новых решений D-xx нет; новых компонентов в MVP нет, компонент `rpki-rp` из Stage 5 не принят. **Часть 2** (финальный аудит Stage 6, реестр 10.16, 43 позиции) — в конце раздела; она меняет площадку, последовательность релизов, сроки, ИМ и бюджет |
| Проверка фактов | WebFetch: Cloudflare Cache-Control и CDN-Cache-Control `[V]`; архив RPKI RIPE NCC `[V]`; руководство Routinator `[V]`; реестр IANA AS Numbers `[V]`. Context7: Kamal `ssh.proxy_command` `[V]`. Подробности — раздел «Метод», п. 9. Serena не применялась: правится только Markdown |

### Изменения по группам

| Группа | Изменение | Замечания |
|---|---|---|
| **Контракт API** | `route_id` обратим (`r1.<base64url(spec)>.<release_id>`; `m.<measurement_id>.<result_index>`), хранилища спецификаций нет. `GET /v1/routes` одинаков для всех: `measured` — `ready` для курируемых целей, иначе `unavailable(MEASUREMENT_NOT_REQUESTED)`. `meta.dataset_version` = `release_id` выпуска `data_release`. `policy_epoch` — в ETag, `meta`, ключе слоя L1. Карточки B/C — `private`, без CDN. `Idempotency-Key` — только на создающих POST. `rejected` — только после приёма. Маршрутизация origin — `/v1/*`, `/auth/*`, `/readyz`, `/health/data`. `GET /v1/prefixes/{network}/{length}`; `GET /v1/me/measurements`. Новые коды: `ENDPOINT_UNRESOLVABLE`, `ENDPOINT_NOT_POSITIONED`, `NO_VANTAGE_FOR_SUBSTITUTION`, `MEASUREMENT_NOT_REQUESTED`, `TARGET_RATE_LIMITED`; транспортные коды — отдельный словарь 07 | S5-06, S5-33, S5-47…S5-57, S5-59 |
| **Кеш и деградация** | CDN-TTL — только `Cloudflare-CDN-Cache-Control` (`max-age`, SWR 60 с, `stale-if-error` ≤ 4 ч); браузеру — `public, max-age=0` + ETag; `s-maxage` и Always Online не используются `[V]`. Канонический манифест — `current.json` в R2; при недоступном origin карта работает, кешированные ответы — до 4 ч. Тест отзыва — и через кеши | S5-30, S5-32, S5-51, IR15-3 |
| **Egress и сеть** | Прямого выхода нет ни у одного контейнера; HTTP(S) — Squid с allowlist на роль; не-HTTP исключения — `cloudflared`, pgBackRest. Роли `rpki-rp` нет: VRP — суточный архив RIPE NCC. SSH — Cloudflare Access по существующему Tunnel; Compose — dev, Kamal — staging и prod | S5-31, S5-70 |
| **Доступность** | SLA в MVP нет. Внутренний SLO origin API — 99,0% / 30 дней `[E]`, выведен из RTO; SLI, multiwindow burn rate (14,4× / 6×), статические пороги — страховка | S5-38, IR15-4 |
| **Данные** | `display_scope` — множество; UNLOGGED-указатель `current_rib_version` с реестром и сверкой; «цель в RIB» и IP→AS — по `prefix_origin`; `prefix_origin.valid tstzrange`; ключ hop'а с `result_index`; `path_epoch` хранит путь; `asns int[]` + bogon-фильтр IANA; `btree_gist` без `inet`/`cidr`; сущности `rpki_vrp`, `ip_geo_dbip`, `cloud_region_metro`, `data_release`, `license_policy_state`; сводка измерений без `user_id`, связь ≤ 12 мес.; бэкапы 14 дней; QA читает prod только на чтение | S5-08, S5-15, S5-26, S5-33, S5-60…S5-65, S5-74 |
| **Маршруты и гео** | Город в сравнении 1b — метро якоря, одноплощадочный IXP, B по geo-IP. Стартовый B: S3 0,90, S4 0,85. G — только в confidence узла. T½ RIB-вида — 24 ч. `TIME_WINDOW_MISMATCH` для смешанной пары — 16 ч. Кабельные кандидаты — после G1.5-geo. Граничные случаи `UNCONFIRMED_HOP_AS`. PTR — из Globalping. Позиция концов логической дуги; дуга — только при `pos` обоих. S4 — свёрнутая строка. K5 и предпочтение probe-якоря | S5-01…S5-07, S5-12, S5-19, S5-66, S5-67, IR15-1 |
| **План и команда** | G0-1a — неделя 1, G0-1b — неделя 8; G0-1 — условие публичного `measured`. Сроки всех gate'ов. Заморозка 1a — середина 1a. «Запас Phase 0» ≈ 1,8–2,8 ИМ. Роль geospatial — архитектор в Phase 0, 0,5 FTE в 1.5; архитектор в 1a/1b — внутри backend/data; дизайнер 0,25 FTE в 1b. SP-05 до G0-2 — внутренние R&D. Договор с юристом — до старта Phase 0. Пороги метрик — середина 1a; выборка G0-8 | S5-13, S5-14, S5-71, S5-73, IR15-2, IR15-7, IR15-8 |
| **Стек** | Условие №15 (sdist pytricia, glibc ≥ 2.38). Граф — rustworkx или компактный CSR. Нативный ingest — №18 → №6 → №30. PostGIS, GEOS, PROJ — в реестре лицензий. BGPKIT Broker и IP2Location LITE — в §6.1. Ветка Protomaps. CPX недоступны → другие классы Hetzner, затем DO | S5-16, S5-18, S5-22, S5-24…S5-28, S5-69, IR15-5 |
| **Бизнес** | Потолок на MAU — при MAU ≥ ≈ 3 тыс.; SLA, подписка, лимиты платных планов — ADR до гейта; пожертвования — после юриста; срок платных функций — условие | S5-72 |
| **Синхронизация с R3** | §2.2 BC5, §2.4 п. 3.3, 10.2 ROUTING-10, 10.1 IR-12, «Ревизия 1» FR-2, §11.3 риск 8, D-20 и §7.7 «эталон SP-05», G0-9 «остаётся в `qa_pdb`», §6.3 объём системных тестов, D-01 / §2.2 / §8.3 «роль на модуль», сводка §9 C-07 → C-07′ | S5-17, S5-34, S5-35, S5-39…S5-42, S5-45 |

### Бюджет, сроки и ИМ

**Заменено частью 2 (раздел «Часть 2: финальный аудит Stage 6», S6-01, S6-34…S6-38): срок, ИМ и бюджет меняются.** Текст ниже — состояние после части 1.

**До публичной беты не меняются:** ≈ 7–8 мес. и 32–37,5 ИМ базово; ≈ 8–9,5 мес. и 37–45 ИМ с резервом; инфраструктура ≈ 160–260 USD/мес. Изменения:
- **ставка ИМ** — допущение 8–12 тыс. USD за ИМ `[E]`: с резервом ≈ $0,30–0,54 млн; Phase 1.5 ≈ $0,09–0,20 млн (§7.7, D-20);
- **дизайнер 0,25 FTE в 1b** — вне ИМ инженеров, ≈ 0,6–0,75 человеко-мес. (§7.7);
- **потолок ≤ €0,075 на MAU** — только при MAU ≥ ≈ 3 тыс. (§8.1, D-20);
- **условные ветки**, в базу не входят: data-VM 32 ГБ ≈ +$30–60/мес (№38); сборка basemap ≈ $5–20 за квартал (№37); Tailscale — тариф `[U]` (№40); relying party RPKI — +0,75 ГБ RAM app-VM (№36) (§8.1);
- «запас Phase 0» ≈ 1,8–2,8 ИМ назван явно; роль geospatial в Phase 0 (≈ 0,2 ИМ) — из него (§7.7).

### Реестры

- **Реестр решений:** пометка R4 у D-01…D-27, D-29…D-31 (D-28 — без изменений); новых решений нет.
- **Реестр возражений:** итог 169 не меняется; добавлен раздел 10.15 (84 позиции). Строки IR-12 и ROUTING-10 синхронизированы с ревизиями 1 и 3.
- **11.1:** условия №7, №9, №15, №16, №18 уточнены; новые №30–40.
- **11.2:** №4, №30, №32 уточнены; новые №33–37.
- **11.3:** риски №5 и №8 уточнены.
- **§0** — строка 18; «Метод» — п. 9; §4.4 — 5 кодов.

### Что сознательно не менялось

- Архитектура, модули, состав MVP 1a/1b, решения C-01…C-10, профиль геопроекции MVP и пакет «Геокалибровка».
- Три типа маршрута раздельны. Позиция конечных точек по geo-IP — вход логической дуги, но она подписана «по geo-IP, не проверено» и в метрики сравнения как география пути не входит.
- Срок, ИМ и базовый бюджет до публичной беты.

### Отступления от предложений авторов Stage 5

Все — в сторону упрощения при той же честности:
- `route_id` обратим вместо таблицы `route_spec` в слое L2 (S5-47);
- канонический манифест — `current.json` в R2, а не `/v1/map/layers` с резервной копией (S5-32);
- роли `rpki-rp` нет: суточный архив RIPE NCC через egress-proxy; RP — только ветка, и тоже без прямого выхода (S5-31);
- SSH — Cloudflare Access по уже существующему Tunnel вместо Tailscale (S5-70);
- `asns int[]` с bogon-фильтром IANA вместо `bigint[]` (S5-08);
- QA читает prod-таблицы `SELECT`-грантом вместо файловой передачи (S5-64);
- стартовый B для S4 — 0,85, а не 0,90 (S5-02);
- пожертвования — только после юриста (строже ADF §6.2 п. 4; S5-72);
- внешний пен-тест — до Phase 3, в MVP — самооценка ASVS L1 (S5-75).

### Указания для авторов документов (Stage 6)

Полный список «документ → раздел → формулировка» передаётся оркестратору вместе с реестром 10.15 (колонка «документ-владелец»). Главное:
- **07** — контракт `route_id`, статусы `RouteSet`, `policy_epoch`, заголовки кеша, 5 кодов, транспортный словарь, `Idempotency-Key`, `/v1/prefixes/{network}/{length}`, `/v1/me/measurements`;
- **05, 10, 11** — правило egress, состав ролей без `rpki-rp`, VRP из архива, SSH через Access, pgBackRest в образе PG, бэкапы 14 дней, реестр субпроцессоров, SLO 99,0% и алерты;
- **06** — `display_scope` как множество, UNLOGGED-указатель, `data_release`, `license_policy_state`, `rpki_vrp`, `cloud_region_metro`, `prefix_id`, `tstzrange`, `result_index`, `path_epoch`, сроки хранения;
- **08, 09** — город в сравнении, B для S3/S4, G вне `score`, T½, `TIME_WINDOW_MISMATCH`, кабельные кандидаты, `pos` концов и правило дуги, S4, лимит по линиям, K5;
- **12, 13, 00, 02** — сроки gate'ов, G0-1a/G0-1b, ставки ролей, заморозка 1a, ставка ИМ, потолок на MAU, пожертвования, пороги метрик, G0-8;
- **14, 15, 16, 04, 03, 01, README** — R4 в реестре решений, условия №30–40, 11.2 №33–37, IR15 закрыты, бюджеты 16 §3.1 приняты, 169 + 10.15, приоритет реестров 10.12–10.15.

### Остаточные риски после ревизии 4

Все — с условием пересмотра или проверкой в Phase 0:
- условия архива VRP RIPE NCC и ARIN RPA — 11.2 №33, условие №36;
- поведение Cloudflare при недоступном Tunnel и ETag при сжатии — 11.2 №34 (SP-04);
- SSH через Cloudflare Access и Kamal — 11.2 №35, условие №40;
- память data-VM в окне сборки — G0-10, условие №38;
- SLO 99,0% и частота инцидентов — инженерная оценка `[E]`, пересмотр по первым 90 дням 1b;
- срок связи «пользователь — измерение» 12 мес. и бэкапы 14 дней — подтверждает юрист (SP-09, SP-01).

### Часть 2: финальный аудит Stage 6

| Поле | Значение |
|---|---|
| Дата | 2026-12-15 (Stage 6) |
| Основание | Отчёты 11 аудиторов Stage 6 (`research/stage6/audit-*.md`): холистическая линза независимого рецензента (IR6), tech lead (TL), числа (NUM), модель (MODEL), Mermaid и ТЗ (TZ), безопасность (SEC), производительность (PERF), геопроекция (GEO), скептик MVP (SKP). В часть 2 вошли 43 замечания, требующие решения или изменения ADF |
| Итог | Реестр 10.16: 43 позиции — принято 37, частично 3, закрыто частью 1 — 3, отклонено 0. Blocker S6-08 и все major закрыты решениями. **В отличие от части 1, срок, ИМ и бюджет меняются** (раздел «Бюджет, сроки и ИМ» ниже заменяет одноимённый раздел части 1). Новых D-xx нет; пометка R4.2 — у D-02, D-05, D-06, D-08, D-09, D-11, D-13, D-15…D-22, D-24…D-26, D-29…D-31 |
| Проверка фактов | WebFetch: Hetzner Cloud (все линейки), AX42, DigitalOcean, GitHub (OIDC, PKCE), Cloudflare (`CF-Connecting-IP`), Sentry, Healthchecks `[V]`; WebSearch: Cloudflare Workers Cache API `[V]`. Подробно — «Метод», п. 10. Context7 не применялся (фактов об API библиотек нет). Serena не применялась: правится только Markdown |

#### Изменения по группам

| Группа | Изменение | Замечания |
|---|---|---|
| **Площадка и бюджет** | Вся линейка Hetzner Cloud недоступна `[V]` → prod — 2 × AX42 (64 ГБ) в одном парке, vSwitch или WireGuard; staging 24/7, restore-test (он же репетиция DR) и DR — DigitalOcean; эфемерной ingest-VM нет; app и data — всегда в одной площадке. Инфраструктура ≈ 350–470 USD/мес (строка «Инструменты разработки и SaaS», Sentry Team, Healthchecks Business, staging 24/7); ветка — всё на DO ≈ 270–370 | S6-01, S6-07, S6-38 |
| **План и последовательность** | «Атлас сначала»: публичный атлас — конец 1a, публичный `measured` — конец 1b; SP-02 и SP-05 — первая половина 1a, G0-3 и G0-5 — середина 1a; walking skeleton Phase 0 — SP-03 и SP-04. G0-1a — предусловие T0 («чек-лист дня 0»). Ветка G0-7 блокирует любой публичный запуск; G0-7 → G0-6. Решения по контракту маршрута приняты до T0 | S6-08, S6-10, S6-11, S6-37 |
| **Сметы и ёмкость** | Сметы по работам и ролям (12 §6–§7); ИМ календарные; ёмкость × a (0,88) × (1 − KTLO); архитектор 1,0 FTE (0,5 код + 0,5 техлид), devops 1,0 FTE (0,75 + 0,25 безопасность), QA данных 0,25 с 1a; P50/P80 вместо «резерва 15–20%»; буфер P50→P80 с поимённым расходом | S6-03, S6-04, S6-14, S6-34…S6-36, S6-42 |
| **Эксплуатация** | Дежурство — рабочие часы + best effort, автоматика вне часов; круглосуточно — канал безопасности `measured` (≤ 12 ч `[E]`). Учения RB-05…RB-07 — до атласа, RB-08 — до `measured`, полный RB-06 — затем ежеквартально, прочие runbook'и — настольный разбор. KTLO ≈ 5% / 10–15% / 20% | S6-03, S6-04 |
| **Gate'ы и критерии** | Единые тексты G0-4 и G0-10 (стенд — prod-хосты; устройства; модель тайловых запросов; граф → №22, GCRA → №5). «Сборка» — от скачивания до смены указателя, порог 30, цель 25 мин. G0-5 — порог K5 ≥ 20% для UX дисков. Критерии выхода: 1a — правильность ядра и публичный периметр; 1b — синтетические сценарии sweep, модель очереди, K5 | S6-09, S6-13, S6-26, S6-32, S6-33, S6-39, S6-42 |
| **Карта инфраструктуры** | Класс `open-osm-*` (ЦОД и станции высадки из OSM, ODbL, «неполно») — с 1a при любом исходе G0-6 и G0-9; комбинированный сценарий — go/pivot на контрольной точке №1; явный состав карты в 00 и 12 | S6-02, S6-19 |
| **Измерения и безопасность** | Порядок ворот: …opt-out → абонентские (без PTR) → квоты → sweep → кеш → лимиты на цель → бюджет; лимиты считают только обращения к провайдеру; ASN — ≤ 30% ёмкости. Сглаживающий GCRA, admission > 60 с, TTL 90 с, сквозной SLO. GitHub — OAuth 2.0 + PKCE. CSRF-токен только при сессии. DSAR-минимум, автор snapshot'а и hide. IP клиента — same-zone `CF-Connecting-IP`, Tunnel-hostname закрыт секретом | S6-05, S6-16, S6-17, S6-20…S6-24, S6-27 |
| **Производительность** | Hit тайлов — счётчики Worker (Workers Analytics Engine), порог 90% везде; распределённый генератор; триггер Valkey по CPU PG — вне окон ingest | S6-25, S6-28 |
| **Маршруты, confidence, гео** | Confidence Score в MVP — таблица правил, без `score`; числовой индекс — Phase 2 (№41). Метрики сравнения: доступность — 1b, длина — 1.5, стабильность — 2. Диск `rtt_bound` — для любого hop'а, включая IXP. `GEO_RADIUS_TOO_LARGE` — по радиусу с U_anchor. Контрактный тест — точное значение радиуса и центра, золотой набор | S6-15, S6-18, S6-29…S6-31, S6-41 |
| **Сокращения MVP** | `path_epoch` — Phase 2 backfill; RU-каталог — после заморозки и G0-1b; авторежим экономии — по замерам; fitness-функции — поэтапно | S6-40, S6-43 |
| **Процесс** | Правило статуса уточнений Stage 5; ратифицированы Squid, OpenTofu + cloud-init, `@turf/*` 7.5.1, помесячные секции `measurement_hop` | S6-06, S6-12 |

#### Бюджет, сроки и ИМ (заменяет раздел части 1)

| Величина | Было (ревизия 4, ч. 1) | Стало (ревизия 4, ч. 2) `[E]` |
|---|---|---|
| Первый публичный релиз | публичная бета с `measured`, ≈ 8–9,5 мес. с резервом | **публичный атлас: P50 ≈ 6 мес., P80 ≈ 6,5 мес. от T0** |
| Публичный `measured` | ≈ 8–9,5 мес. с резервом | **P50 ≈ 9–9,5 мес., P80 ≈ 10 мес. от T0** |
| ИМ до публичного `measured` | 32–37,5 базово, 37–45 с резервом | **P50 ≈ 50, P80 ≈ 55** (календарные) |
| Деньги команды (8–12 тыс. USD/ИМ) | ≈ $0,30–0,54 млн | **≈ $0,40–0,66 млн** |
| Команда 1a/1b, FTE инженеров | 4,75 (+ QA 0,25 в 1b) | **5,75**: архитектор 1,0, backend/data 1,0, routing 1,0, frontend 1,5, devops 0,75 + безопасность 0,25, QA данных 0,25 |
| Резерв | 15–20% (5–7,5 ИМ) | буфер P50→P80 ≈ 0,75 мес. ≈ 5 ИМ, расход поимённо |
| Phase 1.5 / 2 / 3 | 3–4 / 5–7 / 6–9 мес. | ≈ 4–6 / 7–10 / 8,5–13 мес.; ИМ ≈ 16–24 / 28–50 / 43–77 |
| Платные функции | ≥ ≈ 16–20,5 мес. | ≥ ≈ 20–26 мес. от T0 (по гейту и G0-1b) |
| Инфраструктура | ≈ 160–260 USD/мес | **≈ 350–470 USD/мес**, разово ≈ $110; ветка «всё на DO» ≈ 270–370 |
| Порог предупреждения по расходам | > 1,5 × 260 ≈ 390 | > 1,5 × 470 ≈ 700 |
| Потолок на MAU | при MAU ≥ ≈ 3 тыс. | при MAU ≥ ≈ 6 тыс. |
| С 3 инженерами | ≈ 11,5–14 мес. с резервом | ≈ 13,5–15 мес. до публичного `measured` (P50–P80) |

Рост объясняется (§7.7): техлид 0,5 FTE считается (≈ +3,6 ИМ), devops +0,25 (≈ +1,8), QA с 1a (≈ +1), коэффициент a (≈ +5), KTLO (≈ +1,5), переоценка 1a по работам (≈ +3); сокращения S6-40, S6-41, S6-43 (≈ −1,25…−2,5). Оценки калибруются на контрольной точке №1 по фактической скорости walking skeleton.

#### Реестры

- **Реестр решений:** пометка R4.2 у D-02, D-05, D-06, D-08, D-09, D-11, D-13, D-15…D-22, D-24…D-26, D-29…D-31; новых решений нет.
- **Реестр возражений:** итог 169 не меняется; добавлен раздел 10.16 (43 позиции).
- **11.1:** условия №3, №5, №6, №16, №17, №18, №23, №24, №29, №38 уточнены; новые №41–43.
- **11.2:** новые №38–43.
- **11.3:** риски №5 и №6 уточнены.
- **§0** — строка 19; «Метод» — п. 10; §1 — хостинг, аутентификация, сеть, геометрия, бэкапы.

#### Правило статуса уточнений Stage 5 (S6-12)

Уточнение Stage 5 в документах 00–16 действует, если не противоречит ADF: тексту, реестрам 10.12–10.16 и разделам «Ревизия N». При противоречии действует ADF; явно ратифицированные и исключения записываются в реестр 10.16.
- **Ратифицированы:** Squid; OpenTofu + cloud-init (выделенные хосты — bootstrap-скрипт); `@turf/*` 7.5.1; помесячное секционирование `measurement_hop` (S6-06); UNLOGGED-указатель `current_rib_version` (S5-62); имена задач procrastinate и каналов `NOTIFY` в 05 и 10.
- **Не действуют:** роль `rpki-rp` (S5-31); staging, эфемерная ingest-VM и restore-test на Hetzner Cloud CPX (S6-01); Tailscale как основной путь SSH (S5-70); численный индекс confidence и пороги score в MVP (S6-41).

#### Что сознательно не менялось

- Архитектура, модули, runtime-роли, контракт API ревизии 4, решения C-01…C-10, профиль геопроекции MVP и пакет «Геокалибровка».
- Состав MVP по функциям: атлас и `measured` остаются в MVP, меняется только порядок публичных релизов.
- Список «не снимается никогда» и лестница сокращений.
- SLA в MVP нет; SLO 99,0% и RTO ≤ 4 ч — цели (в рабочие часы).

#### Отступления от предложений аудиторов

Все — в сторону упрощения при той же честности:
- площадка — 2 × AX42 + DO, а не «всё на DO» (вариант (б) IR6-01) — ветка №16: 64 ГБ снимают риск памяти и эфемерную VM за ≈ +$60–80/мес (S6-01);
- devops — и +0,25 FTE, и сокращение контура, а не одно из двух (S6-03);
- DSAR — самообслуживание минимум + `privacy@`, без `/v1/me/export` и API отзыва согласий (S6-23);
- K6 не вводится, триггер №29 — на K5 (S6-33);
- интервалы `prefix_origin` и `as_adjacency` в 1a остаются, откладывается только `path_epoch` (S6-40);
- P50 1a ≈ 17,5 продуктивных ИМ — между пересчитанным планом и bottom-up SKP-01 (≈ 19,5); P80 — середина bottom-up (S6-34);
- `Idempotency-Key` на `POST /v1/snapshots` — необязателен, а не обязателен для анонимов с ключом по IP (S6-17);
- абонентские цели — без PTR, а не с PTR из кеша или предвычисления (S6-20).

#### Указания для авторов документов (Stage 6, часть 2)

Полный список «документ → раздел → формулировка» передаётся оркестратору вместе с реестром 10.16 (колонка «где исправлено, документ-владелец»). Главное:
- **00, 12, 13, 15, 02** — «атлас сначала», чек-лист дня 0 (T0), P50/P80, ИМ ≈ 50 / 55, команда 5,75 FTE, KTLO, длительности Phase 1.5–3, платные функции ≥ ≈ 20–26 мес., бюджет ≈ 350–470 USD, ветка G0-7, состав карты MVP (слой OSM), комбинированный сценарий G0-6 ∧ G0-9 (∧ G0-2), критерии выхода 1a и 1b;
- **10, 16, 04, 14, 05** — площадка 2 × AX42 + DO, IaC, staging 24/7, restore-test = репетиция DR, учения, дежурство, единые G0-4 и G0-10, «сборка», hit по счётчикам Worker, триггеры Valkey и №18, память по одному списку контейнеров, ратифицированные выборы;
- **07, 09, 11, 06** — порядок ворот, ASN-лимит, абонентские без PTR, сглаживающий лимитер и TTL 90 с, CSRF без сессии, `Idempotency-Key` на snapshots, DSAR-минимум, автор snapshot'а и hide, IP клиента через Worker, GitHub OAuth 2.0, метрики сравнения, `GEO_RADIUS_TOO_LARGE`, confidence без `score`;
- **08, 09, 15** — таблица правил confidence, диск у IXP-hop'а, контрактный тест с золотым набором, K5 и порог G0-5, триггер №29;
- **README, 14** — правило статуса уточнений Stage 5, приоритет реестров 10.12–10.16.

#### Остаточные риски после части 2

- заказ 2 × AX42 в одном парке и vSwitch — SP-11, неделя 1–2 (11.2 №38, условие №16);
- оценки сроков и ИМ — `[E]` средней уверенности; калибровка на контрольной точке №1;
- согласие заказчика на «атлас сначала» — день 0; при отказе — прежняя последовательность (§7.5);
- обязательства ODbL для слоя OSM — юрист в SP-01 (11.2 №41, условие №43);
- цена и сэмплирование Workers Analytics Engine — SP-04 (11.2 №39);
- инцидент вне рабочих часов может нарушить SLO 99,0% — пересмотр режима дежурств по первым 90 дням публичного периода.

## Ревизия 5 — план вдвоём (2026-12-15)

**Решение владельца проекта.** Проект реализуют двое: владелец и Claude. Проект некоммерческий, пока владелец не решит иначе. Действующий план исполнения — [`17-solo-plan.md`](../../17-solo-plan.md).

**Что меняется.** По составу работ, порядку, срокам, бюджету и инфраструктуре `17-solo-plan.md` важнее этого документа (R5 > R4). Упрощены решения:
- D-11 — перенесено на шаг 3;
- D-12 — старт с 10–30 сессий;
- D-13 и D-14 — только открытые источники;
- D-15 — один сервер, Docker Compose, без staging и DR-площадки;
- D-16 — бесплатные тарифы;
- D-17 и D-31 — оператор — владелец, без аккаунтов до шага 3;
- D-19 и D-20 — шаги 0–3 и бюджет ≈ 110–130 USD/мес после запуска;
- D-22 — калибровка не планируется;
- D-24 — без SLO, инженерные бюджеты сохраняются;
- D-25 — CI без staging;
- D-29 — учёт лицензий на уровне набора данных.

Таблица изменений и условия возврата к ревизии 4 — `17-solo-plan.md` §4.

**Подводные кабели (решение владельца 2026-12-20).** C-04 и G0-6 (лицензия TeleGeography) к плану вдвоём не применяются. Вместо «MVP без кабелей» — собственный каталог главных систем: факты из открытых источников, условные линии (`schematic`), отдельный класс `cables-*`, пометка «неполные данные». Кабельные кандидаты и `physical_inferred` по-прежнему не реализуются: каталог в расчёте маршрутов не участвует.

**Снимок Земли на карте (решение владельца 2026-12-22).** D-08: к классам PMTiles добавлен растровый `imagery-*` (NASA Blue Marble: Next Generation, июль 2004; WebP 512 px, z0–5, ≈ 10 МБ). Источник `nasa_blue_marble`, тот же fail-closed: отзыв убирает слой, остаётся векторная подложка. Класс `base` хранит только слои `earth`, `water`, `boundaries` со свойствами `kind` и `disputed` (z7 — 38 МБ вместо 191).

**Доступ к БД (решение владельца 2026-12-16).** §1 «Доступ к БД»: вместо SQLAlchemy 2.1 + psycopg — psycopg 3 async с `psycopg_pool` напрямую. Принцип одного драйвера (D-03) сохранён. FR-8 (11.2 №27) снимается: procrastinate получает `AsyncConnection` без посредника. Модули не открывают соединений в пути чтения: соединение даёт вызывающий (пул `api` через `Depends`, в CLI — своё соединение). SQLAlchemy остаётся только зависимостью Alembic.

**Воркер на шаге 1 (решение владельца 2026-12-17).** Локальные упрощения роли `worker-ingest` до шага 2 (17 §4, подробности — 10 §6.2а):
- D-02 — один процесс вместо `heavy` и `light`: очереди `ingest` и `default` в одном воркере; `concurrency=1` тяжёлых задач обеспечивает общая блокировка procrastinate `ingest-heavy`;
- D-04 — журнала `ingest_run` нет: состояние загрузок — `dataset_version` и `rib_version`, взаимное исключение — `pg_try_advisory_lock`; вторая сборка RIB-вида или топологии не ждёт первую, а сразу отказывает;
- D-12 — запасной источник набора путей при сбое цикла не подключён: сетевые сбои повторяются до 3 раз через 15 мин.

Пересматриваются на шаге 2 вместе с выкладкой на сервер.

**G0-4 по шагам (решение владельца 2026-12-17).** Единая редакция G0-4 (§7.1) не меняется, меняется только момент проверки. Пункт 1 (FPS, JS, память на устройствах) — приёмка шага 1 на desktop и одном телефоне; пройден 2026-12-17 без замера памяти, память и перечень устройств (iPhone SE, Android) — шаг 2. Пункт 2 (тайлы через Worker: hit ≥ 90 %, p95 edge ≤ 100 мс на S-tiles) — приёмка шага 2, когда появятся R2 и CDN. Ветвь «не пройден → план Б тайлов» остаётся. Подробности — 17 §4, журнал — `research/step1-g0-4.md`.

**Что не меняется.** Устройство компонентов (D-01…D-10, D-18, D-21, D-23, D-26…D-28, D-30), три типа маршрута, подстановка S0–S4, confidence в каждом ответе. Ревизии 1–4 остаются целевым состоянием для коммерческого запуска.

