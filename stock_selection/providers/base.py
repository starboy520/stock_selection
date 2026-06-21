from __future__ import annotations

from typing import Protocol

from stock_selection.models import DailyBar, NewsItem, Stock


class DataProvider(Protocol):
    def get_stocks(self) -> list[Stock]:
        ...

    def get_daily_bars(
        self,
        symbol: str,
        lookback_days: int,
        as_of: str | None = None,
    ) -> list[DailyBar]:
        ...

    def get_sector_membership(self) -> dict[str, str]:
        ...

    def get_sector_returns(
        self,
        lookback_days: int,
        as_of: str | None = None,
    ) -> dict[str, list[float]]:
        ...

    def get_news(self, date: str) -> list[NewsItem]:
        ...

    def get_trading_days(self, start: str, end: str) -> list[str]:
        ...
