# A股选股操作台（Dashboard Console）实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 dashboard 从「只读日报网页」重做为「自动跑批 + 分析操作台」：服务进程内置调度守护线程，每交易日 19:00 自动跑选股并落快照，网页读快照做分析、看详情、发起复盘、手动补跑。

**Architecture:** 新增独立子包 `stock_selection/dashboard/`，对现有选股引擎零侵入（只调用 `run_selection` / `validate_selection`）。调度、异步任务、快照读写、HTTP API 各自单一职责，通过 JSON 快照文件解耦。FastAPI 提供 REST API 和静态前端，原生 HTML/JS 单页应用通过轮询与后端交互。

**Tech Stack:** Python 3.11+、FastAPI、uvicorn、标准库 `threading`/`json`/`datetime`、pytest + FastAPI `TestClient`，前端原生 HTML/CSS/JS（无构建步骤）。

## Global Constraints

- Python 版本下限：`requires-python = ">=3.11"`（已存在，勿降低）
- 核心选股安装保持纯标准库 + PyYAML；FastAPI/uvicorn 只进 optional 组 `dashboard`，精确值：`fastapi>=0.110`、`uvicorn>=0.29`
- 所有 dataclass 沿用现有风格：`@dataclass(frozen=True)`，文件首行 `from __future__ import annotations`
- 快照 `schema_version` 当前值为 `1`
- tushare token 只走环境变量，绝不写入快照或配置文件
- 服务默认只绑 `127.0.0.1`
- provider 输入白名单：仅 `fixture` / `tushare`；日期一律 `YYYY-MM-DD` 校验
- 选股快照路径：`<data_dir>/daily/<date>.json`；复盘快照路径：`<data_dir>/validation/<signal_date>.json`
- 候选 JSON 结构复用 `stock_selection/report.py` 现有的 `_candidate_json`，不重新发明字段
- 所有新代码放在 `stock_selection/dashboard/` 下；测试放在 `tests/dashboard/`
- 遵循 TDD：先写失败测试，再实现，频繁提交

---

### Task 1: 交易日历模块 + Provider 接口扩展

**Files:**
- Create: `stock_selection/dashboard/__init__.py`
- Create: `stock_selection/dashboard/calendar.py`
- Modify: `stock_selection/providers/base.py`（给 `DataProvider` 协议加 `get_trading_days`）
- Modify: `stock_selection/providers/fixture_provider.py`（实现 `get_trading_days`）
- Create: `tests/dashboard/__init__.py`
- Test: `tests/dashboard/test_calendar.py`

**Interfaces:**
- Consumes: `DataProvider`（现有协议）
- Produces:
  - `DataProvider.get_trading_days(start: str, end: str) -> list[str]`（可选方法；返回区间内交易日，含端点，升序 `YYYY-MM-DD`）
  - `stock_selection/dashboard/calendar.py`: `is_trading_day(provider, day: str) -> bool`

- [ ] **Step 1: 写失败测试**

创建 `tests/dashboard/__init__.py`（空文件）。创建 `tests/dashboard/test_calendar.py`：

```python
from __future__ import annotations

from stock_selection.dashboard.calendar import is_trading_day
from stock_selection.providers.fixture_provider import FixtureProvider


def test_fixture_weekday_is_trading_day():
    provider = FixtureProvider()
    # 2026-06-18 是周四
    assert is_trading_day(provider, "2026-06-18") is True


def test_fixture_weekend_is_not_trading_day():
    provider = FixtureProvider()
    # 2026-06-20 是周六
    assert is_trading_day(provider, "2026-06-20") is False


def test_provider_without_calendar_falls_back_to_weekday():
    class Bare:
        pass

    # 没有 get_trading_days 的 provider，退化为「周一到周五即交易日」
    assert is_trading_day(Bare(), "2026-06-18") is True
    assert is_trading_day(Bare(), "2026-06-20") is False
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/dashboard/test_calendar.py -v`
Expected: FAIL，`ModuleNotFoundError: No module named 'stock_selection.dashboard'`

- [ ] **Step 3: 创建子包与 calendar 实现**

创建 `stock_selection/dashboard/__init__.py`（空文件）。

创建 `stock_selection/dashboard/calendar.py`：

```python
from __future__ import annotations

from datetime import date


def is_trading_day(provider: object, day: str) -> bool:
    getter = getattr(provider, "get_trading_days", None)
    if getter is not None:
        trading_days = getter(day, day)
        return day in set(trading_days)
    return _is_weekday(day)


def _is_weekday(day: str) -> bool:
    parsed = date.fromisoformat(day)
    return parsed.weekday() < 5
```

- [ ] **Step 4: 给 FixtureProvider 加 get_trading_days**

在 `stock_selection/providers/fixture_provider.py` 的 `FixtureProvider` 类末尾（`get_news` 方法之后）追加：

```python
    def get_trading_days(self, start: str, end: str) -> list[str]:
        from datetime import date, timedelta

        start_date = date.fromisoformat(start)
        end_date = date.fromisoformat(end)
        days: list[str] = []
        current = start_date
        while current <= end_date:
            if current.weekday() < 5:
                days.append(current.isoformat())
            current += timedelta(days=1)
        return days
```

- [ ] **Step 5: 在 DataProvider 协议声明可选方法**

在 `stock_selection/providers/base.py` 的 `DataProvider` 协议里，`get_news` 之后追加：

```python
    def get_trading_days(self, start: str, end: str) -> list[str]:
        ...
```

- [ ] **Step 6: 运行测试确认通过**

Run: `pytest tests/dashboard/test_calendar.py -v`
Expected: PASS（3 passed）

- [ ] **Step 7: 跑全量测试确认无回归**

Run: `pytest -v`
Expected: 全部 PASS

- [ ] **Step 8: 提交**

```bash
git add stock_selection/dashboard/__init__.py stock_selection/dashboard/calendar.py \
  stock_selection/providers/base.py stock_selection/providers/fixture_provider.py \
  tests/dashboard/__init__.py tests/dashboard/test_calendar.py
git commit -m "feat(dashboard): 交易日历模块与 provider 接口扩展"
```

---

### Task 2: 选股快照构建与读写

**Files:**
- Create: `stock_selection/dashboard/snapshot.py`
- Test: `tests/dashboard/test_snapshot.py`

