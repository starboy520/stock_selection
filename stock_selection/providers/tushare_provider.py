from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from stock_selection.models import (
    Board,
    DailyBar,
    DailyBasic,
    HotRank,
    MoneyFlow,
    NewsItem,
    Stock,
    StockLimit,
    TopListItem,
)
from stock_selection.providers.diagnostics import ProviderDiagnostics


class TushareProvider:
    def __init__(
        self,
        client: Any | None = None,
        token: str | None = None,
        cache_dir: Path | str | None = None,
        max_stocks: int | None = None,
    ) -> None:
        self._client = client if client is not None else _load_tushare(token)
        self._cache_dir = Path(cache_dir) if cache_dir is not None else None
        self._max_stocks = max_stocks
        self._stock_symbols: list[str] = []
        self._record_cache: dict[str, list[dict[str, Any]]] = {}
        self._daily_index_cache: dict[str, dict[str, dict[str, Any]]] = {}
        self.diagnostics = ProviderDiagnostics()

    def get_stocks(self) -> list[Stock]:
        rows = self._cached_records(
            "stocks.json",
            lambda: self._client.stock_basic(
                exchange="",
                list_status="L",
                fields="ts_code,symbol,name,market,list_status",
            ),
        )
        stocks = [
            Stock(
                symbol=str(row["symbol"]).zfill(6),
                name=str(row["name"]),
                board=_infer_board(str(row["symbol"]).zfill(6), str(row.get("market", ""))),
            )
            for row in rows
        ]
        if self._max_stocks is not None:
            stocks = stocks[: self._max_stocks]
        self._stock_symbols = [stock.symbol for stock in stocks]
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
            rows = self._daily_records_for_symbol(symbol, start, end)
        except RuntimeError as exc:
            self.diagnostics.warnings.append(f"{symbol} 批量日线失败，尝试单股接口：{exc}")
            try:
                rows = self._cached_records(
                    f"daily_{symbol}_{end:%Y%m%d}_{lookback_days}.json",
                    lambda: self._client.daily(
                        ts_code=_ts_code(symbol),
                        start_date=start.strftime("%Y%m%d"),
                        end_date=end.strftime("%Y%m%d"),
                    ),
                )
            except RuntimeError as fallback_exc:
                self.diagnostics.daily_bar_requests += 1
                self.diagnostics.warnings.append(f"{symbol} 日线请求失败：{fallback_exc}")
                return []

        bars = [_daily_bar_from_row(row) for row in rows]
        bars = sorted(bars, key=lambda bar: bar.date)
        bars = [bar for bar in bars if as_of is None or bar.date <= as_of]
        selected = bars[-lookback_days:]
        self.diagnostics.daily_bar_requests += 1
        self.diagnostics.daily_bar_rows += len(selected)
        if len(selected) < lookback_days:
            self.diagnostics.warnings.append(f"{symbol} K线数量不足")
        return selected

    def get_sector_membership(self) -> dict[str, str]:
        membership: dict[str, str] = {}

        try:
            rows = self._cached_records(
                "concept_members.json",
                lambda: self._client.dc_concept_cons(
                    fields="ts_code,name,concept_name",
                ),
            )
        except RuntimeError as exc:
            self.diagnostics.warnings.append(f"Tushare 概念成分请求失败：{exc}")
            rows = []

        for row in rows:
            symbol = _symbol_from_ts_code(str(row.get("ts_code", "")))
            concept = _sector_name_from_concept_row(row)
            if symbol and concept and symbol not in membership:
                membership[symbol] = concept

        if not membership:
            membership = self._industry_membership()

        sectors = set(membership.values())
        self.diagnostics.sector_count = len(sectors)
        self.diagnostics.sector_membership_count = len(membership)
        return membership

    def get_sector_returns(
        self,
        lookback_days: int,
        as_of: str | None = None,
    ) -> dict[str, list[float]]:
        membership = self.get_sector_membership()
        if not membership:
            return {}

        symbols = self._stock_symbols or [symbol for symbol in membership][: self._max_stocks]
        grouped_returns: dict[str, list[list[float]]] = {}
        for symbol in symbols:
            sector = membership.get(symbol)
            if sector is None:
                continue
            bars = self.get_daily_bars(symbol, lookback_days + 1, as_of=as_of)
            returns = _daily_returns(bars)[-lookback_days:]
            if len(returns) < lookback_days:
                continue
            grouped_returns.setdefault(sector, []).append(returns)

        sector_returns = {
            sector: _average_aligned_returns(member_returns)
            for sector, member_returns in grouped_returns.items()
            if member_returns
        }
        self.diagnostics.sector_return_count = len(sector_returns)
        return sector_returns

    def get_news(self, date: str) -> list[NewsItem]:
        return []

    def get_daily_basic(self, as_of: str) -> dict[str, DailyBasic]:
        rows = self._cached_records(
            f"daily_basic_{_compact_date(as_of)}.json",
            lambda: self._client.daily_basic(
                trade_date=_compact_date(as_of),
                fields="ts_code,trade_date,turnover_rate,total_mv",
            ),
        )
        return {
            _symbol_from_ts_code(str(row.get("ts_code", ""))): DailyBasic(
                turnover_rate=_optional_float(row.get("turnover_rate")),
                total_mv=_optional_float(row.get("total_mv")),
            )
            for row in rows
            if row.get("ts_code")
        }

    def get_stock_limits(self, as_of: str) -> dict[str, StockLimit]:
        rows = self._cached_records(
            f"stock_limits_{_compact_date(as_of)}.json",
            lambda: self._client.stk_limit(
                trade_date=_compact_date(as_of),
                fields="ts_code,trade_date,up_limit,down_limit",
            ),
        )
        return {
            _symbol_from_ts_code(str(row.get("ts_code", ""))): StockLimit(
                up_limit=_optional_float(row.get("up_limit")),
                down_limit=_optional_float(row.get("down_limit")),
            )
            for row in rows
            if row.get("ts_code")
        }

    def get_moneyflow(self, as_of: str) -> dict[str, MoneyFlow]:
        rows = self._cached_records(
            f"moneyflow_{_compact_date(as_of)}.json",
            lambda: self._client.moneyflow(
                trade_date=_compact_date(as_of),
                fields="ts_code,trade_date,net_mf_amount",
            ),
        )
        return {
            _symbol_from_ts_code(str(row.get("ts_code", ""))): MoneyFlow(
                net_mf_amount=_optional_float(row.get("net_mf_amount")),
            )
            for row in rows
            if row.get("ts_code")
        }

    def get_top_list(self, as_of: str) -> dict[str, TopListItem]:
        rows = self._cached_records(
            f"top_list_{_compact_date(as_of)}.json",
            lambda: self._client.top_list(
                trade_date=_compact_date(as_of),
                fields="ts_code,trade_date,name,amount,explain",
            ),
        )
        return {
            _symbol_from_ts_code(str(row.get("ts_code", ""))): TopListItem(
                reason=str(row.get("explain", row.get("reason", ""))).strip(),
                amount=_optional_float(row.get("amount")),
            )
            for row in rows
            if row.get("ts_code")
        }

    def get_hot_ranks(self, as_of: str) -> dict[str, HotRank]:
        rows = self._cached_records(
            f"ths_hot_{_compact_date(as_of)}.json",
            lambda: self._client.ths_hot(
                trade_date=_compact_date(as_of),
                market="热股",
                is_new="Y",
                fields="trade_date,ts_code,ts_name,rank,pct_change",
            ),
        )
        return {
            _symbol_from_ts_code(str(row.get("ts_code", ""))): HotRank(
                rank=_optional_int(row.get("rank")),
                pct_change=_optional_float(row.get("pct_change")),
            )
            for row in rows
            if row.get("ts_code")
        }

    def get_trading_days(self, start: str, end: str) -> list[str]:
        rows = self._client.trade_cal(
            exchange="SSE",
            start_date=start.replace("-", ""),
            end_date=end.replace("-", ""),
            is_open="1",
            fields="cal_date,is_open",
        )
        days: list[str] = []
        for row in _records(rows):
            if int(row["is_open"]) != 1:
                continue
            raw = str(row["cal_date"])
            days.append(f"{raw[0:4]}-{raw[4:6]}-{raw[6:8]}")
        return sorted(days)

    def _industry_membership(self) -> dict[str, str]:
        try:
            rows = self._cached_records(
                "stock_industry.json",
                lambda: self._client.stock_basic(
                    exchange="",
                    list_status="L",
                    fields="ts_code,symbol,name,industry",
                ),
            )
        except RuntimeError as exc:
            self.diagnostics.warnings.append(f"Tushare 行业分类请求失败：{exc}")
            return {}

        membership: dict[str, str] = {}
        for row in rows:
            sector = str(row.get("industry", "")).strip()
            symbol = str(row.get("symbol", "")).zfill(6)
            if sector and symbol:
                membership[symbol] = sector
        return membership

    def _daily_records_for_symbol(
        self,
        symbol: str,
        start: date,
        end: date,
    ) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for trade_date in self._trading_dates(start, end):
            row = self._daily_index_for_trade_date(trade_date).get(symbol)
            if row is not None:
                rows.append(row)
        return rows

    def _trading_dates(self, start: date, end: date) -> list[str]:
        rows = self._cached_records(
            f"trade_cal_{start:%Y%m%d}_{end:%Y%m%d}.json",
            lambda: self._client.trade_cal(
                exchange="",
                start_date=start.strftime("%Y%m%d"),
                end_date=end.strftime("%Y%m%d"),
                is_open="1",
                fields="cal_date,is_open",
            ),
        )
        return [
            str(row["cal_date"])
            for row in rows
            if str(row.get("is_open", "1")) in {"1", "1.0", "True", "true"}
        ]

    def _daily_index_for_trade_date(self, trade_date: str) -> dict[str, dict[str, Any]]:
        if trade_date not in self._daily_index_cache:
            rows = self._cached_records(
                f"daily_trade_{trade_date}.json",
                lambda: self._client.daily(trade_date=trade_date),
            )
            self._daily_index_cache[trade_date] = {
                _symbol_from_ts_code(str(row.get("ts_code", ""))): row
                for row in rows
                if row.get("ts_code")
            }
        return self._daily_index_cache[trade_date]

    def _cached_records(self, filename: str, fetcher) -> list[dict[str, Any]]:
        if filename in self._record_cache:
            return self._record_cache[filename]

        if self._cache_dir is None:
            records = _records(fetcher())
            self._record_cache[filename] = records
            return records

        self._cache_dir.mkdir(parents=True, exist_ok=True)
        path = self._cache_dir / filename
        if path.exists():
            records = json.loads(path.read_text(encoding="utf-8"))
            self._record_cache[filename] = records
            return records

        try:
            records = _json_safe_records(_records(fetcher()))
        except Exception as exc:
            self.diagnostics.warnings.append(f"Tushare request failed: {exc}")
            raise RuntimeError(f"Tushare request failed: {exc}") from exc
        path.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
        self._record_cache[filename] = records
        return records


