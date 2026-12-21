"""Screen one point-in-time stock universe using the 42 published rules."""

import json
import math
import operator
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from statistics import mean, pstdev
from typing import Optional

from .astock import _AFTER_HOURS_CLOSE, _CHINA_TIME, _security


LOW, HIGH = -1, 1
BASE_FIELDS = ("code", "date", "board", "st", "volume", "age")
BOARDS = {"main", "gem", "star", "etf"}
POSITIVE_SORT_FIELDS = {"cap", "float_cap", "close"}
COMPARISONS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge}


@dataclass(frozen=True)
class Rule:
    ranking: tuple[tuple[str, int], ...]
    filters: tuple[tuple[str, str, float], ...] = ()
    shortlist: Optional[tuple[str, int, int]] = None
    market_percentiles: tuple[str, ...] = ()
    industry_percentiles: tuple[str, ...] = ()
    market_standard_scores: tuple[str, ...] = ()


# IDs match the order of the published strategies in catalog.json.
RULES = {
    1: Rule((("bias20", LOW),), shortlist=("float_cap", LOW, 8)),
    2: Rule((("cap", LOW),)),
    3: Rule((("div_yield", HIGH), ("vol500_5", LOW)), (("float_cap", ">=", 50),)),
    4: Rule((("float_cap", LOW),), (("close", ">", 3),)),
    5: Rule((("vol60", LOW),)),
    6: Rule((("ep", HIGH), ("bp", HIGH))),
    7: Rule((("div_yield", HIGH), ("vol60", LOW))),
    8: Rule((("float_cap", LOW), ("close", LOW)), (("close", ">", 2),)),
    9: Rule((("float_cap", LOW),), (("pe", ">", 0), ("roe", ">", 0), ("close", ">", 3))),
    10: Rule((("turn20", LOW),)),
    11: Rule((("div_yield", HIGH),)),
    12: Rule((("bp", HIGH),), (("float_cap", ">", 100), ("pe", ">", 0), ("pb", ">", 0))),
    13: Rule((("div_yield", HIGH),)),
    14: Rule((("bp", HIGH),), (("pe", ">", 0), ("pe", "<", 15), ("pb", ">", 0))),
    15: Rule((("cap", LOW),), (("div_yield", ">", 0),), shortlist=("div_yield", HIGH, 100)),
    16: Rule((("cap", LOW),)),
    17: Rule((("cap", LOW), ("turn250", LOW))),
    18: Rule((("float_cap", LOW),), (
        ("close", ">=", 4), ("float_cap", ">", 0), ("ocf_margin", ">", 0),
        ("sales_yoy", ">=", 0), ("profit_yoy", ">=", 0), ("div_yield", ">", 0),
    )),
    19: Rule((("div_yield", HIGH),), (
        ("roe", ">", 6), ("profit_yoy", ">", 1), ("peg", ">=", 0.1), ("peg", "<=", 2),
    )),
    20: Rule((("float_cap", LOW), ("profit_yoy", HIGH)), (("pe", ">", 0),)),
    21: Rule((("q_profit_yoy", HIGH),), (("q_profit_yoy", ">", 25), ("q_sales_yoy", ">", 25))),
    22: Rule((("bp", HIGH),), (("pb", ">", 0), ("roe", ">", 0))),
    23: Rule((("vol250", LOW),), (("div_yield", ">", 0),), shortlist=("div_yield", HIGH, 300)),
    24: Rule((("cap", LOW),)),
    25: Rule((("cap", LOW),)),
    26: Rule((("cap", LOW),)),
    27: Rule((("float_cap", LOW), ("close", LOW), ("volume", LOW)), (("change", "<", 9),)),
    28: Rule((("pv_corr60", LOW),)),
    29: Rule(
        (("market_volume15_z", HIGH), ("market_vol60_z", LOW), ("market_vol120_z", LOW)),
        (("market_vol240_pct", "<=", 0.3), ("market_turn_lag7_pct", ">=", 0.7)),
        market_percentiles=("vol240", "turn_lag7"),
        market_standard_scores=("volume15", "vol60", "vol120"),
    ),
    30: Rule((("cap", LOW),), (
        ("float_cap", ">", 5), ("profit_yoy", ">", 30), ("sales_yoy", ">", 30),
        ("pe", ">", 0), ("pe", "<", 50), ("pb", "<", 5),
    )),
    31: Rule(
        (("ps", LOW),),
        (("industry_ps_pct", "<", 0.2), ("industry_sales_yoy_pct", ">", 0.67), ("profit_yoy", ">", 0)),
        industry_percentiles=("ps", "sales_yoy"),
    ),
    32: Rule((("cash_yield", HIGH),)),
    33: Rule((("ps", LOW),), (("ps", ">", 0),)),
    34: Rule((("leverage", LOW),), (("assets", ">", 0),)),
    35: Rule(
        (("float_cap", LOW), ("pb", LOW), ("roe", HIGH), ("vol20", LOW)),
        (("float_cap", ">=", 20), ("turn20", ">=", 0.5)),
    ),
    36: Rule((("turn_corr20", LOW),)),
    37: Rule((("float_cap", LOW), ("bp", HIGH), ("ret60", LOW), ("range40", LOW)), (("pb", ">", 0),)),
    38: Rule((("turn_std20", LOW),)),
    39: Rule((("float_cap", LOW),), (
        ("float_cap", ">", 5), ("close", "<", 20), ("sales_growth242", ">", 10),
        ("profit_growth242", ">", 10), ("net_margin", ">", 5), ("float_shares", "<", 1),
        ("change", "<", 40),
    )),
    40: Rule((("float_cap", LOW),), (
        ("float_cap", ">=", 5), ("float_cap", "<=", 60), ("profit_growth242", ">", 1000),
        ("ocf_growth242", ">", 10),
    )),
    41: Rule((
        ("roe", HIGH), ("profit_assets", HIGH), ("ocf_assets", HIGH), ("gross_margin", HIGH),
        ("profit_yoy", HIGH), ("sales_yoy", HIGH), ("leverage", LOW),
    ), (("close", "<", 30),)),
    42: Rule((("trend34", HIGH),), (("trend34", ">", 0),)),
}

