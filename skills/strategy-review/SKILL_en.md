[简体中文](SKILL.md) · **English** · [한국어](SKILL_ko.md)

# Review a strategy

Review A-share screening rules, timing, adjusted prices, universe bias and retention decisions to explain differences.

Start with [AGENTS_en.md](../../AGENTS_en.md) in the Vibe-Quant root. Compare the user's rules to `python3 -m vibe_quant show 1` using the correct strategy ID. Record the input, actual result, expected result and impact for each discrepancy.

- **Timing.** Separate the signal date, first possible execution date and first public disclosure. Avoid applying today's share count, valuation, risk flags or industry to earlier dates. Check trading-day order and suspension gaps.
- **Units.** Check the [field definitions](../../docs/factors_en.md), especially CNY versus units of 10,000 CNY, shares versus lots, percentages versus fractions, and adjusted series versus traded prices.
- **Universe.** Check duplicate codes, delistings, sample size and entry criteria. With a user-supplied list, percentiles apply only to that list.
- **Test cases.** Start with `python3 -m vibe_quant demo 1 --rows` for the input format. Test a value exactly at the threshold, a missing field and an existing holding within the retention cutoff. Change one input at a time on a separate synthetic copy.
- **Findings.** Separate reproducible discrepancies from unresolved questions. Without complete prices and execution assumptions, stop at signal review. Identify the missing evidence most likely to change the conclusion.

## Check a daily backtest

Verify the configured dataset, actual start and end dates and warm-up period. Rerun `python3 -m vibe_quant backtest --config local/strategy.json`. Sample the first rebalance, a change in retained holdings and an unfilled order, if present. Check that signals precede fills, cash covers purchases and costs, and ending equity equals cash plus holdings. Say explicitly if no unfilled orders occurred. Explain the data frequency and simulation limits using the [backtest guide](../../docs/backtest_en.md).
