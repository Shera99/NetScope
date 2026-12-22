"""Реестр источников в коде (BC1): наборы данных, их лицензии, коллекторы BGP.

Таблица лицензий в упрощённом виде плана вдвоём (17 §4, D-29): у каждого набора —
лицензия, условия, атрибуция и разрешённое использование. Набор данных
используется только при наличии строки в этой таблице.

Коллекторы BGP — архивы MRT RIPE RIS и RouteViews. Расположение RIB-дампов
проверено на архивах 2026-12-15:

- RIS: ``https://data.ris.ripe.net/<rrcNN>/<YYYY.MM>/bview.<YYYYMMDD>.<HHMM>.gz``, раз в 8 ч;
- RouteViews: ``https://archive.routeviews.org[/<коллектор>]/bgpdata/<YYYY.MM>/RIBS/
  rib.<YYYYMMDD>.<HHMM>.bz2``, раз в 2 ч; у ``route-views2`` префикса коллектора в пути нет.
"""

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Literal


class SourceId(StrEnum):
    """Идентификатор набора данных."""

    RIPE_RIS = "ripe_ris"
    ROUTEVIEWS = "routeviews"
    NETSCOPE_RIB = "netscope_rib"
    NETSCOPE_TOPOLOGY = "netscope_topology"
    IPTOASN = "iptoasn"
    DBIP_LITE = "dbip_lite"
    NATURAL_EARTH = "natural_earth"
    PROTOMAPS_BASEMAP = "protomaps_basemap"
    NASA_BLUE_MARBLE = "nasa_blue_marble"
    GEONAMES = "geonames"
    IXF = "ixf"
    OSM_TELECOM = "osm_telecom"
    NETSCOPE_CABLES = "netscope_cables"


SourceKind = Literal["external", "derived"]
DatasetStatus = Literal["building", "validating", "published", "retired", "failed"]


@dataclass(frozen=True, slots=True, kw_only=True)
class DataSource:
    """Набор данных и условия его использования.

    Русские поля (``title``, ``license``, ``attribution``, ``allowed_use``) — для реестра в БД
    и документации. Английские (``public_name``, ``license_name``, ``attribution_text``,
    ``used_for``) уходят в API: тексты API английские (07 §3.1).
    """

    id: SourceId
    kind: SourceKind
    title: str
    license: str
    terms_url: str
    attribution: str
    allowed_use: str
    license_code: str = "UNSPECIFIED"  # машинный код лицензии в API (provenance, meta.sources)
    license_name: str = ""  # название лицензии или условий в API, на английском
    home_url: str = ""  # ссылка атрибуции
    attribution_text: str = ""  # короткая атрибуция на английском (локализует клиент, 07 §3.1)
    public_name: str = ""  # имя источника в API (meta.sources[].name), на английском
    used_for: str = ""  # для чего NetScope использует набор, на английском (/v1/sources)
    share_alike: bool = False  # лицензия требует распространять производные на тех же условиях
    cite_required: bool = True  # атрибуция обязательна рядом с данными
    # Частота обновления у NetScope (07 §11.14): «8h», «24h», «1mo»; None — набор статичен.
    update_cadence: str | None = None
    # Порог свежести: данные старше — статус ``degraded``; None — не устаревает.
    stale_after: timedelta | None = None
    derived_from: tuple[SourceId, ...] = ()  # предки производного набора
    # False — источник с display_scope none/internal: в API только id и статус (R2-6).
    displayed: bool = True  # имя источника в API (meta.sources[].name), на английском
    # Обязательное описание источника дословно с его страницы условий (RIS, RouteViews):
    # показывается на странице «Источники» (03 §9). Пусто — не требуется.
    notice: str = ""
    # Логотип, который требуют условия: путь статики SPA (``/logos/…``); пусто — логотипа
    # нет или его использование ещё не согласовано (RIPE NCC — письмо, docs/letters).
    logo_path: str = ""


# Порог свежести BGP: RIB-вид не реже раза в 8 ч, staleness ≤ 10 ч (03 §2, 08 §5.1).
_BGP_STALE = timedelta(hours=10)

