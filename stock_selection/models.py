from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Board(str, Enum):
    MAIN = "main"
    GEM = "gem"
    STAR = "star"
    BSE = "bse"


class LeaderType(str, Enum):
    LEADER = "龙头"
    NEAR_LEADER = "准龙头"
    FOLLOWER = "跟随股"


class EntryState(str, Enum):
    BREAKOUT_EXTENSION = "突破延续观察"
    STRONG_CONSOLIDATION = "强势横盘观察"
    WAIT_FOR_MA5_PULLBACK = "等待5日线回踩"
    WAIT_FOR_MA10_PULLBACK = "等待10日线回踩"
    HIGH_ACCELERATION_RISK = "高位加速风险"
    HIGH_POSITION_RISK = "高位风险"
    WATCH = "可观察"
    AVOID = "不建议介入"


@dataclass(frozen=True)
class Stock:
    symbol: str
    name: str
    board: Board
    is_st: bool = False
    is_suspended: bool = False


@dataclass(frozen=True)
class DailyBar:
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: float


@dataclass(frozen=True)
class NewsItem:
    date: str
    title: str
    source: str


@dataclass(frozen=True)
class DailyBasic:
    turnover_rate: float | None = None
    total_mv: float | None = None


@dataclass(frozen=True)
class MoneyFlow:
    net_mf_amount: float | None = None


@dataclass(frozen=True)
class StockLimit:
    up_limit: float | None = None
    down_limit: float | None = None


@dataclass(frozen=True)
class TopListItem:
    reason: str = ""
    amount: float | None = None


@dataclass(frozen=True)
class HotRank:
    rank: int | None = None
    pct_change: float | None = None


@dataclass(frozen=True)
class ScoreResult:
    score: float
    reasons: list[str] = field(default_factory=list)
    risk_notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class LeaderResult:
    score: float
    leader_type: LeaderType
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SentimentResult:
    score: float
    evidence: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class WatchPlan:
    observation_conditions: list[str]
    risk_lines: list[str]
    invalidation_conditions: list[str]


@dataclass(frozen=True)
class EntryAssessment:
    state: EntryState
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Candidate:
    stock: Stock
    sector: str
    composite_score: float
    sector_score: float
    trend_score: float
    leader_score: float
    leader_type: LeaderType
    sentiment_score: float
    risk_score: float
    reasons: list[str]
    risk_notes: list[str]
    watch_plan: WatchPlan
    entry_assessment: EntryAssessment
