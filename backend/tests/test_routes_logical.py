"""Логический путь A→B: конечные точки, лестница S0–S4, достоверность (08 §6, §7, §10)."""

import asyncio
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta

import pytest

from netscope.routes.public import (
    EndpointError,
    Level,
    RouteResult,
    SubstitutionLevel,
    classify,
    common_tail,
    logical_route,
)
from netscope.routing.public import AsInfo, PathFlag, PathLookup, PeerPath

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
PFX_B = "8.8.8.0/24"


def _peer(
    peer_asn: int, path: str, prefix: str = PFX_B, as_set: tuple[int, ...] | None = None
) -> PeerPath:
    return PeerPath(
        collector="rrc00",
        peer_asn=peer_asn,
        peer_ip=f"10.0.0.{peer_asn % 250}",
        afi=4,
        prefix=prefix,
        asns=tuple(int(a) for a in path.split()),
        as_set=as_set,
        flags=PathFlag(0),
        originated_at=None,
    )


ROWS_B = (
    _peer(3356, "3356 15169"),
    _peer(6939, "6939 1299 15169"),
    _peer(174, "174 3356 3356 15169"),
    _peer(2914, "2914 15169"),
)


class FakeRib:
    """Подменная закреплённая версия RIB-вида."""

    dataset_version_id = 1
    release_id: int | None = 7
    seconds_db = 0.0
    dump_times: dict[str, datetime] = {}  # noqa: RUF012 — подменный класс

    def __init__(
        self,
        rows_b: tuple[PeerPath, ...] = ROWS_B,
        edges: dict[int, dict[int, int]] | None = None,
        transit: set[int] | None = None,
        data_as_of: datetime = NOW - timedelta(hours=1),
        extra: dict[str, PathLookup] | None = None,
        registry: dict[int, AsInfo] | None = None,
    ) -> None:
        self.data_as_of: datetime | None = data_as_of
        self._lookups = {"8.8.8.8": PathLookup("8.8.8.8", 1, 1, (PFX_B,), rows_b, 0.0)}
        self._lookups.update(extra or {})
        self._edges = edges or {}
        self._transit = transit or set()
        self._registry = registry or {}

    async def paths_to(self, target: str) -> PathLookup:
        return self._lookups.get(target, PathLookup(target, 1, 1, (), (), 0.0))

    async def upstream_candidates(self, asn: int) -> dict[int, int]:
        return self._edges.get(asn, {})

    async def is_observed_transit(self, asn: int) -> bool:
        return asn in self._transit

    async def as_registry(self, asns: Iterable[int]) -> dict[int, AsInfo]:
        return {a: self._registry[a] for a in asns if a in self._registry}


class FakeGeo:
    """Подменное гео по IP: страна по словарю."""

    def __init__(self, countries: dict[str, str] | None = None) -> None:
        self._countries = countries or {}

    async def countries(self, ips: Iterable[str]) -> dict[str, str | None]:
        return {ip: self._countries.get(ip) for ip in ips}

    async def locate(self, ip: str) -> tuple[float, float, str | None, str | None] | None:
        return (52.37, 4.9, "Amsterdam", "NL") if ip in self._countries else None


def _route(
    rib: "FakeRib", source: str, destination: str, now: datetime, geo: FakeGeo | None = None
) -> RouteResult:
    # Домен асинхронный (порты читают БД), сам расчёт — без ввода-вывода: тесты синхронные.
    return asyncio.run(logical_route(rib, geo or FakeGeo(), source, destination, now))


def test_s0_when_a_is_a_session_as() -> None:
    """AS(A) — peer набора путей: её собственный путь, High, без потолка."""
    r = _route(FakeRib(), "AS3356", "8.8.8.8", NOW)
    assert r.status == "ready"
    assert r.substitution is not None and r.substitution.level is SubstitutionLevel.S0
    assert [v.as_chain for v in r.variants] == [(3356, 15169)]
    assert r.confidence is not None and r.confidence.level is Level.HIGH
    assert r.representativeness is not None and r.representativeness.cap is None


def test_s1_suffix_from_transit_position() -> None:
    """AS(A) стоит транзитом в наблюдаемом пути — показывается суффикс от неё."""
    r = _route(FakeRib(), "AS1299", "8.8.8.8", NOW)
    assert r.substitution is not None and r.substitution.level is SubstitutionLevel.S1
    assert r.substitution.via_asns == (6939,)
    assert [v.as_chain for v in r.variants] == [(1299, 15169)]
    assert r.confidence is not None and r.confidence.level is Level.HIGH


def test_s1_several_suffixes_mark_regional_policy() -> None:
    """Разные суффиксы от AS(A) — оговорка о региональной политике."""
    rows = (*ROWS_B, _peer(7018, "7018 1299 2914 15169"))
    r = _route(FakeRib(rows_b=rows), "AS1299", "8.8.8.8", NOW)
    assert len(r.variants) == 2
    assert r.confidence is not None
    assert "CAVEAT_REGIONAL_POLICY" in {b.code for b in r.confidence.basis}


