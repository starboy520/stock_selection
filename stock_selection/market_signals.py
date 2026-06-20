from __future__ import annotations

from typing import Any

from stock_selection.models import DailyBar, SentimentResult


def score_market_signals(
    symbol: str,
    provider: Any,
    as_of: str,
    bars: list[DailyBar],
) -> SentimentResult:
    score = 0.0
    reasons: list[str] = []

    daily_basic = _provider_map(provider, "get_daily_basic", as_of).get(symbol)
    if daily_basic and daily_basic.turnover_rate is not None:
        turnover = daily_basic.turnover_rate
        if 2 <= turnover <= 12:
            score += 12
            reasons.append(f"换手率 {turnover:.2f}%，活跃度适中")
        elif 12 < turnover <= 20:
            score += 6
            reasons.append(f"换手率 {turnover:.2f}%，短线关注度较高")

    limits = _provider_map(provider, "get_stock_limits", as_of).get(symbol)
    latest_close = bars[-1].close if bars else None
    if limits and latest_close is not None and limits.up_limit:
        if latest_close >= limits.up_limit * 0.999:
            score += 24
            reasons.append("收盘接近涨停价，短线强度突出")

    moneyflow = _provider_map(provider, "get_moneyflow", as_of).get(symbol)
    if moneyflow and moneyflow.net_mf_amount is not None:
        if moneyflow.net_mf_amount > 0:
            score += 18
            reasons.append("主力资金净流入")
        elif moneyflow.net_mf_amount < 0:
            reasons.append("主力资金净流出，情绪确认不足")

    top_list = _provider_map(provider, "get_top_list", as_of).get(symbol)
    if top_list:
        score += 18
        if top_list.reason:
            reasons.append(f"进入龙虎榜：{top_list.reason}")
        else:
            reasons.append("进入龙虎榜")

    hot_rank = _provider_map(provider, "get_hot_ranks", as_of).get(symbol)
    if hot_rank and hot_rank.rank is not None:
        if hot_rank.rank <= 20:
            score += 28
            reasons.append(f"同花顺热榜排名第 {hot_rank.rank}")
        elif hot_rank.rank <= 50:
            score += 18
            reasons.append(f"同花顺热榜排名第 {hot_rank.rank}")
        elif hot_rank.rank <= 100:
            score += 10
            reasons.append(f"同花顺热榜排名第 {hot_rank.rank}")

    return SentimentResult(
        score=round(min(100.0, score), 2),
        reasons=reasons,
    )


def _provider_map(provider: Any, method_name: str, as_of: str) -> dict:
    method = getattr(provider, method_name, None)
    if method is None:
        return {}
    try:
        return method(as_of)
    except RuntimeError:
        return {}
