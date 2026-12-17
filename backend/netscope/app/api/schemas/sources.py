"""Схемы ответа «Источники и атрибуция» (07 §11.14).

Источник со статусом ``not_displayed`` (display_scope none/internal, R2-6) отдаётся без
деталей: все поля, кроме ``id`` и ``status``, — null или пустые.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.config import JsonDict

SourceStatusOut = Literal["active", "degraded", "revoked", "not_displayed"]


class LicenseOut(BaseModel):
    """Лицензия или условия использования источника."""

    code: str = Field(description="Машинный код лицензии.", examples=["CC-BY-4.0"])
    name: str = Field(
        description="Название лицензии или условий (английский).", examples=["CC BY 4.0"]
    )
    url: str = Field(
        description="Текст лицензии или условий источника.",
        examples=["https://www.routeviews.org/routeviews/index.php/licenses/"],
    )
    share_alike: bool = Field(
        description="Требует ли лицензия распространять производные на тех же условиях.",
        examples=[False],
    )
    cite_required: bool = Field(
        description="Обязательна ли атрибуция рядом с данными источника.", examples=[True]
    )


class SourceAttributionOut(BaseModel):
    """Атрибуция источника: текст со ссылкой, не HTML (07 §8.3)."""

    text: str = Field(
        description="Текст атрибуции (английский).",
        examples=["This product utilizes data provided by RouteViews"],
    )
    url: str = Field(description="Ссылка атрибуции.", examples=["https://www.routeviews.org/"])
    notice: str | None = Field(
        default=None,
        description=(
            "Обязательное описание источника дословно с его страницы условий (RIS, RouteViews); "
            "абзацы и пункты — через перевод строки. null — не требуется."
        ),
        examples=["With contributions from network operators and volunteers all over the world, …"],
    )
    logo_url: str | None = Field(
        default=None,
        description=(
            "Логотип, который требуют условия источника (путь статики приложения). null — "
            "логотипа нет или его использование ещё не согласовано."
        ),
        examples=["/logos/routeviews.svg"],
    )


_EXAMPLE: JsonDict = {
    "id": "routeviews",
    "status": "active",
    "name": "University of Oregon RouteViews",
    "kind": "external",
    "used_for": "AS paths (RIB view) and AS adjacency from RouteViews collectors",
    "dataset_version": "rib.20261215.1600.bz2",
    "data_as_of": "2026-12-15T16:00:00Z",
    "update_cadence": "8h",
    "collectors": ["route-views2", "route-views6"],
    "derived_from": [],
    "license": {
        "code": "CC-BY-4.0",
        "name": "CC BY 4.0",
        "url": "https://www.routeviews.org/routeviews/index.php/licenses/",
        "share_alike": False,
        "cite_required": True,
    },
    "attribution": {
        "text": "This product utilizes data provided by RouteViews",
        "url": "https://www.routeviews.org/",
    },
}


class SourceInfo(BaseModel):
    """Источник данных: лицензия, атрибуция, версия в работе и свежесть."""

    model_config = ConfigDict(json_schema_extra={"examples": [_EXAMPLE]})

    id: str = Field(description="Идентификатор источника.", examples=["routeviews"])
    status: SourceStatusOut = Field(
        description=(
            "`active` — данные свежие; `degraded` — старше порога свежести источника или "
            "ещё не загружены; `revoked` — разрешение приостановлено или отозвано; "
            "`not_displayed` — источник не публикуется, детали не отдаются."
        ),
        examples=["active"],
    )
    name: str | None = Field(
        description="Название источника (английский).",
        examples=["University of Oregon RouteViews"],
    )
    kind: Literal["external", "derived"] | None = Field(
        description="`external` — внешний набор; `derived` — производный набор NetScope.",
        examples=["external"],
    )
    used_for: str | None = Field(
        description="Для чего NetScope использует набор (английский).",
        examples=["AS paths (RIB view) and AS adjacency from RouteViews collectors"],
    )
    dataset_version: str | None = Field(
        description=(
            "Версия набора в работе. У дампов коллекторов — файл самого старого дампа "
            "текущего выпуска данных; null — версии ещё нет или набор статичен."
        ),
        examples=["rib.20261215.1600.bz2"],
    )
    data_as_of: datetime | None = Field(
        description=(
            "Момент данных этой версии (RFC 3339, UTC). У производного набора — самый "
            "старый из его входов."
        ),
        examples=["2026-12-15T16:00:00Z"],
    )
    update_cadence: str | None = Field(
        description=(
            "Как часто NetScope обновляет набор: `<число><единица>`, единица — `h` (часы) "
            "или `mo` (месяцы); null — набор статичен."
        ),
        examples=["8h"],
    )
    collectors: list[str] = Field(
        description="Коллекторы BGP, чьи дампы входят в текущий выпуск данных.",
        examples=[["route-views2", "route-views6"]],
    )
    derived_from: list[str] = Field(
        description="Источники, из которых собран производный набор.",
        examples=[["ripe_ris", "routeviews"]],
    )
    license: LicenseOut | None = Field(description="Лицензия или условия использования.")
    attribution: SourceAttributionOut | None = Field(
        description="Атрибуция, которую клиент показывает рядом с данными источника."
    )
