# NetScope — Stage 2: отчёт DevOps & Infrastructure Engineer

> Роль: `netscope-devops-engineer`. Дата исследования: **2026-12-14**. Независимое исследование (отчёты других ролей Stage 2 не читались).
> Маркировка: `[V]` — официальный источник, `[S]` — вторичный, `[U]` — не подтверждено, `[E]` — инженерная оценка/расчёт.
> Курс: **1 EUR ≈ 1,12 USD** `[V-производное]` — из страницы Hetzner Server Auction: 86,70 EUR = 96,90 USD (https://www.hetzner.com/sb/). Все цены Hetzner — **без НДС**, если не сказано иное.

---

## 1. Резюме (ключевые выводы)

1. **MVP = Docker Compose на 2 VM (Hetzner Cloud) + Kamal/SSH-деплой, без Kubernetes и без PaaS.** Нагрузка NetScope — это постоянно работающие воркеры ингеста BGP, большая БД PostGIS и статические тайлы; PaaS на таких профилях в 3–4 раза дороже VM (раздел 3.2), а k8s не окупается при <10 узлов и 1–3 командах (раздел 3.3). `[E]`
2. **Цены Hetzner в 2026 изменились радикально — любые «знания 2024–2025» устарели.** Hetzner дважды повышал цены (1 апреля и 15 июня 2026; официально подтверждены даты и факт повышения, цифры — из вторичных источников). Линейка CX/CAX на 2026-12-14 показывает «currently unavailable» (`[V]` hetzner.com/cloud/cost-optimized). Актуальная точка входа по листингу (**но на 2026-12-14 кнопка заказа у CPX22/32/42 тоже помечена «This product is currently unavailable» — доступность к заказу нужно подтвердить в консоли/у поддержки до закупки; запасной вариант — AX42 / OVH / DO**): **CPX22 (2 vCPU/4 GB/80 GB) 16,99 EUR HEL / 19,99 EUR NBG; CPX32 (4/8/160) 30,49 / 35,99; CPX42 (8/16/320) 59,49 / 69,99** `[V]`. Бюджет нужно закладывать с запасом +20–30% на дальнейшие повышения (Hetzner прямо говорит, что дальнейшие корректировки возможны).
3. **Выделенный сервер AX42 (8 ядер Zen4, 64 GB ECC, 2×512 GB NVMe) за 99 EUR/мес + 49 EUR setup** — по соотношению «ресурсы/цена» заметно лучше облачных VM для БД (CPX42 с 16 GB стоит 59–70 EUR) `[V]`. Это основной кандидат для узла БД при росте; для самого первого MVP оставляем облачные VM ради гибкости (почасовой биллинг, снапшоты, быстрое пересоздание).
4. **PostgreSQL+PostGIS — self-hosted на VM в MVP.** У Hetzner нет managed PostgreSQL `[U — не нашёл в прайс-листе]`; managed-варианты (DO 4 GiB/2 vCPU — 60,90 USD, Render 1 CPU/2 GB — 40 USD, RDS m7g.large ≈ 123 USD) в 2–4 раза дороже эквивалента на VM `[V/S]`. Компенсация риска — pgBackRest + автоматизированный тест восстановления.
5. **Бэкапы: pgBackRest 2.60.x в S3-совместимое хранилище (Hetzner Object Storage) + вторая копия в другого провайдера (R2/B2).** Важно: в апреле 2026 pgBackRest был объявлен неподдерживаемым, но 18 мая 2026 проект возобновлён под финансированием AWS, Supabase, pgEdge, Tiger Data, Percona и др.; последний релиз 2.60.1 — 16 ноября 2026 `[V]` (pgbackrest.org/news.html). Запасной вариант — WAL-G v3.0.10 (17 ноября 2026) `[V]`. Целевые показатели MVP: **RPO ≤ 5 мин, RTO ≤ 2 ч** `[E]`.
6. **Тайлы и статика — через Cloudflare: PMTiles в R2 + custom domain + CDN-кэш.** Egress из R2 бесплатен, хранение 0,0185 USD/GB-мес (с 2027-01-01 для новых подписок) `[V]`; планетарная базовая карта Protomaps ≈ 120 GB `[V]` ≈ 2,2 USD/мес. Bunny CDN — резерв (0,01 USD/GB EU/NA, 0,03 Asia, 0,06 MEA; мин. 1 USD/мес) `[V]`. Требует проверки: поведение кэша Cloudflare на range-запросах PMTiles `[U]`.
7. **Observability MVP: Grafana Cloud Free (10k серий, 50 GB логов, 50 GB трейсов, 14 дней, 3 пользователя) `[V]` + Grafana Alloy как единый агент/OTel-коллектор + Sentry (SaaS) + Healthchecks.io для heartbeat'ов пайплайнов.** Self-host LGTM — при выходе за лимиты (≈ с 50k MAU). SigNoz — хорошая альтернатива, но не обязательна.
8. **Свежесть данных — отдельный SLO-класс.** Для каждого источника (RIS/RouteViews/PeeringDB/…) метрика `data_age_seconds` + алерт «возраст > 2× ожидаемого интервала» + dead-man's switch. Частоты обновления источников — зона data-engineer (в этом отчёте плейсхолдеры `[U]`).
9. **Секреты: SOPS + age в git, расшифровка в CI/на хосте.** Infisical/Doppler — когда команда >5 человек или нужна ротация; Vault — избыточен.
10. **Бюджет:** MVP (1–5k MAU) **≈ 110–170 USD/мес**; рост (50–100k MAU, HA-БД, 2 app-ноды, LB) **≈ 600–750 USD/мес**, без стоимости внешних данных (зависимость от `netscope-infra-researcher`). Аналог на AWS — ориентировочно 1 100–1 600 USD/мес `[E, низкая уверенность]`.
11. **Риск, о котором команде надо знать сразу:** правила Hetzner Cloud запрещают «scanning of foreign networks or foreign IP addresses» (`[V]` hetzner.com/legal/cloud-server, §2); формулировка не отличает traceroute от сканирования — до использования VM как зондов нужен письменный запрос в abuse@/support Hetzner. Активные измерения (traceroute по запросу пользователя, зонды) с Hetzner-VM могут вызвать abuse-жалобы/блокировку — нужно решение совместно с routing-engineer и security-engineer (раздел 9, вопрос 1).

---

## 2. Область и метод

**Исследовано:** модели развёртывания; цены Hetzner (Cloud, dedicated, Object Storage, LB), OVH VPS, DigitalOcean, AWS/GCP (частично), PaaS (Fly.io, Render, Railway); managed PostgreSQL; объектные хранилища (R2, B2, Hetzner OS); CDN (Cloudflare, Bunny); CI/CD (лимиты GitHub Actions, Kamal); observability (Grafana Cloud, SigNoz, Sentry, Alloy); бэкапы (pgBackRest, WAL-G); секреты; расчёт стоимости.

**Открытые страницы (WebFetch, 2026-12-14):** hetzner.com/cloud/{regular-performance,cost-optimized,load-balancer}, hetzner.com/storage/object-storage, hetzner.com/dedicated-rootserver/matrix-ax, hetzner.com/sb (+ live_data), hetzner.com/pressroom/*, docs.hetzner.com (IPv4 pricing, volumes, object storage overview), hetzner.com/legal/cloud-server; digitalocean.com/pricing/{droplets,managed-databases,kubernetes}; ovhcloud.com/en/vps; docs.fly.io/about/pricing; render.com/pricing; railway.com/pricing; supabase.com/pricing; developers.cloudflare.com/r2/{pricing,buckets/public-buckets}; docs.protomaps.com/{deploy/cloudflare,basemaps/downloads}; backblaze.com/cloud-storage/pricing; bunny.net/pricing; grafana.com/pricing; sentry.io/pricing; signoz.io/pricing; docs.github.com (billing, limits); pgbackrest.org/news; github.com/wal-g/wal-g/releases; postgresql.org/support/versioning; postgis.net; kamal-deploy.org. Context7: Kamal, pgBackRest, Grafana Alloy.

**Не удалось подтвердить / ограничения:**
- Официальная страница Hetzner «price adjustment» (docs.hetzner.com/…/price-adjustment/) вернула 404; процентные изменения апреля/июня взяты из вторичных источников `[S]`, текущие абсолютные цены — с официальных страниц продуктов `[V]`.
- Цены volumes/snapshots/backups Hetzner с официальных страниц не получены: цифры 0,0572 EUR/GB-мес (volume), 0,0143 EUR/GB-мес (snapshot), +20% (backups) — `[S]`.
- AWS EC2/RDS и GCP: страницы прайсов динамические, цены взяты из вторичных агрегаторов (`[S]`) или оценены (`[E]`).
- Поддержка PostGIS в managed-сервисах (DO, Supabase, Render) со страниц прайсов не подтверждена `[U]`; Neon — `[S]`.
- Возможности S3 Hetzner Object Storage (versioning, Object Lock, lifecycle) — на странице обзора не перечислены `[U]`.
- Поведение Cloudflare cache на range-запросах PMTiles — `[U]`, нужен бенчмарк.
- Версии Kamal/Prometheus/Loki/Tempo сверены только для Kamal (2.12.0 `[V]`).
- Нагрузочные допущения (MAU → RPS → трафик) — `[E]`, зависят от решений frontend/performance/backend-ролей.

---

## 3. Основная часть

### 3.1. Допущения о системе (для расчётов)

Архитектура других ролей на Stage 2 неизвестна; принимаю рабочую гипотезу (изменится на Stage 3):

| Компонент | Допущение | Влияние на инфраструктуру |
|---|---|---|
| БД | PostgreSQL 18 (или 19) + PostGIS 3.7 (`[V]` PG 19.0 вышел 2026-11-19 — актуальная минорная PG 19 это 19.0; PG 18 — 18.7; PG 14 EOL, последний релиз 2026-11-12; PostGIS 3.7.0 от 2026-10-29 заявляет поддержку PG 14–19 `[S]` postgis.net/docs/manual-3.7/release_notes.html — страница compatibility была недоступна (403), перед фиксацией сверить на целевом образе) | Базовое решение; ClickHouse/Timescale — только при подтверждённой необходимости (вопрос data-engineer) |
| Backend | Один API-сервис (язык не фиксирую) + фоновые воркеры + Redis (кэш/очередь) | 1 образ API, 1 образ worker; брокер — Redis (NATS/Kafka не нужны в MVP) |
| Тайлы | Оверлеи NetScope (AS, IXP, ЦОД, кабели) — собственные PMTiles; базовая карта — PMTiles Protomaps | Статическое хранилище + CDN; БД не участвует в раздаче тайлов |
| Ингест | BGP-данные (MRT RIB, апдейты), PeeringDB, кабели, GeoIP — батчи по расписанию + возможно live-стрим | CPU/диск-пики, сырые дампы — во временном хранилище/объектном S3, не в БД |
| Измерения | Возможны проактивные traceroute/пробы | См. риск ToS Hetzner |
| Аудитория | Глобальная, 1–5k MAU (MVP) → 50–100k MAU | CDN обязателен с первого дня |

Профиль нагрузки `[E]`: MAU 5k → ≈ 150–300 DAU, пиковая конкурентность ≈ 10–30 сессий, API ≈ 1–5 RPS пик; MAU 100k → пик 200–400 сессий, API 30–120 RPS (после CDN/кэша), тайловые запросы 90%+ обслуживаются CDN. Размер БД: ядро (AS, префиксы-агрегаты, IXP, кабели, связи) — десятки GB; история — сотни GB (зависит от глубины; зона data-engineer).

### 3.2. Модели развёртывания: сравнение

| Критерий | A. 1–2 VM + Compose (+Kamal) | B. PaaS (Fly.io / Render / Railway) | C. Kubernetes (k3s / managed) |
|---|---|---|---|
| Стоимость при постоянной нагрузке (эквивалент 4 vCPU / 16 GB) | Hetzner CPX42 (8 vCPU/16 GB): 59,49 EUR ≈ 67 USD `[V]` | Railway: 4×20 + 16×10 = **240 USD** `[V расчёт]`; Render 4 CPU/16 GB: **225 USD** `[V]`; Fly performance-2x 4 GB 66 USD + 12 GB×6 = **≈ 138 USD** `[V расчёт]` | Узлы как в A + управление; DOKS: контрол-плейн бесплатно (HA +40 USD/мес), воркеры от 12 USD/узел `[V]` |
| Ops-нагрузка | Низкая–средняя (patching, бэкапы БД — на нас) | Минимальная для stateless; БД всё равно сложна | Высокая (кластер, ingress, cert-manager, storage, апгрейды) |
| Подходит для долгоживущих воркеров/БД с большим диском | Да | Ограниченно (Fly volumes 0,15 USD/GB `[V]`, Railway volumes 0,15 USD/GB `[V]`; PostGIS на managed — `[U]`) | Да, но stateful в k8s — сложно |
| Egress | Hetzner: 20 TB включено на EU VM `[V]`, далее ≈ 1 EUR/TB `[S]` | Fly 0,02 USD/GB EU/NA `[V]`; Railway 0,05 USD/GB `[V]`; Render 0,15 USD/GB после лимита `[V]` | Зависит от облака |
| Preview-окружения на PR | Вручную / скрипт | Из коробки (Render/Railway) | Через ArgoCD ApplicationSet — трудозатратно |
| Lock-in | Минимальный | Средний | Низкий (портируемо) |
| Время до первого деплоя | 1–2 дня | Часы | 1–2 недели |

**Эквивалент для Fly:** shared-cpu-2x 2 GB = 13,39 USD; extra RAM 6 USD/GB; managed Postgres (MPG) Basic = 38 USD + 0,28 USD/GB хранения `[V]` — для БД 200 GB = 38 + 56 = 94 USD, но расширения (PostGIS) и PITR-настройки требуют проверки `[U]`.

**Вывод:** вариант A. PaaS уместен для статического фронтенда (Cloudflare Pages) и прототипов, но не для ядра с ингестом и PostGIS.

### 3.3. Когда Kubernetes оправдан (критерии перехода)

Переход рассматривать, когда выполняются **≥3 из 6** (`[E]`, обоснование — принципы ТЗ №3–4: не усложнять MVP):

| # | Триггер | Порог |
|---|---|---|
| 1 | Число независимо деплоящихся сервисов | > 6–8 (сейчас ожидаем 2–4: api, worker(s), ingest, tile-builder) |
| 2 | Число узлов | > 8–10 (и растёт) |
| 3 | Нужна автоскейлинг-эластичность (пики от событий: массовые BGP-инциденты → всплеск трафика) | Пик/среднее > 5× и не гасится CDN/кэшем |
| 4 | Несколько команд / нужны изолированные namespace, RBAC, политики | ≥ 3 команд |
| 5 | Нужна многорегиональность с auto-failover | SLA ≥ 99,95% |
| 6 | Эфемерные окружения на каждый PR как требование процесса | Да |

Пока не выполнено — Compose + Kamal. Если триггеры сработали: **managed k8s предпочтительнее self-managed**; на Hetzner managed k8s не найден `[U]`, поэтому либо k3s на VM (сообщество: `hetzner-k3s` `[U]`), либо DOKS (контрол-плейн free, HA +40 USD `[V]`). ArgoCD (GitOps) оправдан **только** вместе с k8s.

**Эволюционный путь без переписывания:** контейнеры/12-factor/healthcheck-эндпоинты/конфиг через env — делаем с первого дня, чтобы Compose→k8s был механической миграцией.

### 3.4. Хостинг: актуальные цены (2026-12-14)

#### 3.4.1. Hetzner — что произошло в 2026

| Дата | Событие | Статус |
|---|---|---|
| 2026-02-02 | Повышение setup-fee dedicated; предупреждение о будущем росте цен | `[V]` hetzner.com/pressroom/statement-setup-fees-adjustment/ |
| 2026-02-23 → 2026-04-01 | Повышение цен на существующие продукты и новые заказы (причина — стоимость инфраструктуры и железа) | `[V]` hetzner.com/pressroom/statement-price-adjustment/; величина +30–37% на Cloud — `[S]` Tom's Hardware («до 37%»), Igor's Lab (30–35%); The Register называет «до 50%»; официального процента нет |
| 2026-04-29 | Повторная корректировка setup-fee (рост RAM/NVMe) | `[V]` hetzner.com/pressroom/statement-on%20the-latest-adjustment-to%20setup-fees/ |
| 2026-06-15 | Стандартизация dedicated (суффиксы -1/-2/-3, «Ltd»), рост ежемесячных цен для новых заказов и ресайзов; setup-fee снижены; **не затронуты**: Server Auction, IP, Storage, LB, Volumes, Snapshots, Object Storage; существующие серверы без изменений; июньское повышение касается **только новых заказов и ресайзов**, не затронуты также Snapshots, Storage, web hosting, managed servers (апрельское затронуло и существующие продукты) | `[V]` hetzner.com/pressroom/standardization-and-price-adjustment-of-our-server-products/; CPX +144–175%, CCX +113–173% — `[S]` |
| ≈ 2026-11-10 | Снижение цен Helsinki CPX/CCX ≈ 15% для новых заказов | `[S]` (одиночный источник) — согласуется с тем, что на странице HEL дешевле NBG |
| 2026-12-14 | Линейка CX/CAX: «This product is currently unavailable» | `[V]` hetzner.com/cloud/cost-optimized/ |

**Практические следствия:** (1) не планировать на CX/CAX (ARM-образы не нужны в MVP — собираем linux/amd64); (2) HEL дешевле NBG/FSN на 15–17%; (3) закладывать риск новых повышений; (4) у существующих серверов цена «старая» — заказывать на MVP сразу нужные размеры, чтобы не ресайзить.

#### 3.4.2. Hetzner Cloud — «Regular Performance» (CPX), excl. VAT `[V]` hetzner.com/cloud/regular-performance/

| План | vCPU/RAM/NVMe | HEL1 | FSN1/NBG1 | Трафик (EU) |
|---|---|---|---|---|
| CPX12 | 1 / 2 GB / 40 GB | 9,99 | 11,99 | 20 TB |
| **CPX22** | 2 / 4 GB / 80 GB | **16,99** | 19,99 | 20 TB |
| **CPX32** | 4 / 8 GB / 160 GB | **30,49** | 35,99 | 20 TB |
| **CPX42** | 8 / 16 GB / 320 GB | **59,49** | 69,99 | 20 TB |
| CPX52 | 12 / 24 GB / 480 GB | 85,49 | 100,99 | 20 TB |
| CPX62 | 16 / 32 GB / 640 GB | 110,99 | 130,49 | 20 TB |

(EUR/мес.) US-локации (Ashburn/Hillsboro): CPX11 17,99, CPX21 32,49, CPX31 62,99, 1–5 TB трафика; Singapore: CPX22 26,99, 1 TB. Для нашей глобальной аудитории размещение origin в US/SG не оправдано — используем CDN.

Прочие позиции Hetzner: LB11 7,49 / LB21 21,49 / LB31 42,99 EUR (1/2/3 TB) `[V]`; Primary IPv4 0,50 EUR, Floating IPv4 3,00 EUR `[V]` (docs.hetzner.com/general/infrastructure-and-availability/ipv4-pricing/, обновлено 2026-11-27); Volumes 10 GB–10 TB `[V]`, цена ≈ 0,0572 EUR/GB-мес `[S]`; snapshots ≈ 0,0143 EUR/GB `[S]`; backups +20% `[S]`; SLA на Cloud Server — 99,9%/мес на сервер; формулировка смешанная: §2 «commercially reasonable efforts» (target), §4 — «guaranteed availability» с компенсацией; не покрывает снапшоты/бэкапы/LB `[V]`.

#### 3.4.3. Hetzner dedicated

| Модель | CPU / RAM / диски | EUR/мес | Setup |
|---|---|---|---|
| **AX42** | Ryzen 7 PRO 8700GE 8c / 64 GB ECC DDR5 / 2×512 GB NVMe | **99,00** | 49,00 |
| AX102 | Ryzen 9 7950X3D 16c / 128 GB / 2×1,92 TB NVMe | 259,00 | 129,00 |
| AX162 | EPYC 9454P 48c / 128–512 GB / 2×1,92 TB+ | 614,00 | 304,00 |
| Server Auction | i7-6700/7700, 32–64 GB, 2×SSD/HDD | от 86,70 | 0 |

`[V]` hetzner.com/dedicated-rootserver/matrix-ax/, hetzner.com/sb/. Трафик безлимитный на 1 Gbit/s. Вывод: Auction (старые Skylake/Kaby Lake, 86,70 EUR) стал хуже AX42; AX42 — оптимальный «кирпич» для БД и ингеста.

#### 3.4.4. Другие провайдеры

| Провайдер | Пример для 4 vCPU / 8 GB | Цена | Трафик | Комментарий |
|---|---|---|---|---|
| Hetzner CPX32 HEL | 4 / 8 / 160 GB | 30,49 EUR ≈ 34 USD `[V]` | 20 TB | Эталон «цена/качество» |
| OVH VPS-2 | 4 / 8 / 75 GB NVMe | от 8,50 USD «from» `[V]` | безлимит при 1 Gbps | Очень дёшево, но условия «from» (срок контракта?), локации/SLA не проверены `[U]` — кандидат для второго провайдера (DR/измерительные зонды) |
| DigitalOcean Basic | 4 vCPU / 8 GiB / 160 GiB | 48 USD `[V]` | 5 000 GiB | Overage-тариф не получен `[U]`; managed PG от 60,90 USD (2 vCPU/4 GiB) `[V]` |
| AWS (m7g/t4g) | m7g.large 2 vCPU/8 GiB | ≈ 60–65 USD/мес on-demand `[E]`, RDS db.m7g.large ≈ 123 USD, db.t4g.large ≈ 94 USD `[S]` bytebase.com/dbcost | egress ≈ 0,09 USD/GB `[S]`, 100 GB/мес бесплатно `[V]` aws.amazon.com/ec2/pricing/on-demand | Дорого для постоянной нагрузки; сильные стороны — сервисы, не цена |
| GCP | e2-standard-2 ≈ 49 USD `[E]` | Cloud SQL: vCPU ≈ 0,041–0,054 USD/ч, RAM ≈ 0,007–0,009 USD/GiB-ч `[S]` (Enterprise, зависит от региона), HA ≈ ×2 | — | Нет причин в MVP |

**Рекомендация по провайдеру:** Hetzner (HEL) для основной площадки. Второй провайдер (OVH или DO) — для внешнего мониторинга, копии бэкапов и (возможно) измерительных зондов.

#### 3.4.5. PostgreSQL: managed vs self-hosted

| Вариант | Конфиг ≈ 4 vCPU / 16 GB / 300 GB | Цена/мес | PostGIS | PITR | Оценка |
|---|---|---|---|---|---|
| Self-hosted на Hetzner CPX42 | 8 vCPU/16 GB/320 GB | 59,49 EUR ≈ 67 USD + OS 0,50 | Да (свой образ) | pgBackRest, свой | Выбор MVP |
| Self-hosted AX42 | 8c/64 GB/2×512 GB | 99 EUR ≈ 111 USD | Да | свой | Выбор роста |
| DigitalOcean Managed PG | 4 vCPU/8 GiB, 140–280 GiB | 122,10 USD + хранение 0,215 USD/GiB `[V]`; HA-standby — цена не показана `[U]` | `[U]` | `[U]` | В 2–4× дороже, ниже ops |
| Render Postgres | 4 CPU/16 GB | 200 USD + 0,30 USD/GB `[V]` | `[U]` | 3 дня Hobby / 7 дней Pro `[V]` | Дорого |
| Supabase Pro | Small/Medium compute | 25 + 15…60 USD, диск 8 GB включено, далее 0,125 USD/GB `[V]`; PITR **+100 USD/мес** за 7 дней `[V]` | `[U]` (на странице нет) | Платно | Не наш профиль (BaaS) |
| Fly MPG Basic | — | 38 USD + 0,28 USD/GB `[V]` | `[U]` | `[U]` | Запасной |
| AWS RDS (m7g.large, режим в источнике не указан) | 2 vCPU/8 GiB | ≈ 123 USD `[S]` + 0,115 USD/GB `[E]` | Да `[U]` | Да | Multi-AZ ≈ ×2 |
| Crunchy Bridge Hobby / Neon | — | 35 USD (Hobby) `[S]`; Neon поддерживает PostGIS `[S]` | Да | Да | Дорого на постоянной нагрузке |

**Решение:** self-hosted в MVP — разница ≈ 55–200 USD/мес в пользу VM; риск закрываем автоматическим тестом восстановления (раздел 7). Пересмотр: если нет компетенций DBA — DO Managed PG (60,90 USD за 2 vCPU/4 GiB) как «страховочный» вариант `[E]`.

#### 3.4.6. Объектное хранилище и CDN

| Сервис | Хранение | Egress | Операции | Примечание |
|---|---|---|---|---|
| **Hetzner Object Storage** | 6,49 EUR/мес включает 1 TB хранения + 1 TB egress; сверх — 0,0087 EUR/TB-час ≈ 6,47 EUR/TB-мес `[V]` | сверх квоты ≈ 1 EUR/TB `[S]` (на странице опечатка «1,0000 per hour») | S3 PUT/GET/DELETE бесплатны; объекты <64 KB тарифицируются как 64 KB `[V]` | Лимиты: 750 req/s на bucket и source IP, 100 TB/bucket, 5 TB/объект; регионы FSN/NBG/HEL `[V]`; versioning/Object Lock/lifecycle — `[U]` |
| **Cloudflare R2** | 0,0185 USD/GB-мес (с 2027-01-01 для новых подписок; сейчас 0,015) `[V]`; IA 0,01 | **бесплатно** `[V]` | A 4,50 / B 0,36 USD за млн; free: 10 GB, 1 млн A, 10 млн B `[V]` | Custom domain даёт кэширование; r2.dev — только dev, без кэша `[V]` |
| **Backblaze B2** | от 6,95 USD/TB-мес `[V]` | бесплатно до 3× хранимого, далее 0,01 USD/GB; через Cloudflare/Fastly — бесплатно `[V]` | Class A/B/C бесплатно | Хороший 2-й репозиторий бэкапов |
| **Bunny** | цены хранилища не получены `[U]` | CDN: 0,01 (EU/NA), 0,03 (Asia/Oceania), 0,045 (SA), 0,06 (MEA); Volume-сеть 0,005 (10 PoP); мин. 1 USD/мес `[V]` | — | Альтернатива Cloudflare для тайлов |
| **Cloudflare CDN (Free/Pro)** | — | не тарифицируется по трафику `[S]` | — | Условия Free-плана для «больших файлов» через CDN: для R2-контента допустимо `[U — формулировка Service-Specific Terms не однозначна]`; проверить до запуска |
| AWS CloudFront | — | Free flat-rate: 100 GB и 1 млн запросов/мес, Pro 15 USD, Business 200 USD `[V]` | — | Менее выгоден, чем Cloudflare+R2 |

**Хостинг PMTiles — варианты:**

| Вариант | Плюсы | Минусы |
|---|---|---|
| **R2 + Cloudflare custom domain (+Worker Protomaps, 5 USD/мес за 10 млн запросов)** `[V]` | Бесплатный egress, глобальный кэш, зрелая инструкция Protomaps | Latency R2 при cache miss ≥ 500 мс `[V]`; purge очищает всю зону → выделить отдельную зону/домен для тайлов `[V]`; кэш range-запросов `[U]` |
| B2 + Cloudflare (Bandwidth Alliance) | Дёшево, 6,95 USD/TB | Два вендора |
| Hetzner OS публичный bucket напрямую | Дёшево, EU-данные | Нет CDN → latency вне EU; лимит 750 req/s на bucket/IP; не использовать без CDN перед ним |
| Bunny Storage + CDN | Один вендор, цена по региону | Цены хранилища `[U]` |

Объёмы: базовая карта планеты ≈ 120 GB, maxzoom 15, лицензия ODbL (атрибуция OSM обязательна) `[V]` docs.protomaps.com/basemaps/downloads. Оверлеи NetScope — единицы GB `[E]`. Решение по базовой карте — frontend/geospatial.

### 3.5. CI/CD

#### Лимиты и цены GitHub Actions `[V]` (docs.github.com)

| Параметр | Значение |
|---|---|
| Включённые вычисления | Free: 12 USD (≈ 2 000 мин Linux 2-core); Pro/Team: 18 USD (≈ 3 000 мин) |
| Цена Linux 2-core / arm | 0,006 / 0,005 USD/мин, округление вверх до минуты |
| Public-репозитории | Стандартные раннеры бесплатно |
| Self-hosted раннеры | Бесплатны и не расходуют квоту; планировавшаяся плата 0,002 USD/мин была отложена в декабре 2025, новой даты нет `[S]` (dev.to/sengi_runners/…) |
| Конкуренция | Free 20 jobs, Pro 40, Team 60 |
| Макс. длительность job | 6 ч; workflow run — 35 дней |
| Кэш | 10 GB на репозиторий |
| Артефакты/пакеты | 500 MB (Free), 1 GB (Pro), 2 GB (Team); GHCR делит эту квоту с артефактами `[V]` — условия хранения образов в GHCR для private — `[U]` |

**Оценка расхода:** pipeline (lint+тесты+сборка 2 образов) ≈ 8–12 мин × 60 PR/мес ≈ 600–700 мин + деплои ≈ 100 мин → укладывается в 2 000 мин Free/Team `[E]`.

#### Целевой пайплайн

```mermaid
flowchart LR
  PR[Pull Request] --> CI[CI: lint, unit, integ with postgis service, SAST/dep-scan]
  CI --> IMG[Build images linux/amd64 + cache]
  IMG --> REG[(GHCR registry)]
  MAIN[merge to main] --> STG[Deploy staging]
  STG --> SMOKE[Smoke + migration dry-run on restored data copy]
  SMOKE --> APPROVE{Manual approve: GitHub Environment}
  APPROVE --> MIG[Run DB migrations - expand]
  MIG --> PROD[Kamal rolling deploy via kamal-proxy]
  PROD --> VERIFY[Healthcheck + SLO burn-rate gate 10 min]
  VERIFY -->|fail| RB[Kamal rollback]
```

| Аспект | Решение | Обоснование |
|---|---|---|
| Registry | GHCR (или собственный registry:2 на VM — `[E]` fallback) | Нет доп. вендора; квоты — `[U]` |
| Деплой | **Kamal 2.12.0** `[V]` (kamal-deploy.org): imperative-деплой по SSH, kamal-proxy (Go), zero-downtime, rolling restarts, accessories, роли `web`/`workers` `[V]` (Context7 `/websites/kamal-deploy`) | Работает с любым контейнером, не только Rails `[V]`; простая альтернатива k8s |
| Альтернатива | `docker compose pull && up -d` + `docker rollout`/blue-green скрипт | Меньше зависимостей, больше самописного |
| ArgoCD | Не использовать (нужен k8s) | Принцип «не усложнять» |
| Миграции БД | Expand → deploy → contract; миграция — отдельный one-off контейнер перед выкатом; `lock_timeout`, `statement_timeout`, advisory lock; **никаких деструктивных миграций в том же релизе**; миграции PostGIS-индексов — `CREATE INDEX CONCURRENTLY` | Откат кода без отката схемы |
| Стратегии выката | API — rolling через kamal-proxy; воркеры — graceful drain + идемпотентные задачи; фронтенд — иммутабельные хэш-ассеты в CDN + атомарное переключение `index.html`; **canary** — только при росте (feature flags) | Для 2–4 нод canary избыточен |
| Окружения | dev (compose локально), staging (почасовой Hetzner VM CPX22 16,99 EUR, включается по необходимости или постоянно), prod | Staging использует seed/срез анонимизированных данных |
| Раннеры | GitHub-hosted; self-hosted — только если >3 000 мин/мес | Отложенная платёжная политика GitHub — риск |
| Безопасность CI | OIDC где возможно, GitHub Environments + required reviewers, SSH-ключ деплоя с ограничением команд, сканирование образов (Trivy `[U — версия не проверялась]`), SBOM | Совместно с security-engineer |

### 3.6. Observability

#### Выбор стека

| Критерий | Self-host LGTM (Prometheus + Loki + Tempo + Grafana) | **Grafana Cloud Free → Pro** | SigNoz (self-host / Cloud) |
|---|---|---|---|
| Стоимость MVP | 0 USD лицензий + ≈ 2 GB RAM, диск, ops | **0 USD**: 10k серий, 50 GB логов, 50 GB трейсов, 14 дней, 3 пользователя `[V]` | Cloud от 49 USD/мес (раньше 199); логи/трейсы 0,30 USD/GB; метрики 0,10 USD/млн samples `[V]`; CE бесплатно, лицензия на странице не раскрыта `[U]` |
| Pro-тариф | — | 19 USD/мес платформа + метрики от 6,50 USD/1k серий, логи/трейсы 0,05 + 0,40 + 0,10 USD/GB, пользователь от 8 USD `[V]` | — |
| Наблюдаемость при падении VM | Падает вместе с хостом (нужен внешний пинг) | **Внешняя** — видит падение хоста | Self-host — как LGTM |
| OTel | Alloy/Collector → OTLP | OTLP нативно через Alloy `[V]` | OTLP нативно, ClickHouse внутри |
| Ops | Средняя | Минимальная | Средняя (ClickHouse) |
| Риск | Забыть бэкапы/ретеншн | Лимиты 10k серий; high-cardinality ударит по счёту | Меньше экосистемных дашбордов |

**Рекомендация MVP:** **Grafana Cloud Free + Grafana Alloy** (один агент: метрики `prometheus.exporter.*`, логи `loki.source.docker`, OTLP-приёмник; пример конфигурации подтверждён Context7 `/grafana/alloy`: `loki.source.docker`, `otelcol.receiver.otlp`, `prometheus.remote_write`). Бюджет серий 10k: node_exporter ≈ 500–1 000/хост, postgres_exporter ≈ 300–600, приложение (RED + бизнес-метрики) ≤ 2 000 `[E]` — укладываемся; запрет high-cardinality лейблов (`asn`, `prefix` — **не** лейблы метрик). Self-host LGTM на выделенной VM CPX22 (16,99 EUR) — при >10k серий или >50 GB логов/мес или требованиях к хранению данных в ЕС.

**Sentry:** SaaS — Developer free (1 пользователь, 5 000 ошибок, 30 дней), Team 26–29 USD (50k ошибок), Business 80–89 USD `[V]` sentry.io/pricing. Self-host Sentry **не рекомендую** (тяжёлый стек; требования по ресурсам `[U]`). Лёгкая альтернатива — GlitchTip `[U]`. MVP: Developer → Team при >1 разработчика.

**Uptime/внешний контроль:** Healthchecks.io (free 20 чеков `[S]`) — heartbeat пайплайнов и бэкапов; внешний HTTP-пинг — UptimeRobot/Better Stack free (Better Stack free помечен как «для личных проектов» `[S]` — для коммерции осторожно) или Uptime Kuma на VM у **другого** провайдера.

**OpenTelemetry:** инструментировать приложение OTel SDK (HTTP/DB/очереди), экспорт OTLP → Alloy → Grafana Cloud; трейсинг — head-sampling 10% + 100% ошибок/медленных (tail-sampling в Alloy) `[E]`; корреляция trace_id в JSON-логах; БД — `pg_stat_statements` + auto_explain для медленных PostGIS-запросов.

#### SLO и алерты (предложение)

| SLO | Цель | Окно | Источник SLI |
|---|---|---|---|
| Доступность API (`/api/v1/*`, 5xx исключая 429) | 99,5% (бюджет ≈ 3,6 ч/мес) → 99,9% в росте | 30 д | RED-метрики API |
| Доступность тайлов/статики | 99,9% | 30 д | Synthetic-проверка через CDN + CF analytics |
| Latency API (кэшируемые чтения) | p95 < 300 мс, p99 < 1 с | 30 д | Гистограмма |
| Latency spatial-запросов (`/map/objects`) | p95 < 500 мс | 30 д | Гистограмма |
| Асинхронные задачи (route trace) | p95 < 30 с до результата `[U — зависит от routing-engineer]` | 7 д | Метрика очереди |
| **Свежесть данных** (по источникам) | возраст < 2× интервала обновления источника | непрерывно | `data_age_seconds{source}` |
| Бэкап/PITR | Последний успешный full ≤ 8 дней, WAL-архив отстаёт ≤ 5 мин; restore-test ≤ 35 дней | непрерывно | pgBackRest `info` + heartbeat |

**Алерты (page vs ticket):**

| Серьёзность | Условие | Канал |
|---|---|---|
| Page | API error-rate burn-rate 14,4× за 1 ч (быстрое сгорание бюджета) | Telegram/SMS (Grafana IRM: 3 пользователя бесплатно `[V]`) |
| Page | Postgres недоступен / репликация лаг > 5 мин (в HA) / WAL archive failing > 10 мин | то же |
| Page | Диск БД > 85%, или ожидаемое заполнение < 24 ч | то же |
| Ticket | Burn-rate 1× за 3 дня; сертификат < 14 дней; обновление образа ОС | email/issue |
| Ticket | `data_age` источника > 2× интервала; > 4× — page | см. ниже |

#### Мониторинг свежести данных пайплайнов

Каждый воркер ингеста пишет:
- `netscope_pipeline_last_success_timestamp_seconds{source,pipeline}` (gauge);
- `netscope_pipeline_data_age_seconds{source}` = now − max(timestamp данных в источнике) (**не** время запуска, а возраст самих данных: для MRT-дампа — время дампа);
- `netscope_pipeline_rows_total{source,result}` и сравнение объёма с предыдущим запуском (аномалия ±30% → алерт «качество»);
- heartbeat в Healthchecks.io при успешном завершении (dead-man's switch: сработает, если воркер завис/не запущен/упала сама система метрик).

| Источник | Ожидаемый интервал | Порог ticket / page |
|---|---|---|
| RIPE RIS / RouteViews (RIB dumps) | `[U]` — определяет data-engineer | 2× / 4× |
| RIS Live / live-стрим (если используется) | секунды–минуты `[U]` | 5 мин / 15 мин |
| PeeringDB | `[U]` | 2× / 4× |
| Submarine Cable Map, GeoNames, GeoLite2 | дни–недели `[U]` | 2× / 4× |

В UI отображать «данные актуальны на …» из тех же метрик (контракт с frontend).

### 3.7. Бэкапы и DR

**Инструмент:**

| Критерий | **pgBackRest 2.60.1** | WAL-G v3.0.10 | Barman |
|---|---|---|---|
| Статус 2026 | 2026-04-27: «no longer maintained»; 2026-05-18: проект продолжается, спонсоры AWS, Supabase, pgEdge, Tiger Data, Percona, Eon (+Xata, Dalibo, Data Egret); релиз 2026-11-16 `[V]` | релиз 2026-11-17, preview 3.0.11 от 2026-12-02; CI на PG 10, 14–18 `[V]` | `[U]` |
| S3-репозиторий | Да: `repo-s3-bucket/endpoint/key/uri-style`, шифрование репозитория (`repo-cipher-type`), SSE `[V]` Context7 | Да | `[U]` |
| Несколько репозиториев | Да (repo1/repo2) `[U — подтвердить по версии]` | Ограниченно | — |
| Инкрементальные/блочные, backup-standby, `--checksum-page` | Да `[V]` | Дельта-бэкапы | — |
| Вердикт | **Основной** | Запасной (сменить, если project health ухудшится) | Не рассматриваем |

**Схема (MVP):**

| Параметр | Значение |
|---|---|
| WAL-архив | `archive_mode=on`, `archive_command=pgbackrest archive-push`, `archive_timeout=60s`; async-архив |
| Бэкапы | full — раз в неделю, diff — ежедневно; `repo-retention-full=2`, WAL — на 14 дней |
| Репозитории | repo1 — Hetzner Object Storage (тот же регион, быстрое восстановление; **другой DC-парк предпочтителен**: БД в HEL → repo в FSN/NBG), repo2 — Cloudflare R2 или B2 (другой провайдер, шифрование) |
| Шифрование | клиентское AES (ключ в SOPS+age; **копия ключа вне инфраструктуры** — иначе бэкапы бесполезны) |
| Тест восстановления | Автоматически раз в неделю: эфемерная VM → `pgbackrest restore --type=time` → прогон SQL-проверок (счётчики AS/IXP, PostGIS-индексы) → heartbeat; ручной DR-drill раз в квартал |
| Стоимость | 200 GB БД ≈ 100 GB сжатых + WAL ≈ 150 GB в repo1 (в 1 TB квоте Hetzner OS) + ≈ 150 GB в R2 (≈ 2,8 USD) `[E]` |

**RPO/RTO по категориям данных:**

| Категория | Содержимое | RPO | RTO | Способ |
|---|---|---|---|---|
| T1 — пользовательское | аккаунты, сохранённые маршруты, проекты (Phase 3) | ≤ 5 мин (MVP), ≈ 0 при sync-реплике (рост) | ≤ 2 ч (MVP), ≤ 5–15 мин (рост, Patroni) | pgBackRest PITR → реплика |
| T2 — производное | граф инфраструктуры, агрегаты, связи AS | ≤ 24 ч (можно пересобрать) | ≤ 4–8 ч (restore + пересчёт индексов) | pgBackRest; fallback — пересборка из источников |
| T3 — сырьё | MRT-дампы, сырые ответы API | не бэкапим | перекачка из первоисточников (внимание: ретеншн источника) `[U]` | S3 как кэш, не как архив |
| T4 — конфигурация | IaC, compose, секреты (зашифрованные) | 0 | ≤ 1 ч | git |
| T5 — тайлы | PMTiles | 0 | перегенерация + заливка | воспроизводимо из пайплайна |

**RTO-оценка:** 200 GB БД, скачивание при ≈ 1 Gbit/s (реально 300–600 Mbit/s) ≈ 45–90 мин + WAL replay + прогрев кэша ⇒ **RTO ≈ 1,5–2 ч** `[E]`.
Ограничение Hetzner Object Storage: «uploaded objects are immutable» `[V]`, но Object Lock/versioning — `[U]`: защиту от удаления/шифровальщика даёт **вторая копия у другого провайдера с отдельными ключами** (ключ записи ≠ ключ удаления, если провайдер позволяет).

### 3.8. Отказоустойчивость и масштабирование

**Чего достаточно в MVP:**
- Один origin-узел с автоперезапуском (`restart: unless-stopped`, healthchecks) + **CDN-слой, который переживает падение origin** для тайлов/статики (PMTiles в R2 и фронтенд на Cloudflare Pages/R2 не зависят от VM);
- Деградация «read-only»: если БД недоступна — API отдаёт кэшированные ответы (Redis/CDN `stale-while-revalidate`/`stale-if-error`), фронтенд показывает баннер;
- Внешний uptime-мониторинг + алерты; бэкапы с тестом восстановления; IaC (Terraform/OpenTofu `[U]` или Ansible) для пересоздания VM < 1 ч.

**Лестница роста:**

| Ступень | Триггер | Что добавляем | Δ стоимость |
|---|---|---|---|
| 0 (MVP) | — | 2 VM, один origin, PITR, CDN | база |
| 1 | > 10k MAU или требование SLA 99,9% | 2-я app-нода + Hetzner LB11 (7,49 EUR); Redis остаётся на 1 ноде | + ≈ 70 EUR |
| 2 | Первые платные клиенты / БД — SPOF неприемлем | Streaming-реплика БД (async) в **другом DC** (FSN/NBG vs HEL), ручной promote по runbook (RTO ≈ 15–30 мин) | + 60–100 EUR |
| 3 | SLA ≥ 99,9% с авто-failover | Patroni + etcd (3 мини-узла по 5,49 EUR) или pg_auto_failover; PgBouncer; sync-репликация T1 | + ≈ 20 EUR + DC-реплика |
| 4 | Аудитория по миру, p95 > 300 мс вне EU | Read-реплики/второй регион (US), edge-кэш API ответов на CDN | рассматривать после метрик |
| 5 | Выполнены ≥ 3 триггера k8s (3.3) | Managed k8s/k3s | пересчитать |

Ограничения: все Hetzner-локации EU (NBG/FSN/HEL) + SG/US; Hetzner LB не защищает от падения всего DC `[E]`; SLA облака — 99,9% target `[V]` (кредиты ≤ 100% счёта сервера) — сам по себе не обеспечивает цель 99,95%.

### 3.9. Секреты

| Вариант | Плюсы | Минусы | Вердикт |
|---|---|---|---|
| **SOPS + age** (в git) | Бесплатно, нет инфраструктуры, ревью в PR, аудит через git; работает с Kamal/CI (дешифровка в CI/на деплое) | Ручная ротация, нет динамических секретов, ключ age — единая точка (хранить офлайн + у второго админа) | **MVP** |
| Docker secrets (Compose file-based) | Секрет не в env/`docker inspect`, монтируется в `/run/secrets` | Источник хранения всё равно нужен; нативные secrets — в Swarm | Применять **как способ доставки** в контейнер |
| Infisical | Self-host/cloud, UI, ротации, K8s-оператор; тариф «на identity» (включая CI/машины); free-лимиты и цены — `[U]` (официальная страница не раскрывает; агрегаторы: ≈ 18 USD/identity) | Новая зависимость | Рост (>5 чел.) |
| Doppler | Free: 3 пользователя; Team 21 USD/пользователь, +8 USD за доп. пользователя `[S]` | SaaS-lock-in | Альтернатива |
| HashiCorp Vault | Динамические секреты, PKI | Эксплуатация (unseal/HA), лицензия BSL `[U]`; форк OpenBao (MPL) `[U]` | Избыточно до масштабирования/compliance |

Практика: отдельные секреты на окружение; ключи S3 для бэкапов — **только запись/листинг** на VM БД; CI-ключи — минимальные права; ротация API-ключей источников данных (RIPE/PeeringDB/MaxMind) по календарю; ключи шифрования бэкапов — вне инфраструктуры. Сетевой периметр/hardening (SSH только по ключам, `PasswordAuthentication no`, Cloud Firewall, БД только в приватной сети/WireGuard, origin закрыт для всех кроме Cloudflare) — совместно с security-engineer.

### 3.10. Оценка стоимости инфраструктуры (USD/мес)

Курс 1,12; цены Hetzner HEL (дешевле NBG); без НДС; без внешних данных. Внешние платные источники (напр. коммерческие GeoIP/IP-данные, кредиты RIPE Atlas, платные API) — **зависимость от `netscope-infra-researcher`**, в сумму не включены (строка «X»).

#### MVP (1–5k MAU)

| Статья | Состав | EUR/мес | Основание |
|---|---|---|---|
| App VM | CPX32 HEL (4 vCPU/8 GB): API, воркеры, Redis, kamal-proxy, Alloy | 30,49 | `[V]` |
| Data VM | CPX42 HEL (8 vCPU/16 GB/320 GB): PostgreSQL+PostGIS, pgBackRest | 59,49 | `[V]` |
| IPv4 | 2 × 0,50 | 1,00 | `[V]` |
| Backups app VM (+20%) | 6,10 | `[S]` |
| Object Storage Hetzner | бэкапы/сырьё до 1 TB | 6,49 | `[V]` |
| Staging | CPX22 HEL (можно гасить; почасовой) | 16,99 | `[V]` |
| **Итого Hetzner** | | **120,56** | ≈ **135 USD** |
| Cloudflare R2 + CDN Free | PMTiles ≈ 0,15 TB ≈ 2–3 USD; операции в free-лимите | ≈ 3 USD | `[V]` + `[E]` |
| Sentry | Developer (0) → Team | 0–29 USD | `[V]` |
| Grafana Cloud | Free | 0 | `[V]` |
| Healthchecks/uptime | Free | 0 | `[S]` |
| GitHub Actions | в квоте | 0 | `[E]` |
| Домен/DNS | | ≈ 1–2 USD | `[E]` |
| **Итого MVP** | | **≈ 140–170 USD/мес** (≈ 105–125 USD без staging и без платного Sentry) | |

Минималистичный вариант («лаунч-режим»): одна CPX42 для всего (59,49 EUR) + Object Storage 6,49 EUR + R2 ≈ **80 USD/мес** — допустим для закрытой беты, но без разделения отказов БД/приложения `[E]`.
Альтернатива **1 × AX42** (99 EUR + 49 EUR setup) + CPX12 для мониторинга/воркеров ≈ 99 + 9,99 + 6,49 = 115,5 EUR ≈ 129 USD: 64 GB RAM под БД/ингест, но без почасового гибкого ресайза `[E]`.

#### Рост (50–100k MAU), HA-БД

Допущения: пик 200–400 сессий; 90%+ тайлов с CDN; кэш-хит API ≥ 60%; БД 0,3–1 TB; ≈ 2 TB/мес трафика тайлов+статики `[E]` (100k MAU × 4 сессии × ≈ 4 MB).

| Статья | Состав | EUR/мес | Основание |
|---|---|---|---|
| App-ноды | 2 × CPX42 HEL | 118,98 | `[V]` |
| Load Balancer | LB11 | 7,49 | `[V]` |
| БД primary + replica | 2 × AX42 (в разных DC-парках) | 198,00 (+98 EUR setup однократно) | `[V]` |
| Patroni/etcd | 3 × CPX12 HEL или CPX02 | ≈ 16,5–30 | `[V]` |
| Воркеры ингеста | 1 × CPX42 HEL | 59,49 | `[V]` |
| Monitoring (self-host LGTM) | CPX22 HEL | 16,99 | `[V]` |
| Staging | CPX22 HEL | 16,99 | `[V]` |
| Object Storage Hetzner | ≈ 5 TB: 6,49 + 4 × 6,47 | ≈ 32,4 | `[V]` |
| IPv4 и мелочи | ≈ 8 шт. | ≈ 4 | `[V]` |
| **Итого Hetzner** | | **≈ 470–485** | ≈ **525–545 USD** |
| R2 + Cloudflare (Free/Pro) | 0,3 TB PMTiles ≈ 5,5 USD; операции B: 5–10 млн промахов ≈ 0 | ≈ 6 USD (Cloudflare Pro, если понадобится WAF/правила — цена `[U]`) | `[V]` |
| Альтернатива CDN: Bunny | ≈ 2 TB × 0,01–0,03 | ≈ 20–60 USD | `[V]` + `[E]` |
| Sentry | Business (80–89) | 89 | `[V]` |
| Grafana Cloud Pro (если не self-host) | 19 + usage | ≈ 50–100 | `[V]` + `[E]` |
| Резерв 2-й провайдер (копия бэкапов, внешний пинг) | B2/OVH VPS-1 | ≈ 10–20 | `[V]` |
| **Итого рост** | | **≈ 650–760 USD/мес** (≈ 600 без Sentry Business; +96 USD, если нужен отдельный ClickHouse-узел AX42/CPX52 — решение data-engineer) | |

Сравнение «тот же профиль на AWS» `[E, низкая уверенность]`: RDS Multi-AZ m7g.xlarge ≈ 490 USD (m7g.large 123 USD × 2 × 2 `[S]` — масштабирование по размеру/Multi-AZ приблизительное), 3 × EC2 ≈ 300 USD, ALB ≈ 25 USD, NAT/трафик (≈ 0,5 TB прямого egress × 0,09 = 45 USD + CloudFront), хранилище/мониторинг ≈ 100 USD → **≈ 1 000–1 600 USD/мес**. Дельта ×2–2,5 против Hetzner.

**Чувствительность:** главный рычаг — **CDN cache-hit-ratio тайлов** (при хите 95% трафик R2/origin почти нулевой; при 60% — рост операций B и latency); второй — размер БД/IO (история BGP); третий — **цены Hetzner** (+30% к Hetzner-части ≈ +40…+160 USD); четвёртый — внешние данные (X).

### 3.11. Deployment-диаграмма (черновик, Mermaid)

**MVP:**

```mermaid
flowchart TB
  subgraph Users[Пользователи]
    B[Browser / Mobile]
  end

  subgraph CF[Cloudflare]
    DNS[DNS + CDN + WAF Free]
    PAGES[(Static frontend: Pages/R2)]
    R2[(R2: PMTiles basemap + overlays)]
    TW[Worker: PMTiles range proxy]
  end

  subgraph HEL[Hetzner Cloud HEL — Private network]
    subgraph APP[VM app: CPX32]
      KP[kamal-proxy TLS]
      API[API container]
      WRK[Workers: ingest / route-trace]
      RED[(Redis)]
      ALLOY1[Grafana Alloy]
    end
    subgraph DB[VM data: CPX42]
      PG[(PostgreSQL + PostGIS)]
      PGB[pgBackRest]
      ALLOY2[Alloy + exporters]
    end
    FW[Cloud Firewall: only CF IPs -> 443, SSH via WireGuard]
  end

  subgraph OBJ[Object Storage]
    HOS[(Hetzner OS: pgBackRest repo1, raw MRT cache)]
    R2B[(R2/B2: pgBackRest repo2 — другой провайдер)]
  end

  subgraph SaaS[Внешние сервисы]
    GC[Grafana Cloud: metrics/logs/traces]
    SEN[Sentry]
    HC[Healthchecks.io / uptime]
    GH[GitHub Actions + GHCR]
  end

  subgraph SRC[Внешние источники данных]
    DS[RIPE RIS / RouteViews / PeeringDB / cables / GeoIP]
  end

  B --> DNS
  DNS --> PAGES
  DNS --> TW --> R2
  DNS --> KP --> API
  API --> RED
  API --> PG
  WRK --> PG
  WRK --> RED
  WRK --> HOS
  DS --> WRK
  PGB --> HOS
  PGB --> R2B
  ALLOY1 --> GC
  ALLOY2 --> GC
  API -. errors .-> SEN
  WRK -. heartbeat .-> HC
  GH -- Kamal over SSH --> APP
  GH -- migrations --> DB
```

**Рост (HA):**

```mermaid
flowchart TB
  U[Users] --> CDN[Cloudflare CDN]
  CDN --> LB[Hetzner LB11]
  CDN --> R2[(R2 PMTiles)]
  LB --> A1[app-1 CPX42]
  LB --> A2[app-2 CPX42]
  A1 & A2 --> PGB[PgBouncer]
  PGB --> P1[(AX42 primary — FSN)]
  P1 -- streaming --> P2[(AX42 replica — NBG)]
  ETCD[etcd x3 + Patroni] --- P1
  ETCD --- P2
  W[Ingest workers CPX42] --> P1
  W --> RED[(Redis)]
  P1 & P2 --> BK[pgBackRest -> Hetzner OS + R2/B2]
  MON[Self-host LGTM CPX22] --- A1
  MON --- P1
```

---

## 4. Рекомендации

| # | Тема | Рекомендация | Обоснование | Отвергнутые альтернативы | Уверенность |
|---|---|---|---|---|---|
| 1 | Модель развёртывания | Docker Compose на 2 VM + **Kamal 2.x** для stateless-части | Стоимость в 3–4× ниже PaaS при постоянной нагрузке; простота; zero-downtime из коробки | PaaS (дорого для воркеров/БД), k8s (преждевременно; критерии 3.3), ArgoCD (нужен k8s) | **high** |
| 2 | Провайдер | Hetzner Cloud HEL; AX42 для БД при росте; OVH/DO/B2 — вторая площадка | Цена/ресурсы `[V]` | AWS/GCP (×2–2,5 по цене), OVH как основной (не проверены условия «from» и SLA) | **medium** (цены Hetzner волатильны, CX недоступны, заказ CPX22/32/42 на 2026-12-14 помечен «unavailable» — подтвердить) |
| 3 | PostgreSQL | Self-hosted PG 18 (или 19 после первого минорного патча) + PostGIS 3.7; образ с зафиксированной минорной версией | Экономия 55–200 USD/мес; контроль расширений | Managed DO/RDS/Render (дороже, PostGIS `[U]`) | **high** (MVP); **medium** (при отсутствии DBA — DO Managed как fallback) |
| 4 | Бэкапы | pgBackRest 2.60.x → Hetzner OS + 2-й репозиторий (R2/B2); еженедельный авто-restore-test; WAL-G как план Б; мониторить статус проекта pgBackRest | PITR, шифрование, S3 `[V]`; риск мейнтейнеров снят спонсорством, но историю учесть | WAL-G как основной (меньше возможностей `[E]`), снапшоты VM (не PITR) | **high** |
| 5 | Тайлы/CDN | PMTiles в R2 + Cloudflare custom domain (отдельная зона) + Worker; Bunny — fallback | Бесплатный egress `[V]`, глобальный кэш | Hetzner OS без CDN, CloudFront | **medium** (проверить кэш range-запросов и условия Free-плана для больших файлов `[U]`) |
| 6 | Observability | Grafana Cloud Free + Alloy + OTel SDK + Sentry SaaS + Healthchecks; self-host LGTM при росте | Нулевая стоимость, внешняя точка наблюдения `[V]` | SigNoz (хороша, но ещё один ClickHouse-стек), self-host Sentry (тяжёл) | **medium–high** |
| 7 | SLO и свежесть | Ввести SLO из 3.6 + метрики `data_age_seconds` и heartbeat'ы с первого спринта | Данные — основной продукт; тихая деградация пайплайна — главный риск | — | **high** |
| 8 | CI/CD | GitHub Actions (GH-hosted) → GHCR → Kamal; expand/contract-миграции; staging на почасовой VM | В квоте бесплатно `[V]`; низкий риск отката | Self-hosted раннеры (риск отложенной платы `[S]`) | **high** |
| 9 | Секреты | SOPS+age; Docker file-secrets для доставки; Infisical при >5 инженеров | Ноль инфраструктуры | Vault, Doppler (на MVP избыточно) | **high** |
| 10 | HA-путь | Ступени 0→3 из 3.8; в MVP — CDN-переживаемость + read-only деградация | Не переплачивать до подтверждённой потребности | Сразу Patroni/k8s | **high** |
| 11 | Измерения | Не запускать активный traceroute/сканирование с Hetzner без согласования; использовать RIPE Atlas / отдельный провайдер для зондов | ToS Hetzner `[V]` | — | **medium** (зависит от routing-engineer) |

---

## 5. Риски и ограничения

| Риск | Вероятность / влияние | Митигация |
|---|---|---|
| Дальнейшее повышение цен/дефицит мощностей Hetzner (CX недоступны, лимиты на выдачу `[S]`) | Средняя / среднее | Закладывать +30%; заказывать нужные размеры сразу; IaC для миграции на OVH/DO за ≤ 1 день; не привязываться к Hetzner-специфике кроме LB/Firewall |
| ToS Hetzner: «сканирование чужих сетей» `[V]` | Средняя / высокое (блокировка аккаунта) | Согласовать модель измерений; зонды — отдельный провайдер; rate-limit/allowlist целей; abuse-контакты; не делать массовое сканирование |
| Статус pgBackRest в 2026 (остановка → возобновление) | Низкая / высокое | Мониторить новости; тестировать WAL-G-путь раз в полгода; бэкапы формата, переносимого через restore в обычный PG |
| Потеря ключей шифрования бэкапов | Низкая / критическое | Ключ вне инфраструктуры + у второго админа |
| Cloudflare Free ToS/кэш range-запросов PMTiles | Средняя / среднее | PoC-бенчмарк до запуска; fallback Bunny (0,01 USD/GB) |
| Рост серий метрик > 10k (high-cardinality) | Средняя / среднее | Бюджет серий, ревью лейблов, `metric_relabel` в Alloy |
| Единый узел БД = SPOF в MVP | Высокая / высокое | PITR, тест восстановления, CDN-переживаемость, RTO ≤ 2 ч; ступень 2 при первых платящих клиентах |
| Операционная нагрузка на малую команду (self-host БД/мониторинга) | Средняя / среднее | Автоматизация (Kamal, Ansible/IaC), Grafana Cloud вместо self-host на MVP |
| Не верифицированные цены (AWS/GCP, volumes Hetzner, Bunny storage, Cloudflare Pro) | — | Помечены `[S]/[E]/[U]`; уточнить перед закупкой |
| Реальные объёмы ингеста BGP и БД неизвестны | Высокая / среднее | Заложить измеримый PoC (Stage 3): загрузка RIB-дампа, замеры CPU/RAM/диска, пересчёт раздела 3.10 |

---

## 6. Открытые вопросы и зависимости

| Кому | Вопрос |
|---|---|
| `netscope-routing-engineer`, `netscope-security-engineer` | Будут ли активные traceroute/пробы с наших серверов? Если да — из какой сети (не Hetzner Cloud?), с какими лимитами, и как защититься от использования сервиса как «сканера» (SSRF, abuse)? |
| `netscope-data-engineer` | Источники, интервалы обновления, глубина истории, объём сырых данных (MRT RIB/updates) и производных; нужен ли ClickHouse/Timescale (даёт +≈ 96 USD/мес на отдельном узле и новый контур бэкапов)? Live-стрим (RIS Live) или батчи? |
| `netscope-infra-researcher` | Стоимость и лицензии внешних данных (GeoIP, коммерческие источники, API-ключи, лимиты, RIPE Atlas credits) — для строки «X» в бюджете; допустимо ли хранение/переразмещение данных на CDN. |
| `netscope-frontend-architect`, `netscope-geospatial-engineer`, `netscope-performance-engineer` | Базовая карта: собственный PMTiles (120 GB, ODbL `[V]`) или сторонний тайловый сервис? Размер оверлеев, maxzoom, частота перегенерации; целевые бюджеты трафика на сессию (допущение 4 MB). |
| `netscope-backend-architect` | Язык/фреймворк; нужен ли Redis как брокер или хватит PG-очереди (меньше компонентов); модель долгих задач (route trace); health/readiness эндпоинты; формат миграций (expand/contract). |
| `netscope-security-engineer` | Требования к периметру (origin только за Cloudflare, WireGuard для админ-доступа), политике секретов, сканированию образов, юрисдикции данных. |
| `netscope-product-manager` | Целевой SLA для MVP (99,5% vs 99,9%), география аудитории (влияет на CDN-тариф и выбор HEL/NBG), планируемые платные тарифы (определяют момент перехода на ступень HA). |
| `netscope-principal-architect` | Согласие с критериями k8s (3.3) и «лестницей» HA (3.8) как частью архитектурных решений. |
| Внутренний вопрос | Подтвердить: (a) поведение кэша Cloudflare для range-запросов PMTiles; (b) возможности S3 Hetzner (versioning, lifecycle, Object Lock); (c) цены volumes/snapshots/backups на официальной странице Hetzner; (d) условия хранения образов в GHCR для private-репозитория; (e) актуальные цены AWS/GCP при необходимости сравнения. |

---

## 7. Источники

**Официальные (Hetzner)**
- https://www.hetzner.com/cloud/regular-performance/ — цены CPX, 2026-12-14
- https://www.hetzner.com/cloud/cost-optimized/ — CX/CAX «currently unavailable»
- https://www.hetzner.com/cloud/load-balancer/
- https://www.hetzner.com/storage/object-storage/ ; https://docs.hetzner.com/storage/object-storage/overview
- https://www.hetzner.com/dedicated-rootserver/matrix-ax/ ; https://www.hetzner.com/sb/
- https://www.hetzner.com/pressroom/statement-price-adjustment/
- https://www.hetzner.com/pressroom/standardization-and-price-adjustment-of-our-server-products/
- https://www.hetzner.com/pressroom/statement-setup-fees-adjustment/ ; https://www.hetzner.com/pressroom/statement-on%20the-latest-adjustment-to%20setup-fees/
- https://docs.hetzner.com/general/infrastructure-and-availability/ipv4-pricing/
- https://docs.hetzner.com/cloud/volumes/overview/ ; https://docs.hetzner.com/robot/general/traffic/
- https://www.hetzner.com/legal/cloud-server/ — SLA 99,9%, запрет сканирования

**Официальные (прочие)**
- https://developers.cloudflare.com/r2/pricing/ ; https://developers.cloudflare.com/r2/buckets/public-buckets/
- https://docs.protomaps.com/deploy/cloudflare ; https://docs.protomaps.com/basemaps/downloads
- https://www.backblaze.com/cloud-storage/pricing ; https://bunny.net/pricing/
- https://www.digitalocean.com/pricing/droplets ; /managed-databases ; /kubernetes
- https://www.ovhcloud.com/en/vps/
- https://docs.fly.io/about/pricing ; https://render.com/pricing ; https://railway.com/pricing ; https://supabase.com/pricing
- https://aws.amazon.com/cloudfront/pricing/ ; https://aws.amazon.com/ec2/pricing/on-demand/
- https://docs.github.com/en/billing/concepts/product-billing/github-actions ; https://docs.github.com/en/actions/reference/limits ; https://docs.github.com/en/billing/reference/actions-runner-pricing
- https://grafana.com/pricing/ ; https://sentry.io/pricing/ ; https://signoz.io/pricing/
- https://pgbackrest.org/news.html ; https://github.com/wal-g/wal-g/releases
- https://www.postgresql.org/support/versioning/ ; https://postgis.net/ ; https://kamal-deploy.org/
- Context7: `/websites/kamal-deploy`, `/pgbackrest/pgbackrest`, `/grafana/alloy`

**Вторичные**
- https://northflank.com/blog/hetzner-cloud-server-price-increases ; https://cloudtally.eu/blog/hetzner-april-2026-price-increase ; https://agentdeals.dev/hetzner-pricing-2026 — величины повышений 2026
- https://www.bytebase.com/dbcost/rds/instance/db.m7g.large/ ; https://www.bytebase.com/dbcost/rds/instance/db.t4g.large/ — RDS
- https://cloud.google.com/sql/pricing — Cloud SQL (через поиск, регион/редакция не уточнены)
- https://dev.to/sengi_runners/github-actions-self-hosted-runner-pricing-2026-the-postponed-platform-charge-and-what-a-runner-dbf — отложенная плата self-hosted
- https://blog.cloudflare.com/updated-tos/ ; https://www.cloudflare.com/service-specific-terms-application-services — условия CDN для больших файлов (неоднозначно)
- https://wz-it.com/en/blog/explained-and-set-up-hetzner-cloud-volumes/ — цены volumes/snapshots
- https://www.activepieces.com/blog/doppler-pricing-2026-plans-limits-and-costs ; https://www.costbench.com/compare/doppler-vs-infisical/ — Doppler/Infisical
- https://betterstack.com/community/comparisons/better-stack-vs-healthchecks-io/ — Healthchecks/Better Stack
- https://www.bytebase.com/blog/postgres-hosting-options-pricing-comparison/ — managed PG

---

## Исправления по итогам проверки фактов

| Пункт | Было | Стало | Основание |
|---|---|---|---|
| 1. Доступность CPX | Недоступны только CX/CAX; CPX — «актуальная точка входа» | У CPX22/32/42 кнопка заказа тоже «currently unavailable» на 2026-12-14; бюджет и «MVP = 2 VM» зависят от подтверждения доступности; запасной вариант AX42/OVH/DO; уверенность в рекомендации 2 — medium с оговоркой | verification/devops.md п.1; https://www.hetzner.com/cloud/regular-performance/ |
| 2. Источник +30–37% | Northflank | Tom's Hardware, Igor's Lab; The Register — «до 50%»; официального процента нет `[S]` | https://www.tomshardware.com/tech-industry/hetzner-to-raise-prices-by-up-to-37-percent-from-april-1 ; https://theregister.com/on-prem/2026/02/24/hetzner-50-price-hike-no-fooling-from-april-1st/4547119 |
| 3. PostgreSQL / PostGIS | «PG 18.7 — актуальная минорная», PostGIS 3.7 без проверки совместимости | Актуальная PG 19 — 19.0, PG 18 — 18.7, PG 14 EOL (2026-11-12); PostGIS 3.7.0 (2026-10-29) поддерживает PG 14–19 по release notes `[S]`; страница compatibility недоступна — сверить на целевом образе | https://www.postgresql.org/support/versioning/ ; https://postgis.net/docs/manual-3.7/release_notes.html |
| 4. SLA Hetzner | 99,9% «target» | Смешанная формулировка: «commercially reasonable efforts» + «guaranteed availability» с компенсацией | https://www.hetzner.com/legal/cloud-server |
| 5. Запрет сканирования | «сканирование чужих сетей» | Дословно «scanning of foreign networks or foreign IP addresses»; traceroute не отличается от сканирования — нужен письменный запрос в abuse@/support | https://www.hetzner.com/legal/cloud-server |
| 6. Июньское повышение | Перечень незатронутых продуктов без оговорок | Только новые заказы и ресайзы; также не затронуты Snapshots, Storage, web hosting, managed servers; апрельское затронуло и существующие | https://www.hetzner.com/pressroom/standardization-and-price-adjustment-of-our-server-products/ |
| 7. RDS | «Single-AZ» ≈ 123 USD | Режим в источнике не указан; пометка Single-AZ убрана | https://www.bytebase.com/dbcost/rds/instance/db.m7g.large/ |
| Допфакты | — | WAL-G: брать stable 3.0.10 (3.0.11 — pre-release, уже учтено); R2: для нового аккаунта после 2027-01-01 действует 0,0185 USD/GB (старые подписки — 0,015 до 2027-03-15); Protomaps: копировать PMTiles в своё хранилище, не хотлинкать, ежедневные сборки; 1 EUR/TB overage Hetzner — опечатка «per hour» на странице, подтвердить в docs | verification/devops.md, «Пропущенные факты» |

Влияние на рекомендации: структура рекомендаций не меняется; рек. 2 (провайдер) и рек. 11 (измерения) дополнены оговорками о доступности CPX и о письменном согласовании с Hetzner; рек. 3 — версии PG/PostGIS фиксировать после проверки совместимости на образе.

### Оспоренные вердикты

Нет. Вердикт 22 (PostGIS) частично снят самостоятельной перепроверкой: release notes PostGIS 3.7 заявляют PG 14–19 `[S]` (https://postgis.net/docs/manual-3.7/release_notes.html), но это пересказ поисковой выдачи, поэтому оговорка о проверке на целевом образе сохранена.
