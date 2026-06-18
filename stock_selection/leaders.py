from __future__ import annotations

from stock_selection.models import LeaderResult, LeaderType
from stock_selection.providers.base import DataProvider


def _five_day_return(symbol: str, provider: DataProvider) -> float:
    bars = provider.get_daily_bars(symbol, 6)
    if len(bars) < 2 or bars[0].close == 0:
        return 0.0
    return bars[-1].close / bars[0].close - 1


def _latest_amount(symbol: str, provider: DataProvider) -> float:
    bars = provider.get_daily_bars(symbol, 1)
    if not bars:
        return 0.0
    return bars[-1].amount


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


def score_leader(
    symbol: str,
    sector_members: list[str],
    provider: DataProvider,
) -> LeaderResult:
    if symbol not in sector_members:
        sector_members = [*sector_members, symbol]

    metrics = {
        member: {
            "return": _five_day_return(member, provider),
            "amount": _latest_amount(member, provider),
        }
        for member in sector_members
    }
    total = len(metrics)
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
