from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class UniverseConfig:
    include_boards: list[str]
    exclude_boards: list[str]
    min_amount: float


@dataclass(frozen=True)
class DataConfig:
    provider: str
    cache_dir: str


@dataclass(frozen=True)
class WindowConfig:
    short_days: int
    trend_days: int
    context_days: int


@dataclass(frozen=True)
class ScoringConfig:
    sector_weight: int
    trend_weight: int
    leader_weight: int
    sentiment_weight: int
    risk_weight: int


@dataclass(frozen=True)
class SentimentConfig:
    enabled: bool
    mode: str
    max_weight: int
    require_evidence: bool
    positive_keywords: list[str]
    negative_keywords: list[str]


@dataclass(frozen=True)
class OutputConfig:
    formats: list[str]
    top_n: int


@dataclass(frozen=True)
class DashboardConfig:
    data_dir: str
    port: int
    host: str
    run_hour: int
    provider: str
    allow_missing_sector: bool


@dataclass(frozen=True)
class AppConfig:
    universe: UniverseConfig
    data: DataConfig
    windows: WindowConfig
    scoring: ScoringConfig
    sentiment: SentimentConfig
    output: OutputConfig
    dashboard: DashboardConfig

    def normalized_weights(self) -> dict[str, float]:
        sector_weight = self.scoring.sector_weight
        trend_weight = self.scoring.trend_weight
        leader_weight = self.scoring.leader_weight
        sentiment_weight = self.scoring.sentiment_weight
        risk_weight = self.scoring.risk_weight

        if not self.sentiment.enabled or self.sentiment.mode == "off":
            sector_weight += sentiment_weight // 2
            trend_weight += sentiment_weight - sentiment_weight // 2
            sentiment_weight = 0

        total = (
            sector_weight
            + trend_weight
            + leader_weight
            + sentiment_weight
            + risk_weight
        )
        if total != 100:
            raise ValueError(f"Scoring weights must total 100, got {total}")

        return {
            "sector": sector_weight / 100,
            "trend": trend_weight / 100,
            "leader": leader_weight / 100,
            "sentiment": sentiment_weight / 100,
            "risk": risk_weight / 100,
        }


def parse_config(raw: dict[str, Any]) -> AppConfig:
    return AppConfig(
        universe=UniverseConfig(**raw["universe"]),
        data=DataConfig(**raw["data"]),
        windows=WindowConfig(**raw["windows"]),
        scoring=ScoringConfig(**raw["scoring"]),
        sentiment=SentimentConfig(**raw["sentiment"]),
        output=OutputConfig(**raw["output"]),
        dashboard=DashboardConfig(**raw["dashboard"]),
    )


def load_config(path: Path | str) -> AppConfig:
    raw_config = yaml.safe_load(Path(path).read_text(encoding="utf-8"))

    return parse_config(raw_config)
