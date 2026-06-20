from __future__ import annotations

from datetime import date


def is_trading_day(provider: object, day: str) -> bool:
    getter = getattr(provider, "get_trading_days", None)
    if getter is not None:
        trading_days = getter(day, day)
        return day in set(trading_days)
    return _is_weekday(day)


def _is_weekday(day: str) -> bool:
    parsed = date.fromisoformat(day)
    return parsed.weekday() < 5