**Interfaces:**
- Consumes: `stock_selection.report._candidate_json`、`stock_selection.models.Candidate`
- Produces:
  - `build_selection_snapshot(candidates: list[Candidate], date: str, provider: str, params: dict) -> dict`
  - `save_selection_snapshot(data_dir: Path, snapshot: dict) -> Path`（写 `<data_dir>/daily/<date>.json`）
  - `load_selection_snapshot(data_dir: Path, date: str) -> dict`
  - `list_selection_dates(data_dir: Path) -> tuple[list[dict], list[str]]`（返回 `[{date, candidate_count}]` 升序倒序由调用方定，和 warnings）
  - `latest_selection_date(data_dir: Path) -> str | None`

- [ ] **Step 1: 写失败测试**

创建 `tests/dashboard/test_snapshot.py`：

```python
from __future__ import annotations

from pathlib import Path

from stock_selection.config import load_config
from stock_selection.dashboard.snapshot import (
    build_selection_snapshot,
    latest_selection_date,
    list_selection_dates,
    load_selection_snapshot,
    save_selection_snapshot,
)
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.ranking import run_selection


def _candidates():
    config = load_config("config.yaml")
    return run_selection(config, FixtureProvider(), date="2026-06-18")


def test_build_snapshot_computes_summary():
    candidates = _candidates()
    snapshot = build_selection_snapshot(
        candidates, date="2026-06-18", provider="fixture", params={"top_n": 30}
    )
    assert snapshot["schema_version"] == 1
    assert snapshot["type"] == "selection"
    assert snapshot["date"] == "2026-06-18"
    assert snapshot["summary"]["candidate_count"] == len(candidates)
    assert isinstance(snapshot["summary"]["entry_state_distribution"], dict)
    assert isinstance(snapshot["summary"]["sector_distribution"], dict)
    assert len(snapshot["candidates"]) == len(candidates)
    # 候选字段沿用 report 结构
    assert "composite_score" in snapshot["candidates"][0]


def test_save_and_load_round_trip(tmp_path: Path):
    candidates = _candidates()
    snapshot = build_selection_snapshot(
        candidates, date="2026-06-18", provider="fixture", params={}
    )
    path = save_selection_snapshot(tmp_path, snapshot)
    assert path == tmp_path / "daily" / "2026-06-18.json"
    loaded = load_selection_snapshot(tmp_path, "2026-06-18")
    assert loaded["date"] == "2026-06-18"
    assert loaded["summary"]["candidate_count"] == len(candidates)


def test_list_dates_skips_corrupt_file(tmp_path: Path):
    daily = tmp_path / "daily"
    daily.mkdir(parents=True)
    (daily / "2026-06-18.json").write_text(
        '{"date": "2026-06-18", "summary": {"candidate_count": 3}}', encoding="utf-8"
    )
    (daily / "2026-06-17.json").write_text("{ broken json", encoding="utf-8")
    entries, warnings = list_selection_dates(tmp_path)
    dates = [entry["date"] for entry in entries]
    assert "2026-06-18" in dates
    assert "2026-06-17" not in dates
    assert any("2026-06-17" in warning for warning in warnings)


def test_latest_selection_date(tmp_path: Path):
    daily = tmp_path / "daily"
    daily.mkdir(parents=True)
    for date_str in ("2026-06-16", "2026-06-18", "2026-06-17"):
        (daily / f"{date_str}.json").write_text(
            f'{{"date": "{date_str}", "summary": {{"candidate_count": 1}}}}',
            encoding="utf-8",
        )
    assert latest_selection_date(tmp_path) == "2026-06-18"


def test_latest_selection_date_empty(tmp_path: Path):
    assert latest_selection_date(tmp_path) is None
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/dashboard/test_snapshot.py -v`
Expected: FAIL，`ModuleNotFoundError: ... snapshot`

- [ ] **Step 3: 实现 snapshot.py**

创建 `stock_selection/dashboard/snapshot.py`：

```python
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
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/dashboard/test_snapshot.py -v`
Expected: PASS（5 passed）

- [ ] **Step 5: 提交**

```bash
git add stock_selection/dashboard/snapshot.py tests/dashboard/test_snapshot.py
git commit -m "feat(dashboard): 选股快照构建与读写"
```

---

### Task 3: 复盘快照构建与读写

**Files:**
- Modify: `stock_selection/dashboard/snapshot.py`
- Test: `tests/dashboard/test_validation_snapshot.py`

**Interfaces:**
- Consumes: `stock_selection.validation.ValidationReport`（字段：`signal_date`、`end_date`、`horizon`、`items`；每个 item 含 `candidate`、`forward_return: float | None`、`status: str`）
- Produces:
  - `build_validation_snapshot(report: ValidationReport) -> dict`
  - `save_validation_snapshot(data_dir: Path, snapshot: dict) -> Path`（写 `<data_dir>/validation/<signal_date>.json`）
  - `load_validation_snapshot(data_dir: Path, signal_date: str) -> dict`
  - `list_validation_dates(data_dir: Path) -> tuple[list[dict], list[str]]`

- [ ] **Step 1: 写失败测试**

创建 `tests/dashboard/test_validation_snapshot.py`：

```python
from __future__ import annotations

from pathlib import Path

from stock_selection.config import load_config
from stock_selection.dashboard.snapshot import (
    build_validation_snapshot,
    list_validation_dates,
    load_validation_snapshot,
    save_validation_snapshot,
)
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.validation import validate_selection


def _report():
    config = load_config("config.yaml")
    return validate_selection(
        config,
        FixtureProvider(),
        signal_date="2026-06-17",
        end_date="2026-06-18",
        horizon=1,
    )


def test_build_validation_snapshot():
    snapshot = build_validation_snapshot(_report())
    assert snapshot["schema_version"] == 1
    assert snapshot["type"] == "validation"
    assert snapshot["signal_date"] == "2026-06-17"
    assert snapshot["end_date"] == "2026-06-18"
    assert snapshot["horizon"] == 1
    assert "win_rate" in snapshot["summary"]
    assert "avg_return" in snapshot["summary"]
    assert "evaluated" in snapshot["summary"]
    assert isinstance(snapshot["rows"], list)
    if snapshot["rows"]:
        row = snapshot["rows"][0]
        assert "symbol" in row
        assert "entry_state" in row


def test_validation_round_trip(tmp_path: Path):
    snapshot = build_validation_snapshot(_report())
    path = save_validation_snapshot(tmp_path, snapshot)
    assert path == tmp_path / "validation" / "2026-06-17.json"
    loaded = load_validation_snapshot(tmp_path, "2026-06-17")
    assert loaded["signal_date"] == "2026-06-17"


def test_list_validation_dates(tmp_path: Path):
    snapshot = build_validation_snapshot(_report())
    save_validation_snapshot(tmp_path, snapshot)
    entries, warnings = list_validation_dates(tmp_path)
    assert entries[0]["signal_date"] == "2026-06-17"
    assert "win_rate" in entries[0]
    assert warnings == []
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/dashboard/test_validation_snapshot.py -v`
Expected: FAIL，`ImportError: cannot import name 'build_validation_snapshot'`

