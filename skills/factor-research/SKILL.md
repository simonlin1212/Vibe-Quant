---
name: factor-research
description: 从量化研究问题定义可计算的因子，并查明 A-Stock-Data 的字段、单位、复权与公告时点。适用于补全筛选输入和设计因子对照实验。 Define factors and check A-Stock-Data fields, units, adjustments and disclosure timing for controlled tests. 팩터를 정의하고 A-Stock-Data의 필드, 단위, 수정주가와 공시 시점을 확인해 비교 실험을 설계합니다.
---

**简体中文** · [English](SKILL_en.md) · [한국어](SKILL_ko.md)

按用户的语言选择一版。For English, use SKILL_en.md. 한국어 요청은 SKILL_ko.md를 따르세요.

# 从问题定义因子

在 Vibe-Quant 根目录读 [AGENTS.md](../../AGENTS.md)、[docs/data.md](../../docs/data.md) 和 [docs/factors.md](../../docs/factors.md)。先查 `python3 -m vibe_quant show 1` 的所需字段，替换成目标编号。

1. 写出可证伪的假设，明确横截面分组、方向、滞后、观察窗口和最少样本数。例如，比较同一小市值池中，价格相对自身 20 日均线偏离的高低。
2. 将每个输入对应到 A-Stock-Data 的具体函数和字段。列出量纲、是否复权、可用日期和转换过程。不能取到时指出缺口，不得猜测、换用相似指标或接入别的来源。
3. 用两个手算样本核对方向，再加一个分母为零、停牌或窗口不完整的反例。无法定义的因子保留为缺失并解释，不填零。
4. 输出可让 `run` 使用的字段表。若需研究未来收益，另列下期价格、分组和费用要求，不能把同日结果当作预测证据。

## 给历史数据追加一个因子

在因子库中先确认现有字段、单位和计算窗口。读 [docs/history.md](../../docs/history.md)，用证券代码和交易日期两列精确对齐数值，自定义列用 `custom_` 前缀。输入只能来自指定的公开日频资料。首次出现一条公告的日期必须早于或等于信号日。缺失时保留缺失，不能用未来结果补齐。用补充后的独立数据集运行对照，说明哪些记录因数据不足无法入选。
