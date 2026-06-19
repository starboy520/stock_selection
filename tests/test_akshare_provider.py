import pytest

from stock_selection.models import Board
from stock_selection.providers.akshare_provider import AkShareProvider


class FakeAkshareClient:
    def stock_info_a_code_name(self):
        return [
            {"code": "000001", "name": "平安银行"},
            {"code": "300001", "name": "创业样本"},
            {"code": "688001", "name": "科创样本"},
            {"code": "430001", "name": "北交样本"},
        ]

    def stock_zh_a_hist(self, symbol, period, start_date, end_date, adjust):
        assert symbol == "000001"
        assert period == "daily"
        assert end_date == "20260618"
        return [
            {
                "日期": "2026-06-16",
                "开盘": 10.0,
                "最高": 10.8,
                "最低": 9.8,
                "收盘": 10.5,
                "成交量": 1000,
                "成交额": 900_000_000,
            },
            {
                "日期": "2026-06-17",
                "开盘": 10.5,
                "最高": 11.0,
                "最低": 10.2,
                "收盘": 10.8,
                "成交量": 1200,
                "成交额": 1_000_000_000,
            },
            {
                "日期": "2026-06-18",
                "开盘": 10.8,
                "最高": 11.5,
                "最低": 10.7,
                "收盘": 11.3,
                "成交量": 1500,
                "成交额": 1_200_000_000,
            },
        ]

    def stock_board_industry_name_em(self):
        return [{"板块名称": "银行"}, {"板块名称": "机器人"}]

    def stock_board_industry_cons_em(self, symbol):
        return {
            "银行": [{"代码": "000001"}, {"代码": "000002"}],
            "机器人": [{"代码": "300001"}],
        }[symbol]

    def stock_board_industry_hist_em(self, symbol):
        return [
            {"日期": "2026-06-16", "涨跌幅": 1.0},
            {"日期": "2026-06-17", "涨跌幅": 2.0},
            {"日期": "2026-06-18", "涨跌幅": 3.0},
        ]


def test_akshare_provider_maps_stock_universe_and_boards():
    provider = AkShareProvider(client=FakeAkshareClient())

    stocks = provider.get_stocks()

    assert [(stock.symbol, stock.name, stock.board) for stock in stocks] == [
        ("000001", "平安银行", Board.MAIN),
        ("300001", "创业样本", Board.GEM),
        ("688001", "科创样本", Board.STAR),
        ("430001", "北交样本", Board.BSE),
    ]


def test_akshare_provider_maps_daily_bars_with_as_of_date():
    provider = AkShareProvider(client=FakeAkshareClient())

    bars = provider.get_daily_bars("000001", lookback_days=2, as_of="2026-06-18")

    assert [bar.date for bar in bars] == ["2026-06-17", "2026-06-18"]
    assert bars[-1].close == 11.3
    assert bars[-1].amount == 1_200_000_000


def test_akshare_provider_maps_sector_membership():
    provider = AkShareProvider(client=FakeAkshareClient())

    membership = provider.get_sector_membership()

    assert membership["000001"] == "银行"
    assert membership["300001"] == "机器人"


def test_akshare_provider_maps_sector_returns_with_as_of_date():
    provider = AkShareProvider(client=FakeAkshareClient())

    sector_returns = provider.get_sector_returns(lookback_days=2, as_of="2026-06-17")

    assert sector_returns["银行"] == [0.01, 0.02]
    assert sector_returns["机器人"] == [0.01, 0.02]


def test_akshare_provider_requires_akshare_when_client_is_not_injected(monkeypatch):
    original_import = __import__

    def fail_akshare_import(name, *args, **kwargs):
        if name == "akshare":
            raise ModuleNotFoundError(name)
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", fail_akshare_import)

    with pytest.raises(RuntimeError, match="akshare"):
        AkShareProvider()