- [ ] **Step 3: 在 snapshot.py 追加复盘快照函数**

在 `stock_selection/dashboard/snapshot.py` 顶部 import 区追加：

```python
from stock_selection.validation import ValidationReport
```

在文件末尾追加：

```python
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
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/dashboard/test_validation_snapshot.py -v`
Expected: PASS（3 passed）

- [ ] **Step 5: 提交**

```bash
git add stock_selection/dashboard/snapshot.py tests/dashboard/test_validation_snapshot.py
git commit -m "feat(dashboard): 复盘快照构建与读写"
```

---

### Task 4: Runner — 跑选股/复盘并落快照

**Files:**
- Create: `stock_selection/dashboard/runner.py`
- Test: `tests/dashboard/test_runner.py`

**Interfaces:**
- Consumes: `run_selection`、`validate_selection`、`build_selection_snapshot`、`save_selection_snapshot`、`build_validation_snapshot`、`save_validation_snapshot`、`AppConfig`、`DataProvider`
- Produces:
  - `run_selection_to_snapshot(config, provider, data_dir, date, provider_name, allow_missing_sector=False) -> Path`
  - `run_validation_to_snapshot(config, provider, data_dir, signal_date, end_date, horizon, provider_name, allow_missing_sector=False) -> Path`

- [ ] **Step 1: 写失败测试**

创建 `tests/dashboard/test_runner.py`：

```python
from __future__ import annotations

import json
from pathlib import Path

from stock_selection.config import load_config
from stock_selection.dashboard.runner import (
    run_selection_to_snapshot,
    run_validation_to_snapshot,
)
from stock_selection.providers.fixture_provider import FixtureProvider


def test_run_selection_to_snapshot(tmp_path: Path):
    config = load_config("config.yaml")
    path = run_selection_to_snapshot(
        config,
        FixtureProvider(),
        data_dir=tmp_path,
        date="2026-06-18",
        provider_name="fixture",
    )
    assert path == tmp_path / "daily" / "2026-06-18.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["type"] == "selection"
    assert payload["provider"] == "fixture"
    assert payload["summary"]["candidate_count"] >= 1


def test_run_validation_to_snapshot(tmp_path: Path):
    config = load_config("config.yaml")
    path = run_validation_to_snapshot(
        config,
        FixtureProvider(),
        data_dir=tmp_path,
        signal_date="2026-06-17",
        end_date="2026-06-18",
        horizon=1,
        provider_name="fixture",
    )
    assert path == tmp_path / "validation" / "2026-06-17.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["type"] == "validation"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/dashboard/test_runner.py -v`
Expected: FAIL，`ModuleNotFoundError: ... runner`

- [ ] **Step 3: 实现 runner.py**

创建 `stock_selection/dashboard/runner.py`：

```python
from __future__ import annotations

from pathlib import Path

from stock_selection.config import AppConfig
from stock_selection.dashboard.snapshot import (
    build_selection_snapshot,
    build_validation_snapshot,
    save_selection_snapshot,
    save_validation_snapshot,
)
from stock_selection.providers.base import DataProvider
from stock_selection.ranking import run_selection
from stock_selection.validation import validate_selection


def run_selection_to_snapshot(
    config: AppConfig,
    provider: DataProvider,
    data_dir: Path,
    date: str,
    provider_name: str,
    allow_missing_sector: bool = False,
) -> Path:
    candidates = run_selection(
        config,
        provider,
        date=date,
        allow_missing_sector=allow_missing_sector,
    )
    snapshot = build_selection_snapshot(
        candidates,
        date=date,
        provider=provider_name,
        params={
            "top_n": config.output.top_n,
            "allow_missing_sector": allow_missing_sector,
            "sentiment": config.sentiment.mode if config.sentiment.enabled else "off",
        },
    )
    return save_selection_snapshot(data_dir, snapshot)


def run_validation_to_snapshot(
    config: AppConfig,
    provider: DataProvider,
    data_dir: Path,
    signal_date: str,
    end_date: str,
    horizon: int,
    provider_name: str,
    allow_missing_sector: bool = False,
) -> Path:
    report = validate_selection(
        config,
        provider,
        signal_date=signal_date,
        end_date=end_date,
        horizon=horizon,
        allow_missing_sector=allow_missing_sector,
    )
    snapshot = build_validation_snapshot(report)
    return save_validation_snapshot(data_dir, snapshot)
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/dashboard/test_runner.py -v`
Expected: PASS（2 passed）

- [ ] **Step 5: 提交**

```bash
git add stock_selection/dashboard/runner.py tests/dashboard/test_runner.py
git commit -m "feat(dashboard): runner 跑选股/复盘并落快照"
```

---

### Task 5: 异步任务执行器

**Files:**
- Create: `stock_selection/dashboard/tasks.py`
- Test: `tests/dashboard/test_tasks.py`

**Interfaces:**
- Consumes: 无（执行体通过 callable 注入，解耦于 runner）
- Produces:
  - `TaskState` 常量：`PENDING="pending"`、`RUNNING="running"`、`SUCCEEDED="succeeded"`、`FAILED="failed"`
  - `class TaskManager`:
    - `submit(task_type: str, fn: Callable[[], str | None]) -> str`（返回 `task_id`；`fn` 返回值存入 `result_ref`）
    - `get(task_id: str) -> dict | None`（返回 `{id, type, state, error, result_ref}`）
    - `list_tasks() -> list[dict]`
    - `wait_all(timeout: float | None = None) -> None`（测试用，阻塞至所有任务结束）

- [ ] **Step 1: 写失败测试**

