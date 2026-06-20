from __future__ import annotations

import threading
import uuid
from collections.abc import Callable

PENDING = "pending"
RUNNING = "running"
SUCCEEDED = "succeeded"
FAILED = "failed"


class TaskManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tasks: dict[str, dict] = {}
        self._threads: list[threading.Thread] = []

    def submit(self, task_type: str, fn: Callable[[], str | None]) -> str:
        task_id = uuid.uuid4().hex
        with self._lock:
            self._tasks[task_id] = {
                "id": task_id,
                "type": task_type,
                "state": PENDING,
                "error": None,
                "result_ref": None,
            }
        thread = threading.Thread(
            target=self._run, args=(task_id, fn), daemon=True
        )
        with self._lock:
            self._threads.append(thread)
        thread.start()
        return task_id

    def _run(self, task_id: str, fn: Callable[[], str | None]) -> None:
        self._update(task_id, state=RUNNING)
        try:
            result = fn()
        except Exception as exc:  # noqa: BLE001 - 任务失败需记录而非崩溃
            self._update(task_id, state=FAILED, error=str(exc))
            return
        self._update(task_id, state=SUCCEEDED, result_ref=result)

    def _update(self, task_id: str, **fields) -> None:
        with self._lock:
            self._tasks[task_id].update(fields)

    def get(self, task_id: str) -> dict | None:
        with self._lock:
            task = self._tasks.get(task_id)
            return dict(task) if task is not None else None

    def list_tasks(self) -> list[dict]:
        with self._lock:
            return [dict(task) for task in self._tasks.values()]

    def wait_all(self, timeout: float | None = None) -> None:
        with self._lock:
            threads = list(self._threads)
        for thread in threads:
            thread.join(timeout=timeout)
