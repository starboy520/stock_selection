import json

from stock_selection.summary import load_signal_samples, render_validation_summary


def test_render_validation_summary_aggregates_signal_samples(tmp_path):
    signals_dir = tmp_path / "signals"
    signals_dir.mkdir()
    _write_signal_file(
        signals_dir / "2026-06-17-h1.json",
        signal_date="2026-06-17",
        horizon=1,
        samples=[
            {
                "symbol": "000001",
                "entry_state": "可观察",
                "leader_type": "龙头",
                "sector": "被动元件",
                "forward_return": 0.04,
                "wide_success": True,
                "target_success": True,
            },
            {
                "symbol": "000002",
                "entry_state": "高位风险",
                "leader_type": "跟随股",
                "sector": "被动元件",
                "forward_return": -0.01,
                "wide_success": False,
                "target_success": False,
            },
        ],
    )
    _write_signal_file(
        signals_dir / "2026-06-15-h3.json",
        signal_date="2026-06-15",
        horizon=3,
        samples=[
            {
                "symbol": "300001",
                "entry_state": "可观察",
                "leader_type": "准龙头",
                "sector": "算力",
                "forward_return": 0.02,
                "wide_success": True,
                "target_success": False,
            }
        ],
    )

    summary = render_validation_summary(signals_dir)

    assert "复盘汇总" in summary
    assert "总样本数：3" in summary
    assert "宽松成功率：66.67%" in summary
    assert "目标成功率：33.33%" in summary
    assert "平均收益：1.67%" in summary
    assert "按周期" in summary
    assert "h1 样本2" in summary
    assert "h3 样本1" in summary
    assert "按入场状态" in summary
    assert "可观察 样本2" in summary


def test_load_signal_samples_skips_bad_json(tmp_path):
    signals_dir = tmp_path / "signals"
    signals_dir.mkdir()
    (signals_dir / "bad.json").write_text("{bad", encoding="utf-8")

    samples, warnings = load_signal_samples(signals_dir)

    assert samples == []
    assert warnings
    assert "bad.json" in warnings[0]


def _write_signal_file(path, signal_date, horizon, samples):
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "type": "signal_validation_samples",
                "signal_date": signal_date,
                "end_date": "2026-06-18",
                "horizon": horizon,
                "target_return": 0.03,
                "samples": samples,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
