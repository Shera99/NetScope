"""Достоверность логического маршрута: таблица правил MVP (08 §10.1–10.3, S6-41).

Порядковая шкала без числового индекса: база уровня наблюдения → флаги маршрута
(MOAS, AS_SET — потолок Medium; возраст данных — ступень вниз) → потолок
репрезентативности → итог = минимум.
"""

from collections.abc import Sequence
from datetime import datetime, timedelta

from netscope.routes._internal.models import (
    BasisItem,
    Confidence,
    Level,
    PathVariant,
    Representativeness,
    SubstitutionLevel,
)

# Возраст RIB-вида, после которого уровень наблюдения снижается на ступень (DATA_AGE).
MAX_DATA_AGE = timedelta(hours=10)

BASE_LEVEL: dict[SubstitutionLevel, Level] = {
    SubstitutionLevel.S0: Level.HIGH,
    SubstitutionLevel.S1: Level.HIGH,
    SubstitutionLevel.S2: Level.MEDIUM,
    SubstitutionLevel.S3: Level.LOW,
    SubstitutionLevel.S4: Level.SPECULATIVE,
}

# Потолок репрезентативности (08 §10.2): у S0 потолка нет.
REPRESENTATIVENESS_CAP: dict[SubstitutionLevel, Level | None] = {
    SubstitutionLevel.S0: None,
    SubstitutionLevel.S1: Level.HIGH,
    SubstitutionLevel.S2: Level.MEDIUM,
    SubstitutionLevel.S3: Level.LOW,
    SubstitutionLevel.S4: Level.SPECULATIVE,
}


def representativeness(level: SubstitutionLevel, source_asn: int) -> Representativeness:
    """Репрезентативность: ``substituted_from`` = AS(A), если путь показан не из неё."""
    return Representativeness(
        level=level,
        substituted_from=None if level is SubstitutionLevel.S0 else source_asn,
        cap=REPRESENTATIVENESS_CAP[level],
    )


def route_confidence(
    level: SubstitutionLevel,
    variants: Sequence[PathVariant],
    dst_prefix_moas: bool,
    data_as_of: datetime | None,
    now: datetime,
    extra_basis: Sequence[BasisItem] = (),
) -> Confidence:
    """Уровень маршрута по таблице правил MVP (``route_confidence_mvp``, 08 §10.3)."""
    basis: list[BasisItem] = []
    obs = BASE_LEVEL[level]
    if dst_prefix_moas:
        obs = min(obs, Level.MEDIUM)
        basis.append(BasisItem("DST_PREFIX_MOAS", "cap"))
    if any(v.as_set_present for v in variants):
        obs = min(obs, Level.MEDIUM)
        basis.append(BasisItem("AS_SET_PRESENT", "cap"))
    if data_as_of is not None and now - data_as_of > MAX_DATA_AGE:
        obs = Level(max(obs - 1, Level.SPECULATIVE))
        basis.append(BasisItem("DATA_AGE", "step_down"))
    basis.extend(extra_basis)
    cap = REPRESENTATIVENESS_CAP[level]
    final = obs if cap is None else min(obs, cap)
    return Confidence(level=final, observation_level=obs, coverage=1.0, basis=tuple(basis))
