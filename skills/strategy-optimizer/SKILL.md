---
name: strategy-optimizer
description: 比较策略不同参数或持仓设置，生成控制变量的量化实验。适用于分析阈值、候选稳定度、留仓变化和参数敏感性。 Compare parameter settings, retention and candidate stability with a controlled experiment. 한 가지 조건만 바꾸는 실험으로 매개변수 민감도, 기존 보유 종목의 유지 여부와 후보군의 안정성을 비교합니다.
---

**简体中文** · [English](SKILL_en.md) · [한국어](SKILL_ko.md)

按用户的语言选择一版。For English, use SKILL_en.md. 한국어 요청은 SKILL_ko.md를 따르세요.

# 每次只改一个条件

在 Vibe-Quant 根目录读 [AGENTS.md](../../AGENTS.md)。先写出原假设、唯一变更和事先约定的判断标准。将实验与基线分开保存，不改公共规则文件。

1. 用 `python3 -m vibe_quant demo 1 --rows` 生成固定的合成样本，或读取一份来源、单位和时点已核对的 A-Stock-Data 输入。将样本保存为 `local/case.json`，保留排序规则，不重复拉取随时间变化的快照。
2. 可先验证留仓条件。基线没有旧持仓，对照组指定一只位于第 5 至 8 位的旧持仓。以 `python3 -m vibe_quant run 1 --input local/case.json` 运行基线，对照命令加 `--held` 和实际样本代码。没有合适样本时报告本次无法区分两个情形。
3. 对比入选名单、交集、退出与新增数、现金名额，解释哪条规则导致变化。要改规则时在独立实验副本处理，确认没有改动别的条件。
4. 单日信号只能说明排名变化。比较收益还需要多期数据、下一可成交价格、费用、滑点和未用于调参的样本。没有这些条件，明确保留待验证假设。

## 比较两次历史模拟

从网页导出一份 `{dataset, config}`，另存两个副本，仅将 `config.frequency` 分别改为 `weekly`、`monthly`。用 `python3 -m vibe_quant backtest --config local/weekly.json` 与 `python3 -m vibe_quant backtest --config local/monthly.json` 复算。先确认两组同一数据集和首尾日期，再比较累计收益、最大回撤、费用、交易次数及两次结果分化的首日。把调过参数的区间标为样本内。

选股的星期几和资金分配也用同样的办法对照，每次只改一项。`config.frequency` 可填 `weekly-mon` 至 `weekly-fri`，`config.sizing` 可填 `slots` 或 `picks`。五个星期几都跑一遍并全部列出，只报最好的一天属于挑结果。
