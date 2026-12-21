"""Run a reproducible daily backtest over a supplied historical dataset."""

import math
import operator
from bisect import bisect_left, bisect_right
from datetime import date, timedelta
from fractions import Fraction
from statistics import fmean, pstdev

from . import rules
from .allocation import epo_weights
from .execution import (
    ADJUSTMENT_WARNING, WEEKDAYS, Portfolio, adjustment_changed, cents, pick, share_change, signal_dates,
)
from .history import _is_fund
from .indicators import History, number, positive, traded


COMPARISONS = {**rules.COMPARISONS, "==": operator.eq, "!=": operator.ne}
FREQUENCIES = ("daily", "weekly", *WEEKDAYS, "monthly")
POSITIVES = rules.POSITIVE_SORT_FIELDS | {"open", "high", "low"}


class _Missing(ValueError):
    def __init__(self, key: str, message: str):
        super().__init__(message)
        self.key = key


def _iso_date(value, name: str) -> date:
    try:
        result = date.fromisoformat(value)
        if result.isoformat() == value:
            return result
    except (TypeError, ValueError):
        pass
    raise ValueError(f"{name} 须使用 YYYY-MM-DD")


def _catalog_frequency(policy: dict):
    cycle = policy["rebalance"]
    if cycle.startswith("每月"):
        return "monthly"
    if cycle.startswith("每周"):
        return "weekly"
    if cycle.startswith("每个"):
        return "daily"
    return int(cycle.split()[1])


def _integer(value, name: str, minimum: int) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} 须为不小于 {minimum} 的整数")
    return value


def _flag(value, name: str) -> bool:
    if type(value) is not bool:
        raise ValueError(f"{name} 须为布尔值")
    return value


def _industries(history: History, names) -> list[str]:
    if not isinstance(names, list) or any(not isinstance(name, str) or not name.strip() for name in names):
        raise ValueError("industries 须为行业名称列表")
    names = [name.strip() for name in names]
    if names:
        known = set(_industry_names(history))
        for name in names:
            if name not in known:
                raise ValueError(f"数据里没有行业 {name}")
    return names


def _industry_names(history: History) -> list[str]:
    return sorted({
        row["industry"].strip() for index in range(len(history.sessions)) for row in history.stock_rows(index)
        if isinstance(row.get("industry"), str) and row["industry"].strip()
    })


def _custom_specs(history: History, config: dict):
    filters = config.get("filters", [])
    ranks = config.get("ranks", [{"key": "bias20", "direction": "asc", "weight": 1}])
    if not isinstance(filters, list) or not isinstance(ranks, list):
        raise ValueError("filters 和 ranks 须为列表")
    parsed_filters, parsed_ranks = [], []
    for item in filters + ranks:
        if not isinstance(item, dict) or not isinstance(item.get("key"), str) or item["key"] not in history.factors:
            name = item.get("key") if isinstance(item, dict) else None
            raise ValueError(f"未识别因子 {name!r}")
    for item in filters:
        op, value = item.get("op"), number(item.get("value"))
        if not isinstance(op, str) or op not in COMPARISONS or value is None:
            raise ValueError(f"{item['key']}: 筛选须指定有效比较符和有限数值")
        parsed_filters.append((item["key"], op, value))
    for item in ranks:
        direction, weight = item.get("direction"), number(item.get("weight", 1))
        if direction not in ("asc", "desc") or weight is None or weight <= 0:
            raise ValueError(f"{item['key']}: 排序须指定 asc 或 desc 与正权重")
        parsed_ranks.append((item["key"], 1 if direction == "desc" else -1, weight))
    return parsed_filters, parsed_ranks


