# 01. AI-команда NetScope: состав, роли, модели, ответственность

| Документ | Владелец | Модель | Дата | Статус | Основание |
|---|---|---|---|---|---|
| `01-agent-team.md` | оркестратор (основная сессия Claude Code, роль Engineering Manager) | Claude Opus | 2026-12-15 | Stage 6 — финальная редакция (2026-12-15) | ТЗ §2, §13; `.claude/agents/netscope-*.md`; `research/00-team-protocol.md` |

## 1. Резюме

- Команда — **13 специализированных агентов**: 12 обязательных ролей ТЗ §2 без объединений и одна добавленная роль — **Source & Claims Verifier** (fact-checker). Работу координирует оркестратор, основная сессия Claude Code в роли Engineering Manager.
- Модели: **4 × Claude Opus** (архитектор, исследователь инфраструктуры, инженер маршрутизации, независимый рецензент) и **9 × Claude Sonnet** (остальные роли, включая fact-checker). Opus назначен там, где ошибка суждения ломает продукт: лицензии, границы измеримого в маршрутизации, синтез архитектуры, независимая критика. Sonnet — для очерченных инженерных областей, массовой проверки фактов и документации.
- **Agent Teams** в установленной версии Claude Code (2.1.181) экспериментальные и выключены по умолчанию. Их не включали: для этого нужно менять настройки пользователя и перезапускать сессию. Ближайший доступный механизм — **custom subagents** (`.claude/agents/netscope-*.md`), запущенные через детерминированную оркестрацию **Workflow**. Ограничение описано в разделе 3.
- Процесс шёл по ТЗ §13 (Stage 1–6) с четырьмя механизмами качества:
  1. независимая проверка фактов каждого исследовательского отчёта — 252 утверждения;
  2. перекрёстные рецензии — 140 возражений;
  3. дебаты по спорным вопросам;
  4. gate независимого рецензента — 3 раунда, 169 возражений в реестре (157 принято, 12 частично, 0 отклонено), ответ на каждое. Замечания Stage 5 и финального аудита учтены отдельно — в реестрах ADF 10.15 (84 позиции) и 10.16 (43 позиции) — и в число 169 не входят.

## 2. Состав команды

