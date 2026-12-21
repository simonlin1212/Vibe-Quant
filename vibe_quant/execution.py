"""Daily schedule, target selection and cash-constrained opening executions."""

import math
from datetime import date, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
from typing import Optional

from .indicators import positive, traded


# Signal on the last session up to that weekday; execute on the next one. "weekly-fri" equals "weekly".
WEEKDAYS = {"weekly-mon": 0, "weekly-tue": 1, "weekly-wed": 2, "weekly-thu": 3, "weekly-fri": 4}
ADJUSTMENT_WARNING = "持仓或基准的复权比例发生变化。净值按原价计算，现金分红和送转需另行核算，结果可能偏离全收益。"


def signal_dates(calendar: list[date], start: date, end: date, frequency) -> list[tuple[date, date]]:
    """Pair execution dates with the immediately preceding signal session."""
    # Adapted from vq_engine/core/select.py:signal_dates.
    pairs = []
    day_number = 0
    for previous, current in zip(calendar, calendar[1:]):
        if current > end:
            break
        if current < start:
            continue
        if frequency == "daily":
            hit = True
        elif frequency == "weekly":
            hit = current.isocalendar()[:2] != previous.isocalendar()[:2]
        elif frequency in WEEKDAYS:
            shift = timedelta(days=WEEKDAYS[frequency] + 1)
            hit = (current - shift).isocalendar()[:2] != (previous - shift).isocalendar()[:2]
        elif frequency == "monthly":
            hit = (current.year, current.month) != (previous.year, previous.month)
        else:
            hit = day_number % frequency == 0
        if day_number == 0 or hit:
            pairs.append((previous, current))
        day_number += 1
    return pairs


def pick(ranked: list[str], held: list[str], slots: int, keep: int) -> list[str]:
    """Keep in-band holdings, then fill open slots in ranking order."""
    # Adapted from vq_engine/core/construct.py:pick for the public stock pool.
    inside = set(ranked[:keep])
    target = list(dict.fromkeys(code for code in held if code in inside))[:slots]
    return list(dict.fromkeys(target + ranked))[:slots]


def lot_rule(board: str) -> tuple[int, int]:
    # Adapted from vq_engine/core/rules.py:lot_rule; the dataset has three boards.
    return (200, 1) if board == "star" else (100, 100)


def lot_shares(shares: float, lot: tuple[int, int]) -> int:
    # Adapted from vq_engine/core/construct.py:lot_shares.
    minimum, step = lot
    rounded = math.floor(shares / step + 1e-9) * step if shares > 0 else 0
    return rounded if rounded >= minimum else 0


def cents(value: float) -> int:
    return int(Decimal(str(value)).scaleb(2).to_integral_value(rounding=ROUND_HALF_UP))


def adjustment_changed(old: Optional[dict], new: dict, field: str) -> bool:
    if old is None:
        return False
    raw_old, adjusted_old = positive(old.get("close")), positive(old.get("adj_close"))
    raw_new, adjusted_new = positive(new.get(field)), positive(new.get(f"adj_{field}"))
    if None in (raw_old, adjusted_old, raw_new, adjusted_new):
        return False
    return not math.isclose(adjusted_old / raw_old, adjusted_new / raw_new, rel_tol=0.003)


def _half_unit(value: float) -> float:
    """Half of the last published decimal place, with two decimals as the coarsest precision."""
    return 0.5 * 10.0 ** -max(2, -Decimal(str(value)).as_tuple().exponent)


def _reference_drift(old: Optional[dict], new: dict) -> Optional[tuple[float, float]]:
    """Range of the adjustment change since yesterday's close, allowing for rounded adjusted prices."""
    field = "open" if positive(new.get("adj_open")) is not None else "close"
    if old is None:
        return None
    values = [positive(old.get("adj_close")), positive(old.get("close")),
              positive(new.get(field)), positive(new.get(f"adj_{field}"))]
    if None in values:
        return None
    adjusted_old, raw_old, raw_new, adjusted_new = values
    # Each day keeps its own precision: one day may be published with more decimals than the other.
    error_old, error_new = _half_unit(adjusted_old), _half_unit(adjusted_new)
    return ((adjusted_old - error_old) / raw_old * raw_new / (adjusted_new + error_new),
            (adjusted_old + error_old) / raw_old * raw_new / (adjusted_new - error_new))


