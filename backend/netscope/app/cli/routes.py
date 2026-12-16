"""``netscope routes`` — маршрут A→B (BC6): логический путь с подстановкой S0–S4."""

import asyncio

import typer

from netscope.common.config import get_settings
from netscope.common.db import connect
from netscope.routes.public import RouteResult, find_logical_route

routes_app = typer.Typer(
    help="Маршруты A→B: логический путь с подстановкой S0–S4.", no_args_is_help=True
)


@routes_app.command("path")
def route_path(
    source: str = typer.Argument(..., help="Точка A: IP, префикс или ASN (AS15169)."),
    destination: str = typer.Argument(..., help="Точка B: IP или префикс."),
) -> None:
    """Логический путь A→B (logical_observed): подстановка S0–S4 и достоверность."""
    result = asyncio.run(_route(source, destination))
    typer.echo(_format_route(result, source, destination))


async def _route(source: str, destination: str) -> RouteResult:
    """Маршрут A→B на отдельном соединении (вне пула API)."""
    async with await connect(get_settings()) as conn:
        return await find_logical_route(conn, source, destination)


def _format_route(r: RouteResult, source: str, destination: str) -> str:
    """Текстовое представление маршрута для консоли (ввод — если точка не разрешена)."""
    age = (
        f"данные на {r.data_as_of:%Y-%m-%d %H:%M} UTC"
        if r.data_as_of
        else "возраст данных неизвестен"
    )
    src = f"{r.source.requested} → {r.source.effective}" if r.source else source
    dst = f"{r.destination.requested} → {r.destination.effective}" if r.destination else destination
    lines = [f"A: {src}   B: {dst}   ({r.kind}; {age}; БД {r.seconds_db * 1000:.1f} мс)"]
    if r.status == "unavailable":
        lines.append(f"Недоступно: {r.reason_code} — {r.message}")
        return "\n".join(lines)
    if r.substitution:
        s = r.substitution
        via = ", ".join(f"AS{a}" for a in s.via_asns) or "—"
        lines.append(f"Подстановка: {s.level} {s.method}; наблюдение через {via}")
        if s.banner:
            lines.append(f"  ⚠ {s.banner}")
    if r.confidence and r.representativeness:
        c, rep = r.confidence, r.representativeness
        cap = rep.cap.label if rep.cap is not None else "нет"
        basis = ", ".join(f"{b.code}({b.effect})" for b in c.basis) or "—"
        lines.append(
            f"Достоверность: {c.level.label} (наблюдение {c.observation_level.label}, "
            f"потолок репрезентативности {cap}); основания: {basis}"
        )
    for i, v in enumerate(r.variants, 1):
        chain = " → ".join(_as_label(a, r.as_names) for a in v.as_chain)
        if v.attachment:
            chain = f"{_as_label(v.attachment[0], r.as_names)} ⇢ {chain}"
        if v.vantages:
            seen = f"видели {v.support}: {', '.join(v.vantages[:3])}"
        elif v.support:
            seen = f"общий хвост у {v.support} peer'ов"
        else:
            seen = "A и B в одной AS: межсетевого пути нет"
        lines.append(f"  {i}. {chain}   [{v.prefix}; {seen}]")
    if r.message:
        lines.append(f"  ({r.message})")
    return "\n".join(lines)


def _as_label(asn: int, names: dict[int, str]) -> str:
    """``AS15169 (GOOGLE)`` — короткий идентификатор: первое слово описания iptoasn."""
    name = (names.get(asn) or "").split()
    return f"AS{asn} ({name[0][:24]})" if name else f"AS{asn}"
