# 每日自动选股部署文档

本文档用于把 A 股盘后选股工具部署成每天自动运行。部署完成后，你主要查看 `outputs/` 目录里的每日候选和复盘汇总即可。

## 目标

每天 19:00 以后自动执行：

- 生成当天选股结果。
- 保存当天 Markdown 和 JSON 文件。
- 自动补齐到期的 1/3/5 日复盘样本。
- 更新策略复盘汇总报告。

工具不会自动下单，也不会输出直接买卖指令。

## 前置条件

进入项目目录：

```bash
cd /home/qichengjie/workspace/stock_selection
```

确认 Python 可用：

```bash
python3 --version
```

安装依赖：

```bash
python3 -m pip install -e ".[tushare]"
```

如果当前机器是受管 Python 环境，安装时报 `externally-managed-environment`，可以使用：

```bash
PIP_BREAK_SYSTEM_PACKAGES=1 python3 -m pip install -e ".[tushare]"
```

## 配置 Tushare Token

不要把 token 写进代码或提交到 git。

推荐写入当前用户的独立环境文件，方便 cron 加载：

```bash
cat > ~/.stock_selection_env <<'EOF'
export TUSHARE_TOKEN="你的 tushare token"
EOF

chmod 600 ~/.stock_selection_env
. ~/.stock_selection_env
```

验证环境变量存在：

```bash
test -n "$TUSHARE_TOKEN" && echo "TUSHARE_TOKEN 已配置"
```

## 手动试跑

先用一个较小股票数量试跑，确认 Tushare 能连通、缓存能写入、输出目录正常：

```bash
python3 -m stock_selection.cli daily \
  --date auto \
  --provider tushare \
  --horizons 1,3,5 \
  --top 30 \
  --max-stocks 100 \
  --allow-missing-sector \
  --output-dir outputs
```

确认试跑没有报错后，再去掉 `--max-stocks 100` 跑完整股票池：

```bash
python3 -m stock_selection.cli daily \
  --date auto \
  --provider tushare \
  --horizons 1,3,5 \
  --top 30 \
  --allow-missing-sector \
  --output-dir outputs
```

如果当天不是交易日，命令会跳过当天选股，但仍会尝试补齐已到期的历史复盘样本。

## 输出文件怎么看

运行后主要看这几个位置：

```text
outputs/
  daily/
    YYYY-MM-DD-selection.md
    YYYY-MM-DD-selection.json
  signals/
    YYYY-MM-DD-h1.json
    YYYY-MM-DD-h3.json
    YYYY-MM-DD-h5.json
  reports/
    validation-summary.md
  daily.log
```

日常优先看：

```bash
less outputs/daily/$(date +%F)-selection.md
```

如果当天不开盘或文件不存在，可以看最近一份：

```bash
ls -t outputs/daily/*-selection.md | head -1
```

查看策略复盘汇总：

```bash
less outputs/reports/validation-summary.md
```

## 配置每天 19:00 自动运行

创建 `outputs` 目录，避免 cron 第一次写日志时目录不存在：

```bash
mkdir -p outputs
```

打开当前用户的 crontab：

```bash
crontab -e
```

加入下面这一行：

```cron
0 19 * * 1-5 cd /home/qichengjie/workspace/stock_selection && . "$HOME/.stock_selection_env" && /usr/bin/python3 -m stock_selection.cli daily --date auto --provider tushare --horizons 1,3,5 --top 30 --allow-missing-sector --output-dir outputs >> outputs/daily.log 2>&1
```

如果你以后想临时限制首次运行规模，可以先把 cron 里的命令改成带 `--max-stocks 100`，确认稳定后再去掉。

保存后查看 crontab 是否生效：

```bash
crontab -l
```

## 手动触发一次正式任务

部署后可以不等晚上 19:00，手动触发一次：

```bash
cd /home/qichengjie/workspace/stock_selection
python3 -m stock_selection.cli daily \
  --date auto \
  --provider tushare \
  --horizons 1,3,5 \
  --top 30 \
  --allow-missing-sector \
  --output-dir outputs
```

然后检查：

```bash
find outputs -maxdepth 3 -type f | sort | tail -30
test -f outputs/daily.log && tail -100 outputs/daily.log
```

## 常见问题

### 1. 提示 Tushare token 缺失

现象：

```text
Tushare provider requires token
```

处理：

```bash
echo "$TUSHARE_TOKEN"
. ~/.stock_selection_env
```

如果手动运行正常但 cron 不正常，确认 crontab 里包含 `. "$HOME/.stock_selection_env"`。

### 2. 没有生成当天选股文件

先确认当天是否交易日。周末或节假日会跳过当天选股。

查看日志：

```bash
tail -100 outputs/daily.log
```

如果看到：

```text
当日选股：跳过，非交易日
```

说明行为正常。

### 3. 复盘样本没有新增

复盘需要历史 daily 文件存在。例如要生成 `h1` 复盘，必须已经有前一个交易日的：

```text
outputs/daily/YYYY-MM-DD-selection.json
```

刚部署的前几天，复盘样本少是正常的。连续运行几天后，`signals/` 会逐步增长。

### 4. 首次完整运行很慢

首次运行会拉取并缓存 Tushare 数据，慢一些是正常的。后续相同日期区间会复用：

```text
.cache/stock_selection/tushare/
```

### 5. 想重新生成某天结果

使用 `--force`：

```bash
python3 -m stock_selection.cli daily \
  --date 2026-06-18 \
  --provider tushare \
  --horizons 1,3,5 \
  --top 30 \
  --allow-missing-sector \
  --output-dir outputs \
  --force
```

## 每天使用流程

每天晚上自动任务跑完后，看两类文件：

1. 当日候选：

```bash
ls -t outputs/daily/*-selection.md | head -1
```

2. 策略表现：

```bash
less outputs/reports/validation-summary.md
```

建议先连续跑 2 到 4 周，重点观察：

- 哪些入场状态成功率高。
- 龙头和准龙头是否明显优于跟随股。
- 哪些板块样本表现稳定。
- 哪些风险标签明显拖累结果。

这些数据会决定后续是否收紧过滤条件、调整打分权重，或者接入新闻情绪模块。
