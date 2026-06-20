from __future__ import annotations

from stock_selection.config import load_config


def test_dashboard_config_defaults_loaded():
    config = load_config("config.yaml")
    assert config.dashboard.run_hour == 19
    assert config.dashboard.host == "127.0.0.1"
    assert config.dashboard.data_dir == "outputs"
    assert config.dashboard.provider in {"fixture", "tushare"}
    assert isinstance(config.dashboard.port, int)
