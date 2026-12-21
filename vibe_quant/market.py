"""Public daily-data protocols documented in A-Stock-Data 3.11.1."""

import calendar
import json
import math
import os
import re
import struct
from dataclasses import dataclass
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from socket import gaierror
from time import monotonic
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile
from zlib import error as ZipError


# The older fqkline path splices cached history onto the live quote, so its newest backward-adjusted bar is wrong.
_DAILY_ENDPOINTS = (
    "https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get",
    "https://ifzq.gtimg.cn/appstock/app/newfqkline/get",
    "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get",
)
_DAILY_COOLDOWN = 120
_daily_unavailable_until = {}


def _get(url, params=None, *, timeout=12, limit=1_000_000, headers=None):
    if params:
        url += "?" + urlencode(params)
    try:
        request = Request(url, headers={"User-Agent": "Mozilla/5.0", **(headers or {})})
        with urlopen(request, timeout=timeout) as response:
            data = response.read(limit + 1)
    except HTTPError as exc:
        raise RuntimeError(f"{url} 返回 HTTP {exc.code}") from exc
    except (URLError, OSError) as exc:
        raise RuntimeError(f"{url} 连接失败：{exc}") from exc
    if not data or len(data) > limit:
        raise RuntimeError(f"{url} 响应为空或超出预期大小")
    return data


def _json(url, params):
    try:
        data = json.loads(_get(url, params))
    except (UnicodeError, ValueError) as exc:
        raise RuntimeError(f"{url} 返回的内容无法按 JSON 读取") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"{url} 响应结构异常")
    return data


def _temporary_daily_failure(error):
    if isinstance(error, HTTPError):
        headers = error.headers or {}
        limited = (headers.get("Retry-After") or headers.get("RateLimit-Remaining") == "0"
                   or headers.get("X-RateLimit-Remaining") == "0")
        return error.code in {500, 501, 502, 503, 504} and not limited
    if isinstance(error, URLError):
        error = error.reason
    return isinstance(error, (TimeoutError, ConnectionError, gaierror))


def _daily_json(params):
    errors = []
    for endpoint in _DAILY_ENDPOINTS:
        if monotonic() < _daily_unavailable_until.get(endpoint, 0):
            continue
        try:
            return _json(endpoint, params)
        except RuntimeError as exc:
            if not _temporary_daily_failure(exc.__cause__):
                raise
            _daily_unavailable_until[endpoint] = monotonic() + _DAILY_COOLDOWN
            errors.append(str(exc))
    message = "腾讯日线公开入口暂不可用，请稍后重试"
    raise RuntimeError("。".join([message, *errors]))


def number(value, field):
    try:
        if isinstance(value, bool):
            raise ValueError
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise RuntimeError(f"缺少有效数值：{field}") from exc
    if not math.isfinite(result):
        raise RuntimeError(f"缺少有效数值：{field}")
    return result


def shares(value, symbol):
    # Tencent regular equities report board lots, STAR equities report shares.
    volume = number(value, f"{symbol} 成交量") * (1 if symbol.startswith(("sh688", "sh689")) else 100)
    if volume < 0 or not math.isclose(volume, round(volume), rel_tol=0, abs_tol=1e-5):
        raise RuntimeError(f"{symbol} 成交量单位异常")
    return round(volume)


@dataclass(frozen=True)
class Quote:
    time: datetime
    fields: list[str]

    def value(self, index, field):
        return number(self.fields[index], field)


