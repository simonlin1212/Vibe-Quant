---
name: daily-review
description: 使用连续四个交易日的成交量核对放量倍数，说明异常、缺失或停牌。适用于收盘复盘与核对量能，不提供买卖指令。 Review volume over four consecutive sessions, explain gaps or suspensions and avoid trade instructions. 연속 4거래일의 거래량 배수를 구하고 누락과 거래정지를 설명합니다. 매매 지시는 제공하지 않습니다.
---

**简体中文** · [English](SKILL_en.md) · [한국어](SKILL_ko.md)

按用户的语言选择一版。For English, use SKILL_en.md. 한국어 요청은 SKILL_ko.md를 따르세요.

# 四日成交量复盘

在 Vibe-Quant 仓库根目录操作。使用用户给出的四个完整交易日，按最早到最新排列。若只给了代码，先按 [AGENTS.md](../../AGENTS.md) 和 [docs/data.md](../../docs/data.md) 从 A-Stock-Data 取日线，核对日期和成交量单位，避免把盘中量和全天量直接对比。

运行 `python3 -m vibe_quant review 100,120,80,160`。这里前三日均量为 100，第四天为 160，放量倍数是 1.6。把示例换成已核对的数字。

- 区分数据缺失、停牌和实际零成交。遇到缺失或停牌先解释影响，不自行跳到更早日期补数。
- 用户指定阈值时按未四舍五入的比例判断。例子若要求至少 2 倍，1.6 倍没有达到。
- 给出日期、原始成交量、前三日均值、当日倍数和一项需进一步核对的事实。不要将放量直接推断成次日方向。

可用 https://www.vibe-quant.com/agents/#review 对照同一组数字。
