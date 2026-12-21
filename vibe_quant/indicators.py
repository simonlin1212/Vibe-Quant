"""Point-in-time factors over the sessions supplied in a daily history panel."""

import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from statistics import fmean, pstdev
from typing import Optional

from . import rules


@dataclass(frozen=True)
class Factor:
    label: str
    group: str
    window: int
    description: str
    operation: str = "raw"
    field: str = ""


FACTORS = {
    "open": Factor("未复权开盘价", "价格", 1, "当日未复权开盘价，元"),
    "high": Factor("未复权最高价", "价格", 1, "当日未复权最高价，元"),
    "low": Factor("未复权最低价", "价格", 1, "当日未复权最低价，元"),
    "close": Factor("未复权收盘价", "价格", 1, "当日未复权收盘价，元"),
    "change": Factor("日涨跌幅", "价格", 2, "当日涨跌幅百分数，缺原值时用相邻复权收盘计算", "change"),
    "volume": Factor("成交股数", "成交", 1, "当日成交股数"),
    "amount": Factor("成交额", "成交", 1, "当日真实成交额，元"),
    "turn": Factor("日换手率", "换手", 1, "当日换手率，百分数"),
    "turn_lag7": Factor("7 个交易日前换手率", "换手", 8, "交易日历中往前第 7 天的换手率", "lag", "turn"),
    "turn_std20": Factor("20 日换手波动", "换手", 20, "日换手率的总体标准差", "std", "turn"),
    "vol500_5": Factor("500 日五日收益波动", "波动", 505, "500 个五日复权收益率的总体标准差", "vol5d"),
    "pv_corr60": Factor("60 日量价背离", "成交", 61, "复权价格比与 ln(1 + 成交股数比) 的相关系数", "pv_corr"),
    "turn_corr20": Factor("20 日价格换手相关", "换手", 20, "复权收盘价与换手率的相关系数", "turn_corr"),
}

for days in (5, 10, 20, 60):
    FACTORS[f"bias{days}"] = Factor(f"{days} 日均线乖离", "价格", days, "复权收盘价 ÷ 窗口均价 − 1", "bias")
for days in (5, 10, 20, 60, 120, 250):
    FACTORS[f"ret{days}"] = Factor(f"{days} 日累计收益", "价格", days + 1, "复权收盘价相对窗口首日的收益率", "return")
for days in (5, 10, 20, 60, 120, 240, 250):
    FACTORS[f"vol{days}"] = Factor(f"{days} 日波动率", "波动", days + 1, "复权日收益率的总体标准差", "vol")
for days in (5, 10, 15, 20, 60):
    FACTORS[f"volume{days}"] = Factor(f"{days} 日日均成交股数", "成交", days, "窗口内成交股数的平均值", "mean", "volume")
for days in (5, 20, 60):
    FACTORS[f"amount{days}"] = Factor(f"{days} 日日均成交额", "成交", days, "真实日成交额的平均值，元", "mean", "amount")
for days in (20, 250):
    FACTORS[f"turn{days}"] = Factor(f"{days} 日平均换手率", "换手", days, "日换手率的平均值，百分数", "mean", "turn")
for days in (20, 40):
    FACTORS[f"range{days}"] = Factor(f"{days} 日价格区间", "价格", days, "最高复权价 ÷ 最低复权价", "range")

FACTORS["trend34"] = Factor(
    "34 日趋势强度", "价格", 34, "对数复权收盘价按日回归，(e^(斜率 × 250) − 1) × R²", "trend")

for key, label in {
    "cap": "总市值", "float_cap": "流通市值", "float_shares": "流通股本",
    "pe": "滚动市盈率", "pb": "市净率", "ps": "滚动市销率", "pcf": "市现率",
    "div_yield": "股息率", "roe": "净资产收益率", "gross_margin": "毛利率", "net_margin": "净利率",
    "ocf_margin": "经营现金流与营收之比", "sales_yoy": "累计营收同比", "profit_yoy": "累计归母净利润同比",
    "q_sales_yoy": "单季营收同比", "q_profit_yoy": "单季归母净利润同比", "assets": "总资产",
    "liabilities": "总负债", "profit_ttm": "近一年归母净利润", "ocf_ttm": "近一年经营现金流净额",
    "sales_growth242": "营收 242 日变化率", "profit_growth242": "归母净利润 242 日变化率",
    "ocf_growth242": "经营现金流 242 日变化率",
}.items():
    FACTORS[key] = Factor(label, "财务与估值", 1, "读取信号日随数据提供的数值，单位见 factors.md")

