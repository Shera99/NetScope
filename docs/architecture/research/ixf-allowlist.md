# Кандидаты в allowlist IX-F: проверка экспортов и условий IXP

Дата проверки: 2026-12-17. Исследование для владельца, кода нет. Как используется IX-F, описано в [03 §6.2](../03-data-sources.md) и в строке 4 таблицы писем (уровень B: решают условия самого IXP).

Маркировка: `[V]` — проверено мной на странице по указанному URL; `[U]` — проверить не удалось.

## 1. Что проверено и как

1. **Как нашли кандидатов.** Список IXP с экспортом взят из Euro-IX IXPDB: один GET `https://api.ixpdb.net/v1/provider/list`, 1 148 записей `[V]`. IXPDB использовалась только как указатель, какие IXP и какие URL существуют. В выводы данные IXPDB не попадают. У IXPDB стоит «All Rights Reserved», поэтому по 03 она допустима только как индекс после письма — это отступление, о нём нужно знать. PeeringDB не открывалась.
2. **Где опубликован URL.** Для каждого IXP искалась страница на его собственном сайте, где опубликован URL экспорта. Если такой страницы нет, в таблице стоит «на сайте не найден `[U]`», а URL взят из IXPDB, хотя хост и принадлежит IXP.
3. **Проверка экспорта.** На каждый URL сделан **один** GET: код ответа, валидный ли это IX-F JSON (`version`, `ixp_list`, `member_list`) и что в нём есть:
   - города и площадки коммутаторов (`switch[].city/colo`);
   - LAN-префиксы (`vlan[].ipv4/ipv6.prefix`);
   - адреса участников;
   - записи route server'ов (`services[].type = ixrouteserver`).

   У AMS-IX сделано два GET: URL из IXPDB и URL, опубликованный на сайте. Скачанные копии удалены после подсчёта.
4. **Условия.** Искались страницы terms, legal, imprint, copyright на сайте IXP. Ключевые положения пересказаны по-русски, со ссылкой на источник. Дословно не цитируются: проверять по ссылке.

Классы:
- **разрешено** — условия прямо разрешают публичное повторное использование и распространение, или данные прямо объявлены открытыми;
- **не указано** — условий нет (указано, где искали). Сюда же отнесено простое «© … All rights reserved» в подвале без отдельного положения;
- **ограничено** — условия запрещают копирование и распространение, разрешают только некоммерческое использование, требуют разрешения или закрывают доступ.

