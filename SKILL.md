---
name: vibe-quant
description: 在 Vibe-Quant V1.4 中运行本地网页与 A 股、ETF 日频回测，导入清洗历史行情，搭建多因子策略，复算交易、收益和回撤。也支持 42 条公开规则，其中 41 条可做单日筛选，1 条为 ETF 轮动。 Launch Vibe-Quant, clean data, screen Chinese A-shares and backtest strategies locally. Vibe-Quant에서 중국 A주 데이터를 정제하고 종목 선별과 백테스트를 실행합니다.
---

**简体中文** · [English](SKILL_en.md) · [한국어](SKILL_ko.md)

按用户的语言选择一版。For English, use SKILL_en.md. 한국어 요청은 SKILL_ko.md를 따르세요.

> [Vibe-Quant 官网](https://www.vibe-quant.com/) · Simon 林 · X [@linsizhen](https://x.com/linsizhen) · [simonlin0423@gmail.com](mailto:simonlin0423@gmail.com)

# Vibe-Quant V1.4

先定位含 `vibe_quant/catalog.json` 的项目根目录。若只安装了这个文件，请让用户打开已下载的 Vibe-Quant 项目。所有命令都从该目录执行。

1. 读取 [AGENTS.md](AGENTS.md)，按用户目标选择 `skills/` 中对应的一份任务说明。若用户只想体验一次，执行 `python3 -m vibe_quant ui` 打开本地系统。如果需要命令行复算，读 [docs/api.md](docs/api.md) 与 [docs/backtest.md](docs/backtest.md)，用 `python3 -m vibe_quant backtest --config local/strategy.json` 执行用户导出的方案。
2. 回测内置策略时可直接运行 `python3 -m vibe_quant backtest --strategy 1 --data demo`，将编号换为对应的 VQ 数字。用户自有数据集从 `data list` 核对，真实行情须用已确认的数据集编号替代 `demo`。日频回测先按 [docs/history.md](docs/history.md) 核对数据日期、股票池、可用因子和预热区间。单日筛选要使用真实数据时运行 `python3 -m vibe_quant show 1`，将 1 换成目标编号。先核对输入范围和日期。只有 `strategy.can_fetch` 为真时才能直接用 `fetch`。查 [docs/data.md](docs/data.md) 决定是否能从 A-Stock-Data 补齐其他输入，缺少就说明原因。
3. 交付候选的排名依据与至少一项限制。区分合成样本、本地模拟、单日输入和网站历史回测，不执行交易。

> [Vibe-Quant 仓库与反馈](https://github.com/simonlin1212/Vibe-Quant)