_INTERNAL = set(rules.BASE_FIELDS) | {
    "adj_close", "adj_open", "adj_high", "adj_low", "preclose", "limit_up", "limit_down",
    "no_price_limit", "benchmark_only", "trade_status", "industry",
}


def number(value) -> Optional[float]:
    if type(value) not in (int, float):
        return None
    try:
        value = float(value)
    except OverflowError:
        return None
    return value if math.isfinite(value) else None


def positive(value) -> Optional[float]:
    value = number(value)
    return value if value is not None and value > 0 else None


def traded(row: dict) -> bool:
    return (row["volume"] > 0 and row.get("trade_status") != "no_trade")


def adjusted_price(row: dict, field: str) -> Optional[float]:
    key = f"adj_{field}"
    if key in row and row[key] is not None:
        return positive(row[key])
    if field == "close":
        return None
    adjusted, close, raw = (positive(row.get(name)) for name in ("adj_close", "close", field))
    if adjusted is None or close is None or raw is None:
        return None
    return positive(adjusted / close * raw)


def _correlation(xs: list[float], ys: list[float]) -> Optional[float]:
    x_mean, y_mean = fmean(xs), fmean(ys)
    x = [value - x_mean for value in xs]
    y = [value - y_mean for value in ys]
    x_size, y_size = math.hypot(*x), math.hypot(*y)
    if x_size == 0 or y_size == 0:
        return None
    return max(-1.0, min(1.0, math.fsum(a / x_size * (b / y_size) for a, b in zip(x, y))))


def _trend(prices: list[float]) -> Optional[float]:
    """Annualized growth of the log-price regression line, scaled by how well the line fits."""
    if min(prices) == max(prices):
        return 0.0
    logs = [math.log(price) for price in prices]
    middle, average = (len(logs) - 1) / 2, fmean(logs)
    spread = math.fsum((day - middle) ** 2 for day in range(len(logs)))
    cross = math.fsum((day - middle) * (value - average) for day, value in enumerate(logs))
    total = math.fsum((value - average) ** 2 for value in logs)
    try:
        return math.expm1(cross / spread * 250) * min(1.0, cross * cross / (spread * total))
    except OverflowError:
        return None


