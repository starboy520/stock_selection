from stock_selection.config import load_config
from stock_selection.entry import assess_entry_state
from stock_selection.filters import score_risk
from stock_selection.leaders import score_leader
from stock_selection.models import DailyBar, EntryState, LeaderType, NewsItem
from stock_selection.providers.fixture_data import make_bars
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.sectors import score_sector
from stock_selection.sentiment.keyword_provider import KeywordSentimentProvider
from stock_selection.trend import score_trend


class FiveBarProvider:
    def __init__(self) -> None:
        self._bars = {
            "000001": make_bars(start=10, step=0.2, days=5, amount=3_000_000_000),
            "000002": make_bars(start=8, step=0.1, days=5, amount=1_000_000_000),
        }

    def get_daily_bars(
        self,
        symbol: str,
        lookback_days: int,
        as_of: str | None = None,
    ) -> list[DailyBar]:
        return self._bars.get(symbol, [])[-lookback_days:]


def test_sector_scoring_rewards_recent_strength():
    provider = FixtureProvider()

    result = score_sector("被动元件", provider.get_sector_returns(20)["被动元件"])

    assert result.score > 80
    assert any("近 5 日" in reason for reason in result.reasons)


def test_sector_scoring_uses_available_trend_window_reason_for_short_history():
    result = score_sector("测试板块", [0.01, 0.02, 0.01, 0.02, 0.01])

    assert any("近 5 日" in reason for reason in result.reasons)
    assert not any("20 日" in reason for reason in result.reasons)
    assert any("阶段趋势" in reason for reason in result.reasons)


def test_leader_scoring_classifies_leader_and_follower():
    provider = FixtureProvider()
    sector_members = ["000001", "000002"]

    leader = score_leader("000001", sector_members, provider)
    follower = score_leader("000002", sector_members, provider)

    assert leader.leader_type == LeaderType.LEADER
    assert leader.score > follower.score
    assert follower.leader_type in {LeaderType.NEAR_LEADER, LeaderType.FOLLOWER}


def test_leader_scoring_rejects_missing_or_empty_sector_data():
    provider = FixtureProvider()

    empty_sector = score_leader("999999", [], provider)
    missing_member = score_leader("999999", ["000001", "000002"], provider)
    short_history = score_leader("999999", ["999999"], provider)

    assert empty_sector.score == 0
    assert empty_sector.leader_type == LeaderType.FOLLOWER
    assert any("数据不足" in reason for reason in empty_sector.reasons)
    assert missing_member.score == 0
    assert missing_member.leader_type == LeaderType.FOLLOWER
    assert any("不在板块成员" in reason for reason in missing_member.reasons)
    assert short_history.score == 0
    assert short_history.leader_type == LeaderType.FOLLOWER
    assert any("历史数据不足" in reason for reason in short_history.reasons)


def test_leader_scoring_requires_two_valid_comparable_members():
    provider = FixtureProvider()

    missing_peer = score_leader("000001", ["000001", "999999"], provider)
    no_peer = score_leader("000001", ["000001"], provider)

    assert missing_peer.score == 0
    assert missing_peer.leader_type == LeaderType.FOLLOWER
    assert any("可比成员不足" in reason for reason in missing_peer.reasons)
    assert no_peer.score == 0
    assert no_peer.leader_type == LeaderType.FOLLOWER
    assert any("可比成员不足" in reason for reason in no_peer.reasons)


def test_leader_scoring_requires_six_bars_for_true_five_day_return():
    result = score_leader("000001", ["000001", "000002"], FiveBarProvider())

    assert result.score == 0
    assert result.leader_type == LeaderType.FOLLOWER
    assert any("历史数据不足" in reason for reason in result.reasons)


def test_leader_scoring_can_classify_fixture_member_as_near_leader():
    provider = FixtureProvider()
    sector_members = ["000001", "000002", "300001", "688001", "430001"]

    result = score_leader("000002", sector_members, provider)

    assert result.leader_type == LeaderType.NEAR_LEADER
    assert 60 <= result.score < 85


def test_trend_scoring_rewards_price_above_moving_averages():
    provider = FixtureProvider()

    result = score_trend(provider.get_daily_bars("000001", 60))

    assert result.score >= 80
    assert any("5 日" in reason for reason in result.reasons)
    assert any("10 日" in reason for reason in result.reasons)
    assert any("20 日" in reason for reason in result.reasons)


def test_trend_scoring_prioritizes_short_term_moving_average():
    bars = make_bars(start=30, step=-0.2, days=50)
    bars.extend(make_bars(start=19.5, step=0.1, days=10))

    result = score_trend(bars)

    assert any("股价站上 5 日均线" in reason for reason in result.reasons)
    assert any("5 日均线向上" in reason for reason in result.reasons)
    assert not any("股价站上 60 日均线" in reason for reason in result.reasons)
    assert result.score >= 60


