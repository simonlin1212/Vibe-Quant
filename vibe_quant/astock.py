"""Produce one recent A-share closing snapshot from public A-Stock-Data sources."""

import math
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta, timezone
from statistics import fmean, pstdev
from typing import Optional

from . import market


_BASE = frozenset({"code", "date", "board", "st", "volume", "age"})
_SNAPSHOT = {"close": 3, "change": 32, "pe": 39, "float_cap": 44, "cap": 45, "pb": 46}
_VOLATILITY = {f"vol{days}": days for days in (20, 60, 120, 240, 250)}
_ADJUSTED = {"bias20": 20, "vol500_5": 505, "pv_corr60": 61, "ret60": 61, "range40": 40,
             **{field: days + 1 for field, days in _VOLATILITY.items()}}
SUPPORTED = _BASE | _SNAPSHOT.keys() | _ADJUSTED.keys() | {"amount20", "volume15"}

_BENCHMARK = "sh000001"
_CHINA_TIME = timezone(timedelta(hours=8))
_CLOSE = time(15, 0)
_AFTER_HOURS_CLOSE = time(15, 31)


def _stock(code):
    if not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code):
        raise ValueError(f"股票代码须是六位字符串：{code!r}")
    if code.startswith(("600", "601", "603", "605")):
        return "sh" + code, "main"
    if code.startswith(("000", "001", "002", "003")):
        return "sz" + code, "main"
    if code.startswith(("300", "301")):
        return "sz" + code, "gem"
    if code.startswith(("688", "689")):
        return "sh" + code, "star"
    raise ValueError(f"{code} 不属于本适配器支持的沪深主板、创业板或科创板 A 股")


def _security(code):
    """Return the market symbol and board of a stock or an exchange-traded fund."""
    if isinstance(code, str) and re.fullmatch(r"[0-9]{6}", code):
        if code.startswith(("51", "52", "53", "56", "58")):
            return "sh" + code, "etf"
        if code.startswith("159"):
            return "sz" + code, "etf"
    return _stock(code)


def _close_date(quote, sessions, now):
    day = sessions[-1]
    ceiling = now.date() - timedelta(days=now.time() < _AFTER_HOURS_CLOSE)
    if quote.time.date() != day or quote.time.time() < _CLOSE or day > ceiling:
        raise RuntimeError("腾讯市场快照与已结束的交易日尚未对齐。请在收盘后重试")
    if (ceiling - day).days > 14:
        raise RuntimeError(f"腾讯市场报价已停留在 {day}，无法确认最新收盘日")
    # Skip the calendar request on routine weekends. Check intervening weekdays for holidays.
    months = {}
    pending = day + timedelta(days=1)
    while pending <= ceiling:
        if pending.weekday() < 5:
            month = pending.replace(day=1)
            if month not in months:
                months[month] = market.exchange_open_days(month)
            if pending in months[month]:
                raise RuntimeError(f"腾讯市场报价仍为 {day}，深交所日历显示 {pending} 已收盘")
        pending += timedelta(days=1)
    return day


def _complete_window(bars, sessions, count, symbol, field):
    window = bars[-count:]
    if len(window) != count or [bar.day for bar in window] != sessions[-count:]:
        raise RuntimeError(f"{symbol} 缺少计算 {field} 所需的连续 {count} 个交易日日线")
    if any(bar.volume <= 0 for bar in window):
        raise RuntimeError(f"{symbol} {field} 窗口内含无成交日，需补齐并确认停牌口径")
    return window


def _correlation(xs, ys, symbol):
    x_mean, y_mean = fmean(xs), fmean(ys)
    dx = [value - x_mean for value in xs]
    dy = [value - y_mean for value in ys]
    divisor = math.sqrt(math.fsum(x * x for x in dx) * math.fsum(y * y for y in dy))
    if divisor == 0:
        raise RuntimeError(f"{symbol} 的量价相关系数无定义（价格或成交量序列恒定）")
    return math.fsum(x * y for x, y in zip(dx, dy)) / divisor


def _technical(symbol, requested, sessions, raw):
    values = {}
    if "volume15" in requested:
        window = _complete_window(raw, sessions, 15, symbol, "volume15")
        values["volume15"] = fmean(bar.volume for bar in window)
    wanted = requested & _ADJUSTED.keys()
    if not wanted:
        return values
    count = max(_ADJUSTED[field] for field in wanted)
    adjusted = market.daily(symbol, count, adjusted=True)
    window = _complete_window(adjusted, sessions, count, symbol, "/".join(sorted(wanted)))
    if any(bar.low <= 0 for bar in window):
        raise RuntimeError(f"{symbol} 腾讯等差前复权价出现非正值，需用比例复权序列")
    if not math.isclose(window[-1].close, raw[-1].close, rel_tol=0, abs_tol=0.005):
        raise RuntimeError(f"{symbol} {sessions[-1]} 前复权与原始收盘价不匹配")
    closes = [bar.close for bar in window]
    daily_returns = [current / previous - 1 for previous, current in zip(closes, closes[1:])]
    for field in wanted & _VOLATILITY.keys():
        values[field] = pstdev(daily_returns[-_VOLATILITY[field]:])
    if "bias20" in wanted:
        values["bias20"] = closes[-1] / fmean(closes[-20:]) - 1
    if "vol500_5" in wanted:
        values["vol500_5"] = pstdev(end / start - 1 for start, end in zip(closes, closes[5:]))
    if "ret60" in wanted:
        values["ret60"] = closes[-1] / closes[-61] - 1
    if "range40" in wanted:
        trailing = window[-40:]
        values["range40"] = max(bar.high for bar in trailing) / min(bar.low for bar in trailing)
    if "pv_corr60" in wanted:
        volumes = [bar.volume for bar in window[-61:]]
        log_volume = [math.log1p(current / previous) for previous, current in zip(volumes, volumes[1:])]
        values["pv_corr60"] = _correlation(daily_returns[-60:], log_volume, symbol)
    return values


