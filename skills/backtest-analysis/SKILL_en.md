[简体中文](SKILL.md) · **English** · [한국어](SKILL_ko.md)

# Trace the decline first

Calculate cumulative return and peak-to-trough drawdown. Interpret the four reported periods, risk and selection bias.

Read [AGENTS_en.md](../../AGENTS_en.md). Keep all equity observations in the supplied order. For periodic returns, confirm units, starting value and whether fees are already deducted, then compound the returns in order. A summary alone cannot reconstruct the path.

Use `python3 -m vibe_quant metrics 1,1.2,0.9,1.1` as a check. The series gains 10% from start to finish but drops 25% from 1.2 to 0.9. Report the peak, subsequent trough and their positions in the user's series. Without dates, omit duration and annualized returns.

For a public strategy, read its numbered file, such as [VQ01](../../strategies/VQ01.md). Report annualized return and maximum drawdown for each period. Check the benchmark comparison, historical dates and inclusion criteria. These strategies were screened for positive annualized returns in all three subperiods. The holdout participated in selection and cannot serve as independent validation.

Give one monetary example. Multiply peak equity by the magnitude of the drawdown to estimate the historical peak-to-trough loss. The percentage uses peak equity as its base and does not imply a guaranteed loss on starting capital.

## Interpret a local report

The workbench and CLI use the same engine. Read the configuration, data source, dates, `summary`, `curve`, `trades` and `unfilled`. Explain trading costs using fill count and total fees. Spot-check signal and trade dates. Synthetic examples demonstrate mechanics only. Compare results directly only when the universe, period, benchmark and execution assumptions match.
