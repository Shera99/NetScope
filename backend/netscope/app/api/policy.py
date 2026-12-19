"""Лицензионная политика в сериализаторах API: fail-closed по набору данных (D-29).

Политика применяется при каждом чтении (07 §14, 06 §6.1 п. 4): у набора с
приостановленным или отозванным разрешением (``sources.withheld_sources``) значения не
отдаются.

- **Объект целиком из таких наборов** — ``404 NOT_FOUND`` без ``SOURCE_NOT_DISPLAYABLE``,
  чтобы не подтверждать существование (07 §8.2): карточки AS, префикса и IP держатся на
  RIB-виде (RIS и RouteViews вместе), сравнение — на путях и местах конечных точек.
- **Вариант пути**, среди источников которого есть отозванный, из RouteSet убирается; не
  осталось ни одного — элемент ``unavailable`` с ``SOURCE_NOT_DISPLAYABLE``, без подстановки
  и без того, что о конечных точках известно только из RIB-вида (AS и префикс по LPM).
- **Поле из такого набора** (имя AS — iptoasn, место — DB-IP, IXP — IX-F) — ``null`` и
  ``<поле>_reason_code = SOURCE_NOT_DISPLAYABLE`` (07 §2 п. 14).
- **Поиск** — результаты отозванного набора не выдаются.

Отозванные наборы входят в ETag (``policy_token``): ответ, закешированный до отзыва, не
подтверждается ``304``.

**Аудит (07 §8.1–8.2, шаг 2).** Каждое срабатывание отмечается в сборщике запроса
(``app/api/policy_hits.py``): что сделано (``field_hidden``, ``result_hidden``, ``not_found``,
``variant_hidden``) и из-за каких наборов. После ответа middleware пишет отметки в
``edge.audit_event`` с дедупликацией (``app/api/audit.py``).
"""

from collections.abc import Iterable
from typing import Literal

from netscope.app.api.envelope import POLICY_EPOCH
from netscope.app.api.errors import ApiError, TransportCode
from netscope.app.api.policy_hits import note_withheld
from netscope.sources.public import SourceId

NOT_DISPLAYABLE: Literal["SOURCE_NOT_DISPLAYABLE"] = "SOURCE_NOT_DISPLAYABLE"
NO_WITHHELD: frozenset[SourceId] = frozenset()


def reason(
    withheld: frozenset[SourceId], source: SourceId
) -> Literal["SOURCE_NOT_DISPLAYABLE"] | None:
    """``SOURCE_NOT_DISPLAYABLE``, если поле из отозванного набора; иначе ``None``."""
    if source not in withheld:
        return None
    note_withheld("field_hidden", {source})
    return NOT_DISPLAYABLE


def require_displayable(
    withheld: frozenset[SourceId], sources: set[SourceId] | frozenset[SourceId]
) -> None:
    """Объект держится на отозванном наборе — ``404 NOT_FOUND`` (07 §8.2).

    Raises:
        ApiError: среди ``sources`` есть отозванный набор.
    """
    if blocked := withheld & sources:
        # 07 §8.2: 404 по причине лицензии обязательно пишется в audit.
        note_withheld("not_found", blocked)
        raise ApiError(404, TransportCode.NOT_FOUND, "Not found")


def source_set(sources: Iterable[SourceId]) -> list[str]:
    """Поле ``source_set`` ответа: идентификаторы наборов-предков по алфавиту (07 §8.1)."""
    return sorted({s.value for s in sources})


def sources_of(*source_sets: list[str]) -> set[SourceId]:
    """Наборы из полей ``source_set`` — для ``meta.sources`` и атрибуции (07 §8.3)."""
    return {SourceId(value) for values in source_sets for value in values}


def policy_token(withheld: frozenset[SourceId]) -> str:
    """Часть ETag о политике: эпоха и отозванные наборы."""
    return f"{POLICY_EPOCH}:{','.join(sorted(s.value for s in withheld))}"
