from __future__ import annotations

import csv
import io
import json
from typing import Any

from stock_selection.models import Candidate


CSV_FIELDS = [
    "rank",
    "symbol",
    "name",
    "sector",
    "composite_score",
    "sector_score",
    "trend_score",
    "leader_score",
    "leader_type",
    "sentiment_score",
    "shape_risk_score",
    "entry_state",
    "entry_reasons",
    "reasons",
    "risk_notes",
    "observation_conditions",
    "risk_lines",
    "invalidation_conditions",
]


def render_table(candidates: list[Candidate]) -> str:
    lines = [
        "排名 股票代码 股票名称 所属板块 综合分 板块分 趋势分 龙头分 龙头类型 情绪分 形态风险分 入场状态"
    ]

    for rank, candidate in enumerate(candidates, start=1):
        lines.append(
            " ".join(
                [
                    str(rank),
                    candidate.stock.symbol,
                    candidate.stock.name,
                    candidate.sector,
                    _score(candidate.composite_score),
                    _score(candidate.sector_score),
                    _score(candidate.trend_score),
                    _score(candidate.leader_score),
                    candidate.leader_type.value,
                    _score(candidate.sentiment_score),
                    _score(candidate.risk_score),
                    candidate.entry_assessment.state.value,
                ]
            )
        )
        lines.append(f"入场判断：{_join_items(candidate.entry_assessment.reasons)}")
        lines.append(f"理由：{_join_items(candidate.reasons)}")
        if candidate.risk_notes:
            lines.append(f"风险提示：{_join_items(candidate.risk_notes)}")
        lines.append(
            f"观察计划：{_join_items(candidate.watch_plan.observation_conditions)}"
        )
        lines.append(f"风险线：{_join_items(candidate.watch_plan.risk_lines)}")
        lines.append(
            f"失效条件：{_join_items(candidate.watch_plan.invalidation_conditions)}"
        )

    return "\n".join(lines)


def render_markdown(candidates: list[Candidate], title: str = "A股盘后候选") -> str:
    lines = [
        f"# {title}",
        "",
        "|排名|股票代码|股票名称|所属板块|综合分|龙头类型|入场状态|形态风险分|",
        "|---:|---|---|---|---:|---|---|---:|",
    ]
    for rank, candidate in enumerate(candidates, start=1):
        lines.append(
            "|".join(
                [
                    "",
                    str(rank),
                    candidate.stock.symbol,
                    candidate.stock.name,
                    candidate.sector,
                    _score(candidate.composite_score),
                    candidate.leader_type.value,
                    candidate.entry_assessment.state.value,
                    _score(candidate.risk_score),
                    "",
                ]
            )
        )
    for rank, candidate in enumerate(candidates, start=1):
        lines.extend(
            [
                "",
                f"## {rank}. {candidate.stock.symbol} {candidate.stock.name}",
                "",
                f"- 所属板块：{candidate.sector}",
                f"- 入场判断：{_join_items(candidate.entry_assessment.reasons)}",
                f"- 入选理由：{_join_items(candidate.reasons)}",
                f"- 风险提示：{_join_items(candidate.risk_notes) if candidate.risk_notes else '无'}",
                f"- 观察计划：{_join_items(candidate.watch_plan.observation_conditions)}",
                f"- 风险线：{_join_items(candidate.watch_plan.risk_lines)}",
                f"- 失效条件：{_join_items(candidate.watch_plan.invalidation_conditions)}",
            ]
        )
    return "\n".join(lines)


def render_csv(candidates: list[Candidate]) -> str:
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=CSV_FIELDS)
    writer.writeheader()
    writer.writerows(
        _candidate_csv_row(rank, candidate)
        for rank, candidate in enumerate(candidates, start=1)
    )
    return output.getvalue()


def render_json(candidates: list[Candidate]) -> str:
    return json.dumps(
        [
            _candidate_json(rank, candidate)
            for rank, candidate in enumerate(candidates, start=1)
        ],
        ensure_ascii=False,
        indent=2,
    )


def _candidate_csv_row(rank: int, candidate: Candidate) -> dict[str, Any]:
    return {
        "rank": rank,
        "symbol": candidate.stock.symbol,
        "name": candidate.stock.name,
        "sector": candidate.sector,
        "composite_score": candidate.composite_score,
        "sector_score": candidate.sector_score,
        "trend_score": candidate.trend_score,
        "leader_score": candidate.leader_score,
        "leader_type": candidate.leader_type.value,
        "sentiment_score": candidate.sentiment_score,
        "shape_risk_score": candidate.risk_score,
        "entry_state": candidate.entry_assessment.state.value,
        "entry_reasons": _join_items(candidate.entry_assessment.reasons),
        "reasons": _join_items(candidate.reasons),
        "risk_notes": _join_items(candidate.risk_notes),
        "observation_conditions": _join_items(
            candidate.watch_plan.observation_conditions
        ),
        "risk_lines": _join_items(candidate.watch_plan.risk_lines),
        "invalidation_conditions": _join_items(
            candidate.watch_plan.invalidation_conditions
        ),
    }


def _candidate_json(rank: int, candidate: Candidate) -> dict[str, Any]:
    return {
        "rank": rank,
        "symbol": candidate.stock.symbol,
        "name": candidate.stock.name,
        "sector": candidate.sector,
        "composite_score": candidate.composite_score,
        "sector_score": candidate.sector_score,
        "trend_score": candidate.trend_score,
        "leader_score": candidate.leader_score,
        "leader_type": candidate.leader_type.value,
        "sentiment_score": candidate.sentiment_score,
        "shape_risk_score": candidate.risk_score,
        "entry_state": candidate.entry_assessment.state.value,
        "entry_reasons": candidate.entry_assessment.reasons,
        "reasons": candidate.reasons,
        "risk_notes": candidate.risk_notes,
        "watch_plan": {
            "observation_conditions": candidate.watch_plan.observation_conditions,
            "risk_lines": candidate.watch_plan.risk_lines,
            "invalidation_conditions": candidate.watch_plan.invalidation_conditions,
        },
    }


def _join_items(items: list[str]) -> str:
    return "；".join(items)


def _score(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")
