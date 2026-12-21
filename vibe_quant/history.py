"""Load, validate and merge daily history for the local research lab."""

import csv
import hashlib
import json
import math
import re
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from io import StringIO

from . import market
from ._history_demo import demo_rows
from .astock import _AFTER_HOURS_CLOSE, _BENCHMARK, _CHINA_TIME, _security
from .execution import _half_unit, share_change


_PAGE = 640
_FUND_BARS = 3200
_RAW_PRICES = ("open", "high", "low", "close")
_ADJ_PRICES = ("adj_open", "adj_high", "adj_low", "adj_close")
_PRICES = frozenset(_RAW_PRICES + _ADJ_PRICES + ("preclose", "limit_up", "limit_down"))
_FACTORS = frozenset({
    "adj_factor", "amount", "amount20", "assets", "bias20", "cap", "change", "div_yield", "float_cap",
    "float_shares", "gross_margin", "liabilities", "net_margin", "ocf_growth242", "ocf_margin", "ocf_ttm",
    "pb", "pcf", "pe", "profit_growth242", "profit_ttm", "profit_yoy", "ps", "pv_corr60", "q_profit_yoy",
    "q_sales_yoy", "range40", "ret60", "roe", "sales_growth242", "sales_yoy", "turn", "turn20", "turn250",
    "trend34", "turn_corr20", "turn_lag7", "turn_std20", "vol20", "vol60", "vol120", "vol240", "vol250", "vol500_5",
    "volume15",
})
_STOCK_ONLY = frozenset({
    "st", "industry", "assets", "cap", "div_yield", "float_cap", "float_shares", "gross_margin", "liabilities",
    "net_margin", "ocf_growth242", "ocf_margin", "ocf_ttm", "pb", "pcf", "pe", "profit_growth242", "profit_ttm",
    "profit_yoy", "ps", "q_profit_yoy", "q_sales_yoy", "roe", "sales_growth242", "sales_yoy", "turn", "turn20",
    "turn250", "turn_corr20", "turn_lag7", "turn_std20",
})
_BOOL_FIELDS = {"st", "no_price_limit", "benchmark_only"}
_TEXT_FIELDS = {"code", "date", "board", "industry", "trade_status"}
_INT_FIELDS = {"age", "volume"}
_HEADERS = _TEXT_FIELDS | _BOOL_FIELDS | _INT_FIELDS | _PRICES | _FACTORS


def _close_cutoff(now):
    return now.date() - timedelta(days=now.time() < _AFTER_HOURS_CLOSE)


def _key(row):
    return row["date"], row["code"]


def _check_key(row, cutoff):
    code, stamp = row.get("code"), row.get("date")
    if not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code):
        raise ValueError("code 必须为保留前导零的六位数字代码")
    try:
        day = date.fromisoformat(stamp)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{code} 的 date 必须用 YYYY-MM-DD") from exc
    if day.isoformat() != stamp or day.weekday() >= 5 or day > cutoff:
        raise ValueError(f"{code} {stamp} 须为已结束的工作日，按北京时间确认")
    return stamp, code


def _finite(value, name):
    try:
        if isinstance(value, bool):
            raise ValueError
        result = float(value)
        if math.isfinite(result):
            return result
    except (TypeError, ValueError, OverflowError):
        pass
    raise ValueError(f"{name} 须为有限数值")


def _value(field, value):
    if field in _TEXT_FIELDS:
        return value
    if field in _BOOL_FIELDS:
        lookup = {"true": True, "false": False, "1": True, "0": False, "yes": True, "no": False}
        if value.lower() not in lookup:
            raise ValueError(f"{field} 须为 true 或 false")
        return lookup[value.lower()]
    number = _finite(value, field)
    if field in _INT_FIELDS:
        if number < 0 or not number.is_integer():
            raise ValueError(f"{field} 须为非负整数")
        return int(number)
    return number


