"""``netscope tiles`` — тайлы карты (BC8): сборка классов PMTiles и публикация манифеста."""

import typer

from netscope.common.config import get_settings
from netscope.common.db import psycopg_conninfo
from netscope.tiles.public import TilePublishError, publish_manifest

tiles_app = typer.Typer(
    help="Тайлы карты: классы PMTiles и манифест слоёв (D-08).", no_args_is_help=True
)


@tiles_app.command("publish")
def publish(
    drop_old: bool = typer.Option(
        False, "--drop-old", help="Удалить файлы прежних версий сразу (отзыв источника)."
    ),
) -> None:
    """Собирает классы PMTiles из загруженных входов и публикует манифест слоёв.

    Повтор безопасен: без изменений новая версия манифеста не создаётся. Файлы прежних
    версий удаляются через 7 суток (D-08), у отозванного источника — сразу.
    """
    settings = get_settings()
    try:
        report = publish_manifest(
            psycopg_conninfo(settings),
            settings.tiles_dir,
            settings.tiles_url_prefix,
            drop_old=drop_old,
        )
    except TilePublishError as exc:  # остальное опубликовано — показать и выйти с кодом 1
        report = exc.report
    state = "опубликована" if report.changed else "без изменений"
    typer.echo(f"Манифест v{report.manifest_version}: {state}")
    for layer in report.available:
        typer.echo(f"  {layer:10} доступен")
    for layer, reason in report.unavailable:
        typer.echo(f"  {layer:10} недоступен: {reason}")
    if report.removed_files:
        typer.echo(f"  удалены файлы истёкших версий: {', '.join(report.removed_files)}")
    for layer, error in report.failed:
        typer.echo(f"  {layer:10} НЕ СОБРАН, остался прежний: {error}", err=True)
    if report.failed:
        raise typer.Exit(1)
