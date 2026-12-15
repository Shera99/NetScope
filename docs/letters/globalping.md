# Письмо в Globalping: разрешение на показ измерений (G0-2)

| Поле | Значение |
|---|---|
| Кому | `legal@globalping.io` — контакт для вопросов по Terms of Use (раздел 17) |
| От | Владелец проекта, с личной почты |
| Зачем | Без письменного разрешения нет шага 3 — измерений (17 §5; ADF §6.3, G0-2) |
| Статус | Черновик, 2026-12-16; не отправлено |

**Что проверено по первоисточнику** (Terms of Use, effective date: November 6, 2026; raw-версия на GitHub, 2026-12-16):
- **Раздел 3:** результаты измерений публичны: их видит любой, у кого есть ID измерения.
- **Раздел 4:** без явного письменного разрешения Globalping Limited нельзя «reuse any portion of … Globalping». Про сами результаты измерений там ничего не сказано, поэтому спрашиваем явно.
- **Раздел 5:** лимиты нельзя обходить дополнительными аккаунтами. Поэтому аккаунт у нас один.

## Перед отправкой

1. Заменить `[…]`: имя, ссылку на проект. Если репозиторий приватный, ссылку убрать и оставить описание.
2. Сохранить копию Terms of Use с датой и SHA-256: `https://raw.githubusercontent.com/jsdelivr/globalping/master/docs/terms/Terms%20of%20Use.md`. Ответ будет ссылаться на эту редакцию.
3. Ответ сохранить в `docs/letters/replies/` (без личных данных) и отметить статус в [README](README.md).

## Текст (English)

**Subject:** Permission request: displaying Globalping MTR results in a non-commercial network visualization project (NetScope)

Hello Globalping team,

My name is [Your name]. I am an independent developer building NetScope, a non-commercial web project that shows how internet traffic travels from point A to point B: observed BGP paths from public route collectors (RIPE RIS, RouteViews), and — in a later stage — measured paths. Project: [project link].

We would like to use Globalping for the measured part, and since section 4 of your Terms of Use (effective November 6, 2026) requires express written permission for reuse, I am asking for it before we build this feature.

**How we plan to use Globalping**

- A signed-in NetScope user (GitHub sign-in) asks for the measured path to a destination IP. Our server runs one MTR measurement from 3 probes near the user's network through the Globalping API with a single NetScope account token, and shows the hop list and a map view to the user.
- Before any measurement, our own target policy applies: a deny-list, an opt-out for network owners, per-target and per-user rate limits, and no sweeps or scans. Measurements are only ever sent through Globalping — our platform never sends packets to targets itself.
- Expected volume is small and stays within your published limits. We use one account and do not use extra accounts or IP addresses to raise limits (section 5).
- Results are shown to the requesting user and to other NetScope users. We keep raw results up to 90 days and an aggregated summary without user identifiers longer.
- NetScope is non-commercial today. If we ever introduce paid features, we will contact you again before doing so.

**Questions**

1. May NetScope display the results of measurements run through our account, as described above, to its users? Under what conditions?
2. Is the model "NetScope users trigger measurements through the NetScope server account" acceptable, or would you prefer each user to authenticate with their own Globalping account?
3. Are the retention periods above (raw up to 90 days, aggregates longer) acceptable?
4. What attribution would you like us to show next to the results?
5. May we use probe metadata — city, ASN and the cloud-region system tags — to place probes on a public map? How are cloud-region tags assigned, and can a probe owner change them?
6. Before your answer, may we run a small number of internal test measurements (up to about 2,000) during development? Their results would not be published.
7. Does Globalping run MTR in a flow-stable (Paris-style) way, or can per-flow load balancing change hops between packets of one measurement?
8. Who should we contact about incidents or abuse, and how would you prefer to block us if needed?

A written reply describing the scope of the permission would help us keep our use within it. Thank you for building and running Globalping as an open platform.

Best regards,
[Your name]
[project link]

## Что спрашиваем — по-русски

1. Можно ли показывать пользователям NetScope результаты измерений, запущенных через наш аккаунт, и на каких условиях.
2. Подходит ли модель «пользователи запускают измерения через серверный аккаунт NetScope», или каждому нужен свой аккаунт Globalping.
3. Можно ли хранить сырые результаты до 90 дней, а сводку без пользователей — дольше.
4. Какую атрибуцию показывать.
5. Можно ли ставить probe на публичную карту по их метаданным (город, ASN, тег облачного региона); кто и как назначает тег.
6. Можно ли до ответа сделать до ~2 000 внутренних тестовых измерений.
7. Технически: стабилен ли путь MTR по потоку (Paris-traceroute).
8. Контакт для инцидентов и порядок блокировки.

Из письма для команды (ADF §6.3) убраны пункты, которые к плану вдвоём не относятся: staging-аккаунт (из-за раздела 5 аккаунт один), системные измерения для калибровки (Phase 1.5 не планируется), платный API для третьих лиц, кредиты на юрлицо.
