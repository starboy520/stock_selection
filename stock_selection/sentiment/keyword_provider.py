from __future__ import annotations

from datetime import date

from stock_selection.config import SentimentConfig
from stock_selection.models import NewsItem, SentimentResult


class KeywordSentimentProvider:
    def __init__(self, config: SentimentConfig) -> None:
        self._config = config

    def score(
        self,
        sector: str,
        news: list[NewsItem],
        as_of: str,
    ) -> SentimentResult:
        if not self._config.enabled or self._config.mode == "off":
            return SentimentResult(score=0, reasons=["情绪模块关闭"])

        score = 0.0
        evidence: list[str] = []
        reasons: list[str] = []

        for item in news:
            multiplier = _freshness_multiplier(item.date, as_of)
            if multiplier == 0:
                continue
            if not self._is_related(sector, item.title):
                continue

            positive_hits = [
                keyword
                for keyword in self._config.positive_keywords
                if keyword in item.title
            ]
            negative_hits = [
                keyword
                for keyword in self._config.negative_keywords
                if keyword in item.title
            ]

            if positive_hits:
                score += self._config.max_weight * len(positive_hits) * multiplier
                evidence.append(item.title)
                reasons.append(f"新闻情绪证据：{item.title}")
            if negative_hits:
                score -= self._config.max_weight * len(negative_hits) * multiplier
                if item.title not in evidence:
                    evidence.append(item.title)
                reasons.append(f"新闻情绪证据：{item.title}")

        return SentimentResult(
            score=round(max(0.0, min(100.0, score)), 2),
            evidence=evidence,
            reasons=reasons,
        )

    def _is_related(self, sector: str, title: str) -> bool:
        related_terms = [sector[:2], sector]
        if sector == "被动元件":
            related_terms.append("MLCC")
        if sector == "机器人":
            related_terms.append("机器人")

        return any(term and term in title for term in related_terms)


def _freshness_multiplier(news_date: str, as_of: str) -> float:
    days_old = (date.fromisoformat(as_of) - date.fromisoformat(news_date)).days
    if days_old < 0 or days_old > 7:
        return 0.0
    if days_old <= 1:
        return 1.0
    if days_old <= 3:
        return 0.7
    return 0.3