def _merge_values(row, incoming):
    changed = False
    for field, value in incoming.items():
        if value is None or (field == "board" and row.get("benchmark_only") and _is_fund(row["code"])):
            continue  # the board of a benchmark ETF is set again after merging
        existing = row.get(field)
        if existing is not None and existing != value:
            if field != "age" or not row.get("age_estimated") or value < existing:
                raise ValueError(f"{row['code']} {row['date']} 的 {field} 与已有记录不一致")
        if field == "age" and row.get("age_estimated"):
            row["age_estimated"] = False
            changed = True
        if existing != value:
            row[field] = value
            changed = True
    return changed


def _keep_saved(saved, incoming):
    """Drop fetched values that a saved row already covers: rounding of adjusted prices and supplied traded value."""
    # Older fetches stored adjusted prices with three decimals. Tencent now publishes two, so only rounding may differ.
    # Fund prices are adjusted here with six decimals.
    same = [field for field in _ADJ_PRICES if saved.get(field) is not None and abs(saved[field] - incoming[field])
            <= (2e-5 * saved[field] if incoming["board"] == "etf" else 0.005 + 1e-6)]
    if saved.get("amount") is not None:
        same.append("amount")
    if "adj_close" in same:
        # A saved close of 10.004 can sit just above a fetched high of 10.00. The true high is never below the close.
        incoming = {**incoming, "adj_high": max(incoming["adj_high"], saved["adj_close"]),
                    "adj_low": min(incoming["adj_low"], saved["adj_close"])}
    return {field: value for field, value in incoming.items() if field not in same}


