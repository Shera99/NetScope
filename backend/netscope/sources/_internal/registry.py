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


SourceKind = Literal["external", "derived"]
DatasetStatus = Literal["building", "validating", "published", "retired", "failed"]


@dataclass(frozen=True, slots=True)
class DataSource:
    """Набор данных и условия его использования."""

    id: SourceId
    kind: SourceKind
    title: str
    license: str
    terms_url: str
    attribution: str
    allowed_use: str
    license_code: str = "UNSPECIFIED"  # машинный код лицензии в API (provenance, meta.sources)
    home_url: str = ""  # ссылка атрибуции
    attribution_text: str = ""  # короткая атрибуция на английском (локализует клиент, 07 §3.1)
    public_name: str = ""  # имя источника в API (meta.sources[].name), на английском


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
    ),
    SourceId.ROUTEVIEWS: DataSource(
        id=SourceId.ROUTEVIEWS,
        license_code="CC-BY-4.0",
        home_url="https://www.routeviews.org/",
        attribution_text="This product utilizes data provided by RouteViews",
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
    ),
}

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
