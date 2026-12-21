"""Position weights from enhanced portfolio optimization (EPO).

Anchored form of Pedersen, Babu and Levine, "Enhanced Portfolio Optimization",
Financial Analysts Journal 77(2), 2021, https://doi.org/10.1080/0015198X.2020.1854543
"""

import math
from statistics import fmean

from .indicators import History, adjusted_price


LOOKBACK = 1199  # daily returns
MIN_COMMON = 60  # sessions on which every selected code already has a return
SHRINK = 0.2     # pulls correlations and expected returns toward the anchor


def _returns(history: History, index: int, code: str) -> list:
    """Daily returns up to the signal day. A day without a price repeats the last one, so its return is 0."""
    returns, last = [], None
    for session in range(index + 1):
        row = history.row(session, code)
        price = adjusted_price(row, "close") if row is not None else None
        if price is None:
            price = last
        returns.append(price / last - 1 if last is not None else None)
        last = price
    return returns[-LOOKBACK:]


def _solve(matrix: list[list[float]], vector: list[float]) -> list[float]:
    rows = [[*row, value] for row, value in zip(matrix, vector)]
    size = len(rows)
    for column in range(size):
        pivot = max(range(column, size), key=lambda i: abs(rows[i][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        for i in range(column + 1, size):
            factor = rows[i][column] / rows[column][column]
            rows[i] = [value - factor * above for value, above in zip(rows[i], rows[column])]
    result = [0.0] * size
    for i in reversed(range(size)):
        known = math.fsum(rows[i][j] * result[j] for j in range(i + 1, size))
        result[i] = (rows[i][size] - known) / rows[i][i]
    return result


def _dot(left, right) -> float:
    return math.fsum(a * b for a, b in zip(left, right))


def epo_weights(history: History, index: int, codes: list[str]) -> dict[str, float]:
    """Weights of the selected codes that add up to 1, or an empty dict to stay in cash."""
    if not codes:
        return {}
    common = [day for day in zip(*(_returns(history, index, code) for code in codes)) if None not in day]
    equal = {code: 1 / len(codes) for code in codes}
    if len(common) < MIN_COMMON:
        return equal
    columns = list(zip(*common))
    signal = [fmean(column) for column in columns]
    gaps = [[value - mean for value in column] for column, mean in zip(columns, signal)]
    covariance = [[_dot(left, right) / (len(common) - 1) for right in gaps] for left in gaps]
    variance = [covariance[i][i] for i in range(len(codes))]
    if min(variance) <= 0:
        return equal

    shrunk = [[value if i == j else (1 - SHRINK) * value for j, value in enumerate(row)]
              for i, row in enumerate(covariance)]
    anchor = [1 / value for value in variance]
    anchor = [value / math.fsum(anchor) for value in anchor]
    strength = _dot(signal, _solve(shrunk, signal))
    risk = _dot(anchor, [_dot(row, anchor) for row in shrunk])
    gamma = math.sqrt(risk / strength) if strength > 0 else 0.0
    raw = _solve(shrunk, [(1 - SHRINK) * gamma * mean + SHRINK * var * share
                          for mean, var, share in zip(signal, variance, anchor)])
    total = math.fsum(value for value in raw if value > 0)
    return {code: value / total for code, value in zip(codes, raw) if value > 0} if total > 0 else {}
