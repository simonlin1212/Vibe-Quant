# 视频配套实验

按题目找到代码、示例数字和复算步骤。所有命令都在 Vibe-Quant 仓库根目录运行。这里提供实验材料，不代表视频已经发布。

## 01　为什么排名第五的股票留下了

[小盘均线回归](../strategies/VQ01.md)　·　[逐步复算](../docs/start.md)　·　[历史曲线](https://www.vibe-quant.com/community/?post=53)

> 读 AGENTS.md，用 VQ01 合成样本对比空仓与原持有 990005 两种情况。只改变原持仓，列出两次的四个名额、保留规则，以及被挤出的那一只。

观察重点是第 4 名和第 5 名的交换。策略把“可继续持有”和“新建仓”设成了两个不同的排名条件。

## 02　同样的四个净值，最大回撤从 25% 变成 10%

[净值路径实验](../docs/lab.md)　·　[交互曲线](https://www.vibe-quant.com/strategies/peak-to-trough/)

> 依次运行 metrics 1,1.2,0.9,1.1 和 metrics 1,0.9,1.2,1.1，保留数字的原始顺序。用表格标出每次最大回撤的峰、谷和发生顺序，解释为什么终点相同也可能有不同风险。

## 03　60 条策略为什么只展示 41 条

[策略目录](../strategies/README.md)　·　[回测解读](../skills/backtest-analysis/SKILL.md)　·　[社区筛选](https://www.vibe-quant.com/community/?small=1#feed-tools)

> 查阅 VQ01、VQ02、VQ03 的研究、验证和留出三段。分别核对最大回撤、和基准的差别、小账户检验结果。哪几项证据不能从“年化大于零”推出？为什么留出段还需要新的独立样本替代？

本批展示条件是三段年化均为正。其余 19 条没有收入本仓库，不能把它们都当成亏损策略。

## 04　同一策略，周调仓和月调仓差多少

运行 `python3 -m vibe_quant ui`，打开[本地工作台](../README.md)。在「策略搭建」分别载入 [VQ03 月频](../examples/vq03-monthly.json) 和 [VQ03 周频](../examples/vq03-weekly.json)，各运行一次并保存报告。也可以在命令行直接复算。

```bash
python3 -m vibe_quant backtest --config examples/vq03-monthly.json
python3 -m vibe_quant backtest --config examples/vq03-weekly.json
```

在内置样本中，先数调仓日，再数实际交易笔数。把两个数字和费用放在一起，最后看[同一策略的社区讨论](https://www.vibe-quant.com/community/?post=51)。本机使用合成样本，社区研究的行情与区间不同。

> 读 AGENTS.md，检查两份配置是否只改变了频率。用同一个数据集复算，按交易日期找出第一次出现持仓差异的原因。比较累计收益、回撤、费用与未成交次数。写明用的是合成样本，不能据此推断未来收益。
