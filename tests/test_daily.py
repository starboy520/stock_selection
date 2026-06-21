import json

from stock_selection.config import load_config
from stock_selection.daily import DailyOptions, run_daily
from stock_selection.providers.fixture_provider import FixtureProvider


def test_run_daily_writes_selection_files_and_summary(tmp_path):
    config = load_config("config.yaml")
    provider = FixtureProvider()

    result = run_daily(
        config,
        provider,
        DailyOptions(
            run_date="2026-06-18",
            output_dir=tmp_path,
            horizons=[1],
            top=2,
        ),
    )

    assert result.selection_written is True
    selection_json = tmp_path / "daily" / "2026-06-18-selection.json"
    selection_md = tmp_path / "daily" / "2026-06-18-selection.md"
    summary_md = tmp_path / "reports" / "validation-summary.md"
    assert selection_json.exists()
    assert selection_md.exists()
    assert summary_md.exists()
    assert json.loads(selection_json.read_text(encoding="utf-8"))
    assert "A股盘后候选" in selection_md.read_text(encoding="utf-8")
    assert "复盘汇总" in summary_md.read_text(encoding="utf-8")


def test_run_daily_backfills_due_validation_sample(tmp_path):
    config = load_config("config.yaml")
    provider = FixtureProvider()
    daily_dir = tmp_path / "daily"
    daily_dir.mkdir(parents=True)
    (daily_dir / "2026-06-17-selection.json").write_text("[]", encoding="utf-8")

    result = run_daily(
        config,
        provider,
        DailyOptions(
            run_date="2026-06-18",
            output_dir=tmp_path,
            horizons=[1],
            top=2,
            group_by=["entry_state", "leader_type", "sector"],
        ),
    )

    signal_path = tmp_path / "signals" / "2026-06-17-h1.json"
    assert result.validation_written == [signal_path]
    assert signal_path.exists()
    payload = json.loads(signal_path.read_text(encoding="utf-8"))
    assert payload["signal_date"] == "2026-06-17"
    assert payload["horizon"] == 1
    assert payload["samples"]
    summary = (tmp_path / "reports" / "validation-summary.md").read_text(
        encoding="utf-8"
    )
    assert "总样本数：2" in summary
    assert "按入场状态" in summary


def test_run_daily_skips_non_trading_day_selection(tmp_path):
    config = load_config("config.yaml")
    provider = FixtureProvider()

    result = run_daily(
        config,
        provider,
        DailyOptions(run_date="2026-06-21", output_dir=tmp_path, horizons=[1]),
    )

    assert result.selection_written is False
    assert result.skipped_reason == "非交易日"
    assert not (tmp_path / "daily" / "2026-06-21-selection.json").exists()
