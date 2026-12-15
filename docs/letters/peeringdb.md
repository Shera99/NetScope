# Письмо в PeeringDB: разрешение на использование данных (G0-9)

| Поле | Значение |
|---|---|
| Кому | `support@peeringdb.com` — контакт с сайта; AUP оценивает запросы по описанию цели |
| От | Владелец проекта, с личной почты |
| Зачем | Слой IXP и площадок, подписи IXP-hop'ов, коррекция IP→AS. Без разрешения PeeringDB не используется: слой IXP строится только из IX-F (17 §4; ADF §6.3, G0-9, C-07′) |
| Статус | Черновик, 2026-12-16; не отправлено |

**Что проверено по первоисточнику** (https://www.peeringdb.com/aup, 2026-12-16; даты редакции на странице нет):
- **Хранение и передача.** Без предварительного разрешения PeeringDB данные нельзя воспроизводить, хранить в системах поиска и передавать.
- **Массовая передача** другим лицам — только с одобрения PeeringDB. Запросы оцениваются по описанию цели от заявителя.
- **Исключение — «Internet operational purposes»:** диагностика сетей, сообщения о злоупотреблениях, «Internet research and analysis». Маркетинг, «demographic mapping» и коммерческие приложения в него не входят.

Вывод: наше письмо и есть то «описание цели», по которому PeeringDB решает. Важно честно описать, что попадает к пользователям.

## Перед отправкой

1. Заменить `[…]`: имя, ссылку на проект.
2. Ответ сохранить в `docs/letters/replies/` (без личных данных) и отметить статус в [README](README.md). Частичный ответ («карточки — да, тайлы — нет») — тоже результат: фиксируем, что разрешено.

## Текст (English)

**Subject:** Statement of purpose: using PeeringDB data in a non-commercial internet research and visualization project (NetScope)

Hello PeeringDB team,

My name is [Your name]. I am an independent developer building NetScope, a non-commercial web project for internet research: it shows how traffic travels between two networks using observed BGP paths from public route collectors (RIPE RIS, RouteViews) and, later, traceroute measurements. Project: [project link].

Your Acceptable Use Policy asks for a statement of purpose before PeeringDB data is stored or passed on, so I would like to describe exactly what we plan to do and ask which parts you can approve.

**Planned uses**

1. **IXP and facility information in the interface:** names, cities and locations of IXPs and facilities, shown one object at a time (for example, a card for a selected IXP) and as points on an interactive map.
2. **Traceroute hop labels:** marking a hop as "inside the LAN of IXP X" using `ixpfx`, and mapping IXP LAN addresses to member ASNs using `netixlan` to correct IP-to-AS mapping of such hops.
3. **Organization grouping:** grouping ASNs that belong to the same organization using `org`.
4. **Map tiles:** the IXP and facility points from item 1 would be delivered to browsers as vector map tiles. This means a subset of fields (name, location, city) for all IXPs and facilities reaches every visitor's browser, so I want to ask about it explicitly.

**What we will not do**

- We will not store or display contact (`poc`) data or any personal data.
- We will not offer downloads or exports of PeeringDB data, will not resell it, and will not use it for marketing or advertising.
- We will attribute PeeringDB next to the data, in the form you prefer.
- We will refresh the data from your API within its rate limits and remove data on your request.

NetScope is non-commercial today. If we ever introduce paid features, we will contact you again before using PeeringDB data in them.

**Questions**

1. Do these uses fall under "Internet research and analysis" in your AUP?
2. Which of the uses 1–4 can you approve? A partial answer, for example "1–3 yes, 4 no", is very useful to us.
3. What attribution would you like us to show?
4. Are there requirements on refresh frequency or retention?

A written reply describing the approved scope would help us stay within it. Thank you for maintaining PeeringDB.

Best regards,
[Your name]
[project link]

## Что спрашиваем — по-русски

1. Подпадает ли наше использование под «Internet research and analysis».
2. Что из четырёх пунктов можно:
   - карточки и точки IXP и площадок на карте;
   - подписи IXP-hop'ов и коррекция IP→AS по `netixlan`;
   - группы организаций;
   - векторные тайлы с точками всех IXP — фактически раздача подмножества данных каждому посетителю.
3. Какая нужна атрибуция.
4. Есть ли требования к частоте обновления и сроку хранения.

Из письма для команды (ADF §6.3) убраны QA-использование в изолированной схеме и гипотезы точек стыка: к плану вдвоём они не относятся.
