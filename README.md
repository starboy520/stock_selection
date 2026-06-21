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

如果不想安装 console script，也可以直接用 Python 模块方式运行：

```bash
python3 -m stock_selection.cli run --date 2026-06-18 --provider fixture --output table
```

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

复盘输出包含两类成功率：

- `宽松成功率`：信号日后第 N 根 K 线收盘价高于信号日收盘价。
- `目标成功率`：信号日后 N 根 K 线窗口内，盘中最高涨幅达到 `--target-return`，默认 3%。

可以按入场状态、龙头类型、板块做分组统计，并把每次复盘样本保存成 JSON，后续用于累计样本和计算策略成功率：

```bash
stock-select validate \
  --signal-date 2026-06-18 \
  --end-date 2026-06-25 \
  --provider tushare \
  --horizon 5 \
  --allow-missing-sector \
  --top 30 \
  --group-by entry_state,leader_type,sector \
  --sample-file outputs/signals/2026-06-18-h5.json
```

## 每日自动运行

`daily` 命令用于每天盘后自动完成当日选股、到期复盘样本补齐和汇总报告更新。它默认使用 `tushare` 数据源：

完整部署步骤见 [每日自动选股部署文档](docs/daily_automation_deployment.md)。

```bash
python3 -m stock_selection.cli daily \
  --date auto \
  --provider tushare \
  --horizons 1,3,5 \
  --top 30 \
  --allow-missing-sector \
  --output-dir outputs
```

本地演示或测试可以改用 `fixture`：

```bash
python3 -m stock_selection.cli daily --date 2026-06-18 --provider fixture --output-dir /tmp/stock-selection-daily --horizons 1 --top 2
```

定时任务可以放到每天 19:00 之后运行，例如 cron：

```cron
0 19 * * 1-5 cd /home/qichengjie/workspace/stock_selection && /usr/bin/python3 -m stock_selection.cli daily --date auto --provider tushare --horizons 1,3,5 --top 30 --allow-missing-sector --output-dir outputs >> outputs/daily.log 2>&1
```
