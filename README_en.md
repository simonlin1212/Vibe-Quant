<p align="center"><a href="README.md">简体中文</a> | <b>English</b> | <a href="README_ko.md">한국어</a></p>
<h1 align="center">Vibe-Quant</h1>
<p align="center">
  <b>Download Vibe-Quant and turn your AI Agent into your personal quant researcher.</b><br>
  V1.4 · Chinese A-shares and ETFs · Offline examples · Data cleaning · Multi-factor screening · Daily backtests · Community research
</p>
<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Personal%20Use%20Only-1778B6.svg" alt="Personal noncommercial use only"></a>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3572A5.svg" alt="Python 3.9+">
  <a href="https://github.com/simonlin1212/Vibe-Quant/stargazers"><img src="https://img.shields.io/badge/Star_on-GitHub-24292F.svg" alt="Star on GitHub"></a>
  <a href="strategies/README.md"><img src="https://img.shields.io/badge/strategies-42-008D83.svg" alt="42 strategies"></a>
  <a href="docs/backtest_en.md"><img src="https://img.shields.io/badge/factors-66-007B74.svg" alt="66 factors"></a>
</p>
<p align="center">
  <a href="https://www.vibe-quant.com/"><b>Website</b></a> · <a href="https://www.vibe-quant.com/community/"><b>Community</b></a><br>
  <a href="#features">Features</a> · <a href="#quick-start">Quick start</a> · <a href="#ai-agents">AI agents</a> · <a href="#experiments">Experiments</a> · <a href="#historical-data">Historical data</a> · <a href="#discuss-results">Discuss results</a> · <a href="#contributing">Contributing</a> · <a href="CHANGELOG.md">Changelog</a>
</p>

<p align="center">
  <a href="https://www.vibe-quant.com/"><img src="assets/home.gif" width="100%" alt="Visit Vibe-Quant to see red and green candlesticks orbit a 3D globe"></a>
</p>

## Features

**Vibe-Quant lets your AI agent backtest Chinese A-share strategies on your computer.** Open the repository in Codex, Claude Code or WorkBuddy and describe your stock selection idea in plain language. Your agent can turn it into rules, run a backtest and explain the results. You can also adjust settings and explore the charts in your browser without writing code.

| Page | What you can do |
|---|---|
| **Data** | Fetch public daily prices for A-shares and ETFs or import your own CSV, update prices and review the data cleaning report. |
| **Strategies** | Browse [42 public strategies across 8 categories](strategies/README.md), including small caps, low-volatility dividend stocks and ETF rotation. Inspect the rules, run a backtest or copy a task for your agent. |
| **Factors** | Explore **66 built-in factors**. Check each formula, how many trading days it needs and which factors your data supports. |
| **Builder** | Choose a stock universe and industries, combine filters and set factor weights, portfolio size, position sizing, rebalancing frequency and trading costs. |
| **Report** | Compare the equity curve with a benchmark and review maximum drawdown, Calmar ratio, turnover, average cash and monthly returns. Inspect holdings, trades and reasons for unfilled orders. |

**Try a backtest with this prompt**

> Use the built-in synthetic data to backtest the low-volatility dividend strategy (VQ03) offline. Change only the rebalancing frequency. Compare monthly and weekly rebalancing in a single table showing total return, maximum drawdown, trade count and total fees.

![The local Vibe-Quant workbench showing an equity curve, drawdown and monthly returns on synthetic data](assets/workbench_en.png)

## Quick start

You need **Python 3.9 or later**. The app uses only the Python standard library. Once downloaded, the examples run offline without an account or a model API key.

The workbench follows your browser’s language on first use. Choose **简体中文 / English / 한국어** in the upper right. Your browser remembers your choice. Switching languages keeps your settings and backtest results intact. Command-line messages, standalone strategy documents and community posts are mainly in Chinese.

1. On GitHub, choose **Code → Download ZIP** and extract the archive, or clone the repository.
2. Double-click `启动.command` on macOS or `启动.bat` on Windows. Alternatively, run the following command from the directory containing `vibe_quant`.

```bash
python3 -m vibe_quant ui
```

