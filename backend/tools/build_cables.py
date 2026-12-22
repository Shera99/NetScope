"""Схематичные линии подводных кабелей для каталога NetScope (17 §4, D-13/D-14).

Вход — факты ``netscope/catalog/data/cables.json`` (собраны вручную из открытых источников)
и суша Natural Earth (общественное достояние). Выход — ``cables_geo.json`` рядом: точки
высадки с координатами городов GeoNames и линии кабелей. Оба файла лежат в репозитории,
поэтому загрузка каталога (``netscope ingest cables``) не считает линии и не ходит в сеть.

Линия — не настоящая трасса: кратчайший путь по сетке 0,25° между точками высадки, где суша
стоит дорого (короткие участки — Египет, узкие проливы — всё же проходят). Чтобы кабели
одного направления не сливались в одну линию, цена клеток слегка меняется от кабеля к кабелю.

Запуск (в контейнере backend, нужен загруженный GeoNames):
    uv run --frozen python tools/build_cables.py --land /app/data/ref/land.geojson

Суша — Natural Earth 1:50m Admin 0 Countries (тот же файл, что был подложкой шага 1:
``web/public/basemap/countries.geojson``); его хеш и версия GeoNames пишутся в ``built_from``.
"""

import argparse
import hashlib
import heapq
import itertools
import json
import math
import random
import sys
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import psycopg

from netscope.common.config import get_settings
from netscope.common.db import psycopg_conninfo
from netscope.sources.public import SourceId, published_version_label

DATA = Path(__file__).resolve().parent.parent / "netscope" / "catalog" / "data"
CELL = 0.25
COLS, ROWS = int(360 / CELL), int(180 / CELL)
LAND_COST, COAST_COST, NOISE = 12.0, 1.3, 0.22
TRUNK_COST = 0.4  # участок, где кабель уже проложен
BRANCH_RATIO = 1.25  # линии длиннее кабеля во столько раз — ветви отходят от магистрали
NOISE_CELL = 12.0  # градусов: размер «пятна», в котором цена клеток кабеля одинакова
SIMPLIFY = 0.12  # градусов
MATCH_KM, NEAREST_KM = 60.0, 30.0
EARTH_KM = 6371.0

Point = tuple[float, float]
_STEPS = [(dx, dy) for dx in range(-2, 3) for dy in range(-2, 3) if math.gcd(dx, dy) == 1]


def km(a: Point, b: Point) -> float:
    """Расстояние по большому кругу, км; точки — (lon, lat)."""
    lat1, lat2 = math.radians(a[1]), math.radians(b[1])
    dlon = math.radians(b[0] - a[0])
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_KM * math.asin(min(1.0, math.sqrt(h)))


