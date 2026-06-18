# A-Share Stock Selection Tool Design

Date: 2026-06-18

## Goal

Build a first version of an A-share stock selection tool for daily after-close use.
The tool should find a research candidate pool, not issue buy or sell advice.

The first version focuses on:

- Strong sector plus healthy individual stock trend.
- Balanced candidates that are strong enough to notice but not extremely overheated.
- Main board and ChiNext stocks.
- Pluggable market data and sentiment modules.
- CLI output first, with dashboard support left for a later phase.

## Non-Goals

The first version will not include:

- Intraday real-time monitoring.
- Direct trading recommendations.
- Automated order placement.
- Full historical backtesting.
- A web dashboard.
- STAR Market or Beijing Stock Exchange coverage.
- LLM-based sentiment analysis implementation.

## Product Shape

The first version is a modular Python CLI.

Primary command:

```bash
stock-select run --date 2026-06-18
```

Expected result:

- A ranked Top N candidate list.
- Sector score, trend score, sentiment score, risk score, and composite score.
- Human-readable reasons for every selected stock.
- Risk notes where relevant.
- Table output for terminal use.
- CSV and JSON output for later review or dashboard integration.

## First-Version Scope

### Usage Rhythm

The tool runs once per trading day after market close.

Daily after-close mode is the first target because:

- End-of-day prices and volumes are stable.
- Signals are easier to explain and verify.
- It avoids noisy intraday false positives.
- It keeps the first version focused on selection logic instead of monitoring infrastructure.

### Universe

Included:

- Shanghai and Shenzhen main board stocks.
- ChiNext stocks.

Excluded in the first version:

- STAR Market.
- Beijing Stock Exchange.
- ST or delisting-risk stocks.
- Suspended stocks.
- Stocks with incomplete data.
- Stocks below configured liquidity thresholds.

Future extension:

- STAR Market support must remain possible without rewriting the core selection logic.

### Candidate Style

The first version uses a balanced style:

- Prefer clear upward trends.
- Prefer sectors with recent strength.
- Avoid candidates that are too extreme or obviously overheated.
- Prefer explainable signals over black-box ranking.

## Architecture

The system is split into small modules with clear boundaries.

```text
DataProvider
  -> market data, sector data, stock metadata, optional news data

Universe
  -> eligible stock pool

SectorScorer
  -> sector strength score

TrendScorer
  -> individual stock trend score

SentimentProvider
  -> optional theme and news sentiment signals

RiskFilter
  -> hard exclusions and risk penalties

Ranker
  -> composite score and candidate ranking

Reporter
  -> table, CSV, and JSON output
```

Suggested file structure:

```text
stock_selection/
  cli.py
  config.py
  models.py
  providers/
    base.py
    akshare_provider.py
  sentiment/
    base.py
    keyword_provider.py
  universe.py
  sectors.py
  trend.py
  filters.py
  ranking.py
  report.py
tests/
docs/superpowers/specs/
```

## Data Provider Design

Market data access must be pluggable.

The first implementation can use a free public source such as AkShare, but the selection logic should depend only on a provider interface.

The provider interface should support:

- Stock metadata.
- Historical daily bars.
- Sector membership.
- Sector daily performance.
- Suspension or listing status when available.
- Optional news titles or theme events.

Future providers:

- Tushare Pro.
- Commercial data vendors.
- Local cached datasets.

## Time Windows

The tool should not analyze only the current trading day.

It should fetch enough history to calculate recent strength and trend context.

Default windows:

- Current day: latest state and trigger confirmation.
- 5 trading days: main short-term strength window.
- 20 trading days: trend confirmation window.
- 60 trading days: moving average, drawdown, and stage-position context.

Interpretation:

- Recent timeliness is mainly judged by the 5-day window.
- The 20-day and 60-day windows reduce the chance of chasing one-day spikes.
- Current-day data confirms the latest close, volume, breakout, and sentiment state.

News sentiment decay:

- Same-day news has the highest weight.
- News from the last 3 trading days can still contribute.
- News older than 7 calendar days should usually not contribute, unless it is a longer-term policy or industry event.

## Selection Logic

The target formula is:

```text
strong sector + healthy individual trend + supported theme sentiment + acceptable risk
```

### Sector Strength

SectorScorer should produce an explainable score using signals such as:

- 5-day sector return.
- 20-day sector return.
- Percentage of rising stocks in the sector.
- Count or percentage of stocks near recent highs.
- Relative strength versus a broad market index.

Example reason:

```text
The sector ranks highly by 5-day strength, maintains a positive 20-day trend, and has broad participation.
```

### Individual Trend

TrendScorer should score stocks within stronger sectors.

Signals:

- Price above the 20-day and 60-day moving averages.
- 20-day moving average slopes upward.
- Stock is near a recent high but not in an extreme short-term surge.
- Volume is moderately expanding.
- Recent drawdown is controlled.
- Stock has recent relative strength versus the broad market.

Example reason:

```text
Price is above the 20-day and 60-day moving averages, the 20-day moving average is rising, and volume expanded moderately.
```

### Theme Sentiment

Theme sentiment is optional and pluggable.

First-version implementation:

- `keyword` mode.
- Use news titles, theme titles, or manually collected headline-like items.
- Match positive and negative keyword rules.
- Produce evidence-backed sentiment boosts.

Supported modes:

```text
off
keyword
llm
```

First version implements:

```text
off
keyword
```

