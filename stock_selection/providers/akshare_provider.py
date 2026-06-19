from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from stock_selection.models import Board, DailyBar, NewsItem, Stock


class AkShareProvider:
    def __init__(self, client: Any | None = None) -> None:
        self._client = client if client is not None else _load_akshare()

    def get_stocks(self) -> list[Stock]:
        return [
            Stock(
                symbol=str(row["code"]),
                name=str(row["name"]),
                board=_infer_board(str(row["code"])),
            )
            for row in _records(self._client.stock_info_a_code_name())
        ]

    def get_daily_bars(
        self,
        symbol: str,
        lookback_days: int,
        as_of: str | None = None,
    ) -> list[DailyBar]:
        end = _parse_date(as_of) if as_of else date.today()
        start = end - timedelta(days=lookback_days * 3)
        rows = _records(
            self._client.stock_zh_a_hist(
                symbol=symbol,
                period="daily",
                start_date=start.strftime("%Y%m%d"),
                end_date=end.strftime("%Y%m%d"),
                adjust="",
            )
        )
        bars = [_daily_bar_from_row(row) for row in rows]
        bars = [bar for bar in bars if as_of is None or bar.date <= as_of]
        return bars[-lookback_days:]

    def get_sector_membership(self) -> dict[str, str]:
        membership: dict[str, str] = {}
        for sector in self._sector_names():
            rows = _records(self._client.stock_board_industry_cons_em(symbol=sector))
            for row in rows:
                code = str(row.get("代码", ""))
                if code:
                    membership[code] = sector
        return membership

    def get_sector_returns(
        self,
        lookback_days: int,
        as_of: str | None = None,
    ) -> dict[str, list[float]]:
        result: dict[str, list[float]] = {}
        for sector in self._sector_names():
            rows = _records(self._client.stock_board_industry_hist_em(symbol=sector))
            returns = [
                _percent(row["涨跌幅"])
                for row in rows
                if as_of is None or str(row["日期"]) <= as_of
            ]
            if returns:
                result[sector] = returns[-lookback_days:]
        return result

    def get_news(self, date: str) -> list[NewsItem]:
        return []

    def _sector_names(self) -> list[str]:
        return [
            str(row["板块名称"])
            for row in _records(self._client.stock_board_industry_name_em())
        ]


def _load_akshare() -> Any:
    try:
        import akshare as ak
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "AkShare provider requires optional dependency: "
            'python3 -m pip install -e ".[akshare]"'
        ) from exc
    return ak


def _records(data: Any) -> list[dict[str, Any]]:
    if hasattr(data, "to_dict"):
        return data.to_dict("records")
    return list(data)


def _daily_bar_from_row(row: dict[str, Any]) -> DailyBar:
    return DailyBar(
        date=str(row["日期"]),
        open=float(row["开盘"]),
        high=float(row["最高"]),
        low=float(row["最低"]),
        close=float(row["收盘"]),
        volume=float(row["成交量"]),
        amount=float(row["成交额"]),
    )


def _infer_board(symbol: str) -> Board:
    if symbol.startswith("300"):
        return Board.GEM
    if symbol.startswith("688"):
        return Board.STAR
    if symbol.startswith(("4", "8")):
        return Board.BSE
    return Board.MAIN


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


def _percent(value: Any) -> float:
    return float(value) / 100
