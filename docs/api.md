**简体中文** · [English](api_en.md) · [한국어](api_ko.md)

# Vibe-Quant V1.4 本机接口

在仓库根目录使用 Python 3.9 或更新版本。

```bash
python3 -m vibe_quant ui
python3 -m vibe_quant ui --port 8766 --no-browser
python3 -m vibe_quant backtest --strategy 12 --data demo
python3 -m vibe_quant backtest --config exported-strategy.json
python3 -m vibe_quant backtest --config strategy.json --data quotes.csv
```

界面默认地址为 `http://127.0.0.1:8765/`。`--strategy` 接受 1 至 42，须同时用 `--data` 指定合成示例 `demo`、已有数据集编号或 UTF-8 CSV 路径。`--strategy` 与 `--config` 二选一。界面导出的文件包含 `dataset` 和 `config`。使用只含策略参数的裸配置时，也须用 `--data` 选定数据集。带日期范围的导出文件要换数据集时，先核对区间，再用裸配置和 `--data` 指定本次数据集。`backtest --data demo` 仍可运行默认的策略 1。

## 命令行管理历史数据

| 命令 | 用途 |
| --- | --- |
| `python3 -m vibe_quant data list` | 列出合成示例与本机数据集摘要。 |
| `python3 -m vibe_quant data fetch --codes 600519,000001 --count 360` | 从公开接口取自选股日线，清洗后保存为本机数据集。可加 `--previous ID` 核对并追加旧版数据。 |
| `python3 -m vibe_quant data import --file quotes.csv` | 从本机读取 UTF-8 CSV。可加 `--previous ID` 按代码和日期补充旧版数据。 |
| `python3 -m vibe_quant data export --dataset ID --out clean.csv` | 将给定数据集的日线和已有因子写入新的 CSV。用 `demo` 可导出合成示例供核对。 |

用 `data list` 返回的编号替换 `ID`。取数、导入和导出都返回带 `id` 和 `report` 的 `dataset` 摘要。取数和导入各保存一个新版本，旧编号仍可用于复算。导入和导出仅访问本机文件，导出路径须指向尚未创建的文件。

网页和命令行使用同一套 CSV 列名，文件编码为带 BOM 的 UTF-8。`code` 原样保留六位数字，使用表格软件导入时可将此列设为文本。公式样文本会加文本前缀，缺数留空。CSV 可以再导入真实行情行，推算的上市天数在导入时重算。完整日历和来源随本机数据集保存，精确复算可使用原编号。`demo` CSV 内只包含 `99` 开头的合成代码，用于核对示例行情和因子。

## 本机 HTTP 接口

| 请求 | 输入 | 成功结果 |
| --- | --- | --- |
| `GET /api/state?dataset=demo` | 查询参数 `dataset`，默认 `demo` | 产品名称和版本、数据集摘要、当前数据、已保存策略、因子、行业名称和策略模板 |
| `GET /api/demo?strategy=1` | `strategy` 内置策略编号，1 至 42 | 单日合成样本的筛选结果，`source` 为 `synthetic` |
| `GET /api/data.csv?dataset=demo` | 查询参数 `dataset`，填写 `demo` 或本机数据集编号 | 日线和已有因子的 UTF-8 CSV |
| `POST /api/fetch` | `codes` 六位股票或 ETF 代码数组、`count` 120 至 640 个交易日（默认 360，全部是 ETF 时最多 3200）、可选 `previous` 旧数据集编号 | `dataset` 数据集摘要 |
| `POST /api/import` | `text` CSV 文本、`name` 名称、可选 `previous` 旧数据集编号 | `dataset` 数据集摘要 |
| `POST /api/strategy` | `name` 名称、`config` 策略参数对象、可选 `dataset` 数据集编号 | `strategy` 含 `id`、`name`、`config` 和随配置保存的数据集编号 |
| `POST /api/backtest` | `dataset` 数据集编号、`config` 策略参数对象 | 和命令行相同的回测结果 |

`config` 可选 `frequency`、`sizing`、`retry_sells`、`industries` 等参数，取值见[回测口径](backtest.md)。`/api/state` 的 `industries` 列出当前数据集里出现过的行业名称，没有行业数据时为空列表。

数据集摘要包含来源、起止日期、记录数、股票代码和清洗报告。更新会保存为新的本机数据集，方便按旧数据集编号复算。数据和策略保存在 `~/.vibe-quant`，也可用 `VIBE_QUANT_HOME` 指定源码目录之外的存储位置。

接口仅接受本机端口对应的 Host。同源浏览器可以访问，本机命令行可省略 Origin。写入请求使用 `application/json`，上限 8 MiB，名称最长 80 个字符。失败响应带 `ok: false` 和中文 `error`，成功的 JSON 响应带 `ok: true`。拉取行情由用户主动发起，CSV、策略和回测结果保存在本机。
