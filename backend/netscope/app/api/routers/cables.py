"""Подводные кабели каталога NetScope: ``GET /v1/cables/{cable_id}``.

Линии и точки всех кабелей — в тайлах (слой ``cables``); здесь — карточка одного. Каталог
меняется только загрузкой новой версии, поэтому ETag — по ней.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Path, Request, Response

from netscope.app.api.caching import content_etag, public_get
from netscope.app.api.deps import DbConn, Withheld
from netscope.app.api.envelope import Envelope, Links, build_meta
from netscope.app.api.errors import ApiError, TransportCode, problem_examples
from netscope.app.api.policy import policy_token, require_displayable, source_set
from netscope.app.api.schemas.cables import CableCard, CableLandingOut
from netscope.catalog.public import cable_by_id
from netscope.sources.public import SourceId, data_version

router = APIRouter(prefix="/v1")

CABLE_CDN_MAX_AGE = 300
# Точки высадки — координаты GeoNames: без любого из двух наборов карточки нет.
_SOURCES = frozenset({SourceId.NETSCOPE_CABLES, SourceId.GEONAMES})
_ERRORS = problem_examples(
    (404, TransportCode.NOT_FOUND, "Cable not found"),
    (422, TransportCode.VALIDATION_ERROR, "Invalid request"),
)


@router.get(
    "/cables/{cable_id}",
    tags=["cables"],
    operation_id="cable_get_card",
    summary="Карточка подводного кабеля",
    response_model=Envelope[CableCard],
    response_description="Год ввода, длина, владельцы, точки высадки и страницы-источники.",
    responses={304: {"description": "Не изменилось (If-None-Match совпал с ETag)."}, **_ERRORS},
    openapi_extra={
        "x-netscope-phase": "1a",
        "x-netscope-cost": 1,
        "x-netscope-cache": "public-get",
    },
)
async def get_cable_card(
    request: Request,
    response: Response,
    conn: DbConn,
    withheld: Withheld,
    cable_id: Annotated[
        str,
        Path(
            pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$",
            max_length=64,
            description="Идентификатор кабеля — свойство `id` в тайлах слоя `cables`.",
            examples=["marea"],
        ),
    ],
) -> Any:
    """Карточка кабеля из собственного каталога NetScope: главные системы, факты собраны из
    открытых источников (``references``). Каталог неполный. Линии на карте условны, с
    маршрутами A→B кабели не связываются: какой кабель несёт трафик, по BGP не видно.
    ``404`` — такого кабеля в каталоге нет.
    """
    etag = content_etag(
        await data_version(conn, _SOURCES, release=False), policy_token(withheld), request
    )
    require_displayable(withheld, _SOURCES)
    if (hit := public_get(request, response, etag, CABLE_CDN_MAX_AGE)) is not None:
        return hit
    cable = await cable_by_id(conn, cable_id)
    if cable is None:
        raise ApiError(404, TransportCode.NOT_FOUND, "Cable not found")
    card = CableCard(
        id=cable.cable_id,
        name=cable.name,
        status=cable.status,
        rfs_year=cable.rfs_year,
        length_km=cable.length_km,
        owners=list(cable.owners),
        landings=[
            CableLandingOut(name=x.name, country=x.country_code, lon=x.lon, lat=x.lat)
            for x in cable.landings
        ],
        landings_confirmed=cable.landings_confirmed,
        references=list(cable.source_urls),
        source_set=source_set(_SOURCES),
    )
    return Envelope[CableCard](
        data=card,
        meta=build_meta(request, release=None, used=_SOURCES, withheld=withheld),
        links=Links(self_=request.url.path),
    )
