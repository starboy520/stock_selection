# A股盘后选股工具

第一版是一个盘后运行的 Python CLI，用于生成“值得进一步研究”的候选股票池。

它不输出直接买入、卖出、目标价或自动交易指令。第一版关注：

- 板块强度
- 个股趋势
- 板块龙头因素
- 关键词新闻情绪
- 风险过滤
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
```

默认示例使用确定性的 `fixture` provider，便于本地验证和测试。

## 真实数据源

第一版真实行情接入使用 AkShare，作为可选依赖安装：

```bash
python3 -m pip install -e ".[akshare]"
stock-select run --date 2026-06-18 --provider akshare --output table
```

`akshare` provider 目前提供股票列表、日线、东方财富行业板块成员和板块历史涨跌幅。新闻情绪仍是可插拔模块，真实新闻源后续可以继续接入。
