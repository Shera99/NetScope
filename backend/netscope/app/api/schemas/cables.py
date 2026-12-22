"""Wire-схемы подводного кабеля (``GET /v1/cables/{cable_id}``)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from netscope.app.api.schemas.lineage import SourceSet


class CableLandingOut(BaseModel):
    """Точка высадки: населённый пункт, а не здание станции."""

    name: str = Field(description="Населённый пункт.", examples=["Sopelana"])
    country: str = Field(description="Страна, ISO 3166-1 alpha-2.", examples=["ES"])
    lon: float = Field(
        description=(
            "Долгота: город GeoNames с этим именем или ближайший к нему (до 30 км); посёлка "
            "нет в GeoNames — приблизительная, по открытым источникам."
        ),
        examples=[-2.98],
    )
    lat: float = Field(description="Широта (как у `lon`).", examples=[43.38])


class CableCard(BaseModel):
    """Карточка подводного кабеля из каталога NetScope."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "id": "marea",
                    "name": "MAREA",
                    "status": "active",
                    "rfs_year": 2018,
                    "length_km": 6600,
                    "owners": ["Meta", "Microsoft", "Telxius"],
                    "landings": [
                        {"name": "Virginia Beach", "country": "US", "lon": -75.98, "lat": 36.85},
                        {"name": "Sopelana", "country": "ES", "lon": -2.98, "lat": 43.38},
                    ],
                    "landings_confirmed": True,
                    "geometry_kind": "schematic",
                    "references": ["https://example.org/marea"],
                    "source_set": ["geonames", "netscope_cables"],
                }
            ]
        }
    )

    id: str = Field(description="Идентификатор кабеля (латиница).", examples=["marea"])
    name: str = Field(description="Название кабеля.", examples=["MAREA"])
    status: Literal["active", "planned"] = Field(
        description="`active` — в работе, `planned` — строится.", examples=["active"]
    )
    rfs_year: int | None = Field(
        description="Год ввода в работу (у `planned` — объявленный); null — не подтверждён.",
        examples=[2018],
    )
    length_km: int | None = Field(
        description="Длина системы по открытым источникам, км; null — не подтверждена.",
        examples=[6600],
    )
    owners: list[str] = Field(
        description="Владельцы; у больших консорциумов — главные.",
        examples=[["Meta", "Microsoft", "Telxius"]],
    )
    landings: list[CableLandingOut] = Field(description="Точки высадки.")
    landings_confirmed: bool = Field(
        description=(
            "`false` — часть городов в `landings` источники не подтверждают: известна только "
            "страна или сведения косвенные."
        ),
        examples=[True],
    )
    geometry_kind: Literal["schematic"] = Field(
        default="schematic",
        description="Линия на карте условна: соединяет точки высадки по морю, это не трасса.",
        examples=["schematic"],
    )
    references: list[str] = Field(
        description="Открытые страницы, по которым проверены факты.",
        examples=[["https://example.org/marea"]],
    )
    source_set: SourceSet
