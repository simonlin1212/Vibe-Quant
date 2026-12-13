[简体中文](SKILL.md) · **English** · [한국어](SKILL_ko.md)

# Turn an idea into a stock screen

Match a Chinese A-share idea to one of 41 strategies, define the rules and run a screen.

Read [AGENTS_en.md](../../AGENTS_en.md) from the Vibe-Quant root. If you cannot find the repository, ask the user where they downloaded it.

1. Clarify the choices that affect the result. Distinguish total and float-adjusted market cap, a rank and a cutoff, and a signal at the close and the next rebalance. Mark unspecified settings as undecided.
2. Find the closest rule with `python3 -m vibe_quant list`. Inspect it with `python3 -m vibe_quant show 1`, replacing 1 with the target ID. List differences from the user's request. If nothing fits, draft a new strategy and identify what remains to be implemented.
3. Run `python3 -m vibe_quant demo 1` to show ranks, retained holdings and empty slots under the original rules. VQ01 takes the eight smallest stocks by float-adjusted market cap in the sample before ranking them by moving-average deviation. Reversing the steps can change the selections.
4. For real inputs, follow the [A-Stock-Data guide](../../docs/data_en.md). Check the date, universe and missing fields before execution. Report the fields used and ranking logic.

Provide a table of the universe, filters, ranking, position limit, rebalance timing and retention rules. Include one command you actually ran and the matching discussion link. Keep published performance attached to the original strategy. A modified version needs its own run.

## Run a historical test in V1.1

Read [backtest conventions](../../docs/backtest_en.md) and [historical data](../../docs/history_en.md). Translate the request into a universe, filters, ranking directions and weights, position count, rebalance frequency and costs. Check the dataset's dates and factors before exporting a compatible configuration. The user can edit it in the browser with `python3 -m vibe_quant ui`.

Preserve a supplied configuration as the baseline. Run `python3 -m vibe_quant backtest --config local/strategy.json` with the actual file. Report the first signals and what filled on the next trading day. For parameters alone, add `--data` with the dataset ID or CSV path. Use `--data demo` only if the user chose the demo.
