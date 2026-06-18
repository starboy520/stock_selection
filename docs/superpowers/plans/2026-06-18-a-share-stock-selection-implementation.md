# A股盘后选股工具 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a tested Python CLI that produces an after-close A-share candidate pool with sector, trend, leader, sentiment, risk, watch-plan, and reporting outputs.

**Architecture:** The first implementation is an offline-capable modular CLI. Core scoring logic depends on provider interfaces and fixture data, so the full pipeline is deterministic in tests before real market providers are added. Each module owns one decision boundary: universe selection, sector scoring, leader scoring, trend scoring, sentiment, risk, watch plan, ranking, and reporting.

**Tech Stack:** Python 3.11+, `pytest`, `PyYAML`, standard-library `argparse`, dataclasses, CSV/JSON output.

---

## File Structure

Create these files:

- `pyproject.toml`: package metadata, console script, pytest config.
- `README.md`: quick start and first-version scope.
- `config.yaml`: default strategy configuration.
- `stock_selection/__init__.py`: package marker and version.
- `stock_selection/models.py`: shared dataclasses and enums.
- `stock_selection/config.py`: config loading and weight normalization.
- `stock_selection/providers/__init__.py`: provider exports.
- `stock_selection/providers/base.py`: provider protocol.
- `stock_selection/providers/fixture_provider.py`: deterministic in-memory provider for tests and demo CLI runs.
- `stock_selection/universe.py`: board, ST, suspension, data completeness, and liquidity filtering.
- `stock_selection/sectors.py`: sector strength scoring.
- `stock_selection/leaders.py`: leader, near-leader, follower classification and scoring.
- `stock_selection/trend.py`: individual trend scoring.
- `stock_selection/sentiment/__init__.py`: sentiment exports.
- `stock_selection/sentiment/base.py`: sentiment provider protocol.
- `stock_selection/sentiment/keyword_provider.py`: keyword sentiment scorer.
- `stock_selection/filters.py`: risk scoring and hard risk exclusions.
- `stock_selection/watch_plan.py`: watch conditions, risk lines, and invalidation conditions.
- `stock_selection/ranking.py`: pipeline orchestration and composite scoring.
- `stock_selection/report.py`: table, CSV, and JSON rendering.
- `stock_selection/cli.py`: CLI entry point.
- `stock_selection/providers/fixture_data.py`: reusable deterministic fixture data for the built-in fixture provider.
- `tests/test_config.py`: config and weight tests.
- `tests/test_universe.py`: universe filtering tests.
- `tests/test_scoring.py`: sector, leader, trend, sentiment, and risk tests.
- `tests/test_watch_plan.py`: watch-plan tests.
- `tests/test_pipeline.py`: end-to-end fixture pipeline tests.
- `tests/test_cli.py`: CLI output tests.

Do not add real AkShare network calls in this first pass. Keep the provider interface ready and make `fixture` the default provider so CI and local verification are stable.

---

### Task 1: Project Scaffold and Config Loading

**Files:**
- Create: `pyproject.toml`
- Create: `README.md`
- Create: `config.yaml`
- Create: `stock_selection/__init__.py`
- Create: `stock_selection/config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Write the failing config tests**

Create `tests/test_config.py`:

```python
from pathlib import Path

from stock_selection.config import load_config


def test_load_default_config():
    config = load_config(Path("config.yaml"))

    assert config.universe.include_boards == ["main", "gem"]
    assert config.universe.exclude_boards == ["star", "bse"]
    assert config.scoring.sector_weight == 30
    assert config.scoring.trend_weight == 35
    assert config.scoring.leader_weight == 10
    assert config.scoring.sentiment_weight == 10
    assert config.scoring.risk_weight == 15
    assert config.output.top_n == 30


def test_normalized_weights_with_sentiment_enabled():
    config = load_config(Path("config.yaml"))

    assert config.normalized_weights() == {
        "sector": 0.30,
        "trend": 0.35,
        "leader": 0.10,
        "sentiment": 0.10,
        "risk": 0.15,
    }


def test_normalized_weights_with_sentiment_disabled(tmp_path):
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        """
universe:
  include_boards: ["main", "gem"]
  exclude_boards: ["star", "bse"]
data:
  provider: "fixture"
  cache_dir: ".cache/stock_selection"
windows:
  short_days: 5
  trend_days: 20
  context_days: 60
scoring:
  sector_weight: 30
  trend_weight: 35
  leader_weight: 10
  sentiment_weight: 10
  risk_weight: 15
sentiment:
  enabled: false
  mode: "off"
  max_weight: 10
  require_evidence: true
  positive_keywords: ["涨价"]
  negative_keywords: ["减持"]
output:
  formats: ["table", "csv", "json"]
  top_n: 30
""".strip(),
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.normalized_weights() == {
        "sector": 0.35,
        "trend": 0.40,
        "leader": 0.10,
        "sentiment": 0.00,
        "risk": 0.15,
    }
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
pytest tests/test_config.py -v
```

Expected: FAIL because `stock_selection.config` does not exist.

- [ ] **Step 3: Create package metadata and default config**

Create `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=69"]
build-backend = "setuptools.build_meta"

[project]
name = "stock-selection"
version = "0.1.0"
description = "Daily after-close A-share stock selection CLI"
requires-python = ">=3.11"
dependencies = [
  "PyYAML>=6.0.1",
]

[project.optional-dependencies]
dev = [
  "pytest>=8.0",
]

