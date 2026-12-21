[简体中文](factors.md) · **English** · [한국어](factors_ko.md)

# Fields for a single-day stock screen

`vibe_quant.rules.required(strategy_id)` lists required fields. `screen(strategy_id, rows, held=(), synthetic=False)` applies public strategy 1 through 42 to one session's closing snapshot. Pass existing positions as codes in `held`. Real rows and holdings must use supported Shanghai or Shenzhen A-share codes. For synthetic data, explicitly set `synthetic=True` and use six-digit codes beginning with `99` throughout. Use only financial statements, dividends and classifications already public on the snapshot date. End all lookbacks on that date.

| Fields | Definition |
| --- | --- |
| `code`, `date` | Six-digit string such as `000001` and session date `YYYY-MM-DD`. All rows share one date and each code appears once. Use past weekdays or today from 15:31 UTC+08:00. Check weekday holidays against the exchange calendar. |
| `board`, `st`, `volume`, `age` | `main` for Main Board, `gem` for ChiNext, `star` for STAR Market and `etf` for exchange-traded funds. Match real ticker prefixes to the board. At the snapshot date, `st` is Boolean and optional for ETFs, `volume` is shares traded and `age` counts trading days since listing. Exclude zero volume. |
| `amount20` | Mean daily traded value in CNY over 20 sessions. Required only for strategies with a traded-value threshold. |
| `close`, `cap`, `float_cap`, `float_shares` | Unadjusted closing price in CNY, total and tradable market cap in units of 100 million CNY, and tradable shares in units of 100 million shares. Prices and caps used in ranking must be positive. |
| `bias20`, `ret60`, `range40` | Close divided by its 20-day mean on the same basis minus 1, 60-day adjusted close return, and highest divided by lowest adjusted price over 40 sessions. All are ratios. |
| `trend34` | 34-day trend strength. Regress the log of the last 34 adjusted closes on the day number to get slope b and R². The value is (e^(b × 250) − 1) × R². |
| `change` | Daily change in percent. `9` means `9%`. |
| `vol20`, `vol60`, `vol120`, `vol240`, `vol250` | Population standard deviation of daily adjusted returns as fractions over the indicated number of sessions. |
| `vol500_5` | Population standard deviation of 500 rolling 5-day adjusted returns, expressed as a fraction. |
| `turn20`, `turn250`, `turn_lag7`, `turn_std20` | Mean turnover over 20 and 250 sessions, turnover 7 sessions ago and population standard deviation of turnover over 20 sessions. All use percentage units. |
| `volume15`, `pv_corr60`, `turn_corr20` | Average shares traded over 15 sessions. For 60 sessions, the Pearson correlation between adjusted close divided by prior adjusted close and `ln(1 + volume_today / volume_previous)`. For 20 sessions, the Pearson correlation between adjusted close and same-day turnover. |
| `industry` | Nonempty industry label from one consistent classification as of the snapshot date. |
| `pe`, `pb`, `ps`, `pcf` | Trailing P/E, P/B, trailing P/S and price to cash flow, all multiples. Earnings yield, book-to-market and cash flow yield are the reciprocals of `pe`, `pb` and `pcf` respectively. |
| `div_yield` | Trailing 12-month cash dividends divided by positive total market cap, in percent. Strategy 18 requires a positive yield to identify cash payers over that year. |
| `roe`, `gross_margin`, `net_margin`, `ocf_margin` | Return on equity, gross margin and trailing 12-month net income attributable to the parent divided by revenue for the same period are percentages. `ocf_margin` is trailing annual operating cash flow divided by revenue as a fraction. |
| `sales_yoy`, `profit_yoy`, `q_sales_yoy`, `q_profit_yoy` | Year-over-year revenue and parent-attributable profit growth for the year to date and the individual quarter, in percent. Strategy 19 computes PEG as `pe ÷ profit_yoy`. Divide by `20` for 20% growth. |
| `sales_growth242`, `profit_growth242`, `ocf_growth242` | Compare trailing 12-month revenue, parent-attributable profit and net operating cash flow with the equivalent values available 242 sessions earlier. Use `(current − previous) ÷ abs(previous) × 100`. |
| `assets`, `liabilities`, `profit_ttm`, `ocf_ttm` | Total assets, total liabilities, trailing 12-month parent-attributable profit and trailing 12-month net operating cash flow, all in CNY. |

Check board, ST, volume, listing age and any traded-value threshold first. Stocks passing those gates need all strategy factors. Missing or non-finite values, invalid dates and invalid denominators used in a calculation raise `ValueError` with the ticker and field. Leave fields missing when the source history is incomplete.

Strategy 29 computes ascending percentile ranks and population z-scores in the universe. Set z-scores to zero if the standard deviation is zero. Strategy 31 computes ascending percentiles within industry before applying its earnings filter. Divide the average tied rank by the sample size. After filtering, equal-weight composites average the percentile ranks in each factor's preferred direction. At both shortlist and final selection, break score ties by ascending ticker.

`pool_size` counts stocks passing the basic filters. `eligible` counts those remaining after all filters and shortlists. Retain eligible holdings within rank `keep`, then fill by current rank. Unused slots become `cash_slots`. `selected` follows final rank, with higher `score` first. `retained` identifies retained holdings. `factors` contains inputs and intermediate ranks. `dropped_held` lists prior holdings omitted from the selection. `rebalance` and `reweight` describe the original schedule and weight resets. VQ42 adds `sizing_note`, which explains that a single day only gives the ranking and that position sizes need a backtest on daily history. The output describes one session.
