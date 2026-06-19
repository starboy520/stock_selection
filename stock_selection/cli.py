from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from stock_selection.config import load_config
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
    elif args.output == "table":
        print(render_table(candidates))
    else:
        return 2

    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="stock-select")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("--date", required=True)
    run_parser.add_argument("--config", default="config.yaml")
    run_parser.add_argument("--provider", default="fixture", choices=["fixture"])
    run_parser.add_argument(
        "--output",
        default="table",
        choices=["table", "csv", "json"],
    )
    run_parser.add_argument("--top", type=_positive_int)
    run_parser.add_argument("--sentiment", choices=["off", "keyword"])

    return parser


def _positive_int(value: str) -> int:
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("--top must be at least 1")
    return parsed


if __name__ == "__main__":
    raise SystemExit(main())
