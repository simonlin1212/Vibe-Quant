[简体中文](history.md) · **English** · [한국어](history_ko.md)

# Daily price history and CSV files

The demo spans 780 simulated weekdays from 2020-01-02 through 2022-12-28 for 30 fictional stocks and 8 fictional ETFs, all with codes starting in `99`. Prices, financials, ST flags, volume and limits are synthetic. The sample includes the daily inputs for the public strategies. The workbench computes rolling factors looking back from each signal date.

## Public price history

`history.fetch(codes, count=360, previous=None)` accepts 1–20 Shanghai or Shenzhen A-shares or ETFs and a window of 120–640 daily bars, or up to 3,200 when every code is an ETF. Tencent supplies raw prices, adjusted prices on the original price basis, volume and traded value. Check market dates against SSE Composite bars and use the Shenzhen exchange calendar if the feed appears stale. Include today's bar from 15:31 Beijing time. The report shows actual coverage and gaps for recent listings, suspensions and incomplete feeds. [A-Stock-Data 3.11.1, §1.2 and §12.4](https://github.com/simonlin1212/a-stock-data/blob/v3.11.1/SKILL.md)

Keep both unadjusted and adjusted open, high, low and close. Rolling indicators such as moving-average deviation use adjusted prices. Executions and valuations use raw prices. For stocks, cash dividends, bonus shares and capitalization issues are not included automatically. Results across ex-dates can differ from total returns. See [backtest conventions](backtest_en.md).

ETF daily bars also come from Tencent, and split and distribution records come from Sina. The program calculates adjusted prices from those records and checks every day against Tencent's adjusted prices. It stops if they disagree. ETF rows have `board` set to `etf` and `st` set to `false`. In the report, `adjustment` names the price basis: `tencent_hfq` for stocks, `etf_split_dividend_ratio` for ETFs, joined by `+` when a dataset has both.

Updates compare raw prices, adjusted prices and volume day by day in the overlap. Without overlap or if the source revised earlier data, merging stops and the original is kept. Adjusted prices saved by V1.1 or earlier have three decimals while Tencent now publishes two, so values that differ only by rounding keep the saved figure. Saved traded values are kept too and only blanks are filled. Passing `previous` preserves user factors and other tickers. The workbench saves a new ID so the old run can be reproduced.

Fetched datasets preserve verified exchange sessions. A date counts toward the window even if an individual stock lacks a bar. Price updates and CSV supplements retain that calendar. Fresh CSV imports and synthetic samples derive dates from their rows.

Use shares for volume. Multiply Main Board and ChiNext lots by 100, preserving source precision. If exact listing age is unknown, `age` counts observed trading days as a lower bound. Traded value is in CNY, precise to CNY 100 because Tencent publishes units of CNY 10,000 with two decimals. Tencent bars have no historical ST, financial or valuation inputs, so these stay blank. Supply only what was known on the historical date. See [public sources](data_en.md) and [units](factors_en.md).

## Import CSV

Use `history.import_csv(text, name="CSV 导入", previous=None)` with UTF-8 text. Include a header, keep `code` at six digits and write `date` as `YYYY-MM-DD`. New historical rows require these columns.

```csv
code,date,open,high,low,close,adj_close,volume
```

Use raw OHLC and an `adj_close` on one consistent adjustment basis. Supply `adj_open`, `adj_high` and `adj_low` together if available. ETF adjusted prices must be ratio-based, meaning every raw price of a day is multiplied by the same factor, with at least three decimals. Prices adjusted by subtracting dividends are rejected. On a day when a split or dividend changes the adjustment factor, `adj_open`, `adj_high` and `adj_low` are required, except for an ETF used only as a benchmark. Volume is a nonnegative integer in shares and traded value is in CNY. Real tickers identify `board`. Set `st` to `true`, `false` or blank. Index rows with `benchmark_only=true` require complete prices. If the source confirms the reference price or limits, provide `preclose`, both `limit_up` and `limit_down`, or explicitly set `no_price_limit=true`. See [change, turnover and other units](factors_en.md).

To supplement existing rows, include `code`, `date` and the fields to add, such as `amount`, `st`, `pe`, `float_cap` or `custom_value`. Blanks preserve existing values. Columns beginning with `custom_` must be numeric. Duplicate keys merge if identical or complementary. Conflicts identify ticker, date and column. Import sorts by date and ticker and rejects unfinished sessions, non-finite values, invalid prices and inconsistent trade status. Confirm holidays against the exchange calendar.

For example, ask the agent to compute `custom_discount` using only the latest 20 adjusted closes through each date. Divide that day's adjusted close by their mean and subtract 1. Leave it blank for fewer than 20 sessions or gaps. Save `code,date,custom_discount` as CSV. Select **Merge into the current dataset**, find `custom_discount` in **Factors** and replace the default ranking factor. With the same universe, direction and dates, trades should match the built-in **20-day MA deviation**.

## Cleaning report

| Fields | Meaning |
| --- | --- |
| `row_count`, `code_count`, `session_count` | Actual row count, distinct tickers and dates with records. |
| `start_date`, `end_date`, `market_end_date` | First and last data dates and the verified market end date at retrieval. |
| `duplicate_rows`, `reordered`, `added_rows`, `updated_rows` | CSV duplicates merged, whether reordering was needed, rows added and rows supplemented. |
| `missing_rows`, `missing_fields`, `no_trade_rows` | Missing rows, missing values and confirmed no-trade rows against observed sessions and any market calendar. Investigate the cause of gaps separately. |
| `adjustment`, `imported_fields`, `warnings` | Price adjustment basis for real or synthetic bars, columns supplied by incremental imports, and fetch or cleaning notices. |

`history.demo()`, `history.fetch(...)` and `history.import_csv(...)` return serializable datasets with `id`, `name`, `source`, `rows`, `calendar` and `report`. The `calendar` contains unique ISO dates in ascending order. These functions work in memory. The workbench handles file storage.
