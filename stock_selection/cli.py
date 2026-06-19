from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from pathlib import Path

import yaml

from stock_selection.config import load_config
from stock_selection.providers.akshare_provider import AkShareProvider
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.ranking import run_selection
from stock_selection.report import render_csv, render_json, render_table


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code)

    if args.command != "run":
        return 2

    try:
        date.fromisoformat(args.date)
    except ValueError:
        return _parser_error(parser, "--date must use YYYY-MM-DD format")

    try:
        config = load_config(Path(args.config))
    except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError) as exc:
        return _parser_error(parser, f"failed to load config {args.config}: {exc}")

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

    try:
        provider = _build_provider(args.provider, args.cache_dir, args.max_stocks)
    except RuntimeError as exc:
        return _parser_error(parser, str(exc))

    try:
        candidates = run_selection(
            config,
            provider,
            date=args.date,
            allow_missing_sector=args.allow_missing_sector,
        )
    except RuntimeError as exc:
        return _parser_error(parser, str(exc))

    if args.output == "json":
        print(render_json(candidates))
    elif args.output == "csv":
        print(render_csv(candidates), end="")
    elif args.output == "table":
        print(render_table(candidates))
    else:
        return 2

    if args.diagnostics:
        print(_render_diagnostics(provider, len(candidates)))

    return 0


def _build_provider(
    name: str,
    cache_dir: str | None = None,
    max_stocks: int | None = None,
):
    if name == "fixture":
        return FixtureProvider()
    if name == "akshare":
        return AkShareProvider(cache_dir=cache_dir, max_stocks=max_stocks)
    raise RuntimeError(f"unsupported provider: {name}")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stock-select",
        description="A股盘后候选股票筛选工具",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="运行一次盘后选股")
    run_parser.add_argument("--date", required=True, help="候选日，格式 YYYY-MM-DD")
    run_parser.add_argument("--config", default="config.yaml", help="配置文件路径")
    run_parser.add_argument(
        "--provider",
        default="fixture",
        choices=["fixture", "akshare"],
        help="数据源：fixture 为内置样例，akshare 为真实行情",
    )
    run_parser.add_argument(
        "--output",
        default="table",
        choices=["table", "csv", "json"],
        help="输出格式",
    )
    run_parser.add_argument("--top", type=_positive_int, help="输出前 N 个候选")
    run_parser.add_argument(
        "--cache-dir",
        default=".cache/stock_selection/akshare",
        help="真实数据源缓存目录",
    )
    run_parser.add_argument(
        "--max-stocks",
        type=_positive_int,
        help="限制真实数据源股票数量，用于首次冒烟试跑",
    )
    run_parser.add_argument(
        "--diagnostics",
        action="store_true",
        help="输出数据质量诊断摘要",
    )
    run_parser.add_argument(
        "--allow-missing-sector",
        action="store_true",
        help="板块数据缺失时仍按趋势候选降级输出",
    )
    run_parser.add_argument(
        "--sentiment",
        choices=["off", "keyword"],
        help="情绪模块模式",
    )

    return parser


def _positive_int(value: str) -> int:
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("--top must be at least 1")
    return parsed


def _parser_error(parser: argparse.ArgumentParser, message: str) -> int:
    parser.print_usage(sys.stderr)
    print(f"{parser.prog}: error: {message}", file=sys.stderr)
    return 2


def _render_diagnostics(provider, candidate_count: int) -> str:
    lines = ["数据诊断：", f"候选数量：{candidate_count}"]
    diagnostics = getattr(provider, "diagnostics", None)
    if diagnostics is None:
        lines.append("provider 未提供详细诊断")
        return "\n".join(lines)

    report = diagnostics.report()
    lines.extend(
        [
            f"股票数量：{report['stocks_loaded']}",
            f"K线请求：{report['daily_bar_requests']}",
            f"K线行数：{report['daily_bar_rows']}",
            f"板块数量：{report['sector_count']}",
            f"板块成员映射：{report['sector_membership_count']}",
            f"板块收益数量：{report['sector_return_count']}",
        ]
    )
    warnings = report["warnings"]
    if warnings:
        visible_warnings = _unique_items(warnings)[:8]
        lines.append("警告：" + "；".join(visible_warnings))
        hidden_count = len(_unique_items(warnings)) - len(visible_warnings)
        if hidden_count > 0:
            lines.append(f"另有 {hidden_count} 条警告未显示")
    return "\n".join(lines)


def _unique_items(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
