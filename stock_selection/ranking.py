from __future__ import annotations

from stock_selection.config import AppConfig
from stock_selection.entry import assess_entry_state
from stock_selection.filters import score_risk
from stock_selection.leaders import score_leader
from stock_selection.market_signals import score_market_signals
from stock_selection.models import Candidate, LeaderResult, LeaderType, ScoreResult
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
    allow_missing_sector: bool = False,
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
        if sector is None and not allow_missing_sector:
            continue
        if sector is None:
            sector = "未分板块"
        sector_members.setdefault(sector, []).append(stock.symbol)

    candidates: list[Candidate] = []
    for stock in universe:
        sector = membership.get(stock.symbol)
        missing_sector = sector is None or sector not in sector_returns
        if missing_sector and not allow_missing_sector:
            continue
        if sector is None:
            sector = "未分板块"
        bars = provider.get_daily_bars(
            stock.symbol,
            config.windows.context_days,
            as_of=date,
        )

        sector_result = (
            ScoreResult(score=0, reasons=["板块数据缺失，按趋势候选降级评估"])
            if missing_sector
            else score_sector(sector, sector_returns[sector])
        )
        trend_result = score_trend(bars)
        leader_result = (
            LeaderResult(
                score=0,
                leader_type=LeaderType.FOLLOWER,
                reasons=["板块数据缺失，无法判断龙头"],
            )
            if missing_sector
            else score_leader(
                stock.symbol,
                sector_members[sector],
                provider,
                as_of=date,
            )
        )
        keyword_sentiment = sentiment_provider.score(sector, news, date)
        market_signals = None
        if config.sentiment.enabled and config.sentiment.mode != "off":
            market_signals = score_market_signals(stock.symbol, provider, date, bars)
        sentiment_score = round(
            min(
                100.0,
                keyword_sentiment.score
                + (market_signals.score if market_signals else 0),
            ),
            2,
        )
        risk_result = score_risk(bars)
        watch_plan = generate_watch_plan(
            bars,
            30,
            leader_result.leader_type,
            trend_result,
            risk_result,
            leader_reasons=leader_result.reasons,
        )
        entry_assessment = assess_entry_state(bars, trend_result, risk_result)

        composite_score = round(
            sector_result.score * weights["sector"]
            + trend_result.score * weights["trend"]
            + leader_result.score * weights["leader"]
            + sentiment_score * weights["sentiment"]
            + risk_result.score * weights["risk"],
            2,
        )
        reasons = [
            *sector_result.reasons,
            *leader_result.reasons,
            *trend_result.reasons,
            *keyword_sentiment.reasons,
            *(market_signals.reasons if market_signals else []),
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
                sentiment_score=sentiment_score,
                risk_score=risk_result.score,
                reasons=reasons,
                risk_notes=risk_result.risk_notes,
                watch_plan=watch_plan,
                entry_assessment=entry_assessment,
            )
        )

    return sorted(
        candidates,
        key=lambda candidate: candidate.composite_score,
        reverse=True,
    )[: config.output.top_n]
