from __future__ import annotations

from stock_selection.config import AppConfig
from stock_selection.models import Stock
from stock_selection.providers.base import DataProvider


def build_universe(
    config: AppConfig,
    provider: DataProvider,
    as_of: str | None = None,
) -> list[Stock]:
    include_boards = set(config.universe.include_boards)
    exclude_boards = set(config.universe.exclude_boards)
    result: list[Stock] = []

    for stock in provider.get_stocks():
        if stock.board.value not in include_boards:
            continue
        if stock.board.value in exclude_boards:
            continue
        if stock.is_st or stock.is_suspended:
            continue

        bars = provider.get_daily_bars(
            stock.symbol,
            lookback_days=config.windows.context_days,
            as_of=as_of,
        )
        if len(bars) < config.windows.context_days:
            continue
        if bars[-1].amount < config.universe.min_amount:
            continue

        result.append(stock)

    return result