def _settings(history: History, config: dict) -> dict:
    if not isinstance(config, dict):
        raise ValueError("回测配置须为对象")
    sid = config.get("template", 0)
    if type(sid) is not int or not 0 <= sid <= 42:
        raise ValueError("template 须为 0 至 42 的整数")
    policy = rules._catalog()[sid - 1] if sid else {}
    fixed = {"codes", "min_pool"}
    if policy.get("codes"):
        fixed |= {"boards", "min_age", "exclude_st", "filters", "ranks"}
    if fixed & config.keys():
        raise ValueError(f"{'、'.join(sorted(fixed & config.keys()))} 由内置策略固定，不能在回测配置里改")
    frequency = config.get("frequency", _catalog_frequency(policy) if sid else "weekly")
    if frequency not in FREQUENCIES and (type(frequency) is not int or frequency <= 0):
        raise ValueError("frequency 须为 daily、weekly、weekly-mon 至 weekly-fri、monthly 或正整数")
    if sid:
        if config.get("industries"):
            raise ValueError("industries 只适用于 template=0 的自定义策略")
        boards, min_age, exclude_st = policy["boards"], policy["age"], policy["boards"] != ["etf"]
        filters, ranks, industries = [], [], []
        fields = [key for key in rules.required(sid) if key not in rules.BASE_FIELDS]
    else:
        boards = config.get("boards", ["main", "gem", "star"])
        if boards != ["etf"] and (not isinstance(boards, list) or not boards
                                  or any(board not in ("main", "gem", "star") for board in boards)):
            raise ValueError("boards 须列出至少一个有效板块，ETF 不能和股票板块放在一起")
        min_age = _integer(config.get("min_age", 20), "min_age", 0)
        exclude_st = _flag(config.get("exclude_st", True), "exclude_st") and boards != ["etf"]
        filters, ranks = _custom_specs(history, config)
        if boards == ["etf"] and config.get("industries"):
            raise ValueError("industries 只适用于股票，ETF 没有行业分类")
        industries = _industries(history, config.get("industries", []))
        fields = sorted({key for key, _, _ in filters + ranks})

    etf = boards == ["etf"]
    sizing = config.get("sizing", policy.get("sizing", "slots"))
    if sizing not in ("slots", "picks", "epo"):
        raise ValueError("sizing 须为 slots、picks 或 epo")
    if sizing == "epo" and not etf:
        raise ValueError("sizing=epo 只适用于 ETF 策略")
    settings = {
        "template": sid, "boards": boards, "industries": industries, "min_age": min_age, "exclude_st": exclude_st,
        "etf": etf, "codes": policy.get("codes", []), "min_pool": policy.get("min_pool", 1),
        "amount_floor": policy.get("amount_floor", 0), "frequency": frequency,
        "slots": _integer(config.get("slots", policy.get("slots", 4)), "slots", 1),
        "keep": _integer(config.get("keep", policy.get("keep", 8)), "keep", 0),
        "reweight": _flag(config.get("reweight", policy.get("reweight", sizing == "epo")), "reweight"),
        "sizing": sizing, "retry_sells": _flag(config.get("retry_sells", False), "retry_sells"),
        "filters": filters, "ranks": ranks, "fields": fields,
    }
    if sizing == "epo" and not settings["reweight"]:
        raise ValueError("sizing=epo 每次都按新仓位调整，reweight 须为 true")
    for key, default in (("capital", 100_000), ("commission", 0.0003), ("min_fee", 5),
                         ("stamp", 0 if etf else 0.0005), ("slippage", 0.0005)):
        value = number(config.get(key, policy.get(key, default)))
        if value is None or value < 0 or (key in ("commission", "stamp", "slippage") and value >= 1):
            raise ValueError(f"{key} 须为有效的非负数，费率与滑点须小于 1")
        settings[key] = value
    if cents(settings["capital"]) <= 0:
        raise ValueError("capital 须至少为 0.01 元")

    benchmark = config.get("benchmark", "equal")
    if benchmark != "equal" and (not rules._valid_code(benchmark) or benchmark not in history.symbols):
        raise ValueError("benchmark 须为 equal 或数据集已有的六位基准代码")
    settings["benchmark"] = benchmark
    return settings


