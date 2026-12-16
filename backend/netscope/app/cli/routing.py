"""``netscope routing`` — запросы к RIB-виду (BC3): наблюдаемые пути к адресу B."""

import asyncio

import typer

from netscope.common.config import get_settings
from netscope.common.db import connect
from netscope.routing.public import PathFlag, PathLookup, lookup_paths

routing_app = typer.Typer(
    help="Запросы к RIB-виду: наблюдаемые пути к адресу.", no_args_is_help=True
)


@routing_app.command("lookup")
def lookup(target: str = typer.Argument(..., help="IP-адрес или префикс B.")) -> None:
    """Показывает наблюдаемые пути всех сессий набора путей к адресу B (08 §5.4)."""
    result = asyncio.run(_lookup(target))
    typer.echo(
        f"B = {result.target}; версия v{result.table_suffix}; "
        f"покрывающие префиксы: {', '.join(result.covering_prefixes) or 'нет'}; "
        f"путей {len(result.paths)}; БД {result.seconds_db * 1000:.1f} мс"
    )
    for p in sorted(result.paths, key=lambda x: (x.afi, x.collector, x.peer_asn)):
        marks = ",".join(f.name.lower() for f in PathFlag if f in p.flags and f.name)
        path = " ".join(map(str, p.asns)) + (
            f" {{{','.join(map(str, p.as_set))}}}" if p.as_set else ""
        )
        typer.echo(
            f"  {p.collector:13} AS{p.peer_asn:<8} {p.prefix:20} {path}"
            + (f"  [{marks}]" if marks else "")
        )


async def _lookup(target: str) -> PathLookup:
    """Пути к B на отдельном соединении (вне пула API)."""
    async with await connect(get_settings()) as conn:
        return await lookup_paths(conn, target)
