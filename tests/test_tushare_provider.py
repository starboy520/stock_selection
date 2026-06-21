import pytest

from stock_selection.models import Board
from stock_selection.providers.tushare_provider import TushareProvider


class FakeTushareClient:
    def __init__(self):
        self.stock_calls = 0
        self.daily_calls = 0
        self.concept_calls = 0
        self.trade_cal_calls = 0

    def stock_basic(self, exchange, list_status, fields):
        self.stock_calls += 1
        if "industry" in fields:
            return [
                {
                    "ts_code": "000001.SZ",
                    "symbol": "000001",
                    "name": "平安银行",
                    "industry": "银行",
                },
                {
                    "ts_code": "300001.SZ",
                    "symbol": "300001",
                    "name": "创业样本",
                    "industry": "机器人",
                },
            ]
        return [
            {
                "ts_code": "000001.SZ",
                "symbol": "000001",
                "name": "平安银行",
                "market": "主板",
                "list_status": "L",
            },
            {
                "ts_code": "300001.SZ",
                "symbol": "300001",
                "name": "创业样本",
                "market": "创业板",
                "list_status": "L",
            },
            {
                "ts_code": "688001.SH",
                "symbol": "688001",
                "name": "科创样本",
                "market": "科创板",
                "list_status": "L",
            },
            {
                "ts_code": "430001.BJ",
                "symbol": "430001",
                "name": "北交样本",
                "market": "北交所",
                "list_status": "L",
            },
        ]

    def trade_cal(self, exchange, start_date, end_date, is_open, fields):
        self.trade_cal_calls += 1
        all_days = [
            {"cal_date": "20260616", "is_open": 1},
            {"cal_date": "20260617", "is_open": 1},
            {"cal_date": "20260618", "is_open": 1},
            {"cal_date": "20260619", "is_open": 1},
            {"cal_date": "20260620", "is_open": 0},  # Weekend
            {"cal_date": "20260621", "is_open": 0},  # Weekend
            {"cal_date": "20260622", "is_open": 1},
        ]
        # Filter by date range
        filtered = [
            day for day in all_days
            if start_date <= day["cal_date"] <= end_date
        ]
        # Filter by is_open if specified
        if is_open == "1":
            return [day for day in filtered if day["is_open"] == 1]
        return filtered

    def daily(
        self,
        ts_code=None,
        start_date=None,
        end_date=None,
        trade_date=None,
    ):
        self.daily_calls += 1
        if end_date is not None:
            assert end_date == "20260618"
        rows = [
            {
                "ts_code": "000001.SZ",
                "trade_date": "20260618",
                "open": 10.8,
                "high": 11.5,
                "low": 10.7,
                "close": 11.3,
                "vol": 1500,
                "amount": 1_200_000,
            },
            {
                "ts_code": "000001.SZ",
                "trade_date": "20260617",
                "open": 10.5,
                "high": 11.0,
                "low": 10.2,
                "close": 10.8,
                "vol": 1200,
                "amount": 1_000_000,
            },
            {
                "ts_code": "000001.SZ",
                "trade_date": "20260616",
                "open": 10.0,
                "high": 10.8,
                "low": 9.8,
                "close": 10.5,
                "vol": 1000,
                "amount": 900_000,
            },
        ]
        second_stock_rows = [
            {**row, "close": row["close"] * 2, "open": row["open"] * 2}
            for row in rows
        ]
        second_stock_rows = [
            {**row, "ts_code": "300001.SZ"} for row in second_stock_rows
        ]
        if trade_date is not None:
            return [
                row for row in [*rows, *second_stock_rows]
                if row["trade_date"] == trade_date
            ]
        if ts_code == "300001.SZ":
            return second_stock_rows
        return rows

    def dc_concept_cons(self, fields):
        self.concept_calls += 1
        return [
            {"ts_code": "000001.SZ", "name": "平安银行", "concept_name": "银行"},
            {"ts_code": "300001.SZ", "name": "创业样本", "concept_name": "机器人"},
        ]

    def daily_basic(self, trade_date, fields):
        return [
            {
                "ts_code": "000001.SZ",
                "trade_date": trade_date,
                "turnover_rate": 3.5,
                "total_mv": 100_000_000,
            }
        ]

    def stk_limit(self, trade_date, fields):
        return [
            {
                "ts_code": "000001.SZ",
                "trade_date": trade_date,
                "up_limit": 11.3,
                "down_limit": 9.2,
            }
        ]

    def moneyflow(self, trade_date, fields):
        return [
            {
                "ts_code": "000001.SZ",
                "trade_date": trade_date,
                "net_mf_amount": 3200.5,
            }
        ]

    def top_list(self, trade_date, fields):
        return [
            {
                "ts_code": "000001.SZ",
                "trade_date": trade_date,
                "amount": 120_000,
                "explain": "日涨幅偏离值达7%",
            }
        ]

    def ths_hot(self, trade_date, market, is_new, fields):
        assert market == "热股"
        assert is_new == "Y"
        return [
            {
                "ts_code": "000001.SZ",
                "trade_date": trade_date,
                "ts_name": "平安银行",
                "rank": 18,
                "pct_change": 5.2,
            }
        ]


class FailingTushareClient(FakeTushareClient):
    def stock_basic(self, exchange, list_status, fields):
        raise ConnectionError("connection reset")


class ConceptFailingTushareClient(FakeTushareClient):
    def dc_concept_cons(self, fields):
        raise ConnectionError("concept reset")


