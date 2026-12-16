"""CLI ``netscope``."""

from typer.testing import CliRunner

from netscope import __version__
from netscope.app.cli.main import app

runner = CliRunner()


def test_version_prints_package_version() -> None:
    """``netscope version`` печатает версию пакета."""
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.stdout.strip() == __version__
