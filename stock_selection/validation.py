from __future__ import annotations

from dataclasses import dataclass, field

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
    max_forward_return: float | None
    wide_success: bool | None
    target_success: bool | None
    status: str


@dataclass(frozen=True)
class ValidationReport:
    signal_date: str
    end_date: str
    horizon: int
    items: list[ValidationItem]
    target_return: float = 0.03
    group_by: list[str] = field(default_factory=list)


def validate_selection(
    config: AppConfig,
    provider: DataProvider,
    signal_date: str,
    end_date: str,
    horizon: int,
    allow_missing_sector: bool = False,
    target_return: float = 0.03,
    group_by: list[str] | None = None,
) -> ValidationReport:
    candidates = run_selection(
        config,
        provider,
        date=signal_date,
        allow_missing_sector=allow_missing_sector,
    )
    items = [
        _validate_candidate(
            config,
            provider,
            candidate,
            signal_date,
            end_date,
            horizon,
            target_return,
        )
        for candidate in candidates
    ]
    return ValidationReport(
        signal_date=signal_date,
        end_date=end_date,
        horizon=horizon,
        items=items,
        target_return=target_return,
        group_by=group_by or [],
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
    wide_success_rate = _success_rate(valid_items, "wide_success")
    target_success_rate = _success_rate(valid_items, "target_success")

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
                f"宽松成功率：{wide_success_rate * 100:.2f}%",
                "目标成功率"
                f"(>={report.target_return * 100:.2f}%)："
                f"{target_success_rate * 100:.2f}%",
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
    if report.group_by:
        lines.extend(_render_group_sections(report, valid_items))
    return "\n".join(lines)


def build_signal_samples(report: ValidationReport) -> dict:
    return {
        "schema_version": 1,
        "type": "signal_validation_samples",
        "signal_date": report.signal_date,
        "end_date": report.end_date,
        "horizon": report.horizon,
        "target_return": report.target_return,
        "samples": [_sample_payload(item) for item in report.items],
    }


def _validate_candidate(
    config: AppConfig,
    provider: DataProvider,
    candidate: Candidate,
    signal_date: str,
    end_date: str,
    horizon: int,
    target_return: float,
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
        return ValidationItem(
            candidate,
            None,
            None,
            None,
            None,
            None,
            None,
            "缺少信号日K线",
        )

    signal_index = signal_indexes[-1]
    forward_index = signal_index + horizon
    if forward_index >= len(bars):
        return ValidationItem(
            candidate,
            bars[signal_index].close,
            None,
            None,
            None,
            None,
            None,
            "后续K线不足",
        )

    signal_close = bars[signal_index].close
    forward_close = bars[forward_index].close
    forward_return = forward_close / signal_close - 1 if signal_close else None
    forward_window = bars[signal_index + 1 : forward_index + 1]
    max_forward_return = (
        max(bar.high for bar in forward_window) / signal_close - 1
        if signal_close and forward_window
        else None
    )
    return ValidationItem(
        candidate,
        signal_close,
        forward_close,
        forward_return,
        max_forward_return,
        forward_return is not None and forward_return > 0,
        max_forward_return is not None and max_forward_return >= target_return,
        "已验证",
    )


def _success_rate(items: list[ValidationItem], field_name: str) -> float:
    samples = [
        getattr(item, field_name)
        for item in items
        if getattr(item, field_name) is not None
    ]
    return sum(1 for value in samples if value) / len(samples) if samples else 0.0


def _render_group_sections(
    report: ValidationReport,
    valid_items: list[ValidationItem],
) -> list[str]:
    lines: list[str] = []
    for field_name in report.group_by:
        label = _group_label(field_name)
        if label is None:
            continue
        grouped: dict[str, list[ValidationItem]] = {}
        for item in valid_items:
            grouped.setdefault(_group_value(item, field_name), []).append(item)
        lines.append(f"{label}：")
        for value, items in sorted(
            grouped.items(),
            key=lambda entry: (-len(entry[1]), entry[0]),
        ):
            average_return = sum(
                item.forward_return for item in items if item.forward_return is not None
            ) / len(items)
            lines.append(
                " ".join(
                    [
                        value,
                        f"样本{len(items)}",
                        f"宽松成功率{_success_rate(items, 'wide_success') * 100:.2f}%",
                        f"目标成功率{_success_rate(items, 'target_success') * 100:.2f}%",
                        f"平均收益{average_return * 100:.2f}%",
                    ]
                )
            )
    return lines


def _group_label(field_name: str) -> str | None:
    return {
        "entry_state": "按入场状态",
        "leader_type": "按龙头类型",
        "sector": "按板块",
    }.get(field_name)


def _group_value(item: ValidationItem, field_name: str) -> str:
    candidate = item.candidate
    if field_name == "entry_state":
        return candidate.entry_assessment.state.value
    if field_name == "leader_type":
        return candidate.leader_type.value
    if field_name == "sector":
        return candidate.sector
    return "未知"


def _sample_payload(item: ValidationItem) -> dict:
    candidate = item.candidate
    return {
        "symbol": candidate.stock.symbol,
        "name": candidate.stock.name,
        "sector": candidate.sector,
        "entry_state": candidate.entry_assessment.state.value,
        "leader_type": candidate.leader_type.value,
        "composite_score": candidate.composite_score,
        "sector_score": candidate.sector_score,
        "trend_score": candidate.trend_score,
        "leader_score": candidate.leader_score,
        "sentiment_score": candidate.sentiment_score,
        "shape_risk_score": candidate.risk_score,
        "signal_close": item.signal_close,
        "forward_close": item.forward_close,
        "forward_return": item.forward_return,
        "max_forward_return": item.max_forward_return,
        "wide_success": item.wide_success,
        "target_success": item.target_success,
        "status": item.status,
    }