def test_keyword_sentiment_scores_positive_evidence():
    config = load_config("config.yaml")
    provider = FixtureProvider()
    sentiment = KeywordSentimentProvider(config.sentiment)

    result = sentiment.score("被动元件", provider.get_news("2026-06-18"), "2026-06-18")

    assert result.score > 0
    assert result.evidence == ["MLCC涨价带动被动元件景气度提升"]


def test_keyword_sentiment_ignores_news_older_than_seven_days():
    config = load_config("config.yaml")
    sentiment = KeywordSentimentProvider(config.sentiment)
    old_news = [
        NewsItem(
            date="2026-06-10",
            title="MLCC涨价带动被动元件景气度提升",
            source="fixture",
        )
    ]

    result = sentiment.score("被动元件", old_news, "2026-06-18")

    assert result.score == 0
    assert result.evidence == []


def test_keyword_sentiment_decays_recent_news_weight():
    config = load_config("config.yaml")
    sentiment = KeywordSentimentProvider(config.sentiment)
    recent_news = [
        NewsItem(
            date="2026-06-15",
            title="MLCC涨价带动被动元件景气度提升",
            source="fixture",
        )
    ]

    result = sentiment.score("被动元件", recent_news, "2026-06-18")

    assert 0 < result.score < 20


def test_risk_scoring_warns_on_overheat_without_hard_excluding():
    provider = FixtureProvider()

    result = score_risk(provider.get_daily_bars("000001", 60))

    assert 0 <= result.score <= 100
    assert isinstance(result.risk_notes, list)


def test_risk_scoring_marks_insufficient_history_as_high_risk():
    result = score_risk(make_bars(start=10, step=0.1, days=10))

    assert result.score == 0
    assert result.risk_notes == ["历史数据不足，风险偏高"]


def test_risk_scoring_penalizes_overheat_and_drawdown():
    bars = [
        DailyBar(
            date=f"2026-06-{day + 1:02d}",
            open=10 + day,
            high=10 + day + 0.5,
            low=10 + day - 0.5,
            close=10 + day,
            volume=100_000_000,
            amount=1_000_000_000,
        )
        for day in range(10)
    ]
    bars.append(
        DailyBar(
            date="2026-06-11",
            open=20,
            high=28,
            low=19,
            close=25,
            volume=100_000_000,
            amount=1_000_000_000,
        )
    )
    bars.extend(
        DailyBar(
            date=f"2026-06-{day:02d}",
            open=23,
            high=24,
            low=21,
            close=22,
            volume=100_000_000,
            amount=1_000_000_000,
        )
        for day in range(12, 21)
    )

    result = score_risk(bars)

    assert result.score < 100
    assert any("近 10 日涨幅" in note for note in result.risk_notes)
    assert any("回撤" in note for note in result.risk_notes)


def test_entry_state_marks_recent_breakout_as_extension_watch():
    bars = make_bars(start=10, step=0.12, days=59)
    bars.append(
        DailyBar(
            date="2026-06-18",
            open=17.6,
            high=18.2,
            low=17.0,
            close=18.0,
            volume=180_000_000,
            amount=2_000_000_000,
        )
    )

    result = assess_entry_state(
        bars,
        trend_result=score_trend(bars),
        risk_result=score_risk(bars),
    )

    assert result.state == EntryState.BREAKOUT_EXTENSION
    assert any("突破" in reason for reason in result.reasons)


def test_entry_state_waits_for_ma5_pullback_when_strong_but_stretched():
    bars = make_bars(start=10, step=0.08, days=50)
    bars.extend(make_bars(start=14, step=0.25, days=10))
    bars[-3] = DailyBar(
        date=bars[-3].date,
        open=bars[-3].open,
        high=bars[-1].close + 1.0,
        low=bars[-3].low,
        close=bars[-3].close,
        volume=bars[-3].volume,
        amount=bars[-3].amount,
    )

    result = assess_entry_state(
        bars,
        trend_result=score_trend(bars),
        risk_result=score_risk(bars),
    )

    assert result.state == EntryState.WAIT_FOR_MA5_PULLBACK
    assert any("回踩" in reason for reason in result.reasons)


def test_entry_state_waits_for_ma10_pullback_when_deeply_stretched():
    bars = make_bars(start=10, step=0.05, days=50)
    bars.extend(make_bars(start=12.5, step=0.6, days=10))

    result = assess_entry_state(
        bars,
        trend_result=score_trend(bars),
        risk_result=score_risk(bars),
    )

    assert result.state == EntryState.WAIT_FOR_MA10_PULLBACK
    assert any("10 日线" in reason for reason in result.reasons)


def test_entry_state_avoids_weak_or_insufficient_trends():
    bars = make_bars(start=30, step=-0.2, days=60)

    result = assess_entry_state(
        bars,
        trend_result=score_trend(bars),
        risk_result=score_risk(bars),
    )

    assert result.state == EntryState.AVOID
    assert any("趋势" in reason for reason in result.reasons)
