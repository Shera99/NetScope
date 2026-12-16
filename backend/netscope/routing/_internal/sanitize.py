"""Санитизация AS-пути до записи в RIB-вид (08 §5.3, D-12).

Строка AS-пути bgpkit-parser: ASN через пробел, AS_SET — ``{a,b,...}``.
Флаги — биты ``rib_view_v{N}.flags`` по нормативной нумерации 06 §8.4.

Упрощения шага 0 (17 §4):

- **Нераспределённые ASN.** Вместо реестра IANA AS Numbers — граница старшего
  распределённого RIR-диапазона на 2026-12-15 (08 §5.3, ``[V]``). Пропуски внутри
  распределённых диапазонов не ловятся; загрузчик реестра IANA — на шаге 1.
- **Route server'ы IXP** удаляются, только если их ASN переданы в ``rs_asns``: это ASN
  адресов с ``services[].type = ixrouteserver`` в экспортах IX-F allowlist (каталог);
  сборку RIB-вида и топологии ими снабжает ``ingest``.
- **Утечки** (``LEAK_SUSPECT``) требуют transit degree из топологического набора и
  пока не размечаются.
- **Сегменты конфедераций** (``(...)``, ``[...]``) в 08 не описаны. Путь с ними
  отбрасывается — консервативно; на 3 млн строк rrc00 они не встретились.
"""

from dataclasses import dataclass
from enum import IntFlag

# Специальные ASN по реестру IANA (08 §5.3). AS112 не исключается.
SPECIAL_ASN_RANGES: tuple[tuple[int, int], ...] = (
    (0, 0),
    (23456, 23456),  # AS_TRANS
    (64496, 64511),  # документация
    (64512, 65534),  # private use
    (65535, 65535),
    (65536, 65551),  # документация
    (4_200_000_000, 4_294_967_294),  # private use
    (4_294_967_295, 4_294_967_295),
)

# Верх старшего распределённого RIR-диапазона на 2026-12-15 (08 §5.3).
MAX_ALLOCATED_ASN = 404_380


class PathFlag(IntFlag):
    """Биты ``flags`` строки RIB-вида (06 §8.4)."""

    PREPENDING_REMOVED = 1 << 0
    AS_SET_PRESENT = 1 << 1
    RS_REMOVED = 1 << 2
    POISONING_SUSPECT = 1 << 3
    LEAK_SUSPECT = 1 << 4


@dataclass(frozen=True, slots=True)
class SanitizedPath:
    """Путь после санитизации.

    ``asns`` — AS_SEQUENCE с prepending, без route server'ов: такой путь хранится,
    а сравнивается без повторов (``dedup``).
    """

    asns: tuple[int, ...]
    as_set: tuple[int, ...] | None
    flags: PathFlag

    @property
    def origin(self) -> int:
        """Origin AS — последняя AS последовательности (и при наличии AS_SET)."""
        return self.asns[-1]

    @property
    def dedup(self) -> tuple[int, ...]:
        """Путь без подряд идущих повторов (prepending сведён к одному вхождению)."""
        return _dedup_consecutive(self.asns)


def is_special_asn(asn: int) -> bool:
    """ASN из специального реестра IANA (private, документация, AS_TRANS, 0 и т. п.)."""
    return any(lo <= asn <= hi for lo, hi in SPECIAL_ASN_RANGES)


def is_unallocated_asn(asn: int) -> bool:
    """ASN, не распределённый RIR (bogon ASN): специальный или выше старшего диапазона.

    Специальные диапазоны (private, документация, AS_TRANS) тоже не распределены,
    поэтому проверка по AS_SET их ловит: иначе private 32-bit ASN в AS_SET прошёл бы
    в ``int[]`` и переполнил его (выявлено на rrc00 2026-12-15).
    """
    return asn > MAX_ALLOCATED_ASN or is_special_asn(asn)


def sanitize_path(raw: str, rs_asns: frozenset[int] = frozenset()) -> SanitizedPath | None:
    """Санитизирует сырой AS-путь; ``None`` — путь отбрасывается (DISCARD в 08 §5.3)."""
    parsed = _parse(raw)
    if parsed is None:
        return None
    seq, as_set = parsed
    flags = PathFlag(0)
    if as_set:
        flags |= PathFlag.AS_SET_PRESENT

    path = [a for a in seq if a not in rs_asns]
    if len(path) != len(seq):
        flags |= PathFlag.RS_REMOVED
    if not path:
        return None
    if any(is_special_asn(a) for a in path):
        return None
    if any(is_unallocated_asn(a) for a in (*path, *as_set)):
        return None

    dedup = _dedup_consecutive(path)
    if len(dedup) != len(path):
        flags |= PathFlag.PREPENDING_REMOVED
    if len(set(dedup)) != len(dedup):  # повтор ASN не подряд
        flags |= PathFlag.POISONING_SUSPECT
    return SanitizedPath(asns=tuple(path), as_set=tuple(as_set) or None, flags=flags)


def _parse(raw: str) -> tuple[list[int], list[int]] | None:
    """Разбирает строку пути на AS_SEQUENCE и члены AS_SET; ``None`` — некорректный путь."""
    seq: list[int] = []
    as_set: list[int] = []
    try:
        for token in raw.split():
            if token[0] == "{":
                members = token.strip("{}")
                if not members:
                    return None
                as_set.extend(int(m) for m in members.split(","))
            elif token[0] in "([":
                return None
            else:
                seq.append(int(token))
    except ValueError:
        return None
    return (seq, as_set) if seq else None


def _dedup_consecutive(asns: tuple[int, ...] | list[int]) -> tuple[int, ...]:
    """Убирает подряд идущие повторы ASN."""
    out: list[int] = []
    for a in asns:
        if not out or out[-1] != a:
            out.append(a)
    return tuple(out)