class History:
    def __init__(self, dataset: dict):
        if not isinstance(dataset, dict) or dataset.get("source") not in ("synthetic", "astock", "import"):
            raise ValueError("数据集须标明 synthetic、astock 或 import 来源")
        if not isinstance(dataset.get("rows"), list) or not dataset["rows"]:
            raise ValueError("数据集缺历史行情行")
        calendar = dataset.get("calendar", [])
        if not isinstance(calendar, list):
            raise ValueError("calendar 须为 YYYY-MM-DD 交易日列表")

        self.synthetic = dataset["source"] == "synthetic"
        self.by_date = defaultdict(dict)
        self.symbols = {}
        self.factors = dict(FACTORS)
        self._stock_dates = set()
        self._cache = {}
        now = datetime.now(rules._CHINA_TIME)
        for index, row in enumerate(dataset["rows"], 1):
            self._add_row(index, row, now)
        if not self._stock_dates:
            raise ValueError("数据集没有可用于选股的行情")
        for value in calendar:
            session = date.fromisoformat(rules._row_date({"date": value}, "calendar", now))
            self.by_date.setdefault(session, {})
        self.sessions = sorted(self.by_date)

    def _add_row(self, index: int, row: dict, now: datetime) -> None:
        if not isinstance(row, dict) or not rules._valid_code(row.get("code")):
            raise ValueError(f"第 {index} 行须有六位数字代码")
        code = row["code"]
        session = date.fromisoformat(rules._row_date(row, code, now))
        if code in self.by_date[session]:
            raise ValueError(f"{session} {code}: 代码和日期重复")

        index_only = row.get("benchmark_only", False)
        if type(index_only) is not bool:
            raise ValueError(f"{session} {code}: benchmark_only 须为布尔值")
        if code.startswith("99") != self.synthetic:
            raise ValueError(f"{session} {code}: 合成代码须与数据集来源一致")
        if code in self.symbols and self.symbols[code] != index_only:
            raise ValueError(f"{session} {code}: 同一代码须始终作为股票或基准")
        self.symbols[code] = index_only

        volume = number(row.get("volume"))
        if volume is None or volume < 0:
            raise ValueError(f"{session} {code}: volume 须为非负成交股数")
        if not index_only:
            board, age, st = row.get("board"), row.get("age"), row.get("st")
            expected = rules._code_board(code, self.synthetic)
            if board not in rules.BOARDS or (expected and board != expected):
                raise ValueError(f"{session} {code}: board 与支持的证券板块不符")
            if type(age) is not int or age < 0:
                raise ValueError(f"{session} {code}: age 须为非负交易日数")
            if st is not None and type(st) is not bool:
                raise ValueError(f"{session} {code}: st 须为布尔值或缺失")
            self._stock_dates.add(session)
            for key, value in row.items():
                if key not in _INTERNAL and key not in self.factors and number(value) is not None:
                    self.factors[key] = Factor(key, "输入因子", 1, "读取信号日的同名数值字段")
        self.by_date[session][code] = {**row, "volume": volume}

    def stock_rows(self, index: int):
        return (row for row in self.by_date[self.sessions[index]].values() if not self.symbols[row["code"]])

    def row(self, index: int, code: str) -> Optional[dict]:
        return self.by_date[self.sessions[index]].get(code) if index >= 0 else None

    def value(self, index: int, code: str, key: str) -> Optional[float]:
        row = self.row(index, code)
        if row is None:
            return None
        supplied = row.get(key)
        if supplied is not None:
            return number(supplied)
        spec = self.factors.get(key)
        if spec is None or spec.operation == "raw" or index + 1 < spec.window:
            return None
        cache_key = (index, code, key)
        if cache_key not in self._cache:
            self._cache[cache_key] = number(self._calculate(index, code, spec))
        return self._cache[cache_key]

    def _calculate(self, index: int, code: str, spec: Factor) -> Optional[float]:
        operation = spec.operation
        start = index + 1 - spec.window
        if operation == "lag":
            row = self.row(start, code)
            return number(row.get(spec.field)) if row is not None else None
        rows = [self.row(i, code) for i in range(start, index + 1)]
        if any(row is None for row in rows):
            return None
        if operation in ("mean", "std"):
            samples = [number(row.get(spec.field)) for row in rows]
            if any(value is None or value < 0 for value in samples):
                return None
            return fmean(samples) if operation == "mean" else pstdev(samples)
        if operation == "range":
            highs = [adjusted_price(row, "high") for row in rows]
            lows = [adjusted_price(row, "low") for row in rows]
            if any(high is None or low is None or low > high for high, low in zip(highs, lows)):
                return None
            return max(highs) / min(lows)

        prices = [adjusted_price(row, "close") for row in rows]
        if any(price is None for price in prices):
            return None
        if operation == "bias":
            return prices[-1] / fmean(prices) - 1
        if operation == "trend":
            return _trend(prices)
        if operation in ("return", "change"):
            result = prices[-1] / prices[0] - 1
            return result * 100 if operation == "change" else result
        if operation in ("vol", "vol5d"):
            step = 1 if operation == "vol" else 5
            return pstdev([current / previous - 1 for current, previous in zip(prices[step:], prices)])
        if operation == "turn_corr":
            turns = [number(row.get("turn")) for row in rows]
            if any(turn is None or turn < 0 for turn in turns):
                return None
            return _correlation(prices, turns)

        volumes = [row["volume"] for row in rows]
        if any(volume <= 0 for volume in volumes[:-1]):
            return None
        steps = [math.log1p(new / old) for new, old in zip(volumes[1:], volumes)]
        price_steps = [new / old for new, old in zip(prices[1:], prices)]
        return _correlation(price_steps, steps)
