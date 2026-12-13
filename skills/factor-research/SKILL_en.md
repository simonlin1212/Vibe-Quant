[简体中文](SKILL.md) · **English** · [한국어](SKILL_ko.md)

# Define a factor from a research question

Define factors and check A-Stock-Data fields, units, adjustments and disclosure timing for controlled tests.

Read [AGENTS_en.md](../../AGENTS_en.md), [data sources](../../docs/data_en.md) and [field definitions](../../docs/factors_en.md). Inspect required fields with `python3 -m vibe_quant show 1`, using the target ID.

1. State a falsifiable hypothesis. Specify cross-sectional groups, direction, lag, window and minimum observations. For example, within one small-cap universe compare high and low deviations from each stock's own 20-day moving average.
2. Map inputs to specific A-Stock-Data functions and fields. List units, adjustment method, availability dates and transformations. Flag unavailable inputs. Do not guess, substitute a proxy or add another source.
3. Check the sign on two hand-worked examples. Add a counterexample with a zero denominator, a suspension or an incomplete window. Keep undefined values missing and explain why.
4. Deliver a field table compatible with `run`. For a forward-return study, list the next-period prices, grouping and costs needed separately. Same-day outcomes cannot establish predictive power.

## Add a factor to price history

Check existing fields, units and lookback windows in **Factors**. Follow the [history guide](../../docs/history_en.md). Match rows exactly on ticker and trading date. Prefix custom columns with `custom_`. Use only the specified public daily data. A disclosure must have been public by the signal date. Preserve gaps and never use later information to fill them. Run a comparison on a separate enriched dataset and list observations excluded for insufficient data.
