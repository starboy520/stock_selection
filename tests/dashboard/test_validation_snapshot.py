from __future__ import annotations

from pathlib import Path

from stock_selection.config import load_config
from stock_selection.dashboard.snapshot import (
    build_validation_snapshot,
    list_validation_dates,
    load_validation_snapshot,
    save_validation_snapshot,
)
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.validation import validate_selection


def _report():
    config = load_config("config.yaml")
    return validate_selection(
        config,
        FixtureProvider(),
        signal_date="2026-06-17",
        end_date="2026-06-18",
        horizon=1,
    )


def test_build_validation_snapshot():
    snapshot = build_validation_snapshot(_report())
    assert snapshot["schema_version"] == 1
    assert snapshot["type"] == "validation"
    assert snapshot["signal_date"] == "2026-06-17"
    assert snapshot["end_date"] == "2026-06-18"
    assert snapshot["horizon"] == 1
    assert "win_rate" in snapshot["summary"]
    assert "avg_return" in snapshot["summary"]
    assert "evaluated" in snapshot["summary"]
    assert isinstance(snapshot["rows"], list)
    if snapshot["rows"]:
        row = snapshot["rows"][0]
        assert "symbol" in row
        assert "entry_state" in row


def test_validation_round_trip(tmp_path: Path):
    snapshot = build_validation_snapshot(_report())
    path = save_validation_snapshot(tmp_path, snapshot)
    assert path == tmp_path / "validation" / "2026-06-17.json"
    loaded = load_validation_snapshot(tmp_path, "2026-06-17")
    assert loaded["signal_date"] == "2026-06-17"


def test_list_validation_dates(tmp_path: Path):
    snapshot = build_validation_snapshot(_report())
    save_validation_snapshot(tmp_path, snapshot)
    entries, warnings = list_validation_dates(tmp_path)
    assert entries[0]["signal_date"] == "2026-06-17"
    assert "win_rate" in entries[0]
    assert warnings == []
