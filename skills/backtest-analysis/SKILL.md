---
name: backtest-analysis
description: 分析净值序列的累计收益、峰谷和最大回撤，或解读 Vibe-Quant 四段历史结果。适用于读懂回测、比较风险和理解选样偏差。 Calculate cumulative return and peak-to-trough drawdown. Interpret the four reported periods, risk and selection bias. 누적 수익률과 최대 낙폭을 계산하고 네 구간의 백테스트 결과, 위험 및 선택 편향을 해석합니다.
---

**简体中文** · [English](SKILL_en.md) · [한국어](SKILL_ko.md)

按用户的语言选择一版。For English, use SKILL_en.md. 한국어 요청은 SKILL_ko.md를 따르세요.

# 先看下跌过程

在 Vibe-Quant 根目录读取 [AGENTS.md](../../AGENTS.md)。按用户提供的顺序保留每个净值点。若给的是单期收益，先确认单位、初始净值和是否净费后，再逐期复利。若只有摘要，不能凭空补一条路径。

运行 `python3 -m vibe_quant metrics 1,1.2,0.9,1.1` 可以核对示例。起点到终点累计上涨 10%，从 1.2 到 0.9 跌了 25%。对用户数据返回峰值、随后谷值及在原序列中的位置。没有日期就不要给出历时或年化。

若分析公开策略，读 `strategies/VQ01.md` 等对应编号的文件。分别报告各段年化和最大回撤，核对是否跑赢基准、历史区间和样本筛选条件。样本经过三段正年化筛选，留出段已参与选择。

最后举一个用金额解释风险的例子。以峰值净资产乘回撤幅度可以估算历史峰谷损失。不能把回撤百分数直接当作初始本金的必然亏损。

## 分析本机报告

网页和命令行共用回测程序。读取配置、数据来源、历史区间、`summary`、`curve`、`trades` 和 `unfilled`。用成交笔数和总费用解释交易成本，抽样核对信号日与成交日。合成示例只说明机制。只有相同股票池、区间、基准和执行条件的结果可以直接对比。