创建 `tests/dashboard/test_tasks.py`：

```python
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
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/dashboard/test_tasks.py -v`
Expected: FAIL，`ModuleNotFoundError: ... tasks`

- [ ] **Step 3: 实现 tasks.py**

创建 `stock_selection/dashboard/tasks.py`：

```python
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
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/dashboard/test_tasks.py -v`
Expected: PASS（4 passed）

- [ ] **Step 5: 提交**

```bash
git add stock_selection/dashboard/tasks.py tests/dashboard/test_tasks.py
git commit -m "feat(dashboard): 异步任务执行器"
```

---

### Task 6: 调度守护线程

**Files:**
- Create: `stock_selection/dashboard/scheduler.py`
- Test: `tests/dashboard/test_scheduler.py`

**Interfaces:**
- Consumes: `is_trading_day`（注入为 callable）、`latest_selection_date`/快照存在判断（注入）、`TaskManager`
- Produces:
  - `should_run(now: datetime, run_hour: int, is_trading_day_fn, already_done_fn) -> bool`（纯函数，便于测试调度判定）
  - `class Scheduler`:
    - `__init__(self, run_hour, is_trading_day_fn, already_done_fn, submit_fn, clock=datetime.now, poll_seconds=60)`
    - `tick(self) -> bool`（执行一次判定，满足则调用 `submit_fn(today)` 并返回 True）
    - `start(self) -> None` / `stop(self) -> None`（守护线程循环调用 `tick`）

- [ ] **Step 1: 写失败测试**

创建 `tests/dashboard/test_scheduler.py`：

```python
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
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/dashboard/test_scheduler.py -v`
Expected: FAIL，`ModuleNotFoundError: ... scheduler`

- [ ] **Step 3: 实现 scheduler.py**

创建 `stock_selection/dashboard/scheduler.py`：

```python
from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import datetime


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
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.tick()
            except Exception:  # noqa: BLE001 - 调度循环不能因单次异常退出
                pass
            self._stop_event.wait(self._poll_seconds)

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/dashboard/test_scheduler.py -v`
Expected: PASS（6 passed）

- [ ] **Step 5: 提交**

```bash
git add stock_selection/dashboard/scheduler.py tests/dashboard/test_scheduler.py
git commit -m "feat(dashboard): 调度守护线程与判定逻辑"
```

---

### Task 7: DashboardConfig 配置项

**Files:**
- Modify: `stock_selection/config.py`（新增 `DashboardConfig`，挂到 `AppConfig`）
- Modify: `config.yaml`（新增 `dashboard:` 段）
- Test: `tests/dashboard/test_dashboard_config.py`

**Interfaces:**
- Produces:
  - `DashboardConfig`（frozen dataclass）字段：`data_dir: str`、`port: int`、`host: str`、`run_hour: int`、`provider: str`、`allow_missing_sector: bool`
  - `AppConfig.dashboard: DashboardConfig`

- [ ] **Step 1: 写失败测试**

创建 `tests/dashboard/test_dashboard_config.py`：

```python
from __future__ import annotations

from stock_selection.config import load_config


def test_dashboard_config_defaults_loaded():
    config = load_config("config.yaml")
    assert config.dashboard.run_hour == 19
    assert config.dashboard.host == "127.0.0.1"
    assert config.dashboard.data_dir == "outputs"
    assert config.dashboard.provider in {"fixture", "tushare"}
    assert isinstance(config.dashboard.port, int)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/dashboard/test_dashboard_config.py -v`
Expected: FAIL，`AttributeError: 'AppConfig' object has no attribute 'dashboard'`

- [ ] **Step 3: 在 config.py 新增 DashboardConfig**

在 `stock_selection/config.py` 的 `OutputConfig` 定义之后追加：

```python
@dataclass(frozen=True)
class DashboardConfig:
    data_dir: str
    port: int
    host: str
    run_hour: int
    provider: str
    allow_missing_sector: bool
```

修改 `AppConfig`，在 `output: OutputConfig` 之后加字段：

```python
    output: OutputConfig
    dashboard: DashboardConfig
```

修改 `parse_config`，在 `output=OutputConfig(**raw["output"]),` 之后追加：

```python
        dashboard=DashboardConfig(**raw["dashboard"]),
```

- [ ] **Step 4: 在 config.yaml 追加 dashboard 段**

在 `config.yaml` 末尾追加：

```yaml
dashboard:
  data_dir: "outputs"
  port: 63128
  host: "127.0.0.1"
  run_hour: 19
  provider: "fixture"
  allow_missing_sector: true
```

- [ ] **Step 5: 运行测试确认通过**

Run: `pytest tests/dashboard/test_dashboard_config.py tests/test_config.py -v`
Expected: PASS

- [ ] **Step 6: 提交**

```bash
git add stock_selection/config.py config.yaml tests/dashboard/test_dashboard_config.py
git commit -m "feat(dashboard): DashboardConfig 配置项"
```

---

### Task 8: REST API 处理函数（FastAPI app 工厂）

**Files:**
- Create: `stock_selection/dashboard/api.py`
- Create: `stock_selection/dashboard/server.py`
- Modify: `pyproject.toml`（新增 optional 组 `dashboard`）
- Test: `tests/dashboard/test_api.py`

**Interfaces:**
- Consumes: `list_selection_dates`、`load_selection_snapshot`、`latest_selection_date`、`list_validation_dates`、`load_validation_snapshot`、`TaskManager`
- Produces:
  - `create_app(*, data_dir, task_manager, submit_run, submit_validate, scheduler_status_fn) -> FastAPI`
    - `submit_run(payload: dict) -> str`（返回 task_id）
    - `submit_validate(payload: dict) -> str`
    - `scheduler_status_fn() -> dict`
  - 路由：见下方测试

- [ ] **Step 1: 先在 pyproject.toml 加依赖并安装**

在 `pyproject.toml` 的 `[project.optional-dependencies]` 内、`dev` 组之前追加：

```toml
dashboard = [
  "fastapi>=0.110",
  "uvicorn>=0.29",
]
```

安装（确保 TestClient 可用，FastAPI 自带 starlette TestClient，需要 httpx）：

Run: `PIP_BREAK_SYSTEM_PACKAGES=1 python3 -m pip install -e ".[dashboard,dev]" httpx`
Expected: 安装成功

