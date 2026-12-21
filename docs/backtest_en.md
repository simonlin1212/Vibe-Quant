[简体中文](backtest.md) · **English** · [한국어](backtest_ko.md)

# Daily historical backtests in Vibe-Quant V1.3

```python
from vibe_quant import backtest, history

dataset = history.demo()
coverage = backtest.describe(dataset)
report = backtest.run(dataset, {"template": 1})
```

`describe` reports factor names, groups, warm-up requirements, availability and field coverage for 41 templates. An available factor has at least one usable observation. An available template has at least one usable signal date. The backtest checks each signal again for the chosen interval.

## Timing and factors

Combine bar dates with verified sessions in the dataset's `calendar`. Keep missing-bar dates in the simulation. If the selected boards have no prices at all on a signal date, skip that rebalance. Both endpoints are included. The engine attempts to invest on the first session, then rebalances daily, on the first session of each week or month, after a chosen weekday's close, or every N sessions. Signals use the previous session's close. The first execution needs a prior signal date and sufficient factor history. Without a start date, the engine searches the most recent year for the first signal with complete inputs, uses supplied same-day factor values where available and executes the next session. Later signals are also checked for missing values.

`template=1` through `41` retain the public universe, filters and ranking. Capital, position limit, retention rank, rebalance frequency, reweighting and costs remain adjustable. With `template=0` combine numeric filters with multiple ascending or descending rankings. For each factor, rank in its preferred direction, average tied ranks and add them exactly using positive weights. Break ties by ticker. Retain eligible holdings within `keep` and fill vacant positions by rank up to `slots`. Existing positions are actively resized only when `reweight` is on.

All four settings below are optional.

| Setting | Values | Effect |
| --- | --- | --- |
| `frequency` | `daily`, `weekly`, `weekly-mon` to `weekly-fri`, `monthly` or a positive integer N. Built-in strategies default to their own schedule, custom ones to `weekly` | `weekly` executes on the first session of each week. `weekly-wed` ranks on Wednesday's close and executes the next session. If Wednesday is a holiday, it uses the last session before it. `weekly-fri` and `weekly` share the same dates. |
| `sizing` | `slots` (default) or `picks` | `slots` splits equity by the position limit and leaves unfilled places in cash. `picks` splits equity by the number of stocks selected that time. The position limit stays at `slots`. Existing holdings move to the new target only when `reweight` is on. |
| `retry_sells` | `false` (default) or `true` | When on, a holding that should have been fully sold is tried again every session until it is sold or selected again. Proceeds wait for the next rebalance. Unfilled trims are not retried. |
| `industries` | List of industry names. Default empty. `template=0` only | Keep only stocks in these industries on the signal date. Names must match the dataset's `industry` column. The run stops with an error if any stock in the universe has no label that day. Setting it on a built-in strategy is also an error. |

| Group | Fields and lookback |
| --- | --- |
| Single session | Raw `open`, `high`, `low` and `close`, shares traded in `volume`, traded value in `amount` and supplied turnover in `turn`. Use the supplied `change` or compute it from successive adjusted closes. |
| Prices and volatility | `bias5/10/20/60` needs the corresponding number of adjusted closes. `ret5/10/20/60/120/250` and `vol5/10/20/60/120/240/250` require N+1 sessions. `vol500_5` needs 505 sessions. `range20/40` uses adjusted highs and lows. |
| Price, volume and turnover | `volume5/10/15/20/60`, `amount5/20/60`, `turn20/250` and `turn_std20` use the windows in their names. `turn_lag7` takes turnover 7 sessions earlier. `pv_corr60` requires 61 sessions. `turn_corr20` requires 20 paired observations. |
| Fundamentals and supplied inputs | Read capitalization, valuation, dividends, financials, industry and imported numeric fields from signal-date rows. `roe=6` means 6%. See [all fields](factors_en.md). |

