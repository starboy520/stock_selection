from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_signal_samples(signals_dir: Path) -> tuple[list[dict[str, Any]], list[str]]:
    samples: list[dict[str, Any]] = []
    warnings: list[str] = []
    if not signals_dir.exists():
        return samples, warnings

    for path in sorted(signals_dir.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            warnings.append(f"{path.name} 读取失败：{exc}")
            continue

        horizon = payload.get("horizon")
        signal_date = payload.get("signal_date")
        for sample in payload.get("samples", []):
            if isinstance(sample, dict):
                enriched = dict(sample)
                enriched["horizon"] = horizon
                enriched["signal_date"] = signal_date
                samples.append(enriched)
    return samples, warnings


def render_validation_summary(signals_dir: Path) -> str:
    samples, warnings = load_signal_samples(signals_dir)
    lines = ["# 复盘汇总", ""]

    if not samples:
        lines.append("总样本数：0")
        if warnings:
            lines.extend(["", "## 异常文件"])
            lines.extend(f"- {warning}" for warning in warnings)
        return "\n".join(lines)

    lines.extend(
        [
            f"总样本数：{len(samples)}",
            f"宽松成功率：{_success_rate(samples, 'wide_success')}",
            f"目标成功率：{_success_rate(samples, 'target_success')}",
            f"平均收益：{_average_return(samples)}",
            "",
        ]
    )
    lines.extend(_render_group("按周期", samples, lambda sample: f"h{sample.get('horizon')}"))
    lines.extend(_render_group("按入场状态", samples, lambda sample: _text(sample, "entry_state")))
    lines.extend(_render_group("按龙头类型", samples, lambda sample: _text(sample, "leader_type")))
    lines.extend(_render_group("按板块", samples, lambda sample: _text(sample, "sector")))

    if warnings:
        lines.extend(["", "## 异常文件"])
        lines.extend(f"- {warning}" for warning in warnings)

    return "\n".join(lines)


def _render_group(title: str, samples: list[dict[str, Any]], key_fn) -> list[str]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for sample in samples:
        groups.setdefault(key_fn(sample), []).append(sample)

    lines = [f"## {title}"]
    for value, group_samples in sorted(
        groups.items(),
        key=lambda entry: (-len(entry[1]), entry[0]),
    ):
        lines.append(
            " ".join(
                [
                    value,
                    f"样本{len(group_samples)}",
                    f"宽松成功率{_success_rate(group_samples, 'wide_success')}",
                    f"目标成功率{_success_rate(group_samples, 'target_success')}",
                    f"平均收益{_average_return(group_samples)}",
                ]
            )
        )
    lines.append("")
    return lines


def _success_rate(samples: list[dict[str, Any]], field_name: str) -> str:
    values = [sample.get(field_name) for sample in samples if sample.get(field_name) is not None]
    if not values:
        return "数据不足"
    return _percent(sum(1 for value in values if value) / len(values))


def _average_return(samples: list[dict[str, Any]]) -> str:
    values = [
        sample.get("forward_return")
        for sample in samples
        if sample.get("forward_return") is not None
    ]
    if not values:
        return "数据不足"
    return _percent(sum(values) / len(values))


def _percent(value: float) -> str:
    return f"{value * 100:.2f}%"


def _text(sample: dict[str, Any], field_name: str) -> str:
    value = sample.get(field_name)
    return str(value) if value else "未知"