| # | Агент (файл) | Роль | Модель | Почему эта модель | Результаты по этапам |
|---|---|---|---|---|---|
| 1 | `netscope-principal-architect` | Principal Software Architect: общая архитектура, декомпозиция, ADR, масштабирование, технические ограничения, финальное согласование | **Opus** | Сложные компромиссы и разрешение конфликтов между 11 ролями. Синтез более 110 тыс. слов исследований в непротиворечивые решения | Stage 2: `research/stage2/architect.md`; Stage 3: `research/stage3/architecture-draft.md`, `discussion-log.md`; Stage 4: `research/stage4/architecture-decisions-final.md` (ревизии 1–3); Stage 5: `00`, `04`, `05`, `14` |
| 2 | `netscope-infra-researcher` | Network Infrastructure Researcher: AS, ISP, IXP, ЦОД, PoP, кабели, источники инфраструктурных и геоданных, лицензии | **Opus** | Лицензионные нюансы (NC, ShareAlike, ToS, AUP) определяют, законен ли продукт. Ошибка здесь ломает бизнес-модель, а не только код | Stage 2: `research/stage2/infra.md`; Stage 3: рецензия; Stage 5: `03` |
| 3 | `netscope-routing-engineer` | Network Routing Engineer: BGP, AS path, traceroute, latency, альтернативные пути, Confidence Score, источники маршрутов и измерений | **Opus** | Самая рискованная предметная часть: граница между тем, что измеримо, и тем, что можно только приблизить. Требуется глубокое доменное рассуждение | Stage 2: `research/stage2/routing.md`; Stage 3: рецензия; Stage 5: `08` |
| 4 | `netscope-geospatial-engineer` | Geospatial Engineer: PostGIS, векторные тайлы, геодезия и антимеридиан, базовые карты | Sonnet | Узкая, хорошо очерченная техническая область с проверяемыми фактами | Stage 2: `research/stage2/geospatial.md`; Stage 3: рецензия; Stage 6: доменная рецензия `06`, `09` |
| 5 | `netscope-backend-architect` | Backend Architect: фреймворк, API, асинхронность, воркеры, очереди, кеш, интеграции | Sonnet | Сравнительный технический анализ компонентов; финальное слово — за архитектором (Opus) | Stage 2: `research/stage2/backend.md`; Stage 3: рецензия; Stage 5: `07` |
| 6 | `netscope-frontend-architect` | Frontend & Visualization Architect: SPA, библиотеки карт, визуализация и сравнение маршрутов | Sonnet | Аналогично: сравнение библиотек по документации и бенчмаркам | Stage 2: `research/stage2/frontend.md`; Stage 3: рецензия; Stage 5: `09` |
| 7 | `netscope-data-engineer` | Data Engineer: сбор, нормализация, хранение, история, ETL/ELT, потоки | Sonnet | Инженерная область с типовыми паттернами; спорные места решались в Stage 3 | Stage 2: `research/stage2/data.md`; Stage 3: рецензия; Stage 5: `06` |
| 8 | `netscope-devops-engineer` | DevOps & Infrastructure Engineer: deployment, Docker, CI/CD, мониторинг, DR, стоимость | Sonnet | Стандартная область; нужны скорость и актуальные цены | Stage 2: `research/stage2/devops.md`; Stage 3: рецензия; Stage 5: `10` |
| 9 | `netscope-security-engineer` | Security Engineer: threat model, защита от превращения в сканер, SSRF, authn/authz, audit, секреты, приватность | Sonnet | Структурированный STRIDE и abuse cases; критическую проверку дублирует рецензент на Opus | Stage 2: `research/stage2/security.md`; Stage 3: рецензия; Stage 5: `11` |
| 10 | `netscope-product-analyst` | Product Manager & Business Analyst: рынок, конкуренты, аудитория, сценарии, MVP, монетизация | Sonnet | Много веб-поиска при умеренной аналитической глубине; монетизацию ограничивают лицензии, которые проверяют infra (Opus) и рецензент (Opus) | Stage 2: `research/stage2/product.md`; Stage 3: рецензия; Stage 5: `02`, `12`, `13` |
| 11 | `netscope-performance-engineer` | Performance Engineer: производительность карты и браузера, mobile, большие графы, память, нагрузка | Sonnet | Количественный анализ по опубликованным бенчмаркам и расчётам | Stage 2: `research/stage2/performance.md`; Stage 3: рецензия; Stage 5: `16` (дополнительный документ) |
| 12 | `netscope-independent-reviewer` | Independent Architecture Reviewer: независимая проверка решений, нереализуемые функции, риски, альтернативы | **Opus** | Самый сильный критик, не связанный с авторами решений; ТЗ требует независимой проверки итоговой архитектуры | Stage 3: `research/stage3/independent-review-draft.md`; Stage 4: `research/stage4/independent-review-final*.md` (3 раунда); Stage 5: `15`; Stage 6: финальный аудит |
| 13 | `netscope-fact-checker` *(добавленная роль)* | Source & Claims Verifier: скептическая проверка фактов (API, лимиты, цены, лицензии, частоты обновления) по первоисточникам | Sonnet | Много однотипных проверок, важны скорость и параллельность. ТЗ требует «не выдумывать возможности API» — проверка отделена от автора | Stage 2: `research/verification/<role>.md` (11 отчётов) |

### 2.1. Соответствие обязательным направлениям ТЗ §2

