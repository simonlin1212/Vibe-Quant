# 42 条 A 股和 ETF 策略

[使用说明](../README.md)　·　[取数方式](../docs/data.md)　·　[社区完整曲线](https://www.vibe-quant.com/community/)

运行 `python3 -m vibe_quant ui`，在「策略库」按编号、关键词或类别选择策略，再用本机行情或合成示例回测。点下表的名称可以查看具体公式、仓位、分段研究和 Agent 实验。每条策略都能在命令行直接运行，把下面的 1 换成编号。

```bash
python3 -m vibe_quant backtest --strategy 1 --data demo
python3 -m vibe_quant demo 1
```

第一条做多日模拟，第二条只看一次选股排名。两份示例都在本机生成。社区链接打开同一策略的历史研究与讨论，VQ42 的链接是规则出处。

**量价信号　/　小市值　/　红利策略　/　低波与风控　/　低估值　/　多因子组合　/　质量成长　/　ETF 轮动**

表里的“可直取”和“需补字段”只描述**单日筛选**能否直接从 A-Stock-Data 取到所需字段，实际可用性还取决于日期和接口状态。做历史回测时，要按[历史数据说明](../docs/history.md)核对当时的 ST 状态、市值、财报等字段。不能拿今天的快照补过去。

## 量价信号 · 4 条

| 编号 | 策略与代码说明 | 最多持有 | 取数 | 社区 |
|---|---|---:|---|---|
| VQ01 | [小盘均线回归](VQ01.md) | 4 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=53) |
| VQ10 | [低换手冷门股（每月）](VQ10.md) | 6 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=44) |
| VQ28 | [六十日量价背离](VQ28.md) | 10 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=26) |
| VQ36 | [收盘价与换手率背离](VQ36.md) | 30 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=18) |

## 小市值 · 12 条

| 编号 | 策略与代码说明 | 最多持有 | 取数 | 社区 |
|---|---|---:|---|---|
| VQ02 | [月度小市值](VQ02.md) | 10 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=52) |
| VQ04 | [小市值（每月）](VQ04.md) | 6 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=50) |
| VQ09 | [小市值 + 只要盈利（每周）](VQ09.md) | 6 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=45) |
| VQ15 | [高股息池里的小市值](VQ15.md) | 5 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=39) |
| VQ16 | [创业板小市值月轮动](VQ16.md) | 10 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=38) |
| VQ18 | [有现金流的分红小盘股](VQ18.md) | 10 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=36) |
| VQ24 | [每日等权微盘四百股](VQ24.md) | 400 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=30) |
| VQ25 | [极小市值百股月轮动](VQ25.md) | 100 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=29) |
| VQ26 | [小微盘三百股等权组合](VQ26.md) | 300 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=28) |
| VQ30 | [营收与利润双增三成的小盘股](VQ30.md) | 5 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=24) |
| VQ39 | [双增长与净利率五股轮动](VQ39.md) | 5 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=15) |
| VQ40 | [利润跳升与经营现金流](VQ40.md) | 3 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=14) |

## 红利策略 · 5 条

| 编号 | 策略与代码说明 | 最多持有 | 取数 | 社区 |
|---|---|---:|---|---|
| VQ03 | [月频红利低波](VQ03.md) | 15 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=51) |
| VQ07 | [红利 + 低波（每月）](VQ07.md) | 6 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=47) |
| VQ11 | [高股息（每月）](VQ11.md) | 6 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=43) |
| VQ13 | [十股高息组合](VQ13.md) | 10 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=41) |
| VQ19 | [盈利增长与高息五十股](VQ19.md) | 50 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=35) |

## 低波与风控 · 5 条

| 编号 | 策略与代码说明 | 最多持有 | 取数 | 社区 |
|---|---|---:|---|---|
| VQ05 | [低波动（每月）](VQ05.md) | 6 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=49) |
| VQ23 | [红利池中的低波百股](VQ23.md) | 100 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=31) |
| VQ29 | [低波高活跃二十股](VQ29.md) | 20 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=25) |
| VQ34 | [低负债三十股](VQ34.md) | 30 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=20) |
| VQ38 | [换手率稳定八股组合](VQ38.md) | 8 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=16) |

## 低估值 · 7 条

| 编号 | 策略与代码说明 | 最多持有 | 取数 | 社区 |
|---|---|---:|---|---|
| VQ06 | [价值 EP + BP（每月）](VQ06.md) | 6 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=48) |
| VQ12 | [百亿流通市值里的低估值股](VQ12.md) | 10 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=42) |
| VQ14 | [低市盈率与低市净率](VQ14.md) | 20 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=40) |
| VQ22 | [正盈利低市净率组合](VQ22.md) | 20 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=32) |
| VQ31 | [同行低市销率与营收成长](VQ31.md) | 50 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=23) |
| VQ32 | [现金收益率三十股](VQ32.md) | 30 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=22) |
| VQ33 | [全市场低市销率组合](VQ33.md) | 30 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=21) |

## 多因子组合 · 5 条

| 编号 | 策略与代码说明 | 最多持有 | 取数 | 社区 |
|---|---|---:|---|---|
| VQ08 | [小市值 + 低股价（每周）](VQ08.md) | 6 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=46) |
| VQ17 | [小市值与低换手双排名](VQ17.md) | 10 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=37) |
| VQ27 | [主板小盘低价缩量组合](VQ27.md) | 5 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=27) |
| VQ35 | [规模、估值、盈利与波动四因子](VQ35.md) | 20 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=19) |
| VQ37 | [小盘价值与区间反转](VQ37.md) | 30 | 可直取 | [曲线 ↗](https://www.vibe-quant.com/community/?post=17) |

## 质量成长 · 3 条

| 编号 | 策略与代码说明 | 最多持有 | 取数 | 社区 |
|---|---|---:|---|---|
| VQ20 | [微盘盈利增长双排名](VQ20.md) | 10 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=34) |
| VQ21 | [单季营收与利润双增长](VQ21.md) | 10 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=33) |
| VQ41 | [盈利、成长与低杠杆十五股](VQ41.md) | 15 | 需补字段 | [曲线 ↗](https://www.vibe-quant.com/community/?post=13) |

## ETF 轮动 · 1 条

| 编号 | 策略与代码说明 | 最多持有 | 取数 | 出处 |
|---|---|---:|---|---|
| VQ42 | [13 只 ETF 月度动量轮动](VQ42.md) | 3 | 历史日线 | [聚宽原帖 ↗](https://www.joinquant.com/post/47208) |

VQ01 至 VQ41 来自同一批 60 条历史研究，其中 41 条入选。筛选条件包含留出段年化为正，因此留出段不能再次用作独立验证。历史收益不能用于推断未来排名。 VQ42 不在这批研究里，规则来自聚宽公开帖。它没有研究段，13 只 ETF 也是回头挑的，成绩要连同策略卡里的折扣一起看。