# A missing numerator denotes a reciprocal.
RATIOS = {
    "ep": (None, "pe"),
    "bp": (None, "pb"),
    "peg": ("pe", "profit_yoy"),
    "cash_yield": (None, "pcf"),
    "leverage": ("liabilities", "assets"),
    "profit_assets": ("profit_ttm", "assets"),
    "ocf_assets": ("ocf_ttm", "assets"),
}


@dataclass
class _Candidate:
    code: str
    values: dict[str, float]
    industry: Optional[str] = None

    def value(self, name: str) -> float:
        if name in self.values:
            return self.values[name]
        numerator, denominator = RATIOS[name]
        divisor = self.values[denominator]
        if divisor == 0 or (denominator == "assets" and divisor < 0):
            raise ValueError(f"{self.code}: invalid {denominator} for {name}")
        result = (1.0 if numerator is None else self.values[numerator]) / divisor
        if not math.isfinite(result):
            raise ValueError(f"{self.code}: {name} is not finite")
        self.values[name] = result
        return result

    def ranking_value(self, name: str) -> float:
        value = self.value(name)
        if name in POSITIVE_SORT_FIELDS and value <= 0:
            raise ValueError(f"{self.code}: {name} must be positive for ranking")
        return value


EPO_NOTE = "这里只给排名。仓位要用历史日线算，请用回测查看。"
POST_URL = "https://www.vibe-quant.com/community/?post={}"


def source_url(entry: dict) -> str:
    """Return the public page where this strategy was published."""
    return entry.get("source") or POST_URL.format(entry["post"])


