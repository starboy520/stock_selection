from __future__ import annotations

from fastapi.testclient import TestClient

from stock_selection.config import load_config
from stock_selection.dashboard.server import build_server
from stock_selection.providers.fixture_provider import FixtureProvider


def test_build_server_serves_index_and_triggers_run(tmp_path):
    config = load_config("config.yaml")
    config = _with_data_dir(config, tmp_path)
    app, scheduler = build_server(config, provider_factory=lambda name: FixtureProvider())
    client = TestClient(app)

    # 首页可访问
    index = client.get("/")
    assert index.status_code == 200
    assert "操作台" in index.text

    # 手动补跑触发任务并落快照
    response = client.post(
        "/api/tasks/run", json={"date": "2026-06-18", "provider": "fixture"}
    )
    task_id = response.json()["task_id"]

    # 轮询任务直到完成
    import time

    for _ in range(50):
        task = client.get(f"/api/tasks/{task_id}").json()
        if task["state"] in {"succeeded", "failed"}:
            break
        time.sleep(0.1)
    assert task["state"] == "succeeded"

    # 快照已生成，可读
    snapshot = client.get("/api/snapshot?date=2026-06-18").json()
    assert snapshot["date"] == "2026-06-18"


def _with_data_dir(config, tmp_path):
    from dataclasses import replace

    return replace(config, dashboard=replace(config.dashboard, data_dir=str(tmp_path)))