def _limits(day: date, current: dict, previous: Optional[dict]):
    """Return (lower, upper, sell_floor, buy_ceiling), a refusal reason and whether the range is estimated."""
    flag = current.get("no_price_limit", False)
    lower, upper = current.get("limit_down"), current.get("limit_up")
    if type(flag) is not bool or (flag and (lower is not None or upper is not None)):
        return None, "invalid_limits", False
    if flag:
        return None, "", False
    if lower is not None or upper is not None:
        lower, upper = positive(lower), positive(upper)
        if lower is None or upper is None or cents(lower) >= cents(upper):
            return None, "invalid_limits", False
        return (cents(lower), cents(upper), cents(lower), cents(upper)), "", False
    if current["age"] <= 5:
        return None, "ipo_limit_unverified", False

    preclose, drift = current.get("preclose"), None
    if preclose is None:
        drift = _reference_drift(previous, current)
        # A closing ratio can veto an estimate when the adjusted open is absent.
        comparison = "open" if positive(current.get("adj_open")) is not None else "close"
        if adjustment_changed(previous, current, comparison):
            return None, "adjustment_reference_missing", False
        preclose = previous.get("close") if previous is not None else None
    reference = positive(preclose)
    if reference is None:
        return None, "limit_reference_missing", False

    board, st = current["board"], current.get("st")
    if board == "star" or (board == "gem" and day >= date(2020, 8, 24)):
        band = Decimal("0.20")
    elif board == "main" and day < date(2026, 7, 6) and st is not False:
        # An unknown pre-revision main-board ST status uses the narrower band.
        band = Decimal("0.05")
    else:
        band = Decimal("0.10")
    # Without an official reference, a small drift may be a real ex-dividend change. Accept the wider range as
    # valid prices and treat the tighter side as the limit, so an order is never filled at a possible limit price.
    references = [Decimal(str(reference))]
    if drift is not None:
        references.extend(Decimal(cents(reference * change)) / 100 for change in drift)
    lowers = [cents(value * (1 - band)) for value in references]
    uppers = [cents(value * (1 + band)) for value in references]
    return (min(lowers), max(uppers), max(lowers), min(uppers)), "", True


def _quote(day: date, current: Optional[dict], previous: Optional[dict], side: str, slippage: Decimal):
    if current is None:
        return None, "missing_bar", False
    if not traded(current):
        return None, "no_trade", False
    opening = positive(current.get("open"))
    if opening is None or cents(opening) <= 0:
        return None, "missing_open", False
    limits, reason, estimated = _limits(day, current, previous)
    if reason:
        return None, reason, estimated
    opening = cents(opening)
    lowest, highest = None, None
    if limits is not None:
        lower, upper, sell_floor, buy_ceiling = limits
        lowest, highest = (lower, buy_ceiling) if side == "buy" else (sell_floor, upper)
        if side == "buy" and opening >= buy_ceiling:
            return None, "limit_up", estimated
        if side == "sell" and opening <= sell_floor:
            return None, "limit_down", estimated
        if not lower <= opening <= upper:
            return None, "open_outside_limits", estimated

    if side == "buy":
        price = int((opening * (1 + slippage)).to_integral_value(rounding=ROUND_CEILING))
    else:
        price = int((opening * (1 - slippage)).to_integral_value(rounding=ROUND_FLOOR))
    if price <= 0 or (limits is not None and not lowest <= price <= highest):
        return None, "slippage_limit", estimated
    return price, "", estimated


