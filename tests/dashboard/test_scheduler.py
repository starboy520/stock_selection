from __future__ import annotations

from datetime import datetime

from stock_selection.dashboard.scheduler import Scheduler, should_run


def test_should_run_trading_day_after_hour_not_done():
    now = datetime(2026, 6, 18, 19, 30)  # 周四 19:30
    assert should_run(
        now,
        run_hour=19,
        is_trading_day_fn=lambda day: True,
        already_done_fn=lambda day: False,
    ) is True


def test_should_not_run_before_hour():
    now = datetime(2026, 6, 18, 18, 0)
    assert should_run(
        now,
        run_hour=19,
        is_trading_day_fn=lambda day: True,
        already_done_fn=lambda day: False,
    ) is False


def test_should_not_run_on_non_trading_day():
    now = datetime(2026, 6, 20, 19, 30)  # 周六
    assert should_run(
        now,
        run_hour=19,
        is_trading_day_fn=lambda day: False,
        already_done_fn=lambda day: False,
    ) is False


def test_should_not_run_when_already_done():
    now = datetime(2026, 6, 18, 19, 30)
    assert should_run(
        now,
        run_hour=19,
        is_trading_day_fn=lambda day: True,
        already_done_fn=lambda day: True,
    ) is False


def test_tick_submits_today_when_due():
    submitted: list[str] = []
    scheduler = Scheduler(
        run_hour=19,
        is_trading_day_fn=lambda day: True,
        already_done_fn=lambda day: False,
        submit_fn=lambda day: submitted.append(day),
        clock=lambda: datetime(2026, 6, 18, 19, 30),
    )
    assert scheduler.tick() is True
    assert submitted == ["2026-06-18"]


def test_tick_skips_when_not_due():
    submitted: list[str] = []
    scheduler = Scheduler(
        run_hour=19,
        is_trading_day_fn=lambda day: True,
        already_done_fn=lambda day: True,
        submit_fn=lambda day: submitted.append(day),
        clock=lambda: datetime(2026, 6, 18, 19, 30),
    )
    assert scheduler.tick() is False
    assert submitted == []
