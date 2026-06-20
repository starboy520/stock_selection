from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from stock_selection.models import Candidate
from stock_selection.report import _candidate_json
from stock_selection.validation import ValidationReport

SCHEMA_VERSION = 1


def build_selection_snapshot(
    candidates: list[Candidate],
    date: str,
    provider: str,
    params: dict,
) -> dict:
    candidate_payload = [
        _candidate_json(rank, candidate)
        for rank, candidate in enumerate(candidates, start=1)
    ]
    state_counter: Counter[str] = Counter(
        candidate.entry_assessment.state.value for candidate in candidates
    )
    sector_counter: Counter[str] = Counter(
        candidate.sector for candidate in candidates
    )
    avg_score = (
        round(
            sum(candidate.composite_score for candidate in candidates)
            / len(candidates),
            2,
        )
        if candidates
        else 0.0
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "type": "selection",
        "date": date,
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(),
        "provider": provider,
        "params": params,
        "summary": {
            "candidate_count": len(candidates),
            "avg_composite_score": avg_score,
            "entry_state_distribution": dict(state_counter),
            "sector_distribution": dict(sector_counter),
        },
        "candidates": candidate_payload,
    }


def save_selection_snapshot(data_dir: Path, snapshot: dict) -> Path:
    daily_dir = Path(data_dir) / "daily"
    daily_dir.mkdir(parents=True, exist_ok=True)
    path = daily_dir / f"{snapshot['date']}.json"
    path.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return path


def load_selection_snapshot(data_dir: Path, date: str) -> dict:
    path = Path(data_dir) / "daily" / f"{date}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def list_selection_dates(data_dir: Path) -> tuple[list[dict], list[str]]:
    daily_dir = Path(data_dir) / "daily"
    entries: list[dict] = []
    warnings: list[str] = []
    if not daily_dir.exists():
        return entries, warnings
    for path in sorted(daily_dir.glob("*.json"), reverse=True):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            warnings.append(f"跳过损坏的快照文件：{path.name}")
            continue
        entries.append(
            {
                "date": payload.get("date", path.stem),
                "candidate_count": payload.get("summary", {}).get(
                    "candidate_count", 0
                ),
            }
        )
    return entries, warnings


def latest_selection_date(data_dir: Path) -> str | None:
    entries, _ = list_selection_dates(data_dir)
    if not entries:
        return None
    return max(entry["date"] for entry in entries)


def build_validation_snapshot(report: ValidationReport) -> dict:
    valid_returns = [
        item.forward_return
        for item in report.items
        if item.forward_return is not None
    ]
    evaluated = len(valid_returns)
    avg_return = round(sum(valid_returns) / evaluated, 4) if evaluated else None
    win_rate = (
        round(sum(1 for value in valid_returns if value > 0) / evaluated, 4)
        if evaluated
        else None
    )
    rows = []
    for rank, item in enumerate(report.items, start=1):
        candidate = item.candidate
        rows.append(
            {
                "rank": rank,
                "symbol": candidate.stock.symbol,
                "name": candidate.stock.name,
                "sector": candidate.sector,
                "entry_state": candidate.entry_assessment.state.value,
                "signal_close": item.signal_close,
                "forward_close": item.forward_close,
                "forward_return": item.forward_return,
                "status": item.status,
            }
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "type": "validation",
        "signal_date": report.signal_date,
        "end_date": report.end_date,
        "horizon": report.horizon,
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(),
        "summary": {
            "evaluated": evaluated,
            "win_rate": win_rate,
            "avg_return": avg_return,
        },
        "rows": rows,
    }


def save_validation_snapshot(data_dir: Path, snapshot: dict) -> Path:
    validation_dir = Path(data_dir) / "validation"
    validation_dir.mkdir(parents=True, exist_ok=True)
    path = validation_dir / f"{snapshot['signal_date']}.json"
    path.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return path


def load_validation_snapshot(data_dir: Path, signal_date: str) -> dict:
    path = Path(data_dir) / "validation" / f"{signal_date}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def list_validation_dates(data_dir: Path) -> tuple[list[dict], list[str]]:
    validation_dir = Path(data_dir) / "validation"
    entries: list[dict] = []
    warnings: list[str] = []
    if not validation_dir.exists():
        return entries, warnings
    for path in sorted(validation_dir.glob("*.json"), reverse=True):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            warnings.append(f"跳过损坏的复盘快照文件：{path.name}")
            continue
        entries.append(
            {
                "signal_date": payload.get("signal_date", path.stem),
                "win_rate": payload.get("summary", {}).get("win_rate"),
            }
        )
    return entries, warnings