_RIS_NOTICE = (
    "The RIPE Routing Information Service (RIS) is a RIPE NCC service. With the help of "
    "network operators all over the world, RIS employs a globally distributed set of Remote "
    "Route Collectors (RRCs), typically located at Internet Exchange Points, to collect and "
    "store Internet routing data. Volunteers peer with the RRCs using the BGP protocol and RIS "
    "stores the update and withdraw messages. RIS data can be accessed via:\n"
    "- RIPEstat, the \u201cone-stop shop\u201d for all available information about Internet "
    "number resources. RIPEstat uses individual widgets to display routing and other "
    "information;\n"
    "- RIS Live, a real time BGP streaming API allowing server-side filtering of BGP messages "
    "by prefix or autonomous system;\n"
    "- RIS Raw Data, available for each route collector, with state dumps and batches of "
    "updates made available periodically;\n"
    "- RISwhois, that searches the latest RIS data for details of an IP address using a "
    "plaintext \u201cwhois\u201d-style interface. It is useful when querying RIS data using "
    "scripts."
)
_ROUTEVIEWS_NOTICE = (
    "With contributions from network operators and volunteers all over the world, RouteViews "
    "collects BGP data by direct peering at Internet Exchange Points (IXPs) or multi-hop "
    "peering. Data are archived and made publicly available for download at "
    "archive.routeviews.org, lg.routeviews.org, and api.routeviews.org."
)

