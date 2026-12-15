# NetScope — архитектурная документация

| Поле | Значение |
|---|---|
| Проект | NetScope — Interactive Internet Infrastructure & Network Route Analysis Platform |
| Дата | 2026-12-15 |
| Текущий план | **Реализация вдвоём (владелец и Claude)** — [17-solo-plan.md](17-solo-plan.md), ADF ревизия 5 |
| Статус | Stage 6 — финальная редакция (2026-12-15). Заключение независимого рецензента — **ready_with_conditions** (условия У-1…У-12): [research/stage6/final-review.md](research/stage6/final-review.md) |
| Источник истины по решениям | [research/stage4/architecture-decisions-final.md](research/stage4/architecture-decisions-final.md) (ADF) |
| Сжатая выжимка | [research/stage4/handoff-digest.md](research/stage4/handoff-digest.md) |

## Как читать

1. Начните с [00-executive-summary.md](00-executive-summary.md): концепция, решения, MVP, сроки, стоимость, риски. Сроки, бюджет и состав работ для реализации вдвоём — в [17-solo-plan.md](17-solo-plan.md).
2. Затем [14-architecture-decisions.md](14-architecture-decisions.md) (ADR) и [05-system-architecture.md](05-system-architecture.md).
3. Для своей области — профильный документ из таблицы ниже.
4. Команде Phase 0 — начать здесь: 12 §5 → 00 §9 → 10 §18 → 16 §8 → 11 §17.1 → 03 §11 → 08 §19. Единые тексты gate'ов — ADF §7.1.

**Правило приоритета.** Если текст раздела ADF или документа расходится с реестрами возражений ADF (10.12 — ревизия 1, 10.13 — ревизия 2, 10.14 — ревизия 3, 10.15 — ревизия 4 ч. 1 по замечаниям Stage 5, 10.16 — ревизия 4 ч. 2 по финальному аудиту Stage 6) или с разделами «Ревизия 1–4» в конце ADF — действует реестр или более поздняя ревизия: R5 > R4 > R3 > R2 > R1. Ревизия 5 ([17-solo-plan.md](17-solo-plan.md)) определяет состав работ, порядок, сроки, бюджет и инфраструктуру; устройство компонентов задают ревизии 1–4.

**Уточнения Stage 5 (S6-12).** Уточнение, внесённое автором в документ 00–16, действует, если не противоречит ADF (тексту, реестрам 10.12–10.16, «Ревизиям N»); ратифицированные уточнения и исключения перечислены в реестре 10.16.

**Нумерация замечаний.** Замечания Stage 5 имеют номера S5-01…S5-76 (в 15 §7 они раньше назывались D-01…D-73 — номер тот же), замечания финального аудита — S6-xx. Решения архитектуры — D-01…D-31.

**Маркировка утверждений:** `[V]` — подтверждено первоисточником; `[S]` — вторичный источник; `[U]` — не подтверждено, проверить до реализации; `[E]` — инженерная оценка.

## Документы

| № | Документ | О чём | Владелец (агент) |
|---|---|---|---|
| 00 | [00-executive-summary.md](00-executive-summary.md) | Общая концепция, ключевые решения, MVP, сроки, стоимость, ограничения | principal-architect |
| 01 | [01-agent-team.md](01-agent-team.md) | AI-команда: роли, модели и обоснование, процесс Stage 1–6, статистика | оркестратор |
| 02 | [02-market-research.md](02-market-research.md) | Конкуренты, рынок, аудитория, позиционирование | product-analyst |
| 03 | [03-data-sources.md](03-data-sources.md) | Источники данных: API, частота обновления, стоимость, лицензии, использование; письма SP-01 | infra-researcher |
| 04 | [04-technology-comparison.md](04-technology-comparison.md) | Сравнение технологий: backend, frontend, карта, БД, очереди, инфраструктура | principal-architect |
| 05 | [05-system-architecture.md](05-system-architecture.md) | Модульный монолит BC1–BC11, runtime-роли, потоки данных | principal-architect |
| 06 | [06-database-design.md](06-database-design.md) | Схема PostgreSQL/PostGIS, RIB-вид, история, retention, ER | data-engineer |
| 07 | [07-api-design.md](07-api-design.md) | REST API `/v1`: эндпоинты, контракты, ошибки RFC 9457, кеширование, лимиты | backend-architect |
| 08 | [08-network-routing-engine.md](08-network-routing-engine.md) | Логический, измеренный и физический маршруты; сравнение; Confidence Score | routing-engineer |
| 09 | [09-frontend-map-architecture.md](09-frontend-map-architecture.md) | SPA, MapLibre, слои, сравнение маршрутов в UI, производительность карты | frontend-architect |
| 10 | [10-infrastructure-devops.md](10-infrastructure-devops.md) | Prod — 2 × Hetzner AX42, staging и DR — DigitalOcean; Docker Compose (dev) + Kamal (staging/prod), CI/CD, бэкапы, мониторинг, стоимость | devops-engineer |
| 11 | [11-security.md](11-security.md) | Модель угроз, защита измерений, SSRF, rate limiting, приватность | security-engineer |
| 12 | [12-mvp-roadmap.md](12-mvp-roadmap.md) | Phase 0 → 1a → 1b → 1.5 → 2 → 3: состав, gate'ы, сроки, ресурсы | product-analyst |
| 13 | [13-business-model.md](13-business-model.md) | Модель запуска, тарифы, условия монетизации | product-analyst |
| 14 | [14-architecture-decisions.md](14-architecture-decisions.md) | ADR-01…ADR-31: решения, альтернативы, причины, условия пересмотра | principal-architect |
| 15 | [15-risks-and-limitations.md](15-risks-and-limitations.md) | Реестр рисков, ограничения данных, финансовые риски, неопределённости | independent-reviewer |
| 16 | [16-performance-and-capacity.md](16-performance-and-capacity.md) | Нагрузка, бюджеты производительности, кеширование, ёмкость (дополнительный документ) | performance-engineer |
| 17 | [17-solo-plan.md](17-solo-plan.md) | **Действующий план исполнения вдвоём:** шаги 0–3, роли, упрощения решений ADF, бюджет, риски | оркестратор |

