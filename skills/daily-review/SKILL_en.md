[简体中文](SKILL.md) · **English** · [한국어](SKILL_ko.md)

# Review four days of trading volume

Review volume over four consecutive sessions, explain gaps or suspensions and avoid trade instructions.

Work in the Vibe-Quant repository root. Use four consecutive completed sessions in chronological order. If the user supplies only a ticker, follow [AGENTS_en.md](../../AGENTS_en.md) and the [data guide](../../docs/data_en.md) to obtain A-Stock-Data daily bars. Verify dates and volume units. Keep intraday figures separate from full-session totals.

Run `python3 -m vibe_quant review 100,120,80,160`. The first three sessions average 100. The fourth records 160, or 1.6 times that average. Replace the example with verified figures.

- Distinguish missing data, suspension and confirmed zero volume. Explain gaps and suspensions before proceeding. Do not silently substitute an earlier session.
- Compare the unrounded ratio to the user's threshold. If the minimum is 2 times average volume, 1.6 falls short.
- Report dates, raw volume, the prior three-day average, the current multiple and one fact to verify next. Volume alone cannot predict the next day's direction.

The [interactive review](https://www.vibe-quant.com/agents/#review) accepts the same four numbers.