SOURCES: dict[SourceId, DataSource] = {
    SourceId.RIPE_RIS: DataSource(
        id=SourceId.RIPE_RIS,
        license_code="RIPE-NCC-TOS",
        home_url="https://www.ripe.net/ris",
        attribution_text="Data: RIPE NCC RIS",
        kind="external",
        title="RIPE NCC Routing Information Service (RIS), MRT",
        public_name="RIPE NCC RIS",
        license="RIPE NCC Terms of Service + условия RIS; разрешение отзывное",
        terms_url=(
            "https://www.ripe.net/analyse/internet-measurements/"
            "routing-information-service-ris/commercial-use"
        ),
        attribution="Логотип RIPE NCC, ссылка на https://www.ripe.net/ris и текст условий RIS",
        allowed_use="Набор путей и топология; сырые MRT хранятся не дольше 72 ч (03, 08 §5.1)",
        license_name="RIPE NCC Terms of Service; RIS data: revocable permission with attribution",
        used_for="AS paths (RIB view) and AS adjacency from RIS route collectors",
        # Текст — с terms_url (проверено 2026-12-17). Логотип RIPE NCC — после согласия
        # comms@ripe.net (страница логотипов RIPE NCC просит спросить; docs/letters/ripe-ncc.md).
        notice=_RIS_NOTICE,
        update_cadence="8h",
        stale_after=_BGP_STALE,
    ),
    SourceId.ROUTEVIEWS: DataSource(
        id=SourceId.ROUTEVIEWS,
        license_code="CC-BY-4.0",
        home_url="https://www.routeviews.org/",
        # Обязательная фраза дословно (terms_url, проверено 2026-12-17).
        attribution_text=(
            "This product utilizes data provided by RouteViews (www.routeviews.org). "
            "Use of this data is subject to the CC BY 4.0 license."
        ),
        kind="external",
        title="University of Oregon RouteViews, MRT",
        public_name="University of Oregon RouteViews",
        license="CC BY 4.0 + условия атрибуции RouteViews; разрешение отзывное",
        terms_url="https://www.routeviews.org/routeviews/index.php/licenses/",
        attribution=(
            "«This product utilizes data provided by RouteViews», ссылка на "
            "www.routeviews.org, «Use of this data is subject to the CC BY 4.0 license»"
        ),
        allowed_use="Набор путей и топология; второй независимый источник (08 §5.1)",
        license_name="CC BY 4.0",
        used_for="AS paths (RIB view) and AS adjacency from RouteViews collectors",
        notice=_ROUTEVIEWS_NOTICE,
        # Логотип с https://www.routeviews.org/routeviews/logos/ (web/public/logos/README.md).
        logo_path="/logos/routeviews.svg",
        update_cadence="8h",
        stale_after=_BGP_STALE,
    ),
    SourceId.NETSCOPE_RIB: DataSource(
        id=SourceId.NETSCOPE_RIB,
        license_code="DERIVED",
        home_url="https://github.com/Shera99/NetScope",
        attribution_text="NetScope RIB view (derived from RIS and RouteViews)",
        kind="derived",
        title="NetScope RIB-вид: набор путей из MRT RIS и RouteViews",
        public_name="NetScope RIB view (derived from RIS and RouteViews)",
        license="Производный набор; условия — как у предков (RIS, RouteViews)",
        terms_url="https://github.com/Shera99/NetScope/blob/main/docs/architecture/03-data-sources.md",
        attribution="Атрибуция предков: RIPE NCC RIS и RouteViews",
        allowed_use="Логические маршруты A→B; в source_set значений — только листовые источники",
        license_name="Derived dataset; terms of RIPE NCC RIS and RouteViews apply",
        used_for="Logical routes A→B: observed AS paths and substitution steps S0–S4",
        update_cadence="8h",
        stale_after=_BGP_STALE,
        derived_from=(SourceId.RIPE_RIS, SourceId.ROUTEVIEWS),
    ),
    SourceId.NETSCOPE_TOPOLOGY: DataSource(
        id=SourceId.NETSCOPE_TOPOLOGY,
        license_code="DERIVED",
        home_url="https://github.com/Shera99/NetScope",
        attribution_text="NetScope topology (derived from RIS and RouteViews)",
        kind="derived",
        title="NetScope топологический набор: соседство AS по всем сессиям коллекторов",
        public_name="NetScope topology set (derived from RIS and RouteViews)",
        license="Производный набор; условия — как у предков (RIS, RouteViews)",
        terms_url="https://github.com/Shera99/NetScope/blob/main/docs/architecture/03-data-sources.md",
        attribution="Атрибуция предков: RIPE NCC RIS и RouteViews",
        allowed_use="Соседство AS, stub и upstream-кандидаты для S2, transit degree (08 §5.5)",
        license_name="Derived dataset; terms of RIPE NCC RIS and RouteViews apply",
        used_for="AS adjacency, stub networks and upstream candidates (S2), transit degree",
        update_cadence="24h",
        stale_after=timedelta(hours=30),
        derived_from=(SourceId.RIPE_RIS, SourceId.ROUTEVIEWS),
    ),
    SourceId.IPTOASN: DataSource(
        id=SourceId.IPTOASN,
        license_code="PDDL-1.0",
        home_url="https://iptoasn.com/",
        attribution_text="AS names: iptoasn.com",
        kind="external",
        title="iptoasn.com: IP-диапазоны → ASN, страна, описание AS",
        public_name="iptoasn.com",
        license="PDDL 1.0 (public domain)",
        terms_url="https://iptoasn.com/",
        attribution="Не требуется (PDDL); указываем источник на странице «Источники»",
        allowed_use=(
            "Имена AS, страна регистрации AS (справочно, не якорь на карте), IP→AS fallback"
        ),
        license_name="PDDL 1.0 (public domain)",
        used_for="AS names and AS registration country; IP to AS fallback",
        cite_required=False,
        update_cadence="24h",
        stale_after=timedelta(hours=48),
    ),
    SourceId.DBIP_LITE: DataSource(
        id=SourceId.DBIP_LITE,
        license_code="CC-BY-4.0",
        home_url="https://db-ip.com",
        attribution_text="IP geolocation: DB-IP",
        kind="external",
        title="DB-IP IP to City Lite",
        public_name="DB-IP IP to City Lite",
        license="CC BY 4.0",
        terms_url="https://db-ip.com/db/download/ip-to-city-lite",
        attribution="Ссылка на https://db-ip.com на страницах, где используются результаты",
        allowed_use=(
            "Страна и город по IP: конечные точки, страна peer'а для S3; "
            "для hop'ов — только страна текстом (03 §8.1)"
        ),
        license_name="CC BY 4.0",
        used_for="City and country of IP addresses: endpoints A and B, vantage point country (S3)",
        update_cadence="1mo",
        stale_after=timedelta(days=45),
    ),
    SourceId.NATURAL_EARTH: DataSource(
        id=SourceId.NATURAL_EARTH,
        license_code="PUBLIC-DOMAIN",
        home_url="https://www.naturalearthdata.com/",
        attribution_text="Borders: Natural Earth",
        kind="external",
        title="Natural Earth 1:50m Admin 0 — Countries",
        public_name="Natural Earth",
        license="Общественное достояние",
        terms_url="https://www.naturalearthdata.com/about/terms-of-use/",
        attribution="Не требуется (общественное достояние); указываем в «Источниках»",
        allowed_use="В составе подложки Protomaps: суша и вода на малых zoom (z0–5)",
        license_name="Public domain",
        used_for="Basemap: land and water at low zoom (inside the Protomaps basemap)",
        cite_required=False,
    ),
    SourceId.GEONAMES: DataSource(
        id=SourceId.GEONAMES,
        license_code="CC-BY-4.0",
        home_url="https://www.geonames.org/",
        attribution_text="Cities: GeoNames",
        kind="external",
        # readme выгрузки: «licensed under a Creative Commons Attribution 4.0 License»
        # (download.geonames.org/export/dump/readme.txt, проверено 2026-12-17).
        title="GeoNames: города (cities500/1000/5000), страны, русские названия (alternateNamesV2)",
        public_name="GeoNames",
        license="CC BY 4.0",
        terms_url="https://download.geonames.org/export/dump/readme.txt",
        attribution="Ссылка на geonames.org рядом с городами: в поиске, на карте и в «Источниках»",
        allowed_use=(
            "Справочник городов и стран (catalog): поиск городов, слой городов (open-*), "
            "привязка позиций IXP по городу"
        ),
        license_name="CC BY 4.0",
        used_for="Cities and countries: city search, city layer, positions of IXPs by city",
        update_cadence="1mo",
        stale_after=timedelta(days=45),
    ),
    SourceId.IXF: DataSource(
        id=SourceId.IXF,
        license_code="PER-IXP",
        home_url="https://ixpdb.euro-ix.net/en/ixpdb/ixp-member-list/",
        attribution_text="IXP data: IX-F member exports",
        kind="external",
        # Условия у каждой IXP свои, полей лицензии в схеме IX-F нет (03 §6.2): берутся только
        # экспорты из IXF_ALLOWLIST — IXP, чьи условия проверены и утверждены владельцем.
        title="IX-F Member Export JSON 1.0 у IXP из allowlist: LAN-префиксы, участники, площадки",
        public_name="IX-F member exports (allowlisted IXPs)",
        license="Условия каждой IXP (allowlist, 03 §6.2)",
        terms_url="https://docs.ix-f.net/",
        attribution="Атрибуция каждой IXP из allowlist — в слое IXP и в «Источниках»",
        allowed_use=(
            "Слой IXP (ixf-*), IXP в карточке IP, ASN route server'ов для санитизации путей "
            "(D-12) — только для IXP из allowlist"
        ),
        license_name="Per-IXP terms (allowlist)",
        used_for="IXP layer, IXP in the IP card, route-server ASNs for path sanitization",
        update_cadence="24h",
        stale_after=timedelta(days=7),
    ),
    SourceId.OSM_TELECOM: DataSource(
        id=SourceId.OSM_TELECOM,
        license_code="ODbL-1.0",
        home_url="https://www.openstreetmap.org/copyright",
        attribution_text="Data centers: © OpenStreetMap contributors",
        kind="external",
        # Выборка — один глобальный запрос Overpass (OVERPASS_QUERY в ingest), его текст и
        # есть «способ получения выборки» для ODbL (06 §7.1). Публичный overpass-api.de
        # рассчитан на запуск человеком: команду запускает владелец, не воркер (2026-12-17).
        title="OpenStreetMap: telecom=data_center и telecom=cable_landing_station (Overpass)",
        public_name="OpenStreetMap (data centers, cable landing stations)",
        license="ODbL 1.0",
        terms_url="https://www.openstreetmap.org/copyright",
        attribution=(
            "«© OpenStreetMap contributors» в слое ЦОД и в «Источниках»; подпись «OSM, неполно»"
        ),
        allowed_use=(
            "Слой ЦОД и станций высадки (open-osm-*), отдельный класс без слияния с другими "
            "источниками (Collective Database, 06 §7.1)"
        ),
        license_name="ODbL 1.0",
        used_for=(
            "Data centers and cable landing stations layer (incomplete). Extract: one Overpass "
            'query nwr["telecom"~"^(data_center|cable_landing_station)$"]; out center tags;'
        ),
        share_alike=True,
        update_cadence="1mo",
        stale_after=timedelta(days=120),
    ),
    SourceId.NETSCOPE_CABLES: DataSource(
        id=SourceId.NETSCOPE_CABLES,
        license_code="DERIVED",
        home_url="https://github.com/Shera99/NetScope",
        attribution_text="Submarine cables: NetScope",
        kind="derived",
        # Решение владельца 2026-12-20 (17 §4): свой каталог вместо данных TeleGeography.
        title="NetScope: каталог главных подводных кабелей (факты из открытых источников)",
        public_name="NetScope submarine cable catalogue",
        license="Собственная подборка фактов; источники — у каждого кабеля; точки — GeoNames",
        terms_url="https://github.com/Shera99/NetScope/blob/main/docs/architecture/03-data-sources.md",
        attribution="NetScope и GeoNames (координаты точек высадки)",
        allowed_use=(
            "Слой кабелей (cables-*) и карточка кабеля. Линии условны: в расчёте маршрутов и "
            "physical_inferred не участвуют"
        ),
        license_name="NetScope compilation of public facts; landing positions: GeoNames, CC BY 4.0",
        used_for=(
            "Submarine cables layer (major systems only): facts from operators' sites, press "
            "releases and other public pages linked on each cable; lines are schematic"
        ),
        derived_from=(SourceId.GEONAMES, SourceId.NATURAL_EARTH),
    ),
    SourceId.PROTOMAPS_BASEMAP: DataSource(
        id=SourceId.PROTOMAPS_BASEMAP,
        license_code="ODbL-1.0",
        home_url="https://www.openstreetmap.org/copyright",
        attribution_text="Protomaps © OpenStreetMap",
        kind="external",
        title="Protomaps Basemap — ежедневная сборка планеты (схема v4), выборка по zoom",
        public_name="Protomaps Basemap (OpenStreetMap)",
        # Сборки — ODbL Produced Work данных OSM; «© OpenStreetMap» обязательно и видимо,
        # «Protomaps» — просьба проекта. Хотлинк сборок не рекомендован: храним свою копию
        # (docs.protomaps.com/basemaps/downloads, README github.com/protomaps/basemaps,
        # проверено 2026-12-17).
        license="ODbL 1.0, Produced Work данных OpenStreetMap",
        terms_url="https://docs.protomaps.com/basemaps/downloads",
        attribution="«Protomaps © OpenStreetMap» в углу карты всегда, скрыть нельзя (09 §14)",
        allowed_use="Подложка карты (класс base-*): суша, вода, границы; своя копия выборки",
        license_name="ODbL 1.0 (Produced Work)",
        used_for="Basemap tiles: land, water and borders",
        share_alike=True,
    ),
    SourceId.NASA_BLUE_MARBLE: DataSource(
        id=SourceId.NASA_BLUE_MARBLE,
        license_code="NASA-MEDIA",
        home_url="https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/",
        attribution_text="Imagery: NASA Blue Marble",
        kind="external",
        # Решение владельца 2026-12-22 (17 §4): реалистичный глобус.
        title="NASA Blue Marble: Next Generation — снимок Земли, июль 2004, с рельефом дна",
        public_name="NASA Blue Marble: Next Generation (July 2004)",
        # Материалы NASA в США обычно не защищены авторским правом; источник указывается,
        # одобрение NASA не подразумевается (проверено 2026-12-22).
        license="Правила использования материалов NASA: авторским правом в США обычно не защищены",
        terms_url="https://www.nasa.gov/nasa-brand-center/images-and-media/",
        attribution="«Imagery: NASA Blue Marble» в углу карты, пока снимок на карте",
        allowed_use="Фон карты (класс imagery-*); логотип NASA и намёк на одобрение — нельзя",
        license_name="NASA images and media usage guidelines",
        used_for="Satellite image of the Earth behind the map layers (2004 composite)",
    ),
}


