[简体中文](SKILL.md) · **English** · [한국어](SKILL_ko.md)

> [Vibe-Quant website](https://www.vibe-quant.com/) · Simon 林 · X [@linsizhen](https://x.com/linsizhen) · [simonlin0423@gmail.com](mailto:simonlin0423@gmail.com)

# Vibe-Quant V1.0

Locate the project root containing `vibe_quant/catalog.json`. If only this guide is installed, ask the user to open the downloaded Vibe-Quant folder. Run all commands there.

1. Read [AGENTS_en.md](AGENTS_en.md). Choose one task in `skills/`. For a first visit, launch the local workbench with `python3 -m vibe_quant ui`. To reproduce an exported setup, read the [local API](docs/api_en.md) and [backtest conventions](docs/backtest_en.md), then run `python3 -m vibe_quant backtest --config local/strategy.json` using the user's file.
2. For a built-in demo, run `python3 -m vibe_quant backtest --strategy 1 --data demo`, replacing 1 with the numeric part of the VQ ID. For real data, look up the user's dataset with `data list` and replace `demo` with its confirmed ID. Before a daily backtest, check dates, universe, available factors and warm-up in the [history guide](docs/history_en.md). For a real single-day screen, inspect `python3 -m vibe_quant show 1` with the selected ID. Check input scope and date. Use `fetch` directly only if `strategy.can_fetch` is true. Check the [data guide](docs/data_en.md) for other inputs available from A-Stock-Data and explain any gaps.
3. Explain how the candidates were ranked and give at least one limitation. Distinguish synthetic examples, local simulations, single-day inputs and published backtests. Do not place trades.

> [Vibe-Quant repository and feedback](https://github.com/simonlin1212/Vibe-Quant)
