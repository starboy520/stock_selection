from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import yaml

from stock_selection.config import load_config
from stock_selection.daily import DailyOptions, run_daily
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.providers.tushare_provider import TushareProvider
from stock_selection.ranking import run_selection
from stock_selection.report import render_csv, render_json, render_table
from stock_selection.validation import (
    build_signal_samples,
    render_validation_report,
    validate_selection,
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code)

    if args.command == "run":
        return _run_command(parser, args)
    if args.command == "validate":
        return _validate_command(parser, args)
    if args.command == "daily":
        return _daily_command(parser, args)
    return 2


def _run_command(parser: argparse.ArgumentParser, args) -> int:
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

    rendered_output = _render_candidates(args.output, candidates)
    if args.output_file:
        _write_output_file(Path(args.output_file), rendered_output)
        print(f"已写入输出文件：{args.output_file}")
    elif args.output == "csv":
        print(rendered_output, end="")
    else:
        print(rendered_output)

    if args.diagnostics:
        print(_render_diagnostics(provider, len(candidates)))

    return 0


def _validate_command(parser: argparse.ArgumentParser, args) -> int:
    try:
        signal_date = date.fromisoformat(args.signal_date)
        if args.end_date is not None:
            end_date = date.fromisoformat(args.end_date)
        else:
            end_date = signal_date + timedelta(days=args.horizon)
    except ValueError:
        return _parser_error(parser, "dates must use YYYY-MM-DD format")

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
        group_by = _parse_group_by(args.group_by)
    except ValueError as exc:
        return _parser_error(parser, str(exc))

    try:
        provider = _build_provider(args.provider, args.cache_dir, args.max_stocks)
    except RuntimeError as exc:
        return _parser_error(parser, str(exc))

    try:
        report = validate_selection(
            config,
            provider,
            signal_date=signal_date.isoformat(),
            end_date=end_date.isoformat(),
            horizon=args.horizon,
            allow_missing_sector=args.allow_missing_sector,
            target_return=args.target_return,
            group_by=group_by,
        )
    except RuntimeError as exc:
        return _parser_error(parser, str(exc))

    rendered_output = render_validation_report(report)
    if args.sample_file:
        sample_output = json.dumps(
            build_signal_samples(report),
            ensure_ascii=False,
            indent=2,
        )
        _write_output_file(Path(args.sample_file), sample_output + "\n")
        print(f"已写入信号样本文件：{args.sample_file}")
    if args.output_file:
        _write_output_file(Path(args.output_file), rendered_output + "\n")
        print(f"已写入输出文件：{args.output_file}")
    else:
        print(rendered_output)
    return 0


def _daily_command(parser: argparse.ArgumentParser, args) -> int:
    if args.date == "auto":
        run_date = date.today().isoformat()
    else:
        try:
            run_date = date.fromisoformat(args.date).isoformat()
        except ValueError:
            return _parser_error(parser, "--date must be auto or YYYY-MM-DD")

    try:
        horizons = _parse_horizons(args.horizons)
        group_by = _parse_group_by(args.group_by)
    except ValueError as exc:
        return _parser_error(parser, str(exc))

    try:
        config = load_config(Path(args.config))
    except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError) as exc:
        return _parser_error(parser, f"failed to load config {args.config}: {exc}")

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
        result = run_daily(
            config,
            provider,
            DailyOptions(
                run_date=run_date,
                output_dir=Path(args.output_dir),
                horizons=horizons,
                top=args.top,
                target_return=args.target_return,
                group_by=group_by,
                allow_missing_sector=args.allow_missing_sector,
                force=args.force,
            ),
        )
    except RuntimeError as exc:
        return _parser_error(parser, str(exc))

    print(_render_daily_result(result))
    return 0


