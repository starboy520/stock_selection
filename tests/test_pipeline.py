from stock_selection.config import load_config
from stock_selection.models import LeaderType
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.ranking import run_selection


def test_fixture_provider_returns_required_data():
    provider = FixtureProvider()

    stocks = provider.get_stocks()
    bars = provider.get_daily_bars("000001", lookback_days=60)
    sectors = provider.get_sector_membership()
    sector_returns = provider.get_sector_returns(lookback_days=20)
    news = provider.get_news("2026-06-18")

    assert {stock.symbol for stock in stocks} >= {"000001", "000002", "300001"}
    assert len(bars) == 60
    assert sectors["000001"] == "被动元件"
    assert "被动元件" in sector_returns
    assert any("MLCC" in item.title for item in news)


def test_leader_type_uses_plan_member_names():
    assert LeaderType.NEAR_LEADER.value == "准龙头"


def test_fixture_provider_slices_lookback_windows_from_latest_data():
    provider = FixtureProvider()

    bars = provider.get_daily_bars("000001", lookback_days=5)
    sector_returns = provider.get_sector_returns(lookback_days=20)

    assert len(bars) == 5
    assert bars == provider.get_daily_bars("000001", lookback_days=60)[-5:]
    assert len(sector_returns["被动元件"]) == 20


def test_run_selection_returns_ranked_candidates_with_reasons_and_watch_plan():
    config = load_config("config.yaml")
    provider = FixtureProvider()

    candidates = run_selection(config, provider, date="2026-06-18")

    assert candidates
    scores = [candidate.composite_score for candidate in candidates]
    assert scores == sorted(scores, reverse=True)
    assert candidates[0].stock.symbol == "000001"
    assert candidates[0].leader_type.value in {"龙头", "准龙头", "跟随股"}
    assert candidates[0].reasons
    assert candidates[0].watch_plan.observation_conditions
    assert candidates[0].watch_plan.invalidation_conditions
    assert all(
        candidate.stock.symbol not in {"688001", "430001", "000003", "000004"}
        for candidate in candidates
    )
