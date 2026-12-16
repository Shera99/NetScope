"""Замеры шага 0.5: скорость логического пути A→B и охват уровней S0–S2.

Выборка — прокси метрики SP-03 (08 §7.5): случайные origin AS текущей версии
RIB-вида × популярные назначения. Настоящая выборка (eyeball-AS × популярные
назначения из SP-10) — позже; origin-AS выборки в основном stub'ы, как и eyeball-сети.

Все пары считаются на одной закреплённой версии и в одном async-соединении psycopg —
тем же кодом, что и запросы API из пула (ADF R5). Время БД — сумма запросов к RIB-виду
(``RibReader.seconds_db``).

Запуск (в контейнере backend):
    uv run --frozen python tools/bench_routes.py --pairs 300 --out /app/data/bench.json
"""

import argparse
import asyncio
import json
import random
import statistics
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from netscope.common.config import get_settings
from netscope.common.db import connect, fetch_all
from netscope.geo.public import GeoReader
from netscope.routes.public import logical_route
from netscope.routing.public import pin_rib

# Популярные назначения: публичные DNS, крупные CDN и сервисы (IPv4 и IPv6).
DESTINATIONS = [
    "8.8.8.8",  # Google DNS
    "1.1.1.1",  # Cloudflare DNS
    "9.9.9.9",  # Quad9
    "13.107.42.14",  # Microsoft
    "157.240.1.35",  # Meta
    "151.101.1.140",  # Fastly
    "23.15.4.1",  # Akamai
    "52.95.110.1",  # Amazon
    "87.250.250.242",  # Яндекс
    "208.80.154.224",  # Wikimedia
    "2001:4860:4860::8888",  # Google DNS IPv6
    "2606:4700:4700::1111",  # Cloudflare DNS IPv6
]


def _percentile(values: list[float], q: float) -> float:
    """Перцентиль q ∈ [0, 1] (метод nearest-rank)."""
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, round(q * len(ordered) + 0.5) - 1))
    return ordered[index]


def main() -> None:
    """Считает пары, печатает сводку и пишет её в JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=300, help="Сколько origin AS взять для A.")
    parser.add_argument("--seed", type=int, default=1, help="Зерно выборки — воспроизводимость.")
    parser.add_argument("--out", type=Path, default=None, help="Куда записать JSON со сводкой.")
    asyncio.run(_run(parser.parse_args()))


async def _run(args: argparse.Namespace) -> None:
    now = datetime.now(UTC)
    async with await connect(get_settings()) as rib_conn:
        rib = await pin_rib(rib_conn)
        geo = GeoReader(rib_conn)
        origins = sorted(
            int(r[0])
            for r in await fetch_all(
                rib_conn,
                f"SELECT DISTINCT asns[cardinality(asns)] "  # noqa: S608 — суффикс из указателя
                f"FROM routing.as_path_v{rib.table_suffix}",
            )
        )
        sample = random.Random(args.seed).sample(origins, min(args.pairs, len(origins)))
        db_ms: list[float] = []
        total_ms: list[float] = []
        levels: Counter[str] = Counter()
        for asn in sample:
            for dst in DESTINATIONS:
                before = rib.seconds_db
                started = time.monotonic()
                route = await logical_route(rib, geo, f"AS{asn}", dst, now)
                total_ms.append((time.monotonic() - started) * 1000)
                db_ms.append((rib.seconds_db - before) * 1000)
                if route.status == "ready":
                    sub = route.substitution
                    levels[sub.level.value if sub else "same_as"] += 1
                else:
                    levels[route.reason_code or "unavailable"] += 1

    n = len(total_ms)
    ready_s0_s2 = levels["S0"] + levels["S1"] + levels["S2"]
    ready_levels = {"S0", "S1", "S2", "S3", "S4", "same_as"}
    with_path = n - sum(v for k, v in levels.items() if k not in ready_levels)
    summary = {
        "measured_at": now.isoformat(),
        "rib_version": rib.table_suffix,
        "origins_total": len(origins),
        "sampled_as": len(sample),
        "destinations": len(DESTINATIONS),
        "pairs": n,
        "db_ms": {
            "p50": _percentile(db_ms, 0.50),
            "p95": _percentile(db_ms, 0.95),
            "p99": _percentile(db_ms, 0.99),
            "mean": statistics.fmean(db_ms),
        },
        "total_ms": {
            "p50": _percentile(total_ms, 0.50),
            "p95": _percentile(total_ms, 0.95),
            "p99": _percentile(total_ms, 0.99),
        },
        "levels": dict(levels.most_common()),
        "share_s0_s2_of_routable": ready_s0_s2 / with_path if with_path else 0.0,
        "share_s0_s3_of_routable": (ready_s0_s2 + levels["S3"]) / with_path if with_path else 0.0,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if args.out:
        args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