@dataclass(frozen=True, slots=True, kw_only=True)
class IxfExport:
    """Экспорт IX-F одной IXP из allowlist (03 §6.2): условия проверены, владелец утвердил.

    Один файл может описывать несколько IXP оператора; ``ixf_ids`` ограничивает, какие из
    них берутся (пусто — все из файла).
    """

    key: str  # короткий ключ: decix, amsix …
    name: str  # оператор, как его называет атрибуция
    url: str  # адрес экспорта — с сайта самой IXP, не из PeeringDB или IXPDB
    terms_url: str  # где проверены условия
    attribution_text: str  # английский текст атрибуции в слое
    home_url: str  # ссылка атрибуции
    ixf_ids: tuple[int, ...] = ()
    checked: str  # дата проверки условий, ISO


# Allowlist IX-F (03 §6.2, D-13 упрощённо): пусто, пока владелец не утвердит список по
# research/ixf-allowlist.md. Без записи здесь экспорт IXP не загружается (fail-closed).
IXF_ALLOWLIST: tuple[IxfExport, ...] = ()


def get_ixf_export(key: str) -> IxfExport:
    """Экспорт из allowlist по ключу.

    Raises:
        ValueError: ключа нет в allowlist.
    """
    for export in IXF_ALLOWLIST:
        if export.key == key:
            return export
    raise ValueError(f"IX-F: экспорта «{key}» нет в allowlist")


