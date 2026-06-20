from __future__ import annotations

import json
from pathlib import Path

from stock_selection.config import load_config
from stock_selection.dashboard.runner import (
    run_selection_to_snapshot,
    run_validation_to_snapshot,
)
from stock_selection.providers.fixture_provider import FixtureProvider


def test_run_selection_to_snapshot(tmp_path: Path):
    config = load_config("config.yaml")
    path = run_selection_to_snapshot(
        config,
        FixtureProvider(),
        data_dir=tmp_path,
        date="2026-06-18",
        provider_name="fixture",
    )
    assert path == tmp_path / "daily" / "2026-06-18.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["type"] == "selection"
    assert payload["provider"] == "fixture"
    assert payload["summary"]["candidate_count"] >= 1


def test_run_validation_to_snapshot(tmp_path: Path):
    config = load_config("config.yaml")
    path = run_validation_to_snapshot(
        config,
        FixtureProvider(),
        data_dir=tmp_path,
        signal_date="2026-06-17",
        end_date="2026-06-18",
        horizon=1,
        provider_name="fixture",
    )
    assert path == tmp_path / "validation" / "2026-06-17.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["type"] == "validation"
