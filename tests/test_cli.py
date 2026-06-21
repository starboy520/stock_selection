import json
import subprocess
import sys

from stock_selection.cli import _render_diagnostics, main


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


def test_cli_can_write_run_output_to_file(tmp_path, capsys):
    output_path = tmp_path / "outputs" / "2026-06-18.csv"

    exit_code = main(
        [
            "run",
            "--date",
            "2026-06-18",
            "--provider",
            "fixture",
            "--output",
            "csv",
            "--output-file",
            str(output_path),
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "已写入输出文件" in captured.out
    assert output_path.exists()
    assert "shape_risk_score" in output_path.read_text(encoding="utf-8")


def test_cli_validate_outputs_forward_return_summary(capsys):
    exit_code = main(
        [
            "validate",
            "--signal-date",
            "2026-06-17",
            "--end-date",
            "2026-06-18",
            "--provider",
            "fixture",
            "--horizon",
            "1",
            "--top",
            "2",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "复盘区间" in captured.out
    assert "1日收益" in captured.out
    assert "上涨比例" in captured.out
    assert "宽松成功率" in captured.out
    assert "目标成功率" in captured.out


def test_cli_validate_can_group_and_save_signal_samples(tmp_path, capsys):
    sample_path = tmp_path / "signals" / "2026-06-17.json"

    exit_code = main(
        [
            "validate",
            "--signal-date",
            "2026-06-17",
            "--end-date",
            "2026-06-18",
            "--provider",
            "fixture",
            "--horizon",
            "1",
            "--top",
            "2",
            "--group-by",
            "entry_state,leader_type,sector",
            "--sample-file",
            str(sample_path),
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "按入场状态" in captured.out
    assert "按龙头类型" in captured.out
    assert "按板块" in captured.out
    assert sample_path.exists()
    payload = json.loads(sample_path.read_text(encoding="utf-8"))
    assert payload["signal_date"] == "2026-06-17"
    assert payload["horizon"] == 1
    assert payload["samples"]
    assert {"wide_success", "target_success", "forward_return"} <= set(
        payload["samples"][0]
    )


def test_cli_daily_defaults_provider_to_tushare(monkeypatch, tmp_path, capsys):
    import stock_selection.cli as cli

    seen = {}

    def fake_build_provider(name, cache_dir, max_stocks):
        seen["provider"] = name
        raise RuntimeError("stop after provider selection")

    monkeypatch.setattr(cli, "_build_provider", fake_build_provider)

    exit_code = main(
        [
            "daily",
            "--date",
            "2026-06-18",
            "--output-dir",
            str(tmp_path),
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 2
    assert seen["provider"] == "tushare"
    assert "stop after provider selection" in captured.err


def test_cli_daily_writes_outputs_with_fixture(tmp_path, capsys):
    exit_code = main(
        [
            "daily",
            "--date",
            "2026-06-18",
            "--provider",
            "fixture",
            "--output-dir",
            str(tmp_path),
            "--horizons",
            "1",
            "--top",
            "2",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "每日任务" in captured.out
    assert (tmp_path / "daily" / "2026-06-18-selection.json").exists()
    assert (tmp_path / "daily" / "2026-06-18-selection.md").exists()
    assert (tmp_path / "reports" / "validation-summary.md").exists()


def test_cli_daily_reports_provider_error_without_traceback(monkeypatch, capsys):
    import stock_selection.cli as cli

    def raise_provider_error(name, cache_dir, max_stocks):
        raise RuntimeError("Tushare request failed: daily unavailable")

    monkeypatch.setattr(cli, "_build_provider", raise_provider_error)

    exit_code = main(["daily", "--date", "2026-06-18"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "daily unavailable" in captured.err
    assert "Traceback" not in captured.err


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


def test_cli_reports_missing_tushare_token_without_traceback(monkeypatch, capsys):
    import stock_selection.cli as cli

    def raise_missing_dependency(name, cache_dir, max_stocks):
        raise RuntimeError(
            "Tushare provider requires token: export TUSHARE_TOKEN='your-token'"
        )

    monkeypatch.setattr(cli, "_build_provider", raise_missing_dependency)

    exit_code = main(["run", "--date", "2026-06-18", "--provider", "tushare"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "tushare" in captured.err.lower()
    assert "Traceback" not in captured.err


def test_cli_can_print_provider_diagnostics(capsys):
    exit_code = main(
        [
            "run",
            "--date",
            "2026-06-18",
            "--provider",
            "fixture",
            "--diagnostics",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "数据诊断" in captured.out
    assert "候选数量" in captured.out


def test_cli_accepts_allow_missing_sector(capsys):
    exit_code = main(
        [
            "run",
            "--date",
            "2026-06-18",
            "--provider",
            "fixture",
            "--allow-missing-sector",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "综合分" in captured.out


def test_cli_diagnostics_deduplicates_and_limits_warnings():
    class Diagnostics:
        def report(self):
            return {
                "stocks_loaded": 1,
                "daily_bar_requests": 1,
                "daily_bar_rows": 0,
                "sector_count": 0,
                "sector_membership_count": 0,
                "sector_return_count": 0,
                "warnings": ["重复"] * 10 + [f"警告{i}" for i in range(10)],
            }

    class Provider:
        diagnostics = Diagnostics()

    output = _render_diagnostics(Provider(), candidate_count=0)

    assert output.count("重复") == 1
    assert "另有" in output


def test_cli_reports_provider_runtime_error_without_traceback(monkeypatch, capsys):
    class BrokenProvider:
        def get_stocks(self):
            raise RuntimeError("Tushare request failed: connection reset")

    import stock_selection.cli as cli

    monkeypatch.setattr(
        cli,
        "_build_provider",
        lambda name, cache_dir, max_stocks: BrokenProvider(),
    )

    exit_code = main(["run", "--date", "2026-06-18", "--provider", "tushare"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "Tushare request failed" in captured.err
    assert "Traceback" not in captured.err