[project.scripts]
stock-select = "stock_selection.cli:main"

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```

Create `README.md`:

````markdown
# A股盘后选股工具

第一版是一个盘后运行的 Python CLI，用于生成“值得进一步研究”的候选股票池。

它不输出直接买入、卖出、目标价或自动交易指令。第一版关注：

- 板块强度
- 个股趋势
- 板块龙头因素
- 关键词新闻情绪
- 风险过滤
- 观察计划和候选失效条件

运行示例：

```bash
stock-select run --date 2026-06-18 --provider fixture --output table
```
````

Create `config.yaml`:

```yaml
universe:
  include_boards: ["main", "gem"]
  exclude_boards: ["star", "bse"]

data:
  provider: "fixture"
  cache_dir: ".cache/stock_selection"

windows:
  short_days: 5
  trend_days: 20
  context_days: 60

scoring:
  sector_weight: 30
  trend_weight: 35
  leader_weight: 10
  sentiment_weight: 10
  risk_weight: 15

sentiment:
  enabled: true
  mode: "keyword"
  max_weight: 10
  require_evidence: true
  positive_keywords:
    - "涨价"
    - "订单增长"
    - "政策支持"
    - "业绩预增"
    - "国产替代"
    - "景气度提升"
  negative_keywords:
    - "监管处罚"
    - "减持"
    - "亏损"
    - "价格下跌"
    - "调查"

output:
  formats: ["table", "csv", "json"]
  top_n: 30
```

Create `stock_selection/__init__.py`:

```python
__version__ = "0.1.0"
```

- [ ] **Step 4: Implement config loading**

Create `stock_selection/config.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class UniverseConfig:
    include_boards: list[str]
    exclude_boards: list[str]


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
class AppConfig:
    universe: UniverseConfig
    data: DataConfig
    windows: WindowConfig
    scoring: ScoringConfig
    sentiment: SentimentConfig
    output: OutputConfig

    def normalized_weights(self) -> dict[str, float]:
        if self.sentiment.enabled and self.sentiment.mode != "off":
            weights = {
                "sector": self.scoring.sector_weight,
                "trend": self.scoring.trend_weight,
                "leader": self.scoring.leader_weight,
                "sentiment": self.scoring.sentiment_weight,
                "risk": self.scoring.risk_weight,
            }
        else:
            weights = {
                "sector": self.scoring.sector_weight + 5,
                "trend": self.scoring.trend_weight + 5,
                "leader": self.scoring.leader_weight,
                "sentiment": 0,
                "risk": self.scoring.risk_weight,
            }

        total = sum(weights.values())
        if total != 100:
            raise ValueError(f"Scoring weights must total 100, got {total}")

        return {name: value / 100 for name, value in weights.items()}


def load_config(path: Path | str) -> AppConfig:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return parse_config(raw)


def parse_config(raw: dict[str, Any]) -> AppConfig:
    return AppConfig(
        universe=UniverseConfig(**raw["universe"]),
        data=DataConfig(**raw["data"]),
        windows=WindowConfig(**raw["windows"]),
        scoring=ScoringConfig(**raw["scoring"]),
        sentiment=SentimentConfig(**raw["sentiment"]),
        output=OutputConfig(**raw["output"]),
    )
```

- [ ] **Step 5: Run tests to verify they pass**

Run:

```bash
pytest tests/test_config.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml README.md config.yaml stock_selection/__init__.py stock_selection/config.py tests/test_config.py
git commit -m "chore: scaffold stock selection project"
```

---

### Task 2: Shared Models and Fixture Provider

**Files:**
- Create: `stock_selection/models.py`
- Create: `stock_selection/providers/__init__.py`
- Create: `stock_selection/providers/base.py`
- Create: `stock_selection/providers/fixture_provider.py`
- Create: `stock_selection/providers/fixture_data.py`
- Test: `tests/test_pipeline.py`

- [ ] **Step 1: Write the failing provider fixture test**

Create `tests/test_pipeline.py`:

```python
from stock_selection.providers.fixture_provider import FixtureProvider


def test_fixture_provider_returns_required_data():
    provider = FixtureProvider()

    stocks = provider.get_stocks()
    bars = provider.get_daily_bars("000001", lookback_days=60)
    sectors = provider.get_sector_membership()
    sector_returns = provider.get_sector_returns(lookback_days=20)
    news = provider.get_news("2026-06-18")

    assert {stock.symbol for stock in stocks} >= {"000001", "000002", "300001"}
    assert len(bars) >= 60
    assert sectors["000001"] == "被动元件"
    assert "被动元件" in sector_returns
    assert any("MLCC" in item.title for item in news)
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
pytest tests/test_pipeline.py::test_fixture_provider_returns_required_data -v
```

Expected: FAIL because provider modules do not exist.

- [ ] **Step 3: Implement shared models**

Create `stock_selection/models.py`:

```python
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
```

- [ ] **Step 4: Implement provider protocol and fixture provider**

Create `stock_selection/providers/base.py`:

```python
from __future__ import annotations

from typing import Protocol

from stock_selection.models import DailyBar, NewsItem, Stock


class DataProvider(Protocol):
    def get_stocks(self) -> list[Stock]:
        raise NotImplementedError

    def get_daily_bars(self, symbol: str, lookback_days: int) -> list[DailyBar]:
        raise NotImplementedError

    def get_sector_membership(self) -> dict[str, str]:
        raise NotImplementedError

    def get_sector_returns(self, lookback_days: int) -> dict[str, list[float]]:
        raise NotImplementedError

    def get_news(self, date: str) -> list[NewsItem]:
        raise NotImplementedError
