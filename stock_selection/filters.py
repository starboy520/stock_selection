from __future__ import annotations

from stock_selection.models import DailyBar, ScoreResult


def _average(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def score_risk(bars: list[DailyBar]) -> ScoreResult:
    if len(bars) < 20:
        return ScoreResult(
            score=0,
            risk_notes=["历史数据不足，风险偏高"],
        )

    score = 100.0
    risk_notes: list[str] = []

    close = bars[-1].close
    close_10_days_ago = bars[-11].close if len(bars) >= 11 else bars[0].close
    ten_day_return = (
        close / close_10_days_ago - 1 if close_10_days_ago else 0.0
    )
    high20 = max(bar.high for bar in bars[-20:])
    drawdown_from_high20 = high20 / close - 1 if close else 0.0
    volume5 = _average([bar.volume for bar in bars[-5:]])
    volume20 = _average([bar.volume for bar in bars[-20:]])
    volume_ratio = volume5 / volume20 if volume20 else 0.0

    if ten_day_return > 0.18:
        score -= 25
        risk_notes.append("近 10 日涨幅较高，注意短线过热")
    elif ten_day_return > 0.10:
        score -= 12
        risk_notes.append("近 10 日涨幅偏高")

    if volume_ratio > 2.5:
        score -= 20
        risk_notes.append("成交量异常放大")
    elif volume_ratio > 1.8:
        score -= 10
        risk_notes.append("成交量快速放大")

    if drawdown_from_high20 > 0.15:
        score -= 25
        risk_notes.append("距近 20 日高点回撤较大")
    elif drawdown_from_high20 > 0.08:
        score -= 12
        risk_notes.append("距近 20 日高点已有回撤")

    return ScoreResult(
        score=round(max(0.0, min(100.0, score)), 2),
        risk_notes=risk_notes,
    )
