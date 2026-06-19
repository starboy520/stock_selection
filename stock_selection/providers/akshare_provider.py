from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from stock_selection.models import Board, DailyBar, NewsItem, Stock
from stock_selection.providers.diagnostics import ProviderDiagnostics


class AkShareProvider:
    def __init__(
        self,
        client: Any | None = None,
        cache_dir: Path | str | None = None,
        max_stocks: int | None = None,
    ) -> None:
        self._client = client if client is not None else _load_akshare()
        self._cache_dir = Path(cache_dir) if cache_dir is not None else None
        self._max_stocks = max_stocks
        self.diagnostics = ProviderDiagnostics()

    def get_stocks(self) -> list[Stock]:
        rows = self._cached_records(
            "stocks.json",
            self._client.stock_info_a_code_name,
        )
        stocks = [
            Stock(
                symbol=str(row["code"]),
                name=str(row["name"]),
                board=_infer_board(str(row["code"])),
            )
            for row in rows
        ]
        if self._max_stocks is not None:
            stocks = stocks[: self._max_stocks]
        self.diagnostics.stocks_loaded = len(stocks)
        return stocks

    def get_daily_bars(
        self,
        symbol: str,
        lookback_days: int,
        as_of: str | None = None,
    ) -> list[DailyBar]:
        end = _parse_date(as_of) if as_of else date.today()
        start = end - timedelta(days=lookback_days * 3)
        try:
            rows = self._cached_records(
                f"daily_{symbol}_{end:%Y%m%d}_{lookback_days}.json",
                lambda: self._client.stock_zh_a_hist(
                    symbol=symbol,
                    period="daily",
                    start_date=start.strftime("%Y%m%d"),
                    end_date=end.strftime("%Y%m%d"),
                    adjust="",
                ),
            )
        except RuntimeError as exc:
            self.diagnostics.warnings.append(f"{symbol} 东方财富日线失败，尝试备用接口：{exc}")
            try:
                rows = self._cached_records(
                    f"daily_fallback_{symbol}_{end:%Y%m%d}_{lookback_days}.json",
                    lambda: self._client.stock_zh_a_daily(
                        symbol=_exchange_symbol(symbol),
                        start_date=start.strftime("%Y%m%d"),
                        end_date=end.strftime("%Y%m%d"),
                        adjust="",
                    ),
                )
            except RuntimeError as fallback_exc:
                self.diagnostics.daily_bar_requests += 1
                self.diagnostics.warnings.append(f"{symbol} K线请求失败：{fallback_exc}")
                return []
        bars = [_daily_bar_from_row(row) for row in rows]
        bars = [bar for bar in bars if as_of is None or bar.date <= as_of]
        selected = bars[-lookback_days:]
        self.diagnostics.daily_bar_requests += 1
        self.diagnostics.daily_bar_rows += len(selected)
        if len(selected) < lookback_days:
            self.diagnostics.warnings.append(f"{symbol} K线数量不足")
        return selected

    def get_sector_membership(self) -> dict[str, str]:
        membership: dict[str, str] = {}
        sectors = self._sector_names()
        if not sectors:
            return {}
        for sector in sectors:
            try:
                rows = self._cached_records(
                    f"sector_members_{_safe_name(sector)}.json",
                    lambda sector=sector: self._client.stock_board_industry_cons_em(
                        symbol=sector
                    ),
                )
            except RuntimeError as exc:
                self.diagnostics.warnings.append(f"{sector} 板块成员请求失败：{exc}")
                continue
            for row in rows:
                code = str(row.get("代码", ""))
                if code:
                    membership[code] = sector
        self.diagnostics.sector_membership_count = len(membership)
        return membership

    def get_sector_returns(
        self,
        lookback_days: int,
        as_of: str | None = None,
    ) -> dict[str, list[float]]:
        result: dict[str, list[float]] = {}
        sectors = self._sector_names()
        if not sectors:
            return {}
        for sector in sectors:
            try:
                rows = self._cached_records(
                    f"sector_returns_{_safe_name(sector)}.json",
                    lambda sector=sector: self._client.stock_board_industry_hist_em(
                        symbol=sector
                    ),
                )
            except RuntimeError as exc:
                self.diagnostics.warnings.append(f"{sector} 板块收益请求失败：{exc}")
                continue
            returns = [
                _percent(row["涨跌幅"])
                for row in rows
                if as_of is None or str(row["日期"]) <= as_of
            ]
            if returns:
                result[sector] = returns[-lookback_days:]
        self.diagnostics.sector_return_count = len(result)
        return result

    def get_news(self, date: str) -> list[NewsItem]:
        return []

    def _sector_names(self) -> list[str]:
        try:
            sectors = [
                str(row["板块名称"])
                for row in self._cached_records(
                    "sector_names.json",
                    self._client.stock_board_industry_name_em,
                )
            ]
        except RuntimeError as exc:
            self.diagnostics.warnings.append(f"板块列表请求失败：{exc}")
            return []
        self.diagnostics.sector_count = len(sectors)
        return sectors

    def _cached_records(self, filename: str, fetcher) -> list[dict[str, Any]]:
        if self._cache_dir is None:
            return _records(fetcher())

        self._cache_dir.mkdir(parents=True, exist_ok=True)
        path = self._cache_dir / filename
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))

        try:
            records = _json_safe_records(_records(fetcher()))
        except Exception as exc:
            self.diagnostics.warnings.append(f"AkShare request failed: {exc}")
            raise RuntimeError(f"AkShare request failed: {exc}") from exc
        path.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
        return records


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
        date=str(_row_value(row, "日期", "date")),
        open=float(_row_value(row, "开盘", "open")),
        high=float(_row_value(row, "最高", "high")),
        low=float(_row_value(row, "最低", "low")),
        close=float(_row_value(row, "收盘", "close")),
        volume=float(_row_value(row, "成交量", "volume")),
        amount=float(_row_value(row, "成交额", "amount")),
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


def _row_value(row: dict[str, Any], *names: str) -> Any:
    for name in names:
        if name in row:
            return row[name]
    raise KeyError(names[0])


def _exchange_symbol(symbol: str) -> str:
    if symbol.startswith(("6", "9")):
        return f"sh{symbol}"
    if symbol.startswith(("4", "8")):
        return f"bj{symbol}"
    return f"sz{symbol}"


def _json_safe_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {key: _json_safe_value(value) for key, value in record.items()}
        for record in records
    ]


def _json_safe_value(value: Any) -> Any:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    return value


def _safe_name(value: str) -> str:
    return "".join(char if char.isalnum() else "_" for char in value)
