# NetScope — handoff-digest: выжимка утверждённой архитектуры для авторов Stage 5

| Поле | Значение |
|---|---|
| Автор | netscope-principal-architect |
| Дата | 2026-12-15 |
| Назначение | Единые факты, числа и термины для 14 авторов документов Stage 5 (`docs/architecture/`) |
| Источник истины | `stage4/architecture-decisions-final.md` (далее **ADF**): approved, **ревизия 4** (Stage 6, 2026-12-15) |
| Статус | Справочник. Новых решений не вводит. При расхождении с ADF действует ADF, расхождение сообщается архитектору. Обновлён в Stage 6 по ревизии 4: раздел «Изменения ревизии 4» (части 1 и 2) и исправленные строки разделов 0–10. **Часть 2 (реестр ADF 10.16) имеет приоритет над числами разделов 5 и 7 этой выжимки.** Тело разделов 0–10 после Stage 6 — историческое там, где расходится с «Изменениями ревизии 4» (F6-01): действующие значения — в этом разделе и в ADF |
| Метод | ADF прочитан целиком (2 630 строк). Сверены `stage3/discussion-log.md` (C-01…C-10), три проверки `stage4/independent-review-final*.md` (§7–§8), `stage2/infra.md` §C и `stage2/routing.md` §A (частоты, квоты). Serena не применялась: правится только Markdown. Context7 не понадобился: новых фактов о библиотеках нет |

## 0. Правила чтения

1. **Приоритет:** реестры ADF 10.12–10.16 и разделы «Ревизия 1/2/3/4» (включая «Часть 2» ревизии 4) > текст разделов 1–9 ADF > отчёты Stage 2/3. **Уточнения Stage 5** в документах 00–16 действуют, если не противоречат ADF; ратифицированные и исключения — реестр 10.16 (S6-12). Из двух ревизий действует более поздняя: R4 > R3 > R2 > R1. Это правило повторяется в README Stage 5 (R2-4, указание R3).
2. Маркировку `[V]` / `[S]` / `[U]` / `[E]` переносить без изменений. Числа `[E]` — оценки, они калибруются в Phase 0 и не подаются как гарантии. Номера строк ADF указаны до ревизии 4; после неё строки сдвинулись (ADF — ≈ 2 940 строк), место ищется по заголовку.
3. **Места тела ADF, отстававшие от ревизии 3, синхронизированы в ревизии 4** (S5-40…S5-42, S5-17, S5-39). Список ниже — для сверки документов, которые успели перенести старый текст:
   - §2.2, строка BC5 (≈ стр. 121): «эталон и калибровка — Phase 0, кеши — 1b». После R3 `geo_reference`, `geo_method_calibration`, `ixp_member_locality`, `probe_position_check` и `calibration_pair` типа `geo` относятся к Phase 1.5. В 1b есть только `hop_geo` с `radius_basis = rtt_bound`;
   - §2.4 п. 3.3 (≈ стр. 176): «радиус допущенной пары; шаг IXP LAN для `local`». В MVP диск строится только по `rtt_bound` от probe-якоря, для IXP есть только подпись;
   - 10.2 ROUTING-10, «критерий SP-05 по 200 км»: метрика ≤ 200 км относится к калиброванному профилю (G1.5-geo);
   - 10.1 IR-12, «7–8,5 мес.»: действует база 7–8 мес. и 8–9,5 мес. с резервом (R1);
   - «Ревизия 1», FR-2, «`calibration_pair` типа `geo` с 1b»: перенесено в Phase 1.5 (R3);
   - §11.3, риск 8, «пороги — по первым 30 дням 1b»: так пересматриваются только пороги профиля MVP. Пороги калиброванного профиля — по первым 30 дням его работы (11.2 №25);
   - объём системных тестов: §5.5 и 11.2 №30 — ≈ 3–11 тыс. в месяц, у рецензента R3 — ≈ 4–13 тыс. С ревизии 4 письмо Globalping (§6.3) называет **потолок ≤ 5% ≈ 12,6 тыс.**, а не оценку; превышение — условие №28;
   - D-20 и §7.7 «эталонный набор SP-05 (≈ +0,5 ИМ)»: после R3 это запас Phase 0 против перегрузки роли routing;
   - G0-9 «PeeringDB остаётся в `qa_pdb`»: только если наполнение разрешено (R2-3), иначе не хранится;
   - D-01, §2.2, §8.3 «своя роль БД на модуль»: роль БД — на runtime-роль (FR-15(а)).
4. **Номера замечаний Stage 5.** В `15-risks-and-limitations.md` §7 замечания пронумерованы D-01…D-73 — это **не** решения D-01…D-31. В ADF и далее они — **S5-01…S5-73** с той же нумерацией (D-07 из 15 §7 = S5-07); S5-74…S5-76 — замечания авторов вне 15 §7; IR15-1…IR15-8 — без изменений (реестр ADF 10.15).

## Изменения ревизии 4 (Stage 6, реестр ADF 10.15)

Ревизия 4 закрывает замечания Stage 5 к утверждённым решениям. **Срок, ИМ и базовый бюджет до публичной беты не меняются.** Новых D-xx нет, новых компонентов в MVP нет. Ниже — все изменённые числа, термины, коды и правила; ссылки — номера S5 и IR15 реестра 10.15.

**API и контракт**

| Что | Было | Стало (ревизия 4) |
|---|---|---|
| `route_id` | `hash(канонический spec, dataset_version)`; хранилища spec нет | **Обратим, без хранилища:** логический — `r1.<base64url(канонический spec + ключ элемента)>.<release_id>`; измеренный — `m.<measurement_id>.<result_index>`. Выпуск удалён → пересчёт на текущем, `meta.superseded_route_id` (S5-47) |
| `meta.dataset_version` | версия данных (состав не задан) | `release_id` выпуска **`data_release`** (`rib_version`, `graph_version`, `source_versions`); справочники закрепляются в ближайшем выпуске. Граф перезагружается только при смене `graph_version` (S5-33) |
| `measured` в `GET /v1/routes` | статуса «не запрошено» нет | Ответ одинаков для всех: `ready` — только для курируемых целей, иначе `unavailable(MEASUREMENT_NOT_REQUESTED)` + `links.measure`. «Анонимам недоступно» — решение клиента по `GET /v1/me`. Личные измерения — `GET /v1/measurements/{id}`; `compare` с `m.`-id — только вошедшим, `private, no-store`, иначе 401 `AUTH_REQUIRED` (S5-48) |
| ETag | по `dataset_version` | `хеш(release_id, policy_epoch, нормализованный запрос)`; **`policy_epoch`** — в ETag, `meta.policy_epoch`, ключе слоя кеша L1; в `route_id` не входит (S5-50) |
| Карточки B/C (`ixps`, `facilities`, `cables`) | `s-maxage` | `private, max-age=60` + ETag, без CDN; потолок уникальных объектов — на origin (S5-49) |
| Snapshot | «иммутабелен» | иммутабельно содержимое; политика при каждом чтении; `Cache-Control: public, max-age=300` + `Cloudflare-CDN-Cache-Control: max-age=3600, stale-if-error=14400`; purge по `artifact_lineage` (S5-51) |
| `Idempotency-Key` | на всех POST | только `POST /v1/measurements`, `/v1/snapshots`, `/v1/opt-out-requests`; без ключа — `compare`, `hide`, `/auth/*` (S5-54) |
| Единый origin | `/v1/*` | на origin — ровно `/v1/*`, `/auth/*`, `/readyz`, `/health/data`; `/healthz`, `/metrics`, admin — не наружу (S5-52) |
| `rejected` | политика, opt-out, квота | отказ при приёме — синхронный Problem без ресурса (403/422/429); `rejected` — только после приёма (перепроверка, kill-switch, отказ провайдера) (S5-56) |
| Адрес B для prefix/ASN | «сервер выбирает» | `GET /v1/endpoints/resolve?purpose=measured` предлагает, пользователь подтверждает; POST — только литерал и перепроверка (S5-55) |
| Prefix в пути | `/v1/prefixes/{cidr}` (`%2F` `[U]`) | `GET /v1/prefixes/{network}/{length}`; U-05 снят (S5-59) |
| Новые эндпоинты | — | `GET /v1/me/measurements` (1b, `private, no-store`; «мои измерения», DSAR) (S5-57) |
| Ошибки | `code` не разделён | Problem `code` = доменный `reason_code` ∪ транспортные коды 07 §4.4 (`VALIDATION_ERROR`, `RATE_LIMITED`, `AUTH_REQUIRED`, `SERVICE_READ_ONLY` …); элементы данных — только `reason_code` (S5-53) |
| Новые `reason_code` | — | `ENDPOINT_UNRESOLVABLE` (422, FR-7), `ENDPOINT_NOT_POSITIONED`, `NO_VANTAGE_FOR_SUBSTITUTION`, `MEASUREMENT_NOT_REQUESTED`, `TARGET_RATE_LIMITED` (429 + `Retry-After`) (S5-06, S5-48, S5-53) |
| Лимиты на цель | 403 `POLICY_DENIED` | 429 `TARGET_RATE_LIMITED` + `Retry-After` до конца окна; sweep-эвристики — 403 `POLICY_DENIED` без `Retry-After` (S5-53) |

**Кеш Cloudflare и деградация (S5-30, S5-32)**
- CDN-TTL — **только** в `Cloudflare-CDN-Cache-Control`: публичные GET — `max-age=60–300, stale-while-revalidate=60, stale-if-error=14400`. Браузеру — `Cache-Control: public, max-age=0` + сильный ETag. **`s-maxage` не используется нигде** (на Cloudflare отключает SWR и `stale-if-error` `[V]`); **Always Online выключен** `[V]`; Cache Rules «eligible for cache» для публичных `/v1/*` GET. `stale-if-error` ≤ 4 ч = SLA снятия тайлов.
- **Канонический манифест — `current.json` в R2** (+ версии `manifest/<version>.json`); SPA читает только его через CDN (`max-age=60, stale-while-revalidate=60, stale-if-error=14400`). `GET /v1/map/layers` — та же запись в конверте API, SPA её не вызывает.
- Origin недоступен: карта и тайлы работают; закешированные публичные ответы — до 4 ч; поиск, новые маршруты, измерения, вход — нет (баннер). Read-only — флаг: изменяющие запросы → 503 `SERVICE_READ_ONLY`.
- Тест отзыва проходит путь доставки: CI (`policy_epoch`, ETag, `If-None-Match`, ключ L1) + учения через edge перед выходом 1a и раз в квартал (IR15-3). Контрактный тест: нет `s-maxage`.

