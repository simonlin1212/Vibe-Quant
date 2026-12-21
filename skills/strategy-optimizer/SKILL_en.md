[简体中文](SKILL.md) · **English** · [한국어](SKILL_ko.md)

# Change one condition at a time

Compare parameter settings, retention and candidate stability with a controlled experiment.

Read [AGENTS_en.md](../../AGENTS_en.md). Record the hypothesis, the single change and the decision criterion before running the test. Save the experiment separately and leave the baseline and public rule files intact.

1. Run `python3 -m vibe_quant demo 1 --rows` to create a fixed synthetic sample or use A-Stock-Data inputs with verified sources, units and timestamps. Save the sample as `local/case.json` and keep the ranking rules. Avoid repeated requests for a changing snapshot.
2. Test retention first. Run `python3 -m vibe_quant run 1 --input local/case.json` without existing holdings. For the comparison, append `--held` and the actual sample code of a stock ranked 5 through 8. If none qualifies, say this sample cannot distinguish the cases.
3. Compare selections, overlap, exits, additions and cash slots. Trace the change to a rule. Edit rules only in a separate experimental copy and verify all other settings are unchanged.
4. One day's signal shows a ranking change. Return comparisons need multiple periods, next executable prices, fees, slippage and a sample kept out of tuning. Label conclusions provisional until this evidence is available.

## Compare two historical simulations

Export `{dataset, config}` from the workbench. Save two copies, changing only `config.frequency` to `weekly` and `monthly`. Run `python3 -m vibe_quant backtest --config local/weekly.json` and `python3 -m vibe_quant backtest --config local/monthly.json`. Verify the same dataset and first and last dates. Compare cumulative returns, maximum drawdown, fees, trade counts and the first date the results diverge. Label any interval used to tune parameters as in-sample.

Compare selection weekdays and capital splits the same way, changing one setting at a time. `config.frequency` accepts `weekly-mon` to `weekly-fri`, and `config.sizing` accepts `slots` or `picks`. Run and list all five weekdays. Reporting only the best one is cherry-picking.
