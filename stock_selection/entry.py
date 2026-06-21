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
    high20 = max(bar.high for bar in bars[-20:])
    volume5 = _average([bar.volume for bar in bars[-5:]])
    volume20 = _average([bar.volume for bar in bars[-20:]])
    volume_ratio = volume5 / volume20 if volume20 else 0.0

    above_ma5 = close > ma5
    above_ma10 = close > ma10
    ma5_up = ma5 > previous_ma5
    close_vs_ma5 = close / ma5 - 1 if ma5 else 0.0
    close_vs_ma10 = close / ma10 - 1 if ma10 else 0.0
    has_overheat_note = any(
        "涨幅较高" in note or "过热" in note for note in risk_result.risk_notes
    )
    has_volume_risk = any("成交量" in note for note in risk_result.risk_notes)

    if trend_result.score < 55 or not above_ma5 or not ma5_up:
        return EntryAssessment(
            state=EntryState.AVOID,
            reasons=["短线趋势未确认，暂不建议进入观察池前列"],
        )

    if risk_result.score < 70:
        return EntryAssessment(
            state=EntryState.HIGH_POSITION_RISK,
            reasons=["形态风险分偏低，优先控制高位波动风险"],
        )

    if has_overheat_note and (has_volume_risk or close_vs_ma5 > 0.12):
        return EntryAssessment(
            state=EntryState.HIGH_ACCELERATION_RISK,
            reasons=["短线涨幅和量能同时偏热，优先识别为高位加速风险"],
        )

    if has_overheat_note or close_vs_ma10 > 0.14:
        return EntryAssessment(
            state=EntryState.WAIT_FOR_MA10_PULLBACK,
            reasons=["短线偏离 10 日线较远，等待回踩 10 日线附近确认承接"],
        )

    if (
        previous_high20
        and close > previous_high20
        and trend_result.score >= 70
        and risk_result.score >= 70
    ):
        return EntryAssessment(
            state=EntryState.BREAKOUT_EXTENSION,
            reasons=["收盘突破近 20 日前高，继续观察突破延续质量"],
        )

    if close_vs_ma5 > 0.03:
        return EntryAssessment(
            state=EntryState.WAIT_FOR_MA5_PULLBACK,
            reasons=["强势但短线偏离 5 日线，等待回踩 5 日线附近确认承接"],
        )

    if close >= high20 * 0.97 and 0.65 <= volume_ratio < 1.0:
        return EntryAssessment(
            state=EntryState.STRONG_CONSOLIDATION,
            reasons=["价格贴近近 20 日高位且量能收缩，观察强势横盘后的方向选择"],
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
