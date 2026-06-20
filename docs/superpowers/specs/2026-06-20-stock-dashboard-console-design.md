# A股选股操作台（Dashboard Console）设计

> 本设计取代早先的「日报式 Dashboard」方案（`2026-06-20-stock-dashboard-design.md`）。
> 旧方案是「只读日报快照网页」，本方案重做为「自动跑批 + 分析操作台」。

## 背景与定位

现有工具已能用 CLI 跑出每日候选股、形态风险分、入场状态、观察计划和复盘验证。但终端表格不适合连续使用，也不方便回看历史和持续运营。

本设计把 dashboard 重新定位为**自动跑批 + 分析操作台**：

- 机器在**每个交易日晚上 19:00 自动运行选股**，结果落成持久化快照。
- 网页是主入口，用来**回看历史、看候选详情、做复盘验证、看基础可视化**。
- 网页同时支持**手动补跑**某一天（昨天忘了跑/想重跑）。
- 调度内置在服务进程里，无需配置系统 cron。

明确**不做**（第一版）：自动下单、盘中实时行情、网页内编辑策略参数、用户登录、多人协作、重型图表系统。

## 整体架构

调度、服务、数据三者通过快照文件解耦。调度是 dashboard 服务进程内的一个守护线程。

```text
┌─────────────────────────────────────────────────┐
│           FastAPI dashboard 服务 (常驻)            │
│                                                  │
│  ┌──────────────┐    到点触发    ┌──────────────┐ │
│  │ 调度守护线程   │ ───────────> │  异步任务执行器 │ │
│  │ 每交易日19:00 │              │ (选股/复盘)     │ │
│  │ 幂等:看快照    │   手动补跑↗   └──────┬───────┘ │
│  └──────────────┘                      │ 写快照   │
│  ┌──────────────┐    读快照            ▼          │
│  │  读快照 API   │ <───── outputs/daily/<date>.json│
│  │  任务状态 API │        outputs/validation/...   │
│  └──────┬───────┘                                 │
└─────────┼─────────────────────────────────────────┘
          │ HTTP/JSON + 轮询
          ▼
   ┌──────────────┐
   │  浏览器前端    │ (原生 HTML/JS)
   └──────────────┘
```

### 关键设计原则

- **快照是唯一数据契约**：选股/复盘结果都落成 JSON 快照，前端、跑批、手动补跑全部围绕快照协作。网页永远「读快照」，跑批永远「写快照」，职责干净。
- **调度与执行解耦**：调度只决定「何时该跑」，执行器只负责「异步跑并落快照」，两者通过任务提交接口连接。
- **手动与自动同源**：定时跑批和手动补跑共用同一个 `runner`，保证两条路径行为完全一致。
- **复用现有引擎**：`run_selection`、`validate_selection` 原样复用，不改排名逻辑。dashboard 是它们外面的一层壳。

### 调度逻辑（守护线程循环）

1. 用交易日历判断**今天是否交易日**，非交易日跳过。
2. 到达 **19:00** 后，检查 `outputs/daily/<today>.json` 是否已存在 —— 存在说明跑过，跳过（幂等）。
3. 未跑则提交一个异步选股任务（和手动补跑走同一个执行器）。
4. 进程重启 / 漏跑：下次循环发现「今天是交易日、已过 19:00、快照不存在」会自动补跑。

## 模块划分与目录结构

新代码集中在独立子包 `stock_selection/dashboard/`，对现有选股引擎零侵入（只调用，不修改）。

```text
stock_selection/
  dashboard/
    __init__.py
    snapshot.py      # 快照读写：build/save/load 选股&复盘快照，目录扫描
    tasks.py         # 异步任务执行器：任务模型、后台线程、状态查询
    scheduler.py     # 调度守护线程：交易日判断 + 到点触发 + 漏跑补偿
    runner.py        # 跑批封装：把 run_selection / validate_selection 包成"生成并存快照"
    server.py        # FastAPI app：路由装配、依赖注入、静态文件挂载
    api.py           # 路由处理函数（读快照/提交任务/查状态），与 server 分离便于测试
    calendar.py      # 交易日历：用 provider 查 tushare 日历，fixture 退化为固定交易日
    static/
      index.html
      app.js
      styles.css
```

| 模块 | 职责 | 依赖 |
|------|------|------|
| `snapshot.py` | `Candidate[]` / 复盘结果 ↔ JSON 文件互转；列目录里可用日期；坏文件跳过+warning | `report.render_json`、models |
| `runner.py` | 「跑一次选股/复盘并落快照」的纯函数，被调度和手动任务共用 | `run_selection`、`validate_selection`、`snapshot` |
| `tasks.py` | 内存任务表 + 后台线程执行 runner，提供 `submit/get_status` | `runner` |
| `scheduler.py` | 守护线程，循环判断「交易日+到点+未跑」，调 `tasks.submit` | `calendar`、`tasks`、`snapshot` |
| `calendar.py` | `is_trading_day(date)`，封装交易日历来源 | provider |
| `api.py` | 把上面这些组合成 HTTP 处理函数 | snapshot/tasks/scheduler |
| `server.py` | FastAPI 装配、挂 `api` 路由和 `static/` | api |