- [ ] **Step 2: 写失败测试**

创建 `tests/dashboard/test_api.py`：

```python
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
```

- [ ] **Step 3: 运行测试确认失败**

Run: `pytest tests/dashboard/test_api.py -v`
Expected: FAIL，`ModuleNotFoundError: ... api`

- [ ] **Step 4: 实现 api.py**

创建 `stock_selection/dashboard/api.py`：

```python
from __future__ import annotations

from datetime import date as date_cls
from pathlib import Path
from collections.abc import Callable

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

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
        return JSONResponse(scheduler_status_fn())

    return app
```

- [ ] **Step 5: 运行测试确认通过**

Run: `pytest tests/dashboard/test_api.py -v`
Expected: PASS（7 passed）

- [ ] **Step 6: 提交**

```bash
git add pyproject.toml stock_selection/dashboard/api.py tests/dashboard/test_api.py
git commit -m "feat(dashboard): REST API 处理函数与 FastAPI app 工厂"
```

---

### Task 9: Server 装配（静态文件 + 调度 + 任务接线）

**Files:**
- Create: `stock_selection/dashboard/server.py`
- Create: `stock_selection/dashboard/static/index.html`
- Create: `stock_selection/dashboard/static/styles.css`
- Create: `stock_selection/dashboard/static/app.js`
- Test: `tests/dashboard/test_server.py`

**Interfaces:**
- Consumes: `create_app`、`TaskManager`、`Scheduler`、`runner.*`、`calendar.is_trading_day`、`AppConfig`、provider 工厂
- Produces:
  - `build_server(config: AppConfig, provider_factory: Callable[[str], DataProvider]) -> tuple[FastAPI, Scheduler]`
  - `run_server(config: AppConfig, provider_factory) -> None`（启动调度 + uvicorn）

- [ ] **Step 1: 写失败测试**

创建 `tests/dashboard/test_server.py`：

```python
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
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/dashboard/test_server.py -v`
Expected: FAIL，`ModuleNotFoundError: ... server`

- [ ] **Step 3: 创建静态前端文件**

创建 `stock_selection/dashboard/static/index.html`：

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>A股选股操作台</title>
  <link rel="stylesheet" href="/static/styles.css" />
</head>
<body>
  <header class="topbar">
    <span class="brand">A股选股操作台</span>
    <span id="scheduler-status" class="scheduler-status">调度状态加载中…</span>
    <nav class="tabs">
      <button data-tab="selection" class="tab active">每日选股</button>
      <button data-tab="validation" class="tab">复盘验证</button>
      <button data-tab="tasks" class="tab">运行任务</button>
    </nav>
  </header>
  <main>
    <section id="tab-selection" class="tab-panel active">
      <aside id="date-list" class="date-list"></aside>
      <div class="content">
        <div id="summary" class="summary"></div>
        <div id="candidate-table" class="candidate-table"></div>
        <div id="detail-drawer" class="detail-drawer hidden"></div>
      </div>
    </section>
    <section id="tab-validation" class="tab-panel">
      <form id="validation-form" class="form-row">
        <input name="signal_date" placeholder="信号日 YYYY-MM-DD" required />
        <input name="horizon" type="number" min="1" value="5" />
        <button type="submit">发起复盘</button>
      </form>
      <div id="validation-list"></div>
      <div id="validation-detail"></div>
    </section>
    <section id="tab-tasks" class="tab-panel">
      <form id="run-form" class="form-row">
        <input name="date" placeholder="日期 YYYY-MM-DD" required />
        <select name="provider">
          <option value="fixture">fixture</option>
          <option value="tushare">tushare</option>
        </select>
        <button type="submit">手动补跑</button>
      </form>
      <div id="task-list"></div>
    </section>
  </main>
  <script src="/static/app.js"></script>