def _load_tushare(token: str | None) -> Any:
    resolved_token = token or os.environ.get("TUSHARE_TOKEN")
    if not resolved_token:
        raise RuntimeError(
            "Tushare provider requires token: export TUSHARE_TOKEN='your-token'"
        )
    try:
        import tushare as ts
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "Tushare provider requires optional dependency: "
            'python3 -m pip install -e ".[tushare]"'
        ) from exc
    return ts.pro_api(resolved_token)


def _records(data: Any) -> list[dict[str, Any]]:
    if hasattr(data, "to_dict"):
        return data.to_dict("records")
    return list(data)


def _daily_bar_from_row(row: dict[str, Any]) -> DailyBar:
    return DailyBar(
        date=_date_from_trade_date(row["trade_date"]),
        open=float(row["open"]),
        high=float(row["high"]),
        low=float(row["low"]),
        close=float(row["close"]),
        volume=float(row.get("vol", 0)),
        amount=float(row.get("amount", 0)) * 1000,
    )


def _infer_board(symbol: str, market: str) -> Board:
    if symbol.startswith(("300", "301")) or "创业" in market:
        return Board.GEM
    if symbol.startswith("688") or "科创" in market:
        return Board.STAR
    if symbol.startswith(("4", "8")) or "北交" in market:
        return Board.BSE
    return Board.MAIN


