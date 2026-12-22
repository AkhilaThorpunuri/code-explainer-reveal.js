from typer.testing import CliRunner
from pathlib import Path
from code_explainer.cli import app

runner = CliRunner()


def test_cli_version():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "code-explainer" in result.stdout


def test_cli_missing_input():
    result = runner.invoke(app, ["generate"])
    assert result.exit_code != 0
    assert "Error" in result.stdout


def test_cli_init_script(tmp_path):
    source = tmp_path / "hello.py"
    source.write_text("def greet():\n    print('Hello World')\n", encoding="utf-8")
    out_script = tmp_path / "script.json"

    result = runner.invoke(app, ["init-script", str(source), "-o", str(out_script)])
    assert result.exit_code == 0
    assert out_script.exists()
    assert "greet" in out_script.read_text(encoding="utf-8")
