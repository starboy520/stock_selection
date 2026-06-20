from __future__ import annotations

from pathlib import Path

from stock_selection.config import AppConfig
from stock_selection.dashboard.snapshot import (
    build_selection_snapshot,
    build_validation_snapshot,
    save_selection_snapshot,
    save_validation_snapshot,
)
from stock_selection.providers.base import DataProvider
from stock_selection.ranking import run_selection
from stock_selection.validation import validate_selection


def run_selection_to_snapshot(
    config: AppConfig,
    provider: DataProvider,
    data_dir: Path,
    date: str,
    provider_name: str,
    allow_missing_sector: bool = False,
) -> Path:
    candidates = run_selection(
        config,
        provider,
        date=date,
        allow_missing_sector=allow_missing_sector,
    )
    snapshot = build_selection_snapshot(
        candidates,
        date=date,
        provider=provider_name,
        params={
            "top_n": config.output.top_n,
            "allow_missing_sector": allow_missing_sector,
            "sentiment": config.sentiment.mode if config.sentiment.enabled else "off",
        },
    )
    return save_selection_snapshot(data_dir, snapshot)


def run_validation_to_snapshot(
    config: AppConfig,
    provider: DataProvider,
    data_dir: Path,
    signal_date: str,
    end_date: str,
    horizon: int,
    provider_name: str,
    allow_missing_sector: bool = False,
) -> Path:
    report = validate_selection(
        config,
        provider,
        signal_date=signal_date,
        end_date=end_date,
        horizon=horizon,
        allow_missing_sector=allow_missing_sector,
    )
    snapshot = build_validation_snapshot(report)
    return save_validation_snapshot(data_dir, snapshot)