Warm-up requires consecutive market sessions. A supplied precomputed value for the date takes precedence. Errors identify the date, ticker and missing window, factor or required status. Custom rules default to a listing age of at least 20 sessions. Testing `bias20` with real prices requires 20 consecutive adjusted closes. If same-day ST status is missing, leaving the ST filter on triggers an error. A custom setup may explicitly set `exclude_st=False`. Use only financials already disclosed by the signal date.

## Execution and valuation

- The target per position is opening equity divided by `slots`, or by the number of stocks selected when `sizing` is `picks`. The prior close determines the ranking. On execution day the engine sells eligible prior holdings before buying under T+1. Main Board and ChiNext buys use multiples of 100 shares. STAR buys start at 200 shares with increments of 1. Cash and costs are recorded to the cent in CNY.
- A fill requires a valid open, trading that day and no blocking limit in the order direction. Apply adverse slippage to the open and round against the order to a cent. Daily volume caps simulated fills. Opening queues and actual liquidity need tick data. Charge the greater of `commission` times traded value and `min_fee`, plus `stamp` on sales. Record missing prices, suspensions, price limits, insufficient cash and occupied slots as reasons for unfilled orders.
- V1.3 prioritizes explicit `limit_up` and `limit_down` or a confirmed `no_price_limit`. Otherwise it estimates regular limits from `preclose`, falling back to the previous raw close. When `preclose` is missing, check the opening adjustment ratio, or the closing ratio if adjusted open is unavailable. A change above 0.3% prevents estimating limits from the previous close. Record the order as unfilled. A change within 0.3% can be a small dividend or rounding in the adjusted price. The engine then estimates limits from both the previous close and the converted reference, and uses the tighter side to decide limit-up and limit-down. The model assumes 20% for STAR and registration-based ChiNext, normally 10% for Main Board and 5% for Main Board risk warnings before 2026-07-06. It also uses 5% conservatively for unknown ST status in that earlier period. When early listing conditions or a missing ex-rights reference make limits uncertain, record no fill. Special suspensions, limit exceptions and tick matching require more detailed inputs. [SSE rules](https://www.sse.com.cn/lawandrules/sselawsrules2025/stocks/exchange/c/c_20260424_10816482.shtml) · [SZSE rules](https://www.szse.cn/lawrules/rule/trade/current/t20260424_620190.html) · [STAR FAQ](https://edu.sse.com.cn/tib/qa/)
- Return and price factors use adjusted prices. Fills, valuations and the benchmark use raw prices. Account for dividends and share distributions separately for both portfolio and benchmark. A change in the adjustment ratio triggers a warning about divergence from total returns. Carry forward the latest valuation for a position missing a valid close.

## Benchmark and report

`equal` gives equal weights to eligible securities at the previous close. With an industry filter, the benchmark covers only those industries. Returns run from open to close on the first day, then close to close. Carry forward the last valuation when a component lacks a price. You may instead specify a six-digit stock or index code in the dataset. Mark imported index rows `benchmark_only: true`.

`dataset` and `source` identify the price history and its origin. The `initial` point sets the curve to 1 at the close before the first execution day. `summary` includes starting and ending equity, total return, annualized return based on 252 sessions, drawdown, Sharpe based on daily returns, benchmark return, costs and fill count. `calmar` is the annualized return divided by the size of the maximum drawdown, and is empty without a drawdown. `annual_turnover` is one-sided: half of each traded value over that day's equity, summed and scaled to 252 sessions. `average_holdings` and `average_cash` average the number of holdings and the cash share at each close. If equity reaches zero, `annual_turnover` and `average_cash` are empty. `schedule` maps signals to executions. `trades` and `unfilled` list fills and unfilled orders. `positions` records positions on rebalance dates, on days when `retry_sells` completes a sale, and at the end. `holdings` is the closing snapshot. `monthly` measures equity change relative to the prior month-end. Returns and drawdowns are fractions. Drawdowns are negative.

The Python standard-library implementation follows `signal_dates`, `pick`, `lot_shares` and `lot_rule` for scheduling, retention and lot sizing.