def _build_provider(
    name: str,
    cache_dir: str | None = None,
    max_stocks: int | None = None,
):
    if name == "fixture":
        return FixtureProvider()
    if name == "tushare":
        return TushareProvider(cache_dir=cache_dir, max_stocks=max_stocks)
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
        choices=["fixture", "tushare"],
        help="数据源：fixture 为内置样例，tushare 为真实行情",
    )
    run_parser.add_argument(
        "--output",
        default="table",
        choices=["table", "csv", "json"],
        help="输出格式",
    )
    run_parser.add_argument("--output-file", help="把结果写入文件")
    run_parser.add_argument("--top", type=_positive_int, help="输出前 N 个候选")
    run_parser.add_argument(
        "--cache-dir",
        default=".cache/stock_selection/tushare",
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

    validate_parser = subparsers.add_parser("validate", help="复盘验证候选表现")
    validate_parser.add_argument(
        "--signal-date",
        required=True,
        help="信号日，格式 YYYY-MM-DD",
    )
    validate_parser.add_argument(
        "--end-date",
        help="复盘截止日，格式 YYYY-MM-DD；默认使用信号日加 horizon 的自然日",
    )
    validate_parser.add_argument(
        "--horizon",
        type=_positive_int,
        default=5,
        help="信号日后第 N 根可用K线收益",
    )
    validate_parser.add_argument("--config", default="config.yaml", help="配置文件路径")
    validate_parser.add_argument(
        "--provider",
        default="fixture",
        choices=["fixture", "tushare"],
        help="数据源：fixture 为内置样例，tushare 为真实行情",
    )
    validate_parser.add_argument("--top", type=_positive_int, help="验证前 N 个候选")
    validate_parser.add_argument(
        "--cache-dir",
        default=".cache/stock_selection/tushare",
        help="真实数据源缓存目录",
    )
    validate_parser.add_argument(
        "--max-stocks",
        type=_positive_int,
        help="限制真实数据源股票数量，用于首次冒烟试跑",
    )
    validate_parser.add_argument(
        "--allow-missing-sector",
        action="store_true",
        help="板块数据缺失时仍按趋势候选降级输出",
    )
    validate_parser.add_argument(
        "--sentiment",
        choices=["off", "keyword"],
        help="情绪模块模式",
    )
    validate_parser.add_argument(
        "--target-return",
        type=float,
        default=0.03,
        help="目标成功率阈值，例如 0.03 表示未来窗口最高涨幅达到 3%",
    )
    validate_parser.add_argument(
        "--group-by",
        help="逗号分隔分组字段：entry_state,leader_type,sector",
    )
    validate_parser.add_argument("--sample-file", help="把复盘信号样本写入 JSON 文件")
    validate_parser.add_argument("--output-file", help="把复盘结果写入文件")

    daily_parser = subparsers.add_parser("daily", help="运行每日选股和复盘任务")
    daily_parser.add_argument(
        "--date",
        default="auto",
        help="运行日期，auto 或 YYYY-MM-DD；默认 auto",
    )
    daily_parser.add_argument("--config", default="config.yaml", help="配置文件路径")
    daily_parser.add_argument(
        "--provider",
        default="tushare",
        choices=["fixture", "tushare"],
        help="数据源：默认 tushare；fixture 用于测试和演示",
    )
    daily_parser.add_argument(
        "--horizons",
        default="1,3,5",
        help="逗号分隔复盘周期，例如 1,3,5",
    )
    daily_parser.add_argument("--top", type=_positive_int, help="输出前 N 个候选")
    daily_parser.add_argument(
        "--target-return",
        type=float,
        default=0.03,
        help="目标成功率阈值，例如 0.03 表示未来窗口最高涨幅达到 3%",
    )
    daily_parser.add_argument(
        "--group-by",
        default="entry_state,leader_type,sector",
        help="逗号分隔分组字段：entry_state,leader_type,sector",
    )
    daily_parser.add_argument(
        "--output-dir",
        default="outputs",
        help="每日结果输出目录",
    )
    daily_parser.add_argument(
        "--cache-dir",
        default=".cache/stock_selection/tushare",
        help="真实数据源缓存目录",
    )
    daily_parser.add_argument(
        "--max-stocks",
        type=_positive_int,
        help="限制真实数据源股票数量，用于首次冒烟试跑",
    )
    daily_parser.add_argument(
        "--allow-missing-sector",
        action="store_true",
        help="板块数据缺失时仍按趋势候选降级输出",
    )
    daily_parser.add_argument(
        "--sentiment",
        choices=["off", "keyword"],
        help="情绪模块模式",
    )
    daily_parser.add_argument(
        "--force",
        action="store_true",
        help="重新生成已存在的 daily 和 signals 文件",
    )

    return parser


def _positive_int(value: str) -> int:
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("--top must be at least 1")
    return parsed


def _parse_group_by(value: str | None) -> list[str]:
    if not value:
        return []
    allowed = {"entry_state", "leader_type", "sector"}
    fields = [field.strip() for field in value.split(",") if field.strip()]
    invalid_fields = [field for field in fields if field not in allowed]
    if invalid_fields:
        raise ValueError(
            "--group-by only supports entry_state, leader_type, sector; "
            f"invalid: {', '.join(invalid_fields)}"
        )
    return fields


def _parse_horizons(value: str) -> list[int]:
    horizons: list[int] = []
    for item in value.split(","):
        item = item.strip()
        if not item:
            continue
        horizon = int(item)
        if horizon < 1:
            raise ValueError("--horizons values must be at least 1")
        horizons.append(horizon)
    if not horizons:
        raise ValueError("--horizons must include at least one value")
    return horizons


def _parser_error(parser: argparse.ArgumentParser, message: str) -> int:
    parser.print_usage(sys.stderr)
    print(f"{parser.prog}: error: {message}", file=sys.stderr)
    return 2


def _render_candidates(output_format: str, candidates) -> str:
    if output_format == "json":
        return render_json(candidates)
    if output_format == "csv":
        return render_csv(candidates)
    if output_format == "table":
        return render_table(candidates)
    raise ValueError(f"unsupported output format: {output_format}")


def _write_output_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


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


def _render_daily_result(result) -> str:
    lines = [f"每日任务：{result.run_date}"]
    if result.selection_written:
        lines.append("当日选股：已生成")
    elif result.skipped_reason:
        lines.append(f"当日选股：跳过，{result.skipped_reason}")
    else:
        lines.append("当日选股：已存在，跳过")
    lines.append(
        f"复盘样本：新增 {len(result.validation_written)} 个，"
        f"跳过 {len(result.validation_skipped)} 个"
    )
    lines.append(f"汇总报告：已更新 {result.summary_path}")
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
