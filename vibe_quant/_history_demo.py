"""Deterministic fictional daily bars for the lab walkthrough."""

import math
import random
from datetime import date, timedelta


_STOCKS = 30
_FUNDS = 8
_SESSIONS = 780
_COMPANY_SCALE = {14: 5.0, 25: 7.0}
_TURNAROUND = 11


def _sessions():
    day = date(2020, 1, 2)
    sessions = []
    while len(sessions) < _SESSIONS:
        if day.weekday() < 5:
            sessions.append(day.isoformat())
        day += timedelta(days=1)
    return sessions


def _bounded(value, lower, upper):
    return min(upper, max(lower, value))


def _growth(current, earlier):
    return (current - earlier) / abs(earlier) * 100


def _finance(index, tick):
    phase = math.sin(tick / 43 + index / 2)
    innovation = 0.006 + (index % 6) * 0.008
    revenue = (4.5e8 + index * 7.5e7) * math.exp(tick / 250 * innovation * 5) * (1 + 0.08 * phase)
    revenue *= _COMPANY_SCALE.get(index, 1.0)
    margin = (0.075 + 0.018 * (index % 7)) + 0.018 * phase
    ocf_ratio = 0.057 + 0.015 * (index % 5) + 0.022 * math.sin(tick / 70 + index)
    if index == _TURNAROUND:
        recovery = _bounded((tick - 500) / 30, 0, 1)
        margin = 0.004 * (1 - recovery) + (margin + 0.09) * recovery
        ocf_ratio = 0.035 * (1 - recovery) + (ocf_ratio + 0.045) * recovery
    elif index % 11 == 0:
        margin = 0.004 if tick < 300 else margin + 0.09
    elif index % 10 == 3:
        margin = -0.025 + 0.012 * phase
    return revenue, revenue * margin, revenue * ocf_ratio


def demo_rows():
    rng = random.Random(20261213)
    previous = [round(4.3 + index * 0.91 + rng.uniform(0, 2), 2) for index in range(_STOCKS)]
    anchors = previous[:]
    float_shares = [(0.58 + 0.25 * (index % 8) + index * 0.02) * _COMPANY_SCALE.get(index, 1.0)
                    for index in range(_STOCKS)]
    rows = []
    for tick, day in enumerate(_sessions()):
        market_change = 0.0012 * math.sin(tick / 34) + rng.gauss(0, 0.006)
        for index in range(_STOCKS):
            board = "main" if index < 16 else "gem" if index < 24 else "star"
            st = index % 13 == 9 and 255 <= tick < 300
            width = (0.05 if st else 0.10) if board == "main" else 0.20
            preclose = previous[index]
            down, up = round(preclose * (1 - width), 2), round(preclose * (1 + width), 2)
            opening = _bounded(round(preclose * (1 + rng.gauss(0, 0.008)), 2), down, up)
            drag = 0.0015 * math.log(anchors[index] / preclose)
            tilt = 0.001 * math.sin(tick / 27 + index) + (index % 5 - 2) * 0.00035
            sigma = 0.008 + 0.005 * (index % 5)
            change = market_change * (0.7 + 0.2 * (index % 4)) + tilt + drag + rng.gauss(0, sigma)
            close = _bounded(round(preclose * (1 + change), 2), down, up)
            high = _bounded(round(max(opening, close) * (1 + abs(rng.gauss(0, 0.011))), 2), close, up)
            low = _bounded(round(min(opening, close) * (1 - abs(rng.gauss(0, 0.011))), 2), down, close)
            previous[index] = close

            shares = float_shares[index]
            total_shares = shares / (0.65 + 0.035 * (index % 9))
            cap, float_cap = close * total_shares, close * shares
            traded = (640_000 + (index % 9) * 375_000) * math.exp(rng.gauss(0, 0.4)) * (1 + 7 * abs(change))
            volume = round(traded / 100) * 100
            revenue, profit, ocf = _finance(index, tick)
            last_year = _finance(index, tick - 250)
            assets = revenue * (1.35 + 0.16 * (index % 8))
            liabilities = assets * (0.22 + 0.08 * (index % 8))
            market_value = cap * 1e8
            equity = assets - liabilities
            row = {
                "code": f"99{index + 1:04d}", "date": day, "board": board, "st": st,
                "open": opening, "high": high, "low": low, "close": close, "preclose": preclose,
                "adj_open": opening, "adj_high": high, "adj_low": low, "adj_close": close,
                "limit_up": up, "limit_down": down, "volume": volume, "amount": round(volume * (opening + close) / 2, 2),
                "age": 36 + index * 21 + tick, "turn": volume / (shares * 1e8) * 100,
                "change": (close / preclose - 1) * 100, "cap": cap, "float_cap": float_cap, "float_shares": shares,
                "pe": market_value / profit, "pb": market_value / equity, "ps": market_value / revenue,
                "pcf": market_value / ocf, "div_yield": 0.0 if index % 7 == 1 else (0.14 + 0.035 * index) / close * 100,
                "industry": ("示例制造", "示例软件", "示例消费", "示例医疗", "示例能源")[index % 5],
                "roe": profit / equity * 100, "sales_yoy": _growth(revenue, last_year[0]),
                "profit_yoy": _growth(profit, last_year[1]), "q_sales_yoy": _growth(revenue, last_year[0]) + 9 * math.sin(tick / 66 + index),
                "q_profit_yoy": _growth(profit, last_year[1]) + 12 * math.sin(tick / 78 + index),
                "net_margin": profit / revenue * 100, "ocf_margin": ocf / revenue,
                "gross_margin": 19 + 2.6 * (index % 10) + 2 * math.sin(tick / 74),
                "assets": assets, "liabilities": liabilities, "profit_ttm": profit, "ocf_ttm": ocf,
            }
            lag = _finance(index, tick - 242)
            row.update(sales_growth242=_growth(revenue, lag[0]), profit_growth242=_growth(profit, lag[1]),
                       ocf_growth242=_growth(ocf, lag[2]))
            rows.append(row)
    return rows + _fund_rows()


