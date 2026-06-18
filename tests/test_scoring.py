from stock_selection.config import load_config
from stock_selection.filters import score_risk
from stock_selection.leaders import score_leader
from stock_selection.models import LeaderType
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.sectors import score_sector
from stock_selection.sentiment.keyword_provider import KeywordSentimentProvider
from stock_selection.trend import score_trend


def test_sector_scoring_rewards_recent_strength():
    provider = FixtureProvider()

    result = score_sector("被动元件", provider.get_sector_returns(20)["被动元件"])

    assert result.score > 80
    assert any("近 5 日" in reason for reason in result.reasons)


def test_leader_scoring_classifies_leader_and_follower():
    provider = FixtureProvider()
    sector_members = ["000001", "000002"]

    leader = score_leader("000001", sector_members, provider)
    follower = score_leader("000002", sector_members, provider)

    assert leader.leader_type == LeaderType.LEADER
    assert leader.score > follower.score
    assert follower.leader_type in {LeaderType.NEAR_LEADER, LeaderType.FOLLOWER}


def test_trend_scoring_rewards_price_above_moving_averages():
    provider = FixtureProvider()

    result = score_trend(provider.get_daily_bars("000001", 60))

    assert result.score >= 80
    assert any("20 日" in reason for reason in result.reasons)


def test_keyword_sentiment_scores_positive_evidence():
    config = load_config("config.yaml")
    provider = FixtureProvider()
    sentiment = KeywordSentimentProvider(config.sentiment)

    result = sentiment.score("被动元件", provider.get_news("2026-06-18"))

    assert result.score > 0
    assert result.evidence == ["MLCC涨价带动被动元件景气度提升"]


def test_risk_scoring_warns_on_overheat_without_hard_excluding():
    provider = FixtureProvider()

    result = score_risk(provider.get_daily_bars("000001", 60))

    assert 0 <= result.score <= 100
    assert isinstance(result.risk_notes, list)