def land_mask(geojson: Path) -> bytearray:
    """Сетка суши: 1 — центр клетки внутри полигона (построчная заливка, правило чётности)."""
    mask = bytearray(COLS * ROWS)
    doc = json.loads(geojson.read_text(encoding="utf-8"))
    for item in doc["features"]:
        geometry = item["geometry"]
        polygons = (
            [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
        )
        for polygon in polygons:
            _fill(mask, polygon)
    return mask


def _fill(mask: bytearray, rings: list[list[list[float]]]) -> None:
    lats = [p[1] for p in rings[0]]
    low = max(0, int((min(lats) + 90) / CELL) - 1)
    high = min(ROWS - 1, int((max(lats) + 90) / CELL) + 1)
    for row in range(low, high + 1):
        lat = -90 + (row + 0.5) * CELL
        crossings: list[float] = []
        for ring in rings:
            for (x1, y1), (x2, y2) in itertools.pairwise(ring):
                if (y1 > lat) != (y2 > lat):
                    crossings.append(x1 + (lat - y1) * (x2 - x1) / (y2 - y1))
        crossings.sort()
        for left, right in zip(crossings[::2], crossings[1::2], strict=False):
            first = math.ceil((left + 180) / CELL - 0.5)
            for col in range(max(0, first), min(COLS - 1, int((right + 180) / CELL - 0.5)) + 1):
                mask[row * COLS + col] = 1


def coast_costs(mask: bytearray) -> list[float]:
    """Цена клетки: море — 1, вода у берега — чуть дороже, суша — дорого."""
    costs = [LAND_COST if cell else 1.0 for cell in mask]
    for row in range(1, ROWS - 1):
        for col in range(COLS):
            index = row * COLS + col
            if mask[index]:
                continue
            around = (
                mask[(row + dy) * COLS + (col + dx) % COLS]
                for dx in (-1, 0, 1)
                for dy in (-1, 0, 1)
            )
            if any(around):
                costs[index] = COAST_COST
    return costs


def _cell(p: Point) -> tuple[int, int]:
    return int((p[0] + 180) / CELL) % COLS, min(ROWS - 1, max(0, int((p[1] + 90) / CELL)))


def _center(col: int, row: int) -> Point:
    return -180 + (col + 0.5) * CELL, -90 + (row + 0.5) * CELL


Cell = tuple[int, int]


def sea_path(
    costs: list[float],
    noise: dict[Cell, float],
    trunk: set[Cell],
    start: Cell,
    goal: Cell,
) -> list[Cell]:
    """Путь по сетке (A*). Клетки ``trunk`` дешевле: ответвление идёт вдоль магистрали."""
    per = int(NOISE_CELL / CELL)
    floor = TRUNK_COST if trunk else 1.0  # оценка остатка не больше настоящей цены
    best: dict[Cell, float] = {start: 0.0}
    parent: dict[Cell, Cell] = {}
    target = _center(*goal)
    queue = [(floor * km(_center(*start), target), start)]
    done: set[Cell] = set()
    lengths: dict[tuple[int, int, int], float] = {}
    while queue:
        _, node = heapq.heappop(queue)
        if node == goal:
            break
        if node in done:
            continue
        done.add(node)
        col, row = node
        for dx, dy in _STEPS:
            r = row + dy
            if not 0 <= r < ROWS:
                continue
            c = (col + dx) % COLS
            key = (row, abs(dx), dy)
            step = lengths.get(key)
            if step is None:
                x, y = _center(col, row)
                step = lengths[key] = km((x, y), (x + dx * CELL, y + dy * CELL))
            if (c, r) in trunk and node in trunk:
                price = TRUNK_COST
            else:
                price = costs[r * COLS + c]
                if abs(dx) + abs(dy) > 2:  # ход через клетку: не перепрыгивать сушу
                    middle = (row + dy // 2) * COLS + (col + int(dx / 2)) % COLS
                    price = max(price, costs[middle])
                price *= noise[(c // per, r // per)]
            spent = best[node] + step * price
            if spent < best.get((c, r), math.inf):
                best[(c, r)] = spent
                parent[(c, r)] = node
                heapq.heappush(queue, (spent + floor * km(_center(c, r), target), (c, r)))
    cells = [goal]
    while cells[-1] != start:
        cells.append(parent[cells[-1]])
    return cells[::-1]


def new_parts(cells: list[Cell], trunk: set[Cell]) -> list[list[Cell]]:
    """Куски пути вне магистрали; клетка примыкания остаётся на конце куска."""
    parts: list[list[Cell]] = []
    current: list[Cell] = []
    for before, cell in itertools.pairwise(cells):
        if before in trunk and cell in trunk:
            if current:
                parts.append(current)
                current = []
            continue
        current = [*current, cell] if current else [before, cell]
    return [*parts, current] if current else parts


def cable_noise(cable_id: str) -> dict[tuple[int, int], float]:
    """Множитель цены по крупным клеткам: у каждого кабеля свой, но всегда одинаковый."""
    rng = random.Random(cable_id)
    per = int(NOISE_CELL / CELL)
    return {
        (c, r): 1 + NOISE * rng.random()
        for c in range(COLS // per + 1)
        for r in range(ROWS // per + 1)
    }


def unwrap(points: list[Point]) -> list[Point]:
    """Долгота без скачков через 180°: значения могут выйти за [-180, 180]."""
    out = [points[0]]
    for lon, lat in points[1:]:
        out.append((lon - 360 * round((lon - out[-1][0]) / 360), lat))
    return out


def simplify(points: list[Point], tolerance: float) -> list[Point]:
    """Дуглас — Пекер без рекурсии."""
    keep = {0, len(points) - 1}
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        (x1, y1), (x2, y2) = points[first], points[last]
        length = math.hypot(x2 - x1, y2 - y1) or 1e-9
        worst, index = 0.0, -1
        for i in range(first + 1, last):
            x, y = points[i]
            away = abs((x2 - x1) * (y1 - y) - (x1 - x) * (y2 - y1)) / length
            if away > worst:
                worst, index = away, i
        if worst > tolerance:
            keep.add(index)
            stack += [(first, index), (index, last)]
    return [points[i] for i in sorted(keep)]


def smooth(points: list[Point], rounds: int = 3) -> list[Point]:
    """Сглаживание углов (Чайкин); концы остаются на месте."""
    for _ in range(rounds):
        if len(points) < 3:
            return points
        out = [points[0]]
        for (x1, y1), (x2, y2) in itertools.pairwise(points):
            out += [(0.75 * x1 + 0.25 * x2, 0.75 * y1 + 0.25 * y2)]
            out += [(0.25 * x1 + 0.75 * x2, 0.25 * y1 + 0.75 * y2)]
        points = [*out, points[-1]]
    return points


def split_antimeridian(points: list[Point]) -> Iterator[list[Point]]:
    """Режет линию по 180°: куски в [-180, 180], с точками на самом меридиане."""

    def world(lon: float) -> int:
        return math.floor((lon + 180) / 360)

    part, current = [points[0]], world(points[0][0])
    for (x1, y1), (x2, y2) in itertools.pairwise(points):
        while world(x2) != current:
            step = 1 if world(x2) > current else -1
            edge = -180 + 360 * (current + (1 if step > 0 else 0))
            lat = y1 + (edge - x1) * (y2 - y1) / (x2 - x1)
            part.append((edge, lat))
            yield [(x - 360 * current, y) for x, y in part]
            part, current = [(edge, lat)], current + step
        part.append((x2, y2))
    yield [(x - 360 * current, y) for x, y in part]


def locate(conn: psycopg.Connection[Any], landing: dict[str, Any]) -> dict[str, Any] | None:
    """Город GeoNames точки высадки: то же имя не дальше 60 км, иначе ближайший (30 км).

    Ближайший город другого имени — только позиция: подпись остаётся от точки высадки.
    ``approximate`` — посёлка в выгрузке GeoNames нет: стоят его собственные координаты, а не
    соседний город (иначе посёлок одного острова оказался бы на другом).
    """
    row = conn.execute(
        """
        SELECT geonameid, ST_X(geom), ST_Y(geom), same, name FROM (
          SELECT geonameid, geom, name, ST_DistanceSphere(geom,
            ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)) / 1000 AS away,
            lower(%(place)s) IN (lower(name), lower(asciiname)) AS same
          FROM catalog.city WHERE country_code = %(country)s
        ) c
        WHERE (same AND away < %(match)s) OR away < %(nearest)s
        ORDER BY same DESC, away LIMIT 1
        """,
        {**landing, "match": MATCH_KM, "nearest": NEAREST_KM},
    ).fetchone()
    if landing.get("approximate") and (row is None or not row[3]):
        row = (None, landing["lon"], landing["lat"], True, None)
    elif row is None:
        return None
    elif not row[3]:
        print(f"  {landing['place']}: позиция города {row[4]}", file=sys.stderr)
    return {
        "name": landing["place"],
        "country": landing["country"],
        "geonameid": row[0],
        "lon": round(float(row[1]), 4),
        "lat": round(float(row[2]), 4),
    }


def cable_lines(
    costs: list[float], cable_id: str, chains: list[list[Point]], *, share: bool
) -> list[list[Point]]:
    """Линии кабеля; ``share`` — уже проложенный участок повторно не рисуется."""
    noise = cable_noise(cable_id)
    trunk: set[Cell] = set()
    lines: list[list[Point]] = []
    for a, b in (pair for stops in chains for pair in itertools.pairwise(stops)):
        ends = {_cell(a): a, _cell(b): b}
        cells = sea_path(costs, noise, trunk, _cell(a), _cell(b))
        for part in new_parts(cells, trunk):
            # Концы в точках высадки — сам город, остальное — центры клеток.
            points = [
                ends.get(c, _center(*c)) if c in (part[0], part[-1]) else _center(*c) for c in part
            ]
            lines.append(simplify(smooth(simplify(unwrap(points), SIMPLIFY)), 0.01))
        if share:
            trunk.update(cells)
    return lines


def length(lines: list[list[Point]]) -> float:
    """Длина линий, км."""
    return sum(km(a, b) for line in lines for a, b in itertools.pairwise(line))


_costs: list[float] = []  # цены клеток в процессе-исполнителе


def _set_costs(costs: list[float]) -> None:
    global _costs
    _costs = costs


def _shape(cable: dict[str, Any], places: dict[str, dict[str, Any]]) -> tuple[str, dict[str, Any]]:
    """Линии одного кабеля (в отдельном процессе): зависят только от его фактов."""
    chains = [[(places[k]["lon"], places[k]["lat"]) for k in c] for c in cable["chains"]]
    lines = cable_lines(_costs, cable["id"], chains, share=False)
    known = cable["length_km"]
    if known and len(chains) > 1 and length(lines) > BRANCH_RATIO * known:
        lines = cable_lines(_costs, cable["id"], chains, share=True)
    if known and not 0.5 < length(lines) / known < 1.35:
        print(f"{cable['id']}: {length(lines):.0f} км при {known}", file=sys.stderr)
    return cable["id"], {
        "landings": [places[x["key"]] for x in cable["landings"]],
        "lines": [
            [[round(x, 3), round(y, 3)] for x, y in part]
            for line in lines
            for part in split_antimeridian(line)
            if len(part) > 1
        ],
    }


def build(
    conn: psycopg.Connection[Any], costs: list[float], cables: Iterable[dict[str, Any]]
) -> tuple[dict[str, Any], list[str]]:
    """Точки и линии всех кабелей; второе значение — точки, которых нет в GeoNames."""
    missing: list[str] = []
    located: list[tuple[dict[str, Any], dict[str, dict[str, Any]]]] = []
    for cable in cables:
        places: dict[str, dict[str, Any]] = {}
        for landing in cable["landings"]:
            place = locate(conn, landing)
            if place is None:
                missing.append(f"{cable['id']}: {landing['key']}")
            else:
                places[landing["key"]] = place
        if len(places) == len(cable["landings"]):
            located.append((cable, places))
    with ProcessPoolExecutor(initializer=_set_costs, initargs=(costs,)) as pool:
        shapes = pool.map(_shape, *zip(*located, strict=True))
        return dict(shapes), missing


def main() -> None:
    """Считает линии и пишет ``cables_geo.json``; есть точки без города — код 1."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--land", type=Path, required=True, help="GeoJSON суши Natural Earth.")
    args = parser.parse_args()
    raw = (DATA / "cables.json").read_bytes()
    costs = coast_costs(land_mask(args.land))
    with psycopg.connect(psycopg_conninfo(get_settings())) as conn:
        cables, missing = build(conn, costs, json.loads(raw)["cables"])
        geonames = published_version_label(conn, SourceId.GEONAMES.value)
    if missing:
        raise SystemExit("Нет города GeoNames рядом: " + "; ".join(missing))
    built_from = {
        "land": f"{args.land.name} sha256:{hashlib.sha256(args.land.read_bytes()).hexdigest()}",
        "geonames": geonames or "",
    }
    doc = {
        "facts_sha256": hashlib.sha256(raw).hexdigest(),
        "built_from": built_from,
        "cables": cables,
    }
    (DATA / "cables_geo.json").write_text(
        json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