| Направление ТЗ | Агент | Объединение и разграничение |
|---|---|---|
| 1. Principal Software Architect | `netscope-principal-architect` | — |
| 2. Network Infrastructure Researcher | `netscope-infra-researcher` | Ведёт инфраструктурные и геоисточники данных |
| 3. Network Routing Engineer | `netscope-routing-engineer` | Ведёт маршрутные и измерительные источники (RIS, RouteViews, Atlas, Globalping и др.) |
| 4. Geospatial Engineer | `netscope-geospatial-engineer` | — |
| 5. Backend Architect | `netscope-backend-architect` | — |
| 6. Frontend & Visualization Architect | `netscope-frontend-architect` | — |
| 7. Data Engineer | `netscope-data-engineer` | Механика загрузки и хранения; сами источники — у ролей 2 и 3 |
| 8. DevOps & Infrastructure Engineer | `netscope-devops-engineer` | — |
| 9. Security Engineer | `netscope-security-engineer` | — |
| 10. Product Manager & Business Analyst | `netscope-product-analyst` | — |
| 11. Performance Engineer | `netscope-performance-engineer` | — |
| 12. Independent Architecture Reviewer | `netscope-independent-reviewer` | — |
| *(доп.)* Source & Claims Verifier | `netscope-fact-checker` | Добавлен: требование ТЗ «не выдумывать API» нужно проверять независимо от автора |

Роли не объединялись: у каждой свой измеримый результат и своя зона рецензирования в Stage 3. Дублирование снято разграничением источников: инфраструктура и геоданные — роль 2, маршруты и измерения — роль 3, механика загрузки — роль 7.

### 2.2. Принципы выбора модели (ТЗ §2 «Выбор моделей»)

| Критерий ТЗ | Как учтён |
|---|---|
| Сложность аналитической задачи | Opus — синтез и арбитраж (архитектор), доменные границы измеримого (routing), правовая совместимость источников (infra) |
| Глубокое архитектурное мышление | Opus — архитектор и рецензент |
| Исследование большого числа технологий | Sonnet для сравнения компонентов (backend, frontend, data, devops): факты проверяет fact-checker, решение принимает архитектор |
| Объём контекста | Архитектор и рецензент на Opus читали все отчёты и рецензии (≈ 2,5 МБ Markdown к концу Stage 4) |
| Скорость | Sonnet — 9 параллельных ролей и 11 параллельных проверок фактов |
| Стоимость | 4 из 13 агентов на Opus; Opus — только для задач, где ошибка суждения дорога |
| Независимая проверка | Рецензент (Opus) не автор решений; fact-checker (Sonnet) не автор отчётов. Gate утверждения архитектуры — за рецензентом |

## 3. Как команда реализована в Claude Code и ограничения

