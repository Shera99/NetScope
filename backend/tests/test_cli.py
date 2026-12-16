"""CLI ``netscope``."""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from netscope import __version__
from netscope.app.cli import ingest as cli_ingest
from netscope.app.cli.main import app
from netscope.ingest.public import BuildInProgressError

runner = CliRunner()


def test_version_prints_package_version() -> None:
    """``netscope version`` печатает версию пакета."""
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.stdout.strip() == __version__


def test_worker_rejects_unknown_role() -> None:
    """Роль воркера на шаге 1 одна — ingest; measure появится на шаге 3."""
    result = runner.invoke(app, ["worker", "--role", "measure"])
    assert result.exit_code == 2


def test_build_in_progress_is_a_message_not_a_traceback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Сборку уже ведёт воркер — CLI пишет понятную причину и выходит с кодом 1."""

    def busy(*_: object, **__: object) -> None:
        raise BuildInProgressError("RIB-вид: сборка уже идёт в другом процессе")

    monkeypatch.setattr(cli_ingest, "build_rib", busy)
    result = runner.invoke(app, ["ingest", "build-rib", "--sessions", str(tmp_path / "s.json")])
    assert result.exit_code == 1
    assert "сборка уже идёт" in result.stderr
    assert result.exception is None or isinstance(result.exception, SystemExit)
