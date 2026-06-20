from __future__ import annotations

from stock_selection.models import ScoreResult


def _bound_score(score: float) -> float:
    return round(max(0.0, min(100.0, score)), 2)


def score_sector(sector: str, returns: list[float]) -> ScoreResult:
    if len(returns) < 5:
        return ScoreResult(score=0, reasons=[f"{sector} 板块数据不足"])

    short_return = sum(returns[-5:])
    trend_window = returns[-20:] if len(returns) >= 20 else returns
    trend_return = sum(trend_window)
    score = _bound_score(50 + short_return * 800 + trend_return * 200)

    reasons = []
    if short_return > 0:
        reasons.append(f"{sector} 近 5 日表现较强")
    else:
        reasons.append(f"{sector} 近 5 日表现偏弱")

    trend_label = "20 日趋势" if len(returns) >= 20 else "阶段趋势"
    if trend_return > 0:
        reasons.append(f"{sector} {trend_label}向上")
    else:
        reasons.append(f"{sector} {trend_label}偏弱")

    return ScoreResult(score=score, reasons=reasons)