_RIS_NAME = re.compile(r"^rrc\d{2}$")
_ROUTEVIEWS_NAME = re.compile(r"^route-views[a-z0-9.\-]*$")


@dataclass(frozen=True, slots=True)
class BgpCollector:
    """Коллектор BGP и расположение его RIB-дампов в архиве."""

    name: str
    source: SourceId
    rib_interval_hours: int

    def rib_slot(self, at: datetime) -> datetime:
        """Последний плановый момент RIB-дампа не позже ``at`` (UTC, кратно интервалу)."""
        at = at.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
        return at - timedelta(hours=at.hour % self.rib_interval_hours)

    def previous_slot(self, slot: datetime) -> datetime:
        """Предыдущий плановый момент RIB-дампа."""
        return slot - timedelta(hours=self.rib_interval_hours)

    def rib_url(self, slot: datetime) -> str:
        """URL RIB-дампа на момент ``slot``."""
        if self.source is SourceId.RIPE_RIS:
            return f"https://data.ris.ripe.net/{self.name}/{slot:%Y.%m}/bview.{slot:%Y%m%d.%H%M}.gz"
        base = "https://archive.routeviews.org"
        if self.name != "route-views2":
            base = f"{base}/{self.name}"
        return f"{base}/bgpdata/{slot:%Y.%m}/RIBS/rib.{slot:%Y%m%d.%H%M}.bz2"


