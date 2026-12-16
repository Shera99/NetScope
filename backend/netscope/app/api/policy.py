"""Лицензионная политика в сериализаторах API: fail-closed по набору данных (D-29).

Политика применяется при каждом чтении (07 §14, 06 §6.1 п. 4): у набора с
приостановленным или отозванным разрешением (``sources.withheld_sources``) значения не
отдаются.

- **Объект целиком из таких наборов** — ``404 NOT_FOUND`` без ``SOURCE_NOT_DISPLAYABLE``,
  чтобы не подтверждать существование (07 §8.2): карточки AS, префикса и IP держатся на
  RIB-виде (RIS и RouteViews вместе), сравнение — на путях и местах конечных точек.
- **Вариант пути**, среди источников которого есть отозванный, из RouteSet убирается; не
  осталось ни одного — элемент ``unavailable`` с ``SOURCE_NOT_DISPLAYABLE``.
- **Поле из такого набора** (имя AS — iptoasn, место — DB-IP, IXP — IX-F) — ``null`` и
  ``<поле>_reason_code = SOURCE_NOT_DISPLAYABLE`` (07 §2 п. 14).
- **Поиск** — результаты отозванного набора не выдаются.

Отозванные наборы входят в ETag (``policy_token``): ответ, закешированный до отзыва, не
подтверждается ``304``. Журнала ``audit_event`` на шаге 1 нет (17 §4).
"""

from typing import Literal

from netscope.app.api.envelope import POLICY_EPOCH
from netscope.app.api.errors import ApiError, TransportCode
from netscope.sources.public import SourceId

NOT_DISPLAYABLE: Literal["SOURCE_NOT_DISPLAYABLE"] = "SOURCE_NOT_DISPLAYABLE"
ROUTING_SOURCES = frozenset({SourceId.RIPE_RIS, SourceId.ROUTEVIEWS})
NO_WITHHELD: frozenset[SourceId] = frozenset()


def reason(
    withheld: frozenset[SourceId], source: SourceId
) -> Literal["SOURCE_NOT_DISPLAYABLE"] | None:
    """``SOURCE_NOT_DISPLAYABLE``, если поле из отозванного набора; иначе ``None``."""
    return NOT_DISPLAYABLE if source in withheld else None


def require_displayable(
    withheld: frozenset[SourceId], sources: set[SourceId] | frozenset[SourceId]
) -> None:
    """Объект держится на отозванном наборе — ``404 NOT_FOUND`` (07 §8.2).

    Raises:
        ApiError: среди ``sources`` есть отозванный набор.
    """
    if withheld & sources:
        raise ApiError(404, TransportCode.NOT_FOUND, "Not found")


def policy_token(withheld: frozenset[SourceId]) -> str:
    """Часть ETag о политике: эпоха и отозванные наборы."""
    return f"{POLICY_EPOCH}:{','.join(sorted(s.value for s in withheld))}"