**拆分理由**：`runner` 被「调度」和「手动补跑」共用，保证两条路径一致；`tasks` 不关心跑什么、只管异步执行和状态；`scheduler` 只管「何时该跑」。每块都能独立测试（`tasks` 用假 runner、`scheduler` 用假时钟和假 calendar）。

### Provider 接口扩展

调度需要「判断交易日」，给 `DataProvider` 协议新增一个方法 `get_trading_calendar(...)`（或 `is_trading_day`）：

- `TushareProvider`：用 tushare 交易日历接口（`trade_cal`）实现真实日历。
- `FixtureProvider`：返回固定交易日集合（确定性，便于测试）。

这是对现有 provider 方法的小幅扩展，不破坏现有调用。

## 数据契约

### 选股快照 `outputs/daily/<date>.json`

外层包元信息，`candidates` 直接复用现有 `report._candidate_json` 的结构（零转换）。

```jsonc
{
  "schema_version": 1,
  "type": "selection",
  "date": "2026-06-18",
  "generated_at": "2026-06-18T19:02:11+08:00",
  "provider": "tushare",
  "params": { "top_n": 30, "allow_missing_sector": true, "sentiment": "keyword" },
  "summary": {
    "candidate_count": 30,
    "avg_composite_score": 71.34,
    "entry_state_distribution": { "突破延续观察": 6, "等待5日线回踩": 8 },
    "sector_distribution": { "半导体": 5, "光伏": 3 }
  },
  "candidates": [ { /* report._candidate_json 原样 */ } ]
}
```

`summary` 由 `snapshot.py` 在保存时计算（状态分布、板块分布、均分），供前端可视化直接用，前端不再二次计算。

### 复盘快照 `outputs/validation/<signal-date>.json`

```jsonc
{
  "schema_version": 1,
  "type": "validation",
  "signal_date": "2026-06-17",
  "end_date": "2026-06-18",
  "horizon": 1,
  "generated_at": "2026-06-18T19:05:00+08:00",
  "summary": { "evaluated": 5, "win_rate": 0.6, "avg_return": 0.021 },
  "rows": [
    { "symbol": "...", "name": "...", "entry_state": "...", "return": 0.034, "max_drawdown": -0.01 }
  ]
}
```

具体字段以现有 `validation.py` 的 `validate_selection` 返回结构为准（实现阶段核对并保持一致）。

### REST API

| 方法 & 路径 | 作用 | 返回 |
|---|---|---|
| `GET /api/dates` | 列出所有选股快照日期 + 每日候选数 | `[{date, candidate_count}]` |
| `GET /api/snapshot?date=` | 取某日选股快照（缺省=最新） | 选股快照 JSON |
| `GET /api/validations` | 列出所有复盘快照 | `[{signal_date, win_rate}]` |
| `GET /api/validation?date=` | 取某信号日复盘快照 | 复盘快照 JSON |
| `POST /api/tasks/run` | 提交手动补跑选股（body: date/provider/params） | `{task_id}` |
| `POST /api/tasks/validate` | 提交复盘任务（body: signal_date/horizon/...） | `{task_id}` |
| `GET /api/tasks/<id>` | 查任务状态 | `{id, type, state, error?, result_ref?}` |
| `GET /api/scheduler` | 调度状态 | `{next_run, today_done, last_run}` |

**任务状态机**：`pending → running → succeeded / failed`。任务成功后 `result_ref` 指向生成的快照日期；前端轮询到 `succeeded` 后转去拉对应快照。

### 错误处理约定

- 快照目录不存在 → `/api/dates` 返回空数组，前端显示空状态引导。
- 单个快照 JSON 损坏 → 跳过该文件，响应里带 `warnings`，不让一个坏文件拖垮整个列表。
- 手动补跑时该日快照已存在 → 任务返回明确提示，支持可选 `force` 覆盖。
- tushare token 缺失 / 接口失败 → 任务转 `failed` 并记录 error，前端展示，服务不崩。

## 前端页面与交互

单页应用，原生 HTML/JS/CSS，工作台风格（深色、信息密度高）。顶部全局状态栏 + 三个标签页。

### 顶部全局状态栏（常驻）

轮询 `/api/scheduler`，显示调度健康度：

```text
┌────────────────────────────────────────────────────────────┐
│ A股选股操作台   下次运行 06-22 19:00 ┃ 今日 ✓已跑 ┃ [手动补跑] │
└────────────────────────────────────────────────────────────┘
```

### Tab 1：每日选股（主视图）

