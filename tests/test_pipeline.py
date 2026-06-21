import csv
import json
from io import StringIO
from dataclasses import replace

from stock_selection.config import load_config
from stock_selection.models import (
    DailyBasic,
    HotRank,
    LeaderType,
    MoneyFlow,
    StockLimit,
    TopListItem,
)
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.ranking import run_selection
from stock_selection.report import render_csv, render_json, render_markdown, render_table


class RaisingNewsProvider(FixtureProvider):
    def get_news(self, date: str):
        raise AssertionError("news should not be fetched when sentiment is disabled")


class MissingSectorDataProvider(FixtureProvider):
    def get_sector_membership(self) -> dict[str, str]:
        membership = super().get_sector_membership()
        del membership["000002"]
        return membership

    def get_sector_returns(
        self,
        lookback_days: int,
        as_of: str | None = None,
    ) -> dict[str, list[float]]:
        sector_returns = super().get_sector_returns(lookback_days, as_of=as_of)
        del sector_returns["机器人"]
        return sector_returns


class SectorReturnDateSpyProvider(FixtureProvider):
    def __init__(self) -> None:
        super().__init__()
        self.sector_return_as_of: str | None = None

    def get_sector_returns(
        self,
        lookback_days: int,
        as_of: str | None = None,
    ) -> dict[str, list[float]]:
        self.sector_return_as_of = as_of
        return super().get_sector_returns(lookback_days, as_of=as_of)


class MarketSignalProvider(FixtureProvider):
    def get_daily_basic(self, as_of: str) -> dict[str, DailyBasic]:
        return {"000001": DailyBasic(turnover_rate=5.2, total_mv=100_000_000)}

    def get_stock_limits(self, as_of: str) -> dict[str, StockLimit]:
        bars = self.get_daily_bars("000001", 1, as_of=as_of)
        return {"000001": StockLimit(up_limit=bars[-1].close, down_limit=1.0)}

    def get_moneyflow(self, as_of: str) -> dict[str, MoneyFlow]:
        return {"000001": MoneyFlow(net_mf_amount=5000)}

    def get_top_list(self, as_of: str) -> dict[str, TopListItem]:
        return {"000001": TopListItem(reason="日涨幅偏离值达7%", amount=100_000)}

    def get_hot_ranks(self, as_of: str) -> dict[str, HotRank]:
        return {"000001": HotRank(rank=12, pct_change=6.5)}


def test_fixture_provider_returns_required_data():
    provider = FixtureProvider()

    stocks = provider.get_stocks()
    bars = provider.get_daily_bars("000001", lookback_days=60)
    sectors = provider.get_sector_membership()
    sector_returns = provider.get_sector_returns(lookback_days=20)
    news = provider.get_news("2026-06-18")

    assert {stock.symbol for stock in stocks} >= {"000001", "000002", "300001"}
    assert len(bars) == 60
    assert sectors["000001"] == "被动元件"
    assert "被动元件" in sector_returns
    assert any("MLCC" in item.title for item in news)


def test_leader_type_uses_plan_member_names():
    assert LeaderType.NEAR_LEADER.value == "准龙头"


def test_fixture_provider_slices_lookback_windows_from_latest_data():
    provider = FixtureProvider()

    bars = provider.get_daily_bars("000001", lookback_days=5)
    sector_returns = provider.get_sector_returns(lookback_days=20)

    assert len(bars) == 5
    assert bars == provider.get_daily_bars("000001", lookback_days=60)[-5:]
    assert len(sector_returns["被动元件"]) == 20


def test_fixture_provider_slices_bars_ending_on_requested_date():
    provider = FixtureProvider()

    bars = provider.get_daily_bars("000001", lookback_days=5, as_of="2026-06-17")

    assert len(bars) == 5
    assert bars[-1].date == "2026-06-17"


def test_fixture_provider_slices_sector_returns_ending_on_requested_date():
    provider = FixtureProvider()

    latest_returns = provider.get_sector_returns(lookback_days=5)["被动元件"]
    prior_returns = provider.get_sector_returns(
        lookback_days=5,
        as_of="2026-06-17",
    )["被动元件"]

    assert len(prior_returns) == 5
    assert prior_returns != latest_returns
    assert prior_returns == provider.get_sector_returns(lookback_days=20)["被动元件"][-6:-1]


def test_run_selection_uses_requested_date_for_market_snapshot():
    config = load_config("config.yaml")
    provider = FixtureProvider()

    latest = run_selection(config, provider, date="2026-06-18")
    prior = run_selection(config, provider, date="2026-06-17")

    latest_first_line = latest[0].watch_plan.risk_lines[0]
    prior_first_line = prior[0].watch_plan.risk_lines[0]
    assert latest_first_line != prior_first_line


def test_run_selection_passes_requested_date_to_sector_returns():
    config = load_config("config.yaml")
    provider = SectorReturnDateSpyProvider()

    run_selection(config, provider, date="2026-06-17")

    assert provider.sector_return_as_of == "2026-06-17"