@lru_cache(maxsize=1)
def _catalog() -> list[dict]:
    return json.loads(Path(__file__).with_name("catalog.json").read_text(encoding="utf-8"))


def _strategy(sid: int) -> tuple[Rule, dict]:
    if type(sid) is not int or sid not in RULES:
        raise ValueError("strategy id must be an integer from 1 to 42")
    return RULES[sid], _catalog()[sid - 1]


def _cross_section_fields(rule: Rule):
    for field in rule.market_percentiles:
        yield field, f"market_{field}_pct"
    for field in rule.industry_percentiles:
        yield field, f"industry_{field}_pct"
    for field in rule.market_standard_scores:
        yield field, f"market_{field}_z"


def _factor_fields(rule: Rule) -> list[str]:
    fields = {name for name, _ in rule.ranking}
    fields.update(name for name, _, _ in rule.filters)
    if rule.shortlist:
        fields.add(rule.shortlist[0])
    for raw, calculated in _cross_section_fields(rule):
        fields.discard(calculated)
        fields.add(raw)
    for derived in fields.intersection(RATIOS):
        fields.remove(derived)
        fields.update(name for name in RATIOS[derived] if name is not None)
    return sorted(fields)


def required(sid: int) -> list[str]:
    """Return raw input fields needed to evaluate this strategy."""
    rule, policy = _strategy(sid)
    fields = [field for field in BASE_FIELDS if field != "st" or policy["boards"] != ["etf"]]
    if policy["amount_floor"] > 0:
        fields.append("amount20")
    if rule.industry_percentiles:
        fields.append("industry")
    fields.extend(field for field in _factor_fields(rule) if field not in BASE_FIELDS)
    return fields


def _valid_code(code) -> bool:
    return isinstance(code, str) and len(code) == 6 and code.isascii() and code.isdigit()


def _code_board(code: str, synthetic: bool) -> Optional[str]:
    if synthetic:
        if not code.startswith("99"):
            raise ValueError(f"{code}: synthetic mode requires codes with the 99 prefix")
        return None
    if code.startswith("99"):
        raise ValueError(f"{code}: the 99 prefix requires synthetic=True")
    return _security(code)[1]


def _number(row: dict, field: str, code: str) -> float:
    value = row.get(field)
    if type(value) in (int, float):
        try:
            converted = float(value)
            if math.isfinite(converted):
                return converted
        except OverflowError:
            pass
    raise ValueError(f"{code}: {field} must be a finite number")


def _row_date(row: dict, code: str, now: datetime) -> str:
    raw_date = row.get("date")
    try:
        parsed = date.fromisoformat(raw_date)
    except (TypeError, ValueError):
        raise ValueError(f"{code}: date must use YYYY-MM-DD") from None
    if raw_date != parsed.isoformat():
        raise ValueError(f"{code}: date must use YYYY-MM-DD")
    if parsed > now.date():
        raise ValueError(f"{code}: date cannot be in the future")
    if parsed.weekday() >= 5:
        raise ValueError(f"{code}: date cannot be a weekend")
    if parsed == now.date() and now.time() < _AFTER_HOURS_CLOSE:
        raise ValueError(f"{code}: today's snapshot requires 15:31 UTC+08:00 or later")
    return raw_date


