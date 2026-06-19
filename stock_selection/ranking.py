from __future__ import annotations

from stock_selection.config import AppConfig
from stock_selection.filters import score_risk
from stock_selection.leaders import score_leader
from stock_selection.models import Candidate
from stock_selection.providers.base import DataProvider
from stock_selection.sectors import score_sector
from stock_selection.sentiment.keyword_provider import KeywordSentimentProvider
from stock_selection.trend import score_trend
from stock_selection.universe import build_universe
from stock_selection.watch_plan import generate_watch_plan


def run_selection(
    config: AppConfig,
    provider: DataProvider,
    date: str,
) -> list[Candidate]:
    universe = build_universe(config, provider, as_of=date)
    membership = provider.get_sector_membership()
    sector_returns = provider.get_sector_returns(config.windows.trend_days, as_of=date)
    news = (
        provider.get_news(date)
        if config.sentiment.enabled and config.sentiment.mode != "off"
        else []
    )
    sentiment_provider = KeywordSentimentProvider(config.sentiment)
    weights = config.normalized_weights()

    sector_members: dict[str, list[str]] = {}
    for stock in universe:
        sector = membership.get(stock.symbol)
        if sector is None:
            continue
        sector_members.setdefault(sector, []).append(stock.symbol)

    candidates: list[Candidate] = []
    for stock in universe:
        sector = membership.get(stock.symbol)
        if sector is None or sector not in sector_returns:
            continue
        bars = provider.get_daily_bars(
            stock.symbol,
            config.windows.context_days,
            as_of=date,
        )

        sector_result = score_sector(sector, sector_returns[sector])
        trend_result = score_trend(bars)
        leader_result = score_leader(
            stock.symbol,
            sector_members[sector],
            provider,
            as_of=date,
        )
        sentiment_result = sentiment_provider.score(sector, news, date)
        risk_result = score_risk(bars)
        watch_plan = generate_watch_plan(
            bars,
            30,
            leader_result.leader_type,
            trend_result,
            risk_result,
            leader_reasons=leader_result.reasons,
        )

        composite_score = round(
            sector_result.score * weights["sector"]
            + trend_result.score * weights["trend"]
            + leader_result.score * weights["leader"]
            + sentiment_result.score * weights["sentiment"]
            + risk_result.score * weights["risk"],
            2,
        )
        reasons = [
            *sector_result.reasons,
            *leader_result.reasons,
            *trend_result.reasons,
            *sentiment_result.reasons,
        ]

        candidates.append(
            Candidate(
                stock=stock,
                sector=sector,
                composite_score=composite_score,
                sector_score=sector_result.score,
                trend_score=trend_result.score,
                leader_score=leader_result.score,
                leader_type=leader_result.leader_type,
                sentiment_score=sentiment_result.score,
                risk_score=risk_result.score,
                reasons=reasons,
                risk_notes=risk_result.risk_notes,
                watch_plan=watch_plan,
            )
        )

    return sorted(
        candidates,
        key=lambda candidate: candidate.composite_score,
        reverse=True,
    )[: config.output.top_n]
