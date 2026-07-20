from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from hy3_subtitle import __version__
from hy3_subtitle.cli import app


runner = CliRunner()


def test_root_supports_short_and_long_help() -> None:
    for flag in ("-h", "--help"):
        result = runner.invoke(app, [flag], color=False)
        assert result.exit_code == 0
        assert "translate" in result.output
        assert "inspect" in result.output
        assert "doctor" in result.output


def test_translate_help_documents_api_and_batch_options() -> None:
    result = runner.invoke(app, ["translate", "-h"], color=False)
    assert result.exit_code == 0
    for option in (
        "--target-lang",
        "--source-lang",
        "--context",
        "--glossary",
        "--concurrency",
        "--dry-run",
        "--base-url",
        "--api-key",
    ):
        assert option in result.output
    assert "保留原编号、顺序和时间戳" in result.output


def test_version() -> None:
    result = runner.invoke(app, ["--version"], color=False)
    assert result.exit_code == 0
    assert __version__ in result.output


def test_doctor_without_key_does_not_call_api(monkeypatch) -> None:
    monkeypatch.delenv("HY3_API_KEY", raising=False)
    result = runner.invoke(app, ["doctor"], color=False)
    assert result.exit_code == 0
    assert "未配置" in result.output
    assert "--check-api" in result.output


def test_cli_dry_run_needs_no_api(sample_srt_path: Path, tmp_path: Path) -> None:
    output = tmp_path / "out.srt"
    result = runner.invoke(
        app,
        [
            "translate",
            str(sample_srt_path),
            "-t",
            "简体中文",
            "-s",
            "英语",
            "-o",
            str(output),
            "--batch-items",
            "2",
            "--batch-chars",
            "500",
            "--dry-run",
        ],
        color=False,
    )
    assert result.exit_code == 0
    assert "不会调用 API" in result.output
    assert "批次：2" in result.output
    assert not output.exists()

