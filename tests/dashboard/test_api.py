from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from stock_selection.dashboard.api import create_app
from stock_selection.dashboard.tasks import TaskManager


def _seed_snapshot(data_dir: Path, date: str, count: int):
    daily = data_dir / "daily"
    daily.mkdir(parents=True, exist_ok=True)
    (daily / f"{date}.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "type": "selection",
                "date": date,
                "summary": {"candidate_count": count},
                "candidates": [],
            }
        ),
        encoding="utf-8",
    )


def _seed_validation(data_dir: Path, signal_date: str, win_rate: float):
    validation = data_dir / "validation"
    validation.mkdir(parents=True, exist_ok=True)
    (validation / f"{signal_date}.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "type": "validation",
                "signal_date": signal_date,
                "summary": {"win_rate": win_rate},
                "rows": [],
            }
        ),
        encoding="utf-8",
    )


def _client(tmp_path: Path) -> TestClient:
    app = create_app(
        data_dir=tmp_path,
        task_manager=TaskManager(),
        submit_run=lambda payload: "task-run",
        submit_validate=lambda payload: "task-val",
        scheduler_status_fn=lambda: {"next_run": None, "today_done": False, "last_run": None},
    )
    return TestClient(app)


def test_dates_empty(tmp_path: Path):
    client = _client(tmp_path)
    response = client.get("/api/dates")
    assert response.status_code == 200
    assert response.json()["dates"] == []


def test_dates_and_snapshot(tmp_path: Path):
    _seed_snapshot(tmp_path, "2026-06-18", 3)
    client = _client(tmp_path)
    dates = client.get("/api/dates").json()["dates"]
    assert dates[0]["date"] == "2026-06-18"
    # 缺省返回最新
    snapshot = client.get("/api/snapshot").json()
    assert snapshot["date"] == "2026-06-18"


def test_snapshot_missing_returns_404(tmp_path: Path):
    client = _client(tmp_path)
    response = client.get("/api/snapshot?date=2099-01-01")
    assert response.status_code == 404


def test_submit_run_returns_task_id(tmp_path: Path):
    client = _client(tmp_path)
    response = client.post("/api/tasks/run", json={"date": "2026-06-18", "provider": "fixture"})
    assert response.status_code == 200
    assert response.json()["task_id"] == "task-run"


def test_submit_run_rejects_bad_provider(tmp_path: Path):
    client = _client(tmp_path)
    response = client.post("/api/tasks/run", json={"date": "2026-06-18", "provider": "evil"})
    assert response.status_code == 400


def test_submit_run_rejects_bad_date(tmp_path: Path):
    client = _client(tmp_path)
    response = client.post("/api/tasks/run", json={"date": "06-18-2026", "provider": "fixture"})
    assert response.status_code == 400


def test_scheduler_status(tmp_path: Path):
    client = _client(tmp_path)
    response = client.get("/api/scheduler")
    assert response.status_code == 200
    assert "today_done" in response.json()


def test_validations_lists_seeded(tmp_path: Path):
    _seed_validation(tmp_path, "2026-06-18", 0.75)
    client = _client(tmp_path)
    response = client.get("/api/validations")
    assert response.status_code == 200
    validations = response.json()["validations"]
    assert len(validations) == 1
    assert validations[0]["signal_date"] == "2026-06-18"


def test_validation_returns_snapshot(tmp_path: Path):
    _seed_validation(tmp_path, "2026-06-18", 0.75)
    client = _client(tmp_path)
    response = client.get("/api/validation?date=2026-06-18")
    assert response.status_code == 200
    assert response.json()["signal_date"] == "2026-06-18"


def test_validation_bad_date_returns_400(tmp_path: Path):
    client = _client(tmp_path)
    response = client.get("/api/validation?date=06-18-2026")
    assert response.status_code == 400


def test_validation_missing_returns_404(tmp_path: Path):
    client = _client(tmp_path)
    response = client.get("/api/validation?date=2099-01-01")
    assert response.status_code == 404


def test_submit_validate_returns_task_id(tmp_path: Path):
    client = _client(tmp_path)
    response = client.post("/api/tasks/validate", json={"signal_date": "2026-06-18", "provider": "fixture"})
    assert response.status_code == 200
    assert response.json()["task_id"] == "task-val"


def test_submit_validate_rejects_bad_date(tmp_path: Path):
    client = _client(tmp_path)
    response = client.post("/api/tasks/validate", json={"signal_date": "06-18-2026", "provider": "fixture"})
    assert response.status_code == 400


def test_submit_validate_rejects_bad_provider(tmp_path: Path):
    client = _client(tmp_path)
    response = client.post("/api/tasks/validate", json={"signal_date": "2026-06-18", "provider": "evil"})
    assert response.status_code == 400


def test_submit_validate_rejects_bad_end_date(tmp_path: Path):
    client = _client(tmp_path)
    response = client.post("/api/tasks/validate", json={"signal_date": "2026-06-18", "provider": "fixture", "end_date": "99-99-99"})
    assert response.status_code == 400


def test_unknown_task_returns_404(tmp_path: Path):
    client = _client(tmp_path)
    response = client.get("/api/tasks/does-not-exist")
    assert response.status_code == 404
