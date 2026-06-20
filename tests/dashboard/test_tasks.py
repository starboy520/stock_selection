from __future__ import annotations

from stock_selection.dashboard.tasks import (
    FAILED,
    SUCCEEDED,
    TaskManager,
)


def test_submit_runs_and_succeeds():
    manager = TaskManager()
    task_id = manager.submit("run", lambda: "2026-06-18")
    manager.wait_all(timeout=5)
    task = manager.get(task_id)
    assert task is not None
    assert task["state"] == SUCCEEDED
    assert task["result_ref"] == "2026-06-18"
    assert task["error"] is None


def test_failed_task_records_error():
    manager = TaskManager()

    def boom():
        raise RuntimeError("kaboom")

    task_id = manager.submit("run", boom)
    manager.wait_all(timeout=5)
    task = manager.get(task_id)
    assert task["state"] == FAILED
    assert "kaboom" in task["error"]


def test_get_unknown_task_returns_none():
    manager = TaskManager()
    assert manager.get("does-not-exist") is None


def test_list_tasks():
    manager = TaskManager()
    manager.submit("run", lambda: "a")
    manager.submit("validate", lambda: "b")
    manager.wait_all(timeout=5)
    types = {task["type"] for task in manager.list_tasks()}
    assert types == {"run", "validate"}
