from pathlib import Path

import pytest

from stock_selection.config import load_config, parse_config


def test_load_default_config():
    config = load_config(Path("config.yaml"))

    assert config.universe.include_boards == ["main", "gem"]
    assert config.universe.exclude_boards == ["star", "bse"]
    assert config.universe.min_amount == 500_000_000
    assert config.scoring.sector_weight == 30
    assert config.scoring.trend_weight == 35
    assert config.scoring.leader_weight == 10
    assert config.scoring.sentiment_weight == 10
    assert config.scoring.risk_weight == 15
    assert config.output.top_n == 30


def test_parse_config_builds_app_config_from_raw_dict():
    config = parse_config(
        {
            "universe": {
                "include_boards": ["main", "gem"],
                "exclude_boards": ["star", "bse"],
                "min_amount": 500_000_000,
            },
            "data": {
                "provider": "fixture",
                "cache_dir": ".cache/stock_selection",
            },
            "windows": {
                "short_days": 5,
                "trend_days": 20,
                "context_days": 60,
            },
            "scoring": {
                "sector_weight": 30,
                "trend_weight": 35,
                "leader_weight": 10,
                "sentiment_weight": 10,
                "risk_weight": 15,
            },
            "sentiment": {
                "enabled": True,
                "mode": "keyword",
                "max_weight": 10,
                "require_evidence": True,
                "positive_keywords": ["涨价"],
                "negative_keywords": ["减持"],
            },
            "output": {
                "formats": ["table", "csv", "json"],
                "top_n": 30,
            },
            "dashboard": {
                "data_dir": "outputs",
                "port": 63128,
                "host": "127.0.0.1",
                "run_hour": 19,
                "provider": "fixture",
                "allow_missing_sector": True,
            },
        }
    )

    assert config.data.provider == "fixture"
    assert config.windows.context_days == 60
    assert config.sentiment.positive_keywords == ["涨价"]


def test_normalized_weights_with_sentiment_enabled():
    config = load_config(Path("config.yaml"))

    assert config.normalized_weights() == {
        "sector": 0.30,
        "trend": 0.35,
        "leader": 0.10,
        "sentiment": 0.10,
        "risk": 0.15,
    }


def test_normalized_weights_with_sentiment_disabled(tmp_path):
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        """
universe:
  include_boards: ["main", "gem"]
  exclude_boards: ["star", "bse"]
  min_amount: 500000000
data:
  provider: "fixture"
  cache_dir: ".cache/stock_selection"
windows:
  short_days: 5
  trend_days: 20
  context_days: 60
scoring:
  sector_weight: 30
  trend_weight: 35
  leader_weight: 10
  sentiment_weight: 10
  risk_weight: 15
sentiment:
  enabled: false
  mode: "off"
  max_weight: 10
  require_evidence: true
  positive_keywords: ["涨价"]
  negative_keywords: ["减持"]
output:
  formats: ["table", "csv", "json"]
  top_n: 30
dashboard:
  data_dir: "outputs"
  port: 63128
  host: "127.0.0.1"
  run_hour: 19
  provider: "fixture"
  allow_missing_sector: true
""".strip(),
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.normalized_weights() == {
        "sector": 0.35,
        "trend": 0.40,
        "leader": 0.10,
        "sentiment": 0.00,
        "risk": 0.15,
    }


def test_normalized_weights_raises_when_weights_do_not_total_100():
    config = parse_config(
        {
            "universe": {
                "include_boards": ["main", "gem"],
                "exclude_boards": ["star", "bse"],
                "min_amount": 500_000_000,
            },
            "data": {
                "provider": "fixture",
                "cache_dir": ".cache/stock_selection",
            },
            "windows": {
                "short_days": 5,
                "trend_days": 20,
                "context_days": 60,
            },
            "scoring": {
                "sector_weight": 30,
                "trend_weight": 35,
                "leader_weight": 10,
                "sentiment_weight": 10,
                "risk_weight": 10,
            },
            "sentiment": {
                "enabled": True,
                "mode": "keyword",
                "max_weight": 10,
                "require_evidence": True,
                "positive_keywords": ["涨价"],
                "negative_keywords": ["减持"],
            },
            "output": {
                "formats": ["table", "csv", "json"],
                "top_n": 30,
            },
            "dashboard": {
                "data_dir": "outputs",
                "port": 63128,
                "host": "127.0.0.1",
                "run_hour": 19,
                "provider": "fixture",
                "allow_missing_sector": True,
            },
        }
    )

    with pytest.raises(ValueError, match="Scoring weights must total 100"):
        config.normalized_weights()


def test_cli_without_subcommand_returns_usage_error(capsys):
    from stock_selection.cli import main

    exit_code = main([])
    captured = capsys.readouterr()

    assert exit_code == 2
    assert "usage: stock-select" in captured.err
    assert "not implemented" not in captured.out
    assert "not implemented" not in captured.err
