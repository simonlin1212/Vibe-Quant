[简体中文](api.md) · **English** · [한국어](api_ko.md)

# Vibe-Quant V1.4 local API

Run commands from the repository root with Python 3.9 or later.

```bash
python3 -m vibe_quant ui
python3 -m vibe_quant ui --port 8766 --no-browser
python3 -m vibe_quant backtest --strategy 12 --data demo
python3 -m vibe_quant backtest --config exported-strategy.json
python3 -m vibe_quant backtest --config strategy.json --data quotes.csv
```

The default address is `http://127.0.0.1:8765/`. Choose either `--strategy` or `--config`. With a strategy ID from 1 to 42, specify `--data` as `demo`, a local dataset ID or a UTF-8 CSV path. A workbench export contains both `dataset` and `config`. A file with parameters alone requires `--data`. To use an export with a different dataset, check the dates first and pass the parameters alone with the new `--data` value. The shortcut `backtest --data demo` runs strategy 1.

## Manage historical data from the command line

| Command | Purpose |
| --- | --- |
| `python3 -m vibe_quant data list` | List the demo and local dataset summaries. |
| `python3 -m vibe_quant data fetch --codes 600519,000001 --count 360` | Fetch public daily bars for selected stocks, clean them and save a local dataset. Add `--previous ID` to check and extend an existing version. |
| `python3 -m vibe_quant data import --file quotes.csv` | Read a local UTF-8 CSV. Add `--previous ID` to supplement an existing dataset by code and date. |
| `python3 -m vibe_quant data export --dataset ID --out clean.csv` | Write daily bars and available factors to a new CSV. Use `demo` to inspect the example. |

Replace `ID` with an identifier from `data list`. Fetch, import and export return a `dataset` summary with `id` and `report`. Fetch and import save new versions, so old IDs remain available for replay. Import and export use local files only. Export requires a path that does not already exist.

The workbench and CLI share column names and export UTF-8 CSV with a BOM. Import `code` as text in spreadsheets to preserve six digits. Formula-like text gets a text prefix. Missing cells stay blank. You can reimport real bars. Any inferred listing age is recalculated on import. Keep the local dataset ID for exact reproduction, since the dataset retains the full calendar and source. The `demo` CSV uses only synthetic codes starting with `99` for checking sample bars and factors.

## Local HTTP API

| Request | Input | Success |
| --- | --- | --- |
| `GET /api/state?dataset=demo` | Query `dataset`, default `demo` | Product and version, dataset summaries, active data, saved strategies, factors, industry names and templates |
| `GET /api/demo?strategy=1` | Built-in `strategy` ID, 1 to 42 | One synthetic daily screen with `source` set to `synthetic` |
| `GET /api/data.csv?dataset=demo` | Query `dataset` with `demo` or a local ID | Daily bars and available factors as UTF-8 CSV |
| `POST /api/fetch` | `codes` array of six-digit stock or ETF tickers, `count` of 120–640 trading days (default 360, up to 3,200 when every code is an ETF), optional `previous` dataset ID | `dataset` summary |
| `POST /api/import` | CSV `text`, dataset `name` and optional `previous` ID | `dataset` summary |
| `POST /api/strategy` | `name`, `config` object and optional `dataset` ID | `strategy` with `id`, `name`, `config` and the dataset ID saved with it |
| `POST /api/backtest` | `dataset` ID and `config` object | Same backtest result as the CLI |

`config` accepts optional settings including `frequency`, `sizing`, `retry_sells` and `industries`. See [backtest rules](backtest_en.md) for their values. `industries` in `/api/state` lists every industry name in the active dataset, or an empty list when it has none.

Dataset summaries include source, dates, row count, tickers and a cleaning report. Updates get new IDs so earlier versions can be replayed. Datasets and strategies live in `~/.vibe-quant` by default. Use `VIBE_QUANT_HOME` to choose another directory outside the source tree.

The Host must match the local service port. Browser requests must use the same origin. Local CLI requests may omit Origin. Writes use `application/json` with an 8 MiB limit. Names can contain up to 80 characters. Errors include `ok: false` and a Chinese `error` message. Successful JSON responses include `ok: true`. Price downloads require user action. CSV files, strategies and backtest results stay local.
