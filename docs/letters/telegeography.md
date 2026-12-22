# Письмо в TeleGeography: данные Submarine Cable Map для некоммерческого проекта

| Поле | Значение |
|---|---|
| Кому | `sales@telegeography.com` — адрес для вопросов о лицензии на данные (FAQ и страница цитирования). Можно и через форму на https://www2.telegeography.com/license-geocoded-map-data |
| От | Владелец проекта, с личной почты |
| Зачем | Полный слой подводных кабелей вместо собственного каталога главных систем (17 §4, D-13/D-14) |
| Статус | Черновик, 2026-12-22; не отправлено |

**Что проверено по первоисточнику** (страницы www2.telegeography.com, 2026-12-22):
- Исходные данные карты (кабели, точки высадки) продаются по годовой лицензии: JSON и GeoJSON через Amazon S3. Цена на сайте не указана.
- По лицензии данные можно использовать в интерактивных картах; условия публичной раздачи геометрии не описаны.
- Отдельных условий для некоммерческих проектов нет; доступ к базам — только платным подписчикам.
- Бесплатно (CC BY-SA 4.0, с указанием TeleGeography) — ссылки и снимки карты, но не данные.

## Перед отправкой

1. Заменить `[…]`: имя, ссылку на проект.
2. Ответ сохранить в `docs/letters/replies/` (без личных данных) и отметить статус в [README](README.md).
3. Цену без вашего решения не принимать: бюджет проекта — 17 §6.

## Текст (English)

**Subject:** Submarine cable map data for a non-commercial internet map (NetScope): licence options

Hello TeleGeography team,

My name is [Your name]. I am an independent developer building NetScope, a non-commercial web project that shows how traffic travels between two networks, using observed BGP paths from public route collectors (RIPE RIS, RouteViews). Project: [project link].

The map also has a submarine cable layer. Today it uses a small catalogue we compile ourselves from operators' websites, regulators' documents and press releases, with our own schematic lines; we do not use TeleGeography as a source for it. I would like to know whether we could show your Submarine Cable Map data instead.

**What we would like to use**

- cable systems: name, ready-for-service date, planning status, length, owners;
- landing points: name and location;
- route geometry, as drawn on your map.

**How it would be shown**

- as a layer on an interactive web map, with a card for a selected cable;
- delivered to browsers as vector map tiles, so a subset of the fields and the simplified geometry reaches every visitor's browser. I want to ask about this explicitly;
- with TeleGeography credited on the map, in the cable card and on our sources page.

**What we would not do**

- no downloads, exports or public API for your data, and no resale;
- no use in paid products: the project has no revenue, advertising or subscriptions;
- we would remove the data at the end of the licence or on your request.

**Questions**

1. Do you offer a free or reduced-price licence for a non-commercial project like this one?
2. If not, what is the price of an annual licence for the Submarine Cable Map data set only (cables and landing points, without data centers and internet exchanges)?
3. Does the licence allow public display of the geometry through vector tiles? Are there limits on traffic or number of visitors?
4. What attribution do you require, and what happens to the data when the licence ends?

Even a short answer to the first two questions would help us decide. Thank you for the Submarine Cable Map.

Best regards,
[Your name]
[project link]

## Что спрашиваем — по-русски

1. Есть ли бесплатная или льготная лицензия для некоммерческого проекта.
2. Если нет — сколько стоит год только за кабели и точки высадки.
3. Можно ли показывать линии публично в векторных тайлах и есть ли ограничения по посещаемости.
4. Какая нужна атрибуция и что делать с данными после окончания лицензии.

**Если откажут или не ответят:** остаёмся на своём каталоге и расширяем его партиями.