def quotes(symbols):
    found = {}
    for start in range(0, len(symbols), 40):
        batch = symbols[start:start + 40]
        raw = _get("https://qt.gtimg.cn/q=" + ",".join(batch))
        try:
            body = raw.decode("gbk")
        except UnicodeError as exc:
            raise RuntimeError("腾讯快照编码异常") from exc
        for symbol, record in re.findall(r'v_([a-z]{2}[0-9]{6})="([^"\r\n]*)"', body):
            if symbol not in batch or symbol in found:
                raise RuntimeError(f"腾讯快照返回了重复或非请求标的 {symbol}")
            fields = record.split("~")
            if len(fields) <= 46 or fields[2] != symbol[2:] or not fields[1].strip():
                raise RuntimeError(f"腾讯快照 {symbol} 标的或字段异常")
            try:
                if not re.fullmatch(r"[0-9]{14}", fields[30]):
                    raise ValueError
                stamp = datetime.strptime(fields[30], "%Y%m%d%H%M%S")
            except ValueError as exc:
                raise RuntimeError(f"腾讯快照 {symbol} 缺少有效时间") from exc
            found[symbol] = Quote(stamp, fields)
        if missing := set(batch) - found.keys():
            raise RuntimeError(f"腾讯快照缺少标的 {', '.join(sorted(missing))}")
    return found


@dataclass(frozen=True)
class Bar:
    day: date
    close: float
    high: float
    low: float
    volume: int
    open: Optional[float] = None
    amount: Optional[float] = None


def daily(symbol, count, *, adjusted=False, until=None):
    """Return up to count bars, ending at the latest one or at until, where an empty list means no older bars."""
    if type(adjusted) is bool:
        adjustment = "qfq" if adjusted else ""
    elif adjusted in {"qfq", "hfq"}:
        adjustment = adjusted
    else:
        raise ValueError("日线复权方式须为未复权、qfq 或 hfq")
    data = _daily_json({"param": f"{symbol},day,,{until or ''},{count},{adjustment}"})
    nodes = data.get("data")
    node = nodes.get(symbol) if isinstance(nodes, dict) else None
    if data.get("code") != 0 or not isinstance(node, dict):
        raise RuntimeError(f"腾讯日线缺少 {symbol}")
    # A stock without an adjustment in the window may only have the day key.
    prices = node.get(adjustment + "day", node.get("day"))
    if prices == [] and until is not None:
        return []
    if not isinstance(prices, list) or not 1 <= len(prices) <= count:
        adjustment_name = {"": "原始", "qfq": "前复权", "hfq": "后复权"}[adjustment]
        raise RuntimeError(f"腾讯{adjustment_name}日线 {symbol} 数量异常")
    bars = []
    for entry in prices:
        try:
            if not isinstance(entry, list) or len(entry) < 9:
                raise ValueError
            day = date.fromisoformat(entry[0])
            if bars and day <= bars[-1].day:
                raise ValueError
        except (TypeError, ValueError) as exc:
            raise RuntimeError(f"腾讯日线 {symbol} 日期重复、无序或格式异常") from exc
        open_, close, high, low = (number(entry[i], f"{symbol} {day} 日线价格") for i in (1, 2, 3, 4))
        if not low <= close <= high:
            raise RuntimeError(f"腾讯日线 {symbol} {day} 的高低价异常")
        # Traded value arrives in units of CNY 10,000 with two decimals. A blank stays unknown and never becomes zero.
        amount = (None if entry[8] in (None, "", "-", "--")
                  else round(number(entry[8], f"{symbol} {day} 日线成交额") * 10_000, 2))
        bars.append(Bar(day, close, high, low, shares(entry[5], symbol), open_, amount))
    return bars


def fund_events(symbol):
    """Return (date, cumulative split ratio, cumulative dividends) of an exchange-traded fund, oldest first (Sina)."""
    url = f"https://finance.sina.com.cn/realstock/company/{symbol}/hfq.js"
    text = _get(url, headers={"Referer": "https://finance.sina.com.cn/"}).decode("utf-8", "replace")
    try:
        data, _ = json.JSONDecoder().raw_decode(text, text.index("{"))
        events = sorted((date.fromisoformat(item["d"]), number(item["s"], "split"), number(item["u"], "dividend"))
                        for item in data["data"])
        days = [day for day, _, _ in events]
        if not events or len(set(days)) != len(days) or any(split <= 0 for _, split, _ in events):
            raise ValueError
    except (KeyError, TypeError, ValueError, RuntimeError) as exc:
        raise RuntimeError(f"新浪 {symbol} 的折算和分红记录格式异常") from exc
    return events


