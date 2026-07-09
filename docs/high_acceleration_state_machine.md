# 高位加速票状态机算法设计

本文档用于设计“已经高位加速的票，哪些仍然值得继续观察”的判断逻辑。

核心思想：高位加速不是单日信号，而是一段连续过程。不能只看某一天是否涨得强，而要跟踪后续几天是否出现分歧、分歧是否健康、分歧后是否有承接。

本文只讨论算法设计，不输出直接买卖建议。

## 目标

解决当前系统里的一个问题：

```text
高位加速风险
```

这个标签现在偏保守。现实中，有些高位加速票是主线龙头，后续仍可能继续走强；有些则是末端冲刺，后面容易回落。

因此需要进一步拆分：

```text
高位加速风险
  -> 高位加速等待分歧
  -> 健康分歧
  -> 承接确认
  -> 强势延续

或：

高位加速风险
  -> 危险分歧
  -> 失败退出
```

最终系统输出的不是“买入”，而是：

- 当前状态。
- 观察条件。
- 关键支撑位。
- 失效条件。
- 复盘标签。

## 状态定义

建议新增状态字段：

```text
waiting_divergence       等待分歧
extended_without_divergence 无分歧继续加速
healthy_divergence       健康分歧
dangerous_divergence     危险分歧
support_confirmed        承接确认
trend_extended           强势延续
failed                   失败退出
expired                  观察过期
```

可以映射成中文：

```text
等待分歧
无分歧延续
健康分歧
危险分歧
承接确认
强势延续
失败退出
观察过期
```

## 状态流转图

```mermaid
stateDiagram-v2
    [*] --> waiting_divergence: 当日触发高位加速
    waiting_divergence --> healthy_divergence: 出现健康分歧
    waiting_divergence --> dangerous_divergence: 出现危险分歧
    waiting_divergence --> extended_without_divergence: 连续上涨但无分歧
    waiting_divergence --> expired: 超过观察天数

    extended_without_divergence --> healthy_divergence: 后续出现健康分歧
    extended_without_divergence --> dangerous_divergence: 后续出现危险分歧
    extended_without_divergence --> failed: 高位直接破位

    healthy_divergence --> support_confirmed: 承接确认
    healthy_divergence --> failed: 分歧后破位
    healthy_divergence --> expired: 超过确认窗口

    support_confirmed --> trend_extended: 继续突破或保持强势
    support_confirmed --> failed: 承接后失守关键位

    dangerous_divergence --> failed: 默认退出观察
```

## 状态文件

每日任务运行后，维护一个本地状态文件：

```text
outputs/state/high_acceleration_watchlist.json
```

建议结构：

```json
{
  "updated_at": "2026-06-22",
  "items": [
    {
      "symbol": "600549",
      "name": "厦门钨业",
      "sector": "小金属",
      "start_date": "2026-06-22",
      "last_update": "2026-06-22",
      "state": "waiting_divergence",
      "days_in_state": 1,
      "days_since_start": 1,
      "anchor_high": 94.5,
      "anchor_low": 88.88,
      "anchor_mid": 91.69,
      "anchor_close": 93.44,
      "ma5": 82.3,
      "ma10": 76.1,
      "sector": "小金属",
      "leader_type": "龙头",
      "entry_state": "高位加速风险",
      "quality_score": 76,
      "support_level": 91.69,
      "hard_stop_level": 88.88,
      "notes": [
        "高位加速触发",
        "板块小金属前排",
        "龙头",
        "收盘接近日高"
      ]
    }
  ]
}
```

## 初始入池条件

候选股进入高位加速观察池，需要满足：

```text
entry_state == 高位加速风险
```

同时建议至少满足以下任意两个条件：

- 龙头或准龙头。
- 所属板块近 5 日强度靠前。
- 个股综合分进入当日 Top 30。
- 收盘接近近日高点。
- 当日有资金/龙虎榜/热榜等市场确认信号。

不建议把所有高位加速都放进观察池。跟随股、板块弱、资金不确认的高位加速，优先只保留在普通候选结果里，不进入状态机。

## 锚点定义

触发高位加速当天，记录一组锚点。

