from __future__ import annotations

from stock_selection.models import DailyBar, ScoreResult


def _average(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def score_trend(bars: list[DailyBar]) -> ScoreResult:
    if len(bars) < 60:
        return ScoreResult(score=0, reasons=["历史数据不足，无法计算 60 日趋势"])

    close = bars[-1].close
    ma5 = _average([bar.close for bar in bars[-5:]])
    ma10 = _average([bar.close for bar in bars[-10:]])
    ma20 = _average([bar.close for bar in bars[-20:]])
    ma60 = _average([bar.close for bar in bars[-60:]])
    previous_ma5 = _average([bar.close for bar in bars[-10:-5]])
    previous_ma10 = _average([bar.close for bar in bars[-20:-10]])
    previous_ma20 = _average([bar.close for bar in bars[-25:-5]])
    high20 = max(bar.high for bar in bars[-20:])
    volume5 = _average([bar.volume for bar in bars[-5:]])
    volume20 = _average([bar.volume for bar in bars[-20:]])
    volume_ratio = volume5 / volume20 if volume20 else 0.0

    score = 30.0
    reasons: list[str] = []

    if close > ma5:
        score += 15
        reasons.append("股价站上 5 日均线")
    if ma5 > previous_ma5:
        score += 15
        reasons.append("5 日均线向上")
    if close > ma10:
        score += 10
        reasons.append("股价站上 10 日均线")
    if ma10 > previous_ma10:
        score += 8
        reasons.append("10 日均线向上")
    if close > ma20:
        score += 8
        reasons.append("股价站上 20 日均线")
    if ma20 > previous_ma20:
        score += 6
        reasons.append("20 日均线向上")
    if close > ma60:
        score += 4
        reasons.append("股价站上 60 日均线")
    if close >= high20 * 0.95:
        score += 8
        reasons.append("股价接近近 20 日高位")
    if 1.0 <= volume_ratio <= 1.8:
        score += 6
        reasons.append("成交量温和放大")

    return ScoreResult(score=round(min(100.0, score), 2), reasons=reasons)