def _span(history: History, config: dict, settings: dict) -> tuple[int, int]:
    days = history.sessions
    end = _iso_date(config["end"], "end") if "end" in config else days[-1]
    stop = bisect_right(days, end)
    if "start" in config:
        start = _iso_date(config["start"], "start")
        if start > end:
            raise ValueError("开始日期须早于或等于结束日期")
        first = bisect_left(days, start)
    else:
        earliest = max(1, bisect_left(days, end - timedelta(days=365)))
        first = _first_ready(history, settings, earliest, stop)
    if first >= stop:
        raise ValueError("区间内没有可回测交易日，须预留首个执行日前的历史交易日")
    if first == 0:
        raise ValueError("预热数据不足，首个执行日前至少需要一个历史交易日作为信号日")
    return first, stop


def _value(history: History, index: int, code: str, key: str, *, validate_prices: bool = False):
    if key == "industry":
        industry = history.row(index, code).get("industry")
        if isinstance(industry, str) and industry.strip():
            return industry
    else:
        value = history.value(index, code, key)
        if value is not None:
            if validate_prices and key in POSITIVES and value <= 0:
                raise ValueError(f"{history.sessions[index]} {code}: 因子 {key} 须为正")
            return value
    spec = history.factors.get(key)
    note = f"，须提供连续 {spec.window} 个所需交易日的历史数据或当日已计算值" if spec and spec.window > 1 else ""
    raise _Missing(key, f"{history.sessions[index]} {code}: 缺少可用因子 {key}{note}")


def _listed_rows(history: History, index: int, settings: dict) -> list[dict]:
    """One session's rows of the configured pool, suspended ones included."""
    fixed = set() if history.synthetic else set(settings["codes"])
    return [row for row in history.stock_rows(index)
            if row["board"] in settings["boards"] and (not fixed or row["code"] in fixed)]


def _universe(history: History, index: int, settings: dict) -> list[dict]:
    pool = []
    for row in _listed_rows(history, index, settings):
        if not traded(row) or row["age"] < settings["min_age"]:
            continue
        if settings["exclude_st"]:
            if row.get("st") is None:
                guidance = "" if settings["template"] else "，可为自定义策略显式关闭 ST 过滤后探索"
                raise _Missing("st", f"{row['date']} {row['code']}: 缺少当日 ST 状态{guidance}")
            if row["st"]:
                continue
        if settings["industries"]:
            if _value(history, index, row["code"], "industry").strip() not in settings["industries"]:
                continue
        pool.append(row)
    if settings["amount_floor"]:
        liquid = []
        for row in pool:
            amount = _value(history, index, row["code"], "amount20")
            if amount < 0:
                raise ValueError(f"{row['date']} {row['code']}: amount20 须为非负数")
            if amount >= settings["amount_floor"]:
                liquid.append(row)
        return liquid
    return pool


def _factor_values(history: History, index: int, pool: list[dict], settings: dict) -> dict[str, dict]:
    """Read the factors a strategy needs. A fund too young for them is left out, a stock stops the run."""
    values, missing = {}, None
    for row in pool:
        code = row["code"]
        try:
            values[code] = {key: _value(history, index, code, key, validate_prices=not settings["template"])
                            for key in settings["fields"]}
        except _Missing as error:
            if not settings["etf"]:
                raise
            missing = error
    if missing is not None and not values:
        raise missing
    return values


def _enough_listed(history: History, index: int, settings: dict) -> bool:
    """Count the pool's funds listed by this session. A suspended fund has no price that day but is still listed."""
    if settings["min_pool"] <= 1:
        return True
    listed = set()
    for past in range(index, -1, -1):
        listed.update(row["code"] for row in _listed_rows(history, past, settings))
        if len(listed) >= settings["min_pool"]:
            return True
    return False


def _first_ready(history: History, settings: dict, earliest: int, stop: int) -> int:
    missing = None
    for first in range(earliest, stop):
        index = first - 1
        try:
            pool = _universe(history, index, settings)
            if not pool or not _enough_listed(history, index, settings):
                continue
            _factor_values(history, index, pool, settings)
        except _Missing as error:
            if error.key == "st" or settings["industries"] and error.key == "industry":
                raise
            missing = error
            continue
        return first
    if missing is not None:
        raise missing
    return earliest