Future extension:

- `llm` mode for news clustering, theme identification, industry-chain mapping, and deeper explanation.
- Example: MLCC price increases map to passive components and related electronics sectors.

Sentiment must not be a black-box score. It must return evidence.

Example sentiment result:

```json
{
  "theme": "MLCC price increase",
  "sentiment": "positive",
  "confidence": 0.82,
  "related_sectors": ["passive components", "electronic components"],
  "evidence": ["News title mentioning MLCC price increase"]
}
```

### Risk Filtering

RiskFilter has two roles:

- Hard exclusions.
- Score penalties and warning notes.

Hard exclusions:

- ST or delisting-risk stocks.
- Suspended stocks.
- Missing or insufficient history.
- Very low liquidity.

Penalties or warnings:

- Short-term price increase is too extreme.
- Abnormal volume spike.
- Large upper shadow after a sharp move.
- Recent drawdown is too large.
- Sentiment evidence exists but price action does not confirm it.

## Scoring

Default score weights:

```text
sector strength: 35%
individual trend: 40%
theme sentiment: 10%
risk and liquidity: 15%
```

When sentiment is disabled, the 10% sentiment weight is redistributed across sector strength and individual trend.

The exact redistribution should be configurable. A reasonable default:

```text
sector strength: 40%
individual trend: 45%
risk and liquidity: 15%
```

## Configuration

Configuration should live in `config.yaml`.

Example:

```yaml
universe:
  include_boards: ["main", "gem"]
  exclude_boards: ["star", "bse"]

data:
  provider: "akshare"
  cache_dir: ".cache/stock_selection"

windows:
  short_days: 5
  trend_days: 20
  context_days: 60

scoring:
  sector_weight: 35
  trend_weight: 40
  sentiment_weight: 10
  risk_weight: 15

sentiment:
  enabled: true
  mode: "keyword"
  max_weight: 10
  require_evidence: true
  positive_keywords:
    - "price increase"
    - "order growth"
    - "policy support"
    - "earnings pre-increase"
    - "domestic substitution"
  negative_keywords:
    - "regulatory penalty"
    - "shareholder reduction"
    - "loss"
    - "price decline"
    - "investigation"

output:
  formats: ["table", "csv", "json"]
  top_n: 30
```

## CLI Commands

Initial command:

```bash
stock-select run --date 2026-06-18
```

Useful options:

```bash
stock-select run --date 2026-06-18 --top 30
stock-select run --date 2026-06-18 --sentiment off
stock-select run --date 2026-06-18 --sentiment keyword
stock-select run --date 2026-06-18 --output table
stock-select run --date 2026-06-18 --output csv
stock-select run --date 2026-06-18 --output json
```

## Output Design

Table columns:

- Rank.
- Stock code.
- Stock name.
- Sector.
- Composite score.
- Sector score.
- Trend score.
- Sentiment score.
- Risk score.
- Reasons.
- Risk notes.

Example:

```text
1  000000  Example Stock  Passive Components  86
   Reasons:
   - Sector ranks highly by 5-day strength.
   - Price is above the 20-day and 60-day moving averages.
   - 20-day moving average is rising.
   - MLCC price-increase headline triggered sentiment boost.
   Risks:
   - 10-day return is elevated; avoid chasing.
```

CSV and JSON should contain the same information so that future dashboards can reuse the output without changing the ranking engine.

## Testing Strategy

Use focused tests around the core logic.

### Unit Tests

Test:

- Board inclusion and exclusion.
- ST, suspended, incomplete-data, and liquidity filters.
- Sector score calculations.
- Trend score calculations.
- Sentiment keyword matching.
- Score weight normalization when sentiment is disabled.
- Reason generation.

### Integration Tests

Use a small fixture dataset to run the full pipeline:

```text
provider -> universe -> sector scoring -> trend scoring -> sentiment scoring -> filtering -> ranking -> reporting
```

The integration test should verify:

- A candidate list is generated.
- Excluded stocks do not appear.
- Each candidate includes score details.
- Each candidate includes at least one reason.
- Sentiment can be enabled and disabled.

### Provider Tests

Provider tests should verify:

- Required fields are present.
- Missing data produces clear errors.
- Provider-specific failures do not crash the whole system without explanation.

## Acceptance Criteria

The first version is accepted when:

- The CLI can run for a specified after-close date.
- The CLI outputs a Top N candidate list.
- The stock universe includes main board and ChiNext, and excludes STAR Market and BSE.
- ST, suspended, incomplete-data, and low-liquidity stocks are filtered.
- Each selected stock has sector, trend, sentiment, risk, and composite score details.
- Each selected stock has human-readable reasons.
- Sentiment can run in `off` or `keyword` mode.
- Disabling sentiment mode does not break the main selection flow.
- CSV and JSON outputs are available.
- Core scoring and filtering behavior is covered by tests.
- The design leaves room for dashboard, STAR Market, Tushare, and LLM sentiment extensions.

## Future Extensions

Planned future directions:

- STAR Market support.
- Dashboard for reviewing sectors, candidates, reasons, and charts.
- Tushare Pro or commercial provider integration.
- LLM sentiment mode:
  - News deduplication.
  - Theme clustering.
  - Industry-chain mapping.
  - Positive and negative impact analysis.
  - Evidence-based explanations.
- Backtesting for evaluating factor combinations.
- Intraday monitoring for candidates already selected by the after-close pipeline.
