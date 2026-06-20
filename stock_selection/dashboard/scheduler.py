from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import datetime

logger = logging.getLogger(__name__)


def should_run(
    now: datetime,
    run_hour: int,
    is_trading_day_fn: Callable[[str], bool],
    already_done_fn: Callable[[str], bool],
) -> bool:
    today = now.date().isoformat()
    if not is_trading_day_fn(today):
        return False
    if now.hour < run_hour:
        return False
    if already_done_fn(today):
        return False
    return True


class Scheduler:
    def __init__(
        self,
        run_hour: int,
        is_trading_day_fn: Callable[[str], bool],
        already_done_fn: Callable[[str], bool],
        submit_fn: Callable[[str], None],
        clock: Callable[[], datetime] = datetime.now,
        poll_seconds: float = 60.0,
    ) -> None:
        self._run_hour = run_hour
        self._is_trading_day_fn = is_trading_day_fn
        self._already_done_fn = already_done_fn
        self._submit_fn = submit_fn
        self._clock = clock
        self._poll_seconds = poll_seconds
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def tick(self) -> bool:
        now = self._clock()
        if should_run(
            now, self._run_hour, self._is_trading_day_fn, self._already_done_fn
        ):
            self._submit_fn(now.date().isoformat())
            return True
        return False

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.tick()
            except Exception:  # noqa: BLE001 - 调度循环不能因单次异常退出
                logger.exception("scheduler tick failed; continuing")
            self._stop_event.wait(self._poll_seconds)

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None
