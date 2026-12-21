# 常用入口

| 要完成的事 | 直接入口 |
|---|---|
| 启动本地系统 | `python3 -m vibe_quant ui` · [本地接口](api.md) |
| 复算社区策略 | `python3 -m vibe_quant backtest --strategy 1 --data demo` · [VQ01 与社区原帖](../strategies/VQ01.md) |
| 复现调仓频率实验 | [月调仓](../examples/vq03-monthly.json) · [周调仓](../examples/vq03-weekly.json) |
| 比较周几选股、资金怎么分 | [两组对照实验](lab.md) · [配置项取值](backtest.md) |
| 请求公开历史数据 | `python3 -m vibe_quant data fetch --codes 000001,600519 --count 360` · [价量组合](../examples/price-volume.json) |
| 清洗日线、核对回测 | [历史数据](history.md) · [回测口径](backtest.md) |
| 找一条可以复算的策略 | [按八类查找 42 条策略](../strategies/README.md) |
| 查策略实现和规则参数 | [选股代码](../vibe_quant/rules.py) · [策略设定](../vibe_quant/catalog.json) |
| 确认数据字段在哪里取 | [本仓库的取数方式](data.md) · [A-Stock-Data 公开说明](https://github.com/simonlin1212/a-stock-data/blob/v3.11.1/SKILL.md) |
| 看每个变量的单位和公式 | [字段字典](factors.md) |
| 让 Agent 复核今天的量能 | [四天成交量](../skills/daily-review/SKILL.md) · [交互复盘](https://www.vibe-quant.com/agents/) |
| 练习记录一次模拟交易 | [社区入门](https://www.vibe-quant.com/learn/) |
| 带着复算结果讨论 | [策略社区](https://www.vibe-quant.com/community/) |
| 参与项目 | [官网](https://www.vibe-quant.com/) · [贡献指南](../CONTRIBUTING.md) |

只有 A-Stock-Data 是这个仓库的市场数据入口。在线演示、策略曲线和社区讨论用于理解问题，不能当成原始行情文件。