def exchange_open_days(month):
    day_count = calendar.monthrange(month.year, month.month)[1]
    expected = {date(month.year, month.month, n) for n in range(1, day_count + 1)}
    data = _json("https://www.szse.cn/api/report/exchange/onepersistenthour/monthList",
                 {"month": f"{month.year}-{month.month}"}).get("data")
    parsed = {}
    try:
        for item in data:
            raw_date = str(item["jyrq"])
            day = (datetime.strptime(raw_date, "%Y%m%d").date() if len(raw_date) == 8
                   else date.fromisoformat(raw_date))
            flag = str(item["jybz"])
            if day in parsed or flag not in {"0", "1"}:
                raise ValueError
            parsed[day] = flag == "1"
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError(f"深交所 {month:%Y-%m} 日历格式异常") from exc
    if parsed.keys() != expected:
        raise RuntimeError(f"深交所 {month:%Y-%m} 日历不完整")
    return {day for day, is_open in parsed.items() if is_open}


def archive_amounts(day, symbols):
    """Read only the requested symbols from the official daily zip (yuan)."""
    ymd = day.strftime("%Y%m%d")
    from_directory = os.environ.get("VIBE_QUANT_TDX_DIR")
    limit = 12_000_000
    if from_directory:
        path = Path(from_directory) / f"{ymd}.zip"
        try:
            with path.open("rb") as handle:
                payload = handle.read(limit + 1)
        except OSError as exc:
            raise RuntimeError(f"无法读取 {day} 的本地通达信盘后包 {ymd}.zip") from exc
    else:
        payload = _get(f"https://www.tdx.com.cn/products/data/data/g4day/{ymd}.zip",
                       timeout=30, limit=limit)
    if len(payload) > limit:
        raise RuntimeError(f"{day} 通达信盘后包过大")
    amounts = {}
    try:
        with ZipFile(BytesIO(payload)) as archive:
            for market in {symbol[:2] for symbol in symbols}:
                code_member, bar_member = (archive.getinfo(f"{market}{ymd[2:]}.{suffix}")
                                           for suffix in ("cod", "md1"))
                blocks = code_member.file_size // 150
                if (code_member.file_size % 150 or bar_member.file_size != blocks * 512
                        or not 1 <= blocks <= 65536):
                    raise RuntimeError(f"{day} 通达信 {market} 盘后包的代码表与行情块不匹配")
                code_table = archive.read(code_member)
                bars = archive.read(bar_member)
                wanted = {symbol[2:].encode("ascii"): symbol for symbol in symbols if symbol.startswith(market)}
                for offset in range(0, len(code_table), 150):
                    symbol = wanted.get(code_table[offset:offset + 6])
                    if symbol is None:
                        continue
                    block = struct.unpack_from("<H", code_table, offset + 32)[0]
                    if block >= blocks or symbol in amounts:
                        raise RuntimeError(f"{day} 通达信盘后包中 {symbol} 行情块异常")
                    close = struct.unpack_from("<d", bars, block * 512 + 36)[0]
                    volume = struct.unpack_from("<Q", bars, block * 512 + 56)[0]
                    amount = struct.unpack_from("<d", bars, block * 512 + 72)[0]
                    if not math.isfinite(close) or close <= 0:
                        raise RuntimeError(f"{day} 通达信盘后包中 {symbol} 缺少有效收盘价")
                    if not math.isfinite(amount) or amount < 0 or (volume == 0) != (amount == 0):
                        raise RuntimeError(f"{day} 通达信盘后包中 {symbol} 的量额异常")
                    amounts[symbol] = amount
    except (KeyError, BadZipFile, EOFError, ZipError) as exc:
        raise RuntimeError(f"{day} 通达信盘后包结构异常或文件损坏") from exc
    if missing := set(symbols) - amounts.keys():
        raise RuntimeError(f"{day} 通达信盘后包缺少 {', '.join(sorted(missing))}")
    return amounts
