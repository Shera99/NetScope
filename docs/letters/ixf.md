# Письма IXP: разрешение на использование IX-F Member Export (allowlist, 03 §6.2)

| Поле | Значение |
|---|---|
| Кому | IXP по очередям ниже; адрес — support/peering/info со страницы контактов IXP |
| От | Владелец проекта, с личной почты |
| Зачем | Слой IXP на карте, метка «адрес в LAN IXP» в карточке IP, ASN route server'ов для очистки AS-путей. Без разрешения экспорт IXP не используется (fail-closed): allowlist `IXF_ALLOWLIST` пуст |
| Основание | [research/ixf-allowlist.md](../architecture/research/ixf-allowlist.md), 2026-12-17: из 27 IXP с экспортом явно разрешено у 0, «условия не указаны» у 21, ограничено у 5 |
| Статус | Черновик, 2026-12-17; не отправлено |

## Кому и в каком порядке

**Первая очередь** — в экспорте есть всё нужное (города площадок, LAN-префиксы, route server'ы), IXP некоммерческие или ассоциации:

| IXP | Экспорт (URL для письма) | Контакты | Что даст |
|---|---|---|---|
| INEX (Dublin) | `https://www.inex.ie/ixp/api/v4/member-export/ixf` | https://www.inex.ie/ | 3 LAN, города, RS 43760 |
| BCIX (Berlin) | `https://portal.bcix.de/ixp/api/v4/member-export/ixf` — проверить точный адрес по ссылке «Export JSON» на bcix.de/en/members | https://www.bcix.de/ | 22 площадки, RS 16374 |
| LONAP (London) | `https://portal.lonap.net/api/v4/member-export/ixf/` | https://www.lonap.net/ | 17 площадок, RS 8550 |
| Frys-IX (Amsterdam) | `https://ixpmanager.frys-ix.net/api/v4/member-export/ixf/1.0` | https://www.frys-ix.net/ | 20 площадок, RS 56393 |
| NL-ix | `https://www.nl-ix.net/participants.json` | https://www.nl-ix.net/ | 62 площадки, RS 12871, 34307, 47580 |
| Netnod (Stockholm и др.) | `https://ixpdb-export.netnod.se/` | https://www.netnod.se/ | 7 LAN, города, RS 8674, 52005 |

**Вторая очередь** — после ответов первой (тот же текст): AMS-IX, LINX, NIX.CZ, MIX-IT, TorIX, Namex, KleyReX, EPIX, SIX (у SIX дополнительно спросить, какие поля взяты из PeeringDB). **Третья** — DE-CIX: LAN и адреса есть, городов площадок в экспорте нет.

**Ограничивающие условия** — вариант письма «Запрос письменного согласия»: MSK-IX (п. 4.2 пользовательского соглашения), NAPAfrica (условия Teraco), Megaport (только личный некоммерческий просмотр). VIX, IX.br и HKIX не писать: их экспорты не дают ни LAN, ни позиций.

## Перед отправкой

1. Заменить `[…]`: имя, ссылку на проект, имя IXP и URL экспорта из таблицы.
2. Адрес получателя взять со страницы контактов IXP (support, peering или info), не из PeeringDB.
3. Отправлять каждой IXP отдельным письмом.
4. Ответ сохранить в `docs/letters/replies/ixf-<ixp>.md` без личных данных: дата, что разрешено (пункты 1–4), атрибуция, условия отзыва. Сказать Claude: IXP с «да» попадёт в `IXF_ALLOWLIST` (адрес, условия, атрибуция, дата) и после `netscope ingest ixf` появится на карте. Частичный ответ («карточка — да, тайлы — нет») — тоже результат: фиксируем ровно разрешённое.

## Текст (English): IXP без явных условий

**Subject:** Permission to use your IX-F member export on NetScope (non-commercial)

Hello [IXP] team,

My name is [Your name]. I am an independent developer building NetScope, a non-commercial public website that shows how traffic travels between two networks, based on observed BGP paths from public route collectors (RIPE RIS, RouteViews). Project: [project link].

We would like to use your IX-F Member Export, reading it **once a day** from:
[export URL]

Could you confirm that this is the right URL, and tell us whether you permit the following uses on a public, non-commercial website:

1. storing copies of the export;
2. showing derived facts per object: the IXP name, the peering LAN prefixes, and that a given IP address belongs to your peering LAN (and which member network uses it);
3. showing your IXP on a public map at the cities of your switches, delivered to browsers as a downloadable vector map tile file (PMTiles). This means the names and city positions of your IXP reach every visitor's browser, so I want to ask about it explicitly;
4. using your route-server ASNs internally to clean BGP AS paths.

We will never store or publish member contact details (e-mail addresses, phone numbers).

Please also let us know:
- the attribution text and link you would like us to show;
- whether any fields in the export come from PeeringDB or other third parties;
- whether this permission would also cover a possible future commercial version of the site, or would need to be renewed then;
- how you would like to be notified of changes, and how to reach you if you ever want us to stop.

If only some of these uses are acceptable, a partial answer helps a lot. We will use exactly what you allow.

Thank you,
[Your name]
[project link]

## Текст (English): запрос письменного согласия (ограничивающие условия)

Для MSK-IX, NAPAfrica (Teraco), Megaport. Начало письма то же, вместо второго абзаца:

> Your terms of use ([пункт и ссылка: MSK-IX — п. 4.2 пользовательского соглашения; NAPAfrica — Teraco terms; Megaport — Website Terms]) say that this data may be reused only with your written consent. I am writing to ask for that consent for the uses listed below. Nothing will be published until you reply.

Далее — тот же список пунктов 1–4 и вопросов.

## Текст (русский): MSK-IX

**Тема:** Запрос письменного согласия на использование IX-F Member Export MSK-IX (некоммерческий проект NetScope)

Здравствуйте!

Меня зовут [Имя]. Я разрабатываю NetScope — некоммерческий публичный сайт, который показывает, как трафик идёт между двумя сетями, по наблюдаемым BGP-путям публичных коллекторов маршрутов (RIPE RIS, RouteViews). Проект: [ссылка].

По пункту 4.2 вашего пользовательского соглашения данные сайта можно использовать только с письменного согласия MSK-IX. Прошу такое согласие на использование экспорта IX-F (раз в сутки) с адреса:
https://www.msk-ix.ru/data/json/ixp-member-list-ixf/participants.json

Что мы хотели бы делать на публичном некоммерческом сайте:
1. хранить копии экспорта;
2. показывать производные сведения по объекту: имя IXP, LAN-префиксы и то, что IP-адрес принадлежит LAN MSK-IX (и какая сеть-участник его использует);
3. показывать MSK-IX на публичной карте; данные слоя передаются в браузер файлом векторных тайлов (PMTiles), то есть имя и позиция IXP доходят до каждого посетителя;
4. использовать ASN route server'ов внутри сервиса для очистки AS-путей.

Контакты участников (e-mail, телефоны) мы не храним и не публикуем.

Подскажите, пожалуйста: какой текст атрибуции и какую ссылку указать; распространяется ли согласие на возможную будущую коммерческую версию; как уведомлять об изменениях и как с вами связаться, если понадобится прекратить использование. Частичный ответ тоже поможет: используем ровно то, что разрешено.

Спасибо!
[Имя]
[ссылка на проект]

## Если ответа нет или отказ

- **Нет ответа через 3 недели** — короткое напоминание в той же ветке.
- **Отказ или молчание** — IXP в allowlist не попадает; слой IXP показывает только IXP с разрешением (пометка «неполные данные»). Если разрешений не будет ни одного, слой остаётся выключенным: код готов и включится с первой записью allowlist.
