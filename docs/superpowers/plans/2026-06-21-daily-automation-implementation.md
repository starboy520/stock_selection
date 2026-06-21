# Daily Automation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a `daily` CLI command that uses Tushare by default, writes daily selection files, backfills due validation samples, and updates a Markdown validation summary.

**Architecture:** Keep CLI thin and put orchestration in `stock_selection/daily.py`. Put persisted validation aggregation in `stock_selection/summary.py`. Reuse `run_selection()`, existing renderers, `validate_selection()`, and `build_signal_samples()` instead of introducing a new pipeline.

**Tech Stack:** Python 3.11+, standard-library `argparse`, `json`, `dataclasses`, `pathlib`, existing provider interface, `pytest`.

## Global Constraints

- Run commands with `python -m stock_selection.cli ...`, not the installed `stock-select` script.
- Default provider for `daily` is `tushare`.
- `fixture` remains available for deterministic tests and local demos.
- Output files go under `outputs/` by default, which is ignored by git.
- No web dashboard, no notifications, no automatic trading.
- Use TDD: write failing tests before production code.

---

### Task 1: Summary Aggregation

**Files:**
- Create: `stock_selection/summary.py`
- Test: `tests/test_summary.py`

**Interfaces:**
- Produces: `load_signal_samples(signals_dir: Path) -> tuple[list[dict], list[str]]`
- Produces: `render_validation_summary(signals_dir: Path) -> str`

- [ ] **Step 1: Write failing tests for summary aggregation**

Create `tests/test_summary.py` with tests that write two signal JSON files into a temp `signals/` directory and assert the Markdown summary contains total samples, wide success rate, target success rate, horizon grouping, and entry-state grouping.

- [ ] **Step 2: Run the focused tests**

Run:

```bash
python -m pytest tests/test_summary.py -q
```

Expected: FAIL because `stock_selection.summary` does not exist.

- [ ] **Step 3: Implement `summary.py`**

Implement JSON loading, bad JSON warning collection, percentage formatting, simple grouping by `horizon`, `entry_state`, `leader_type`, and `sector`.

- [ ] **Step 4: Re-run focused tests**

Run:

```bash
python -m pytest tests/test_summary.py -q
```

Expected: PASS.

---

### Task 2: Daily Orchestration

**Files:**
- Create: `stock_selection/daily.py`
- Modify: `stock_selection/report.py`
- Test: `tests/test_daily.py`

**Interfaces:**
- Produces: `DailyOptions` dataclass.
- Produces: `run_daily(config: AppConfig, provider: DataProvider, options: DailyOptions) -> DailyResult`.
- Produces: `render_markdown(candidates: list[Candidate], title: str) -> str`.

- [ ] **Step 1: Write failing tests for daily output files**

Create `tests/test_daily.py` with fixture-provider tests asserting `run_daily()` writes:

- `daily/YYYY-MM-DD-selection.json`
- `daily/YYYY-MM-DD-selection.md`
- `signals/YYYY-MM-DD-h1.json` when a previous daily file is due
- `reports/validation-summary.md`

- [ ] **Step 2: Run the focused tests**

Run:

```bash
python -m pytest tests/test_daily.py -q
```

Expected: FAIL because `stock_selection.daily` does not exist.

- [ ] **Step 3: Implement daily orchestration**

Implement `DailyOptions`, `DailyResult`, trading-day helpers, daily selection writing, due horizon backfill, and summary update. Use provider trading days when available. Use weekday fallback only if provider calendar raises or returns empty.

- [ ] **Step 4: Re-run focused tests**

Run:

```bash
python -m pytest tests/test_daily.py -q
```

Expected: PASS.

---

### Task 3: CLI Wiring and Docs

**Files:**
- Modify: `stock_selection/cli.py`
- Modify: `README.md`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `DailyOptions`, `run_daily`.
- Adds CLI command: `python -m stock_selection.cli daily --date auto --provider tushare`.

- [ ] **Step 1: Write failing CLI tests**

Extend `tests/test_cli.py` to assert:

- `daily` defaults provider to `tushare` in parser/help behavior indirectly by monkeypatching `_build_provider`.
- `daily --date 2026-06-18 --provider fixture --output-dir <tmp>` succeeds and writes expected files.
- `daily` provider RuntimeError returns code 2 without traceback.

- [ ] **Step 2: Run the CLI tests**

Run:

```bash
python -m pytest tests/test_cli.py -q
```

Expected: FAIL because `daily` command is not wired.

- [ ] **Step 3: Implement CLI command**

Add `daily` parser, horizon parsing, date `auto` support, provider default `tushare`, output-dir handling, and concise execution summary printing.

- [ ] **Step 4: Update README**

Document:

```bash
python -m stock_selection.cli daily --date auto --provider tushare
```

and a cron example using `python -m stock_selection.cli`.

- [ ] **Step 5: Re-run CLI and full tests**

Run:

```bash
python -m pytest tests/test_cli.py -q
python -m pytest -q
```

Expected: PASS.

---

### Task 4: Manual Smoke Verification

**Files:**
- No source changes expected.

- [ ] **Step 1: Run fixture daily smoke command**

Run:

```bash
python -m stock_selection.cli daily --date 2026-06-18 --provider fixture --output-dir /tmp/stock-selection-daily --horizons 1 --top 2
```

Expected: exit 0 and writes `/tmp/stock-selection-daily/daily/2026-06-18-selection.md`.

- [ ] **Step 2: Inspect generated files**

Run:

```bash
find /tmp/stock-selection-daily -maxdepth 3 -type f | sort
sed -n '1,160p' /tmp/stock-selection-daily/reports/validation-summary.md
```

Expected: daily files and validation summary are present.

- [ ] **Step 3: Commit and push**

Run:

```bash
git add README.md stock_selection/daily.py stock_selection/summary.py stock_selection/report.py stock_selection/cli.py tests/test_daily.py tests/test_summary.py tests/test_cli.py
git commit -m "feat: add daily automation command"
git push origin HEAD:codex/a-share-stock-selection
```