def test_tushare_provider_maps_stock_universe_and_boards():
    provider = TushareProvider(client=FakeTushareClient())

    stocks = provider.get_stocks()

    assert [(stock.symbol, stock.name, stock.board) for stock in stocks] == [
        ("000001", "平安银行", Board.MAIN),
        ("300001", "创业样本", Board.GEM),
        ("688001", "科创样本", Board.STAR),
        ("430001", "北交样本", Board.BSE),
    ]


def test_tushare_provider_maps_daily_bars_with_as_of_date():
    provider = TushareProvider(client=FakeTushareClient())

    bars = provider.get_daily_bars("000001", lookback_days=2, as_of="2026-06-18")

    assert [bar.date for bar in bars] == ["2026-06-17", "2026-06-18"]
    assert bars[-1].close == 11.3
    assert bars[-1].amount == 1_200_000_000


def test_tushare_provider_maps_concept_membership():
    provider = TushareProvider(client=FakeTushareClient())

    membership = provider.get_sector_membership()

    assert membership["000001"] == "银行"
    assert membership["300001"] == "机器人"


def test_tushare_provider_accepts_dc_concept_cons_industry_field():
    class DcConceptShapeClient(FakeTushareClient):
        def dc_concept_cons(self, fields):
            return [
                {
                    "ts_code": "000001.SZ",
                    "name": "平安银行",
                    "theme_code": "000008.DC",
                    "industry": "银行",
                    "reason": "测试",
                }
            ]

    provider = TushareProvider(client=DcConceptShapeClient())

    membership = provider.get_sector_membership()

    assert membership["000001"] == "银行"


def test_tushare_provider_computes_sector_returns_from_members():
    provider = TushareProvider(client=FakeTushareClient(), max_stocks=2)
    provider.get_stocks()

    sector_returns = provider.get_sector_returns(lookback_days=2, as_of="2026-06-18")

    assert len(sector_returns["银行"]) == 2
    assert len(sector_returns["机器人"]) == 2


def test_tushare_provider_requires_token(monkeypatch):
    monkeypatch.delenv("TUSHARE_TOKEN", raising=False)

    with pytest.raises(RuntimeError, match="TUSHARE_TOKEN"):
        TushareProvider()


def test_tushare_provider_caches_raw_api_records(tmp_path):
    client = FakeTushareClient()
    provider = TushareProvider(client=client, cache_dir=tmp_path)

    assert provider.get_stocks()
    assert provider.get_stocks()
    assert client.stock_calls == 1

    assert provider.get_daily_bars("000001", lookback_days=2, as_of="2026-06-18")
    assert provider.get_daily_bars("000001", lookback_days=2, as_of="2026-06-18")
    assert client.trade_cal_calls == 1
    assert client.daily_calls == 3


def test_tushare_provider_reuses_trade_day_daily_cache_across_symbols(tmp_path):
    client = FakeTushareClient()
    provider = TushareProvider(client=client, cache_dir=tmp_path)

    assert provider.get_daily_bars("000001", lookback_days=2, as_of="2026-06-18")
    assert provider.get_daily_bars("300001", lookback_days=2, as_of="2026-06-18")

    assert client.trade_cal_calls == 1
    assert client.daily_calls == 3


def test_tushare_provider_collects_diagnostics(tmp_path):
    provider = TushareProvider(client=FakeTushareClient(), cache_dir=tmp_path)

    provider.get_stocks()
    provider.get_daily_bars("000001", lookback_days=2, as_of="2026-06-18")
    provider.get_sector_membership()
    provider.get_sector_returns(lookback_days=2, as_of="2026-06-18")

    report = provider.diagnostics.report()

    assert report["stocks_loaded"] == 4
    assert report["daily_bar_requests"] >= 1
    assert report["daily_bar_rows"] >= 2
    assert report["sector_count"] == 2
    assert report["sector_membership_count"] == 2
    assert report["sector_return_count"] == 2


def test_tushare_provider_wraps_upstream_errors(tmp_path):
    provider = TushareProvider(client=FailingTushareClient(), cache_dir=tmp_path)

    with pytest.raises(RuntimeError, match="Tushare request failed"):
        provider.get_stocks()


def test_tushare_provider_can_limit_stock_universe_for_smoke_runs():
    provider = TushareProvider(client=FakeTushareClient(), max_stocks=2)

    stocks = provider.get_stocks()

    assert [stock.symbol for stock in stocks] == ["000001", "300001"]


def test_tushare_provider_falls_back_to_industry_membership(tmp_path):
    provider = TushareProvider(client=ConceptFailingTushareClient(), cache_dir=tmp_path)

    membership = provider.get_sector_membership()

    assert membership["000001"] == "银行"
    assert any("概念成分请求失败" in warning for warning in provider.diagnostics.warnings)


def test_tushare_provider_maps_market_enhancement_data():
    provider = TushareProvider(client=FakeTushareClient())

    daily_basic = provider.get_daily_basic("2026-06-18")
    limits = provider.get_stock_limits("2026-06-18")
    moneyflow = provider.get_moneyflow("2026-06-18")
    top_list = provider.get_top_list("2026-06-18")
    hot_ranks = provider.get_hot_ranks("2026-06-18")

    assert daily_basic["000001"].turnover_rate == 3.5
    assert limits["000001"].up_limit == 11.3
    assert moneyflow["000001"].net_mf_amount == 3200.5
    assert top_list["000001"].reason == "日涨幅偏离值达7%"
    assert hot_ranks["000001"].rank == 18


def test_tushare_provider_get_trading_days_filters_open_days():
    provider = TushareProvider(client=FakeTushareClient())

    days = provider.get_trading_days("2026-06-18", "2026-06-22")

    assert days == ["2026-06-18", "2026-06-19", "2026-06-22"]
