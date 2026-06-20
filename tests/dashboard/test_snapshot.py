from __future__ import annotations

from pathlib import Path

from stock_selection.config import load_config
from stock_selection.dashboard.snapshot import (
    build_selection_snapshot,
    latest_selection_date,
    list_selection_dates,
    load_selection_snapshot,
    save_selection_snapshot,
)
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.ranking import run_selection


def _candidates():
    config = load_config("config.yaml")
    return run_selection(config, FixtureProvider(), date="2026-06-18")


def test_build_snapshot_computes_summary():
    candidates = _candidates()
    snapshot = build_selection_snapshot(
        candidates, date="2026-06-18", provider="fixture", params={"top_n": 30}
    )
    assert snapshot["schema_version"] == 1
    assert snapshot["type"] == "selection"
    assert snapshot["date"] == "2026-06-18"
    assert snapshot["summary"]["candidate_count"] == len(candidates)
    assert isinstance(snapshot["summary"]["entry_state_distribution"], dict)
    assert isinstance(snapshot["summary"]["sector_distribution"], dict)
    assert len(snapshot["candidates"]) == len(candidates)
    # 候选字段沿用 report 结构
    assert "composite_score" in snapshot["candidates"][0]


def test_save_and_load_round_trip(tmp_path: Path):
    candidates = _candidates()
    snapshot = build_selection_snapshot(
        candidates, date="2026-06-18", provider="fixture", params={}
    )
    path = save_selection_snapshot(tmp_path, snapshot)
    assert path == tmp_path / "daily" / "2026-06-18.json"
    loaded = load_selection_snapshot(tmp_path, "2026-06-18")
    assert loaded["date"] == "2026-06-18"
    assert loaded["summary"]["candidate_count"] == len(candidates)


def test_list_dates_skips_corrupt_file(tmp_path: Path):
    daily = tmp_path / "daily"
    daily.mkdir(parents=True)
    (daily / "2026-06-18.json").write_text(
        '{"date": "2026-06-18", "summary": {"candidate_count": 3}}', encoding="utf-8"
    )
    (daily / "2026-06-17.json").write_text("{ broken json", encoding="utf-8")
    entries, warnings = list_selection_dates(tmp_path)
    dates = [entry["date"] for entry in entries]
    assert "2026-06-18" in dates
    assert "2026-06-17" not in dates
    assert any("2026-06-17" in warning for warning in warnings)


def test_latest_selection_date(tmp_path: Path):
    daily = tmp_path / "daily"
    daily.mkdir(parents=True)
    for date_str in ("2026-06-16", "2026-06-18", "2026-06-17"):
        (daily / f"{date_str}.json").write_text(
            f'{{"date": "{date_str}", "summary": {{"candidate_count": 1}}}}',
            encoding="utf-8",
        )
    assert latest_selection_date(tmp_path) == "2026-06-18"


def test_latest_selection_date_empty(tmp_path: Path):
    assert latest_selection_date(tmp_path) is None
