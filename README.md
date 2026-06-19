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
python3 -m pip install -e ".[dev]"
pytest -v
stock-select run --date 2026-06-18 --provider fixture --output table
stock-select run --date 2026-06-18 --provider fixture --output json
stock-select run --date 2026-06-18 --provider fixture --output csv
stock-select run --date 2026-06-18 --provider fixture --output table --top 1
stock-select run --date 2026-06-18 --provider fixture --output table --sentiment off
```

The first implementation uses the deterministic `fixture` provider. Real market-data providers are not implemented yet; they can be added behind the provider interface without changing the scoring pipeline.