```text
anchor_high  = 触发日最高价
anchor_low   = 触发日最低价
anchor_mid   = (触发日开盘价 + 触发日收盘价) / 2
anchor_close = 触发日收盘价
ma5          = 触发日 5 日均线
ma10         = 触发日 10 日均线
```

其中：

- `anchor_mid` 用来判断分歧回落是否还能接住。
- `ma5` 是短线强势支撑。
- `anchor_low` 是硬失效位。

如果以后要更精细，可以把 `anchor_mid` 改成“加速阳线实体中位”：

```text
body_mid = (open + close) / 2
```

阳线时更有意义。

## 分歧判断

分歧不是简单下跌，而是强势票从一致上涨进入换手检验。

分歧指标建议使用：

```text
upper_shadow_pct = (high - close) / prev_close
intraday_range_pct = (high - low) / prev_close
close_position = (close - low) / (high - low)
volume_ratio = volume / avg_volume_5
close_change_pct = close / prev_close - 1
distance_to_ma5 = close / ma5 - 1
```

### 无明显分歧

满足以下大多数情况：

- 日内振幅不大。
- 上影线不长。
- 成交量没有明显异常放大。
- 收盘仍在高位。
- 没有靠近关键支撑。

状态保持：

```text
waiting_divergence
```

如果连续上涨但没有分歧，转入：

```text
extended_without_divergence
```

### 健康分歧

健康分歧代表有卖压，但承接还在。

建议规则：

```text
intraday_range_pct >= 0.05
close_position >= 0.50
close >= ma5
close >= anchor_mid
sector_still_strong == true
```

可选加分：

- 成交量放大但不极端。
- 收盘仍为红盘。
- 龙头地位没有丢。
- 板块内仍有多个成员上涨。

健康分歧例子：

```text
高开冲高 9%，盘中回落，但收盘仍涨 5%，收在全天中上部；
量能放大，板块仍强，未跌破 5 日线。
```

状态转为：

```text
healthy_divergence
```

### 危险分歧

危险分歧代表高位筹码明显松动。

建议规则满足任意两个即触发：

```text
upper_shadow_pct >= 0.04
close_position < 0.40
volume_ratio >= 2.5 and close_change_pct <= 0.02
close < ma5
close < anchor_mid
sector_still_strong == false
```

强制危险条件：

```text
close < anchor_low
```

危险分歧例子：

```text
高开冲 9%，收盘只涨 1%，成交量爆掉，收盘靠近日低；
或者直接跌破 5 日线和加速阳线中位。
```

状态转为：

```text
dangerous_divergence
```

通常下一步直接进入：

```text
failed
```

## 承接确认

健康分歧之后，还不能立刻认为机会成立，需要看后续承接。

承接确认建议观察 1 到 3 个交易日。

满足以下任意两项：

```text
close >= ma5
close >= divergence_day_mid
low >= anchor_mid
close > previous_close
volume <= divergence_day_volume
breaks_above_divergence_high
sector_still_strong == true
```

更强的确认：

```text
breaks_above_divergence_high
and volume > avg_volume_5
and close_position >= 0.60
```

状态转为：

```text
support_confirmed
```

中文输出：

```text
高位分歧后承接确认
```

## 失败退出

以下情况转为失败：

```text
close < anchor_low
close < ma5 for 2 consecutive days
sector_rank falls out of top threshold
leader_type drops from 龙头/准龙头 to 跟随股
dangerous_divergence triggered
days_since_start > max_watch_days
```

建议第一版：

```text
max_watch_days = 5
```

也就是高位加速后，如果 5 个交易日内没有出现健康分歧和承接确认，就不再重点跟踪。

## 高位加速质量分

状态机之外，还可以给每只高位加速票一个质量分，便于排序。

建议满分 100。

加分项：

```text
龙头 +15
准龙头 +10
板块前排 +15
收盘接近日高 +10
主力资金净流入 +10
龙虎榜/热榜确认 +5
同板块多个成员跟涨 +10
站上 5 日线 +10
站上 10 日线 +5
```

扣分项：

```text
距离 5 日线 > 8%  -8
距离 5 日线 > 15% -15
近 10 日涨幅 > 30% -10
长上影 -10
爆量滞涨 -15
板块退潮 -20
主力资金净流出 -5
```

分档：