On Windows, replace `python3` with `py -3` in the examples. The default address is [127.0.0.1:8765](http://127.0.0.1:8765/). Keep the terminal open while you work. Press Ctrl+C to stop the server.

**Check your first trade.** Select **Synthetic demo** at the top. Open **Strategies** and enter `VQ01` in the search box. Select **Small-cap mean reversion**, then click **Backtest current data**. Once it finishes, go to **Report** → **Holdings and trades** → **Trades**. With the default settings, the first row should match this one.

| Signal date | Simulated trade date | Fictional ticker | Side | Shares | Price (CNY) | Fees (CNY) |
|---|---|---|---|---:|---:|---:|
| 2021-12-27 | 2021-12-28 | 990005 | Buy | 2,800 | 8.76 | 7.36 |

The strategy uses the previous session’s closing data to generate the signal and simulates a fill at the next open. Check **Unfilled** to find out why an order did not go through. [Walkthrough](docs/start.md) · [Execution and valuation](docs/backtest_en.md)

## AI agents

[Agent guide](AGENTS_en.md) · [Main skill](SKILL_en.md) · [Claude Code entry point](CLAUDE.md) · [Local API](docs/api_en.md) · [Data sources](docs/data_en.md)

Open the repository in Codex, Claude Code or WorkBuddy and give your agent the following task. The browser, command line and agent all use the same backtest engine.

> Read AGENTS_en.md first. Run the VQ01 single-day screen and historical backtest offline using only synthetic data. Set 990005 as an existing holding in the single-day screen. Explain which stocks qualify and which one drops out. Then check the signal date, trade date and fees for the first trade in the historical backtest. Describe the two samples separately. Answer in English and include the link to the strategy’s community thread. Do not access the network or place orders.

The [6 agent workflows](AGENTS_en.md) cover [strategy design](skills/strategy-builder/SKILL_en.md), [strategy review](skills/strategy-review/SKILL_en.md), [backtest analysis](skills/backtest-analysis/SKILL_en.md), [parameter comparisons](skills/strategy-optimizer/SKILL_en.md), [volume analysis](skills/daily-review/SKILL_en.md) and [factor research](skills/factor-research/SKILL_en.md). To check the output yourself, run these commands.

```bash
python3 -m vibe_quant show 1
python3 -m vibe_quant demo 1
python3 -m vibe_quant backtest --strategy 1 --data demo
```

`show` lists the rules, required fields and discussion link. `demo` screens 180 fictional stocks at a single close, or 13 fictional ETFs for VQ42. `backtest` uses a separate history of 30 fictional stocks and 8 fictional ETFs across 780 simulated weekdays to evaluate the selected period. The samples are generated independently. A matching ticker does not link positions across the two runs.

## Experiments

The [42 public strategies](strategies/README.md) fall into eight groups covering price and volume, small caps, dividends, low volatility and risk controls, value, multi-factor portfolios, quality growth, and ETF rotation. Each card documents the universe, filters, rankings, position sizes and rebalancing rules, with commands and a link to the discussion or the source of the rules.

| Research question | Strategy | Community study |
|---|---|---|
| How do existing positions change the selection? | [VQ01 Small-cap mean reversion](strategies/VQ01.md) | [Retention rules](https://www.vibe-quant.com/community/?post=53) |
| How much does more frequent rebalancing cost? | [VQ03 Monthly dividend and low-volatility strategy](strategies/VQ03.md) | [Dividends and volatility](https://www.vibe-quant.com/community/?post=51) |
| How do you combine earnings yield and book-to-market rankings? | [VQ06 Value using EP + BP](strategies/VQ06.md) | [Value portfolio](https://www.vibe-quant.com/community/?post=48) |
| How much of each ETF do you buy once three are selected? | [VQ42 Monthly momentum rotation across 13 ETFs](strategies/VQ42.md) | [Source of the rules](https://www.joinquant.com/post/47208) |

![Strategy library with screening rules, data requirements, study periods and a link to the discussion](assets/library_en.png)

### VQ01 · Why the stock ranked 5th stays

On macOS or Linux, save the single-day sample, then rerun the screen with the 5th-ranked stock already in the portfolio. On Windows, ask your agent to save the first Python command’s output as UTF-8. Check that `local/case.json` does not already exist before redirecting output to it.

```bash
mkdir -p local
python3 -m vibe_quant demo 1 --rows > local/case.json
python3 -m vibe_quant run 1 --input local/case.json --held 990005
```

Of the 180 stocks, 177 pass the initial filters. The strategy takes the 8 smallest by free-float market capitalization and ranks them by deviation from the 20-day moving average, lowest first. With an empty portfolio, the 4th-ranked stock, `990002`, gets a slot. If you already hold `990005`, its rank of 5 is within the top 8, so it keeps one of the 4 slots and displaces `990002`. Check `rank` and `retained` in `selected`.

### VQ03 · What does weekly rebalancing cost?

In **Builder**, use **Load JSON** to open the [monthly](examples/vq03-monthly.json) and [weekly](examples/vq03-weekly.json) configurations one at a time. Select **Run backtest** after loading each file, or use the two commands below. Only `frequency` changes.

```bash
python3 -m vibe_quant backtest --config examples/vq03-monthly.json
python3 -m vibe_quant backtest --config examples/vq03-weekly.json
```

| Synthetic test period | Rebalance frequency | Scheduled decisions | Simulated trades | Total fees (CNY) |
|---|---|---:|---:|---:|
| 2022-01-03 to 2022-12-28 | Monthly | 12 | 18 | 102.26 |
| 2022-01-03 to 2022-12-28 | Weekly | 52 | 36 | 214.27 |

Weekly rebalancing cost an extra **CNY 112.01** in this run. A scheduled review can leave every holding unchanged or trigger several trades. Find the first date when the portfolios differed, then compare the fees around that date.

You can also choose the weekday used for selection. Changing only `frequency` to `weekly-wed` gives 36 fills and CNY 214.00 in fees. `weekly-thu` gives 42 fills and CNY 251.79. If a rule's result shifts sharply with the weekday, suspect luck first.

These settings can also change the result. For stock strategies, all are off by default.

| Setting | Effect |
|---|---|
| `"sizing": "picks"` | When too few stocks qualify, split equity by the number selected. By default, unfilled places stay in cash |
| `"retry_sells": true` | Keep trying every session to sell a holding blocked by a limit-down or suspension. By default, it waits for the next rebalance |
| `"sizing": "epo"` | For ETF strategies only. Sizes each holding from its last 1,199 daily returns. This is the default for VQ42 |
| `"industries": ["示例软件"]` | Limit a custom strategy to these industries. `示例软件` (sample software) is a label in the synthetic data. Real data must include daily industry labels, which prices fetched from public sources do not have |

Adding `"sizing": "picks"` to the monthly configuration cuts average cash from 69.7% to 6.8%. Total return rises from 3.38% to 13.95%, and maximum drawdown widens from 8.29% to 24.83%. [Settings](docs/backtest_en.md) · [More experiments](docs/lab.md) · [Video exercises](videos/README.md)

### VQ42 · Holding 3 of 13 ETFs each month

On the first trading day of each month, the strategy picks the three cross-asset ETFs with the strongest and steadiest gains over the last 34 sessions. It then sizes them with EPO (Enhanced Portfolio Optimization), which weighs average returns, volatility and correlation together. The rules come from a [public post on the JoinQuant forum](https://www.joinquant.com/post/47208) (in Chinese). The code here was written from scratch.

```bash
python3 -m vibe_quant backtest --strategy 42 --data demo
```

The ETFs in the synthetic example are fictional and only show how the strategy runs. The table below is a historical backtest on real daily prices from 2019-08-30 to 2026-12-21, after costs of 0.1% per side. It is not live trading, and this strategy has no research period.

| Portfolio | Annualized return | Maximum drawdown |
|---|---:|---:|
| VQ42 | 28.06% | 29.87% |
| The same 13 ETFs, equally weighted | 7.34% | 32.76% |
| CSI 300 ETF | 2.49% | 42.12% |

**Read these figures with caution.** The 13 ETFs were chosen with hindsight. With the same rules and every ETF listed at the time, the annualized return from 2013-10-31 to 2026-11-13 is 10.9% and the maximum drawdown is 61.1%. A single telecom ETF earned 52.5% of the net profit. Without 2025, the total return falls from 510.0% to 237%. [Full rules, download command and results by period](strategies/VQ42.md)

## Historical data

You can run every strategy offline with the built-in synthetic data. Before using historical market data, check the stock universe, date range and required fields against the strategy card, then review the cleaning report on the **Data** page.

| Source | What you can do | What to check |
|---|---|---|
| Synthetic example | Run all 42 templates offline | All stocks, ETFs and prices are fictional |
| [A-Stock-Data](https://github.com/simonlin1212/a-stock-data) public daily bars | Request 1–20 Shanghai or Shenzhen A-shares or ETFs for 120–640 sessions at a time, or up to 3,200 sessions when every code is an ETF | Coverage may be shorter. Historical special treatment (ST) flags, market caps and financial data may be missing |
| [Local CSV](docs/history_en.md) | Merge rows by ticker and date, add historical fields, industries or custom factors | Use only information available on the signal date. Never fill past observations with a current snapshot |
| [Single-day screen](docs/data_en.md) | `fetch` covers 15 strategies directly. The other 26 need additional fields. VQ42 runs on daily history only and has no single-day fetch | A complete snapshot does not guarantee a complete time series |

**Fetching data requires a network connection.** The data providers receive the tickers you select. The example tickers are test inputs. The repository includes the download and cleaning tools. You obtain the market data locally. The default storage directory for data and saved strategies is `~/.vibe-quant`.

```bash
python3 -m vibe_quant data list
python3 -m vibe_quant data fetch --codes 600519,000001,600036 --count 360
```

Replace `DATASET_ID` with the returned `dataset.id`. The [price and volume example](examples/price-volume.json) explicitly disables the ST filter. To exclude stocks under special treatment, supply the daily flags and enable the filter. Choose a new filename for the export.

```bash
python3 -m vibe_quant backtest --config examples/price-volume.json --data DATASET_ID
python3 -m vibe_quant data export --dataset DATASET_ID --out cleaned.csv
```

For an exact replay, keep the original dataset and the JSON from **Export settings**. The file contains the local dataset ID and excludes the price history. The CSV lets you inspect individual rows but may omit part of the trading calendar. [Fields and units](docs/factors_en.md) · [CLI and local API](docs/api_en.md)

## Discuss results

In **Report**, click **Copy summary**. Review the text and open **Discussion**. For VQ03 you could ask, “With 52 scheduled reviews and 36 trades, which review dates left the portfolio unchanged?” Include the test period, the one setting you changed and the date of your observation.

Anyone can browse the [community](https://www.vibe-quant.com/community/). Sign in to post or reply. The app never publishes posts or uploads holdings automatically. Remove account information, positions, local paths and dataset IDs before sharing. [Getting started](https://www.vibe-quant.com/learn/) · [Interactive review](https://www.vibe-quant.com/agents/)

## Contributing

| Area | Source |
|---|---|
| Data collection and cleaning | [Daily history](vibe_quant/history.py) · [Import and export](vibe_quant/data_io.py) |
| Strategies and factors | [Catalog](vibe_quant/catalog.json) · [Screening and ranking](vibe_quant/rules.py) · [Indicators](vibe_quant/indicators.py) |
| Simulation and trade records | [Signals and reports](vibe_quant/backtest.py) · [Fills and fees](vibe_quant/execution.py) |
| Local app | [Browser interface](vibe_quant/ui/) · [Local server](vibe_quant/server.py) |

Run the [offline tests](tests/) from the project root before submitting changes. For bug reports, include the shortest steps that reproduce the issue on synthetic data. See the [contribution guide](CONTRIBUTING.md).

```bash
python3 -m unittest discover -s tests
```

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for the version history.

## Disclaimer

This project is for research and simulation. It does not connect to a broker, place live orders or provide investment advice. The portfolio and benchmark use unadjusted prices for valuation. For stocks, account for cash dividends, bonus shares and splits separately. ETF splits and distributions are included through the price adjustment ratio, with distributions reinvested at the ex-dividend price free of charge.

VQ01 to VQ41 are the 41 of 60 tested strategies that the community published after selecting those with positive annualized returns in the research, validation and holdout periods. Using the holdout for selection introduces selection bias and prevents it from serving as an independent test. VQ42 is not part of that study. It has no research period, and its ETFs were chosen with hindsight. Local synthetic examples demonstrate the rules. Historical and simulated results do not predict future performance.

## License

This version uses the custom [Vibe-Quant Personal Noncommercial License 1.0](LICENSE).

- **Free for personal use.** You may use an AI agent to study, modify the code, run backtests and make investment decisions with your own money. Returns on your own investments do not by themselves count as commercial use. You may share your own research findings and backtest summaries for free.
- **No commercial use without separate written permission.** This includes internal use by companies or institutions, managing clients’ funds, reselling the software, offering it as a service or selling trading signals. The restrictions also apply to modified versions.

See [LICENSE](LICENSE) for the terms on copying, forking and sharing. For other uses, contact the author below.

**Author:** Simon Lin · X [@linsizhen](https://x.com/linsizhen) · Email: [simonlin0423@gmail.com](mailto:simonlin0423@gmail.com)
