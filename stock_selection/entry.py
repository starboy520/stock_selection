from __future__ import annotations

from stock_selection.models import DailyBar, EntryAssessment, EntryState, ScoreResult


def assess_entry_state(
    bars: list[DailyBar],
    trend_result: ScoreResult,
    risk_result: ScoreResult,
) -> EntryAssessment:
    if len(bars) < 20:
        return EntryAssessment(
            state=EntryState.AVOID,
            reasons=["历史数据不足，暂不判断入场状态"],
        )

    closes = [bar.close for bar in bars]
    close = closes[-1]
    ma5 = _average(closes[-5:])
    ma10 = _average(closes[-10:])
    previous_ma5 = _average(closes[-10:-5])
    previous_high20 = max(bar.high for bar in bars[-21:-1]) if len(bars) >= 21 else 0

    above_ma5 = close > ma5
    above_ma10 = close > ma10
    ma5_up = ma5 > previous_ma5
    close_vs_ma5 = close / ma5 - 1 if ma5 else 0.0
    close_vs_ma10 = close / ma10 - 1 if ma10 else 0.0
    has_overheat_note = any(
        "涨幅较高" in note or "过热" in note for note in risk_result.risk_notes
    )

    if trend_result.score < 55 or not above_ma5 or not ma5_up:
        return EntryAssessment(
            state=EntryState.AVOID,
            reasons=["短线趋势未确认，暂不建议进入观察池前列"],
        )

    if risk_result.score < 70:
        return EntryAssessment(
            state=EntryState.HIGH_POSITION_RISK,
            reasons=["风险分偏低，优先控制高位波动风险"],
        )

    if has_overheat_note or close_vs_ma5 > 0.06 or close_vs_ma10 > 0.10:
        return EntryAssessment(
            state=EntryState.WAIT_FOR_PULLBACK,
            reasons=["强势但短线偏离均线，等待回踩 5 日线或 10 日线确认承接"],
        )

    if (
        previous_high20
        and close > previous_high20
        and trend_result.score >= 70
        and risk_result.score >= 70
    ):
        return EntryAssessment(
            state=EntryState.BREAKOUT_CONFIRMATION,
            reasons=["收盘突破近 20 日前高，趋势和风险条件同步确认"],
        )

    if above_ma5 and above_ma10 and trend_result.score >= 70:
        return EntryAssessment(
            state=EntryState.WATCH,
            reasons=["趋势保持在 5 日线和 10 日线上方，可继续观察承接力度"],
        )

    return EntryAssessment(
        state=EntryState.WATCH,
        reasons=["趋势条件部分满足，等待更明确的量价确认"],
    )


def _average(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)