def _rank(history: History, index: int, pool: list[dict], settings: dict) -> list[str]:
    values = _factor_values(history, index, pool, settings)
    if settings["template"]:
        rows = [{**row, **values[row["code"]]} for row in pool if row["code"] in values]
        _, _, _, ranked, _ = rules._rank_snapshot(settings["template"], rows, synthetic=history.synthetic)
        return [stock.code for stock in ranked]

    scores = {}
    for code in values:
        if all(COMPARISONS[op](values[code][key], threshold) for key, op, threshold in settings["filters"]):
            scores[code] = 0.0
    if scores and settings["ranks"]:
        # Weights and average ranks become integers, so equal totals stay equal and ties fall back to the code.
        weights = [Fraction(str(weight)) for _, _, weight in settings["ranks"]]
        unit = math.lcm(*(weight.denominator for weight in weights))
        scores = dict.fromkeys(scores, 0)
        for (key, direction, _), weight in zip(settings["ranks"], weights):
            ranks = rules._average_ranks({code: direction * values[code][key] for code in scores})
            for code in scores:
                scores[code] += int(ranks[code] * 2) * int(weight * unit)
    return sorted(scores, key=lambda code: (-scores[code], code))


def describe(dataset: dict) -> dict:
    """Describe factors and templates supported on at least one signal snapshot."""
    history = History(dataset)
    available = {}
    for key, spec in history.factors.items():
        available[key] = any(
            history.value(index, row["code"], key) is not None
            for index in reversed(range(len(history.sessions)))
            for row in history.stock_rows(index)
        )
    factors = [
        {"key": key, "label": spec.label, "group": spec.group, "available": available[key],
         "window": spec.window, "description": spec.description}
        for key, spec in history.factors.items()
    ]
    industries = _industry_names(history)
    templates = []
    for policy in rules._catalog():
        settings = _settings(history, {"template": policy["id"]})
        missing = {key for key in settings["fields"] if not available.get(key, key == "industry" and bool(industries))}
        ready = False
        if not missing:
            for index in reversed(range(len(history.sessions) - 1)):
                try:
                    pool = _universe(history, index, settings)
                    if pool and _enough_listed(history, index, settings):
                        _rank(history, index, pool, settings)
                        ready = True
                        break
                except _Missing as error:
                    missing.add(error.key)
                except ValueError:
                    missing.add("无效因子")
        templates.append({
            "id": policy["id"], "title": policy["title"], "available": ready,
            "missing": [] if ready else sorted(missing or {"历史选股截面"}),
        })
    return {"factors": factors, "industries": industries, "templates": templates}


class _Benchmark:
    def __init__(self, history: History, key: str):
        self.history = history
        self.key = key
        # Datasets saved before V1.4 list an ETF benchmark as a main-board stock.
        self.fund = not history.synthetic and _is_fund(key)
        self.level = 1.0
        self.last_close = None
        self.last_bar = None
        self.missing = False
        self.adjusted = False

    def _change(self, previous, current: dict) -> float:
        """Shares one earlier share has become: ETFs follow splits and dividends, stocks only get a warning."""
        if self.fund or current.get("board") == "etf":
            return share_change(previous, current)
        self.adjusted |= adjustment_changed(previous, current, "close")
        return 1.0

    def advance(self, index: int, pool: list[dict], first: bool) -> float:
        if self.key == "equal":
            returns = []
            for previous in pool:
                current = self.history.row(index, previous["code"])
                if current is None or not traded(current):
                    returns.append(0.0)
                    self.missing = True
                    continue
                change = self._change(previous, current)
                baseline = positive(current.get("open")) if first else positive(previous.get("close"))
                close = positive(current.get("close"))
                if baseline is None or close is None:
                    returns.append(0.0)
                    self.missing = True
                else:
                    returns.append(close / baseline * (1 if first else change) - 1)
            if returns:
                self.level *= 1 + fmean(returns)
            return self.level

        row = self.history.row(index, self.key)
        if row is None or (not self.history.symbols[self.key] and not traded(row)):
            self.missing = True
            return self.level
        close = positive(row.get("close"))
        if close is None:
            self.missing = True
            return self.level
        prior = self.last_bar if self.last_bar is not None else self.history.row(index - 1, self.key)
        change = self._change(prior, row)
        baseline = self.last_close if self.last_close is not None else positive(row.get("open"))
        if baseline is not None:
            self.level *= close / baseline * (change if self.last_close is not None else 1)
        else:
            self.missing = True
        self.last_close = close
        self.last_bar = row
        return self.level