def _pool(rows: list[dict], rule: Rule, policy: dict, synthetic: bool) -> tuple[Optional[str], list[_Candidate], int]:
    if not isinstance(rows, list):
        raise ValueError("rows must be a list of dictionaries")
    now = datetime.now(_CHINA_TIME)
    snapshot_date = None
    codes = set()
    factors = _factor_fields(rule)
    pool = []
    unscored = 0
    for row_number, row in enumerate(rows, start=1):
        if not isinstance(row, dict) or not _valid_code(row.get("code")):
            raise ValueError(f"row {row_number}: code must be a six-digit string")
        code = row["code"]
        if code in codes:
            raise ValueError(f"{code}: duplicate code in snapshot")
        codes.add(code)
        row_date = _row_date(row, code, now)
        if snapshot_date is not None and row_date != snapshot_date:
            raise ValueError(f"{code}: all rows must have the same date")
        snapshot_date = row_date

        board = row.get("board")
        if not isinstance(board, str) or board not in BOARDS:
            raise ValueError(f"{code}: board must be main, gem, star, or etf")
        expected_board = _code_board(code, synthetic)
        if expected_board is not None and board != expected_board:
            raise ValueError(f"{code}: board must be {expected_board} for this code")
        st, age = row.get("st") if board != "etf" else False, row.get("age")
        if type(st) is not bool:
            raise ValueError(f"{code}: st must be a boolean")
        if type(age) is not int or age < 0:
            raise ValueError(f"{code}: age must be a non-negative integer")
        volume = _number(row, "volume", code)
        if volume < 0:
            raise ValueError(f"{code}: volume cannot be negative")
        if board not in policy["boards"] or st or volume == 0 or age < policy["age"]:
            continue
        if policy.get("codes") and not synthetic and code not in policy["codes"]:
            continue
        amount_floor = policy["amount_floor"]
        if amount_floor > 0:
            amount = _number(row, "amount20", code)
            if amount < 0:
                raise ValueError(f"{code}: amount20 cannot be negative")
            if amount < amount_floor:
                continue

        industry = row.get("industry") if rule.industry_percentiles else None
        if rule.industry_percentiles and (not isinstance(industry, str) or not industry.strip()):
            raise ValueError(f"{code}: industry must be a non-empty string")
        if board == "etf" and any(row.get(field) is None for field in factors):
            # A fund without enough consecutive prices stays in the pool but has no score to rank.
            unscored += 1
            continue
        values = {field: _number(row, field, code) for field in factors}
        pool.append(_Candidate(code, values, industry))
    return snapshot_date, pool, len(pool) + unscored


def _average_ranks(values: dict[str, float]) -> dict[str, float]:
    ordered = sorted(values, key=values.__getitem__)
    results = {}
    completed = 0
    for _, group in groupby(ordered, key=values.__getitem__):
        tied = list(group)
        last = completed + len(tied)
        rank = (completed + 1 + last) / 2
        results.update((code, rank) for code in tied)
        completed = last
    return results


def _add_percentiles(pool: list[_Candidate], field: str, output: str) -> None:
    ranks = _average_ranks({stock.code: stock.values[field] for stock in pool})
    for stock in pool:
        stock.values[output] = ranks[stock.code] / len(pool)


def _add_standard_scores(pool: list[_Candidate], field: str) -> None:
    # Scaling before subtraction keeps finite inputs stable near float limits.
    values = [stock.values[field] for stock in pool]
    scale = max(abs(value) for value in values)
    scaled = [value / scale for value in values] if scale else values
    center, spread = mean(scaled), pstdev(scaled)
    for stock, value in zip(pool, scaled):
        stock.values[f"market_{field}_z"] = (value - center) / spread if spread else 0.0


def _add_cross_section_factors(pool: list[_Candidate], rule: Rule) -> None:
    if not pool:
        return
    for field in rule.market_percentiles:
        _add_percentiles(pool, field, f"market_{field}_pct")
    for field in rule.market_standard_scores:
        _add_standard_scores(pool, field)
    if rule.industry_percentiles:
        groups = defaultdict(list)
        for stock in pool:
            groups[stock.industry].append(stock)
        for group in groups.values():
            for field in rule.industry_percentiles:
                _add_percentiles(group, field, f"industry_{field}_pct")


def _passes(stock: _Candidate, rule: Rule) -> bool:
    return all(COMPARISONS[op](stock.value(field), limit) for field, op, limit in rule.filters)