## Диаграммы

Исходники Mermaid — в [diagrams/](diagrams/); каждая диаграмма также встроена в свой документ.

**Статус проверки.** `[V]`: рендер проверен `scripts/check-mermaid.sh` (Docker-образ `minlag/mermaid-cli:12.0.1`, Mermaid 12.2.0) 2026-12-15: 30 из 30 диаграмм без ошибок, встроенные блоки совпадают с `.mmd`. Повторить: `scripts/check-mermaid.sh` (нужен только Docker; `--out DIR` сохраняет SVG). Подключение в CI — условие У-8.

Обязательные по ТЗ:

| Диаграмма | Файл | Документ |
|---|---|---|
| System Architecture | [diagrams/system-architecture.mmd](diagrams/system-architecture.mmd) | 05 |
| Data Flow | [diagrams/data-flow.mmd](diagrams/data-flow.mmd) | 05 |
| Network Routing Flow | [diagrams/network-routing-flow.mmd](diagrams/network-routing-flow.mmd) | 08 |
| Route Comparison Flow | [diagrams/route-comparison-flow.mmd](diagrams/route-comparison-flow.mmd) | 08 |
| Database ER | [diagrams/database-er.mmd](diagrams/database-er.mmd) | 06 |
| Deployment Architecture | [diagrams/deployment-architecture.mmd](diagrams/deployment-architecture.mmd) | 10 |

Дополнительные: технологический стек и эволюция (04), provenance-ER (06), сценарии и жизненный цикл измерения API (07), компоненты frontend и UI сравнения (09), CI/CD (10), модель угроз, политика целей и инциденты (11), Gantt (12), монетизация (13), gate'ы ADR (14), gate'ы и запасные конфигурации (15), слои кеша и лестница деградации (16), лицензионная политика и письма Phase 0 (03), ландшафт рынка (02), концепция (00).

## Исследовательские материалы

| Каталог | Содержимое |
|---|---|
| [research/00-master-prompt.md](research/00-master-prompt.md) | ТЗ заказчика (дословно) |
| [research/00-team-protocol.md](research/00-team-protocol.md) | Правила работы AI-команды |
| [research/stage2/](research/stage2/) | Отчёты 11 ролей (параллельное исследование) |
| [research/verification/](research/verification/) | Проверка фактов fact-checker'ом |
| [research/stage3/](research/stage3/) | Черновик архитектуры, 11 рецензий, протокол обсуждения. `discussion-log.md` — исторический протокол, не переписывается; итоги C-01…C-10 — в ADF и 14 §4 (S5-46) |
| [research/stage4/](research/stage4/) | Утверждённая архитектура (ADF), независимые проверки, выжимка |
| [research/stage5/](research/stage5/) | Замечания авторов документов к решениям |
| [research/step0-measurements.md](research/step0-measurements.md) | Замеры прототипа (шаг 0.5): размер и сборка RIB-вида, скорость маршрутов, охват S0–S2, рекомендация по серверу |
| [research/stage6/](research/stage6/) | Финальный аудит: 11 отчётов аудиторов, матрица покрытия ТЗ, триаж, верификация, заключение `final-review.md` |

Конфигурации агентов команды — в [`.claude/agents/`](../../.claude/agents/) (`netscope-*.md`).
