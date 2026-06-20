from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from stock_selection.models import Candidate
from stock_selection.report import _candidate_json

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