def get_collector(name: str) -> BgpCollector:
    """Возвращает коллектор по имени: ``rrcNN`` — RIS, ``route-views*`` — RouteViews.

    Raises:
        ValueError: имя не похоже ни на коллектор RIS, ни на коллектор RouteViews.
    """
    if _RIS_NAME.fullmatch(name):
        return BgpCollector(name=name, source=SourceId.RIPE_RIS, rib_interval_hours=8)
    if _ROUTEVIEWS_NAME.fullmatch(name):
        return BgpCollector(name=name, source=SourceId.ROUTEVIEWS, rib_interval_hours=2)
    raise ValueError(f"Неизвестный коллектор BGP: {name!r} (ожидается rrcNN или route-views*)")


def archive_version_label(collector: str, file_name: str) -> str:
    """Метка версии набора для файла архива коллектора: ``<коллектор>/<файл>``.

    Один дамп коллектора — одна версия источника RIS или RouteViews (06 §5.2).
    """
    return f"{collector}/{file_name}"


def split_archive_label(label: str) -> tuple[str | None, str]:
    """Разбирает метку ``archive_version_label`` на (коллектор, файл).

    Метка без коллектора (версия набора не из архива) — (None, метка).
    """
    collector, sep, file_name = label.partition("/")
    return (collector, file_name) if sep else (None, label)
