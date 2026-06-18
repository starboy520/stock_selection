from stock_selection.models import LeaderType
from stock_selection.providers.fixture_provider import FixtureProvider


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