def _read_csv(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("请提供 UTF-8 CSV 文本")
    patches = {}
    duplicates = 0
    sequence = []
    cutoff = _close_cutoff(datetime.now(_CHINA_TIME))
    try:
        reader = csv.reader(StringIO(text.lstrip("\ufeff")), strict=True)
        headers = [item.strip().lower() for item in next(reader, [])]
        if len(headers) != len(set(headers)) or not {"code", "date"} <= set(headers):
            raise ValueError("CSV 表头须含 code 和 date，各列名只能出现一次")
        unknown = [field for field in headers if field not in _HEADERS
                   and not re.fullmatch(r"custom_[a-z0-9_]+", field)]
        if unknown:
            raise ValueError(f"CSV 不识别的列名 {', '.join(unknown)}，自定义数值列请用 custom_ 前缀")
        for values in reader:
            if not any(value.strip() for value in values):
                continue
            try:
                if len(values) != len(headers):
                    raise ValueError("列数与表头不一致")
                row = {key: _value(key, value.strip()) for key, value in zip(headers, values) if value.strip()}
                key = _check_key(row, cutoff)
                if key in patches:
                    duplicates += 1
                    _merge_values(patches[key], row)
                else:
                    patches[key] = row
                    sequence.append(key)
            except ValueError as exc:
                raise ValueError(f"CSV 第 {reader.line_num} 行。{exc}") from exc
    except csv.Error as exc:
        raise ValueError(f"CSV 格式无法读取。{exc}") from exc
    if not patches:
        raise ValueError("CSV 没有历史数据行")
    return patches, duplicates, sequence != sorted(sequence)


def _check_prices(row):
    key = f"{row['code']} {row['date']}"
    for name in (*_RAW_PRICES, "adj_close"):
        if name not in row or row[name] is None:
            raise ValueError(f"{key} 缺少 {name}")
    for name in _PRICES & row.keys():
        if row[name] is not None:
            row[name] = _finite(row[name], name)
            if row[name] <= 0:
                raise ValueError(f"{key} 的 {name} 必须为正")
    if not row["low"] <= min(row["open"], row["close"]) <= max(row["open"], row["close"]) <= row["high"]:
        raise ValueError(f"{key} 的未复权开高低收不一致")
    adj = [row.get(name) for name in _ADJ_PRICES[:3]]
    if any(value is not None for value in adj):
        if any(value is None for value in adj):
            raise ValueError(f"{key} 的 adj_open、adj_high、adj_low 须同时给出")
        if not adj[2] <= min(adj[0], row["adj_close"]) <= max(adj[0], row["adj_close"]) <= adj[1]:
            raise ValueError(f"{key} 的复权开高低收不一致")
    up, down = row.get("limit_up"), row.get("limit_down")
    if (up is None) != (down is None) or (up is not None and (down > up or row.get("no_price_limit"))):
        raise ValueError(f"{key} 的涨跌停价格须成对并与 no_price_limit 一致")


def _is_fund(code):
    try:
        return _security(code)[1] == "etf"
    except ValueError:  # an index such as 399001 can only serve as a benchmark
        return False


def _check_fund_adjustment(rows):
    """Reject ETF prices adjusted by subtracting dividends: a run would read every price move as a new event."""
    last, days, events = {}, Counter(), Counter()
    for row in rows:
        if row["board"] != "etf":
            continue
        code, even, full = row["code"], True, row.get("adj_open") is not None
        if full:
            factors = [(row["adj_" + name] / row[name], _half_unit(row["adj_" + name], 3) / row[name])
                       for name in ("open", "high", "low", "close")]
            even = max(value - error for value, error in factors) <= min(
                value + error for value, error in factors) * (1 + 2e-5)
        days[code] += 1
        changed = share_change(last.get(code), row) != 1
        # A benchmark is never traded, so its adjusted closes are enough.
        if changed and not full and not row.get("benchmark_only"):
            raise ValueError(f"{code} {row['date']} 的复权比例变了，这一行须同时给出 adj_open、adj_high、adj_low，"
                             "才能核对是不是等比复权")
        events[code] += changed
        last[code] = row
        # Real funds split or pay a dividend once a month at most.
        if not even or events[code] > max(2, days[code] // 10):
            raise ValueError(f"{code} {row['date']} 的复权价不是等比复权。ETF 的复权价须由当天各个原价乘同一个倍数得到，"
                             "并至少保留三位小数")


def _clean_rows(rows, source):
    previous_age = {}
    per_code = {}
    cutoff = _close_cutoff(datetime.now(_CHINA_TIME))
    for row in rows:
        _, code = _check_key(row, cutoff)
        for field in _BOOL_FIELDS | {"age_estimated"}:
            if row.get(field) is not None and type(row[field]) is not bool:
                raise ValueError(f"{code} {row['date']} 的 {field} 须为布尔值")
        benchmark = row.get("benchmark_only") is True
        board = row.get("board")
        if code.startswith("99") != (source == "synthetic"):
            raise ValueError(f"{code} 的代码和数据来源不一致，99 开头的代码仅用于合成数据")
        if benchmark:
            board = "etf" if source != "synthetic" and _is_fund(code) else board or "main"
        elif source != "synthetic":
            _, detected = _security(code)
            if board is not None and board != detected:
                raise ValueError(f"{code} {row['date']} 的 board 与证券代码不一致")
            board = detected
        if board not in {"main", "gem", "star", "etf"}:
            raise ValueError(f"{code} {row['date']} 的 board 须为 main、gem、star 或 etf")
        if per_code.setdefault(code, (board, benchmark)) != (board, benchmark):
            raise ValueError(f"{code} 的板块或基准标记在历史中变化")
        row["board"] = board
        _check_prices(row)
        volume = row.get("volume")
        if type(volume) is not int or volume < 0:
            raise ValueError(f"{code} {row['date']} 的 volume 须为非负整数股数")
        active = volume > 0
        status = "trading" if active else "no_trade"
        if row.get("trade_status") not in (None, status):
            raise ValueError(f"{code} {row['date']} 的 trade_status 与成交量不一致")
        row["trade_status"] = status
        row.setdefault("st", None)
        if board == "etf" and row["st"] is None:
            row["st"] = False
        amount = row.setdefault("amount", None)
        if amount is not None:
            row["amount"] = _finite(amount, "amount")
            if row["amount"] < 0 or (row["amount"] > 0) != active:
                raise ValueError(f"{code} {row['date']} 的 amount 与成交量不一致")
        minimum_age = previous_age.get(code, 0) + active
        if row.get("age") is None or row.get("age_estimated"):
            row.update(age=minimum_age, age_estimated=True)
        elif type(row["age"]) is not int or row["age"] < minimum_age:
            raise ValueError(f"{code} {row['date']} 的 age 低于已知交易日数")
        previous_age[code] = row["age"]
    _check_fund_adjustment(rows)
    return rows


def _previous(previous, cutoff):
    if previous is None:
        return {}
    if (not isinstance(previous, dict) or not isinstance(previous.get("id"), str)
            or not re.fullmatch(r"[a-zA-Z0-9_-]+", previous["id"])
            or not isinstance(previous.get("name"), str) or not isinstance(previous.get("rows"), list)
            or previous.get("source") not in {"synthetic", "astock", "import"}):
        raise ValueError("现有历史数据集的 id、name、source 或 rows 无效")
    rows = {}
    for row in previous["rows"]:
        if not isinstance(row, dict):
            raise ValueError("现有历史记录须为对象")
        key = _check_key(row, cutoff)
        if key in rows:
            raise ValueError(f"现有历史数据有重复行 {key[1]} {key[0]}")
        rows[key] = dict(row)
    return rows


def _dataset_calendar(rows, cutoff, previous=None, market_days=()):
    days = {row["date"] for row in rows}
    days.update(day.isoformat() for day in market_days)
    saved = previous.get("calendar") if previous is not None else None
    if isinstance(saved, list):
        for stamp in saved:
            try:
                day = date.fromisoformat(stamp)
            except (TypeError, ValueError):
                continue
            if day.isoformat() == stamp and day <= cutoff and day.weekday() < 5:
                days.add(stamp)
    return sorted(days)


def _checked_until(previous, codes=(), day=None):
    """Last market date each stock was checked against by a public fetch."""
    saved = previous.get("report", {}).get("checked_until") if previous is not None else None
    checked = dict(saved) if isinstance(saved, dict) else {}
    checked.update(dict.fromkeys(codes, day))
    return checked


def _known_gaps(previous, added):
    """Gaps already reported by a dataset saved before checked_until existed, less the rows that filled one of them."""
    report = previous.get("report", {}) if previous is not None else {}
    count = report.get("missing_rows")
    if type(count) is not int or report.get("checked_until"):
        return 0
    first, sessions = {}, set(previous.get("calendar") or ()).union(row["date"] for row in previous["rows"])
    for row in previous["rows"]:
        first[row["code"]] = min(row["date"], first.get(row["code"], row["date"]))
    # Only a known stock's row on a session it was already checked against can fill a gap: new stocks, earlier
    # history and later sessions were never part of the old count.
    filled = sum(1 for day, code in added if code in first and day > first[code] and day in sessions)
    return max(0, count - filled)


def _report(rows, *, calendar=(), checked=None, known_gaps=0, duplicates=0, reordered=False, added=0, updated=0,
            warnings=()):
    by_code = defaultdict(list)
    observed_fields = Counter()
    funds = 0
    for row in rows:
        by_code[row["code"]].append(row["date"])
        # A fund has no ST mark or company accounts, so those fields are not missing from its rows.
        fund = row.get("board") == "etf"
        funds += fund
        observed_fields.update(field for field, value in row.items()
                               if value is not None and not (fund and field in _STOCK_ONLY))
    observed_days = {row["date"] for row in rows}
    sessions = sorted(observed_days.union(calendar))
    gaps = 0
    for code, days in by_code.items():
        stop = max(days[-1], (checked or {}).get(code, days[-1]))
        gaps += bisect_right(sessions, stop) - bisect_left(sessions, days[0]) - len(days)
    gaps = max(gaps, known_gaps)
    expected = {field: len(rows) - (funds if field in _STOCK_ONLY else 0)
                for field in sorted(observed_fields.keys() | {"st", "amount"})}
    missing = {field: count - observed_fields[field] for field, count in expected.items() if observed_fields[field] < count}
    messages = list(warnings)
    if gaps:
        messages.append("样本内存在缺日。请按交易所日期核对停牌或来源缺失")
    if missing.get("st"):
        messages.append("部分交易日缺少可核实的历史 ST 标记")
    if missing.get("amount"):
        messages.append("部分交易日缺少成交额")
    return {"row_count": len(rows), "code_count": len(by_code), "session_count": len(observed_days),
            "start_date": rows[0]["date"], "end_date": rows[-1]["date"], "duplicate_rows": duplicates,
            "reordered": reordered, "missing_rows": gaps, "no_trade_rows": sum(row["volume"] == 0 for row in rows),
            "missing_fields": missing, "added_rows": added, "updated_rows": updated, "warnings": messages}


def _stable_id(prefix, value):
    canonical = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return prefix + "-" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def import_csv(text: str, name: str = "CSV 导入", previous=None) -> dict:
    """Import complete bars or add point-in-time fields to existing rows."""
    cutoff = _close_cutoff(datetime.now(_CHINA_TIME))
    records = _previous(previous, cutoff)
    patches, duplicates, reordered = _read_csv(text)
    source = previous["source"] if previous is not None else "import"
    added, updated = [], 0
    for key, incoming in patches.items():
        if key in records:
            updated += _merge_values(records[key], incoming)
        else:
            records[key] = incoming
            added.append(key)
    rows = _clean_rows([records[key] for key in sorted(records)], source)
    calendar = _dataset_calendar(rows, cutoff, previous)
    checked = _checked_until(previous)
    report = _report(rows, calendar=calendar, checked=checked, known_gaps=_known_gaps(previous, added),
                     duplicates=duplicates, reordered=reordered, added=len(added), updated=updated)
    if checked:
        report["checked_until"] = checked
    if previous is not None:
        for field in ("adjustment", "market_end_date"):
            if field in previous.get("report", {}):
                report[field] = previous["report"][field]
        incoming_fields = {field for row in patches.values() for field in row} - {"code", "date"}
        prior_fields = set(previous.get("report", {}).get("imported_fields", []))
        report["imported_fields"] = sorted(prior_fields | incoming_fields)
        return {"id": previous["id"], "name": previous["name"], "source": source, "rows": rows,
                "calendar": calendar, "report": report}
    if not isinstance(name, str) or not name.strip():
        raise ValueError("数据集名称须为非空文本")
    return {"id": _stable_id("import", [name.strip(), rows]), "name": name.strip(), "source": source,
            "rows": rows, "calendar": calendar, "report": report}


def _daily(symbol, count, adjusted=False):
    """Read long windows page by page, because one Tencent request returns at most 640 bars."""
    bars = market.daily(symbol, min(count, _PAGE), adjusted=adjusted)
    size = len(bars)
    while size == _PAGE and len(bars) < count:
        page = market.daily(symbol, min(_PAGE, count - len(bars)), adjusted=adjusted,
                            until=bars[0].day - timedelta(days=1))
        size = len(page)
        bars = page + bars
    return bars


def _completed_sessions(count, now):
    cutoff = _close_cutoff(now)
    bars = _daily(_BENCHMARK, max(count + (now.date() > cutoff), _PAGE))
    if any(bar.day > now.date() or bar.day.weekday() >= 5 for bar in bars):
        raise RuntimeError("腾讯市场日线含未来日期或非工作日")
    sessions = [bar.day for bar in bars if bar.day <= cutoff]
    if not sessions or (cutoff - sessions[-1]).days > 14:
        raise RuntimeError("腾讯市场日线过旧，无法确认最近收盘日")
    last = sessions[-1]
    verified_months = {}
    while last < cutoff:
        last += timedelta(days=1)
        if last.weekday() >= 5:
            continue
        month = last.replace(day=1)
        if month not in verified_months:
            verified_months[month] = market.exchange_open_days(month)
        if last in verified_months[month]:
            raise RuntimeError(f"腾讯市场日线尚未含已收盘的 {last}")
    return sessions[-count:]


def _scoped_bars(bars, sessions, now, code):
    date_set = set(sessions)
    finished = []
    previous_day = None
    for bar in bars:
        if (bar.day > now.date() or bar.day.weekday() >= 5
                or (previous_day is not None and bar.day <= previous_day)):
            raise RuntimeError(f"{code} 日线日期重复、无序或异常")
        previous_day = bar.day
        if bar.day > _close_cutoff(now) or bar.day < sessions[0]:
            continue
        if bar.day not in date_set:
            raise RuntimeError(f"{code} {bar.day} 对不上市场交易日")
        finished.append(bar)
    return finished


def _fetch_stock(symbol, board, count, sessions, now):
    code = symbol[2:]
    raw = _scoped_bars(_daily(symbol, count), sessions, now, code)
    adjusted = _scoped_bars(_daily(symbol, count, adjusted="hfq"), sessions, now, code)
    if not raw or [bar.day for bar in raw] != [bar.day for bar in adjusted]:
        raise RuntimeError(f"{code} 的原始与后复权日线日期无法对齐")
    rows = []
    for bar, adj in zip(raw, adjusted):
        if bar.volume != adj.volume:
            raise RuntimeError(f"{code} {bar.day} 的原始与后复权成交量不一致")
        rows.append({"code": code, "date": bar.day.isoformat(), "board": board,
                     "open": bar.open, "high": bar.high, "low": bar.low, "close": bar.close,
                     "adj_open": adj.open, "adj_high": adj.high, "adj_low": adj.low, "adj_close": adj.close,
                     "volume": bar.volume, "amount": bar.amount, "st": None})
    return rows


def _fund_factors(raw, adjusted, events, code):
    """Turn splits and dividends into one proportional factor per bar.

    A dividend counts as reinvested at the ex-dividend price. Every close must also reproduce Tencent's
    forward-adjusted price, which subtracts dividends instead, so a wrong or missing event stops the fetch.
    """
    split, paid = events[-1][1:]
    position, factor, factors, last = 0, 1.0, [], None
    for bar, adj in zip(raw, adjusted):
        while position + 1 < len(events) and events[position + 1][0] <= bar.day:
            position += 1
        _, ratio, dividend = events[position]
        if last is not None and (ratio, dividend) != last[1:]:
            reference = (last[0] * last[1] + last[2] - dividend) / ratio
            if reference <= 0:
                raise RuntimeError(f"{code} {bar.day} 的折算或分红记录异常")
            factor *= last[0] / reference
        if abs((bar.close * ratio + dividend - paid) / split - adj.close) > 0.002 + 1e-9:
            raise RuntimeError(f"{code} {bar.day} 的折算和分红记录对不上腾讯前复权价，请稍后重试或改用 CSV 导入")
        factors.append(factor)
        last = bar.close, ratio, dividend
    return factors


def _fetch_fund(symbol, count, sessions, now, saved):
    code = symbol[2:]
    raw = _scoped_bars(_daily(symbol, count), sessions, now, code)
    adjusted = _scoped_bars(_daily(symbol, count, adjusted="qfq"), sessions, now, code)
    if not raw or [bar.day for bar in raw] != [bar.day for bar in adjusted]:
        raise RuntimeError(f"{code} 的原始与前复权日线日期无法对齐")
    events = [event for event in market.fund_events(symbol) if event[0] <= now.date()]
    if not events or events[0][0] > raw[0].day:
        raise RuntimeError(f"{code} 缺少窗口开始时的折算和分红记录")
    factors = _fund_factors(raw, adjusted, events, code)
    # A window starts from its own base, so continue the scale of the rows already saved.
    scale = next((saved[bar.day.isoformat()] / (bar.close * factor) for bar, factor in zip(raw, factors)
                  if saved.get(bar.day.isoformat())), 1)
    rows = []
    for bar, factor in zip(raw, factors):
        row = {"code": code, "date": bar.day.isoformat(), "board": "etf", "open": bar.open, "high": bar.high,
               "low": bar.low, "close": bar.close, "volume": bar.volume, "amount": bar.amount, "st": False}
        row.update((name, round(row[name[4:]] * factor * scale, 6)) for name in _ADJ_PRICES)
        rows.append(row)
    return rows


def fetch(codes: list[str], count: int = 360, previous=None) -> dict:
    """Fetch a bounded daily window, validating overlap before extending local history."""
    if not isinstance(codes, list) or not 1 <= len(codes) <= 20:
        raise ValueError("请选择 1 到 20 只沪深 A 股或 ETF")
    stocks = [_security(code) for code in codes]
    longest = _FUND_BARS if all(board == "etf" for _, board in stocks) else _PAGE
    if type(count) is not int or not 120 <= count <= longest:
        raise ValueError(f"日线根数须为 120 到 {longest} 的整数")
    if len(set(codes)) != len(codes):
        raise ValueError("股票代码不可重复")
    now = datetime.now(_CHINA_TIME)
    cutoff = _close_cutoff(now)
    records = _previous(previous, cutoff)
    old_days = defaultdict(set)
    for day, code in records:
        old_days[code].add(day)
    if previous is not None and previous["source"] == "synthetic":
        raise ValueError("请在独立数据集中更新真实行情，合成演示有单独的数据集")

    sessions = _completed_sessions(count, now)
    wire_count = count + (now.date() > cutoff and now.weekday() < 5)
    added = updated = 0
    warnings = ["上市交易日数使用已取得的成交日累计值；未取历史估值和财务数据"]
    for symbol, board in stocks:
        code = symbol[2:]
        if board == "etf":
            saved = {day: records[day, code].get("adj_close") for day in old_days[code]}
            stock_rows = _fetch_fund(symbol, wire_count, sessions, now, saved)
        else:
            stock_rows = _fetch_stock(symbol, board, wire_count, sessions, now)
        if old_days[code] and not old_days[code].intersection(row["date"] for row in stock_rows):
            raise ValueError(f"{code} 的新旧日线没有重叠，无法验证复权衔接。请扩大窗口或另建数据集")
        if len(stock_rows) < len(sessions):
            warnings.append(f"{code} 的窗口仅有 {len(stock_rows)} 根日线，市场有 {len(sessions)} 个交易日")
        for incoming in stock_rows:
            key = _key(incoming)
            if key in records:
                try:
                    updated += _merge_values(records[key], _keep_saved(records[key], incoming))
                except ValueError as exc:
                    raise ValueError(f"{exc}。请另建数据集核对原价或复权口径") from exc
            else:
                records[key] = incoming
                added += 1

    rows = _clean_rows([records[key] for key in sorted(records)], "astock")
    calendar = _dataset_calendar(rows, cutoff, previous, sessions)
    checked = _checked_until(previous, codes, calendar[-1])
    report = _report(rows, calendar=calendar, checked=checked, added=added, updated=updated, warnings=warnings)
    funds = {row["board"] == "etf" for row in rows}
    adjustment = "+".join(name for fund, name in ((False, "tencent_hfq"), (True, "etf_split_dividend_ratio"))
                          if fund in funds)
    report.update(adjustment=adjustment, market_end_date=sessions[-1].isoformat(), checked_until=checked)
    if previous is not None and previous.get("report", {}).get("imported_fields"):
        report["imported_fields"] = previous["report"]["imported_fields"]
    return {"id": previous["id"] if previous is not None else _stable_id("astock", sorted(codes)),
            "name": previous["name"] if previous is not None
            else "沪深 ETF 历史日线" if funds == {True} else "沪深 A 股历史日线",
            "source": "astock", "rows": rows, "calendar": calendar, "report": report}


def demo() -> dict:
    """Return a fresh, deterministic history containing only fictional symbols."""
    rows = _clean_rows(demo_rows(), "synthetic")
    calendar = _dataset_calendar(rows, _close_cutoff(datetime.now(_CHINA_TIME)))
    report = _report(rows, added=len(rows), warnings=("演示采用合成工作日、价格和财务字段",))
    report["adjustment"] = "synthetic_same_basis"
    return {"id": "demo", "name": "vibe-quant 合成演示", "source": "synthetic", "rows": rows,
            "calendar": calendar, "report": report}
