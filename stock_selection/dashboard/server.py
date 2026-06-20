from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from fastapi.staticfiles import StaticFiles

from stock_selection.config import AppConfig
from stock_selection.dashboard.api import create_app
from stock_selection.dashboard.calendar import is_trading_day
from stock_selection.dashboard.runner import (
    run_selection_to_snapshot,
    run_validation_to_snapshot,
)
from stock_selection.dashboard.scheduler import Scheduler
from stock_selection.dashboard.snapshot import latest_selection_date
from stock_selection.dashboard.tasks import TaskManager
from stock_selection.providers.base import DataProvider

_STATIC_DIR = Path(__file__).parent / "static"


def build_server(
    config: AppConfig,
    provider_factory: Callable[[str], DataProvider],
):
    data_dir = Path(config.dashboard.data_dir)
    task_manager = TaskManager()

    def submit_run(payload: dict) -> str:
        date = payload["date"]
        provider_name = payload.get("provider", config.dashboard.provider)
        allow_missing = payload.get(
            "allow_missing_sector", config.dashboard.allow_missing_sector
        )

        def job() -> str:
            provider = provider_factory(provider_name)
            run_selection_to_snapshot(
                config,
                provider,
                data_dir=data_dir,
                date=date,
                provider_name=provider_name,
                allow_missing_sector=allow_missing,
            )
            return date

        return task_manager.submit("run", job)

    def submit_validate(payload: dict) -> str:
        signal_date = payload["signal_date"]
        horizon = int(payload.get("horizon", 5))
        end_date = payload.get("end_date", signal_date)
        provider_name = payload.get("provider", config.dashboard.provider)
        allow_missing = payload.get(
            "allow_missing_sector", config.dashboard.allow_missing_sector
        )

        def job() -> str:
            provider = provider_factory(provider_name)
            run_validation_to_snapshot(
                config,
                provider,
                data_dir=data_dir,
                signal_date=signal_date,
                end_date=end_date,
                horizon=horizon,
                provider_name=provider_name,
                allow_missing_sector=allow_missing,
            )
            return signal_date

        return task_manager.submit("validate", job)

    def already_done(day: str) -> bool:
        return (data_dir / "daily" / f"{day}.json").exists()

    def scheduler_status() -> dict:
        latest = latest_selection_date(data_dir)
        from datetime import date as date_cls

        today = date_cls.today().isoformat()
        return {
            "next_run": f"{today} {config.dashboard.run_hour:02d}:00",
            "today_done": already_done(today),
            "last_run": latest,
        }

    scheduler = Scheduler(
        run_hour=config.dashboard.run_hour,
        is_trading_day_fn=lambda day: is_trading_day(
            provider_factory(config.dashboard.provider), day
        ),
        already_done_fn=already_done,
        submit_fn=lambda day: submit_run(
            {"date": day, "provider": config.dashboard.provider}
        ),
    )

    app = create_app(
        data_dir=data_dir,
        task_manager=task_manager,
        submit_run=submit_run,
        submit_validate=submit_validate,
        scheduler_status_fn=scheduler_status,
    )
    app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

    from fastapi.responses import FileResponse

    @app.get("/")
    def index():
        return FileResponse(str(_STATIC_DIR / "index.html"))

    return app, scheduler


def run_server(
    config: AppConfig,
    provider_factory: Callable[[str], DataProvider],
) -> None:
    import uvicorn

    app, scheduler = build_server(config, provider_factory)
    scheduler.start()
    try:
        uvicorn.run(app, host=config.dashboard.host, port=config.dashboard.port)
    finally:
        scheduler.stop()
