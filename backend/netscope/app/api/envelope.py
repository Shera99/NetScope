"""Конверт успешного ответа ``{data, meta, links}`` (07 §3.1) и идентификатор запроса."""

import secrets
import time
from collections.abc import Iterable
from datetime import datetime

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field

from netscope.sources.public import SOURCES, SourceId

_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def new_request_id() -> str:
    """``req_`` + ULID: 48 бит времени в мс и 80 случайных бит, Crockford base32 (07 §3.2)."""
    value = ((int(time.time() * 1000) & ((1 << 48) - 1)) << 80) | secrets.randbits(80)
    chars = []
    for _ in range(26):
        chars.append(_CROCKFORD[value & 31])
        value >>= 5
    return "req_" + "".join(reversed(chars))


class SourceRef(BaseModel):
    """Источник, вошедший в значения ответа."""

    id: str = Field(description="Идентификатор источника.", examples=["ripe_ris"])
    name: str = Field(description="Название источника.", examples=["RIPE NCC RIS"])
    license_code: str = Field(description="Код лицензии.", examples=["RIPE-NCC-TOS"])
    url: str = Field(description="Страница источника.", examples=["https://www.ripe.net/ris"])


class AttributionRef(BaseModel):
    """Атрибуция, которую клиент обязан показать рядом с данными."""

    source_id: str = Field(description="Идентификатор источника.", examples=["dbip_lite"])
    text: str = Field(
        description="Текст атрибуции (английский).", examples=["IP geolocation: DB-IP"]
    )
    url: str = Field(description="Ссылка атрибуции.", examples=["https://db-ip.com"])


class PageInfo(BaseModel):
    """Страница списка (07 §3.3): общее число не отдаётся."""

    limit: int = Field(description="Размер страницы.", examples=[50])
    has_more: bool = Field(description="Есть ли следующая страница (links.next).", examples=[False])


class Meta(BaseModel):
    """Метаданные ответа: версия данных, политика, свежесть, источники и атрибуция."""

    request_id: str = Field(
        description="Идентификатор запроса (дублируется в X-Request-ID).",
        examples=["req_01JF3Q8Z7M2K9T4VXW6N5B0C1D"],
    )
    dataset_version: int | None = Field(
        description="Выпуск данных (release_id): сравнивать только на равенство.", examples=[12]
    )
    policy_epoch: int = Field(
        description=(
            "Эпоха лицензионной политики; растёт при каждом пересчёте эффективной политики. "
            "Пока механизм пересчёта не включён — 0."
        ),
        examples=[0],
    )
    data_as_of: dict[str, datetime] = Field(
        description="Момент данных по источникам (RFC 3339, UTC).",
        examples=[{"ripe_ris": "2026-12-15T16:00:00Z", "routeviews": "2026-12-15T16:00:00Z"}],
    )
    sources: list[SourceRef] = Field(
        description="Источники, вошедшие в значения этого ответа.",
        examples=[
            [
                {
                    "id": "ripe_ris",
                    "name": "RIPE NCC RIS",
                    "license_code": "RIPE-NCC-TOS",
                    "url": "https://www.ripe.net/ris",
                }
            ]
        ],
    )
    superseded_route_id: str | None = Field(
        default=None,
        description=(
            "Только у GET /v1/routes/{route_id}: прежний идентификатор, если его выпуск данных "
            "уже заменён и маршрут пересчитан на текущем (правило superseded, 07 §11.8)."
        ),
        examples=[None],
    )
    page: PageInfo | None = Field(
        default=None,
        description="Только у списков с курсорной пагинацией (07 §3.3); иначе null.",
    )
    attribution: list[AttributionRef] = Field(
        description="Обязательная атрибуция для показа.",
        examples=[
            [
                {
                    "source_id": "ripe_ris",
                    "text": "Data: RIPE NCC RIS",
                    "url": "https://www.ripe.net/ris",
                }
            ]
        ],
    )


class Links(BaseModel):
    """Ссылки ответа: абсолютные пути без хоста."""

    model_config = ConfigDict(populate_by_name=True)

    self_: str = Field(
        alias="self",
        description="Канонический адрес этого ответа.",
        examples=["/v1/routes?a=AS3356&b=8.8.8.8"],
    )
    next: str | None = Field(
        default=None,
        description="Только у списков: адрес следующей страницы; на последней — null (07 §3.3).",
        examples=[None],
    )


class Envelope[T](BaseModel):
    """Конверт успешного ответа (07 §3.1)."""

    data: T = Field(description="Полезная нагрузка.")
    meta: Meta = Field(description="Метаданные ответа.")
    links: Links = Field(description="Ссылки.")


# Эпоха лицензионной политики (06 §5.4): механизм пересчёта ещё не включён — всегда 0.
POLICY_EPOCH = 0


def build_meta(
    request: Request,
    *,
    release: int | None,
    used: Iterable[SourceId] = (),
    data_as_of: dict[str, datetime] | None = None,
    page: PageInfo | None = None,
    superseded_route_id: str | None = None,
    withheld: frozenset[SourceId] = frozenset(),
) -> Meta:
    """``meta`` ответа: выпуск данных, политика, источники значений и их атрибуция.

    ``used`` — источники, вошедшие в значения ответа; их атрибуцию клиент обязан показать.
    Отозванные наборы (``withheld``) значений не дают — их в ``sources`` и атрибуции нет.
    """
    ordered = sorted(set(used) - withheld)
    return Meta(
        request_id=str(getattr(request.state, "request_id", "")),
        dataset_version=release,
        policy_epoch=POLICY_EPOCH,
        data_as_of=data_as_of or {},
        sources=[
            SourceRef(
                id=s.value,
                name=SOURCES[s].public_name,
                license_code=SOURCES[s].license_code,
                url=SOURCES[s].home_url,
            )
            for s in ordered
        ],
        superseded_route_id=superseded_route_id,
        page=page,
        attribution=[
            AttributionRef(
                source_id=s.value, text=SOURCES[s].attribution_text, url=SOURCES[s].home_url
            )
            for s in ordered
        ],
    )