REASONS = {
    "missing_bar": "执行日缺行情", "no_trade": "没有成交或停牌", "missing_open": "缺有效开盘价",
    "invalid_limits": "限价字段无效", "ipo_limit_unverified": "上市初期限价待核实",
    "adjustment_reference_missing": "复权比例变化且缺除权参考价", "limit_reference_missing": "缺限价参考价",
    "limit_up": "开盘触及涨停，买单未成交", "limit_down": "开盘触及跌停，卖单未成交",
    "open_outside_limits": "开盘价超出限价范围", "slippage_limit": "滑点后价格超出可成交范围",
    "minimum_lot": "不足最低申报股数", "volume_limit": "当日总成交股数不足",
    "insufficient_cash": "可用现金不足", "position_limit": "旧持仓未卖出且已满仓位",
}


class Portfolio:
    def __init__(self, settings: dict):
        self.cash = cents(settings["capital"])
        self.slots = settings["slots"]
        self.reweight = settings["reweight"]
        self.sizing = settings["sizing"]
        self.commission = Decimal(str(settings["commission"]))
        self.min_fee = cents(settings["min_fee"])
        self.stamp = Decimal(str(settings["stamp"]))
        self.slippage = Decimal(str(settings["slippage"]))
        self.positions: dict[str, int] = {}
        self.marks: dict[str, int] = {}
        self.pending: dict[str, date] = {}
        self.trades: list[dict] = []
        self.unfilled: list[dict] = []
        self.fees = 0
        self.warnings = set()

    def _fee(self, amount: int, side: str) -> int:
        commission = int((amount * self.commission).to_integral_value(rounding=ROUND_HALF_UP))
        tax = int((amount * self.stamp).to_integral_value(rounding=ROUND_HALF_UP)) if side == "sell" else 0
        return max(self.min_fee, commission) + tax

    def _cash_limit(self, shares: int, price: int, lot: tuple[int, int]) -> int:
        _, step = lot
        low, high = 0, shares // step
        while low < high:
            batches = (low + high + 1) // 2
            amount = batches * step * price
            if amount + self._fee(amount, "buy") <= self.cash:
                low = batches
            else:
                high = batches - 1
        return lot_shares(low * step, lot)

    def _unfilled(self, day, signal, code, side, reason, requested=None, filled=0):
        self.unfilled.append({
            "date": day.isoformat(), "signal_date": signal.isoformat(), "code": code,
            "side": side, "reason": reason, "message": REASONS[reason],
            "requested_shares": requested, "filled_shares": filled,
        })

    def _trade(self, day, signal, code, side, shares, price):
        amount = price * shares
        fee = self._fee(amount, side)
        self.fees += fee
        held = self.positions.get(code, 0)
        if side == "buy":
            self.cash -= amount + fee
            self.positions[code] = held + shares
        else:
            self.cash += amount - fee
            if shares == held:
                del self.positions[code]
                del self.marks[code]
            else:
                self.positions[code] = held - shares
        self.trades.append({
            "date": day.isoformat(), "signal_date": signal.isoformat(), "code": code, "side": side,
            "shares": shares, "price": price / 100, "amount": amount / 100, "fee": fee / 100,
        })

    def _order_price(self, day, signal, code, side, row, previous, shares=None):
        price, reason, estimated = _quote(day, row, previous, side, self.slippage)
        if estimated:
            self.warnings.add("部分限价按参考价和适用的常规幅度估算。旧制主板 ST 未知时用 5% 作保守边界。")
        if reason:
            self._unfilled(day, signal, code, side, reason, shares)
        return price

    def _sell(self, day, signal, code, requested, current, previous) -> None:
        row, prior = current.get(code), previous.get(code)
        price = self._order_price(day, signal, code, "sell", row, prior, requested)
        if price is None:
            return
        lot = lot_rule((row or prior or {}).get("board", "main"))
        shares = requested if requested <= row["volume"] else lot_shares(row["volume"], lot)
        amount = shares * price
        if shares > 0 and self.cash + amount < self._fee(amount, "sell"):
            self._unfilled(day, signal, code, "sell", "insufficient_cash", requested)
            return
        if shares > 0:
            self._trade(day, signal, code, "sell", shares, price)
        if shares < requested:
            self._unfilled(day, signal, code, "sell", "volume_limit", requested, shares)

    def retry_sells(self, day: date, current: dict, previous: dict) -> bool:
        """Try again to sell what the last schedule should have sold. Proceeds wait for the next schedule."""
        before = len(self.trades)
        for code, signal in list(self.pending.items()):
            self._sell(day, signal, code, self.positions[code], current, previous)
            if code not in self.positions:
                del self.pending[code]
        return len(self.trades) > before

    def rebalance(self, day: date, signal: date, target: list[str], current: dict, previous: dict) -> None:
        target_codes = set(target)
        opening_marks = {}
        for code in self.positions:
            row = current.get(code)
            opening = positive(row.get("open")) if row is not None and traded(row) else None
            opening_marks[code] = cents(opening) if opening is not None else self.marks[code]
        budget = (self.cash + sum(qty * opening_marks[code] for code, qty in self.positions.items()))
        # The position cap stays at `slots`: an unsold holding must not take a new pick's place in the budget.
        budget /= len(target) if self.sizing == "picks" and target else self.slots

        # Only shares from earlier sessions enter this sell loop. Today's buys are T+1 locked.
        for code, held in list(self.positions.items()):
            if code not in target_codes:
                requested = held
            elif self.reweight and opening_marks[code] > 0:
                lot = lot_rule((current.get(code) or previous.get(code) or {}).get("board", "main"))
                requested = lot_shares(held - max(0, budget / opening_marks[code]), lot)
            else:
                continue
            if requested > 0:
                self._sell(day, signal, code, requested, current, previous)
        self.pending = {code: signal for code in self.positions if code not in target_codes}

        for code in target:
            held = self.positions.get(code, 0)
            if held and (not self.reweight or held * opening_marks[code] >= budget):
                continue
            if not held and len(self.positions) >= self.slots:
                self._unfilled(day, signal, code, "buy", "position_limit")
                continue
            row, prior = current.get(code), previous.get(code)
            price = self._order_price(day, signal, code, "buy", row, prior)
            if price is None:
                continue
            lot = lot_rule(row["board"])
            opening = cents(row["open"])
            requested = lot_shares((budget - held * opening) / price, lot)
            if requested <= 0:
                self._unfilled(day, signal, code, "buy", "minimum_lot")
                continue
            liquid = min(requested, lot_shares(row["volume"], lot))
            shares = self._cash_limit(liquid, price, lot)
            if shares > 0:
                self._trade(day, signal, code, "buy", shares, price)
                self.marks.setdefault(code, opening)
            if liquid < requested:
                self._unfilled(day, signal, code, "buy", "volume_limit", requested, shares)
            if shares < liquid:
                self._unfilled(day, signal, code, "buy", "insufficient_cash", liquid, shares)

    def mark(self, current: dict, previous: dict, overnight: set[str]) -> int:
        for code in overnight:
            if code in current and adjustment_changed(previous.get(code), current[code], "close"):
                self.warnings.add(ADJUSTMENT_WARNING)
        for code in self.positions:
            row = current.get(code)
            close = positive(row.get("close")) if row is not None and traded(row) else None
            if close is None:
                self.warnings.add("部分持仓当日缺有效收盘价，估值结转最近已知价格。")
            else:
                self.marks[code] = cents(close)
        return self.cash + sum(shares * self.marks[code] for code, shares in self.positions.items())

    def holdings(self, day: date, equity: int) -> list[dict]:
        result = []
        for code, shares in sorted(self.positions.items()):
            price = self.marks[code]
            value = shares * price
            result.append({
                "date": day.isoformat(), "code": code, "shares": shares,
                "price": price / 100, "value": value / 100, "weight": value / equity if equity else 0.0,
            })
        return result
