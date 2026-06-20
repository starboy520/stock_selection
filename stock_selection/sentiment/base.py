from __future__ import annotations

from typing import Protocol

from stock_selection.models import NewsItem, SentimentResult


class SentimentProvider(Protocol):
    def score(self, sector: str, news: list[NewsItem]) -> SentimentResult:
        ...
