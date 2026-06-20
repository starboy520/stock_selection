from __future__ import annotations

from dataclasses import dataclass

from stock_selection.config import AppConfig
from stock_selection.models import Candidate
from stock_selection.providers.base import DataProvider
from stock_selection.ranking import run_selection


@dataclass(frozen=True)
class ValidationItem:
    candidate: Candidate
    signal_close: float | None
    forward_close: float | None
    forward_return: float | None
    status: str


@dataclass(frozen=True)
class ValidationReport:
    signal_date: str
    end_date: str
    horizon: int
    items: list[ValidationItem]


def validate_selection(
    config: AppConfig,
    provider: DataProvider,
    signal_date: str,
    end_date: str,
    horizon: int,
    allow_missing_sector: bool = False,
) -> ValidationReport:
    candidates = run_selection(
        config,
        provider,
        date=signal_date,
        allow_missing_sector=allow_missing_sector,
    )
    items = [
        _validate_candidate(config, provider, candidate, signal_date, end_date, horizon)
        for candidate in candidates
    ]
    return ValidationReport(
        signal_date=signal_date,
        end_date=end_date,
        horizon=horizon,
        items=items,
    )


def render_validation_report(report: ValidationReport) -> str:
    valid_items = [item for item in report.items if item.forward_return is not None]
    average_return = (
        sum(item.forward_return for item in valid_items if item.forward_return is not None)
        / len(valid_items)
        if valid_items
        else None
    )
    win_rate = (
        sum(
            1
            for item in valid_items
            if item.forward_return is not None and item.forward_return > 0
        )
        / len(valid_items)
        if valid_items
        else None
    )

    lines = [
        f"复盘区间：{report.signal_date} -> {report.end_date}",
        f"候选数量：{len(report.items)}",
        f"有效样本：{len(valid_items)}",
    ]
    if average_return is not None and win_rate is not None:
        lines.extend(
            [
                f"{report.horizon}日平均收益：{average_return * 100:.2f}%",
                f"上涨比例：{win_rate * 100:.2f}%",
            ]
        )
    else:
        lines.append(f"{report.horizon}日平均收益：数据不足")

    lines.append("明细：")
    for rank, item in enumerate(report.items, start=1):
        candidate = item.candidate
        forward_return = (
            f"{item.forward_return * 100:.2f}%"
            if item.forward_return is not None
            else "数据不足"
        )
        lines.append(
            " ".join(
                [
                    str(rank),
                    candidate.stock.symbol,
                    candidate.stock.name,
                    candidate.sector,
                    candidate.entry_assessment.state.value,
                    f"{report.horizon}日收益",
                    forward_return,
                    item.status,
                ]
            )
        )
    return "\n".join(lines)


def _validate_candidate(
    config: AppConfig,
    provider: DataProvider,
    candidate: Candidate,
    signal_date: str,
    end_date: str,
    horizon: int,
) -> ValidationItem:
    bars = provider.get_daily_bars(
        candidate.stock.symbol,
        config.windows.context_days + horizon + 10,
        as_of=end_date,
    )
    signal_indexes = [
        index for index, bar in enumerate(bars) if bar.date == signal_date
    ]
    if not signal_indexes:
        return ValidationItem(candidate, None, None, None, "缺少信号日K线")

    signal_index = signal_indexes[-1]
    forward_index = signal_index + horizon
    if forward_index >= len(bars):
        return ValidationItem(
            candidate,
            bars[signal_index].close,
            None,
            None,
            "后续K线不足",
        )

    signal_close = bars[signal_index].close
    forward_close = bars[forward_index].close
    forward_return = (
        forward_close / signal_close - 1 if signal_close else None
    )
    return ValidationItem(
        candidate,
        signal_close,
        forward_close,
        forward_return,
        "已验证",
    )