def _monthly(curve: list[dict]) -> list[dict]:
    endpoints = {row["date"][:7]: row["nav"] for row in curve[1:]}
    previous = 1.0
    results = []
    for month, nav in endpoints.items():
        results.append({"month": month, "return": nav / previous - 1 if previous else 0.0})
        previous = nav
    return results


def _summary(book: Portfolio, curve: list[dict], held: list[int]) -> dict:
    initial, final = curve[0]["equity"], curve[-1]["equity"]
    daily = [current["nav"] / prior["nav"] - 1 if prior["nav"] else 0.0 for prior, current in zip(curve, curve[1:])]
    spread = pstdev(daily)
    nav = curve[-1]["nav"]
    try:
        annual = nav ** (252 / len(daily)) - 1
    except OverflowError:
        annual = None
    drawdown = min(row["drawdown"] for row in curve)
    equity = {row["date"]: row["equity"] for row in curve}
    # One-sided: half of buys plus sells over that day's equity, per 252 sessions.
    # Neither ratio means anything once equity has been wiped out, so both stay empty.
    solvent = all(row["equity"] > 0 for row in curve[1:])
    turnover = sum(trade["amount"] / 2 / equity[trade["date"]] for trade in book.trades) if solvent else None
    return {
        "initial": initial, "final": final, "total_return": nav - 1, "annual_return": annual,
        "max_drawdown": drawdown,
        "sharpe": math.sqrt(252) * fmean(daily) / spread if len(daily) > 1 and spread else None,
        "benchmark_return": curve[-1]["benchmark"] - 1,
        "fees": book.fees / book.unit, "trade_count": len(book.trades),
        "calmar": annual / -drawdown if annual is not None and drawdown else None,
        "annual_turnover": turnover * 252 / len(daily) if solvent else None,
        "average_holdings": fmean(held),
        "average_cash": fmean(row["cash"] / row["equity"] for row in curve[1:]) if solvent else None,
    }


def _traded_rows(history: History, index: int) -> dict[str, dict]:
    return {row["code"]: row for row in history.by_date[history.sessions[index]].values() if traded(row)}