def _fund_rows():
    # A separate generator keeps every stock bar the same with or without the funds.
    rng = random.Random(20261221)
    previous = [round(0.85 + index * 0.23, 3) for index in range(_FUNDS)]
    anchors = previous[:]
    rows = []
    for tick, day in enumerate(_sessions()):
        market_change = 0.0008 * math.sin(tick / 55) + rng.gauss(0, 0.003)
        for index in range(_FUNDS):
            preclose = previous[index]
            down, up = round(preclose * 0.9, 3), round(preclose * 1.1, 3)
            opening = _bounded(round(preclose * (1 + rng.gauss(0, 0.004)), 3), down, up)
            drag = 0.004 * math.log(anchors[index] / preclose)
            tilt = 0.0026 * math.sin(tick / 38 + index * 1.7) + 0.0001 * index
            change = market_change * (0.3 + 0.2 * (index % 5)) + tilt + drag + rng.gauss(0, 0.006 + 0.0015 * (index % 4))
            close = _bounded(round(preclose * (1 + change), 3), down, up)
            high = _bounded(round(max(opening, close) * (1 + abs(rng.gauss(0, 0.004))), 3), close, up)
            low = _bounded(round(min(opening, close) * (1 - abs(rng.gauss(0, 0.004))), 3), down, close)
            previous[index] = close
            volume = round((9e6 + 2.4e6 * index) * math.exp(rng.gauss(0, 0.35)) / 100) * 100
            rows.append({
                "code": f"998{index + 1:03d}", "date": day, "board": "etf", "st": False,
                "open": opening, "high": high, "low": low, "close": close, "preclose": preclose,
                "adj_open": opening, "adj_high": high, "adj_low": low, "adj_close": close,
                "limit_up": up, "limit_down": down, "volume": volume, "amount": round(volume * (opening + close) / 2, 2),
                "age": 90 + index * 40 + tick, "change": (close / preclose - 1) * 100,
            })
    return rows
