"""Схемы ответа омнипоиска ``GET /v1/search`` (07 §11.1)."""

from typing import Literal

from pydantic import BaseModel, Field

from netscope.app.api.schemas.lineage import SourceSet


class SearchPosition(BaseModel):
    """Координаты: объект, а не массив, чтобы не путать порядок (07 §3.1)."""

    lon: float = Field(description="Долгота.", examples=[37.61556])
    lat: float = Field(description="Широта.", examples=[55.75222])


class SearchResultOut(BaseModel):
    """Найденный объект."""

    type: Literal["asn", "ip", "prefix", "city", "country", "ixp", "org", "facility", "cable"] = (
        Field(description="Тип объекта.", examples=["asn"])
    )
    id: str = Field(description="Идентификатор объекта своего типа.", examples=["6939"])
    label: str = Field(description="Основная подпись.", examples=["AS6939"])
    sublabel: str | None = Field(
        description=(
            "Уточнение: имя AS и страна регистрации, origin префикса; у города — русское "
            "имя и страна; у кабеля — год ввода и главные владельцы."
        ),
        examples=["HURRICANE - Hurricane Electric LLC · US"],
    )
    score: float = Field(description="Близость к запросу, 0–1.", examples=[0.98])
    links: dict[str, str] = Field(
        description="Ссылки на карточку объекта — появятся вместе с карточками (07 §11.3–11.4).",
        examples=[{}],
    )
    pos: SearchPosition | None = Field(
        default=None,
        description=(
            "Координаты объекта на карте — у городов (клиент перемещает к нему карту); у сетей нет."
        ),
        examples=[{"lon": 37.61556, "lat": 55.75222}],
    )
    source_set: SourceSet


class SearchResults(BaseModel):
    """Результаты поиска по типам, в порядке близости."""

    results: list[SearchResultOut] = Field(description="Найденные объекты.")