```text
┌─ 日期 ────┐ ┌─ 概览卡片 ───────────────────────────────────┐
│ ▸06-18 30 │ │ 候选30  均分71.3  板块12  [状态分布条形图]      │
│  06-17 28 │ ├─────────────────────────────────────────────┤
│  06-16 31 │ │ 候选表（可按入场状态/板块前端筛选）             │
│           │ │ 排名 代码 名称 板块 综合 趋势 龙头 情绪 风险 状态│
│  [筛选]   │ │  1  ...                          点击展开详情 →│
└───────────┘ └─────────────────────────────────────────────┘
                          点击某行 ▼
                ┌─ 详情抽屉 ─────────────────────────┐
                │ 入场判断 / 理由 / 风险提示          │
                │ 观察计划 / 风险线 / 失效条件        │
                └───────────────────────────────────┘
```

- 左列日期来自 `/api/dates`，默认选中最新。
- 概览卡片的状态分布/板块分布用快照 `summary`，**轻量 SVG/CSS 条形图**，不引图表库。
- 候选表筛选纯前端（按 `entry_state`、`sector`），不发请求。
- 点击行展开详情抽屉，数据全在已加载的快照里，无需再请求。

### Tab 2：复盘验证

- 列出已有复盘快照（`/api/validations`），选一个看胜率/平均收益 summary + 明细表。
- 顶部「发起复盘」表单：信号日 + horizon → `POST /api/tasks/validate` → 轮询任务 → 完成后刷新列表。

### Tab 3：运行任务

- 「手动补跑」表单：日期 + provider + 参数 → `POST /api/tasks/run`。
- 任务列表显示进行中/历史任务及状态（`pending/running/succeeded/failed`），失败展示 error。
- 轮询 `GET /api/tasks/<id>`，成功后提示并可一键跳到对应日期的选股结果。

### 交互约定

- **轮询节奏**：有进行中任务时每 2s 轮询，无任务时停止；调度状态栏每 30s 刷新。
- **空状态**：无任何快照时，主视图显示引导（「还没有数据，等待今晚自动运行，或点手动补跑」）。
- **无构建步骤**：静态文件由 FastAPI 直接挂载，改完刷新即可，不需要 npm / 打包。

## 测试策略

| 模块 | 测试要点 | 方式 |
|------|---------|------|
| `snapshot.py` | 状态/板块分布与均分计算正确；存→读往返一致；坏 JSON 被跳过并产生 warning | 纯函数 + 临时目录 |
| `runner.py` | 跑选股/复盘后快照文件落地且内容正确 | `FixtureProvider`，确定性 |
| `tasks.py` | 状态流转 `pending→running→succeeded`；任务抛异常→`failed` 且记录 error | 注入假 runner |
| `scheduler.py` | 交易日且过点且未跑→触发；非交易日/已跑→不触发；漏跑→补跑 | 假时钟 + 假 calendar + 假 tasks |
| `calendar.py` | tushare 日历解析；fixture 退化为固定交易日 | mock provider |
| `api.py` | 路由返回结构正确；缺省日期=最新；空目录=空状态；提交任务返回 task_id | FastAPI `TestClient` |
| CLI | `stock-select dashboard` 参数解析（端口/数据目录/host） | 复用现有 CLI 测试风格 |

前端不做自动化测试（第一版），靠手动验证 + 后端 API 测试兜底。

## 依赖与配置

- **新增依赖**：`fastapi` + `uvicorn`，放进 pyproject 新 optional 组 `dashboard`，不污染核心安装。核心选股仍是纯标准库 + PyYAML。

  ```toml
  [project.optional-dependencies]
  dashboard = ["fastapi>=0.110", "uvicorn>=0.29"]
  ```

- **config.yaml 新增 `dashboard:` 段**：调度时间（默认 19:00）、数据目录、端口、provider/参数默认值。给 `AppConfig` 新增 `DashboardConfig` dataclass（沿用现有 frozen dataclass 风格）。

## 交付方式

```bash
# 安装
pip install -e ".[dashboard,tushare]"

# 启动操作台（含调度守护线程）
stock-select dashboard --port 63128 --data-dir outputs

# 浏览器打开 http://127.0.0.1:63128
```

一条命令同时拉起 FastAPI 服务 + 调度守护线程。无需配 cron、无需 npm。

## 安全边界

- 默认只绑 `127.0.0.1`（本地访问），不对外暴露。
- tushare token 仍只走环境变量，绝不写进快照或配置文件。
- 手动补跑/复盘的输入做白名单校验：provider 限定 `fixture`/`tushare`，日期格式校验，防止任意值注入。

## 后续扩展方向（第二版及以后）

- 网页内调整策略参数（权重、过滤阈值）再运行。
- 入场状态随时间变化的轨迹追踪。
- 按板块、入场状态、龙头类型分组的多维复盘。
- 实时进度推送（SSE/WebSocket）替代轮询。
- 更完整的可视化图表、多策略对比。
