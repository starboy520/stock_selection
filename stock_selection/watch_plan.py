from __future__ import annotations

from stock_selection.models import DailyBar, LeaderType, ScoreResult, WatchPlan


def generate_watch_plan(
    bars: list[DailyBar],
    sector_rank_limit: int,
    leader_type: LeaderType,
    trend: ScoreResult,
    risk: ScoreResult,
    leader_reasons: list[str] | None = None,
) -> WatchPlan:
    if not bars:
        raise ValueError("bars must not be empty")

    recent_bars = bars[-20:]
    high20 = max(bar.high for bar in recent_bars)
    low_candidate_day = bars[-1].low
    ma20 = sum(bar.close for bar in recent_bars) / len(recent_bars)

    observation_conditions = [
        f"若放量突破近 20 日高点 {high20:.2f}，继续关注趋势延续",
        f"若回踩 20 日均线 {ma20:.2f} 附近且缩量企稳，继续保留候选资格",
    ]
    if leader_type == LeaderType.LEADER:
        observation_conditions.append("继续观察其是否保持板块带动性")
    elif leader_type == LeaderType.NEAR_LEADER:
        observation_conditions.append("继续观察其是否从准龙头走向板块核心")

    risk_lines = [
        f"跌破候选日低点 {low_candidate_day:.2f} 时，候选逻辑转弱",
        f"跌破 20 日均线 {ma20:.2f} 时，趋势确认失败",
    ]
    invalidation_conditions = [f"所属板块强度跌出前 {sector_rank_limit}%"]
    if leader_reasons and any("无法判断龙头" in reason for reason in leader_reasons):
        invalidation_conditions.append("板块可比成员数据恢复后，仍无法体现相对强度")
    else:
        invalidation_conditions.append("板块龙头明显走弱，后排股票不再跟涨")
    invalidation_conditions.extend(
        [
            "情绪利好出现后，价格和成交量不再确认",
            *risk.risk_notes,
        ]
    )

    return WatchPlan(
        observation_conditions=observation_conditions,
        risk_lines=risk_lines,
        invalidation_conditions=invalidation_conditions,
    )