def _ts_code(symbol: str) -> str:
    if symbol.endswith((".SH", ".SZ", ".BJ")):
        return symbol
    if symbol.startswith(("6", "9")):
        return f"{symbol}.SH"
    if symbol.startswith(("4", "8")):
        return f"{symbol}.BJ"
    return f"{symbol}.SZ"


def _symbol_from_ts_code(ts_code: str) -> str:
    if "." not in ts_code:
        return ts_code.zfill(6) if ts_code else ""
    return ts_code.split(".", 1)[0].zfill(6)


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


def _compact_date(value: str) -> str:
    return value.replace("-", "")


def _date_from_trade_date(value: Any) -> str:
    text = str(value)
    if "-" in text:
        return text
    return f"{text[:4]}-{text[4:6]}-{text[6:8]}"


def _optional_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    return float(value)


def _optional_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    return int(value)


def _daily_returns(bars: list[DailyBar]) -> list[float]:
    returns: list[float] = []
    for previous, current in zip(bars, bars[1:]):
        if previous.close == 0:
            continue
        returns.append(current.close / previous.close - 1)
    return returns


def _sector_name_from_concept_row(row: dict[str, Any]) -> str:
    for field in ("concept_name", "theme_name", "industry", "theme_code"):
        value = str(row.get(field, "")).strip()
        if value:
            return value
    return ""


def _average_aligned_returns(member_returns: list[list[float]]) -> list[float]:
    length = min(len(returns) for returns in member_returns)
    aligned = [returns[-length:] for returns in member_returns]
    return [
        sum(returns[index] for returns in aligned) / len(aligned)
        for index in range(length)
    ]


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