```text
80-100 高质量高位加速
60-79  可观察但需等分歧
40-59  风险偏高
0-39   不建议继续跟踪
```

## 每日更新流程

每天 `daily` 跑完后，增加一个状态更新步骤：

```text
1. 读取 outputs/state/high_acceleration_watchlist.json
2. 读取当天 outputs/daily/YYYY-MM-DD-selection.json
3. 找出新的高位加速候选
4. 对新候选创建 waiting_divergence 状态
5. 对已有候选拉取当天 K 线
6. 判断分歧状态
7. 判断承接确认
8. 判断失败退出
9. 写回 state JSON
10. 生成 Markdown 报告
```

报告文件：

```text
outputs/reports/high-acceleration-watchlist.md
```

## Markdown 报告建议

报告按状态分组：

```text
# 高位加速观察池

## 承接确认
- 600549 厦门钨业：高位分歧后收回 5 日线，板块仍强

## 健康分歧
- 000657 中钨高新：放量震荡但收盘在实体中位上方

## 等待分歧
- 300475 香农芯创：继续加速，距离 5 日线偏远

## 失败退出
- xxxx：跌破 5 日线且板块退潮
```

每只股票展示：

```text
代码 / 名称 / 板块 / 龙头类型
当前状态
质量分
触发日期
关键位：5 日线、锚点中位、锚点低点
今日判断
下一步观察条件
失效条件
```

## 复盘验证设计

为了判断这个状态机有没有用，需要把状态变化也保存成样本。

新增样本：

```text
outputs/state_samples/high_acceleration/YYYY-MM-DD.json
```

每条样本记录：

```json
{
  "symbol": "600549",
  "name": "厦门钨业",
  "event_date": "2026-06-22",
  "state": "healthy_divergence",
  "quality_score": 78,
  "sector": "小金属",
  "leader_type": "龙头",
  "forward_return_1": 0.03,
  "forward_return_3": 0.08,
  "max_forward_return_3": 0.12,
  "target_success_3": true
}
```

重点统计：

- `waiting_divergence` 后 1/3/5 日收益。
- `healthy_divergence` 后 1/3/5 日收益。
- `support_confirmed` 后 1/3/5 日收益。
- `dangerous_divergence` 后是否明显走弱。
- 龙头和准龙头的状态成功率差异。
- 板块强弱对状态成功率的影响。

## 第一版实现建议

第一版不要做得太复杂，先做可解释规则。

建议范围：

```text
输入：
  - daily selection JSON
  - provider 日线 K 线
  - sector / leader / entry_state 字段

输出：
  - high_acceleration_watchlist.json
  - high-acceleration-watchlist.md
```

第一版状态：

```text
waiting_divergence
healthy_divergence
dangerous_divergence
support_confirmed
failed
expired
```

第一版暂不做：

- 分时数据。
- 涨停炸板精确判断。
- 盘口委托。
- LLM 新闻情绪。
- 机器学习模型。

## 示例：2026-06-22 候选

当天系统选出的高位加速票包括：

```text
600549 厦门钨业   小金属   龙头   高位加速风险
000657 中钨高新   小金属   龙头   高位加速风险
300475 香农芯创   元器件   龙头   高位加速风险
300179 四方达     矿物制品 龙头   高位加速风险
603986 兆易创新   半导体   龙头   高位加速风险
600584 长电科技   半导体   龙头   高位加速风险
301071 力量钻石   矿物制品 龙头   高位加速风险
600206 有研新材   半导体   龙头   高位加速风险
```

这些票不应该简单删除，也不应该直接视为机会。

它们应该进入：

```text
waiting_divergence
```

下一步观察：

```text
1. 是否出现分歧。
2. 分歧时是否跌破 5 日线。
3. 是否跌破加速阳线实体中位。
4. 板块是否仍在前排。
5. 分歧后 1 到 3 日是否重新转强。
```

## 结论

高位加速票的判断必须是有状态的。

单日只能识别：

```text
它已经高位加速
```

不能可靠判断：

```text
它还能不能继续
```

真正有价值的是后续状态变化：

```text
高位加速 -> 健康分歧 -> 承接确认
```

这条链路如果被复盘证明有效，才值得作为后续策略准确度优化的重点。
