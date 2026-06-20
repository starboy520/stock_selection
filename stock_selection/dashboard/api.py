from __future__ import annotations

from datetime import date as date_cls
from pathlib import Path
from collections.abc import Callable

from fastapi import FastAPI, HTTPException

from stock_selection.dashboard.snapshot import (
    latest_selection_date,
    list_selection_dates,
    list_validation_dates,
    load_selection_snapshot,
    load_validation_snapshot,
)

_VALID_PROVIDERS = {"fixture", "tushare"}


def _validate_date(value: str) -> str:
    try:
        date_cls.fromisoformat(value)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="date 必须为 YYYY-MM-DD 格式")
    return value


def _validate_provider(value: str) -> str:
    if value not in _VALID_PROVIDERS:
        raise HTTPException(status_code=400, detail="provider 只能是 fixture 或 tushare")
    return value


def create_app(
    *,
    data_dir: Path,
    task_manager,
    submit_run: Callable[[dict], str],
    submit_validate: Callable[[dict], str],
    scheduler_status_fn: Callable[[], dict],
) -> FastAPI:
    app = FastAPI(title="A股选股操作台")
    data_dir = Path(data_dir)

    @app.get("/api/dates")
    def get_dates():
        entries, warnings = list_selection_dates(data_dir)
        return {"dates": entries, "warnings": warnings}

    @app.get("/api/snapshot")
    def get_snapshot(date: str | None = None):
        target = date or latest_selection_date(data_dir)
        if target is None:
            raise HTTPException(status_code=404, detail="暂无任何选股快照")
        _validate_date(target)
        try:
            return load_selection_snapshot(data_dir, target)
        except (FileNotFoundError, OSError):
            raise HTTPException(status_code=404, detail=f"未找到 {target} 的选股快照")

    @app.get("/api/validations")
    def get_validations():
        entries, warnings = list_validation_dates(data_dir)
        return {"validations": entries, "warnings": warnings}

    @app.get("/api/validation")
    def get_validation(date: str):
        _validate_date(date)
        try:
            return load_validation_snapshot(data_dir, date)
        except (FileNotFoundError, OSError):
            raise HTTPException(status_code=404, detail=f"未找到 {date} 的复盘快照")

    @app.post("/api/tasks/run")
    def post_run(payload: dict):
        _validate_date(payload.get("date", ""))
        _validate_provider(payload.get("provider", "fixture"))
        task_id = submit_run(payload)
        return {"task_id": task_id}

    @app.post("/api/tasks/validate")
    def post_validate(payload: dict):
        _validate_date(payload.get("signal_date", ""))
        _validate_provider(payload.get("provider", "fixture"))
        if "end_date" in payload:
            _validate_date(payload["end_date"])
        task_id = submit_validate(payload)
        return {"task_id": task_id}

    @app.get("/api/tasks/{task_id}")
    def get_task(task_id: str):
        task = task_manager.get(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="未找到任务")
        return task

    @app.get("/api/scheduler")
    def get_scheduler():
        return scheduler_status_fn()

    return app
