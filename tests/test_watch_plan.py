from stock_selection.models import LeaderType, ScoreResult
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.watch_plan import generate_watch_plan


def test_watch_plan_contains_observation_and_invalidation_conditions():
    provider = FixtureProvider()
    bars = provider.get_daily_bars("000001", 60)

    plan = generate_watch_plan(
        bars,
        30,
        LeaderType.LEADER,
        ScoreResult(score=90, reasons=["股价站上 20 日均线"]),
        ScoreResult(score=90, risk_notes=[]),
    )

    assert any("突破" in item for item in plan.observation_conditions)
    assert any("20 日均线" in item for item in plan.observation_conditions)
    assert any("候选日低点" in item for item in plan.risk_lines)
    assert any("板块强度" in item for item in plan.invalidation_conditions)
    assert all(
        "买入" not in item and "卖出" not in item and "目标价" not in item
        for item in plan.observation_conditions
    )


def test_watch_plan_uses_neutral_invalidation_when_leader_data_is_insufficient():
    provider = FixtureProvider()
    bars = provider.get_daily_bars("300001", 60)

    plan = generate_watch_plan(
        bars,
        30,
        LeaderType.FOLLOWER,
        ScoreResult(score=90, reasons=["股价站上 20 日均线"]),
        ScoreResult(score=90, risk_notes=[]),
        leader_reasons=["板块有效可比成员不足，无法判断龙头"],
    )

    assert not any("板块龙头明显走弱" in item for item in plan.invalidation_conditions)
    assert any("板块可比成员数据恢复" in item for item in plan.invalidation_conditions)
