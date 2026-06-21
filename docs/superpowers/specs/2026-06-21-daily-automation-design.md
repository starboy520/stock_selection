# A股每日自动运行与复盘闭环设计

日期：2026-06-21

## 目标

新增一个稳定的盘后自动运行入口，让工具每天晚上 19:00 之后可以自动完成：

- 当日选股。
- 当日结果文件沉淀。
- 到期历史信号复盘。
- 复盘样本文件沉淀。
- 汇总报告更新。

这个能力的核心目标不是“自动推荐买卖”，而是把每天产生的候选和后续表现持续记录下来，形成可验证、可改进的策略样本库。

## 非目标

本阶段暂不做：

- Web dashboard。
- 邮件、微信、飞书等通知。
- 盘中实时监控。
- 自动下单。
- 机器学习预测。
- 新闻情绪深度分析。
- 操作系统级定时任务安装器。

本阶段只提供可被 cron、systemd timer 或手动命令调用的 CLI 入口。

## 产品形态

新增命令：

```bash
stock-select daily --date auto --provider tushare
```

常用参数：

```bash
stock-select daily \
  --date auto \
  --provider tushare \
  --horizons 1,3,5 \
  --top 30 \
  --allow-missing-sector \
  --output-dir outputs
```

`--date auto` 表示使用当前日期，并结合交易日判断决定是否运行。当日不是交易日时，命令应正常退出并输出跳过原因。

## 输出目录

默认输出到 `outputs/`，该目录已被 `.gitignore` 忽略，不进入代码仓库。

建议结构：

```text
outputs/
  daily/
    2026-06-18-selection.json
    2026-06-18-selection.md
  signals/
    2026-06-17-h1.json
    2026-06-15-h3.json
    2026-06-11-h5.json
  reports/
    validation-summary.md
```

### 当日选股文件

`daily/YYYY-MM-DD-selection.json` 保存结构化候选结果，供后续自动复盘读取。

`daily/YYYY-MM-DD-selection.md` 保存人工可读报告，方便每天晚上直接查看。

### 复盘样本文件

`signals/YYYY-MM-DD-hN.json` 保存某个信号日、某个 horizon 的验证样本。

如果文件已经存在，默认跳过，避免重复覆盖历史样本。后续可以增加 `--force` 重新生成。

### 汇总报告

`reports/validation-summary.md` 聚合 `signals/` 下所有样本，输出当前策略表现：

- 总样本数。
- 宽松成功率。
- 目标成功率。
- 平均收益。
- 按入场状态分组。
- 按龙头类型分组。
- 按板块分组。
- 按 horizon 分组。

## 交易日判断

优先通过 provider 判断交易日。

第一版实现策略：

- `tushare` provider 可使用交易日历能力判断目标日期是否开市。
- `fixture` provider 在测试里提供确定性交易日。
- 如果 provider 暂时不支持交易日历，`daily` 命令退化为工作日判断，并在诊断信息中提示“交易日历不可用”。

当 `--date auto` 落在周末或休市日：

- 不运行当日选股。
- 不写入当日选股文件。
- 可以继续尝试补齐已经到期但尚未生成的历史复盘样本，前提是有足够行情数据。

## Daily 流程

`stock-select daily` 内部按顺序执行：

1. 解析目标日期。
2. 判断目标日期是否交易日。
3. 如果是交易日，运行当日 `run` 选股逻辑。
4. 写入 JSON 和 Markdown 当日报告。
5. 扫描 `outputs/daily/` 中已有的历史选股文件。
6. 对每个 horizon 计算到期信号日。
7. 对尚未存在的 `signals/YYYY-MM-DD-hN.json` 运行复盘。
8. 聚合 `signals/` 更新 `validation-summary.md`。
9. 输出本次执行摘要。

执行摘要示例：

```text
每日任务：2026-06-18
当日选股：已生成 outputs/daily/2026-06-18-selection.md
复盘样本：新增 2 个，跳过 4 个
汇总报告：已更新 outputs/reports/validation-summary.md
```

## 复盘日期逻辑

每天运行时，不只复盘固定自然日前的信号，而是以交易日为准。

例如 horizon 为 5：

- 找到目标日期之前第 5 个交易日作为信号日。
- 如果该信号日存在当日选股文件，生成 `signals/<signal-date>-h5.json`。
- 如果该信号日没有选股文件，跳过并记录原因。

这样可以避免周末、节假日导致复盘错位。

## 复用现有模块

本设计复用现有能力：

- `run_selection()` 生成候选股票。
- `render_json()` 生成结构化候选结果。
- `render_table()` 或新增 Markdown renderer 生成当日报告。
- `validate_selection()` 生成复盘报告。
- `build_signal_samples()` 保存复盘样本。

新增模块建议：

```text
stock_selection/daily.py
stock_selection/summary.py
```

`daily.py` 负责每日任务编排。

`summary.py` 负责读取 `signals/` JSON 并生成汇总统计，避免把聚合逻辑塞进 CLI。

## CLI 参数

`daily` 命令建议支持：

- `--date`：`auto` 或 `YYYY-MM-DD`。
- `--provider`：默认 `tushare`；`fixture` 仅用于本地测试和演示。
- `--horizons`：逗号分隔，默认 `1,3,5`。
- `--top`：候选数量，默认沿用配置。
- `--target-return`：目标成功率阈值，默认 `0.03`。
- `--output-dir`：默认 `outputs`。
- `--cache-dir`：沿用真实数据缓存目录。
- `--allow-missing-sector`：沿用现有选项。
- `--sentiment`：沿用现有选项。
- `--force`：重新生成已有 daily 和 signal 文件。

## 错误处理

自动任务必须尽量“可恢复”：

- 单只股票数据缺失，不应导致整个 daily 失败。
- 某个历史信号日无法复盘，记录跳过原因并继续处理其他 horizon。
- Tushare token 缺失或 provider 初始化失败，命令返回非 0，并打印清晰错误。
- 输出目录不可写，命令返回非 0。
- 汇总报告读取到坏 JSON，跳过该文件并在报告中列出异常文件。

## 测试策略

第一版使用 fixture provider 做确定性测试。

需要覆盖：

- `daily --date 2026-06-18 --provider fixture` 能生成 daily JSON 和 Markdown。
- 已存在输出文件时默认跳过。
- `--force` 可以覆盖已有文件。
- `--horizons 1,3,5` 能生成到期复盘样本。
- 非交易日可以跳过当日选股。
- 汇总报告能正确聚合宽松成功率、目标成功率、平均收益和分组统计。
- provider 报错时 CLI 无 traceback。

## 后续扩展

稳定后再考虑：

- cron/systemd timer 安装脚本。
- 邮件或 IM 通知。
- Markdown 报告增强。
- 历史参数对比报告。
- 新闻情绪接入后，把“新闻事件标签”加入复盘样本。
- 科创板支持后，把 board 也加入分组统计。