def test_s2_stub_uses_upstream_candidate_path() -> None:
    """Наблюдаемый stub: путь upstream-кандидата и присоединение A→U, Medium."""
    rib = FakeRib(edges={200000: {2914: 10, 9999: 3}})
    r = _route(rib, "AS200000", "8.8.8.8", NOW)
    assert r.substitution is not None and r.substitution.level is SubstitutionLevel.S2
    assert r.substitution.via_asns == (2914,)  # у AS9999 пути к B нет
    assert [(v.attachment, v.as_chain) for v in r.variants] == [((200000, 2914), (2914, 15169))]
    assert r.confidence is not None and r.confidence.level is Level.MEDIUM


def test_transit_as_without_paths_falls_to_common_tail() -> None:
    """Транзитная AS без путей к B: S2 неприменим, S4 — общий хвост, Speculative."""
    r = _route(FakeRib(transit={7018}), "AS7018", "8.8.8.8", NOW)
    assert r.substitution is not None and r.substitution.level is SubstitutionLevel.S4
    assert [(v.as_chain, v.support) for v in r.variants] == [((3356, 15169), 2)]
    assert r.confidence is not None and r.confidence.level is Level.SPECULATIVE
    # Происхождение хвоста — сессии, чьи пути к B на нём заканчиваются.
    assert len(r.variants[0].peers) == 2


def test_same_as_endpoints() -> None:
    """A и B в одной AS: межсетевого пути нет, оговорка CAVEAT_SAME_AS_ENDPOINTS."""
    r = _route(FakeRib(), "AS15169", "8.8.8.8", NOW)
    assert r.status == "ready"
    assert [v.as_chain for v in r.variants] == [(15169,)]
    assert r.confidence is not None
    assert "CAVEAT_SAME_AS_ENDPOINTS" in {b.code for b in r.confidence.basis}


def test_source_ip_resolved_by_lpm() -> None:
    """Точка A — IP: AS(A) — origin покрывающего префикса."""
    extra = {
        "9.9.9.9": PathLookup(
            "9.9.9.9", 1, 1, ("9.9.9.0/24",), (_peer(3356, "3356 19281", "9.9.9.0/24"),), 0.0
        )
    }
    r = _route(FakeRib(extra=extra, transit={19281}), "9.9.9.9", "8.8.8.8", NOW)
    assert r.source is not None
    assert (r.source.effective, r.source.resolution_method) == ("AS19281", "lpm")


def test_source_moas_is_ambiguous() -> None:
    """У префикса A несколько origin AS — ENDPOINT_AMBIGUOUS."""
    rows = (_peer(3356, "3356 64500", "9.9.9.0/24"), _peer(174, "174 19281", "9.9.9.0/24"))
    extra = {"9.9.9.9": PathLookup("9.9.9.9", 1, 1, ("9.9.9.0/24",), rows, 0.0)}
    r = _route(FakeRib(extra=extra), "9.9.9.9", "8.8.8.8", NOW)
    assert (r.status, r.reason_code) == ("unavailable", "ENDPOINT_AMBIGUOUS")


@pytest.mark.parametrize(
    ("source", "destination", "code"),
    [
        ("AS3356", "203.0.113.1", "TARGET_NOT_IN_RIB"),
        ("203.0.113.1", "8.8.8.8", "TARGET_NOT_IN_RIB"),
        ("Moscow", "8.8.8.8", "ENDPOINT_NEEDS_NETWORK_CHOICE"),
        ("AS3356", "AS15169", "VALIDATION_ERROR"),
        ("example.com", "8.8.8.8", "VALIDATION_ERROR"),
    ],
)
def test_unavailable_reasons(source: str, destination: str, code: str) -> None:
    """Причины недоступности — коды каталога 07."""
    r = _route(FakeRib(), source, destination, NOW)
    assert (r.status, r.reason_code) == ("unavailable", code)


def test_moas_at_destination_caps_medium() -> None:
    """MOAS у pfx(B) — потолок Medium (DST_PREFIX_MOAS)."""
    rows = (*ROWS_B, _peer(7018, "7018 64501"))
    r = _route(FakeRib(rows_b=rows), "AS3356", "8.8.8.8", NOW)
    assert r.confidence is not None
    assert r.confidence.level is Level.MEDIUM
    assert ("DST_PREFIX_MOAS", "cap") in {(b.code, b.effect) for b in r.confidence.basis}


def test_stale_data_steps_down() -> None:
    """RIB-вид старше 10 ч — уровень наблюдения на ступень ниже (DATA_AGE)."""
    r = _route(FakeRib(data_as_of=NOW - timedelta(hours=11)), "AS3356", "8.8.8.8", NOW)
    assert r.confidence is not None
    assert (r.confidence.observation_level, r.confidence.level) == (Level.MEDIUM, Level.MEDIUM)
    assert ("DATA_AGE", "step_down") in {(b.code, b.effect) for b in r.confidence.basis}


