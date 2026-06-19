import json
import subprocess
import sys

from stock_selection.cli import main


def test_cli_table_output(capsys):
    exit_code = main(
        ["run", "--date", "2026-06-18", "--provider", "fixture", "--output", "table"]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "综合分" in captured.out
    assert "观察计划" in captured.out
    assert "买入" not in captured.out
    assert "卖出" not in captured.out
    assert "目标价" not in captured.out


def test_cli_json_output(capsys):
    exit_code = main(
        ["run", "--date", "2026-06-18", "--provider", "fixture", "--output", "json"]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert '"watch_plan"' in captured.out


def test_cli_module_execution_outputs_table():
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "stock_selection.cli",
            "run",
            "--date",
            "2026-06-18",
            "--provider",
            "fixture",
            "--output",
            "table",
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert "综合分" in result.stdout


def test_cli_rejects_top_less_than_one(capsys):
    for top in ["0", "-1"]:
        exit_code = main(
            ["run", "--date", "2026-06-18", "--provider", "fixture", "--top", top]
        )

        captured = capsys.readouterr()
        assert exit_code == 2
        assert "error:" in captured.err
        assert "--top" in captured.err


def test_cli_top_one_limits_json_output(capsys):
    exit_code = main(
        [
            "run",
            "--date",
            "2026-06-18",
            "--provider",
            "fixture",
            "--output",
            "json",
            "--top",
            "1",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert len(json.loads(captured.out)) == 1


def test_cli_sentiment_off_exits_successfully(capsys):
    exit_code = main(
        [
            "run",
            "--date",
            "2026-06-18",
            "--provider",
            "fixture",
            "--sentiment",
            "off",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "综合分" in captured.out


def test_cli_reports_missing_config_without_traceback(capsys):
    exit_code = main(
        [
            "run",
            "--date",
            "2026-06-18",
            "--config",
            "missing-config.yaml",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "error:" in captured.err
    assert "missing-config.yaml" in captured.err
    assert "Traceback" not in captured.err


def test_cli_rejects_invalid_date_without_traceback(capsys):
    exit_code = main(["run", "--date", "2026/06/18"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "YYYY-MM-DD" in captured.err
    assert "Traceback" not in captured.err


def test_cli_reports_missing_akshare_dependency_without_traceback(capsys):
    exit_code = main(["run", "--date", "2026-06-18", "--provider", "akshare"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "akshare" in captured.err.lower()
    assert "Traceback" not in captured.err
