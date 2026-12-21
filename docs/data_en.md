[简体中文](data.md) · **English** · [한국어](data_ko.md)

# Public daily A-share data

`fetch` takes a list of Shanghai and Shenzhen A-share tickers and retrieves their latest confirmed common close. It does not cover ETFs. Use `data fetch` to download [daily history](history_en.md) for them. Use `show` first to check the fields and whether direct retrieval is supported. These tickers illustrate the command only.

```bash
mkdir -p local
python3 -m vibe_quant show 1
python3 -m vibe_quant fetch 1 --codes 688017,300750,000001 > local/research.json
python3 -m vibe_quant run 1 --input local/research.json
```

Use Python 3.9 or later, or `py -3` on Windows. Save JSON in UTF-8. `run` accepts a UTF-8 JSON array of one day's rows or an object containing a `rows` array. `fetch` uses the public protocol in [A-Stock-Data 3.11.1](https://github.com/simonlin1212/a-stock-data/blob/v3.11.1/SKILL.md). Reference SHA-256 is `db19fdfbdff706fc3bd364ed72bfe03c61d4499bef2df3d0e9f718d9c3eb2d05`.

## Directly available fields

| Field | Source and convention |
| --- | --- |
| `code`, `board` | Keep all six digits. Use `main` for the Shanghai and Shenzhen main boards, `gem` for ChiNext and `star` for STAR Market. |
| `date` | Confirm the session using the SSE Composite snapshot and daily bars. If they appear stale, check the Shenzhen exchange calendar (§12.4). Each stock's snapshot and raw bar must match. Wait for both markets to close and after-hours fixed-price trading to end, in UTC+8. |
| `st` | Check the same-day Tencent security name for ST, \*ST, SST or S\*ST prefixes. |
| `volume` | Tencent snapshot volume in shares. STAR reports shares. Multiply lots by 100 for Main Board and ChiNext, retaining source precision. |
| `age` | Count aligned sessions with trades among up to 640 recent unadjusted bars. This is a lower bound on listing age. For recent listings near the threshold or long suspensions, verify the listing date (§6.3 or §6.6) and calendar separately. |
| `close`, `change` | Unadjusted close in CNY and daily change in percent from the Tencent snapshot. |
| `float_cap`, `cap` | Tencent snapshot fields 44 and 45, indexed from 0. Tradable and total market cap in units of 100 million CNY. |
| `pe`, `pb` | Tencent fields 39 and 46 give trailing P/E and P/B. Treat blanks and zeros as missing. |
| `amount20` | Mean daily traded value in CNY over the last 20 market sessions from TongdaXin end-of-day archives (§1.3). Use zero only for explicit zero trading. Missing dates or ticker records raise an error. |
| `volume15` | Mean shares traded over the last 15 days in Tencent raw daily bars. |
| `bias20`, `ret60`, `range40` | Tencent prices adjusted to the latest price basis (§1.2). Compute close divided by the 20-day mean including today minus 1, 60-day cumulative return and highest divided by lowest adjusted price over 40 sessions. Use ratios. |
| `vol20`, `vol60`, `vol120`, `vol240`, `vol250`, `vol500_5` | Population standard deviation of adjusted returns as fractions. The first five use daily returns in their respective windows. The last uses 500 rolling 5-day returns and requires 505 bars. |
| `pv_corr60` | Pearson correlation over 60 sessions between the adjusted close ratio to the preceding day and `ln(1 + volume_today / volume_previous)`. Requires 61 consecutive bars. |

For `amount20` the program reads 20 public archives, typically 40–60 MB total, extracting the requested tickers. To reuse archives named `YYYYMMDD.zip`, point `VIBE_QUANT_TDX_DIR` to their directory. This replaces the 20 archive downloads only. Tencent snapshots and daily bars still require network access.

`fetch` checks board, ST and age first. Only qualifying stocks need traded value and other strategy inputs. Excluded tickers stay in the input, so the submitted list and eligible universe can differ in size.

Tencent daily bars have three public endpoints of the same service, tried in turn on connection or service failure. The failed endpoint pauses for 120 seconds in the current process. Rate limits, access refusal and failed validation return errors directly.

Direct retrieval reports an error for suspensions, stale closing snapshots, windows with no trades or missing fields. Tencent's additive adjustments can make older prices nonpositive for high-dividend stocks. Calculation then stops. Where needed, follow §1.6 to recompute with Sina's proportional factors and unadjusted bars. Document the adjustment used.

## Inputs to complete with your agent

Use `show` to find missing fields. Verify sources, units and formulas against [A-Stock-Data 3.11.1](https://github.com/simonlin1212/a-stock-data/blob/v3.11.1/SKILL.md) and the [field definitions](factors_en.md) before preparing `local/research.json`. Check each ticker, session, disclosure availability date, denominator and window, then screen with `run`. If inputs are still missing, record the reason and stop.

| Missing fields | Public reference |
| --- | --- |
| `turn20`, `turn250`, `turn_lag7`, `turn_std20`, `turn_corr20` | §6.5 BaoStock daily `turn` is already a percentage. Use actual daily turnover and align it with adjusted prices before calculating correlation. Keep `tradestatus` and verify the strategy's suspension treatment. |
| `ps`, `pcf` | §6.5 `psTTM` and `pcfNcfTTM`. Use `peTTM`, `pbMRQ`, `isST` and `tradestatus` from the same source for historical valuations, ST flags and trading status. |
| `div_yield` | §4.4 Eastmoney distribution history. Use implemented gross cash dividends over 12 months by ex-date. Verify per-share payouts and the eligible share count against the final terms. Divide total cash paid by that day's total market cap and express as a percentage. |
| `float_shares`, `industry` | §6.3 current tradable shares and industry. Divide shares by 100 million. Use share records known on the historical date and contemporaneous industry codes from one classification such as Shenwan (§6.7). |
| `roe`, `gross_margin`, `net_margin`, `assets`, `liabilities` | §6.1 financial snapshots and §6.4 Sina statements. Match reports by disclosure date. Check ROE and margin definitions. Use CNY for assets and liabilities. |
| `sales_yoy`, `profit_yoy`, `q_profit_yoy`, `q_sales_yoy` | §6.4 income statements. Check cumulative revenue and profit attributable to the parent. Compare matching year-to-date periods or individual quarters with a year earlier. Derive a quarter from consecutive cumulative reports within one year. |
| `profit_ttm`, `ocf_ttm`, `ocf_margin` | §6.4 income and cash flow statements available on the date. Reconstruct trailing 12-month parent-attributable profit and net operating cash flow in CNY. Divide the latter by revenue for the same period to get the margin as a fraction. |
| `sales_growth242`, `profit_growth242`, `ocf_growth242` | §6.4 statements and §12.4 trading calendar. Build trailing figures independently with information available at each date. Divide the change by the absolute value 242 sessions earlier and express as a percentage. |

Rebuild historical snapshots as of the research date using that day's TongdaXin archive (§1.3) and then-known listing status, shares, valuations and reports. Never backfill today's snapshot, stock name or industry. Record reporting period and first public availability separately. If the public sources cannot establish the disclosure date, leave the affected fields missing.