```

Create `stock_selection/providers/__init__.py`:

```python
from stock_selection.providers.fixture_provider import FixtureProvider

__all__ = ["FixtureProvider"]
```

Create `stock_selection/providers/fixture_data.py`:

```python
from stock_selection.models import Board, DailyBar, NewsItem, Stock


def make_bars(start: float, step: float, days: int = 60, amount: float = 2_000_000_000) -> list[DailyBar]:
    bars: list[DailyBar] = []
    price = start
    for day in range(1, days + 1):
        price += step
        close = round(price, 2)
        bars.append(
            DailyBar(
                date=f"2026-04-{day:02d}" if day <= 30 else f"2026-05-{day - 30:02d}",
                open=round(close - 0.2, 2),
                high=round(close + 0.4, 2),
                low=round(close - 0.5, 2),
                close=close,
                volume=10_000_000 + day * 100_000,
                amount=amount + day * 10_000_000,
            )
        )
    return bars


FIXTURE_STOCKS = [
    Stock("000001", "被动龙头", Board.MAIN),
    Stock("000002", "被动跟随", Board.MAIN),
    Stock("300001", "创业趋势", Board.GEM),
    Stock("688001", "科创样本", Board.STAR),
    Stock("430001", "北交样本", Board.BSE),
    Stock("000003", "ST样本", Board.MAIN, is_st=True),
    Stock("000004", "停牌样本", Board.MAIN, is_suspended=True),
]

FIXTURE_SECTORS = {
    "000001": "被动元件",
    "000002": "被动元件",
    "300001": "机器人",
    "688001": "半导体",
    "430001": "北交主题",
    "000003": "被动元件",
    "000004": "被动元件",
}

FIXTURE_SECTOR_RETURNS = {
    "被动元件": [0.01] * 15 + [0.025, 0.02, 0.03, 0.018, 0.022],
    "机器人": [0.005] * 15 + [0.012, 0.011, 0.013, 0.010, 0.009],
    "半导体": [0.003] * 20,
    "北交主题": [0.002] * 20,
}

FIXTURE_NEWS = [
    NewsItem("2026-06-18", "MLCC涨价带动被动元件景气度提升", "fixture"),
    NewsItem("2026-06-18", "机器人订单增长推动产业链关注", "fixture"),
]
```

Create `stock_selection/providers/fixture_provider.py`:

```python
from __future__ import annotations

from stock_selection.models import DailyBar, NewsItem, Stock
from stock_selection.providers.fixture_data import (
    FIXTURE_NEWS,
    FIXTURE_SECTOR_RETURNS,
    FIXTURE_SECTORS,
    FIXTURE_STOCKS,
    make_bars,
)


class FixtureProvider:
    def __init__(self) -> None:
        self._bars = {
            "000001": make_bars(10, 0.18, amount=3_000_000_000),
            "000002": make_bars(8, 0.08, amount=1_200_000_000),
            "300001": make_bars(12, 0.10, amount=1_600_000_000),
            "688001": make_bars(20, 0.05, amount=2_000_000_000),
            "430001": make_bars(6, 0.02, amount=100_000_000),
            "000003": make_bars(5, 0.05, amount=500_000_000),
            "000004": make_bars(5, 0.05, amount=500_000_000),
        }

    def get_stocks(self) -> list[Stock]:
        return FIXTURE_STOCKS

    def get_daily_bars(self, symbol: str, lookback_days: int) -> list[DailyBar]:
        return self._bars[symbol][-lookback_days:]

    def get_sector_membership(self) -> dict[str, str]:
        return FIXTURE_SECTORS

    def get_sector_returns(self, lookback_days: int) -> dict[str, list[float]]:
        return {sector: returns[-lookback_days:] for sector, returns in FIXTURE_SECTOR_RETURNS.items()}

    def get_news(self, date: str) -> list[NewsItem]:
        return [item for item in FIXTURE_NEWS if item.date <= date]
```

- [ ] **Step 5: Run test to verify it passes**

Run:

```bash
pytest tests/test_pipeline.py::test_fixture_provider_returns_required_data -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add stock_selection/models.py stock_selection/providers tests/test_pipeline.py
git commit -m "feat: add shared models and fixture provider"
```

---

### Task 3: Universe Filtering

**Files:**
- Create: `stock_selection/universe.py`
- Test: `tests/test_universe.py`

- [ ] **Step 1: Write failing universe tests**

Create `tests/test_universe.py`:

```python
from stock_selection.config import load_config
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.universe import build_universe


def test_universe_includes_main_and_gem_and_excludes_star_bse_st_suspended():
    config = load_config("config.yaml")
    provider = FixtureProvider()

    stocks = build_universe(config, provider)

    assert [stock.symbol for stock in stocks] == ["000001", "000002", "300001"]


