from __future__ import annotations

from stock_selection.models import LeaderResult, LeaderType
from stock_selection.providers.base import DataProvider


def _period_return(
    symbol: str,
    provider: DataProvider,
    days: int,
    as_of: str | None = None,
) -> float | None:
    bars = provider.get_daily_bars(symbol, days + 1, as_of=as_of)
    if len(bars) < days + 1 or bars[0].close == 0:
        return None
    return bars[-1].close / bars[0].close - 1


def _rank_score(rank_index: int, total: int) -> float:
    if total <= 1:
        return 100.0
    return (total - rank_index - 1) / (total - 1) * 100


def _leader_type(score: float) -> LeaderType:
    if score >= 85:
        return LeaderType.LEADER
    if score >= 60:
        return LeaderType.NEAR_LEADER
    return LeaderType.FOLLOWER


def _follower_with_reason(reason: str) -> LeaderResult:
    return LeaderResult(
        score=0,
        leader_type=LeaderType.FOLLOWER,
        reasons=[reason],
    )


def _member_metrics(
    symbol: str,
    provider: DataProvider,
    as_of: str | None = None,
) -> dict[str, float] | None:
    bars = provider.get_daily_bars(symbol, 6, as_of=as_of)
    if len(bars) < 6:
        return None

    five_day_return = _period_return(symbol, provider, days=5, as_of=as_of)
    if five_day_return is None:
        return None

    return {
        "return": five_day_return,
        "amount": bars[-1].amount,
    }


def score_leader(
    symbol: str,
    sector_members: list[str],
    provider: DataProvider,
    as_of: str | None = None,
) -> LeaderResult:
    if not sector_members:
        return _follower_with_reason("板块成员数据不足，无法判断龙头")

    if symbol not in sector_members:
        return _follower_with_reason(f"{symbol} 不在板块成员中，龙头数据不足")

    if _member_metrics(symbol, provider, as_of=as_of) is None:
        return _follower_with_reason(f"{symbol} 历史数据不足，无法判断龙头")

    metrics = {
        member: member_metrics
        for member in sector_members
        if (member_metrics := _member_metrics(member, provider, as_of=as_of))
        is not None
    }
    total = len(metrics)
    if total < 2:
        return _follower_with_reason("板块有效可比成员不足，无法判断龙头")

    return_ranks = {
        member: index
        for index, member in enumerate(
            sorted(metrics, key=lambda item: metrics[item]["return"], reverse=True)
        )
    }
    amount_ranks = {
        member: index
        for index, member in enumerate(
            sorted(metrics, key=lambda item: metrics[item]["amount"], reverse=True)
        )
    }

    return_score = _rank_score(return_ranks[symbol], total)
    amount_score = _rank_score(amount_ranks[symbol], total)
    score = round(return_score * 0.6 + amount_score * 0.4, 2)

    reasons = [
        f"板块成员 5 日涨幅排名第 {return_ranks[symbol] + 1}/{total}",
        f"板块成员成交额排名第 {amount_ranks[symbol] + 1}/{total}",
    ]
    return LeaderResult(
        score=score,
        leader_type=_leader_type(score),
        reasons=reasons,
    )