def run(dataset: dict, config: dict) -> dict:
    """Evaluate previous-close signals and model next-opening executions."""
    history = History(dataset)
    settings = _settings(history, config)
    first, stop = _span(history, config, settings)
    days = history.sessions
    schedule = signal_dates(days, days[first], days[stop - 1], settings["frequency"])
    signal_by_day = {execute: signal for signal, execute in schedule}
    book = Portfolio(settings)
    benchmark = _Benchmark(history, settings["benchmark"])
    capital = book.cash
    curve = [{"date": days[first - 1].isoformat(), "nav": 1.0, "benchmark": 1.0,
              "drawdown": 0.0, "equity": capital / book.unit, "cash": capital / book.unit, "initial": True}]
    positions, holdings, held, sized = [], [], [], {}
    rebalances, empty, short, waiting, unready, missing = 0, 0, 0, 0, 0, None
    latest = {}
    if book.etf:
        for index in range(first - 1):
            latest.update(_traded_rows(history, index))
    peak = 1.0
    for index in range(first, stop):
        day = days[index]
        previous, current = history.by_date[days[index - 1]], history.by_date[day]
        if book.etf:
            # A fund may skip sessions around a split, so it is compared with the last day it traded.
            latest.update(_traded_rows(history, index - 1))
            previous = latest
            book.adjust_shares(current, latest)
        signal = signal_by_day.get(day)
        pool = _universe(history, index - 1, settings) if signal is not None or benchmark.key == "equal" else []
        overnight = set(book.positions)
        rebalanced = retried = False
        if signal is not None:
            ranked = None
            if not rebalances and not _enough_listed(history, index - 1, settings):
                waiting += 1
            elif any(traded(row) for row in _listed_rows(history, index - 1, settings)):
                try:
                    ranked = _rank(history, index - 1, pool, settings)
                except _Missing as error:
                    # Until the first purchase, funds too young to be ranked only postpone the start.
                    if not book.etf or rebalances:
                        raise
                    unready, missing = unready + 1, error
            else:
                book.warnings.add("信号日缺整个股票池行情，跳过该次调仓。")
            if ranked is not None:
                target = pick(ranked, list(book.positions), settings["slots"], settings["keep"])
                if settings["sizing"] == "epo":
                    weights = sized[day] = epo_weights(history, index - 1, target)
                    book.allocate(day, signal, weights, current, previous)
                    empty += not weights
                else:
                    book.rebalance(day, signal, target, current, previous)
                    empty += not target
                rebalanced = True
                rebalances += 1
                short += 0 < len(target) < settings["slots"]
        if settings["retry_sells"] and not rebalanced:
            retried = book.retry_sells(day, current, previous)
        equity = book.mark(current, previous, overnight)
        held.append(len(book.positions))
        nav = equity / capital
        peak = max(nav, peak)
        level = benchmark.advance(index, pool, index == first)
        curve.append({"date": day.isoformat(), "nav": nav, "benchmark": level,
                      "drawdown": nav / peak - 1, "equity": equity / book.unit, "cash": book.cash / book.unit})
        if signal is not None or retried or index == stop - 1:
            holdings = book.holdings(day, equity)
            positions.extend(holdings)

    if missing is not None and not rebalances:
        raise missing
    if benchmark.missing:
        book.warnings.add("部分交易日的基准缺可靠估值，沿用已有水平。")
    if benchmark.adjusted:
        book.warnings.add(ADJUSTMENT_WARNING)
    kind = " ETF " if book.etf else "股票"
    if waiting:
        book.warnings.add(f"已上市的 ETF 不足 {settings['min_pool']} 只，前 {waiting} 次调仓没有进行。")
    if unready:
        book.warnings.add(f"有 {unready} 次调仓时没有一只 ETF 的数据够算排序，没有进行。")
    if empty:
        book.warnings.add(f"{rebalances} 次调仓中有 {empty} 次没有选出{kind.rstrip()}，这几次没有买入，有旧仓时会尝试清仓。")
    if short:
        rest = {"slots": "空出的名额留作现金", "picks": "资金按选出的只数等分",
                "epo": "资金按算出的仓位分给选出的几只"}[settings["sizing"]]
        book.warnings.add(f"{rebalances} 次调仓中有 {short} 次选出的{kind}少于持股数量，{rest}。")
    if book.pending:
        book.warnings.add(f"期末仍有 {len(book.pending)} 只应卖出的{kind}没卖掉，按最近已知价格计入净值。")
    if "end" in config and _iso_date(config["end"], "end") > days[-1]:
        book.warnings.add(f"结束日期晚于数据最后一天，只算到 {days[-1].isoformat()}。")
    if not book.trades:
        book.warnings.add("区间内没有模拟成交，可核对筛选结果和未成交原因。")
    return {
        "dataset": dataset.get("id"), "source": dataset.get("source"),
        "summary": _summary(book, curve, held), "curve": curve, "trades": book.trades,
        "unfilled": book.unfilled, "positions": positions, "holdings": holdings,
        "monthly": _monthly(curve), "warnings": sorted(book.warnings),
        "schedule": [{"date": execute.isoformat(), "signal_date": signal.isoformat(),
                      **({"weights": sized[execute]} if execute in sized else {})} for signal, execute in schedule],
        "start": days[first].isoformat(), "end": days[stop - 1].isoformat(),
    }
