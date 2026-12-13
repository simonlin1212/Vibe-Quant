---
name: strategy-review
description: 复核 A 股选股规则和数据时点，查找复权、公告可见日、股票池偏差和留仓错误。适用于复现差异、检查策略和解释为何结果不一致。 Review A-share screening rules, timing, adjusted prices, universe bias and retention decisions to explain differences. A주 선별 규칙, 공시 시점, 수정주가, 종목군 편향과 보유 유지 조건을 검토해 결과 차이를 설명합니다.
---

**简体中文** · [English](SKILL_en.md) · [한국어](SKILL_ko.md)

按用户的语言选择一版。For English, use SKILL_en.md. 한국어 요청은 SKILL_ko.md를 따르세요.

# 复核一条策略

从 Vibe-Quant 根目录的 [AGENTS.md](../../AGENTS.md) 开始。用 `python3 -m vibe_quant show 1` 对照用户的原始规则，替换对应编号。把每处差异记录为“输入、实际结果、预期结果、影响”。

- **时间**　分开信号日、可成交日和财报首次公开日。快照不能回填历史的股本、估值、风险标记和行业。检查交易日顺序和停牌空档。
- **单位**　逐项对照 [docs/factors.md](../../docs/factors.md)。优先核对万元与元、股与手、百分数与小数、复权序列与实际股价。
- **股票池**　检查重复代码、已退市样本、样本数和入池门槛。只用用户给的股票时，分位数只能解释为样本内分位。
- **反例**　找一个刚好等于门槛的样本、一个缺字段样本、一个仍在保留名次内的旧持仓。每次只改一处，用独立的合成副本复算。先运行 `python3 -m vibe_quant demo 1 --rows` 获取输入结构。
- **结论**　分开可复现差异与尚缺证据的问题。没有完整行情和成交假设时，止于信号复核。明确哪项缺失最可能推翻原判断。

## 核对逐日回测

先检查配置对应的数据集、实际起止日期与预热期。用 `python3 -m vibe_quant backtest --config local/strategy.json` 重算，抽取首个调仓日、一个留仓变化日和一次未成交记录。核对信号早于成交，现金能覆盖成交金额和费用，期末权益等于现金加持仓价值。没有未成交记录时如实说明。按 [docs/backtest.md](../../docs/backtest.md) 说明行情粒度和模拟限制。
