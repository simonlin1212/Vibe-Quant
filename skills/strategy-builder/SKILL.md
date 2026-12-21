---
name: strategy-builder
description: 把用户提出的 A 股研究想法匹配到 Vibe-Quant 的 42 条策略，生成可核对的规则并运行一次候选筛选。适用于搭建选股方案、比较候选或用现有模型试算。 Match a Chinese A-share idea to one of 42 strategies, define the rules and run a screen. 중국 A주 투자 아이디어를 42개 전략과 비교하고 선별 규칙을 정해 후보 종목을 찾습니다.
---

**简体中文** · [English](SKILL_en.md) · [한국어](SKILL_ko.md)

按用户的语言选择一版。For English, use SKILL_en.md. 한국어 요청은 SKILL_ko.md를 따르세요.

# 从想法到可运行的筛选

在 Vibe-Quant 仓库根目录读取 [AGENTS.md](../../AGENTS.md)。找不到仓库时，请用户指定已下载的目录。

1. 问清决定结果的条件。区分总市值与流通市值、排名与阈值、收盘形成信号与下次调仓。没有提到的内容标注为“待定”。
2. 用 `python3 -m vibe_quant list` 找最接近的一条，再用 `python3 -m vibe_quant show 1` 查看完整规则。把示例 1 换成目标编号。列出原规则与用户要求不同的地方。未找到合适条目时，写一份新策略草案，不声称已有代码能运行它。
3. 用 `python3 -m vibe_quant demo 1` 展示原规则的排名、留仓和未填名额。以 VQ01 为例，先在样本中筛出流通市值最小的八只，再比较乖离率。调换顺序会改变候选。
4. 需要真实数据时按 [docs/data.md](../../docs/data.md) 从 A-Stock-Data 获取。运行前确认日期、范围和缺失项。报告本次使用的字段和排名依据。

交付一张含股票池、过滤、排序、持仓上限、调仓时点、保留条件的表，再给一条实际运行的命令和对应社区链接。不得把原版历史收益归给用户改写的变体。

## 在 V1.4 里跑历史策略

需要多期验证时，读 [docs/backtest.md](../../docs/backtest.md) 与 [docs/history.md](../../docs/history.md)。把用户的自然语言拆成股票池、过滤条件、排序方向和权重、留仓数量、调仓频率以及成本。先核对所选数据集的日期和可用因子，再导出能被回测命令读取的配置。允许用户先用 `python3 -m vibe_quant ui` 在浏览器里修改参数。用户给了配置文件时，原样保存基线，用 `python3 -m vibe_quant backtest --config local/strategy.json` 执行，返回第一组信号和下一交易日的成交情况。文件只含策略参数时，必须附上 `--data` 指定数据集编号或 CSV 路径。只有用户选择示例时才用 `--data demo`。