**Публичный URL — не разрешение.** README схемы IX-F описывает экспорт как способ сделать список участников доступным для инструментов вроде PeeringDB. При этом лицензии или условий использования данных там нет `[V]` (https://github.com/euro-ix/json-schemas/blob/master/README.md). Полей лицензии в схеме тоже нет (03 §6.2).

## 2. IXP с IX-F export (27)

Обозначения: «гор./пл.» — число коммутаторов с `city` и `colo`; LAN — число LAN-префиксов; RS — ASN из `services[].type = ixrouteserver`. Флаг `routeserver: true` у участника означает, что участник подключён к route server, а не что это ASN самого RS: в столбец RS он не идёт.

| № | IXP | URL экспорта; где опубликован | GET (1 раз) | Содержимое | Условия (пересказ, URL) | Класс |
|---|---|---|---|---|---|---|
| 1 | IX.br São Paulo | `meu.ix.br/generate_json.php?ixp=SP`; на ix.br/particip/sp ссылки нет `[V]` | 200, IX-F 1.0, 2 413 участников `[V]` | нет коммутаторов, LAN и адресов; RS нет `[V]` | На ix.br есть только политика приватности (PDF) о персональных данных meu.ix.br, условий повторного использования нет `[V]` docs.ix.br/doc/Politica_de_Privacidade_IXbr_MeuIXbr_2021_07_15.pdf | не указано |
| 2 | DE-CIX Frankfurt | `portal.de-cix.net/customer_fra`; на de-cix.net не найден `[U]` | 200, 1.0, 1 082 / 2 645 адресов `[V]` | 15 коммутаторов **без** city/colo; LAN 2; RS нет `[V]` | В подвале «© … All rights reserved» `[V]` (de-cix.net/en/imprint). DE-CIX API Terms of Use (2020) адресованы «API Partners» (клиентам): права на API Data остаются у DE-CIX, лицензия отзывная `[V]`. Распространяются ли они на публичный экспорт — `[U]` | не указано (риск) |
| 3 | AMS-IX (14 LAN) | `my.ams-ix.net/api/v1/members.json` — ссылка «EURO-IX JSON» на ams-ix.net/ams/connected-networks `[V]` | 200, 1.0, 1 116 / 3 134 `[V]` | 58/58 гор./пл. (у LAN в США коммутаторов нет); LAN 12; RS нет; e-mail контактов у 829 `[V]` | Страница «Terms of Use» содержит только политику раскрытия уязвимостей, о повторном использовании ничего нет `[V]` ams-ix.net/ams/terms-of-use | не указано |
| 4 | LINX (12 LAN, в т. ч. JED-IX, Riyadh, Dammam) | `portal.linx.net/members.json`; на linx.net не найден `[U]` | 200, 1.0, 934 / 3 346 `[V]` | city/colo у всех; RS нет `[V]` | На linx.net/about/terms/ положений о повторном использовании нет, только © в подвале `[V]` | не указано |
| 5 | NL-ix | `www.nl-ix.net/participants.json`; не найден `[U]` | 200, 1.0, 675 / 1 736 `[V]` | 62/62; LAN 2; RS 12871, 34307, 47580 `[V]` | Только Privacy & Security и General Agreement для клиентов; terms нет `[V]` nl-ix.net/about/privacy-security/ | не указано |
| 6 | NAPAfrica (JNB, CPT, DUR) | `ix.nap.africa/api/v4/member-export/ixf/0.7`; не найден `[U]` | 200, 0.7, 671 / 2 882 `[V]` | city/colo у всех; RS нет `[V]` | Подвал napafrica.net ссылается на условия Teraco `[V]`. По ним материалы принадлежат Teraco или лицензированы ей, воспроизведение — только по уведомлению об авторском праве `[V]` teraco.co.za/about/legal/. Действуют ли они для ix.nap.africa — `[U]` | ограничено |
| 7 | MSK-IX (9 LAN) | `www.msk-ix.ru/data/json/ixp-member-list-ixf/participants.json`; на сайте не найден `[V]` | 200, 0.7, 652 / 2 031 `[V]` | коммутаторов нет; LAN 64; RS нет `[V]` | Пользовательское соглашение (ред. 2017-06-01), п. 4.2: содержание сайта, включая базы данных, нельзя копировать, публиковать и распространять без предварительного письменного согласия MSK-IX `[V]` media.msk-ix.ru/download/legal/ru/user-agreement_MSK-IX.pdf (ссылка с msk-ix.ru/legal) | ограничено |
| 8 | MIX-IT Milano (6 LAN) | `dp.mix-it.net/json/participants.json` — кнопка на mix-it.net/en/connected-asns/ `[V]` | 200, 1.0, 473 / 1 112 `[V]` | 54/54; RS нет `[V]` | Только «All rights reserved» и политики cookie, приватности и ИБ `[V]` | не указано |
| 9 | SIX Seattle | `www.seattleix.net/autogen/participants.json` — на seattleix.net/participants `[V]` | 200, 1.0, 407 / 1 016 `[V]` | city 12 из 15, colo 1; RS 33108; e-mail и телефоны у 407 `[V]` | Условий нет на /participants и на главной `[V]`. На /participants сказано, что часть данных взята из PeeringDB `[V]`. По /rules участие не даёт прав на имена и данные других участников `[V]` | не указано + примесь PeeringDB |
| 10 | LONAP | `portal.lonap.net/api/v4/member-export/ixf/`; сайт заявляет поддержку IX-F, URL не приводит `[V]` lonap.net/tech/route-servers | 200, 1.0, 319 / 722 `[V]` | 17/17; RS 8550 `[V]` | Только политики приватности и должников, © в подвале `[V]` | не указано |
| 11 | HKIX | `www.hkix.net/hkix/ixp/v1/stats.json`; не найден `[U]` | 200, 1.0, `timestamp` 2026-11-02 `[V]` | 1 коммутатор; LAN 0; адресов 0; RS нет `[V]` | В подвале «© … Hong Kong Internet eXchange Limited. All rights reserved.» `[V]` | не указано (данных мало) |
| 12 | Namex (Roma, Bari, Napoli) | `my.namex.it/api/v4/member-export/ixf/0.7`; не найден `[U]` | 200, 0.7, 291 / 573 `[V]` | city/colo у всех; RS нет `[V]` | Только PDF о cookie и приватности `[V]` | не указано |
| 13 | TorIX | `portal.torix.ca/participants.json`; не найден `[U]` | 200, 1.0, 263 / 600 `[V]` | 26/26; RS нет; e-mail у 262 `[V]` | «Copyright © 2026 – TORIX. All rights reserved.» и политика приватности `[V]` | не указано |
| 14 | SwissIX | `portal.swissix.ch/customer_zrh` (та же схема URL, что у DE-CIX) `[V]` | 200, 1.0, 253 / 648 `[V]` | 6 коммутаторов без city/colo; RS нет `[V]` | Сайт отвечает 403 и curl, и WebFetch `[U]` | не указано `[U]` |
| 15 | NIX.CZ | `nix.cz/api/blob/nix.json`; не найден `[U]` | 200, 1.0, 209 / 557 `[V]` | 39/39 (Прага, Братислава, Франкфурт, Вена); RS нет; e-mail у 179 `[V]` | На главной ссылок на условия нет `[V]` | не указано |
| 16 | Peering.cz | `web-api.peering.cz/participants.json`; не найден `[U]` | 200, 1.0, 208 / 569 `[V]` | коммутаторов нет; LAN 2; RS нет `[V]` | Только /privacy `[V]` | не указано |
| 17 | VIX Vienna | `www.vix.at/fileadmin/vix/participants.json`; не найден `[U]` | 200, 1.0, `timestamp` 2026-05-27 `[V]` | нет коммутаторов, LAN и адресов `[V]` | Imprint Венского университета: копии можно некоммерчески распространять без изменений и с указанием источника «University of Vienna / Vienna Internet eXchange» `[V]` vix.at/en/contact-imprint | ограничено (NC, без изменений) |
| 18 | Netnod (7 LAN) | `ixpdb-export.netnod.se/`; не найден `[U]` (на сайте свой `data/customers.json`) | 200, 1.0, 206 / 1 868 `[V]` | city/colo у всех; RS 8674, 52005; e-mail у 206 `[V]` | На странице политик и в web policy об этом ничего нет `[V]` | не указано |
| 19 | BCIX Berlin | `/ixp/api/v4/member-export/ixf` — ссылка «Export JSON» на bcix.de/en/members `[V]` | 200, 1.0, 147 / 354 `[V]` | 22/22; RS 16374 `[V]` | «All rights reserved»; в Impressum положений о повторном использовании нет `[V]` | не указано |
| 20 | INEX Dublin (3 LAN) | `www.inex.ie/ixp/api/v4/member-export/ixf` — на inex.ie/about-us/inex-members/ `[V]` | 200, 1.0, 118 / 407 `[V]` | city/colo у всех; RS 43760 `[V]` | Только политики приватности `[V]` | не указано |
| 21 | NetIX | `tools.netix.net/api/ixf/`; не найден `[U]` | 200, тип `text/html`, тело — IX-F 0.7, 319 / 603 `[V]` | коммутаторов нет; RS нет `[V]` | Только «© 2026 NetIX Communications AD rights reserved» `[V]` | не указано |
| 22 | Megaport (36 LAN, в т. ч. IX-FRA/BER/DUS/HAM, IX-SEA, IX-CHI) | `lg.megaport.com/megaport.json`; не найден `[U]` | 200, 1.0, 653 / 3 436 `[V]` | коммутаторов нет; RS нет `[V]` | Website Terms: лицензия только на личный некоммерческий просмотр; коммерческое использование и публичный показ — только с письменного согласия `[V]` megaport.com/legal/website-terms/. Распространяются ли на поддомен `lg.` — `[U]` | ограничено |
| 23 | EPIX Warsaw/Katowice | `static.epix.net.pl/peering-db/AS62047.json`; не найден `[U]` | 200, 0.7, 547 / 1 094 `[V]` | city у 93, colo нет; RS нет `[V]` | «©2022 EPIX. All rights reserved.» `[V]` | не указано |
| 24 | KleyReX Frankfurt | `manager.kleyrex.net/api/v4/member-export/ixf/0.7`; не найден `[U]` | 200, 0.7, 472 / 941 `[V]` | 19/19; RS нет `[V]` | Текст Impressum не извлёкся `[U]` | не указано |
| 25 | Frys-IX Amsterdam | `ixpmanager.frys-ix.net/api/v4/member-export/ixf/1.0`; не найден `[U]` | 200, 1.0, 370 / 726 `[V]` | 20/20; RS 56393 `[V]` | На главной ссылок на условия нет `[V]` | не указано |
| 26 | SGIX Singapore | `ixportal.sgix.sg/api/v4/member-export/ixf/1.0` (в IXPDB — с `access_key`, ключ не использовался) | **401** без ключа `[V]` | — | Доступ только по ключу | ограничено (доступ) |
| 27 | GNM-IX Amsterdam | `ixpmanager.gnm-ix.net/api/v4/member-export/ixf/0.7` | таймаут 60 с, одна попытка `[V]` | — | Условия gnm.net/terms не читались `[U]` | не классифицирован |

## 3. Крупные IXP без IX-F export (10)

У этих IXP нет URL экспорта в IXPDB `[V]`, на их сайтах экспорт тоже не найден `[U]`. В allowlist они не попадают при любых условиях.

| IXP | Условия сайта |
|---|---|
| France-IX (Paris, AURA и др.) | Mentions légales: воспроизведение сайта и **баз данных** запрещено без явного разрешения издателя `[V]` franceix.net/en/footer/legal-information/ — ограничено |
| Equinix IX | У записей Equinix в IXPDB нет URL и участников `[V]`; условия не проверялись |
| JPNAP | «Copyright© INTERNET MULTIFEED CO. All Rights Reserved.» `[V]` |
| JPIX | «Copyright (C) Japan Internet Xing Co., Ltd. All Rights reserved.» `[V]` |
| BBIX | Страница авторского права запрещает использование сверх частного, включая воспроизведение и распространение `[V]` bbix.net/copyright/ — ограничено |
| KINX | «All Rights Reserved» `[V]` |
| Any2 (CoreSite) | Экспорта нет `[V]` |
| ESpanix | Экспорта нет `[V]`; сайт вернул пустую страницу |
| ChIX (Chicago) | Экспорта нет `[V]`. Чикаго в экспортах есть у DE-CIX (`customer_ord`), Megaport (IX-CHI) и AMS-IX (без коммутаторов) |
| ECIX | Под этим именем в IXPDB нет `[V]`. LAN IX-BER, IX-DUS, IX-FRA, IX-HAM есть в `megaport.json` `[V]`; что это бывший ECIX — `[U]` |

## 4. Наблюдения о данных (важно и при наличии разрешения)

1. **Позиции IXP на карте.** Города коммутаторов отсутствуют у DE-CIX, SwissIX, MSK-IX, Megaport, Peering.cz, NetIX, VIX, IX.br и HKIX (там один коммутатор) `[V]`. Без другого источника эти IXP на карту не встанут.
2. **ASN route server'ов.** Записи `ixrouteserver` есть только у 7 из 25 доступных экспортов: NL-ix, SIX, LONAP, Netnod, BCIX, INEX, Frys-IX `[V]`. У остальных есть только флаг подключения участника к RS. Для санитизации путей (D-12) этого мало.
3. **LAN-префиксов нет** у IX.br, HKIX и VIX `[V]`. Метку «адрес в LAN IXP» по ним не построить.
4. **Персональные данные.** E-mail и телефоны контактов участников есть у AMS-IX, Netnod, NIX.CZ, SIX и TorIX `[V]`. Загрузчик обязан отбрасывать `contact_*` до записи в БД, даже если разрешение получено.
5. **Примесь PeeringDB.** SIX прямо пишет, что часть данных — из PeeringDB `[V]`, а у EPIX в пути файла есть `peering-db` `[V]`. PeeringDB в NetScope не используется. В письме нужно спросить, какие поля экспорта взяты из PeeringDB.
6. **Свежесть.** Экспорты HKIX (2026-11-02) и VIX (2026-05-27) старые. Остальные обновлены в пределах суток до проверки `[V]`.

## 5. Итог

**Из 27 IXP с URL экспорта:**

| Класс | Число | IXP |
|---|---|---|
| разрешено | **0** | — |
| не указано | **21** | IX.br, DE-CIX, AMS-IX, LINX, NL-ix, MIX-IT, SIX, LONAP, HKIX, Namex, TorIX, SwissIX `[U]`, NIX.CZ, Peering.cz, Netnod, BCIX, INEX, NetIX, EPIX, KleyReX, Frys-IX |
| ограничено | **5** | NAPAfrica, MSK-IX, VIX, Megaport, SGIX |
| не классифицирован | 1 | GNM-IX (экспорт недоступен) |

Ещё два IXP **без** экспорта имеют ограничивающие условия: France-IX и BBIX.

**Рекомендуемый allowlist сейчас пуст.** Ни один проверенный IXP не разрешает явно публичное повторное использование и распространение данных экспорта. Значит, слой IXP (`ixf-*`), метки «адрес в LAN IXP» и ASN route server'ов из IX-F сейчас не публикуются (fail-closed, 03 §6.2). Ожидание 03 «≤ 35% IXP» до ответов на письма даёт фактически 0%.

**Кому писать в первую очередь** (по пользе данных: города, LAN, RS):
1. INEX, BCIX, LONAP, Frys-IX, NL-ix, Netnod — все три поля есть, IXP некоммерческие или ассоциации;
2. AMS-IX, LINX, NIX.CZ, MIX-IT, TorIX, Namex, KleyReX, EPIX, SIX (вопрос о PeeringDB);
3. DE-CIX — LAN и адреса без городов.

Где условия ограничивают, нужно явное письменное разрешение: MSK-IX, NAPAfrica (Teraco), Megaport, VIX. Писать IX.br, HKIX и VIX нет смысла: их экспорты не дают ни LAN, ни позиций.

**Что спросить в письме IXP с «не указано»** (один абзац, по-английски, по адресу support или peering):

> NetScope is a non-commercial public website that shows how traffic flows between networks. We would like to read your IX-F Member Export **once a day** from `<URL>`. Please confirm that this URL is the canonical one, and tell us whether you permit the following for a public, non-commercial site:
>
> 1. storing copies of the export;
> 2. showing derived facts per object — the IXP name, peering LAN prefixes, and that a given IP address belongs to your LAN;
> 3. placing your IXP on a public map by the cities of your switches, redistributed to browsers as a bulk vector-tile file (PMTiles);
> 4. using route-server ASNs internally to clean BGP paths.
>
> We will never publish member contact fields.
>
> Please also tell us:
> - the attribution text and link you require;
> - whether any fields come from PeeringDB or other third parties;
> - whether the permission covers a possible future commercial use or must be renewed then;
> - how you would like to be notified, or how you would withdraw permission.

Для ограничивающих IXP (MSK-IX, NAPAfrica, Megaport, VIX) просьба та же, но она прямо оформляется как запрос письменного согласия по их условиям, со ссылкой на соответствующий пункт.

**Что из этого следует для документов** (решение за владельцем, документы не правились):
- В 03 §6.2 и в таблице писем можно заменить «≤ 35%» на фактические «0 до ответов».
- В 03 §6.2 стоит отметить, что DE-CIX API Terms адресованы клиентам (API Partners), а не публичному экспорту (`[V]` вместо `[S]`).
- Пункт 1 раздела 1 — отступление от 03: IXPDB использовалась как индекс до письма. Его стоит согласовать.