| Механизм | Состояние | Что сделано |
|---|---|---|
| **Agent Teams** | Экспериментальная функция, выключена по умолчанию. Включается переменной `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` в `settings.json` или окружении; у неё есть известные ограничения при возобновлении сессии, координации задач и завершении `[V]` (https://code.claude.com/docs/en/agent-teams) | **Не включался.** Для этого нужно менять настройки пользователя и перезапускать сессию, а при включении обычное делегирование тоже начинает запускать teammates `[V]`. ТЗ разрешает использовать «ближайший доступный механизм» и указать ограничение — это ограничение здесь и указано |
| **Custom subagents** | Файлы `.claude/agents/<name>.md` с frontmatter `name`, `description`, `model` `[V]` (https://code.claude.com/docs/en/sub-agents) | Созданы 13 определений `.claude/agents/netscope-*.md`: роль, зона ответственности, измеримые результаты, правила |
| Подхват новых определений | Claude Code следит за `.claude/agents/`, но наблюдатель охватывает только каталоги, существовавшие на старте сессии. Для первого файла в новом каталоге нужен перезапуск `[V]` (https://code.claude.com/docs/en/agent-sdk/subagents, раздел Troubleshooting) | Каталог `.claude/agents/` создан в этой сессии, поэтому типы `netscope-*` в ней не появились. В следующих сессиях они доступны по имени (`/agents`) |
| **Workflow** (детерминированная оркестрация субагентов) | Доступен; до 6 агентов одновременно; модель задаётся на каждый вызов | Каждый агент запускался как `general-purpose` с **явной моделью роли** (`opus` или `sonnet`). Первым шагом он читал свой файл `.claude/agents/netscope-<role>.md`, `research/00-team-protocol.md` и ТЗ. Поведение роли эквивалентно custom subagent |
| Инструменты агентов | Проверено пробным агентом: Read, Write, Edit, Bash, Context7 доступны сразу; WebSearch и WebFetch загружаются через ToolSearch | Протокол обязывает проверять библиотеки через Context7, а лицензии, цены и API — по официальным страницам. Если инструмент недоступен, утверждение помечается `[U]` |
| Serena (символьная работа с кодом) | Подключена, но не применялась | Кода нет: на этом этапе по ТЗ §14 создаются только документы, конфигурации агентов и диаграммы |

**Обмен результатами** идёт через файлы с назначенными владельцами (`research/00-team-protocol.md`, раздел 3). Агент пишет только свои файлы и читает чужие. Оркестратор передаёт между этапами сжатые резюме (`research/stage2/_summaries.json`), а с Stage 5 — выжимку решений (`research/stage4/handoff-digest.md`).

## 4. Процесс (ТЗ §13) и фактические показатели

| Этап | Что сделано | Агенты | Показатели |
|---|---|---|---|
| Stage 1 — Team Formation | Изучены возможности Claude Code (Context7 по документации); созданы 13 определений агентов, протокол команды, ТЗ сохранено в `research/00-master-prompt.md`; пробный агент проверил доступные инструменты | 1 пробный агент | ≈ 53 тыс. токенов |
| Stage 2 — Parallel Research | 11 независимых исследований параллельно → независимая проверка фактов каждого отчёта (fact-checker) → исправление отчёта автором по вердиктам | 33 (11 + 11 + 11) | ≈ 4,79 млн токенов субагентов, 1 758 вызовов инструментов, ≈ 47 мин; ≈ 113 тыс. слов исследований |
| Stage 3 — Architecture Discussion | Черновик архитектуры с реестром противоречий и 10 спорными вопросами (C-01…C-10) → 10 перекрёстных рецензий специалистов и независимая рецензия → дебаты по разошедшимся вопросам (C-02, C-03, C-06; по одному представителю каждой позиции) | 18 | 140 возражений (5 blocker, 78 major, 57 minor) |
| Stage 4 — Final Architecture | Решения D-01…D-31 с ответом на каждое возражение → gate независимого рецензента (раунд 1: FR-1…FR-15) → ревизия 1 → раунд 2 (R2-1…R2-6) → ревизия 2 → раунд 3: **approved** | 6 | 161 возражение в реестре: 150 принято, 11 частично, 0 отклонено (состояние до ревизии 3; после неё — 169: 157 / 12 / 0) |
| Итого Stage 3–4 | — | 24 | ≈ 4,79 млн токенов субагентов, 755 вызовов инструментов, ≈ 130 мин |
| Stage 5 — Documentation | Ревизия 3 (закрытие R3-1…R3-8) → выжимка для авторов → 14 документов владельцами параллельно → `15` (рецензент) и `00` (архитектор) | 18 | ≈ 6,18 млн токенов субагентов, 954 вызова инструментов, ≈ 86 мин; 17 документов, 30 диаграмм; 157 замечаний авторов к решениям (21 major) |
| Stage 6 — Final Review | Ревизия 4 ч. 1 (архитектор) параллельно с 11 линзами аудита → ревизия 4 ч. 2 → состязательный триаж по группам документов → правки владельцами → 3 линзы верификации → заключение независимого рецензента | 39 (+6 остановлены в первые секунды) | ≈ 12,0 млн токенов субагентов, 3 438 вызовов инструментов, ≈ 3 ч 30 мин; 145 находок аудита, 649 правок; вердикт **ready_with_conditions** |
| **Итого Stage 1–6** | — | 115 (+6 остановленных) | ≈ 27,8 млн токенов субагентов |

### 4.1. Результаты проверки фактов (Stage 2)

| Роль | CONFIRMED | PARTIALLY | REFUTED | UNVERIFIABLE |
|---|---|---|---|---|
| architect | 20 | 2 | 1 | 2 |
| infra | 16 | 7 | 0 | 3 |
| routing | 16 | 7 | 0 | 1 |
| geospatial | 20 | 6 | 0 | 1 |
| backend | 15 | 6 | 0 | 0 |
| frontend | 18 | 5 | 1 | 1 |
| data | 16 | 2 | 2 | 0 |
| devops | 19 | 3 | 0 | 1 |
| security | 12 | 4 | 1 | 2 |
| product | 12 | 7 | 0 | 1 |
| performance | 10 | 8 | 0 | 4 |
| **Итого** | **174** | **57** | **5** | **16** |

Все 11 отчётов исправлены авторами: раздел «Исправления по итогам проверки фактов» в конце каждого отчёта.

### 4.2. Stage 5–6

**Stage 5 — Documentation** (18 агентов, 0 сбоев):

| Шаг | Агенты | Результат |
|---|---|---|
| Ревизия 3 | principal-architect (Opus) | R3-1 — частично, R3-2…R3-8 — приняты. Геопроекция MVP переведена на физический профиль (диск только от probe-якоря), тонкая калибровка — пакет Phase 1.5 «Геокалибровка» с gate G1.5-geo. Работы MVP по геолокации сокращены на ≈ 1,75–2,25 ИМ; срок до публичной беты не изменился |
| Выжимка для авторов | principal-architect (Opus) | `research/stage4/handoff-digest.md`, 523 строки на Stage 5 (дополнена в Stage 6 по ревизии 4): стек, D-01…D-31, ключевые числа, глоссарий, фазы, карта «документ → источники», ловушки согласованности |
| Документы 02–14, 16 | 5 Opus (03 — infra, 08 — routing, 04, 05, 14 — архитектор) + 9 Sonnet | 14 документов параллельно; у каждого — шапка, маркировка `[V]/[S]/[U]/[E]`, «Замечания к утверждённым решениям», «Открытые вопросы», «Источники» |
| `15` и `00` | independent-reviewer (Opus), principal-architect (Opus) | Реестр 48 рисков, 19 ограничений данных, классификация 73 замечаний Stage 5; executive summary |

Авторы не меняли решения молча: 157 замечаний (21 major, 136 minor; с дублями) переданы на Stage 6 (`research/stage5/stage5-writer-issues.json`).

**Stage 6 — Final Review** (39 агентов, 0 сбоев; ещё 6 агентов второго раунда правок остановлены в первые секунды, в документы ничего не записали):

| Шаг | Агенты | Результат |
|---|---|---|
| Ревизия 4, ч. 1 | principal-architect (Opus) | Реестр ADF 10.15 — 84 позиции по замечаниям Stage 5 (S5-01…S5-76): 57 принято, 4 частично, 3 уточнения, 19 документационных, 1 закрыто, 0 отклонено. SLA в MVP нет, внутренний SLO доступности origin — 99,0%; `Cloudflare-CDN-Cache-Control` вместо `s-maxage`; egress через proxy; 22 reason_code |
| Аудит | 11 линз: 3 Opus (ir-holistic, techlead, skeptic-mvp) + 8 Sonnet (numbers, model, licensing, factcheck, mermaid-tz, security, performance, geospatial) | 145 находок: 1 blocker, 58 major; матрица покрытия ТЗ `research/stage6/tz-coverage-matrix.md` |
| Ревизия 4, ч. 2 | principal-architect (Opus) | Реестр 10.16 — 43 позиции (S6-xx): 37 принято, 3 частично, 3 закрыто. Hetzner Cloud CPX/CCX недоступны для заказа → prod на 2 × AX42, staging и DR — DigitalOcean; бюджет и сроки пересчитаны с P50/P80 |
| Триаж | 6 × Opus (5 групп документов + синтез) | 192 пункта к правке, 197 отклонены как дубли, неверные или вне scope |
| Правки | 16 владельцев документов | 649 правок применено, 26 не применено с объяснением |
| Верификация | propagation (Opus), consistency и format (Sonnet) | 36 остаточных позиций (3 major, 33 minor). 3 major закрыл оркестратор: числа в 02, диаграмма в 03 §11.3, статус 01. Второй раунд правок отменён по решению пользователя ради экономии; minor-позиции перечислены в `research/stage6/final-review.md` |
| Заключение | independent-reviewer (Opus) | **ready_with_conditions**: условия У-1…У-12 — `research/stage6/final-review.md` |

**Mermaid.** На Stage 5–6 синтаксис проверялся вручную. После заключения, с разрешения пользователя, рендер проверен `scripts/check-mermaid.sh` (Docker-образ `minlag/mermaid-cli:12.0.1`, Mermaid 12.2.0) 2026-12-15: 30 из 30 диаграмм без ошибок, встроенные блоки совпадают с `.mmd`. Mermaid CLI на хост не ставится: скрипт работает только через Docker и подходит для CI — условие У-8 (подключить в `docs.yml`, 10 §9.2). Наглядность: `system-architecture` широкая (≈ 50 узлов), читается в SVG с масштабированием.

## 5. Правила работы команды (ТЗ §2 «Правила работы команды»)

| Правило ТЗ | Реализация |
|---|---|
| Собственная роль, инструкции, задача | Файл роли `.claude/agents/netscope-*.md` + задача этапа в промпте Workflow |
| Подходящий уровень контекста | Роли получают ТЗ, протокол, свой отчёт и отчёты соседей по стыкам (интерфейсы ролей перечислены в задачах Stage 3). Архитектор и рецензент получают всё |
| Без дублирования | Разграничение источников (раздел 2.1); один владелец у каждого документа |
| Обмен результатами | Файлы `research/stage2…stage4`, сжатые резюме, выжимка |
| Противоречия — на обсуждение | Реестр противоречий → спорные вопросы C-01…C-10 → позиции всех ролей → дебаты → решение с протоколом (`research/stage3/discussion-log.md`) |
| Финальное согласование — архитектор | `research/stage4/architecture-decisions-final.md` с ответом на каждое возражение |
| Независимая проверка — рецензент | Рецензия черновика, 3 раунда gate, документ рисков, финальный аудит Stage 6 |
| Не решать по мнению одного агента | Каждое решение проходит рецензии 10 ролей и рецензента. Спорные — дебаты. Gate — за рецензентом, а не за автором |

## 6. Владельцы документов

| Документ | Владелец | Модель |
|---|---|---|
| [00-executive-summary.md](00-executive-summary.md) | principal-architect | Opus |
| [01-agent-team.md](01-agent-team.md) | оркестратор | Opus |
| [02-market-research.md](02-market-research.md) | product-analyst | Sonnet |
| [03-data-sources.md](03-data-sources.md) | infra-researcher | Opus |
| [04-technology-comparison.md](04-technology-comparison.md) | principal-architect | Opus |
| [05-system-architecture.md](05-system-architecture.md) | principal-architect | Opus |
| [06-database-design.md](06-database-design.md) | data-engineer | Sonnet |
| [07-api-design.md](07-api-design.md) | backend-architect | Sonnet |
| [08-network-routing-engine.md](08-network-routing-engine.md) | routing-engineer | Opus |
| [09-frontend-map-architecture.md](09-frontend-map-architecture.md) | frontend-architect | Sonnet |
| [10-infrastructure-devops.md](10-infrastructure-devops.md) | devops-engineer | Sonnet |
| [11-security.md](11-security.md) | security-engineer | Sonnet |
| [12-mvp-roadmap.md](12-mvp-roadmap.md) | product-analyst | Sonnet |
| [13-business-model.md](13-business-model.md) | product-analyst | Sonnet |
| [14-architecture-decisions.md](14-architecture-decisions.md) | principal-architect | Opus |
| [15-risks-and-limitations.md](15-risks-and-limitations.md) | independent-reviewer | Opus |
| [16-performance-and-capacity.md](16-performance-and-capacity.md) | performance-engineer | Sonnet |

## 7. Ограничения подхода «AI-команда»

1. **Коррелированные ошибки.** Все агенты — модели одного семейства (Claude). Независимость рецензий — процессная (разные роли, контексты и задачи), а не «разные люди». Против этого работают проверка по первоисточникам с URL и маркировка `[V]/[S]/[U]/[E]`.
2. **Юридические выводы — не юридическое заключение.** Лицензии и ToS прочитаны по первоисточникам, но допустимость использования для конкретного оператора подтверждается письмами и юристом. Поэтому это gate'ы Phase 0 (SP-01, G0-x), а не допущения.
3. **Числа — оценки.** Сроки, бюджеты, нагрузка и пороги калибровки помечены `[E]` и пересматриваются по результатам spikes Phase 0. Реальные замеры (PoC производительности, измерения Globalping, эталон геолокации) этой командой не выполнялись: по ТЗ §14 реализация на этом этапе запрещена.
4. **Доступ к вебу ограничен.** Часть страниц (платные отчёты, страницы с защитой от ботов) не открылась. Такие утверждения помечены `[U]` и вынесены в реестр непроверенных фактов ([15-risks-and-limitations.md](15-risks-and-limitations.md)).
5. **Mermaid-диаграммы** написаны по консервативным правилам синтаксиса, проверены рецензентами вручную и рендером mermaid-cli в Docker. Статус машинной проверки рендеринга — в разделе 4.2.

## 8. Как использовать команду дальше

**С 2026-12-15 (ревизия 5) агенты перенастроены на реализацию.** Проект делают двое — владелец и Claude — по [17-solo-plan.md](17-solo-plan.md).

**Состав:**
- 10 ролей разработки:
  - `principal-architect`, `routing-engineer`, `independent-reviewer` — Opus;
  - `data-engineer`, `backend-architect`, `frontend-architect`, `geospatial-engineer`, `devops-engineer`, `performance-engineer`, `security-engineer` — Sonnet.
- 3 исследовательские роли без права писать код: `infra-researcher`, `product-analyst`, `fact-checker`.

**Определения.** У каждой роли — зона в структуре репозитория, что читать перед задачей, особые правила и формат отчёта. Общие правила (стек, структура, границы модулей, критерий «готово», git) вынесены в [`CLAUDE.md`](../../CLAUDE.md): он подгружается в каждого агента автоматически. Таблица «агент → модель → для чего» — там же.

**Как применяются.** Основной код пишется в главной сессии. Агенты нужны для параллельных независимых задач и независимого ревью. Перед закрытием шага изменения проверяет `netscope-independent-reviewer`.

**Определения этапа проектирования** (Stage 1–6), по которым считалась статистика разделов 2–4, сохранены в истории git — коммит `2d26204`.

## Источники

- Claude Code — Agent Teams: https://code.claude.com/docs/en/agent-teams `[V]`
- Claude Code — Subagents: https://code.claude.com/docs/en/sub-agents `[V]`
- Agent SDK — Subagents, Troubleshooting: https://code.claude.com/docs/en/agent-sdk/subagents `[V]`
- Claude Code — переменные окружения: https://code.claude.com/docs/en/env-vars `[V]`
- Протокол команды: [research/00-team-protocol.md](research/00-team-protocol.md); ТЗ: [research/00-master-prompt.md](research/00-master-prompt.md)