def test_run_selection_returns_ranked_candidates_with_reasons_and_watch_plan():
    config = load_config("config.yaml")
    provider = FixtureProvider()

    candidates = run_selection(config, provider, date="2026-06-18")

    assert candidates
    scores = [candidate.composite_score for candidate in candidates]
    assert scores == sorted(scores, reverse=True)
    assert candidates[0].stock.symbol == "000001"
    assert candidates[0].leader_type.value in {"龙头", "准龙头", "跟随股"}
    assert candidates[0].reasons
    assert candidates[0].watch_plan.observation_conditions
    assert candidates[0].watch_plan.invalidation_conditions
    assert all(
        candidate.stock.symbol not in {"688001", "430001", "000003", "000004"}
        for candidate in candidates
    )


def test_run_selection_does_not_fetch_news_when_sentiment_is_disabled():
    config = load_config("config.yaml")
    config = replace(config, sentiment=replace(config.sentiment, enabled=False))

    candidates = run_selection(config, RaisingNewsProvider(), date="2026-06-18")

    assert candidates
    assert all(candidate.sentiment_score == 0 for candidate in candidates)
    assert all(
        any("情绪模块关闭" in reason for reason in candidate.reasons)
        for candidate in candidates
    )


def test_run_selection_uses_tushare_market_signals_as_sentiment_confirmation():
    config = load_config("config.yaml")

    candidates = run_selection(config, MarketSignalProvider(), date="2026-06-18")

    target = next(
        candidate for candidate in candidates if candidate.stock.symbol == "000001"
    )
    assert target.sentiment_score == 100
    assert any("换手率" in reason for reason in target.reasons)
    assert any("涨停价" in reason for reason in target.reasons)
    assert any("主力资金净流入" in reason for reason in target.reasons)
    assert any("龙虎榜" in reason for reason in target.reasons)
    assert any("同花顺热榜" in reason for reason in target.reasons)


def test_run_selection_skips_stocks_with_missing_sector_data():
    config = load_config("config.yaml")

    candidates = run_selection(config, MissingSectorDataProvider(), date="2026-06-18")

    assert [candidate.stock.symbol for candidate in candidates] == ["000001"]


def test_run_selection_can_fallback_when_all_sector_data_is_missing():
    class NoSectorProvider(FixtureProvider):
        def get_sector_membership(self) -> dict[str, str]:
            return {}

        def get_sector_returns(
            self,
            lookback_days: int,
            as_of: str | None = None,
        ) -> dict[str, list[float]]:
            return {}

    config = load_config("config.yaml")

    candidates = run_selection(
        config,
        NoSectorProvider(),
        date="2026-06-18",
        allow_missing_sector=True,
    )

    assert candidates
    assert candidates[0].sector == "未分板块"
    assert candidates[0].sector_score == 0
    assert any("板块数据缺失" in reason for reason in candidates[0].reasons)


def test_run_selection_limits_candidates_to_top_n():
    config = load_config("config.yaml")
    config = replace(config, output=replace(config.output, top_n=1))

    candidates = run_selection(config, FixtureProvider(), date="2026-06-18")

    assert len(candidates) == 1


def test_report_outputs_include_scores_reasons_and_watch_plan():
    config = load_config("config.yaml")
    provider = FixtureProvider()
    candidates = run_selection(config, provider, date="2026-06-18")

    table = render_table(candidates)
    csv_output = render_csv(candidates)
    json_output = render_json(candidates)

    assert "综合分" in table
    assert "龙头类型" in table
    assert "形态风险分" in table
    assert "入场状态" in table
    assert "观察计划" in table
    assert all(term not in table for term in ["买入", "卖出", "目标价"])
    assert all(term not in csv_output for term in ["买入", "卖出", "目标价"])
    assert all(term not in json_output for term in ["买入", "卖出", "目标价"])
    assert "rank,symbol,name,sector,composite_score" in csv_output
    csv_rows = list(csv.DictReader(StringIO(csv_output)))
    assert csv_rows[0]["shape_risk_score"]
    assert csv_rows[0]["entry_state"]
    assert csv_rows[0]["risk_lines"]
    parsed = json.loads(json_output)
    watch_plan = parsed[0]["watch_plan"]
    assert parsed[0]["rank"] == 1
    assert parsed[0]["shape_risk_score"] >= 0
    assert parsed[0]["entry_state"]
    assert csv_rows[0]["rank"] == "1"
    assert watch_plan["observation_conditions"]
    assert watch_plan["risk_lines"]
    assert watch_plan["invalidation_conditions"]


def test_markdown_report_keeps_summary_table_before_details():
    config = load_config("config.yaml")
    provider = FixtureProvider()
    candidates = run_selection(config, provider, date="2026-06-18")

    markdown = render_markdown(candidates[:2])

    second_row_index = markdown.index("|2|")
    first_detail_index = markdown.index("## 1.")
    assert second_row_index < first_detail_index
