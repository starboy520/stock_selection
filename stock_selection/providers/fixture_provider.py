from __future__ import annotations

from stock_selection.models import DailyBar, NewsItem, Stock
from stock_selection.providers.fixture_data import (
    FIXTURE_NEWS,
    FIXTURE_SECTOR_RETURN_DATES,
    FIXTURE_SECTOR_RETURNS,
    FIXTURE_SECTORS,
    FIXTURE_STOCKS,
    make_bars,
)


class FixtureProvider:
    def __init__(self) -> None:
        amounts = {
            "000001": 3_000_000_000,
            "000002": 1_200_000_000,
            "300001": 1_600_000_000,
        }
        self._bars = {
            stock.symbol: make_bars(
                start=10 + index * 3,
                step=0.2 + index * 0.03,
                amount=amounts.get(stock.symbol, 500_000_000),
            )
            for index, stock in enumerate(FIXTURE_STOCKS)
        }

    def get_stocks(self) -> list[Stock]:
        return list(FIXTURE_STOCKS)

    def get_daily_bars(
        self,
        symbol: str,
        lookback_days: int,
        as_of: str | None = None,
    ) -> list[DailyBar]:
        bars = self._bars.get(symbol, [])
        if as_of is not None:
            matching_indexes = [
                index for index, bar in enumerate(bars) if bar.date == as_of
            ]
            if not matching_indexes:
                return []
            bars = bars[: matching_indexes[-1] + 1]
        return bars[-lookback_days:]

    def get_sector_membership(self) -> dict[str, str]:
        return dict(FIXTURE_SECTORS)

    def get_sector_returns(
        self,
        lookback_days: int,
        as_of: str | None = None,
    ) -> dict[str, list[float]]:
        sector_returns = FIXTURE_SECTOR_RETURNS
        if as_of is not None:
            matching_indexes = [
                index
                for index, return_date in enumerate(FIXTURE_SECTOR_RETURN_DATES)
                if return_date == as_of
            ]
            if not matching_indexes:
                return {}
            end = matching_indexes[-1] + 1
            sector_returns = {
                sector: returns[:end]
                for sector, returns in FIXTURE_SECTOR_RETURNS.items()
            }

        return {
            sector: returns[-lookback_days:]
            for sector, returns in sector_returns.items()
        }

    def get_news(self, date: str) -> list[NewsItem]:
        return [item for item in FIXTURE_NEWS if item.date <= date]

    def get_trading_days(self, start: str, end: str) -> list[str]:
        from datetime import date, timedelta

        start_date = date.fromisoformat(start)
        end_date = date.fromisoformat(end)
        days: list[str] = []
        current = start_date
        while current <= end_date:
            if current.weekday() < 5:
                days.append(current.isoformat())
            current += timedelta(days=1)
        return days
