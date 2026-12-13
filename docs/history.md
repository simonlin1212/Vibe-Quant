**简体中文** · [English](history_en.md) · [한국어](history_ko.md)

# 历史日线与 CSV 数据

合成演示包含 30 只虚构股票、780 个工作日，日期为 2020-01-02 到 2022-12-28。股票代码以 `99` 开头，价格、财务、ST、成交量和涨跌停均为模拟数据。这个样本已有各公开策略需要的逐日基础字段，滚动指标由实验台按信号日向前计算。

## 公开历史取数

`history.fetch(codes, count=360, previous=None)` 接收 1 到 20 只自选沪深 A 股和 120 到 640 根的历史窗口。原价、后复权价和成交量来自腾讯日线。市场交易日用上证综指日线确认，有疑似滞后时核对深交所交易日历。当天日线从北京时间 15:31 起纳入。上市较晚、停牌或行情未覆盖时，报告会说明实际历史长度和缺日情况。 [A-Stock-Data 3.10.5，§1.2、§12.4](https://github.com/simonlin1212/a-stock-data/blob/0121f1ed0fa44025c13f96cb8b03062b31fc3938/SKILL.md)

公开日线保留未复权与后复权两套开、高、低、收价格。乖离率等滚动指标使用复权序列，模拟买卖和组合估值使用原价。V1.1 不自动处理现金分红和送转，跨除权除息日的结果可能有偏差。详见[回测口径](backtest.md)。

更新时，系统逐日核对新旧数据重叠区间的原价、复权价和成交量。没有重叠或来源改订历史时，停止合并并保留原数据。传入 `previous` 追加时保留自填因子和其他股票记录。本机网页会用新编号保存更新后的数据，旧编号仍可用于原策略复算。

真实数据集保留已核实的市场交易日历。即使某只股票当天没有行情，该交易日仍计入指标窗口。更新行情或补充 CSV 时会保留旧日历。新导入的 CSV 和合成数据只从已有行情行取得日期。

成交量统一为股，主板和创业板由手乘 100，保留源端精度。`age` 在未提供确切上市天数时使用截至该日已取得的成交日数作为下限。腾讯日线缺少历史 ST、成交额和财务估值时，这些字段保留为空。历史研究使用当日已知值，补数方法和字段单位见数据说明。 [公开字段来源](data.md) · [因子口径](factors.md)

## CSV 导入

已有行情文件可用 `history.import_csv(text, name="CSV 导入", previous=None)` 导入。用 UTF-8，第一行写列名，`code` 保留六位数字，`date` 写 `YYYY-MM-DD`。新增历史行须包括以下列。

```csv
code,date,open,high,low,close,adj_close,volume
```

OHLC 为未复权价，`adj_close` 填同一基准的复权收盘价。若有复权开、高、低价，`adj_open`、`adj_high`、`adj_low` 一起填写。股数用非负整数，成交额用元。`board` 可由真实股票代码识别。`st` 写 `true`、`false` 或留空。`benchmark_only=true` 的指数行可用于基准，仍需提供完整行情。确认了交易所参考价或当日限价时，可填写 `preclose`、成对的 `limit_up` 和 `limit_down`，或明确 `no_price_limit=true`。 [涨跌幅、换手率及其他因子单位](factors.md)

补充已有行时，只需在 CSV 放 `code`、`date` 和要补的字段列，例如 `amount`、`st`、`pe`、`float_cap` 或 `custom_value`。空单元格保留原值，`custom_` 列须为数值。重复键的相同记录或互补字段会合并，冲突时报出代码、日期和列名。导入会按日期与代码排序，拒绝未结束的交易日、非有限数值、无效价格和成交状态冲突。休市日请按公开交易日历核对。

例如，让 Agent 用已有日线计算一个名为 `custom_discount` 的数值因子。每个交易日只使用截至当天的最近 20 个复权收盘价，取当日复权收盘价除以这 20 个价格的均值，再减 1。上市不足 20 日或区间缺数据时留空。把 `code,date,custom_discount` 三列存为 CSV，选择「补充到当前数据集」。导入后在「因子库」搜索 `custom_discount`，替换默认排序因子。同一份股票池、相同方向和日期下，成交记录应与内置的 20 日均线乖离一致。

## 报告

| 字段 | 含义 |
| --- | --- |
| `row_count`、`code_count`、`session_count` | 实际行数、证券数、有记录的日期数。 |
| `start_date`、`end_date`、`market_end_date` | 数据首末日与真实行情取数时核对的市场末日。 |
| `duplicate_rows`、`reordered`、`added_rows`、`updated_rows` | 本次合并的 CSV 重复数、原顺序是否需要调整、增加或补值的行数。 |
| `missing_rows`、`missing_fields`、`no_trade_rows` | 根据观察到的交易日及可用市场日历统计的缺行、空值及明确零成交的行数。缺行原因需另行核实。 |
| `adjustment`、`imported_fields`、`warnings` | 真实行情和合成演示的复权基准、曾由增量 CSV 补入的列、取数或清洗情况。 |

`history.demo()`、`history.fetch(...)` 和 `history.import_csv(...)` 均返回可序列化的数据集，含 `id`、`name`、`source`、`rows`、`calendar`、`report`。`calendar` 是去重并按日期升序排列的 ISO 日期列表。三个接口在内存中生成结果，文件保存由实验台负责。