def test_as_set_in_path_caps_medium() -> None:
    """AS_SET в показанном пути — потолок Medium."""
    rows = (_peer(3356, "3356 15169", as_set=(64512,)), *ROWS_B[1:])
    r = _route(FakeRib(rows_b=rows), "AS3356", "8.8.8.8", NOW)
    assert r.confidence is not None and r.confidence.level is Level.MEDIUM


def test_common_tail_algorithm() -> None:
    """Самый длинный суффикс, общий для ≥ θ путей; пусто — общего нет."""
    chains = [(1, 2, 9), (3, 2, 9), (4, 5, 9), (6, 9)]
    assert common_tail(chains, 0.5) == ((2, 9), 2)
    assert common_tail([], 0.5) == ((), 0)


@pytest.mark.parametrize(
    ("raw", "kind"),
    [
        ("AS15169", "asn"),
        ("15169", "asn"),
        ("8.8.8.8", "ip"),
        ("8.8.8.1/24", "prefix"),
        ("2001:db8::1", "ip"),
        ("dns.google", "hostname"),
        ("Moscow", "place"),
    ],
)
def test_classify(raw: str, kind: str) -> None:
    """Тип ввода конечной точки (08 §6.2)."""
    assert classify(raw).kind == kind


@pytest.mark.parametrize("raw", ["AS0", "AS4294967296", "  "])
def test_classify_rejects_invalid(raw: str) -> None:
    """ASN вне диапазона и пустой ввод — VALIDATION_ERROR."""
    with pytest.raises(EndpointError) as exc:
        classify(raw)
    assert exc.value.code == "VALIDATION_ERROR"


def test_s3_peers_from_same_country() -> None:
    """Транзитная AS без путей к B: пути сессий той же страны (по гео IP сессии), Low."""
    # IP сессий в подменных данных — 10.0.0.<ASN % 250>: 6939 → .189, 2914 → .164.
    geo = FakeGeo({"10.0.0.106": "DE", "10.0.0.174": "DE", "10.0.0.189": "US", "10.0.0.164": "US"})
    rib = FakeRib(transit={7018}, registry={7018: AsInfo("ATT-INTERNET4", "US")})
    r = _route(rib, "AS7018", "8.8.8.8", NOW, geo)
    assert r.substitution is not None and r.substitution.level is SubstitutionLevel.S3
    assert set(r.substitution.via_asns) == {6939, 2914}  # сессии с IP в США
    assert r.substitution.banner and "(US)" in r.substitution.banner
    assert r.confidence is not None and r.confidence.level is Level.LOW
    assert len(r.variants) <= 3


def test_s3_uses_ip_country_of_source_address() -> None:
    """Точка A задана адресом: страна — гео этого адреса, а не регистрация AS."""
    extra = {
        "9.9.9.9": PathLookup(
            "9.9.9.9", 1, 1, ("9.9.9.0/24",), (_peer(3356, "3356 19281", "9.9.9.0/24"),), 0.0
        )
    }
    geo = FakeGeo({"9.9.9.9": "DE", "10.0.0.174": "DE"})
    rib = FakeRib(extra=extra, transit={19281}, registry={19281: AsInfo("QUAD9", "US")})
    r = _route(rib, "9.9.9.9", "8.8.8.8", NOW, geo)
    assert r.substitution is not None and r.substitution.level is SubstitutionLevel.S3
    assert r.substitution.via_asns == (174,)


def test_no_country_falls_to_common_tail() -> None:
    """Страна A неизвестна — S3 пропускается, остаётся S4."""
    r = _route(FakeRib(transit={7018}), "AS7018", "8.8.8.8", NOW)
    assert r.substitution is not None and r.substitution.level is SubstitutionLevel.S4


def test_route_carries_as_names() -> None:
    """Имена AS из реестра приходят вместе с маршрутом."""
    rib = FakeRib(registry={3356: AsInfo("LEVEL3", "US"), 15169: AsInfo("GOOGLE", None)})
    r = _route(rib, "AS3356", "8.8.8.8", NOW)
    assert r.as_names == {3356: "LEVEL3", 15169: "GOOGLE"}
    # страна регистрации — только где она известна
    assert r.as_countries == {3356: "US"}


def test_regional_policy_caveat_on_every_level_but_s1_single_suffix() -> None:
    """08 §3.5: региональная политика — на любом уровне; у S1 — только при разных суффиксах."""
    s0 = _route(FakeRib(rows_b=ROWS_B), "AS6939", "8.8.8.8", NOW)
    s1 = _route(FakeRib(rows_b=ROWS_B), "AS1299", "8.8.8.8", NOW)
    assert s0.confidence is not None and s1.confidence is not None
    assert "CAVEAT_REGIONAL_POLICY" in {b.code for b in s0.confidence.basis}
    assert "CAVEAT_REGIONAL_POLICY" not in {b.code for b in s1.confidence.basis}