def fetch_rows(codes: list[str], fields: list[str], *, policy: Optional[dict] = None) -> list[dict]:
    """Fetch the latest close, with factor fields for rows that pass an optional pool policy."""
    if not codes or isinstance(codes, str):
        raise ValueError("请传入至少一只沪深 A 股的六位代码列表")
    if any(_security(code)[1] == "etf" for code in codes):
        raise ValueError("最近收盘选股只支持股票。ETF 请先取历史日线，再用回测查看排名")
    stocks = [_stock(code) for code in codes]
    if len(stocks) != len(set(stocks)):
        raise ValueError("股票代码不可重复")
    if isinstance(fields, str) or not all(isinstance(field, str) for field in fields):
        raise ValueError("fields 须为字段名列表")
    requested = set(fields)
    if unsupported := requested - SUPPORTED:
        raise ValueError(f"公开取数暂缺字段 {', '.join(sorted(unsupported))}，请参照 docs/data.md 补齐")
    amount_floor = policy["amount_floor"] if policy is not None else 0
    if amount_floor > 0:
        requested.add("amount20")

    symbols = [symbol for symbol, _ in stocks]
    fetched_at = datetime.now(_CHINA_TIME)
    snapshots = market.quotes([_BENCHMARK] + symbols)
    index_bars = market.daily(_BENCHMARK, 640)
    sessions = [bar.day for bar in index_bars]
    session_set = set(sessions)
    day = _close_date(snapshots[_BENCHMARK], sessions, fetched_at)
    rows = []
    candidates = {}
    for symbol, board in stocks:
        quote = snapshots[symbol]
        earliest_stamp = _CLOSE if board == "main" else _AFTER_HOURS_CLOSE
        if quote.time.date() != day or quote.time.time() < earliest_stamp:
            raise RuntimeError(f"{symbol} 没有 {day} 收盘快照（停牌、快照延迟或代码无效）")
        trade = quote.fields[35].split("/")
        if len(trade) != 3:
            raise RuntimeError(f"{symbol} 快照成交字段格式异常")
        volume = market.shares(trade[1], symbol)
        close = quote.value(3, f"{symbol} 未复权收盘价")
        if volume <= 0 or close <= 0 or market.number(trade[2], f"{symbol} 当日成交额") <= 0:
            raise RuntimeError(f"{symbol} {day} 没有可确认的收盘成交")
        raw = market.daily(symbol, 640)
        if (raw[-1].day != day or raw[-1].volume <= 0
                or not math.isclose(raw[-1].close, close, rel_tol=0, abs_tol=0.005)):
            raise RuntimeError(f"{symbol} {day} 原始日线与收盘快照不匹配")
        name = unicodedata.normalize("NFKC", quote.fields[1]).strip().upper()
        row = {"code": symbol[2:], "date": day.isoformat(), "board": board,
               "st": bool(re.match(r"^S?\*?ST", name)), "volume": volume,
               "age": sum(bar.volume > 0 and bar.day in session_set for bar in raw)}
        rows.append(row)
        if policy is not None and (board not in policy["boards"] or row["st"] or row["age"] < policy["age"]):
            continue
        candidates[symbol] = (row, quote, raw)

    if candidates and "amount20" in requested:
        if len(sessions) < 20:
            raise RuntimeError(f"{day} 不足 20 个交易日，无法计算 amount20")
        eligible_symbols = list(candidates)
        with ThreadPoolExecutor(max_workers=3) as pool:
            amounts = list(pool.map(lambda session: market.archive_amounts(session, eligible_symbols), sessions[-20:]))
        for symbol, (row, _, _) in candidates.items():
            if amounts[-1][symbol] <= 0:
                raise RuntimeError(f"{symbol} {day} 通达信成交额与腾讯成交状态不匹配")
            row["amount20"] = fmean(snapshot[symbol] for snapshot in amounts)

    for symbol, (row, quote, raw) in candidates.items():
        if amount_floor > 0 and row["amount20"] < amount_floor:
            continue
        for field in requested & _SNAPSHOT.keys():
            value = quote.value(_SNAPSHOT[field], f"{symbol} {field}")
            if field in {"pe", "pb"} and value == 0:
                raise RuntimeError(f"{symbol} 缺少有效 {field}（腾讯快照为 0）")
            if field in {"float_cap", "cap"} and value <= 0:
                raise RuntimeError(f"{symbol} 缺少有效 {field}（市值须为正）")
            row[field] = value
        row.update(_technical(symbol, requested, sessions, raw))
    return rows
