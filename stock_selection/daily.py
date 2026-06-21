from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from pathlib import Path

from stock_selection.config import AppConfig
from stock_selection.providers.base import DataProvider
from stock_selection.ranking import run_selection
from stock_selection.report import render_json, render_markdown
from stock_selection.summary import render_validation_summary
from stock_selection.validation import build_signal_samples, validate_selection


@dataclass(frozen=True)
class DailyOptions:
    run_date: str
    output_dir: Path
    horizons: list[int] = field(default_factory=lambda: [1, 3, 5])
    top: int | None = None
    target_return: float = 0.03
    group_by: list[str] = field(default_factory=list)
    allow_missing_sector: bool = False
    force: bool = False


@dataclass(frozen=True)
class DailyResult:
    run_date: str
    is_trading_day: bool
    selection_written: bool
    validation_written: list[Path]
    validation_skipped: list[str]
    summary_path: Path
    skipped_reason: str | None = None


def run_daily(
    config: AppConfig,
    provider: DataProvider,
    options: DailyOptions,
) -> DailyResult:
    config = _daily_config(config, options)
    output_dir = Path(options.output_dir)
    daily_dir = output_dir / "daily"
    signals_dir = output_dir / "signals"
    reports_dir = output_dir / "reports"
    daily_dir.mkdir(parents=True, exist_ok=True)
    signals_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    trading_days = _trading_days(provider, options.run_date)
    is_trading_day = options.run_date in trading_days
    selection_written = False

    if is_trading_day:
        selection_written = _write_daily_selection(config, provider, options, daily_dir)

    validation_written, validation_skipped = _write_due_validations(
        config,
        provider,
        options,
        daily_dir,
        signals_dir,
        trading_days,
    )
    summary_path = reports_dir / "validation-summary.md"
    summary_path.write_text(
        render_validation_summary(signals_dir) + "\n",
        encoding="utf-8",
    )

    return DailyResult(
        run_date=options.run_date,
        is_trading_day=is_trading_day,
        selection_written=selection_written,
        validation_written=validation_written,
        validation_skipped=validation_skipped,
        summary_path=summary_path,
        skipped_reason=None if is_trading_day else "非交易日",
    )


def _daily_config(config: AppConfig, options: DailyOptions) -> AppConfig:
    if options.top is None:
        return config
    return replace(config, output=replace(config.output, top_n=options.top))


def _write_daily_selection(
    config: AppConfig,
    provider: DataProvider,
    options: DailyOptions,
    daily_dir: Path,
) -> bool:
    json_path = daily_dir / f"{options.run_date}-selection.json"
    markdown_path = daily_dir / f"{options.run_date}-selection.md"
    if json_path.exists() and markdown_path.exists() and not options.force:
        return False

    candidates = run_selection(
        config,
        provider,
        date=options.run_date,
        allow_missing_sector=options.allow_missing_sector,
    )
    if options.top is not None:
        candidates = candidates[: options.top]

    json_path.write_text(render_json(candidates) + "\n", encoding="utf-8")
    markdown_path.write_text(
        render_markdown(candidates, title=f"A股盘后候选 {options.run_date}") + "\n",
        encoding="utf-8",
    )
    return True


def _write_due_validations(
    config: AppConfig,
    provider: DataProvider,
    options: DailyOptions,
    daily_dir: Path,
    signals_dir: Path,
    trading_days: list[str],
) -> tuple[list[Path], list[str]]:
    written: list[Path] = []
    skipped: list[str] = []
    if options.run_date not in trading_days:
        return written, skipped

    run_index = trading_days.index(options.run_date)
    for horizon in options.horizons:
        signal_index = run_index - horizon
        if signal_index < 0:
            skipped.append(f"h{horizon}: 历史交易日不足")
            continue
        signal_date = trading_days[signal_index]
        daily_path = daily_dir / f"{signal_date}-selection.json"
        if not daily_path.exists():
            skipped.append(f"{signal_date}-h{horizon}: 缺少当日选股文件")
            continue

        signal_path = signals_dir / f"{signal_date}-h{horizon}.json"
        if signal_path.exists() and not options.force:
            skipped.append(f"{signal_date}-h{horizon}: 已存在")
            continue

        report = validate_selection(
            config,
            provider,
            signal_date=signal_date,
            end_date=options.run_date,
            horizon=horizon,
            allow_missing_sector=options.allow_missing_sector,
            target_return=options.target_return,
            group_by=options.group_by,
        )
        signal_path.write_text(
            json.dumps(build_signal_samples(report), ensure_ascii=False, indent=2)
            + "\n",
            encoding="utf-8",
        )
        written.append(signal_path)
    return written, skipped


def _trading_days(provider: DataProvider, run_date: str) -> list[str]:
    end = date.fromisoformat(run_date)
    start = end - timedelta(days=30)
    try:
        days = provider.get_trading_days(start.isoformat(), end.isoformat())
    except Exception:
        days = []
    if days:
        return sorted(day for day in days if day <= run_date)
    return [
        (start + timedelta(days=index)).isoformat()
        for index in range((end - start).days + 1)
        if (start + timedelta(days=index)).weekday() < 5
    ]
