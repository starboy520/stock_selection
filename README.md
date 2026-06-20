# A股盘后选股工具

第一版是一个盘后运行的 Python CLI，用于生成“值得进一步研究”的候选股票池。

它不输出直接买入、卖出、目标价或自动交易指令。第一版关注：

- 板块强度
- 个股趋势
- 板块龙头因素
- 关键词新闻情绪
- 风险过滤
- 入场状态标签
- 观察计划和候选失效条件

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e ".[dev]"
pytest -v
stock-select run --date 2026-06-18 --provider fixture --output table
```

如果当前机器没有安装 `python3-venv`，可以先使用受管 Python 的本地开发安装方式：

```bash
PIP_BREAK_SYSTEM_PACKAGES=1 python3 -m pip install -e ".[dev]"
pytest -v
stock-select run --date 2026-06-18 --provider fixture --output table
```

常用输出格式：

```bash
stock-select run --date 2026-06-18 --provider fixture --output json
stock-select run --date 2026-06-18 --provider fixture --output csv
stock-select run --date 2026-06-18 --provider fixture --output table --top 1
stock-select run --date 2026-06-18 --provider fixture --output table --sentiment off
stock-select run --date 2026-06-18 --provider fixture --output csv --output-file outputs/2026-06-18.csv
```

默认示例使用确定性的 `fixture` provider，便于本地验证和测试。

## 真实数据源

真实行情主线使用 Tushare，作为可选依赖安装。Token 不写入代码，运行前通过环境变量提供：

```bash
python3 -m pip install -e ".[tushare]"
export TUSHARE_TOKEN="你的 tushare token"
stock-select run --date 2026-06-18 --provider tushare --output table --max-stocks 100 --allow-missing-sector --diagnostics
```

`tushare` provider 目前提供股票列表、日线、概念成分映射，并用成分股日线聚合计算板块/题材收益。它还会读取每日指标、涨跌停、个股资金流、龙虎榜和同花顺热榜，作为“情绪分/市场确认”证据。它会默认把原始接口结果缓存到 `.cache/stock_selection/tushare`，避免重复请求。可以用 `--cache-dir` 指定缓存目录：

```bash
stock-select run --date 2026-06-18 --provider tushare --cache-dir .cache/stock_selection/tushare --max-stocks 100 --allow-missing-sector --diagnostics
```

日线会按交易日持久化缓存，例如 `daily_trade_20260618.json`。首次运行需要回填最近一段交易日缓存，会慢一些；相同日期区间第二次运行会直接复用本地缓存。

`--max-stocks` 用于首次小规模冒烟试跑；确认数据源稳定后可以去掉，让工具扫描完整股票池。`--allow-missing-sector` 用于概念/行业数据暂时不可用时，先按真实 K 线做趋势候选降级输出。`--diagnostics` 会输出数据质量摘要，包括股票数量、K 线请求数、板块数量、板块成员映射数量和板块收益数量。新闻情绪仍是可插拔模块，真实新闻源后续可以继续接入。

输出里的“形态风险分”只代表短线形态是否触发过热、异常放量、明显回撤等扣分项，不代表股票整体安全。

输出里的“入场状态”不是交易指令，只是把候选股当前形态分成 `突破延续观察`、`强势横盘观察`、`等待5日线回踩`、`等待10日线回踩`、`高位加速风险`、`高位风险`、`可观察`、`不建议介入`，帮助区分“很强”和“位置舒服”。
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
## 复盘验证

可以用 `validate` 命令验证某个信号日候选股在后续 N 根可用 K 线后的表现：

```bash
stock-select validate --signal-date 2026-06-17 --end-date 2026-06-18 --provider fixture --horizon 1 --top 5
```

真实数据示例：

```bash
stock-select validate --signal-date 2026-06-18 --end-date 2026-06-25 --provider tushare --horizon 5 --allow-missing-sector --top 30
```

如果不传 `--end-date`，工具会默认使用“信号日 + horizon 自然日”作为截止日。A 股遇到周末或休市时，建议显式传入真实交易截止日。