def _shortlist(stocks: list[_Candidate], rule: Rule) -> list[_Candidate]:
    if rule.shortlist is None:
        return stocks
    field, direction, limit = rule.shortlist
    ordered = sorted(stocks, key=lambda stock: (-direction * stock.ranking_value(field), stock.code))
    shortlist = ordered[:limit]
    for rank, stock in enumerate(shortlist, start=1):
        stock.values[f"shortlist_{field}_rank"] = rank
    return shortlist


def _scores(stocks: list[_Candidate], rule: Rule) -> dict[str, float]:
    if not stocks:
        return {}
    if len(rule.ranking) == 1 or rule.market_standard_scores:
        return {
            stock.code: sum(direction * stock.ranking_value(field) for field, direction in rule.ranking)
            for stock in stocks
        }
    totals = dict.fromkeys((stock.code for stock in stocks), 0.0)
    for field, direction in rule.ranking:
        ranks = _average_ranks({stock.code: direction * stock.ranking_value(field) for stock in stocks})
        for stock in stocks:
            rank = ranks[stock.code]
            stock.values[f"{field}_preferred_pct"] = rank / len(stocks)
            totals[stock.code] += rank
    denominator = len(stocks) * len(rule.ranking)
    return {code: total / denominator for code, total in totals.items()}


def _held_codes(held, synthetic: bool) -> set[str]:
    if isinstance(held, (str, bytes, dict)):
        raise ValueError("held must contain six-digit code strings")
    try:
        items = list(held)
    except TypeError:
        raise ValueError("held must contain six-digit code strings") from None
    if any(not _valid_code(code) for code in items):
        raise ValueError("held must contain six-digit code strings")
    if len(set(items)) != len(items):
        raise ValueError("held codes must be unique")
    for code in items:
        _code_board(code, synthetic)
    return set(items)


def _rank_snapshot(sid: int, rows: list[dict], *, synthetic: bool = False):
    if type(synthetic) is not bool:
        raise ValueError("synthetic must be a boolean")
    rule, policy = _strategy(sid)
    snapshot_date, pool, size = _pool(rows, rule, policy, synthetic)
    _add_cross_section_factors(pool, rule)
    candidates = _shortlist([stock for stock in pool if _passes(stock, rule)], rule)
    scores = _scores(candidates, rule)
    ranked = sorted(candidates, key=lambda stock: (-scores[stock.code], stock.code))
    return policy, snapshot_date, size, ranked, scores


def screen(sid: int, rows: list[dict], held=(), *, synthetic: bool = False) -> dict:
    """Rank the supplied snapshot and apply the published retention limit."""
    policy, snapshot_date, pool_size, ranked, scores = _rank_snapshot(sid, rows, synthetic=synthetic)
    held_codes = _held_codes(held, synthetic)
    slots = policy["slots"]
    retained = [stock.code for stock in ranked[:policy["keep"]] if stock.code in held_codes][:slots]
    selected_codes = set(retained)
    retained_codes = selected_codes.copy()
    for stock in ranked:
        if len(selected_codes) == slots:
            break
        selected_codes.add(stock.code)

    selected = []
    for rank, stock in enumerate(ranked, start=1):
        if stock.code not in selected_codes:
            continue
        values = dict(stock.values)
        if stock.industry is not None:
            values["industry"] = stock.industry
        selected.append({
            "code": stock.code,
            "rank": rank,
            "score": scores[stock.code],
            "retained": stock.code in retained_codes,
            "factors": values,
        })

    return {
        "id": sid,
        "title": policy["title"],
        "date": snapshot_date,
        "pool_size": pool_size,
        "eligible": len(ranked),
        "cash_slots": slots - len(selected),
        "selected": selected,
        "dropped_held": sorted(held_codes - selected_codes),
        "rebalance": policy["rebalance"],
        "reweight": policy["reweight"],
        **({"sizing_note": EPO_NOTE} if policy.get("sizing") == "epo" else {}),
    }
