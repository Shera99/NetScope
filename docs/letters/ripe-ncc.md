# Письмо RIPE NCC: логотип RIPE NCC в атрибуции данных RIS

| Поле | Значение |
|---|---|
| Кому | `comms@ripe.net` (адрес со страницы логотипов RIPE NCC: https://www.ripe.net/about-us/press-centre/ripe-ncc-logos/) |
| От | Владелец проекта, с личной почты |
| Зачем | Условия RIS требуют три вещи: ссылку на https://www.ripe.net/ris, описание RIS дословно и **логотип RIPE NCC** (https://www.ripe.net/analyse/internet-measurements/routing-information-service-ris/commercial-use). Ссылка и описание уже есть. А страница логотипов просит спросить comms@ripe.net, прежде чем ставить главный логотип RIPE NCC на сайт |
| Что открывает | Полную атрибуцию RIS — обязательна до публичного адреса (шаг 2, 17 §5) |
| Статус | Черновик, 2026-12-17; не отправлено |

## Перед отправкой

1. Заменить `[…]`: имя и ссылку на проект (если публичной ссылки ещё нет — репозиторий или «not public yet»).
2. Ответ сохранить в `docs/letters/replies/ripe-ncc.md` без личных данных: дата, какой вариант логотипа разрешён (горизонтальный, белый для тёмного фона), условия. Сказать Claude: файл логотипа ляжет в `web/public/logos/`, а `logo_path` источника `ripe_ris` — в реестр.

## Текст (English)

**Subject:** Using the RIPE NCC logo for RIS data attribution on a non-commercial website

Hello,

My name is [Your name]. I am building NetScope, a non-commercial public website that shows how traffic travels between two networks, based on BGP paths observed by public route collectors. We use RIS raw data (MRT dumps from data.ris.ripe.net) under the RIS default permission. Project: [project link].

The RIS terms ask users to acknowledge the RIPE NCC and RIPE RIS as the source by including the RIPE NCC logo, a link to https://www.ripe.net/ris and the RIS boilerplate description. We already show the link next to every result that uses RIS data, and the boilerplate on our "Sources and attribution" page.

Your logos page asks to check with you before using the main RIPE NCC logo on a website, so I would like to ask:

1. May we show the main RIPE NCC logo (horizontal version; the white version, as the site has a dark theme) on our "Sources and attribution" page, next to the RIS attribution and description, linked to https://www.ripe.net/ris?
2. Are there any requirements for its size, placement or wording that we should follow?

We will not use the logo in any other way, and we will not suggest that the RIPE NCC endorses or is affiliated with NetScope.

Thank you,
[Your name]
[project link]
