from __future__ import annotations

from stock_selection.dashboard.calendar import is_trading_day
from stock_selection.providers.fixture_provider import FixtureProvider


def test_fixture_weekday_is_trading_day():
    provider = FixtureProvider()
    # 2026-06-18 是周四
    assert is_trading_day(provider, "2026-06-18") is True


def test_fixture_weekend_is_not_trading_day():
    provider = FixtureProvider()
    # 2026-06-20 是周六
    assert is_trading_day(provider, "2026-06-20") is False


def test_provider_without_calendar_falls_back_to_weekday():
    class Bare:
        pass

    # 没有 get_trading_days 的 provider，退化为「周一到周五即交易日」
    assert is_trading_day(Bare(), "2026-06-18") is True
    assert is_trading_day(Bare(), "2026-06-20") is False