</body>
</html>
```

创建 `stock_selection/dashboard/static/styles.css`：

```css
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif;
  background: #0f1419;
  color: #e6e6e6;
}
.topbar {
  display: flex; align-items: center; gap: 16px;
  padding: 10px 16px; background: #161b22; border-bottom: 1px solid #30363d;
}
.brand { font-weight: 600; }
.scheduler-status { color: #8b949e; font-size: 13px; }
.tabs { margin-left: auto; display: flex; gap: 8px; }
.tab {
  background: transparent; color: #8b949e; border: none;
  padding: 6px 12px; cursor: pointer; border-radius: 6px;
}
.tab.active { background: #21262d; color: #e6e6e6; }
main { padding: 16px; }
.tab-panel { display: none; }
.tab-panel.active { display: block; }
#tab-selection.tab-panel.active { display: flex; gap: 16px; }
.date-list { width: 160px; flex-shrink: 0; }
.date-item {
  padding: 8px; cursor: pointer; border-radius: 6px;
  display: flex; justify-content: space-between;
}
.date-item.active { background: #21262d; }
.content { flex: 1; min-width: 0; }
.summary { display: flex; gap: 16px; margin-bottom: 12px; flex-wrap: wrap; }
.summary .card { background: #161b22; padding: 12px; border-radius: 8px; }
.bar { height: 10px; background: #2f81f7; border-radius: 4px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { padding: 6px 8px; text-align: left; border-bottom: 1px solid #21262d; }
tr.candidate-row { cursor: pointer; }
tr.candidate-row:hover { background: #161b22; }
.detail-drawer {
  margin-top: 16px; background: #161b22; padding: 16px; border-radius: 8px;
}
.hidden { display: none; }
.form-row { display: flex; gap: 8px; margin-bottom: 16px; }
.form-row input, .form-row select {
  background: #0d1117; color: #e6e6e6; border: 1px solid #30363d;
  padding: 6px 8px; border-radius: 6px;
}
.form-row button, .summary button {
  background: #238636; color: #fff; border: none;
  padding: 6px 14px; border-radius: 6px; cursor: pointer;
}
.empty-state { color: #8b949e; padding: 40px; text-align: center; }
.task-failed { color: #f85149; }
```

创建 `stock_selection/dashboard/static/app.js`：

```javascript
const state = { dates: [], snapshot: null, pollTimer: null };

async function fetchJSON(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || response.statusText);
  }
  return response.json();
}

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.classList.toggle("active", tab.dataset.tab === name);
  });
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${name}`);
  });
}

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => switchTab(tab.dataset.tab));
});

async function refreshScheduler() {
  try {
    const status = await fetchJSON("/api/scheduler");
    const done = status.today_done ? "✓已跑" : "未跑";
    const next = status.next_run || "—";
    document.getElementById("scheduler-status").textContent =
      `下次运行 ${next} ┃ 今日 ${done}`;
  } catch (err) {
    document.getElementById("scheduler-status").textContent = "调度状态不可用";
  }
}

async function loadDates() {
  const data = await fetchJSON("/api/dates");
  state.dates = data.dates;
  const container = document.getElementById("date-list");
  if (!state.dates.length) {
    container.innerHTML = '<div class="empty-state">还没有数据，等待今晚自动运行，或在「运行任务」里手动补跑。</div>';
    return;
  }
  container.innerHTML = "";
  state.dates.forEach((entry, index) => {
    const div = document.createElement("div");
    div.className = "date-item" + (index === 0 ? " active" : "");
    div.innerHTML = `<span>${entry.date}</span><span>${entry.candidate_count}</span>`;
    div.addEventListener("click", () => {
      document.querySelectorAll(".date-item").forEach((d) => d.classList.remove("active"));
      div.classList.add("active");
      loadSnapshot(entry.date);
    });
    container.appendChild(div);
  });
  loadSnapshot(state.dates[0].date);
}

async function loadSnapshot(date) {
  const snapshot = await fetchJSON(`/api/snapshot?date=${date}`);
  state.snapshot = snapshot;
  renderSummary(snapshot.summary);
  renderTable(snapshot.candidates);
  document.getElementById("detail-drawer").classList.add("hidden");
}

function renderSummary(summary) {
  const states = summary.entry_state_distribution || {};
  const max = Math.max(1, ...Object.values(states));
  const bars = Object.entries(states)
    .map(([label, value]) => {
      const width = Math.round((value / max) * 120);
      return `<div>${label} <span class="bar" style="display:inline-block;width:${width}px"></span> ${value}</div>`;
    })
    .join("");
  document.getElementById("summary").innerHTML = `
    <div class="card">候选 ${summary.candidate_count}</div>
    <div class="card">均分 ${summary.avg_composite_score}</div>
    <div class="card">板块 ${Object.keys(summary.sector_distribution || {}).length}</div>
    <div class="card">${bars}</div>`;
}

function renderTable(candidates) {
  const rows = candidates
    .map(
      (c, i) => `<tr class="candidate-row" data-index="${i}">
        <td>${c.rank}</td><td>${c.symbol}</td><td>${c.name}</td>
        <td>${c.sector}</td><td>${c.composite_score}</td>
        <td>${c.trend_score}</td><td>${c.leader_type}</td>
        <td>${c.sentiment_score}</td><td>${c.shape_risk_score}</td>
        <td>${c.entry_state}</td></tr>`
    )
    .join("");
  document.getElementById("candidate-table").innerHTML = `
    <table><thead><tr>
      <th>排名</th><th>代码</th><th>名称</th><th>板块</th><th>综合</th>
      <th>趋势</th><th>龙头</th><th>情绪</th><th>风险</th><th>状态</th>
    </tr></thead><tbody>${rows}</tbody></table>`;
  document.querySelectorAll(".candidate-row").forEach((row) => {
    row.addEventListener("click", () => showDetail(Number(row.dataset.index)));
  });
}

function showDetail(index) {
  const c = state.snapshot.candidates[index];
  const list = (items) => (items || []).map((x) => `<li>${x}</li>`).join("");
  const drawer = document.getElementById("detail-drawer");
  drawer.classList.remove("hidden");
  drawer.innerHTML = `
    <h3>${c.symbol} ${c.name} — ${c.entry_state}</h3>
    <p><b>入场判断</b></p><ul>${list(c.entry_reasons)}</ul>
    <p><b>理由</b></p><ul>${list(c.reasons)}</ul>
    <p><b>风险提示</b></p><ul>${list(c.risk_notes)}</ul>
    <p><b>观察计划</b></p><ul>${list(c.watch_plan && c.watch_plan.observation_conditions)}</ul>
    <p><b>风险线</b></p><ul>${list(c.watch_plan && c.watch_plan.risk_lines)}</ul>
    <p><b>失效条件</b></p><ul>${list(c.watch_plan && c.watch_plan.invalidation_conditions)}</ul>`;
}

async function pollTask(taskId, onDone) {
  const task = await fetchJSON(`/api/tasks/${taskId}`);
  renderTasks();
  if (task.state === "succeeded" || task.state === "failed") {
    onDone(task);
    return;
  }
  setTimeout(() => pollTask(taskId, onDone), 2000);
}

const taskHistory = [];

function renderTasks() {
  const container = document.getElementById("task-list");
  container.innerHTML = taskHistory
    .map(
      (t) =>
        `<div class="${t.state === "failed" ? "task-failed" : ""}">${t.type} · ${t.state}${
          t.error ? " · " + t.error : ""
        }</div>`
    )
    .join("");
}

document.getElementById("run-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  try {
    const { task_id } = await fetchJSON("/api/tasks/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ date: form.get("date"), provider: form.get("provider") }),
    });
    pollTask(task_id, async (task) => {
      taskHistory.unshift(task);
      renderTasks();
      if (task.state === "succeeded") {
        await loadDates();
      }
    });
  } catch (err) {
    alert("提交失败：" + err.message);
  }
});

document.getElementById("validation-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  try {
    const { task_id } = await fetchJSON("/api/tasks/validate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        signal_date: form.get("signal_date"),
        horizon: Number(form.get("horizon")),
        provider: "fixture",
      }),
    });
    pollTask(task_id, () => loadValidations());
  } catch (err) {
    alert("提交失败：" + err.message);
  }
});

async function loadValidations() {
  const data = await fetchJSON("/api/validations");
  document.getElementById("validation-list").innerHTML = data.validations
    .map(
      (v) =>
        `<div class="date-item" data-date="${v.signal_date}"><span>${v.signal_date}</span><span>胜率 ${
          v.win_rate == null ? "—" : v.win_rate
        }</span></div>`
    )
    .join("");
  document.querySelectorAll("#validation-list .date-item").forEach((item) => {
    item.addEventListener("click", () => loadValidationDetail(item.dataset.date));
  });
}

async function loadValidationDetail(date) {
  const snapshot = await fetchJSON(`/api/validation?date=${date}`);
  const rows = snapshot.rows
    .map(
      (r) =>
        `<tr><td>${r.rank}</td><td>${r.symbol}</td><td>${r.name}</td><td>${r.entry_state}</td><td>${
          r.forward_return == null ? "数据不足" : r.forward_return
        }</td></tr>`
    )
    .join("");
  document.getElementById("validation-detail").innerHTML = `
    <p>胜率 ${snapshot.summary.win_rate} · 平均收益 ${snapshot.summary.avg_return} · 样本 ${snapshot.summary.evaluated}</p>
    <table><thead><tr><th>排名</th><th>代码</th><th>名称</th><th>状态</th><th>收益</th></tr></thead>
    <tbody>${rows}</tbody></table>`;
}

refreshScheduler();
setInterval(refreshScheduler, 30000);
loadDates();
loadValidations();
```

- [ ] **Step 4: 实现 server.py**

创建 `stock_selection/dashboard/server.py`：

```python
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
```

- [ ] **Step 5: 运行测试确认通过**

Run: `pytest tests/dashboard/test_server.py -v`
Expected: PASS（1 passed）

- [ ] **Step 6: 提交**

```bash
git add stock_selection/dashboard/server.py stock_selection/dashboard/static/ tests/dashboard/test_server.py
git commit -m "feat(dashboard): server 装配、静态前端与调度接线"
```

---

### Task 10: CLI `dashboard` 子命令

**Files:**
- Modify: `stock_selection/cli.py`（新增 `dashboard` 子命令与处理函数）
- Test: `tests/test_cli.py`（追加 dashboard 解析测试）

**Interfaces:**
- Consumes: `build_server`/`run_server`、`_build_provider`、`load_config`
- Produces: `stock-select dashboard [--config] [--port] [--host] [--data-dir]`

- [ ] **Step 1: 写失败测试**

在 `tests/test_cli.py` 末尾追加：

```python
def test_dashboard_command_builds_server(monkeypatch, tmp_path):
    import stock_selection.cli as cli_module

    captured = {}

    def fake_run_server(config, provider_factory):
        captured["host"] = config.dashboard.host
        captured["port"] = config.dashboard.port
        captured["data_dir"] = config.dashboard.data_dir

    monkeypatch.setattr(cli_module, "run_server", fake_run_server, raising=False)

    exit_code = cli_module.main(
        [
            "dashboard",
            "--port",
            "65000",
            "--host",
            "127.0.0.1",
            "--data-dir",
            str(tmp_path),
        ]
    )
    assert exit_code == 0
    assert captured["port"] == 65000
    assert captured["data_dir"] == str(tmp_path)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_cli.py::test_dashboard_command_builds_server -v`
Expected: FAIL（dashboard 子命令不存在 → argparse error，exit code 2）

- [ ] **Step 3: 在 cli.py 接入 run_server import 与子命令**

在 `stock_selection/cli.py` 顶部 import 区，`from stock_selection.validation import ...` 之后追加：

```python
from stock_selection.dashboard.server import run_server
```

在 `main` 的命令分发里，`if args.command == "validate":` 之后追加：

```python
    if args.command == "dashboard":
        return _dashboard_command(parser, args)
```

新增处理函数（放在 `_validate_command` 之后）：

```python
def _dashboard_command(parser: argparse.ArgumentParser, args) -> int:
    try:
        config = load_config(Path(args.config))
    except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError) as exc:
        return _parser_error(parser, f"failed to load config {args.config}: {exc}")

    dashboard_overrides = {}
    if args.port is not None:
        dashboard_overrides["port"] = args.port
    if args.host is not None:
        dashboard_overrides["host"] = args.host
    if args.data_dir is not None:
        dashboard_overrides["data_dir"] = args.data_dir
    if dashboard_overrides:
        config = replace(
            config, dashboard=replace(config.dashboard, **dashboard_overrides)
        )

    def provider_factory(name: str):
        return _build_provider(name, args.cache_dir, args.max_stocks)

    run_server(config, provider_factory)
    return 0
```

在 `_build_parser` 里、`validate_parser` 定义之后、`return parser` 之前追加：

```python
    dashboard_parser = subparsers.add_parser(
        "dashboard", help="启动本地选股操作台（含定时调度）"
    )
    dashboard_parser.add_argument("--config", default="config.yaml", help="配置文件路径")
    dashboard_parser.add_argument("--port", type=_positive_int, help="服务端口")
    dashboard_parser.add_argument("--host", help="绑定地址，默认 127.0.0.1")
    dashboard_parser.add_argument("--data-dir", help="快照数据目录")
    dashboard_parser.add_argument(
        "--cache-dir",
        default=".cache/stock_selection/tushare",
        help="真实数据源缓存目录",
    )
    dashboard_parser.add_argument(
        "--max-stocks",
        type=_positive_int,
        help="限制真实数据源股票数量，用于首次冒烟试跑",
    )
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_cli.py::test_dashboard_command_builds_server -v`
Expected: PASS

- [ ] **Step 5: 跑全量测试确认无回归**

Run: `pytest -v`
Expected: 全部 PASS

- [ ] **Step 6: 提交**

```bash
git add stock_selection/cli.py tests/test_cli.py
git commit -m "feat(dashboard): CLI dashboard 子命令"
```

---

### Task 11: TushareProvider 交易日历 + 文档更新

**Files:**
- Modify: `stock_selection/providers/tushare_provider.py`（实现 `get_trading_days`）
- Modify: `README.md`（新增 dashboard 操作台使用说明）
- Test: `tests/test_tushare_provider.py`（追加交易日历测试，按现有 mock 风格）

**Interfaces:**
- Produces: `TushareProvider.get_trading_days(start: str, end: str) -> list[str]`（用 tushare `trade_cal`，仅返回 `is_open == 1` 的交易日，升序 `YYYY-MM-DD`）

- [ ] **Step 1: 先读现有 tushare provider 的接口调用与测试风格**

Run: `sed -n '1,80p' stock_selection/providers/tushare_provider.py`
Run: `sed -n '1,60p' tests/test_tushare_provider.py`
据此确认 `_pro_api()` / mock 注入方式（现有测试如何替换 tushare pro client）。

- [ ] **Step 2: 写失败测试**

在 `tests/test_tushare_provider.py` 追加（按文件现有的 fake pro client 风格，调整成与现有 fixture 一致；以下为结构示例，实现时对齐现有 mock 命名）：

```python
def test_get_trading_days_filters_open_days():
    # 复用本文件现有的 fake pro client/注入方式构造 provider，
    # 让 trade_cal 返回 cal_date / is_open 两列，包含开市与休市各若干天。
    provider = _make_provider_with_trade_cal(
        rows=[
            {"cal_date": "20260618", "is_open": 1},
            {"cal_date": "20260619", "is_open": 1},
            {"cal_date": "20260620", "is_open": 0},
        ]
    )
    days = provider.get_trading_days("2026-06-18", "2026-06-20")
    assert days == ["2026-06-18", "2026-06-19"]
```

> 注：`_make_provider_with_trade_cal` 按本测试文件已有的 provider 构造/打桩方式实现；若文件已有通用 fake client，则在其上增加 `trade_cal` 返回值即可，不要新建独立 mock 框架。

- [ ] **Step 3: 运行测试确认失败**

Run: `pytest tests/test_tushare_provider.py::test_get_trading_days_filters_open_days -v`
Expected: FAIL（`get_trading_days` 不存在）

- [ ] **Step 4: 实现 get_trading_days**

在 `stock_selection/providers/tushare_provider.py` 的 `TushareProvider` 类内新增（与其它 `_pro_api`/缓存调用保持同样风格；`pro` 客户端获取方式对齐类内现有写法）：

```python
    def get_trading_days(self, start: str, end: str) -> list[str]:
        pro = self._pro_api()
        frame = pro.trade_cal(
            exchange="SSE",
            start_date=start.replace("-", ""),
            end_date=end.replace("-", ""),
        )
        days: list[str] = []
        for _, row in frame.iterrows():
            if int(row["is_open"]) != 1:
                continue
            raw = str(row["cal_date"])
            days.append(f"{raw[0:4]}-{raw[4:6]}-{raw[6:8]}")
        return sorted(days)
```

> 若类内获取 pro 客户端的方法名不是 `_pro_api`，改用类内实际的方法/属性（在 Step 1 已确认）。

- [ ] **Step 5: 运行测试确认通过**

Run: `pytest tests/test_tushare_provider.py -v`
Expected: 全部 PASS

- [ ] **Step 6: 更新 README**

在 `README.md` 的「真实数据源」一节之后，新增一节：

````markdown
## 选股操作台（Dashboard）

本地操作台：每个交易日 19:00 自动跑选股并保存快照，网页查看历史、详情、复盘，并支持手动补跑。

```bash
python3 -m pip install -e ".[dashboard,tushare]"
stock-select dashboard --port 63128 --data-dir outputs
# 浏览器打开 http://127.0.0.1:63128
```

- 调度内置在服务进程内（自写守护线程），无需配置系统 cron；服务需常驻运行。
- 非交易日自动跳过；当日快照已存在则不重复跑（幂等）。
- 真实数据源需先 `export TUSHARE_TOKEN=...`，并在 `config.yaml` 的 `dashboard.provider` 设为 `tushare`（或在网页手动补跑时选择 tushare）。
- 默认只绑 `127.0.0.1`，仅本机访问。
````

- [ ] **Step 7: 跑全量测试**

Run: `pytest -v`
Expected: 全部 PASS

- [ ] **Step 8: 提交**

```bash
git add stock_selection/providers/tushare_provider.py tests/test_tushare_provider.py README.md
git commit -m "feat(dashboard): tushare 交易日历与操作台文档"
```

---

## 端到端冒烟验证（全部任务完成后）

- [ ] 安装 dashboard 依赖：`PIP_BREAK_SYSTEM_PACKAGES=1 python3 -m pip install -e ".[dashboard,dev]" httpx`
- [ ] 跑全量测试：`pytest -v`，预期全绿
- [ ] 启动操作台：`stock-select dashboard --provider fixture --data-dir outputs --port 63128`
- [ ] 浏览器打开 `http://127.0.0.1:63128`，在「运行任务」里手动补跑 `2026-06-18`，确认：候选表出现、点击行展开详情、复盘页可发起并显示结果、顶部调度状态正常。

---

## Self-Review（计划对照 spec）

**Spec 覆盖检查：**
- 自动跑批 + 调度守护线程 → Task 6 + Task 9（接线）✓
- 应用内调度、幂等、漏跑补偿 → Task 6（`should_run` + `already_done` 用快照存在判断）✓
- 快照数据契约（选股/复盘）→ Task 2、Task 3 ✓
- runner 手动与自动同源 → Task 4 + Task 9（`submit_run` 既被手动也被调度调用）✓
- 异步任务 + 轮询 + 状态机 → Task 5（pending/running/succeeded/failed）+ 前端轮询（Task 9）✓
- REST API 全量端点 → Task 8 ✓
- 前端状态栏 + 三标签页 + 详情抽屉 + 轻量 SVG/CSS 图 → Task 9 ✓
- provider 交易日历扩展（fixture + tushare）→ Task 1 + Task 11 ✓
- DashboardConfig + config.yaml 段 → Task 7 ✓
- 依赖进 optional 组 `dashboard` → Task 8 ✓
- 安全边界（绑 127.0.0.1、provider 白名单、日期校验、token 仅环境变量）→ Task 8（校验）+ Task 9（host）✓
- CLI 入口 → Task 10 ✓
- 测试策略覆盖各模块 → 每个 Task 都有对应测试 ✓

**占位符扫描：** 仅 Task 11 的 tushare 测试因依赖现有文件的 mock 风格留有「对齐现有打桩方式」的说明，已要求 Step 1 先读现有测试确认具体写法，非空泛占位。其余步骤均含完整可运行代码。

**类型/命名一致性：** `build_selection_snapshot`/`save_selection_snapshot`/`load_selection_snapshot`、`TaskManager.submit/get/list_tasks/wait_all`、`Scheduler(run_hour, is_trading_day_fn, already_done_fn, submit_fn, clock, poll_seconds)`、`create_app(*, data_dir, task_manager, submit_run, submit_validate, scheduler_status_fn)`、`build_server(config, provider_factory)` 在各 Task 间保持一致。候选字段名（`shape_risk_score`、`entry_state`、`watch_plan.*`）与 `report._candidate_json` 一致。
