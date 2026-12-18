"""Модель логического маршрута — подмножество конверта ``PathObservation`` (08 §3, D-10).

Поля и коды — из нормативных перечней 08 §3.5; wire-форму API зафиксирует шаг 1 (07).
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum, StrEnum
from typing import Literal

from netscope.sources.public import SourceId


class Level(IntEnum):
    """Порядковая шкала достоверности MVP (08 §10, S6-41): не вероятность."""

    SPECULATIVE = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3

    @property
    def label(self) -> str:
        """Имя уровня в API: ``high``, ``medium``, ``low``, ``speculative``."""
        return self.name.lower()


class SubstitutionLevel(StrEnum):
    """Уровень подстановки точки наблюдения для логического пути (08 §7.1)."""

    S0 = "S0"
    S1 = "S1"
    S2 = "S2"
    S3 = "S3"
    S4 = "S4"


# Метод ``vantage_point.method`` для каждого уровня (08 §3.5).
METHOD: dict[SubstitutionLevel, str] = {
    SubstitutionLevel.S0: "BGP_SELF",
    SubstitutionLevel.S1: "OBSERVED_SUFFIX",
    SubstitutionLevel.S2: "NEIGHBOR_VIEW",
    SubstitutionLevel.S3: "NEAREST_PEER",
    SubstitutionLevel.S4: "COMMON_TAIL",
}

Effect = Literal["info", "cap", "step_down", "element_low", "exclude_from_alignment"]


@dataclass(frozen=True, slots=True)
class GeoPoint:
    """Позиция конечной точки по geo-IP (DB-IP Lite, город): «по geo-IP, не проверено»."""

    lat: float
    lon: float
    city: str | None
    country_code: str | None


@dataclass(frozen=True, slots=True)
class Endpoint:
    """Конечная точка: ``requested`` как есть, во что разрешена и как (08 §6.1)."""

    requested: str
    effective: str
    resolution_method: str
    asn: int | None = None
    address: str | None = None  # IP точки (или адрес сети префикса) — для гео, не для карты


@dataclass(frozen=True, slots=True)
class BasisItem:
    """Основание уровня достоверности: код и эффект (08 §3.5)."""

    code: str
    effect: Effect


@dataclass(frozen=True, slots=True)
class Confidence:
    """Достоверность маршрута по таблице правил MVP (08 §10.1)."""

    level: Level
    observation_level: Level
    coverage: float
    basis: tuple[BasisItem, ...]
    weakest: None = None  # у логического пути элементных флагов в MVP нет


@dataclass(frozen=True, slots=True)
class Representativeness:
    """Насколько показанный путь представляет путь из A (08 §10.2)."""

    level: SubstitutionLevel
    substituted_from: int | None
    cap: Level | None


@dataclass(frozen=True, slots=True)
class Substitution:
    """Подстановка точки наблюдения: уровень, метод, откуда и через кого (08 §6.1)."""

    level: SubstitutionLevel
    method: str
    from_asn: int
    via_asns: tuple[int, ...]
    banner: str | None = None


@dataclass(frozen=True, slots=True)
class PathVariant:
    """Один из показанных путей: цепочка AS (``as_chain_dedup``) и кто её наблюдал."""

    as_chain: tuple[int, ...]
    prefix: str
    support: int
    vantages: tuple[str, ...]
    attachment: tuple[int, int] | None = None  # S2: сегмент A→U — присоединение, не наблюдение
    as_set_present: bool = False
    poisoning_suspect: bool = False
    prepending_removed: bool = False
    peers: tuple[tuple[str, int], ...] = ()  # (коллектор, ASN сессии), видевшие этот путь
    # Справочники, по которым путь выбран (S3: страна A и сессий) — тоже предки значения.
    selected_by: frozenset[SourceId] = frozenset()


@dataclass(frozen=True, slots=True)
class RouteResult:
    """Логический маршрут A→B (``kind = logical_observed``) или причина недоступности."""

    status: Literal["ready", "unavailable"]
    source: Endpoint | None
    destination: Endpoint | None
    dataset_version_id: int
    data_as_of: datetime | None
    reason_code: str | None = None
    message: str | None = None
    substitution: Substitution | None = None
    variants: tuple[PathVariant, ...] = ()
    confidence: Confidence | None = None
    representativeness: Representativeness | None = None
    seconds_db: float = 0.0
    kind: str = "logical_observed"
    as_names: dict[int, str] = field(default_factory=dict)  # имена AS из реестра (iptoasn)
    # страна регистрации AS (iptoasn): справочно, не место прохождения трафика
    as_countries: dict[int, str] = field(default_factory=dict)
    release_id: int | None = None  # выпуск данных data_release = meta.dataset_version в API
    dump_times: dict[str, datetime] = field(default_factory=dict)  # время дампа по коллекторам
    # версии справочников в работе (iptoasn, DB-IP) — для provenance; дампы — из dump_times
    reference_versions: dict[SourceId, str] = field(default_factory=dict)
    destination_origin: int | None = None  # origin AS pfx(B), если он один (без MOAS)
    candidates: tuple[int, ...] = ()  # варианты AS при ENDPOINT_AMBIGUOUS
    source_position: GeoPoint | None = None  # позиция точки A по DB-IP (только для IP)
    destination_position: GeoPoint | None = None  # позиция точки B по DB-IP (только для IP)