**Egress, роли, сеть (S5-31, S5-70)**
- **Прямого выхода в интернет нет ни у одного контейнера.** HTTP(S) — через egress-proxy **Squid** с allowlist доменов **на роль**: источники данных — `worker-ingest`; провайдеры измерений — `worker-measure`; платформенные вызовы — роль, которой нужны (`api`: OIDC token endpoints, Turnstile siteverify, один DoH-резолвер, Sentry; `worker-*`: Sentry, Healthchecks, R2 и Hetzner OS по S3 API; `alloy`: Grafana Cloud). Не-HTTP исключения — только `cloudflared` (7844 к диапазонам Cloudflare) и pgBackRest (443 к двум S3-endpoint'ам; proxy в pgBackRest `[U]`). Новое исключение — только ADR.
- **Роли `rpki-rp` нет.** VRP — суточный снимок архива RIPE NCC `ftp.ripe.net/rpki/<tal>.tal/YYYY/MM/DD/` (`roas.csv.xz` или `output.json.xz`, `.sha256`), все 5 TAL `[V]`, через egress-proxy → `routing.rpki_vrp`; ROV — «по снимку VRP на дату D». Условия архива и ARIN RPA — SP-01 `[U]`. Ветка (условие №36) — Routinator только RRDP через `--rrdp-proxy`, без прямого выхода.
- **SSH** — Cloudflare Access через существующий Tunnel (data-VM — по приватной сети), Kamal `ssh.proxy_command` + `cloudflared access ssh`, CI — service token. WireGuard/overlay не нужен; ветка — Tailscale (№40).
- `postgres` — один контейнер с pgBackRest в кастомном образе; бэкапы — таймеры хоста через `docker exec`. Compose — только dev; Kamal — staging и prod. Деплой в окна ingest запрещён; №18 меряется вне окон деплоя.
- Бэкапы хранятся **14 дней** `[E]`; ключ data-VM к repo2 — без delete; `expire` repo2 — ежемесячный job CI. После restore удаление отозванных источников повторяется (S5-65).

**Доступность (S5-38, IR15-4)**
- **SLA в MVP нет** и до Phase 3 не обещается (платный SLA — после ADR о HA).
- Внутренний SLO: **origin API 99,0% за 30 дней** `[E]` = один DR-инцидент ≤ 4 ч (≈ 0,56%) + ≈ 3 ч прочих (≈ 0,44%). 99,5% / 99,9% Stage 2 отклонены.
- SLI: доля ответов `/v1/*` origin без 5xx (503 `DATA_REBUILDING` и read-only — ошибки); доля успешных проверок внешнего пробника `/readyz`.
- Алерты: multiwindow burn rate, `SLO_AVAIL_TARGET = 0,99`: page — 14,4× за 1 ч и 5 мин; ticket — 6× за 6 ч и 30 мин `[S]`; статические пороги 10 — страховка. Свежесть: ticket при `data_age` > 10 ч, page > 16 ч. RPO: отставание архива WAL > 15 мин.

**Данные (06)**

| Что | Стало |
|---|---|
| `display_scope` | **множество** ⊆ {`per_object`, `aggregate`, `bulk`} либо исключающее `none` / `internal`; вложенности нет (S5-15). `pdb-*` — при `bulk` ∈ `display_scope` |
| `current_rib_version` | **UNLOGGED-singleton** рядом с RIB-видом; реестр `rib_version` (logged) сверяется при старте `worker-ingest`: `published` без данных → `lost` + пересборка, `building` → удаление (S5-62) |
| «Цель в RIB», IP→AS hop'ов | по logged **`prefix_origin`** (открытые интервалы), работают при `DATA_REBUILDING`; `prefix_origin` старше 24 ч — fail-closed, 503 `DATA_REBUILDING` (S5-62). Правило IP→AS: IX-F → `prefix_origin` → iptoasn (D-10, D-11) |
| Публикация RIB-версии | `COPY` → индексы + **`ANALYZE`** → валидация → смена UNLOGGED-указателя + `data_release` → `NOTIFY` (S5-69) |
| `prefix_origin.valid` | `tstzrange` (8 ч); `as_adjacency.valid` — `daterange` (24 ч); ключ интервальных таблиц — `prefix_id bigint` (S5-60, S5-26) |
| `btree_gist` | разрешён только по `bigint`/`int` и диапазонам, **никогда** по `inet`/`cidr` (S5-26) |
| `as_path_v{N}.asns` | `int[]` сохраняется; санитизация отбрасывает нераспределённые IANA ASN (все ≥ 2³¹ нераспределены `[V]`); валидация — 0 ASN ≥ 2³¹; `bigint[]` — условие №39 (S5-08) |
| Ключ hop'а | (`measurement_id`, `result_index`, `hop_idx`) для `measurement_hop` и `hop_geo` (S5-61) |
| `path_epoch` | хранит путь `asns int[]` + `path_hash`, не `path_id` (S5-63) |
| Новые сущности | `data_release`, `license_policy_state` (BC1); `rpki_vrp` (BC3); `ip_geo_dbip` (BC5, 1a), `cloud_region_metro` (BC5, 1b) (S5-33, S5-50, S5-63) |
| Сводка измерений | бессрочно, **без `user_id`**; связь «пользователь — измерение» ≤ **12 мес.** `[E]`, затем обнуляется; удаление аккаунта — сразу (S5-74) |
| QA | роль `ns_qa` — `SELECT` на `as_adjacency`, `prefix_origin`, `org_group`; направление только prod → QA (S5-64) |
| Владение | интервалы `as_adjacency`, `prefix_origin` — BC3; BC7 — `watchlist`, `path_epoch`, дифф (S5-34) |
| `measurement_hop` | 0,3 млн измерений за 90 дней — **верхняя граница хранения**; ожидаемо ≈ 13,5–27 тыс. (S5-69) |

**Маршруты, confidence, гео (08, 09)**
- **Город в `compare` 1b** — только метро probe-якоря; город одноплощадочного IXP из IX-F («город IXP, не позиция роутера»; у многоплощадочного — только IXP); город B по DB-IP («по geo-IP»). Город hop'а — никогда (S5-01).
- **Стартовый B:** S3 — 0,90; S4 — 0,85 (S5-02).
- **G** — только в confidence узла `geo_projection`; в `score` маршрута не входит. Веса элемента маршрута: w_B 0,41, w_F 0,18, w_A 0,23, w_M 0,18 `[E]` (S5-03).
- **T½** RIB-вида и `as_adjacency` — 24 ч `[E]` (F(10 ч) ≈ 0,75) (S5-07).
- **`TIME_WINDOW_MISMATCH`:** одинаковые `kind` — > 6 ч; `logical_observed` ↔ `measured` — > 16 ч `[E]` (S5-12).
- **`UNCONFIRMED_HOP_AS`:** нет hop'а с известной AS с одной стороны → правило не применяется; `*` и hop'ы без AS отрезок не разрывают (S5-05).
- **PTR** — `hops[].resolvedHostname` Globalping; своих DNS-запросов нет (S5-19).
- **Позиция концов логической дуги:** IP — город DB-IP (`geo_source = dbip_lite`, `anchor_kind = endpoint_geoip`, «по geo-IP, не проверено»); prefix — только при одном городе на весь префикс; ASN и страна — `pos = null`. **Дуга — только при `pos` обоих концов**, иначе маркеры + панель AS-цепочки; RTT_lb — `ENDPOINT_NOT_POSITIONED` (S5-66).
- **Speculative / S4** — свёрнутая строка «есть гипотеза уровня Speculative, скрыта» с кнопкой показа (S5-67).
- **Лимит 8/5** — по нарисованным линиям (`route_id`): измерение с 3 probes — до 3 линий (S5-67). Схема URL 09 `a2/b2/kinds2/m2/c/off/sel` утверждена; `ui_state` ≤ 8 КБ.
- **Диск** — по `hops[].geo.radius_km` вокруг узла; `accuracy_radius_m` якоря диском не рисуется (S5-67).
- **Кабельные кандидаты** — только после G1.5-geo; top-1 ≥ 60–70% — на эталоне Phase 1.5 (S5-04).
- **Подбор probe:** при равном уровне L — probe-якорь. Метрика **K5** в отчёте SP-05; «путь на карте» в 1b не обещается (IR15-1).
- **Видимость `measured`:** вошедшим — все; анонимам — только курируемые цели (≈ 20–50 `[E]`, ведёт product, системных измерений нет). Кеш-попадание MC не тратит, но считается в «≤ 5 уникальных целей в сутки» (S5-57).
- Для непроверенных пользователей — запрет целей, «похожих на абонентские» (11 §4.10; SP-09) (S5-76).

**План, команда, деньги (12, 13, 00)**
- **G0-1a** (оператор, юрисдикция) — до старта Phase 0, не позднее недели 1; **G0-1b** (рынок РФ, монетизация) — неделя 8. G0-1 — условие публичного `measured`; G0-1b нет к старту 1b → «BGP-атлас», `measured` по инвайтам. Без оператора письма — «оператор будет подтверждён» (S5-14, IR15-2).
- **Сроки gate'ов:** G0-1a — нед. 1; G0-7 — нед. 2; G0-3 — нед. 5; G0-6, G0-8 — нед. 6; G0-10 — нед. 7; G0-1b, G0-4, G0-5, G0-9 — нед. 8; G0-2 — до старта 1b (S5-71).
- **G0-10** дополнен: p95 БД-части ≤ 50 мс **в окне сборки** новой версии; ветка — data-VM 32 ГБ (≈ +$30–60/мес, №38) (S5-68). **G0-8:** ≥ 10 интервью, ≥ 3 на сегмент, ≥ ⅓ платят за аналоги (S5-73). **G0-9:** M3 > 10% → эскалация grant PeeringDB (S5-13).
- **Заморозка 1a** — контрольная точка «середина 1a» (S5-71).
- **Команда:** архитектор/техлид 0,5 FTE — внутри backend/data 1,5 в 1a/1b; дизайнер **0,25 FTE в 1b** (вне ИМ); роль geospatial — архитектор в Phase 0 (≈ 0,2 ИМ), **0,5 FTE в Phase 1.5**; routing входит в «Геокалибровку» с мес. 2 после shadow-инференса (S5-71).
- **«Запас Phase 0»** ≈ 1,8–2,8 ИМ (ожидание ответов, ≈ 0,5 против перегрузки routing, SP-06, geospatial) — показывается на контрольной точке №1 (S5-71).
- **Ставка ИМ** — допущение 8–12 тыс. USD `[E]`: с резервом (37–45 ИМ) ≈ $0,30–0,54 млн; Phase 1.5 ≈ $0,09–0,20 млн (S5-72).
- **Потолок ≤ €0,075 на MAU** — только при MAU ≥ ≈ 3 тыс. (S5-72).
- **Пожертвования** — только после заключения юриста; SLA, подписка, лимиты платных планов — ADR до гейта; срок платных функций — условие (гейт + G0-1b) (S5-72).
- **Метрики:** окно удержания 14 дней (+ 28 дней в отчёте); пороги 02 §12 — ориентиры, утверждаются в середине 1a (S5-73).
- **Юрист:** договор и график — до старта Phase 0; очерёдность заключений: оператор → Globalping, PeeringDB, R&D SP-05 → ToS, приватность, DPIA, сроки хранения → ARIN RPA и архив VRP → пожертвования; для 1b — к середине 1a (IR15-7).
- **Письмо Globalping** дополнено: (г) хранение (сырьё 90 дней, сводка без `user_id`) и показ другим; (д) атрибуция; (е) аккаунты prod и staging; (ж) R&D SP-05 до разрешения. Объём системных тестов — потолок ≈ 12,6 тыс./мес (S5-20, S5-39, IR15-8).
- **Безопасность:** в MVP — самооценка OWASP ASVS L1 (критерий выхода 1b); внешний пен-тест — до Phase 3 (S5-75).

**Стек и условия пересмотра (04, 14, 10, 16)**
- **Условие №15:** pytricia — из sdist в builder-стадии; базовый образ с glibc ≥ 2.38; Python 3.13 — только если сборка или импорт под 3.14 падают в SP-11 (S5-24).
- **Граф:** «граф AS в памяти каждого процесса `api` — rustworkx (≈ 20–80 МБ `[E]`) или компактный CSR (≈ 6–25 МБ); выбор по RSS в SP-03». Слова «граф CSR (rustworkx)» не использовать (S5-69).
- **Нативный ingest:** №18 → №6 → нативный сервис (условие №30); триггеры backend §3.6 «> 15 мин» и «> 50% CPU» не действуют (S5-25).
- Реестр лицензий: + PostGIS (GPL-2.0-or-later), GEOS (LGPL-2.1), PROJ (MIT); образ PG — приватный (S5-27).
- §6.1: + BGPKIT Broker (инструмент, `display_scope = none`, условия `[U]`); IP2Location LITE CC BY-SA — исключён; RouteViews — BY `[V]` (S5-16, S5-22, S5-23).
- Ветка Protomaps — собственная квартальная сборка ≈ $5–20 (условие №37) (S5-18).
- CPX недоступны → другие x86-классы Hetzner Cloud, затем DO для staging, эфемерной VM, restore-test и DR (условие №16) (IR15-5).
- 200 API RPS — **на origin**; бюджеты 16 §3.1 приняты: `compare` ≤ 1 000 / ≤ 300 мс, событие NOTIFY → SSE ≤ 1 с, `/readyz` ≤ 100 мс, `/v1/map/layers` ≤ 100 мс origin; критический JS 180 КБ **входит** в 700/800 КБ; пороги «насыщение пула» (ожидание p95 > 50 мс или ≥ 90% занятости 5 мин), второй app-узел (CPU `api` ≥ 70% на ядро), Martin (пересборка `agg-*` > 30 мин или тайл > 200 КБ gz) (S5-69).
- `compute` и `default` исполняет `worker-ingest` (S5-36). Брокер — №31; Dagster/Temporal — №32; Grafana — №33; `/v2` — №34; поиск — №35 (S5-28, S5-43).
- Новые условия пересмотра ADF 11.1: №30–40. Новые `[U]` ADF 11.2: №33–37.

### Часть 2: финальный аудит Stage 6 (реестр ADF 10.16, S6-01…S6-43)

Закрывает 43 замечания 11 аудиторов Stage 6 (`research/stage6/audit-*.md`): принято 37, частично 3, закрыто частью 1 — 3. **В отличие от части 1, срок, ИМ и бюджет меняются** — числа ниже заменяют числа разделов 5.2, 5.3 и 7 этой выжимки. Новых D-xx нет; пометка R4.2 в ADF.

**Площадка и бюджет (S6-01, S6-07, S6-38)**
- Вся линейка Hetzner Cloud (CX, CAX, CPX, CCX) на 2026-12-15 «currently unavailable» `[V]`. **Prod — 2 × Hetzner AX42** (8 ядер, 64 ГБ ECC, 2 × 512 ГБ NVMe, €99/мес + €49 setup `[V]`) в одном парке (HEL1 или FSN1): app-хост и data-хост; связь — vSwitch `[U]` или WireGuard. **Staging 24/7, еженедельный restore-test (он же репетиция DR) и DR — DigitalOcean** (EU; Basic 4/8 — $48 `[V]`). App и data — всегда в одной площадке. Эфемерной ingest-VM нет; триггер №18 — вынос `worker-ingest` на отдельный хост (ADR); ветка data-VM 32 ГБ (№38) снята.
- IaC: OpenTofu — DO, Cloudflare, бакеты; выделенные хосты — bootstrap (installimage + `host-baseline.sh`).
- **Инфраструктура ≈ 350–470 USD/мес** `[E]` (сумма строк ≈ 350–430), разово ≈ $110. Строки: 2 × AX42 ≈ 222; staging DO ≈ 48; restore-test ≈ 2–5; Object Storage ≈ 7; repo2 ≈ 3; Cloudflare ≈ 6–31; наблюдаемость ≈ 30–55 (Sentry Team $26–29 — Developer один пользователь `[V]`; Healthchecks Business $20 при > 20 проверок `[V]`); домены ≈ 2; **новая строка «Инструменты разработки и SaaS»** ≈ 30–58 (GitHub Team, минуты Actions, почта `abuse@`/`security@`/`privacy@`); overlay — 0 (Tailscale Personal запрещён условиями). Предупреждение — > 700 USD; пересмотр — > 2× или > €1 500; **потолок на MAU — при MAU ≥ ≈ 6 тыс.** Ветка «всё на DO» (№16) ≈ 270–370. Ориентир затрат на юриста ≈ $12–50 тыс. `[E]` (вне потолка).

**План, последовательность, gate'ы (S6-08…S6-11, S6-13, S6-37, S6-39, S6-42)**
- **«Атлас сначала»:** Phase 1a заканчивается **публичным атласом** (логические маршруты S0–S4, сравнение AS, карточки, карта со слоем OSM, snapshot'ы; ToS и приватность для сервиса только на чтение; публичный периметр — L0, класс B/C, детектор перебора, `abuse@`, `security.txt`). **Публичный `measured` — конец 1b** (сначала по инвайтам после G0-2, публично — после G0-1b и юридических артефактов измерений). Подтверждает заказчик на дне 0; при отказе — прежняя последовательность, но в ветках «нет G0-2», «нет G0-1b», «буфер исчерпан» атлас публикуется в конце 1a.
- **SP-02 и SP-05 — первая половина 1a; G0-3 и G0-5 — середина 1a.** Walking skeleton Phase 0 — только SP-03 и SP-04 (зачёт ≈ 2,5–2,75 ИМ).
- **T0 и «чек-лист дня 0»:** оператор и юрисдикция (G0-1a); аккаунты и биллинг на юрлицо (Hetzner Robot, DigitalOcean, Cloudflare, GitHub, Globalping); DPA; договор с юристом; команда укомплектована; заказчик подтвердил «атлас сначала» и бюджет. Без них T0 сдвигается; путь «оператор будет подтверждён» отменён; лендинг — после G0-1a.
- **Сроки gate'ов:** G0-1a — день 0; G0-7 — нед. 2; G0-6, G0-8 — нед. 6; G0-10 — нед. 7; G0-1b, G0-4, G0-9 — нед. 8; **G0-3, G0-5 — середина 1a**; G0-2 — до старта 1b.
- **G0-7 не утверждён → любой публичный запуск заблокирован**; G0-7 → G0-6.
- **G0-10 (единый текст ADF §7.1):** ≤ 10 ГБ на версию (предупреждение 9); сборка ≤ 30 мин (цель 25); p95 БД-части ≤ 50 мс в окне сборки; p95 `GET /v1/routes` ≤ 500 мс при S-burst+ingest (200 RPS на origin). Граф — условие №22, GCRA — №5. Стенд — prod-хосты AX42, 60 + 40 сессий.
- **G0-4 (единый текст):** FPS, JS, память на устройствах — desktop: ноутбук среднего класса (Chrome); mobile: iPhone SE 2/3 (Safari), Android среднего класса 2022–2023 (Chrome) `[E]`; hit ≥ 90% по счётчикам Worker и p95 edge ≤ 100 мс; генератор из ≥ 3 регионов, модель Zipf по трекам viewport'ов.
- **G0-5:** порог K5 ≥ 20% `[E]` — вход объёма UX дисков 1b; ниже — UX вокруг списка hop'ов.
- **Критерии выхода 1a (публичный атлас):** + правильность ядра (3–5 сценариев SP-10 и ≈ 50 карточек AS сверены с независимым видом; QA данных 0,25 FTE с 1a); учения RB-05, RB-06, RB-07; ToS/приватность для чтения; периметр.
- **Критерии выхода 1b (публичный `measured`):** shadow sweep 2–4 нед. → синтетические сценарии на записанных событиях; «SLO выполняется» → модель очереди SP-02 + admission + kill-switch (SLO — первые 30 дней); K5 с K2/K4 в отчёте о покрытии; контрактный тест в редакции S6-31; учение RB-08; DSAR-минимум.
- **Решения по контракту маршрута** (S5-02, S5-06, S5-33, S5-47, S5-58, S5-66) приняты до T0 — skeleton реализует их с недели 3 (S6-10).

**Команда, ИМ, сроки (S6-03, S6-04, S6-14, S6-34…S6-36)**
- ИМ — календарные; ёмкость для работ = мес. × FTE × **a 0,88** (летом 0,85) × (1 − **KTLO**: 5% в 1a, 10–15% после атласа, 20% после `measured`).
- **Команда 1a/1b — 5,75 FTE инженеров:** архитектор 1,0 (0,5 код в backend/data + 0,5 техлид), backend/data 1,0, routing 1,0, frontend 1,5, **devops 0,75 + безопасность 0,25**, **QA данных 0,25 с 1a**; product 0,5, дизайнер 0,5 (1a) / 0,25 (1b) — вне ИМ.
- **Сроки от T0 (P50 / P80) `[E]`:** публичный атлас — **≈ 6 / 6,5 мес.**; публичный `measured` — **≈ 9–9,5 / 10 мес.**; ИМ до `measured` — **≈ 50 / 55**; деньги при 8–12 тыс. USD/ИМ — **≈ $0,40–0,66 млн**. 1a ≈ 4 / 4,5 мес. (работы ≈ 17,5 / 19,5 продуктивных ИМ), 1b ≈ 3,25 / 3,75 мес. (≈ 13 / 14,5). С 3 инженерами — ≈ 13,5–15 мес.
- **Резерв 15–20% → буфер P50→P80** (≈ 0,75 мес. ≈ 5 ИМ), расход поимённо в 12 §10.5; отставание за траекторию P80 → ступени лестницы.
- **После беты:** Phase 1.5 ≈ 4–6 мес. (16–24 ИМ), Phase 2 ≈ 7–10 мес. (28–50 ИМ), Phase 3 ≈ 8,5–13 мес. (43–77 ИМ; арифметика 30–54 продуктивных ИМ, S6-14); **платные функции — не раньше ≈ 20–26 мес. от T0**.
- **Дежурство:** рабочие часы (пн–пт) + best effort вне их; автоматика (kill-switch по алертам, CDN `stale-if-error` ≤ 4 ч, read-only); круглосуточно — только канал безопасности `measured` (цель реакции ≤ 12 ч `[E]`). RTO ≤ 4 ч и SLO 99,0% — цели в рабочие часы.
- **Учения:** restore-test на DO = репетиция DR (еженедельно); полный RB-06 — до атласа, затем ежеквартально; RB-05…RB-07 — до атласа; RB-08 — до `measured`; прочие runbook'и — настольный разбор.

**Карта инфраструктуры (S6-02, S6-19)**
- Новый класс PMTiles **`open-osm-*`**: OSM `telecom=data_center` (≈ 4,9 тыс.) и станции высадки кабелей (≈ 62), ODbL, `display_scope` = {`per_object`, `bulk`}, «OSM, неполно»; с 1a при любом исходе G0-6/G0-9; collective database — без слияния с PeeringDB, TeleGeography, IX-F; выборка или способ её получения — на странице «Источники»; обязательства ODbL — юрист (11.2 №41, условие №43).
- Состав карты MVP при провале G0-6 и G0-9: basemap, страны, города, IXP из IX-F (≤ 35%), слой OSM, маршруты. Комбинированный сценарий G0-6 ∧ G0-9 (∧ G0-2) — go/pivot на контрольной точке №1; вопрос в интервью G0-8.

**Измерения и безопасность (S6-05, S6-16, S6-17, S6-20…S6-24, S6-27)**
- **Порядок ворот TargetPolicy:** 0 допуск → 1 канонизация → 2 deny-list → 3 цель в RIB → 4 opt-out → **5 абонентские** → 6 квоты → 7 sweep → **8 кеш** → **9 лимиты на цель** → 10 бюджет и admission. `worker-measure` повторяет 1–5.
- **Абонентские (только непроверенные), без PTR:** stub-AS по `as_adjacency` и префикс вне инфраструктурных диапазонов (LAN IXP, курируемые цели, E3 — если SP-01 разрешит) → 403 `POLICY_DENIED`.
- **Лимиты на цель считают только обращения к провайдеру**; кеш-попадание лимит цели не расходует; **ASN — ≤ 30% часовой ёмкости ≈ 35 измерений/ч** (было 200/ч > ёмкости 116/ч); IP ≤ 6/ч, /24 ≤ 30/ч.
- **Лимитер Globalping — сглаживающий GCRA** 350 тестов/ч, пачка ≤ 30; admission: оценка ожидания > 60 с → 503 `PROVIDER_BUDGET_EXHAUSTED` + `Retry-After`; **TTL очереди 90 с**; **SLO сквозной** (202 → терминальный статус) p95 ≤ 2 мин; метрика `measurement_queue_wait_seconds`; триггер №3 — доля отказов admission > 5% за 7 суток или p95 очереди > 60 с.
- **Аутентификация:** OIDC + PKCE (Google); **OAuth 2.0 + PKCE (GitHub)** — ID-токенов нет `[V]`, личность — `GET /user`, ключ — числовой `id`.
- **CSRF-токен — только при сессии**; анонимные POST (`snapshots`, `compare`) — `Origin`, `Content-Type`, `Sec-Fetch-Site`. **`Idempotency-Key` на `POST /v1/snapshots` — необязателен.**
- **Snapshot:** `author_user_id` (nullable); `POST /v1/snapshots/{snap_id}/hide` — только автор (1b); snapshot с `measured` некурируемых целей — только вошедшим; удаление аккаунта удаляет snapshot'ы.
- **DSAR-минимум (1b):** `sessions[]` в `GET /v1/me`, `/auth/logout` с `scope=all`, `DELETE /v1/me` (повторный вход ≤ 10 мин), `GET /v1/me/measurements`, hide; экспорт — `privacy@` ≤ 30 сут.
- **IP клиента через Worker:** Tunnel-hostname в той же зоне — `CF-Connecting-IP` = IP клиента `[V]`; Worker его не меняет; Tunnel-hostname закрыт секретным заголовком (WAF + middleware); `X-Forwarded-For` игнорируется.
- Субпроцессоры: + DigitalOcean, почтовый провайдер.

**Производительность (S6-25, S6-26, S6-28)**
- **Hit тайлов** — счётчики Worker в Workers Analytics Engine (сэмплирование ≤ 1%, цена `[U]`): Cache API не виден в Cache Analytics, не реплицируется, несовместим с tiered cache `[V]`. **Порог 90% везде** (G0-4, A22, №17); 95% в P2 — ожидание. В SP-04 — сравнение с кешем без Cache API (№42).
- **«Сборка»** — от начала скачивания до смены указателя; порог 30, цель 25 мин; бюджет: скачивание ≤ 5, разбор + `COPY` конвейером ≤ 13, индексы ≤ 5, `ANALYZE` + валидация + указатель ≤ 2.
- Триггер Valkey «CPU PG > 60%» — только вне окон ingest; арифметика 27–45%, а не 40–70%.

**Маршруты, confidence, гео (S6-15, S6-18, S6-29…S6-33, S6-41)**
- **Confidence Score в MVP — таблица правил, без `score`:** база — S0/S1/`measured` High, S2 Medium, S3 Low, S4 Speculative; MOAS/AS_SET → ≤ Medium; RIB > 10 ч → ступень ниже; элементные флаги (`UNCONFIRMED_HOP_AS`, ECMP) понижают элемент, не маршрут; итог — min с потолком репрезентативности. API: `confidence {level, observation_level, weakest, coverage, basis[]}`, `representativeness {level, substituted_from, cap}`. Числовой индекс (веса, T½, B для S3/S4) — Phase 2 после калибровки (№41).
- **Метрики сравнения:** доступность — 1b (`reached`, `dst_loss_pct`, `reached_share`); физическая длина — Phase 1.5 (`distance_lb_km`); стабильность и `originated_at` — Phase 2.
- **Диск `rtt_bound` — для любого hop'а, включая IXP-hop**; в городе IXP — никогда.
- **`GEO_RADIUS_TOO_LARGE`** — радиус (100 км × RTT_min + U_anchor) > 300 км, т. е. RTT_min > 2 мс.
- **Контрактный тест профиля:** центр = `cloud_region_metro[tag]`; `radius_km` = 100 × RTT_min + `u_anchor_km` (± 1 км), RTT_min из того же MTR; ≤ 300; золотой набор MTR; CHECK на `hop_geo`.
- **K5** — в критерии выхода 1b и во входе раннего старта «Геокалибровки»; **триггер №29 — K5 по prod-запросам < 50%** («топ-30 метро» отменено).

**Сокращения и процесс (S6-06, S6-12, S6-40, S6-43)**
- `path_epoch` — Phase 2 backfill; в 1a — журнал агрегированных префиксов B. Интервалы `prefix_origin`/`as_adjacency` остаются.
- RU-каталог — после заморозки 1a и G0-1b (строки Lingui — с первого дня); авторежим экономии — по замерам SP-04; fitness-функции: FF-01…05, 10, 14, 16 — Phase 0; FF-06, 07, 11…13 — середина 1a; FF-08 — 1b.
- **Ратифицированы:** Squid; OpenTofu + cloud-init; `@turf/*` 7.5.1; помесячные секции `measurement_hop`; UNLOGGED-указатель; имена задач и каналов NOTIFY 05/10. **Не действуют:** `rpki-rp`; staging/эфемерная VM на CPX; Tailscale как основной путь; численный confidence в MVP.
- Новые условия пересмотра ADF 11.1: №41–43; новые `[U]` 11.2: №38–43.

## 1. Продукт

1. NetScope — веб-сервис для desktop и mobile. На карте он показывает, как трафик идёт из A в B, почему именно так и насколько этому можно доверять.
2. Ядро MVP — наблюдаемые BGP-пути (`logical_observed`) из собственного RIB-вида по данным RIS и RouteViews. Если точки наблюдения в A нет, подставляется ближайшая, и это видно пользователю (S0–S4).
3. С публичной беты добавляется MTR через Globalping (`measured`) с геопроекцией hop'ов по физическому профилю.
4. В каждом ответе есть `kind`, provenance, confidence и representativeness. Уровень достоверности считает API, клиент его не пересчитывает.
5. Сравнивается до 8 маршрутов на desktop и до 5 на mobile, по умолчанию — 3. Сравнение идёт только через `projection` на общей гранулярности.
6. Карта — MapLibre GL JS в проекции Mercator; PMTiles разложены по лицензионным классам и раздаются через Cloudflare.
7. Главный архитектурный драйвер — лицензии. Дисциплина источников коммерческая с первого дня, lineage прослеживается до уровня значений.
8. Запуск без монетизации. Платные функции — только после лицензионного гейта и только на собственной ценности продукта.
9. Modular monolith: Python и FastAPI, PostgreSQL 18 с PostGIS, две VM в Hetzner за Cloudflare.
10. До публичной беты ≈ 8–9,5 мес. с резервом (≈ 37–45 ИМ). Инфраструктура ≈ 160–260 USD/мес `[E]`.

**Три типа маршрута никогда не смешиваются** (протокол команды §2; ADF §5.2 ≈ стр. 599–609, §2.6):

| Тип | `kind` | Фаза | Визуальная семья |
|---|---|---|---|
| Логический (BGP, AS path) | `logical_observed`; `logical_inferred` (top-k, потолок Low) | 1a; inferred — Phase 2 (в Phase 1.5 за флагом, условие №11) | логическая; у inferred — модификатор `inferred` (бейдж «?») |
| Измеренный (traceroute/MTR) | `measured`, поле `geo_projection` | 1b | измеренная |
| Физический (кабели, площадки) | `physical_inferred` (зарезервирован) | Phase 1.5 при C-04 = лицензия, пройденном G1.5-geo, top-1 ≥ 60–70% на эталоне Phase 1.5 и пройденной UX-проверке (R4) | физическая |

- **Сравнение:** маршруты разных `kind` сравниваются только через `projection`. Это представление внутри `compare` с полями `source_kind`, `source_id`, `method`, `lossy: true`; отдельным `kind` оно не является, на карте не рисуется. Между логическим и измеренным путём надёжна только гранулярность AS; IXP и город на логическом пути — гипотеза с потолком Low.
- **Запреты:** гибридные линии без пометки. Смешанный `kind` в одном сегменте ловит контрактный тест. Геопроекция `measured` и подписи IXP не дают логическому пути географии.
- **Логический путь** — схематичная дуга «схема, не география». Запрещённые якоря: штаб-квартира, страна регистрации, центроид присутствия AS. Агрегаты Phase 2 — только `link_geo_hint`.

**В MVP есть.**
- **1a:** карта (basemap, страны, города, слой IXP по G0-9, кабели при G0-6); омнипоиск; карточки AS, prefix, IP и объектов; `logical_observed` с S0–S4; сравнение на уровне AS; панели provenance и confidence; фильтры; страница «Источники и атрибуция»; snapshot с текстовой OG-карточкой; EN (RU публично — после G0-1); сбор истории без интерфейса; механизм D-29; наблюдаемость; обезличенная аналитика.
- **1b:** OIDC + PKCE, квоты Free, Turnstile; `measured` (MTR, 3 probes, очередь, согласие, SSE и polling); геопроекция по профилю MVP; сравнение по IXP, городу и RTT для измеренных; `calibration_pair` типа `path`; opt-out; кабели при G0-6; «первый успех без аккаунта».

**В MVP нет:**
- типы: `logical_inferred`, `rel_type`, cone, `physical_inferred`;
- геокалибровка: области, E1–E5, `k_m`, системные тесты, позиция hop'а по rDNS, DB-IP или городу IXP;
- история: RIS Live, updates, time slider;
- карта Phase 2: `map/objects`, агрегаты связей, globe, deck.gl, Martin;
- платформа: Valkey, адаптер Atlas (есть только интерфейс), OAuth per-user, публичный API с ключами, платные тарифы;
- функции Phase 1.5: экспорт GeoJSON, CSV и PNG, OG-миниатюры, SEO-оболочка;
- анонимные измерения, тесты `http` и `dns`, собственные probes.

## 2. Итоговый стек (ADF §1, ≈ стр. 68–100)

| Компонент | Технология и версия | D |
|---|---|---|
| Стиль | Modular monolith: один образ, несколько runtime-ролей | D-01, D-02 |
| Backend | Python 3.14 (запасной — 3.13 только при сбое сборки или импорта в SP-11; pytricia — из sdist, glibc ≥ 2.38 — R4), FastAPI 0.168.x, uvicorn 0.57.x, Pydantic 2.14.x, httpx | D-03 |
| Доступ к БД | SQLAlchemy 2.1.x + psycopg 3.3.x (async) — единственный драйвер; asyncpg отклонён | D-03 |
| Очередь и периодика | procrastinate 3.12.x на PG, без брокера | D-04 |
| Парсинг MRT | bgpkit-parser 0.25.1 (Rust, MIT) через pybgpkit-parser 0.25.0 или CLI; BGPKIT Broker; BGPStream — запасной | D-12 |
| Граф AS | rustworkx 0.18.1 (≈ 20–80 МБ) или компактный CSR — в памяти каждого процесса `api`, выбор по RSS в SP-03 (R4); NetworkX — только офлайн | D-07 |
| LPM | PG GiST `inet_ops` (указывать явно) + pytricia 1.3.0 для батчей | D-06 |
| СУБД | PostgreSQL 18 + PostGIS 3.7.x (запасной — 3.6.x), `pg_trgm`, `btree_gist` (не по `inet`/`cidr`, R4) | D-06 |
| Наблюдаемые пути | UNLOGGED-таблицы RIB-вида на версию | D-26 |
| Кеш и rate limiting | in-process LRU + PG (UNLOGGED GCRA, `external_response_cache`) за портами `Cache` и `RateLimiter`; Valkey 9.2.x — только по триггерам | D-05 |
| Объектное хранилище | Cloudflare R2 — PMTiles; Hetzner Object Storage — MRT-кеш и repo1; второй провайдер (B2 или R2) — repo2 | D-08, D-15 |
| Тайлы | Tippecanoe → PMTiles, файл на лицензионный класс; Martin 2.x — Phase 2 | D-08 |
| Basemap | выборка Protomaps z0–10 (+z11–12 для регионов), maxZoom 12, через Cloudflare Worker (pmtiles + Cache API); OpenFreeMap — только dev | D-08 |
| Edge | Cloudflare: DNS, WAF, CDN, Pages, R2, Worker, Tunnel, Turnstile | D-15 |
| SPA | React 19.3.x, TypeScript strict, Vite 8.4.x; TanStack Query 5.108.x и Router 1.171.x; Zustand 5.1.x; Lingui 6.13.x | D-09 |
| Карта | MapLibre GL JS 6.22.x (минор зафиксирован), нативные слои, Mercator; deck.gl 9.4 и globe — Phase 2 по итогам PoC | D-09 |
| Геометрия на клиенте | great-circle densify и разрез по антимеридиану в Web Worker (Turf; версия выбирается в Stage 5, `[U]`) | D-30 |
| Измерения | Globalping API v1, собственный httpx-клиент; RIPE Atlas — интерфейс `MeasurementProvider`, реализация в Phase 2 | D-11 |
| Аутентификация | OIDC Authorization Code + PKCE (GitHub, Google); серверные сессии в PG; cookie `__Host-` с `SameSite=Lax` | D-17 |
| Поиск | `pg_trgm` + GeoNames + LPM | D-23 |
| Хостинг и деплой | Hetzner Cloud: app-VM (класс CPX32), data-VM (класс CPX42); Docker Compose (dev), Kamal 2.12.x (staging, prod; kamal-proxy) | D-15 |
| Бэкапы | pgBackRest 2.60.x в образе PG: repo1 и repo2 у разных провайдеров, хранение 14 дней (R4); WAL-G — план Б | D-15 |
| Наблюдаемость | OTel SDK + Grafana Alloy → Grafana Cloud Free; Sentry SaaS; Healthchecks; внешний uptime-пробник | D-16 |
| Сеть | cloudflared → kamal-proxy; приватная сеть; forward-proxy **Squid** с allowlist на роль; SSH — Cloudflare Access через Tunnel (R4) | D-15 |
| CI/CD | GitHub Actions → GHCR → Kamal; миграции Alembic expand/contract отдельным one-off контейнером | D-25 |
| Секреты и цепочка поставок | SOPS + age, gitleaks, Renovate, OSV/Trivy, SBOM | D-17, D-25 |

## 3. Модули и runtime-роли (ADF §2.2–2.3, ≈ стр. 113–156)

| BC | Пакеты | Данные (схема) | Фаза |
|---|---|---|---|
| BC1 Source Registry & Ingestion | `sources`, `ingest` | `data_source`, `dataset_version`, `ingest_run`, `license_profile`, `license_grant`, `artifact`, `artifact_lineage`; `data_release`, `license_policy_state` (R4) | 1a |
| BC2 Infrastructure Catalog | `catalog` | `ixp`, `ixp_lan_prefix`, `ixp_lan_member`, `facility`, `city`, `country`, `cable`, `landing_point`, `external_id`, `entity_claim`; до grant PeeringDB — только IX-F | 1a |
| BC3 Routing Intelligence | `routing` | `vantage_peer`, `rib_version` + UNLOGGED-указатель `current_rib_version`, `rib_view_v{N}`, `as_path_v{N}`, `rib_prefix_v{N}`, `prefix_origin`, `as_adjacency` (интервалы — только BC3), `as_rel` (пусто до Phase 2), `org_group`, `rpki_vrp` (R4); изолированные схемы `qa_caida`, `qa_pdb` | 1a |
| BC4 Measurement | `measurements`, `integrations` | `measurement`, `measurement_event`, `measurement_hop`, `provider_account`, `credit_ledger`, `target_policy`, `opt_out` | 1b |
| BC5 Geolocation & Path Inference | `geo`, `physical` | `ip_geo_dbip` (1a); `cloud_region_metro`, `hop_geo` (1b); `geo_reference`, `geo_method_calibration`, `calibration_pair` типа `geo`, `ixp_member_locality`, `probe_position_check` (Phase 1.5, R3) | 1a / 1b / 1.5 (R4) |
| BC6 Route Analysis & Comparison | `routes` | `route_snapshot`; `RouteSet` вычисляется и не хранится | 1a |
| BC7 Temporal History | `history` | `watchlist`, `path_epoch` (путь + `path_hash`), логика диффа; интервалы — данные BC3 через интерфейс (R4) | сбор — 1a, интерфейс — Phase 2 |
| BC8 Map Delivery | `tiles` | PMTiles по классам, манифест | 1a |
| BC9 Search | `search` | триграммные индексы, GeoNames | 1a |
| BC10 Identity & Workspace | `identity` | `app_user`, `session`, `consent_record`, `quota`, `api_key` | 1b |
| BC11 Platform Edge | `edge` | `rate_limit_gcra` (UNLOGGED), `idempotency_key`, `audit_event`, продуктовые счётчики | 1a |

**Правила границ.** Модуль владеет своей схемой; чужие данные — только через публичный интерфейс или read-модель. Роль БД — одна на runtime-роль, внутри `api` — пулы или `SET LOCAL ROLE` (FR-15). Роли prod не имеют доступа к `qa_caida` и `qa_pdb`; QA-роль читает prod-таблицы только на чтение и по перечню (prod → QA, R4).

**Runtime-роли:**
- `api` — один контейнер, N процессов uvicorn (стартово 2–3 `[E]`), граф AS текущей `graph_version` в каждом процессе;
- `worker-ingest` — регистрирует периодику, роли `scheduler` нет;
- `worker-measure` — единственная роль с ключами провайдеров: сеть `internal`, выход только через egress-proxy;
- служебные: `egress-proxy` (Squid, allowlist на роль), `cloudflared` (Tunnel и SSH через Access), `kamal-proxy`, `alloy` (на обеих VM); `postgres` с pgBackRest в одном образе — accessory на data-VM. Роли `rpki-rp` нет (R4);
- `stream` и `martin` — Phase 2; `valkey` — по триггеру C-06.

**Ingest выносится на эфемерную VM**, если p95 `api` в окно ingest > 1,5× нормы, RSS app-VM > 75% (вне окон деплоя) или топологический набор собирается дольше 2 ч. Нативный ingest-сервис — только по условию №30 (R4).

## 4. Решения после всех ревизий

### 4.1. D-01…D-31 (ADF §9, ≈ стр. 1447–2104)

| ID | Итоговое состояние |
|---|---|
| D-01 | Modular monolith, BC1–BC11 — Python-пакеты. Модуль владеет схемой. Между ролями — только procrastinate и `NOTIFY`, outbox не нужен. **R4:** прямого выхода нет ни у одного контейнера; HTTP(S) — через Squid с allowlist на роль; не-HTTP исключения — `cloudflared`, pgBackRest. Роль БД — на runtime-роль (FR-15(а)). Архитектурные тесты в CI |
| D-02 | Роли — раздел 3. Роли `scheduler` нет. Лимиты `mem_limit`, `cpus`, `oom_score_adj` на каждый контейнер; для тяжёлых очередей `concurrency=1`. Zero-downtime даёт Kamal с одним экземпляром `[V]` |
| D-03 | Python 3.14 (3.13 — запасной), FastAPI 0.168.x, psycopg 3.3.x — единственный драйвер: transactional defer работает только через psycopg-коннекторы `[V]`. Rust — только как зависимость. cousteau, sagan, igraph не используются |
| D-04 | procrastinate; очереди `ingest`, `tiles`, `measure-globalping`, `compute`, `default` (`measure-atlas` — Phase 2). Defer — в той же транзакции. Опрос — цепочка `schedule_in` с таймаутом ≥ таймаута probe + 10 с. SSE fan-out — только через `NOTIFY`, один listener на процесс |
| D-05 | C-06 = A′. Кеш L0 — CDN/HTTP (R4: CDN-TTL только в `Cloudflare-CDN-Cache-Control`, без `s-maxage`; карточки B/C — `private`; `policy_epoch` в ETag и ключе L1); L1 — in-process 1–60 с; L2 — PG (GCRA UNLOGGED, `external_response_cache` с single-flight). Valkey — по триггерам SP-04. Purge по URL — только для снятия лицензионного контента |
| D-06 | PG 18 + PostGIS 3.7.x + object storage, без pg_partman и h3-pg. Классы данных — ADF §3.1. `poc` PeeringDB не хранится |
| D-07 | Графовой БД нет. Граф AS в памяти каждого процесса `api` (rustworkx или компактный CSR, R4) строится из `as_adjacency` и перезагружается только при смене `graph_version`: соседи, stub и upstream, transit degree, уровни L3/L4. Наблюдаемые пути граф **не собирает** (это D-26). Бюджет — ≤ 300 МБ на процесс, p95 ≤ 100 мс |
| D-08 | PMTiles по лицензионным классам. Сборщик отказывается собирать класс, если источник недопустим. Канонический манифест — `current.json` в R2 (R4), `/v1/map/layers` — та же запись в конверте API; старые версии хранятся ≥ 7 суток. Basemap — через Worker; оверлеи < 512 МБ — из R2 напрямую. Снятие ≤ 4 ч. План Б — региональные файлы < 512 МБ или Bunny (G0-4) |
| D-09 | SPA на React, URL — источник состояния. MapLibre с нативными слоями, один GeoJSON-source для маршрутов, `LayerAdapter`. Три визуальные семьи + `inferred`. Только Mercator. Три уровня деградации. WCAG 2.2 AA и табличная альтернатива карте |
| D-10 | Конверт `PathObservation`. `kind`: `logical_observed` (1a), `measured` (1b), `logical_inferred` (Phase 2), `physical_inferred` (резерв). `projection` — не `kind`. Discriminated union, `snake_case`. В `vantage_point` нет `probe_id` |
| D-11 | C-01 = A. Globalping: серверные аккаунты prod и staging, уровень B, письмо — G0-2. MTR с 3 probes, только для вошедших пользователей, цель B — IP-литерал. TargetPolicy в режиме enforce, sweep — в shadow. IP→AS: IX-F → RIB → iptoasn; правило `UNCONFIRMED_HOP_AS` в редакции R3-6. Системных тестов в MVP нет, под-бакет — с Phase 1.5 (R3-7). Atlas — только интерфейс. R4: «цель в RIB» и IP→AS — по `prefix_origin`; лимит на цель — 429; при равном L — probe-якорь; PTR — из Globalping; письмо G0-2 — пункты (г)–(ж) |
| D-12 | C-09 = A. Набор путей — 60 IPv4 + 40 IPv6 full-feed сессий, RIB-вид не реже раза в 8 ч. Топологический набор — все peer'ы, раз в сутки. Санитизация до записи: AS_SET, prepending, спецASN IANA, route server'ы из IX-F. MRT-кеш ≤ 72 ч. Updates — Phase 1.5, RIS Live — Phase 2, RIPEstat — только dev |
| D-13 | Globalping — уровень B в обоих режимах. IPinfo Lite и IP2Location LITE (CC BY-SA) исключены. RPKI — A с оговоркой ARIN RPA; VRP — суточный архив RIPE NCC (R4). IX-F — только по allowlist. PeeringDB — C-07′. RIR stats и RDAP — «A после проверки SP-01». NC и NC-SA исключены |
| D-14 | C-02 = синтез. Запуск без монетизации; дисциплина источников коммерческая, в том числе для производных значений. Оператор — G0-1. Лицензионный гейт к платным функциям. Режимы — конфигурация, а не форк. Заключение юриста — в Phase 0 |
| D-15 | Hetzner: 2 VM + staging и эфемерная VM почасово; Compose (dev) + Kamal (staging, prod); Cloudflare Tunnel (запасной — AOP + allowlist); приватная сеть; SSH через Cloudflare Access (R4; ветка — Tailscale, №40); pgBackRest repo1/repo2, хранение 14 дней. DR — на OVH или DO. IaC (OpenTofu или Ansible) выбирается в Stage 5. Если CPX недоступны — другие x86-классы Hetzner Cloud, затем AX42 или DO (№16, R4) |
| D-16 | OTel + Alloy → Grafana Cloud Free; Sentry без PII; Healthchecks (≤ 20 проверок); внешний uptime на `/readyz` и `/health/data`; on-call. В лейблах метрик нет `user_id`, IP, `asn`, `prefix`. R4: SLA нет; SLO origin API 99,0% / 30 дней, burn-rate алерты |
| D-17 | Сессии и квоты — в PG. Лимиты Free и Turnstile. Rate limiting L0–L4 и класс лимитов для данных B/C. Audit append-only + WORM. Юридические артефакты — критерий выхода 1b. Владелец безопасности — devops +0,25 FTE или внешний консультант 0,25 FTE |
| D-18 | REST `/v1`, OpenAPI 3.1. Канонический `GET /v1/routes`, детерминированный **обратимый** `route_id` (R4). `compare`: GET по id или POST по спецификациям, ≤ 8 маршрутов. `snapshots`; `hide` вместо `DELETE`. Единый origin (`/v1/*`, `/auth/*`, `/readyz`, `/health/data`), `Idempotency-Key` — только на создающих POST. `map/objects` — Phase 2 |
| D-19 | Phase 0 — 8 недель с walking skeleton SP-03/04/05; 1a и 1b — по 2,5–3 мес. Лестница сокращений. Shadow-инференс и «Геокалибровка» — Phase 1.5. Геопроекция MVP — физический профиль. Агрегаты связей — Phase 2. Запасной вариант — «BGP-атлас». R4: G0-1a — неделя 1, G0-1b — неделя 8, G0-1 — условие публичного `measured`; заморозка 1a — середина 1a |
| D-20 | Инфраструктура ≈ 160–260 USD/мес, измерения ≈ 0–50. Лицензии и юрист — в пределах лимита заказчика (G0-6, G0-7). Потолок — €1 500/мес. Команда — 32–37,5 ИМ (база) и 37–45 ИМ (с резервом). Парк ориентиров — только по условию №29. R4: ставка ИМ — допущение 8–12 тыс. USD; потолок на MAU — при MAU ≥ ≈ 3 тыс.; ветки §8.1 вне базы |
| D-21 | Элемент — взвешенное геометрическое среднее B, F, A, G, M; G — по итоговому `radius_km` (в MVP только `rtt_bound` ≤ 300 км), с R4 — только в confidence узла `geo_projection`, в `score` маршрута не входит; B для S3 / S4 — 0,90 / 0,85; T½ RIB-вида — 24 ч. Репрезентативность — потолок, а не слагаемое. Калибровка score — Phase 2 |
| D-22 | Профиль MVP — раздел 6.7. Калиброванный профиль (каскад, E1–E5, G1.5-geo) — Phase 1.5. Конечные точки: город — DB-IP Lite, ASN — своя RIB. MaxMind GeoLite в публичном контуре не используется |
| D-23 | `pg_trgm` + префиксные индексы; GeoNames: cities5000 — автокомплит, cities500/1000 — привязка, `name_ru`. Nominatim — только backend, ≤ 1 запрос/с, отдельная таблица. До grant IXP и facility ищутся только по IX-F |
| D-24 | NFR — раздел 5.1. Две метрики JS, одна таблица лимитов линий. Все значения `[E]`, калибруются в SP-04 |
| D-25 | GitHub Actions → GHCR → Kamal; окружения dev, staging, prod с required reviewers. Миграции expand/contract с `lock_timeout` и advisory lock. Кастомный образ PG с пином по digest. Fitness-функции обязательны |
| D-26 | RIB-вид — отдельные UNLOGGED-таблицы на версию, без партиций. Публикация: `COPY` → индексы → валидация → смена `current_rib_version` → `NOTIFY`. Предыдущая версия живёт ≥ 10 мин. Пока версии нет — `DATA_REBUILDING`; `/readyz` проверяет БД. R4: указатель — UNLOGGED-singleton; `ANALYZE` в публикации; G0-10 меряет p95 в окне сборки |
| D-27 | Контракт конечной точки — `{requested, effective, resolution_method, substitution}`. Уровни S0–S4 и L0–L5; `measured` по умолчанию до L3. Город как B автоматически не разрешается. Отдельный слой «подстановка» с заголовком «Путь из <vantage>, не из A» |
| D-28 | Ключ — `asn`, имя — iptoasn. Группы — opaque-id RIR внутри одного RIR; имя группы — RDAP после SP-01. PeeringDB `org` — только после grant. CAIDA AS2Org — только QA |
| D-29 | `license_profile`, `license_grant`, эффективная политика, `artifact_lineage` и lineage значений (`source_set`). Тесты: реестр на уровне значений, невмешательство, отзыв. Отзыв: тайлы ≤ 4 ч, источник целиком ≤ 1 рабочий день. R4: `display_scope` — множество; `policy_epoch`; тест отзыва — и через кеши |
| D-30 | Логический путь — схематичная дуга и панель AS-цепочки. Измеренный — профиль MVP. Клиентский densify ≈ 1°; на сервере — `ST_Segmentize` + разрез по 180°. Набор тестов по антимеридиану в CI. Агрегаты связей — `link_geo_hint` (Phase 2). R4: логическая дуга — только при `pos` обоих концов |
| D-31 | Рынок РФ — G0-1; до решения регистрация закрыта, RU публично не включается. Минимизация данных, реестр субпроцессоров, DSAR с оговоркой «у провайдера не удаляется». Nonce на измерение, явное согласие. R4: сводка без `user_id`, связь ≤ 12 мес. |

### 4.2. C-01…C-10 (`stage3/discussion-log.md` §1; итог — с учётом ревизий ADF)

| C | Тема | Итог |
|---|---|---|
| C-01 | Провайдер измерений | **A**: Globalping через серверный аккаунт, часовой бюджет ≤ 70%, справедливая доля, admission control; письмо — G0-2. Вариант B (OAuth per-user) — Phase 2 по условию №3 |
| C-02 | Лицензионный режим | **Синтез**: форма запуска A (без монетизации) + коммерческая дисциплина источников + гейт перехода к платному. С R1 дисциплина распространяется на производные значения |
| C-03 | Отношения AS | **B+**: в MVP — `as_adjacency` и `position_stats`, без `rel_type` и cone. Shadow-инференс AS-Rank / serial-1 — Phase 1.5 (R1), QA — в `qa_caida`. Публичные типы — Phase 2 при согласии c2p ≥ ≈ 90% |
| C-04 | Подводные кабели | **A** — лицензия TeleGeography при G0-6 (неделя 6), иначе **C** (без кабелей). Вариант B — только схема при покрытии ≥ 80% топ-50 (по SP-06 ожидается «нет»). Особое мнение independent: B неприемлем |
| C-05 | Физический путь в MVP | **A** в форме «геопроекция измеренного пути» у `measured`, без `PHYSICAL_INFERRED`. После R3 — физический профиль MVP; калибровка — Phase 1.5 (G1.5-geo) |
| C-06 | KV-хранилище | **A′**: GCRA в PG UNLOGGED за портом `RateLimiter`; Valkey — по триггерам (условие №5). Особое мнение backend: B в узкой роли |
| C-07 → C-07′ | PeeringDB до ответа | **C-07′** (R1, R2-3): до `license_grant` — `qa_only` только в `qa_pdb` и только при положительном заключении юриста или после письма. Публичных производных нет; публичный источник — IX-F allowlist. После grant — `pipeline` в объёме grant. Согласие routing и infra — записать в 08 и 03 (R2-5) |
| C-08 | deck.gl | **A**: в MVP — нативные слои MapLibre и `LayerAdapter`. deck.gl — ленивый чанк Phase 2 по триггерам (условие №12) |
| C-09 | RIS Live | **A**: в MVP не используется. Пакетные MRT updates по watchlist — Phase 1.5, RIS Live — Phase 2 при алертах < 15 мин. Особое мнение routing: updates с MVP |
| C-10 | Логический маршрут A→B | **A** + подстановка S0–S4 и потолок по репрезентативности. `logical_inferred` — Phase 2 |

Вопросы заказчику, все в составе G0-1 (discussion-log §12): оператор и юрисдикция; рынок РФ; лимит на лицензии и смета юриста; срок открытия платных функций.

## 5. Ключевые числа — единый источник

Все числа — `[E]`, если не помечено иначе. В скобках — раздел ADF.

### 5.1. NFR и бюджеты производительности (§8.4, D-24, D-26, D-07)

| Метрика | Desktop | Mobile |
|---|---|---|
| Нагрузка: обычный пик | ≈ 15 API RPS, ≈ 94 тайла/с | — |
| Нагрузка: всплеск (проектная точка) | 1 000 сессий, 200 API RPS на origin (R4), 3 000 тайлов/с, ≥ 95% из CDN, без ручного масштабирования | — |
| p95 карточки / логического маршрута / приёма измерения / поиска | ≤ 200 / ≤ 500 / ≤ 300 / ≤ 100 мс | — |
| p95 проверки лимита (PG GCRA) | ≤ 5 мс; превышение — триггер Valkey | — |
| p95 БД-части RIB-вида / операции графа | ≤ 50 мс (D-26), в том числе в окне сборки (G0-10, R4) / ≤ 100 мс при ≤ 300 МБ на процесс (D-07; rustworkx ≈ 20–80 МБ, компактный CSR ≈ 6–25 МБ) | — |
| p95 `compare` холодный / тёплый; событие NOTIFY → SSE; `/readyz`; `/v1/map/layers` на origin (R4, 16 §3.1) | ≤ 1 000 / ≤ 300 мс; ≤ 1 с; ≤ 100 мс; ≤ 100 мс | — |
| p95 ожидания результата измерения | ≤ 2 мин при плановой нагрузке (SLO, G0-3) | — |
| Тайлы: p95 с edge / холодный; hit ratio | ≤ 100 / ≤ 300 мс; ≥ 90% | — |
| Агрегатный тайл (Phase 2) | p95 ≤ 200 КБ gz | — |
| LCP p75 (оболочка) / INP | ≤ 2,5 с / ≤ 200 мс | так же |
| Критический JS (оболочка + поиск, без карты) | ≤ 180 КБ gz | ≤ 180 КБ gz |
| JS до первого кадра карты (MapLibre main + worker ≈ 297 + 147 КБ gz `[V]`; критический JS 180 КБ входит, R4) | ≤ 800 КБ gz | ≤ 700 КБ gz |
| Время до интерактивной карты | ≤ 2,5 с | ≤ 5 с |
| FPS: медиана / p5 | ≥ 55 / ≥ 40 | ≥ 40 / ≥ 30 |
| Память вкладки | — | ≤ 250 МБ |
| Трафик первой загрузки | ≤ 1,5 МБ | ≤ 1,2 МБ |
| Построение маршрута | ≤ 1,2 с | ≤ 2 с |
| Режим экономии | frame time p95 > 28 мс в течение 2 с | так же |
| Время до первого маршрута (продуктовая метрика, §7.4) | ≤ 60 с | ≤ 60 с |

**Лимиты линий (§8.4):**

| Класс линий | Desktop: цель / стресс | Mobile: цель / стресс |
|---|---|---|
| Пользовательские маршруты (≈ 500 вершин) | 8 / 10 | 5 / 8 |
| Агрегаты связей (Phase 2) | top-N 300 в viewport; soft/hard 2 000 / 5 000 | top-N 150; 500 / 1 500 |
| Прочие линии (кабели) | ≤ 5 000 видимых / 50 000 | ≤ 1 500 / 10 000 |

**Уровни деградации клиента:** full; reduced (DPR ≤ 2, упрощённые слои); table-only (нет WebGL2 или потерян контекст).

### 5.2. Бюджет инфраструктуры, USD/мес (§8.1, D-20)

| Статья | MVP |
|---|---|
| Hetzner: app-VM, data-VM, staging почасово, бэкапы VM (+20%) | ≈ 100–140; цены Hetzner в 2026 году поднимались дважды `[V]` |
| Эфемерная ingest-VM | 0–20 |
| Hetzner Object Storage (repo1, MRT-кеш) | ≈ 5–15 (цены `[U]`) |
| Второй провайдер (repo2, невосстановимые объекты, WORM-выгрузка audit) | ≈ 3–5 |
| Cloudflare: Worker $5, R2 (хранение < $1; $0,0185/ГБ·мес с 2027-01-01 `[V]`; Class B сверх 10 млн — $0,36/млн `[V]`), Tunnel, Turnstile | ≈ 5–30 |
| Наблюдаемость (Grafana Cloud Free, Sentry 0–29, Healthchecks, uptime) | ≈ 0–40 |
| Домены и зона тайлов | ≈ 2 |
| Парк ориентиров геолокации | **0 в MVP**; ≈ 50–100 в Phase 1.5 — только по условию №29 |
| **Итого инфраструктура** | **≈ 160–260**. Сумма строк ≈ 115–252, разница — явный запас (FR-11). Phase 1.5 с парком: строки ≈ 165–352, итог ≈ 210–360. При 50–100k MAU — ≈ 650–1 000 |
| Измерения Globalping | ≈ 0–50 + отдельная строка предоплаты кредитов. Под-бакет Phase 1.5 ≈ $1–3 — внутри этой строки |
| Лицензии данных и юрист | Вне потолка, в пределах лимита заказчика (G0-6, G0-7). TeleGeography — `[U]`; MaxMind Commercial — $5–10 тыс./год `[V]` (не планируется) |
| Потолок | ≤ €1 500/мес; ≤ €0,075 на MAU — только при MAU ≥ ≈ 3 тыс. (R4). Факт > 2× оценки — пересмотр (условие №19) |
| Условные ветки R4 (вне базы и итога) | data-VM 32 ГБ ≈ +30–60 (№38); сборка basemap ≈ 5–20 за квартал (№37); Tailscale — тариф `[U]` (№40); relying party RPKI — +0,75 ГБ RAM, без денег (№36) |

### 5.3. Команда, ИМ, резерв, сроки (§7.7, D-19, D-20, «Ревизия 3»)

| Этап | Срок | Команда (FTE инженеров) | ИМ |
|---|---|---|---|
| Phase 0 | 8 недель; сроки gate'ов — раздел «Изменения ревизии 4» | архитектор 1 (в том числе роль geospatial ≈ 0,2 ИМ, R4), backend/data 1, routing 1, frontend 0,75, devops 0,5 + безопасность 0,25 = 4,5; product 0,5; юрист — часы (договор до старта, R4) | ≈ 7,5–8,5 (ёмкость ≈ 8,3). Работы после R3 — ≈ 5,5–6,5; walking skeleton ≈ 3–3,5 зачитывается в 1a/1b; SP-05 — ≈ 0,5–0,75. «Запас Phase 0» ≈ 1,8–2,8 (R4) |
| Phase 1a | 2,5–3 мес. | backend/data 1,5 (в том числе архитектор/техлид 0,5, R4), routing 1, frontend 1,5, devops 0,5 + безопасность 0,25 = 4,75; product 0,5; дизайнер 0,5 | ≈ 12–14 |
| Phase 1b | 2,5–3 мес. | те же 4,75 + QA данных 0,25; дизайнер 0,25 вне ИМ (R4); юрист — часы | ≈ 12,5–15 |
| **До публичной беты, база** | **≈ 7–8 мес.** | — | **≈ 32–37,5** (Phase 1 с зачтённым skeleton — ≈ 27,5–32,5) |
| Резерв 15–20% | + 1–1,5 мес. | — | + 5–7,5. Из резерва на работы ревизий остаётся только lineage — ≈ 0,5–1 ИМ (≈ 7–20%); в 12 это отдельная строка |
| **С резервом — срок для заказчика и roadmap** | **≈ 8–9,5 мес.** | — | **≈ 37–45** |
| Phase 1.5 | ≈ 3–4 мес. | 4 FTE, из них geospatial 0,5 в первые 2–3 мес. (R4) | ≈ 11–16,6: shadow-инференс + QA CAIDA ≈ 1–1,75 (первые 1,5–2 мес.); «Геокалибровка» ≈ 2–2,6 (первые 2–3 мес.) |
| Phase 2 | ≈ 5–7 мес. | 4–5 FTE | ≈ 20–35 |
| Phase 3 | ≈ 6–9 мес. | 5–6 FTE | ≈ 30–50 |
| Вариант с 3 инженерами (+ 0,25 безопасность) | ≈ 10–11,5 мес. база; ≈ 11,5–14 мес. с резервом | — | — |

**После R3** работы MVP сократились на ≈ 1,75–2,25 ИМ, срок не изменился. Освободившееся: ≈ 0,5 ИМ — запас Phase 0 против перегрузки роли routing; ≈ 0,25–0,5 ИМ — UX честного профиля в 1b; остаток — видимый запас 1b.

**Пакет «Геокалибровка»** (≈ 2–2,6 ИМ): эталон, hold-out и `k_m` ≈ 0,75; классификация, под-бакет и непрерывная проверка ≈ 0,5; поправки R3 ≈ 0,15–0,25; области ≈ 0,5–1; системная политика целей и парк ориентиров ≈ 0,1.

**Владелец безопасности:** devops 0,5 → 0,75 FTE или внешний консультант 0,25 FTE (условие №26).

**Деньги команды (R4):** ставка ИМ — допущение 8–12 тыс. USD `[E]` (заказчик подставляет свою): с резервом ≈ $0,30–0,54 млн; Phase 1.5 ≈ $0,09–0,20 млн. Вне ИМ: product 0,5 FTE; дизайнер 0,5 FTE в 1a и 0,25 FTE в 1b; юрист — по смете G0-7.

### 5.4. Квоты, лимиты, стоимость измерений (§5.5, §8.3, §4.2–4.3; routing §A)

| Что | Значение |
|---|---|
| Globalping `[V]` (routing §A) | Без входа — 250 тестов/ч, ≤ 50 probes. С входом — 500 тестов/ч (≈ 12 000 в сутки), ≤ 500 probes. Сверх лимита 1 тест = 1 кредит, $1 = 4 000 кредитов. Собственный probe — +150 тестов в сутки. Обход лимитов дополнительными аккаунтами запрещён (ToS §5). Результаты публичны (ToS §3), ссылка живёт ≈ 6 мес. Таймаут теста ≤ 30 с + ≈ 10 с |
| Ёмкость платформы | ≤ 70% лимита ≈ 350 тестов/ч ≈ 252 тыс./мес (350 × 720). Доля пользователя ≤ ~5% часового лимита. На 429 — немедленное снижение. Admission control при ожидании > 60 с. TTL в очереди 2–5 мин |
| Тесты SP-05 и Phase 1.5 | SP-05 (Phase 0) — ≈ 2–5 тыс. целевых тестов. SP-05 до G0-2 — только внутренние R&D (R4). Под-бакет системных тестов (Phase 1.5) — ≤ 5% ≈ 12,6 тыс./мес (это число называет письмо, R4); ожидаемо ≈ 3–11 тыс. (рецензент — ≈ 4–13 тыс.) ≈ $1–3. Целевые эталонные ping'и — ≈ 300–600/мес |
| Пресет | MTR, `packets` 5–10, 3 probes. Отдельный ping — только если последний hop недостижим |
| Лимиты на цель (enforce с первого дня) | ≤ 6/ч на IP, ≤ 30/ч на /24, ≤ 200/ч на ASN; превышение — 429 `TARGET_RATE_LIMITED` + `Retry-After` (R4). /24 — только единица лимитов, а не ключ кеша |
| Free, антисибил (старт) | 2 активных; ≤ 10 в сутки; ≤ 5 уникальных целей в сутки; ≤ 3 probes на измерение. Карантин нового аккаунта 24–72 ч — ≤ 3 в сутки. Turnstile; возраст и активность GitHub-аккаунта; блок одноразовых доменов. Расширение — только через ADR |
| Кеш результата | Ключ — точный IP + пресет + селектор probes; TTL 15–60 мин. Старше 30 мин — показывается с возрастом. Для opt-out не отдаётся. Попадание MC не тратит, но считается в уникальных целях (R4) |
| API и SSE | `compare` ≤ 8 маршрутов. `snap_id` ≥ 128 бит; неиспользуемые snapshot'ы живут 12 мес. SSE: heartbeat 15–20 с, поток ≤ 5 мин, ≤ 3 потока на пользователя, на mobile — polling. Пул `api` ≤ 20 соединений на процесс. Манифест `current.json` — `max-age=60`, SWR 60, `stale-if-error` 4 ч; публичные GET — `Cloudflare-CDN-Cache-Control: max-age=60–300, stale-while-revalidate=60, stale-if-error=14400`, браузеру `max-age=0` + ETag; `s-maxage` не используется (R4) |
| Phase 2 | `map/objects`: `z ≥ 5`, ≤ 500 объектов (mobile) / ≤ 2 000 (desktop). Atlas `[V]`: one-off traceroute — 60 кредитов за результат, periodic — 30 |

### 5.5. Данные: объёмы, частоты обновления, retention (§3.1, §3.4, §3.6, D-12, D-26; infra §C, routing §A)

| Что | Значение |
|---|---|
| PG, постоянные данные за 5 лет | ≈ 20–35 ГБ |
| RIB-вид (UNLOGGED) | ≈ 7–8 ГБ на версию (≈ 76,5 млн строк: 60 × 1,094 млн + 40 × 0,270 млн); при смене версии — до 2 версий одновременно |
| `measurement_hop` | ≈ 10⁷ строк за 90 дней при ≈ 0,3 млн измерений (FR-10) — верхняя граница хранения, ожидаемо ≈ 13,5–27 тыс. измерений (R4). Секционирование по месяцу или агрегацию выбирает 06 |
| `route_snapshot` | ≈ 20–50 КБ на штуку; 10⁵ штук — 2–5 ГБ |
| MRT-кеш | ≈ 20–90 ГБ, хранится ≤ 72 ч |
| WAL | без RIB-вида; logged-вариант дал бы ≥ 20 ГБ WAL в сутки |
| Частоты источников | RIS: `bview` — 8 ч, updates — 5 мин `[V]`. RouteViews: RIB — 2 ч, updates — 15 мин (FRR) `[V]`. GeoNames — ежедневно; DB-IP Lite — ежемесячно; iptoasn — ежечасно; RIR stats — ежедневно; CAIDA — ежемесячно (infra §C) |
| Частоты NetScope | RIB-вид — не реже раза в 8 ч, staleness ≤ 10 ч в 95% времени. Разрешение истории: `prefix_origin` — 8 ч, `as_adjacency` — 24 ч. `current_dataset_version` — по `NOTIFY` или таймеру 30 с |
| Retention | Сырой `jsonb` измерений — 90 дней, сводка — бессрочно **без `user_id`**; связь «пользователь — измерение» ≤ 12 мес. (R4). Бэкапы — 14 дней (R4). VRP — суточный снимок, текущий + дата (R4). MRT-кеш ≤ 72 ч. Старые версии манифеста PMTiles ≥ 7 суток. Предыдущая RIB-версия ≥ 10 мин, затем `DROP`. Grafana Cloud — 14 дней, 10k серий `[V]`. Audit — append-only + суточная WORM-выгрузка. PeeringDB — `retention_max_days`, без `poc`. Кеши Phase 1.5 — 30 дней |
| ClickHouse | только при > 10⁹ строк/мес, > 300–500 ГБ или p95 аналитики > 2 с (условие №21) |

### 5.6. RPO, RTO, доступность (§8.2, D-15)

| Параметр | Цель | Предел |
|---|---|---|
| RPO | ≤ 15 мин (WAL, `archive_timeout=60s`) | ≤ 24 ч |
| RTO | ≤ 4 ч (runbook DR на OVH или DO; IaC пересоздаёт окружение < 1 ч) | ≤ 8 ч |
| Отзыв источника | тайлы — ≤ 4 ч; источник целиком — ≤ 1 рабочий день | — |
| Restore-test | еженедельный, на эфемерной VM | — |
| Деградация | при падении origin карта работает (`current.json` и тайлы из R2), кешированные ответы — до 4 ч; read-only — 503 `SERVICE_READ_ONLY` на изменяющие запросы; `measured` выключается kill-switch'ем (R4) | — |
| Доступность (R4) | внутренний SLO origin API 99,0% за 30 дней `[E]`; SLA нет | — |

На RIB-вид RPO не распространяется: таблицы UNLOGGED и пересобираются из MRT.

**Доступность — решено в ревизии 4 (S5-38).** SLA в MVP нет. Внутренний SLO — 99,0% за 30 дней для origin API, выведен из RTO (DR ≤ 4 ч ≈ 0,56% + ≈ 3 ч прочих). 99,5% и 99,9% Stage 2 отклонены. Алерты — multiwindow burn rate 14,4× (1 ч / 5 мин, page) и 6× (6 ч / 30 мин, ticket), `SLO_AVAIL_TARGET = 0,99`; статические пороги — страховка.

## 6. Глоссарий

### 6.1. `PathObservation` (§5.1)

- **Поля:** `kind`; `granularity` ∈ {IP, router, AS, IXP, city, facility}; `source_endpoint` и `destination_endpoint`; `vantage_point` (с `position_basis` и `level`); `observed_at`, `valid_as_of`; `direction`, `dst_prefix_matched`; `provenance[]`, `confidence`, `representativeness`, `final_level`; `evidence_class` («измерено из X», «наблюдалось у peer Y», «гипотеза»); `geo_projection` (только у `measured`); `flags` (`flow_stable`, `prepending_removed`, `as_set_present`).
- **Геометрия:** узлы (`pos`, `geo_precision`, `accuracy_radius_m`, `geo_source`, `anchor_kind`, например `ixp_fabric`). `geometry_kind` ∈ {`schematic`, `great_circle`, `area`, `sea_abstract`, `cable_candidate`}.
- **Статусы элемента `RouteSet`:** `ready`, `pending(measurement_id)`, `unavailable(reason_code)`. R4: `GET /v1/routes` одинаков для всех; `measured` — `ready` (курируемые цели) или `unavailable(MEASUREMENT_NOT_REQUESTED)`. `route_id` обратим: `r1.<base64url(spec)>.<release_id>` / `m.<measurement_id>.<result_index>`.
- **Позиция концов логического пути (R4):** IP — город DB-IP; prefix — при одном городе; ASN — нет; дуга — только при `pos` обоих концов.
- **Статусы измерения:** `queued → running → partial → finished | failed | expired | rejected`.

### 6.2. Подстановка S0–S4 (логический путь, §5.4) и L0–L5 (измерение, §5.5)

| Уровень | `method` / критерий | Стартовый B | Потолок |
|---|---|---|---|
| S0 | `BGP_SELF`: AS(A) — peer коллектора | 0,90 | нет |
| S1 | `OBSERVED_SUFFIX`: AS(A) — транзит в наблюдаемом пути | 0,85 | High |
| S2 | `NEIGHBOR_VIEW`: путь upstream-кандидата U; ребро A–U — сегмент-присоединение | 0,70 (один U) | Medium (при нескольких U — набор путей всех U) |
| S3 | `NEAREST_PEER`: peer'ы той же страны или региона; баннер «показан путь из AS X» | 0,90 (R4) | Low |
| S4 | `COMMON_TAIL`: общий хвост у ≥ 50% peer'ов | 0,85 (R4) | Speculative |
| L0 | тот же /24 или /48 — в Globalping **недоступен** (IP probe не отдаётся `[V]`), только Atlas | — | нет |
| L1 / L2 | та же origin AS + город / та же origin AS | — | High / Medium |
| L3 | sibling (группа opaque-id) или единственный upstream-кандидат | — | Medium |
| L4 / L5 | город или страна + общий upstream / страна, eyeball. Только по явному выбору, подпись «региональная выборка». A = город без сети → L4 с потолком Low (FR-5) | — | Low |

Измерение по умолчанию подбирает probe до L3; при равном уровне L — probe-якорь (R4, IR15-1). Ни один уровень S0–S4 не дал пути — `NO_VANTAGE_FOR_SUBSTITUTION`.

### 6.3. Лицензии (§3.5, §6.1, §6.2, D-29)

- **Уровни источников:** A — брать сразу (условия — атрибуция); B — по письменному разрешению; C — платные; «Исключить», «Отложить».
- **Режимы продукта:** `community` и `commercial`.
- **Поля `license_profile`:** `internal_use_allowed` ∈ {`none`, `qa_only`, `pipeline`}; `display_scope` — **множество** ⊆ {`per_object`, `aggregate`, `bulk`} либо `none` / `internal`, без вложенности (R4); `tile_distribution` ∈ {`static`, `api_only`, `none`}; `export_allowed`.
- **Классы вывода:** `per_object` — карточки и маршруты; `aggregate`; `bulk` — PMTiles, списки, экспорт.
- **Эффективная политика** = профиль ∩ grants ∩ режим ∩ статус оператора. Класс вывода должен входить в пересечение разрешённых классов всех предков (`source_set`). Предок с `none` или `internal` запрещает публикацию значения: вместо него `null` + `SOURCE_NOT_DISPLAYABLE` (fail-closed) и запись в audit.
- **`ip_asn_source`** ∈ {`ixf`, `rib`, `iptoasn`; `pdb` — только после grant}.
- **PMTiles-классы:** `base-*`, `open-*`, `ixf-*`, `pdb-*` (только при `bulk` ∈ `display_scope`), `cables-<src>-*`, `agg-*` (Phase 2).
- **`policy_epoch`** (R4) — номер версии эффективной политики; растёт при grant, отзыве, смене режима; входит в ETag, `meta.policy_epoch`, ключ слоя кеша L1.

### 6.4. `reason_code` — полный каталог (§4.4)

Каталог начальный: новые коды согласуются с архитектором.

| Код | Когда |
|---|---|
| `TARGET_NOT_IN_RIB` | цель не покрыта префиксом из нашей RIB |
| `NO_PROBE_WITHIN_LEVEL` | нет probe в допустимом уровне L |
| `LEVEL_REQUIRES_EXPLICIT_CHOICE` | L4–L5 — только по явному выбору |
| `QUOTA_EXHAUSTED` / `PROVIDER_BUDGET_EXHAUSTED` | исчерпана квота пользователя / бюджет провайдера |
| `POLICY_DENIED` / `TARGET_OPTED_OUT` | отказ TargetPolicy / цель в opt-out |
| `SOURCE_NOT_DISPLAYABLE` | недопустимый `source_set` (fail-closed) |
| `KIND_NOT_APPLICABLE` | метрика неприменима к `kind` |
| `ENDPOINT_AMBIGUOUS` / `ENDPOINT_NEEDS_NETWORK_CHOICE` | ввод неоднозначен / город или объект карты — нужно выбрать сеть |
| `GEO_RADIUS_TOO_LARGE` | Радиус диска (100 км × RTT_min + U_anchor) > 300 км, то есть RTT_min > 2 мс при U_anchor = 100 км (ревизия 4, ч. 2, S6-30) |
| `TIME_WINDOW_MISMATCH` | в `compare` разница `observed_at` > 6 ч |
| `PROVIDER_UNAVAILABLE` | провайдер недоступен |
| `DATA_REBUILDING` | нет текущей версии RIB-вида; маршруты недоступны, остальное работает |
| `GEO_PROBE_POSITION_UNVERIFIED` | у hop'а нет диска: probe не якорь |
| `GEO_METHOD_NOT_VALIDATED` | пара (`method`, `hop_class`) не допущена или hop вне области валидности — только Phase 1.5 |
| `ENDPOINT_UNRESOLVABLE` (R4) | hostname не резолвится или резолвер недоступен (FR-7); HTTP 422 |
| `ENDPOINT_NOT_POSITIONED` (R4) | у конечной точки нет позиции (ASN, prefix без единого города, geo-IP до страны): RTT_lb, логическая дуга |
| `NO_VANTAGE_FOR_SUBSTITUTION` (R4) | pfx(B) есть в RIB, но ни один уровень S0–S4 не дал пути |
| `MEASUREMENT_NOT_REQUESTED` (R4) | элемент `measured` в `RouteSet`: измерение не запрашивалось; есть `links.measure` |
| `TARGET_RATE_LIMITED` (R4) | глобальный лимит на цель; HTTP 429 + `Retry-After` |

`UNCONFIRMED_HOP_AS` — флаг в `basis[]`, а не `reason_code`. Транспортные коды Problem (`VALIDATION_ERROR`, `RATE_LIMITED`, `AUTH_REQUIRED`, `SERVICE_READ_ONLY` …) — отдельный словарь 07 §4.4 (R4).

### 6.5. Gates и spike'и (§7.1, §5.6)

| Gate | Условие | При невыполнении |
|---|---|---|
| G0-1 | Заказчик зафиксировал оператора, юрисдикцию, рынок РФ, монетизацию. R4: **G0-1a** (оператор, юрисдикция) — неделя 1; **G0-1b** (рынок РФ, монетизация) — неделя 8; условие публичного `measured` | Регистрация закрыта, RU публично не включается; без G0-1a письма — «оператор будет подтверждён»; без G0-1b к 1b — «BGP-атлас», `measured` по инвайтам |
| G0-2 | Письменное разрешение Globalping (до старта 1b) | «BGP-атлас» |
| G0-3 | p95 ожидания ≤ 2 мин в пределах 70% бюджета, или одобрены кредиты | Урезание пресета; custom limits — блокер беты |
| G0-4 | FPS и JS в бюджете; Worker: hit ≥ 90%, p95 edge ≤ 100 мс | План Б тайлов, деградация mobile |
| G0-5 | Профиль MVP: теги облачного региона приходят в результатах MTR; таблица «регион → метро» сверена; контрактный тест зелёный. Покрытие только отчитывается | Режим «список» |
| G0-6 | Котировка и права TeleGeography — к неделе 6 | C-04 = C |
| G0-7 | Смета юриста и лимит на лицензии утверждены | Лицензионные функции не планируются |
| G0-8 | ≥ 5 интервьюируемых подтверждают сценарий; выборка ≥ 10 интервью, ≥ 3 на сегмент, ≥ ⅓ платят за аналоги (R4) | Пересмотр объёма 1a |
| G0-9 | Grant PeeringDB или продуктовое решение о слое IXP; вход — M3 > 10% → эскалация (R4) | IXP только из IX-F («неполно») или без слоя; `qa_pdb` — только если наполнение разрешено |
| G0-10 | RIB-вид ≤ 10 ГБ, сборка ≤ 30 мин, p95 логического маршрута ≤ 500 мс; p95 БД-части ≤ 50 мс в окне сборки (R4) | настройка памяти → data-VM 32 ГБ (№38) → 40–60 сессий или (peer, origin AS) |
| **G1.5-geo** | Phase 1.5: проверки пар на hold-out (радиус ≥ 90%, грубые ошибки ≥ 95%), затем доля радиусов ≤ 200 км: ≥ 50% — диски и области, 30–50% — только диски | Остаётся профиль MVP |

**Сроки gate'ов (R4):** G0-1a — нед. 1; G0-7 — нед. 2; G0-3 — нед. 5; G0-6, G0-8 — нед. 6; G0-10 — нед. 7; G0-1b, G0-4, G0-5, G0-9 — нед. 8; G0-2 — до старта 1b.

**Spike'и:** SP-01 — письма и юрист; SP-02 — экономика измерений и MTR; SP-03 — BGP и RIB-вид; SP-04 — клиент, edge, нагрузка; SP-05 — профиль геопроекции MVP; SP-06 — кабели без TeleGeography; SP-07 — история; SP-08 — семантика сравнения; SP-09 — TargetPolicy, DPIA, opt-out, лимиты Free; SP-10 — продуктовая валидация; SP-11 — инфраструктура. SP-03, SP-04 и SP-05 — walking skeleton.

### 6.6. Confidence (§5.7, D-21)

- **Элемент c_e** — взвешенное геометрическое среднее факторов; стартовые веса w_B 0,35, w_F 0,15, w_A 0,20, w_G 0,15, w_M 0,15. **R4:** G — только в confidence узла `geo_projection`; для `score` маршрута веса без G: w_B 0,41, w_F 0,18, w_A 0,23, w_M 0,18 `[E]`.
- **Факторы:**
  - **B** — тип наблюдения;
  - **F** — свежесть, F = max(0,3; 2^(−age/T½)); T½ RIB-вида и `as_adjacency` — 24 ч `[E]` (R4);
  - **A** — согласованность источников (Beta-среднее);
  - **G** — точность геолокации, 1/(1 + r/50 км), где r — итоговый `radius_km`. В MVP r = 100–300 км, G ≈ 0,14–0,33. У hop'а без позиции G в среднее не входит;
  - **M** — однозначность IP→AS; понижается при `UNCONFIRMED_HOP_AS`.
- **Уровни:** High ≥ 0,80; Medium 0,50–0,79; Low 0,20–0,49; Speculative < 0,20. При `weakest` < 0,2 уровень понижается. **Потолок ≤ Low** — для `logical_inferred`, гео-гипотез, кабельных кандидатов и морских участков.
- **Репрезентативность** `{level, score, substituted_from, cap}` — потолок итогового уровня (таблица 6.2): `final_level` = min(уровень наблюдения, потолок).
- **UI:** главная подпись — класс доказательства и радиус; две строки — «Достоверность наблюдения» и «Насколько это путь из A»; score — «индекс достоверности (не вероятность)»; Speculative скрыт по умолчанию — свёрнутая строка с кнопкой показа (R4). **Калибровка score** — Phase 2: isotonic regression, цель ECE < 0,05.

### 6.7. Геопроекция (§5.6, D-22, D-30)

- **Профиль MVP:**
  - **probe-якорь** (`position_basis = cloud_region`) — системный тег облачного региона и тег провайдера (`aws-…`, `gcp-…`, `azure-…`, `oci-…`) + ASN провайдера по нашей RIB + заявленный город не дальше U_anchor = 100 км от метро региона (AWS `[V]`, остальные `[E]`). Таблица «регион → метро» — ≈ 100–150 строк. Остальные probes — `declared`, основанием диска не служат;
  - **диск** (`radius_basis = rtt_bound`): центр — якорь, радиус = 100 км × RTT_min + U_anchor, рисуется только при ≤ 300 км. Hop без диска показывается списком с подписью «≤ N км от probe»;
  - **IXP** — подпись «адрес из LAN IXP X» и подсветка объекта; в город IXP hop не ставится;
  - **rDNS** — сырой PTR из `hops[].resolvedHostname` Globalping (R4); **DB-IP** — страна текстом;
  - пунктир «порядок прохождения, не трасса»; областей нет;
  - **город в `compare` 1b** (R4): метро якоря; город одноплощадочного IXP; город B по geo-IP; город hop'а — никогда;
  - диск — по `hops[].geo.radius_km`; `accuracy_radius_m` якоря диском не рисуется (R4); K5 — в отчёте SP-05 (IR15-1).
- **`hop_class`** ∈ {`ixp_lan`, `backbone`, `access` (RTT ≤ 5 мс в AS probe), `dc_cloud`}.
- **`radius_basis`** ∈ {`calibrated`, `rtt_bound`, `gross_floor`} — в MVP только `rtt_bound`. **`position_basis`** `landmark` — с Phase 1.5.
- **`method` геолокации:** явно названы `ixp_lan_ixf` и `ixp_lan_pdb` (после grant). Имена остальных шагов (RTT-близость, rDNS, IPmap, DB-IP prior) задаёт 08.
- **Калиброванный профиль (Phase 1.5):**
  - эталоны: E1 — LAN одноплощадочного IXP, только локальные участники; E2 — RTT ≤ 0,5–1 мс от проверенного probe; E3 — диапазоны облаков (после SP-01); E4 — rDNS, подтверждённый двумя probes; E5 — согласованность по RTT;
  - пороги: радиус ≥ 90%; грубые ошибки ≥ 95% при «не определено» ≤ 25%; n ≥ 100 на групповом hold-out 50/50; `k_m` ∈ [max(1; 2·`r_ref`/`radius_raw`); 3]; τ_hit ≈ 1 мс (потолок 2 мс); τ_miss ≈ 10 мс; `r_gross` ≈ 150–200 км; U_probe ≤ 100 км;
  - `ixp_member_locality` ∈ {`local`, `remote`, `undetermined`}; `calibration_pair`: `pair_kind` ∈ {`path`, `geo`}, `check_kind` ∈ {`radius`, `gross`}.

### 6.8. Прочее

- `rel_type` (Phase 2) ∈ {`p2p`, `a_provider_of_b`, `b_provider_of_a`, `s2s`, `unknown`}.
- `link_geo_hint`: `geometry_kind = schematic`, `evidence` ∈ {`shared_ixp`, `shared_facility`}, ≤ Low.
- «Набор путей» — 60 + 40 сессий, источник RIB-вида. «Топологический набор» — все peer'ы, источник `as_adjacency`.
- «Walking skeleton» — код SP-03/04/05, который становится первой итерацией 1a/1b.

## 7. Фазы (§7, D-19)

| Фаза | Содержание | Выход и gate'ы |
|---|---|---|
| **Phase 0** (8 недель) | SP-01…SP-11; письмо PeeringDB — в первый день. SP-03/04/05 пишутся по стандартам prod, остальные spike'и — одноразовый код. SP-05 исполняет routing, ревью — geospatial (в Phase 0 — роль архитектора, R4) и архитектор (указание R3). Договор с юристом — до старта (R4) | G0-1…G0-10 (сроки — R4) |
| **1a — закрытая бета** (≈ 2,5–3 мес.) | Раздел 1. Закрытость — Cloudflare Access или инвайт-коды (FR-9). Заморозка 1a — середина 1a (R4) | 100% маршрутов с `kind`, provenance, confidence и representativeness; тесты реестра лицензий, невмешательства и отзыва зелёные; NFR 1a выполнены; данные свежее 10 ч в 95% времени |
| **1b — публичная бета** (≈ 2,5–3 мес.) | Раздел 1 | G0-2 и G0-1 пройдены (R4); юрист подтвердил ToS, политику приватности с реестром субпроцессоров, «Как мы измеряем», opt-out, `abuse@`, `security.txt`; учение kill-switch; sweep 2–4 недели в shadow; контрактный тест профиля геопроекции зелёный; отчёт о покрытии — в 15; подпись владельца безопасности (с самооценкой ASVS L1, R4); SLO ожидания; продуктовые метрики собираются |
| **Phase 1.5** (≈ 3–4 мес.) | Shadow-инференс + QA против CAIDA (при охвате S0–S2 < 50% — поднимается в 1b за счёт ступеней 1–2). «Геокалибровка»: владелец — geospatial 0,5 FTE с мес. 1, routing — с мес. 2 (R4). Updates по watchlist (15–60 мин). SEO-оболочка `/as/{asn}`, `/ix/{id}`. Экспорт через `export_allowed`; OG-миниатюры. Кабельные кандидаты — только после G1.5-geo (R4). `logical_inferred` за флагом. Гипотезы точек стыка — после grant PeeringDB, потолок Low. Курируемые цели. Пункты 1b, снятые лестницей | G1.5-geo; условие №11 |
| **Phase 2** (≈ 5–7 мес.) | История и time slider, backfill, детектор изменений, RIS Live при алертах. Публичные `rel_type` и cone, k-альтернативы, latency-сравнение. Адаптер Atlas, OAuth per-user. `agg-*`, deck.gl и globe, Martin, `map/objects`. Проекты | письма, QA инференса, PoC |
| **Phase 3** (≈ 6–9 мес.) | «Наблюдаемая зависимость и концентрация путей» (не «точки отказа»). Публичный API с ключами. Платные тарифы по лицензионному гейту; срок — условие (гейт + G0-1b); SLA, подписка — ADR до гейта (R4). ClickHouse по порогам. Собственные probes — только через ADR | лицензионный гейт, юраудит |

**Лестница сокращений 1b** (§7.7). Ступени снимаются по порядку, снятое переходит в Phase 1.5:

| Ступень | Что снимается | Экономия |
|---|---|---|
| 1 | Кабели | ≈ 1–1,5 ИМ |
| 2 | Сравнение по IXP, городу и RTT | ≈ 1 ИМ |
| 3 | SSE | ≈ 0,5 ИМ |
| 4 | «Области» | применена R3 по построению |
| 5 | Кешированные пользовательские измерения для анонимов | ≈ 0,5 ИМ; закрывает FR-12 |
| 6 | Несколько маршрутов и сравнение на mobile | ≈ 1 ИМ |
| | **Итого** | **≈ 4–4,5 ИМ ≈ 0,85–0,95 мес.** |

**Контрольные точки:** конец Phase 0, середина и конец 1a, середина 1b.
- Отставание ≤ 2 недель покрывается резервом; > 2 недель — ступенями лестницы.
- Если к концу 1a израсходовано > 50% резерва, ступени 1–3 применяются заранее.
- Если резерв исчерпан — объём пересматривается с заказчиком, вплоть до «BGP-атласа».

**Не снимается никогда:** TargetPolicy в режиме enforce, согласие, audit, ledger; kill-switch и его учение; квоты, Turnstile, opt-out; юридические артефакты; тесты лицензий, невмешательства и отзыва; `calibration_pair` типа `path`; контрактный тест профиля геопроекции; provenance, confidence и representativeness в каждом ответе.

**«BGP-атлас»** (§7.5) — если не пройден G0-2. Остаются `logical_observed` с S0–S4, сравнение по AS, карточки, карта и сбор истории без интерфейса. `measured` и геопроекция выключены флагом. Архитектура не меняется.

## 8. Карта «документ → что читать»

Сокращения: ADF — разделы и ≈ строки источника истины; s2 — `stage2/<role>.md`; s3 — `stage3/review-<role>.md`; v — `verification/<role>.md`; DL — `stage3/discussion-log.md`. В каждом отчёте s2 читать раздел «Исправления по итогам проверки фактов» в конце: он отменяет опровергнутые утверждения.

| Документ (владелец) | ADF | Stage 2, 3, проверки |
|---|---|---|
| 02-market-research (product) | §0 (44–64); §5.2 (599–609); §6.2 (1071–1082); §7.4 (1201–1210); 10.10 PRODUCT (2283–2296); 11.3 | s2 product §3–§7, §9; frontend §3 (референс map.kmcd.dev); s3 product; v product |
| 03-data-sources (infra) | «Метод» п. 6–8 (23–42); §3.5 (451–484); §6.1–6.3 (1021–1107); D-12…D-14 (1725–1774); D-28, D-29 (2031–2059); 10.3 INFRA (2167–2183); FR-1, FR-14, R2-3, R2-5; 11.2 №4–8, 16, 19, 21, 23, 24, 31 | s2 infra §B, §C (544–580), §D.1–D.4; routing §A (89–220); geospatial §3.6–3.7; product §8.3; s3 infra; DL §3 (C-02), §5 (C-04), §8 (C-07); v infra, routing |
| 04-technology-comparison (architect) | §1 со столбцом «Отклонено» (68–100); «Метод» п. 4 (14–22); строки «Отклонено» в D-01…D-09, D-15, D-16, D-25 | s2 architect §3.6; backend §3.2–3.10; frontend §4–§6; geospatial §3.2–3.3, §3.7; data §3.4–3.5; devops §3.2–3.6; performance §3.4; DL §7 (C-06), §9 (C-08); v backend, frontend, devops, geospatial |
| 05-system-architecture (architect; диаграммы system-architecture, data-flow) | §2 целиком (104–300): диаграмма — §2.5, потоки — §2.4; D-01, D-02, D-04, D-05, D-07; §8.3 «Изоляция»; FR-8, FR-15(а, б) | s2 architect §3.1–3.9; backend §3.6–3.7, §3.11; `stage3/architecture-draft.md`; `stage3/independent-review-draft.md`; v architect |
| 06-database-design (data; диаграмма database-er) | §3 целиком (304–494; ER — §3.3); §2.2 (владение схемами, BC5 — по R3); §5.6 (поля калибровки, Phase 1.5); D-06, D-26 (1985–2016), D-28, D-29; FR-4, FR-10, FR-11; R2-6 | s2 data §3.1–3.9; geospatial §3.1–3.2; s3 data; v data |
| 07-api-design (backend) | §4 (498–574); §5.1 (580–597); §5.3 (611–618); §5.5 (644–714: TargetPolicy, ledger, кеш); §3.5 (`meta`, атрибуция); §8.3 (аутентификация); D-10, D-11, D-18, D-27; FR-5, FR-7, FR-12, FR-13; R3-7, R3-8 | s2 backend §3.9–3.12; security §6–§9; s3 backend; v backend |
| 08-network-routing-engine (routing; диаграммы network-routing-flow, route-comparison-flow) | §5 целиком (578–1015): профиль MVP — 718–772, калиброванный — 776–935; §3.4; D-07, D-10…D-12, D-21, D-22, D-26, D-27, D-30; 10.2 ROUTING; FR-4…FR-6; R2-1, R2-2, R2-5; R3-1…R3-6; «Ревизия 3» (2551–2630) | s2 routing §A–§D; geospatial §3.4; s3 routing, geospatial; DL §4 (C-03), §6 (C-05), §8 (C-07), §10 (C-09), §11 (C-10); v routing, geospatial |
| 09-frontend-map-architecture (frontend) | §1 (строки SPA, Карта, Геометрия); §2.4 п. 1; §5.1–5.2; §5.6 профиль MVP, п. 6–7; §5.7 «UI»; §5.8; D-08, D-09, D-24, D-30 (2061–2088); §8.4 (1408–1443); FR-6 | s2 frontend §5–§11; geospatial §3.3–3.4, §3.7–3.8; performance §3.2–3.3; s3 frontend, geospatial, performance; v frontend, geospatial |
| 10-infrastructure-devops (devops; диаграмма deployment-architecture) | §2.3 (137–156); §2.5; §8.1–8.2 (1318–1356); D-02, D-15, D-16, D-25; SP-11; FR-9, FR-11(в), FR-13, FR-15(б) | s2 devops (§3.4 — цены, §3.5 — CI/CD, §3.6 — наблюдаемость, §3.7 — DR, §3.10 — стоимость, §3.11 — диаграмма); s3 devops; v devops |
| 11-security (security) | §8.3 (1358–1406); §5.5 «Ворота TargetPolicy», «Прозрачность» (657–714); §7.3 (критерии выхода); §7.7 «Владелец безопасности» (1308–1312); D-11, D-17, D-29, D-31; 10.11 SECURITY; FR-7, FR-12; R3-7 | s2 security (всё); devops §3.9; s3 security; v security |
| 12-mvp-roadmap (product) | §7 (1111–1312); D-19, D-20; «Ревизия 1» FR-3; «Ревизия 3»: бюджет и указания Stage 5 (2602, 2619–2623); 11.1 №4, 11, 20, 23, 24, 29 | s2 product §8.1; architect §3.9; s3 product; `stage4/independent-review-final.md` §7; `…-r3.md` §7 (нагрузка на routing); v product |
| 13-business-model (product) | §6.2 (1071–1082); D-14, D-20; §7.6 (Phase 3); §8.1; DL §3 (C-02), §12 | s2 product §6, §8.2, §9 (только как гипотезы; ограничения — раздел 10); s3 product; v product |
| 14-architecture-decisions (architect) | §9 целиком (1447–2104); §0; §10 (реестр 169); 11.1; три «Ревизии» | DL целиком (C-01…C-10, особые мнения); `stage3/independent-review-draft.md` |
| 15-risks-and-limitations (independent) | §11 (2375–2478): 11.2 переносится без изменений; 11.3; остаточные риски ревизий 1–3; цена варианта C (2583–2588); G0-5 «при невыполнении» | §8 всех трёх `stage4/independent-review-final*.md`; §5 «Риски» каждого s2; все v |
| 16-performance-and-capacity (performance) | §8.4; D-24, D-05, D-07, D-26 (бюджеты); §2.3 (триггер ingest); §5.5 «Ёмкость» (668–688); §3.6; §2.6 (size-limit, Lighthouse, p95); SP-02, SP-03, SP-04; G0-3, G0-4, G0-10; условия №5, 6, 12, 18, 21, 22, 28 | s2 performance (всё); frontend §10; backend §3.1; data §3.2; s3 performance; v performance |

**Все документы (Stage 6):** реестр ADF 10.15 (колонка «документ-владелец»), раздел «Ревизия 4», условия 11.1 №30–40 и факты 11.2 №33–37; раздел «Изменения ревизии 4» этого дайджеста.

Для 00-executive-summary (пишется последним): §0, §1, §7, §8.1, 11.3 и этот дайджест. README: индекс документов и правило приоритета из раздела 0.

## 9. Открытые пункты Stage 4 → документ

| Пункт | Суть | Документ |
|---|---|---|
| FR-4 | `link_geo_hint` для дуг агрегатов; `projection` — только в `compare` | 08, 06 |
| FR-5 | A = город без сети → L4, потолок Low, подпись, явный выбор | 08, 07 |
| FR-6 | ASN-конец — без точки на карте; S3/S4 — схематичный узел vantage с пунктиром; страна peer'а — по коллектору или гео `peer_ip` | 09, 08 |
| FR-7 | DNS-резолв: фиксированный резолвер или DoH через egress-proxy, таймаут, кеш, лимиты; отказ — `ENDPOINT_UNRESOLVABLE` (422; утверждено в R4, S5-53) | 07, 11 |
| FR-8 | procrastinate + SQLAlchemy async + psycopg 3: передача `AsyncConnection` (`driver_connection`); запасной путь — чистый psycopg при приёме измерения (проверка в SP-03) | 05; 15 (11.2 №27) |
| FR-9 | Закрытость 1a: Cloudflare Access или инвайт-коды; внести в реестр субпроцессоров | 10, 12, 11 |
| FR-10 | `measurement_hop` ≈ 10⁷ строк за 90 дней: секционирование по месяцу или агрегация | 06, 16 |
| FR-11 | 8 ч / 24 ч; «BGP-атлас» — сбор истории без интерфейса; запас бюджета назван явно | 06, 12, 10 |
| FR-12 | Согласие «результат виден другим пользователям NetScope»; анонимам — только курируемые цели; кеш, квота и «мои измерения» — R4, S5-57 | 11, 07 |
| FR-13 | `DATA_REBUILDING`; `/readyz` проверяет БД | 07, 10 |
| FR-14 | RIR stats и RDAP — «A после SP-01»; до проверки — имя из iptoasn | 03, 15 |
| FR-15 | (а) роль БД на runtime-роль: `SET LOCAL ROLE` или пулы; (б) механизм единого origin (Worker-маршрут или Pages Functions, `[U]`); пути на origin — `/v1/*`, `/auth/*`, `/readyz`, `/health/data` (R4, S5-52) | 05, 10; (б) — 15 |
| R2-2 + R3-6 | Правило `UNCONFIRMED_HOP_AS`: шаблон A–X–B; AS(A) и origin AS цели не помечаются | 08, 07 (`basis[]`) |
| R2-3 | Хранение PeeringDB: `qa_pdb` — только при положительном заключении юриста; агрегаты не публикуются; фикстуры синтетические | 03, 11, 15 |
| R2-4 / R3 | Правило приоритета реестров 10.12–10.14 над текстом | README, 14 |
| R2-5 | Согласие или особое мнение routing и infra по C-07′; цена — доля IXP-hop'ов вне allowlist и доля `UNCONFIRMED_HOP_AS` | 08, 03 |
| R2-6 | Нормализация в тесте невмешательства; отдельное правило для `/v1/sources` | 05 (fitness), 06 |
| R3-1…R3-5 | Оба профиля геопроекции и G1.5-geo; подписи основания | 08; подписи — 09 |
| R3-7 | Профиль системной политики целей (Phase 1.5): цели, opt-out, лимиты, audit, исключение для LAN IXP, владелец — security; пункты (а)–(в) письма Globalping | 11, 07; письмо — 03, 12 |
| R3-8 | Каталог `reason_code` — полный (раздел 6.4) | 07 |
| Указания R3 | Строка «Геокалибровка» (владелец geospatial, исполнитель routing); строка SP-05 (исполнитель routing, ревью geospatial и архитектор) | 12 |
| Указания R3 | Отчёт о покрытии профиля MVP (11.2 №32); цена варианта C; доля трасс без единого диска при провале G0-5 | 15 |
| §8 проверок R1–R3 | В 15 перенести: 11.2 без изменений; риски 11.3 №4, №7, №8; оговорку R2-3; FR-8, FR-14, FR-15(б). В Phase 1.5 — список непокрытых пар и распределение U_probe | 15 |
| §7.7, R2 | Работы ревизий из резерва — отдельными строками (lineage ≈ 0,5–1 ИМ); пересчёт ИМ в деньги по допущению о ставке `[E]` — рекомендация R1 §7 | 12 |
| Делегировано Stage 5 | Squid (решено в R4, S5-31); OpenTofu или Ansible (10); версия Turf (09); секционирование `measurement_hop` (06); детали системной политики целей (11) | указаны |
| 11.2 №13 | Законы о картах критической инфраструктуры (владелец — юрист) | 15, 11 |
| Доступность (закрыто R4, S5-38) | SLA в MVP нет; внутренний SLO origin API 99,0% / 30 дней; SLI и burn-rate алерты — раздел 5.6 | 10, 16, 15, 13, 14, 00 |
| Реестр 10.15 (R4) | S5-01…S5-76 и IR15-1…IR15-8: решение и документ-владелец правки по каждой позиции | все документы |

## 10. Ловушки согласованности

**Устаревшее в Stage 2 и 3 — не переносить:**

| Встречается в Stage 2/3 | Утверждено |
|---|---|
| asyncpg; два драйвера; outbox по умолчанию | psycopg 3 — единственный драйвер; outbox — запасной (D-03) |
| Valkey или Redis в MVP; SSE fan-out через Valkey; `redis-cell` | Valkey — по триггерам; fan-out — `NOTIFY` (D-04, D-05) |
| `api` ≥ 2 реплик; роль `scheduler` | Один контейнер с N uvicorn; периодику регистрирует `worker-ingest` (D-02) |
| IPinfo Lite как основной; MaxMind GeoLite; данные Cloudflare Radar; PCH | Исключены или отложены (§6.1) |
| Globalping в уровне A; PeeringDB «внутренне сразу» | Globalping — B; PeeringDB — C-07′ |
| Физический коридор как `PHYSICAL_INFERRED` в MVP; радиус IXP LAN 25 км; неопределённость probe 50 км | Профиль MVP; U_anchor = 100 км; IXP без позиции |
| G0-5 = калибровка; E1–E5 в SP-05; `calibration_pair` типа `geo` с 1b | G1.5-geo в Phase 1.5 |
| «Phase 1» = MVP; 7–8,5 мес. / 30–35 ИМ | 1a + 1b; ≈ 8–9,5 мес. / 37–45 ИМ с резервом |
| Агрегаты top-N и `map/objects` в MVP; globe в MVP; 10 маршрутов; initial JS 500 КБ | Phase 2; Mercator; 8 / 5 (по умолчанию 3); 180 КБ и 700/800 КБ |
| Дедупликация по /24; HMAC-метка или `netscope:<hash>`; кнопка «6 probes» | Точный IP; в Globalping без метки, в Atlas — nonce; ≤ 3 probes |
| RIS Live или updates в MVP | Updates — Phase 1.5, RIS Live — Phase 2 |
| `as_link`; (peer, origin AS) по умолчанию; LIST-партиции RIB; pg_partman, h3-pg; cities15000 | `as_adjacency` + `as_rel`; (peer, prefix); отдельные UNLOGGED-таблицы; не в MVP; cities5000 |
| Монетизация: тарифы и страница цен в MVP, NC-источники «под НКО» | Без монетизации; NC исключены в любом режиме; донаты — только после юриста (§6.2) |
| SLO async-измерения p95 < 30 с; доступность 99,5% / 99,9% | p95 ожидания ≤ 2 мин; SLA нет, внутренний SLO origin API 99,0% / 30 дней (R4) |
| «Точки отказа», «единственная точка отказа» | «Наблюдаемая зависимость и концентрация путей» (Phase 3) |

**Устаревшее в Stage 5 — исправлено ревизией 4, не переносить:**

| Встречается в документах Stage 5 | Утверждено (R4) |
|---|---|
| `s-maxage` + `stale-while-revalidate`; «CDN отдаёт данные при падении origin» без условий | `Cloudflare-CDN-Cache-Control` (`max-age`, SWR, `stale-if-error` ≤ 4 ч), браузеру `max-age=0` + ETag; Always Online выключен |
| Манифест `/v1/map/layers` как источник для SPA; копия `current.json` — резерв | Канонический — `current.json` в R2; `/v1/map/layers` — та же запись для API |
| Роль `rpki-rp` с прямым выходом в интернет; «наружу только `integrations` и `ingest`» | Роли нет: VRP — суточный архив RIPE NCC через egress-proxy; прямого выхода нет ни у кого |
| Таблица `route_spec` в слое L2; «элемент `measured` отсутствует» | Обратимый `route_id`; `unavailable(MEASUREMENT_NOT_REQUESTED)` |
| ETag по `dataset_version`; `dataset_version` без состава | ETag с `policy_epoch`; `dataset_version` = `release_id` выпуска `data_release` |
| «Граф CSR (rustworkx)», ≈ 6–25 МБ | Граф в памяти процесса: rustworkx (≈ 20–80 МБ) или компактный CSR |
| «Squid или tinyproxy»; SSH через WireGuard / Tailscale | Squid с allowlist на роль; SSH через Cloudflare Access (Tailscale — ветка №40) |
| `display_scope` — одно значение | Множество классов без вложенности |
| `current_rib_version` в logged-таблице; «цель в RIB» по RIB-виду | UNLOGGED-singleton; «цель в RIB» и IP→AS — по `prefix_origin` |
| `asns bigint[]` или `int[]` без проверки | `int[]` + bogon-фильтр IANA + проверка 0 ASN ≥ 2³¹ |
| `Idempotency-Key` на всех POST; 403 для лимитов на цель | Только создающие POST; 429 `TARGET_RATE_LIMITED` |
| `/v1/prefixes/{cidr}` с `%2F` | `/v1/prefixes/{network}/{length}` |
| G0-1 «желательно к неделе 4», «блокирует только регистрацию» | G0-1a — неделя 1, G0-1b — неделя 8; условие публичного `measured` |
| Сводка измерений «навсегда» без уточнения; связь с пользователем без срока | Сводка без `user_id`; связь ≤ 12 мес. |
| Пожертвования без привязки к функциям до юриста | Только после заключения юриста |
| D-01…D-73 в `15-risks-and-limitations.md` §7 | S5-01…S5-73 (реестр ADF 10.15) |

**Совпадающие обозначения — всегда уточнять:**
- **L0–L5** — уровни подстановки измерения. **L0–L4** в §8.3 — слои rate limiting. **L0–L2** в D-05 — слои кеша. Писать «уровень L3 (подстановка)», «слой лимитов L2», «слой кеша L1».
- **«A» и «B»** — это и конечные точки, и лицензионные уровни A/B/C, и факторы confidence, и варианты C-xx. Писать «точка B», «уровень B (лицензия)», «фактор B».
- **`method`** — это S-метод подстановки (`BGP_SELF`…), метод геолокации (`ixp_lan_ixf`…) или `resolution_method` конечной точки.
- **G0-5** после R3 проверяет только профиль MVP; бывшая методика G0-5 — это G1.5-geo.
- **«Проверенная позиция»:** в MVP — только `cloud_region`; `landmark` — с Phase 1.5.
- **«Коридор»** — устаревший термин. Использовать «диск» (MVP) и «область, не трасса» (только Phase 1.5).
- **`projection`** — только представление в `compare`; дуги агрегатов — `link_geo_hint`.
- **`dataset_version`** — в API это `release_id` выпуска `data_release` (R4); в BC1 `dataset_version` — версия одного источника. Писать «выпуск данных» или «версия источника».
- **«D-xx»** — только решения D-01…D-31. Замечания Stage 5 — S5-xx, замечания 15 §8 — IR15-x.
