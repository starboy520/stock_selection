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
        provider = _build_provider(args.provider)
    except RuntimeError as exc:
        return _parser_error(parser, str(exc))

    candidates = run_selection(config, provider, date=args.date)

    if args.output == "json":
        print(render_json(candidates))
    elif args.output == "csv":
        print(render_csv(candidates), end="")
    elif args.output == "table":
        print(render_table(candidates))
    else:
        return 2

    return 0


def _build_provider(name: str):
    if name == "fixture":
        return FixtureProvider()
    if name == "akshare":
        return AkShareProvider()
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


if __name__ == "__main__":
    raise SystemExit(main())