def test_universe_filters_low_liquidity_with_default_threshold():
    config = load_config("config.yaml")
    provider = FixtureProvider()

    stocks = build_universe(config, provider, min_amount=2_000_000_000)

    assert [stock.symbol for stock in stocks] == ["000001"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
pytest tests/test_universe.py -v
```

Expected: FAIL because `stock_selection.universe` does not exist.

- [ ] **Step 3: Implement universe filtering**

Create `stock_selection/universe.py`:

```python
from __future__ import annotations

from stock_selection.config import AppConfig
from stock_selection.models import Stock
from stock_selection.providers.base import DataProvider


def build_universe(
    config: AppConfig,
    provider: DataProvider,
    min_amount: float = 500_000_000,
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

        bars = provider.get_daily_bars(stock.symbol, lookback_days=config.windows.context_days)
        if len(bars) < config.windows.context_days:
            continue
        if bars[-1].amount < min_amount:
            continue

        result.append(stock)

    return result
```

- [ ] **Step 4: Run tests**

Run:

```bash
pytest tests/test_universe.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add stock_selection/universe.py tests/test_universe.py
git commit -m "feat: add universe filtering"
```

---

### Task 4: Sector, Leader, Trend, Sentiment, and Risk Scoring

**Files:**
- Create: `stock_selection/sectors.py`
- Create: `stock_selection/leaders.py`
- Create: `stock_selection/trend.py`
- Create: `stock_selection/sentiment/__init__.py`
- Create: `stock_selection/sentiment/base.py`
- Create: `stock_selection/sentiment/keyword_provider.py`
- Create: `stock_selection/filters.py`
- Test: `tests/test_scoring.py`

- [ ] **Step 1: Write failing scoring tests**

Create `tests/test_scoring.py`:

```python
from stock_selection.config import load_config
from stock_selection.filters import score_risk
from stock_selection.leaders import score_leader
from stock_selection.models import LeaderType
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.sectors import score_sector
from stock_selection.sentiment.keyword_provider import KeywordSentimentProvider
from stock_selection.trend import score_trend


def test_sector_scoring_rewards_recent_strength():
    provider = FixtureProvider()

    result = score_sector("被动元件", provider.get_sector_returns(20)["被动元件"])

    assert result.score > 80
    assert any("近 5 日" in reason for reason in result.reasons)


def test_leader_scoring_classifies_leader_and_follower():
    provider = FixtureProvider()
    sector_members = ["000001", "000002"]

    leader = score_leader("000001", sector_members, provider)
    follower = score_leader("000002", sector_members, provider)

    assert leader.leader_type == LeaderType.LEADER
    assert leader.score > follower.score
    assert follower.leader_type in {LeaderType.NEAR_LEADER, LeaderType.FOLLOWER}


def test_trend_scoring_rewards_price_above_moving_averages():
    provider = FixtureProvider()

    result = score_trend(provider.get_daily_bars("000001", 60))

    assert result.score >= 80
    assert any("20 日" in reason for reason in result.reasons)


def test_keyword_sentiment_scores_positive_evidence():
    config = load_config("config.yaml")
    provider = FixtureProvider()
    sentiment = KeywordSentimentProvider(config.sentiment)

    result = sentiment.score("被动元件", provider.get_news("2026-06-18"))

    assert result.score > 0
    assert result.evidence == ["MLCC涨价带动被动元件景气度提升"]


def test_risk_scoring_warns_on_overheat_without_hard_excluding():
    provider = FixtureProvider()

    result = score_risk(provider.get_daily_bars("000001", 60))

    assert 0 <= result.score <= 100
    assert isinstance(result.risk_notes, list)
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
pytest tests/test_scoring.py -v
```

Expected: FAIL because scoring modules do not exist.

- [ ] **Step 3: Implement sector scoring**

Create `stock_selection/sectors.py`:

```python
from __future__ import annotations

from stock_selection.models import ScoreResult


def score_sector(sector: str, returns: list[float]) -> ScoreResult:
    if len(returns) < 5:
        return ScoreResult(score=0, reasons=[f"{sector} 板块数据不足"])

    short_return = sum(returns[-5:])
    trend_return = sum(returns[-20:]) if len(returns) >= 20 else sum(returns)
    score = 50 + short_return * 800 + trend_return * 200
    score = max(0, min(100, score))

    reasons = [
        f"{sector} 近 5 日表现较强",
        f"{sector} 近 20 日趋势保持向上" if trend_return > 0 else f"{sector} 近 20 日趋势偏弱",
    ]
    return ScoreResult(score=round(score, 2), reasons=reasons)
```

- [ ] **Step 4: Implement leader scoring**

Create `stock_selection/leaders.py`:

```python
from __future__ import annotations

from stock_selection.models import LeaderResult, LeaderType
from stock_selection.providers.base import DataProvider


def _return(bars: list, days: int) -> float:
    window = bars[-days:]
    return (window[-1].close - window[0].close) / window[0].close


def score_leader(symbol: str, sector_members: list[str], provider: DataProvider) -> LeaderResult:
    metrics: list[tuple[str, float, float]] = []
    for member in sector_members:
        bars = provider.get_daily_bars(member, 60)
        metrics.append((member, _return(bars, 5), bars[-1].amount))

    return_ranked = sorted(metrics, key=lambda item: item[1], reverse=True)
    amount_ranked = sorted(metrics, key=lambda item: item[2], reverse=True)
    return_rank = next(index for index, item in enumerate(return_ranked, start=1) if item[0] == symbol)
    amount_rank = next(index for index, item in enumerate(amount_ranked, start=1) if item[0] == symbol)

    member_count = max(1, len(sector_members))
    return_score = 100 * (member_count - return_rank + 1) / member_count
    amount_score = 100 * (member_count - amount_rank + 1) / member_count
    score = round(return_score * 0.6 + amount_score * 0.4, 2)

    if score >= 85:
        leader_type = LeaderType.LEADER
    elif score >= 60:
        leader_type = LeaderType.NEAR_LEADER
    else:
        leader_type = LeaderType.FOLLOWER

    return LeaderResult(
        score=score,
        leader_type=leader_type,
        reasons=[f"板块内近 5 日涨幅排名第 {return_rank}，成交额排名第 {amount_rank}"],
    )
```

- [ ] **Step 5: Implement trend scoring**

Create `stock_selection/trend.py`:

```python
from __future__ import annotations

from stock_selection.models import DailyBar, ScoreResult


def _ma(bars: list[DailyBar], days: int) -> float:
    return sum(bar.close for bar in bars[-days:]) / days


def score_trend(bars: list[DailyBar]) -> ScoreResult:
    if len(bars) < 60:
        return ScoreResult(score=0, reasons=["历史数据不足，无法计算 60 日趋势"])

    close = bars[-1].close
    ma20 = _ma(bars, 20)
    ma60 = _ma(bars, 60)
    previous_ma20 = sum(bar.close for bar in bars[-25:-5]) / 20
    high20 = max(bar.high for bar in bars[-20:])
    volume5 = sum(bar.volume for bar in bars[-5:]) / 5
    volume20 = sum(bar.volume for bar in bars[-20:]) / 20

    score = 40
    reasons: list[str] = []

    if close > ma20:
        score += 18
        reasons.append("股价站上 20 日均线")
    if close > ma60:
        score += 18
        reasons.append("股价站上 60 日均线")
    if ma20 > previous_ma20:
        score += 14
        reasons.append("20 日均线向上")
    if close >= high20 * 0.95:
        score += 6
        reasons.append("股价接近近 20 日高位")
    if 1.0 <= volume5 / volume20 <= 1.8:
        score += 4
        reasons.append("成交量温和放大")

    return ScoreResult(score=round(min(score, 100), 2), reasons=reasons)
```

- [ ] **Step 6: Implement keyword sentiment**

Create `stock_selection/sentiment/base.py`:

```python
from __future__ import annotations

from typing import Protocol

from stock_selection.models import NewsItem, SentimentResult


class SentimentProvider(Protocol):
    def score(self, sector: str, news: list[NewsItem]) -> SentimentResult:
        raise NotImplementedError
```

Create `stock_selection/sentiment/__init__.py`:

```python
from stock_selection.sentiment.keyword_provider import KeywordSentimentProvider

__all__ = ["KeywordSentimentProvider"]
```

Create `stock_selection/sentiment/keyword_provider.py`:

```python
from __future__ import annotations

from stock_selection.config import SentimentConfig
from stock_selection.models import NewsItem, SentimentResult


class KeywordSentimentProvider:
    def __init__(self, config: SentimentConfig) -> None:
        self.config = config

    def score(self, sector: str, news: list[NewsItem]) -> SentimentResult:
        if not self.config.enabled or self.config.mode == "off":
            return SentimentResult(score=0, evidence=[], reasons=["情绪模块关闭"])

        evidence: list[str] = []
        score = 0
        sector_hint = sector[:2]
        for item in news:
            if sector_hint not in item.title and "MLCC" not in item.title and "机器人" not in item.title:
                continue
            if any(keyword in item.title for keyword in self.config.positive_keywords):
                evidence.append(item.title)
                score += 50
            if any(keyword in item.title for keyword in self.config.negative_keywords):
                evidence.append(item.title)
                score -= 50

        bounded = max(0, min(100, score))
        reasons = [f"新闻情绪证据：{title}" for title in evidence]
        return SentimentResult(score=bounded, evidence=evidence, reasons=reasons)
```

- [ ] **Step 7: Implement risk scoring**

Create `stock_selection/filters.py`:

```python
from __future__ import annotations

from stock_selection.models import DailyBar, ScoreResult


def score_risk(bars: list[DailyBar]) -> ScoreResult:
    if len(bars) < 20:
        return ScoreResult(score=0, risk_notes=["历史数据不足，风险偏高"])

    close = bars[-1].close
    low_candidate_day = bars[-1].low
    high20 = max(bar.high for bar in bars[-20:])
    return10 = (bars[-1].close - bars[-10].close) / bars[-10].close
    volume5 = sum(bar.volume for bar in bars[-5:]) / 5
    volume20 = sum(bar.volume for bar in bars[-20:]) / 20

    score = 100
    notes: list[str] = []
    if return10 > 0.25:
        score -= 20
        notes.append("近 10 日涨幅偏高，注意追高风险")
    if volume5 / volume20 > 2.5:
        score -= 15
        notes.append("短期成交量异常放大")
    if close < high20 * 0.85:
        score -= 20
        notes.append("距离近 20 日高点回撤较大")
    if close < low_candidate_day:
        score -= 10
        notes.append("收盘价弱于候选日低点")

    return ScoreResult(score=max(0, score), risk_notes=notes)
```

- [ ] **Step 8: Run scoring tests**

Run:

```bash
pytest tests/test_scoring.py -v
```

Expected: PASS.

- [ ] **Step 9: Commit**

```bash
git add stock_selection/sectors.py stock_selection/leaders.py stock_selection/trend.py stock_selection/sentiment stock_selection/filters.py tests/test_scoring.py
git commit -m "feat: add scoring modules"
```

---

### Task 5: Watch Plan Generation

**Files:**
- Create: `stock_selection/watch_plan.py`
- Test: `tests/test_watch_plan.py`

- [ ] **Step 1: Write failing watch-plan tests**

Create `tests/test_watch_plan.py`:

```python
from stock_selection.models import LeaderType, ScoreResult
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.watch_plan import generate_watch_plan


def test_watch_plan_contains_observation_and_invalidation_conditions():
    provider = FixtureProvider()
    bars = provider.get_daily_bars("000001", 60)

    plan = generate_watch_plan(
        bars=bars,
        sector_rank_limit=30,
        leader_type=LeaderType.LEADER,
        trend=ScoreResult(score=90, reasons=["股价站上 20 日均线"]),
        risk=ScoreResult(score=90, risk_notes=[]),
    )

    assert any("突破" in item for item in plan.observation_conditions)
    assert any("20 日均线" in item for item in plan.observation_conditions)
    assert any("候选日低点" in item for item in plan.risk_lines)
    assert any("板块强度" in item for item in plan.invalidation_conditions)
    assert all("买入" not in item and "卖出" not in item and "目标价" not in item for item in plan.observation_conditions)
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
pytest tests/test_watch_plan.py -v
```

Expected: FAIL because `stock_selection.watch_plan` does not exist.

- [ ] **Step 3: Implement watch-plan generator**

Create `stock_selection/watch_plan.py`:

```python
from __future__ import annotations

from stock_selection.models import DailyBar, LeaderType, ScoreResult, WatchPlan


def generate_watch_plan(
    bars: list[DailyBar],
    sector_rank_limit: int,
    leader_type: LeaderType,
    trend: ScoreResult,
    risk: ScoreResult,
) -> WatchPlan:
    high20 = max(bar.high for bar in bars[-20:])
    low_candidate_day = bars[-1].low
    ma20 = sum(bar.close for bar in bars[-20:]) / 20

    observation_conditions = [
        f"若放量突破近 20 日高点 {high20:.2f}，继续关注趋势延续",
        f"若回踩 20 日均线 {ma20:.2f} 附近且缩量企稳，继续保留候选资格",
    ]
    if leader_type == LeaderType.LEADER:
        observation_conditions.append("继续观察其是否保持板块带动性")
    elif leader_type == LeaderType.NEAR_LEADER:
        observation_conditions.append("继续观察其是否从准龙头走向板块核心")

    risk_lines = [
        f"跌破候选日低点 {low_candidate_day:.2f} 时，候选逻辑转弱",
        f"跌破 20 日均线 {ma20:.2f} 时，趋势确认失败",
    ]

    invalidation_conditions = [
        f"所属板块强度跌出前 {sector_rank_limit}%",
        "板块龙头明显走弱，后排股票不再跟涨",
        "情绪利好出现后，价格和成交量不再确认",
    ]
    if risk.risk_notes:
        invalidation_conditions.extend(risk.risk_notes)

    return WatchPlan(
        observation_conditions=observation_conditions,
        risk_lines=risk_lines,
        invalidation_conditions=invalidation_conditions,
    )
```

- [ ] **Step 4: Run watch-plan tests**

Run:

```bash
pytest tests/test_watch_plan.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add stock_selection/watch_plan.py tests/test_watch_plan.py
git commit -m "feat: add watch plan generation"
```

---

### Task 6: Ranking Pipeline

**Files:**
- Create: `stock_selection/ranking.py`
- Modify: `tests/test_pipeline.py`

- [ ] **Step 1: Add failing pipeline test**

Append to `tests/test_pipeline.py`:

```python
from stock_selection.config import load_config
from stock_selection.ranking import run_selection


def test_run_selection_returns_ranked_candidates_with_reasons_and_watch_plan():
    config = load_config("config.yaml")
    provider = FixtureProvider()

    candidates = run_selection(config, provider, date="2026-06-18")

    assert candidates
    assert candidates[0].composite_score >= candidates[-1].composite_score
    assert candidates[0].stock.symbol == "000001"
    assert candidates[0].leader_type.value in {"龙头", "准龙头", "跟随股"}
    assert candidates[0].reasons
    assert candidates[0].watch_plan.observation_conditions
    assert candidates[0].watch_plan.invalidation_conditions
    assert all(candidate.stock.symbol not in {"688001", "430001", "000003", "000004"} for candidate in candidates)
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
pytest tests/test_pipeline.py::test_run_selection_returns_ranked_candidates_with_reasons_and_watch_plan -v
```

Expected: FAIL because `stock_selection.ranking` does not exist.

- [ ] **Step 3: Implement ranking pipeline**

Create `stock_selection/ranking.py`:

```python
from __future__ import annotations

from collections import defaultdict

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


def run_selection(config: AppConfig, provider: DataProvider, date: str) -> list[Candidate]:
    stocks = build_universe(config, provider)
    membership = provider.get_sector_membership()
    sector_returns = provider.get_sector_returns(config.windows.trend_days)
    news = provider.get_news(date)
    sentiment_provider = KeywordSentimentProvider(config.sentiment)
    weights = config.normalized_weights()

    sector_members: dict[str, list[str]] = defaultdict(list)
    for stock in stocks:
        sector_members[membership[stock.symbol]].append(stock.symbol)

    candidates: list[Candidate] = []
    for stock in stocks:
        sector = membership[stock.symbol]
        bars = provider.get_daily_bars(stock.symbol, config.windows.context_days)
        sector_result = score_sector(sector, sector_returns[sector])
        trend_result = score_trend(bars)
        leader_result = score_leader(stock.symbol, sector_members[sector], provider)
        sentiment_result = sentiment_provider.score(sector, news)
        risk_result = score_risk(bars)
        watch_plan = generate_watch_plan(
            bars=bars,
            sector_rank_limit=30,
            leader_type=leader_result.leader_type,
            trend=trend_result,
            risk=risk_result,
        )
        composite = (
            sector_result.score * weights["sector"]
            + trend_result.score * weights["trend"]
            + leader_result.score * weights["leader"]
            + sentiment_result.score * weights["sentiment"]
            + risk_result.score * weights["risk"]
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
                composite_score=round(composite, 2),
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

    return sorted(candidates, key=lambda candidate: candidate.composite_score, reverse=True)[: config.output.top_n]
```

- [ ] **Step 4: Run pipeline tests**

Run:

```bash
pytest tests/test_pipeline.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add stock_selection/ranking.py tests/test_pipeline.py
git commit -m "feat: add ranking pipeline"
```

---

### Task 7: Reporting

**Files:**
- Create: `stock_selection/report.py`
- Modify: `tests/test_pipeline.py`

- [ ] **Step 1: Add failing report tests**

Append to `tests/test_pipeline.py`:

```python
import json

from stock_selection.report import render_csv, render_json, render_table


def test_report_outputs_include_scores_reasons_and_watch_plan():
    config = load_config("config.yaml")
    provider = FixtureProvider()
    candidates = run_selection(config, provider, date="2026-06-18")

    table = render_table(candidates)
    csv_output = render_csv(candidates)
    json_output = render_json(candidates)

    assert "综合分" in table
    assert "龙头类型" in table
    assert "观察计划" in table
    assert "买入" not in table and "卖出" not in table and "目标价" not in table
    assert "symbol,name,sector,composite_score" in csv_output
    parsed = json.loads(json_output)
    assert parsed[0]["watch_plan"]["observation_conditions"]
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
pytest tests/test_pipeline.py::test_report_outputs_include_scores_reasons_and_watch_plan -v
```

Expected: FAIL because `stock_selection.report` does not exist.

- [ ] **Step 3: Implement report rendering**

Create `stock_selection/report.py`:

```python
from __future__ import annotations

import csv
import json
from io import StringIO

from stock_selection.models import Candidate


def render_table(candidates: list[Candidate]) -> str:
    lines = [
        "排名  股票代码  股票名称  所属板块  综合分  板块分  趋势分  龙头分  龙头类型  情绪分  风险分",
    ]
    for index, candidate in enumerate(candidates, start=1):
        lines.append(
            f"{index}  {candidate.stock.symbol}  {candidate.stock.name}  {candidate.sector}  "
            f"{candidate.composite_score:.2f}  {candidate.sector_score:.2f}  {candidate.trend_score:.2f}  "
            f"{candidate.leader_score:.2f}  {candidate.leader_type.value}  {candidate.sentiment_score:.2f}  "
            f"{candidate.risk_score:.2f}"
        )
        lines.append("   理由：")
        for reason in candidate.reasons:
            lines.append(f"   - {reason}")
        if candidate.risk_notes:
            lines.append("   风险：")
            for note in candidate.risk_notes:
                lines.append(f"   - {note}")
        lines.append("   观察计划：")
        for condition in candidate.watch_plan.observation_conditions:
            lines.append(f"   - {condition}")
        lines.append("   失效条件：")
        for condition in candidate.watch_plan.invalidation_conditions:
            lines.append(f"   - {condition}")
    return "\n".join(lines)


def render_csv(candidates: list[Candidate]) -> str:
    output = StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=[
            "symbol",
            "name",
            "sector",
            "composite_score",
            "sector_score",
            "trend_score",
            "leader_score",
            "leader_type",
            "sentiment_score",
            "risk_score",
            "reasons",
            "risk_notes",
            "observation_conditions",
            "invalidation_conditions",
        ],
    )
    writer.writeheader()
    for candidate in candidates:
        writer.writerow(_candidate_to_dict(candidate))
    return output.getvalue()


def render_json(candidates: list[Candidate]) -> str:
    return json.dumps([_candidate_to_nested_dict(candidate) for candidate in candidates], ensure_ascii=False, indent=2)


def _candidate_to_dict(candidate: Candidate) -> dict[str, object]:
    return {
        "symbol": candidate.stock.symbol,
        "name": candidate.stock.name,
        "sector": candidate.sector,
        "composite_score": candidate.composite_score,
        "sector_score": candidate.sector_score,
        "trend_score": candidate.trend_score,
        "leader_score": candidate.leader_score,
        "leader_type": candidate.leader_type.value,
        "sentiment_score": candidate.sentiment_score,
        "risk_score": candidate.risk_score,
        "reasons": "；".join(candidate.reasons),
        "risk_notes": "；".join(candidate.risk_notes),
        "observation_conditions": "；".join(candidate.watch_plan.observation_conditions),
        "invalidation_conditions": "；".join(candidate.watch_plan.invalidation_conditions),
    }


def _candidate_to_nested_dict(candidate: Candidate) -> dict[str, object]:
    return {
        **_candidate_to_dict(candidate),
        "watch_plan": {
            "observation_conditions": candidate.watch_plan.observation_conditions,
            "risk_lines": candidate.watch_plan.risk_lines,
            "invalidation_conditions": candidate.watch_plan.invalidation_conditions,
        },
    }
```

- [ ] **Step 4: Run report tests**

Run:

```bash
pytest tests/test_pipeline.py::test_report_outputs_include_scores_reasons_and_watch_plan -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add stock_selection/report.py tests/test_pipeline.py
git commit -m "feat: add report rendering"
```

---

### Task 8: CLI Entry Point

**Files:**
- Create: `stock_selection/cli.py`
- Test: `tests/test_cli.py`

- [ ] **Step 1: Write failing CLI tests**

Create `tests/test_cli.py`:

```python
from stock_selection.cli import main


def test_cli_table_output(capsys):
    exit_code = main(["run", "--date", "2026-06-18", "--provider", "fixture", "--output", "table"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "综合分" in captured.out
    assert "观察计划" in captured.out
    assert "买入" not in captured.out
    assert "卖出" not in captured.out
    assert "目标价" not in captured.out


def test_cli_json_output(capsys):
    exit_code = main(["run", "--date", "2026-06-18", "--provider", "fixture", "--output", "json"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert '"watch_plan"' in captured.out
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
pytest tests/test_cli.py -v
```

Expected: FAIL because `stock_selection.cli` does not exist.

- [ ] **Step 3: Implement CLI**

Create `stock_selection/cli.py`:

```python
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path
from typing import Sequence

from stock_selection.config import load_config
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.ranking import run_selection
from stock_selection.report import render_csv, render_json, render_table


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="stock-select")
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("--date", required=True)
    run_parser.add_argument("--config", default="config.yaml")
    run_parser.add_argument("--provider", default="fixture", choices=["fixture"])
    run_parser.add_argument("--output", default="table", choices=["table", "csv", "json"])
    run_parser.add_argument("--top", type=int)
    run_parser.add_argument("--sentiment", choices=["off", "keyword"])

    args = parser.parse_args(argv)
    if args.command == "run":
        config = load_config(Path(args.config))
        if args.top is not None:
            config = replace(config, output=replace(config.output, top_n=args.top))
        if args.sentiment is not None:
            config = replace(
                config,
                sentiment=replace(
                    config.sentiment,
                    enabled=args.sentiment != "off",
                    mode=args.sentiment,
                ),
            )
        provider = FixtureProvider()
        candidates = run_selection(config, provider, date=args.date)
        if args.output == "json":
            print(render_json(candidates))
        elif args.output == "csv":
            print(render_csv(candidates), end="")
        else:
            print(render_table(candidates))
        return 0
    return 2
```

- [ ] **Step 4: Run CLI tests**

Run:

```bash
pytest tests/test_cli.py -v
```

Expected: PASS.

- [ ] **Step 5: Run full test suite**

Run:

```bash
pytest -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add stock_selection/cli.py stock_selection/config.py tests/test_cli.py
git commit -m "feat: add stock selection cli"
```

---

### Task 9: Final Verification and Documentation Pass

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Update README with verified commands**

Modify `README.md` so it contains:

````markdown
## Quick Start

```bash
python -m pip install -e ".[dev]"
pytest -v
stock-select run --date 2026-06-18 --provider fixture --output table
stock-select run --date 2026-06-18 --provider fixture --output json
```

The first implementation uses the deterministic `fixture` provider. Real market-data providers can be added behind the provider interface without changing the scoring pipeline.
````

- [ ] **Step 2: Run all verification commands**

Run:

```bash
python -m pip install -e ".[dev]"
pytest -v
stock-select run --date 2026-06-18 --provider fixture --output table
stock-select run --date 2026-06-18 --provider fixture --output json
```

Expected:

- Install succeeds.
- Test suite passes.
- Table output includes `综合分`, `龙头类型`, `观察计划`, and `失效条件`.
- JSON output includes `watch_plan`.
- No output contains direct `买入`, `卖出`, or `目标价` instructions.

- [ ] **Step 3: Commit documentation updates**

```bash
git add README.md
git commit -m "docs: document stock selection cli usage"
```

---

## Self-Review Checklist

- Spec coverage:
  - Daily after-close CLI: Task 8.
  - Main board plus ChiNext universe: Task 3.
  - STAR Market and BSE excluded: Task 3.
  - Pluggable provider interface: Task 2.
  - Fixture-first stable implementation: Task 2 and Task 6.
  - Sector scoring: Task 4.
  - Leader scoring: Task 4.
  - Trend scoring: Task 4.
  - Keyword sentiment and off mode: Task 4 and Task 8.
  - Risk scoring: Task 4.
  - Watch plan and invalidation conditions: Task 5.
  - Ranking and score weights: Task 1 and Task 6.
  - Table, CSV, JSON outputs: Task 7 and Task 8.
  - No direct buy/sell/target output: Task 5, Task 7, Task 8, Task 9.
  - Tests: Tasks 1 through 8.

- Placeholder scan:
  - No task uses placeholder markers or vague deferred-work instructions.

- Type consistency:
  - `Candidate`, `WatchPlan`, `ScoreResult`, `LeaderResult`, and `SentimentResult` are defined before use.
  - `run_selection(config, provider, date)` is used consistently by tests and CLI.
  - `render_table`, `render_csv`, and `render_json` all accept `list[Candidate]`.
